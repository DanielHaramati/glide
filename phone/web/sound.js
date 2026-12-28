// The microphone and the loudspeaker. Safari only lets a page make sound after a tap, so unlock() is called with every tap.
let ctx, ready;
export const running = () => ctx?.state === "running";
export function unlock() {
  if (!ctx) { ctx = new AudioContext({ latencyHint: "interactive" }); ready = ctx.audioWorklet.addModule("/mic-worklet.js"); ready.catch(() => {}); }
  return running() ? Promise.resolve() : ctx.resume().catch(() => {});
}
/** Tells the iPhone what the sound is for. As "playback" it is also heard with the ring switch on silent. */
const kind = () => { if (navigator.audioSession) try { navigator.audioSession.type = mic ? "play-and-record" : mouth ? "playback" : "auto"; } catch { /* an older iPhone */ } };

// -- microphone ---------------------------------------------------------------------
let mic, opening, rest;
/** Opens it; from then on heard(ArrayBuffer) gets 32 ms at a time. */
export async function listen(heard) {
  clearTimeout(rest);
  if (!mic) await (opening ??= open().finally(() => { opening = null; }));
  clearTimeout(rest); mic.node.port.onmessage = e => heard(e.data);
}
async function open() {
  unlock();
  if (navigator.audioSession) try { navigator.audioSession.type = "play-and-record"; } catch { /* an older iPhone */ }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
    try { await ready; unlock(); const from = ctx.createMediaStreamSource(stream), node = new AudioWorkletNode(ctx, "ear", { numberOfOutputs: 0 }); from.connect(node); mic = { stream, from, node }; stream.getTracks()[0].onended = shut; }
    catch (e) { stream.getTracks().forEach(t => t.stop()); throw e; }
  } finally { kind(); }
}
/** Not at once: opening it again takes a moment, and the next sentence often follows directly. */
export function rested() { clearTimeout(rest); if (mic) mic.node.port.onmessage = null; rest = setTimeout(shut, 6000); }
export function shut() { clearTimeout(rest); if (!mic) return; mic.stream.getTracks().forEach(t => { t.onended = null; t.stop(); }); mic.from.disconnect(); mic = null; kind(); }

// -- what the PC plays -----------------------------------------------------------------
let mouth;
/** Whether this phone can unpack Opus; otherwise the PC sends about 12 times as much. */
export async function opus() { try { return "AudioDecoder" in window && (await AudioDecoder.isConfigSupported({ codec: "opus", sampleRate: 48000, numberOfChannels: 2 })).supported; } catch { return false; } }
export async function play(failed) {
  hush(); unlock(); const me = mouth = { failed, at: 0 }; await ready; if (mouth !== me) return;
  me.gain = ctx.createGain(); me.node = new AudioWorkletNode(ctx, "mouth", { numberOfInputs: 0, outputChannelCount: [2] }); me.node.connect(me.gain).connect(ctx.destination); kind();
}
export function volume(v) { if (mouth?.gain) mouth.gain.gain.value = v; }
export function hush() { const m = mouth; mouth = null; if (!m) return; m.node?.port.postMessage("over"); m.gain?.disconnect(); if (m.codec && m.codec.state !== "closed") m.codec.close(); kind(); }
/** 1 byte (1: not packed), then 20 ms of sound; nothing after it: the PC went quiet. */
export function put(b) {
  const m = mouth; if (!m?.node || !running()) return;
  if (b.length <= 1) return m.node.port.postMessage("quiet");
  if (b[0]) { const v = new DataView(b.buffer, b.byteOffset + 1), n = (b.length - 1) >> 2, l = new Float32Array(n), r = new Float32Array(n); for (let i = 0; i < n; i++) { l[i] = v.getInt16(i * 4, true) / 32768; r[i] = v.getInt16(i * 4 + 2, true) / 32768; } return m.node.port.postMessage([l, r]); }
  try {
    if (!m.codec) {
      m.codec = new AudioDecoder({ error: () => mouth === m && m.failed(), output: a => {
        const l = new Float32Array(a.numberOfFrames), r = new Float32Array(a.numberOfFrames);
        try { a.copyTo(l, { planeIndex: 0, format: "f32-planar" }); a.copyTo(r, { planeIndex: Math.min(1, a.numberOfChannels - 1), format: "f32-planar" }); } catch { a.close(); if (mouth === m) m.failed(); return; }
        a.close(); if (mouth === m) m.node.port.postMessage([l, r]);
      } });
      m.codec.configure({ codec: "opus", sampleRate: 48000, numberOfChannels: 2 });
    }
    m.codec.decode(new EncodedAudioChunk({ type: "key", timestamp: m.at, data: b.subarray(1) })); m.at += 20000;
  } catch { if (mouth === m) m.failed(); }
}
