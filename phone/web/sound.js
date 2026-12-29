// The microphone and the loudspeaker. Safari only lets a page make sound after a tap, so unlock() is called with every tap.
let ctx, ready;
/** Set by the app: the old sound system was thrown away, so what the PC plays has to start again. */
export const on = { fresh() { } };
export const running = () => ctx?.state === "running";
export function unlock() {
  if (!ctx) { ctx = new AudioContext({ latencyHint: "interactive" }); ready = ctx.audioWorklet.addModule("/mic-worklet.js"); ready.catch(() => {}); }
  return running() ? Promise.resolve() : ctx.resume().catch(() => {});
}
const sleep = ms => new Promise(r => setTimeout(r, ms));
/** After a call, Siri or another app the iPhone may leave it interrupted for good: then only a new one makes and hears sound. */
function fresh() { const old = ctx; ctx = null; old?.close().catch(() => {}); unlock(); on.fresh(); }
/** Tells the iPhone what the sound is for. As "playback" it is also heard with the ring switch on silent. */
const kind = () => { if (navigator.audioSession) try { navigator.audioSession.type = mic ? "play-and-record" : mouth ? "playback" : "auto"; } catch { /* an older iPhone */ } };

// -- microphone ---------------------------------------------------------------------
// The sound goes to the PC live, through the page's sound system. The iPhone sometimes leaves that one stuck, so what is said is also recorded, in a way that
// does not need it; the recording is used only when nothing came the first way.
let mic, opening, rest, watch, taker = null, rec = null, n = { blocks: 0, loud: 0, again: 0 };
const track = () => mic?.stream.getTracks()[0], dead = () => { const t = track(); return !t || t.muted || t.readyState !== "live"; };
/** Opens it; from then on heard(ArrayBuffer) gets 32 ms at a time. silent(): it gives no sound, whatever was tried. */
export async function listen(heard, silent = () => { }) {
  clearTimeout(rest); clearInterval(watch); unlock();          // now, while the finger is on the button: later the iPhone may refuse
  if (mic && dead()) shut();
  if (!mic) await (opening ??= open().finally(() => { opening = null; }));
  clearTimeout(rest); n = { blocks: 0, loud: 0, again: 0 }; let last = performance.now(), ill = 0, busy = false, told = false; const began = last;
  taker = b => { last = performance.now(); n.blocks++; if (new Int16Array(b).some(v => v) && ++n.loud === 20) drop(); heard(b); }; record();
  const me = watch = setInterval(async () => {
    if (busy) return; const t = performance.now(), zeros = n.blocks && !n.loud && t - began > 2000; ill = dead() ? ill + 1 : 0; const lost = ill > 2 || zeros;
    if (!lost && t - last < 1000) return;
    if (n.again >= (zeros ? 1 : 3)) { if (!told && (lost || !rec)) { told = true; silent(); } return; }
    busy = true; n.again++; ill = 0;
    try { if (lost) { shut(true); await open(); if (watch === me) record(); else if (!watch) shut(); } else { fresh(); await wire(); } } catch { /* tried again in a moment */ }
    last = performance.now(); busy = false;
  }, 300);
}
async function open() {
  unlock();
  if (navigator.audioSession) try { navigator.audioSession.type = "play-and-record"; } catch { /* an older iPhone */ }
  try { mic = { stream: await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } }) }; }
  finally { kind(); }
  track().onended = () => shut(true); await Promise.race([wire().catch(() => { }), sleep(1200)]);
}
/** From the microphone into the page's sound system. Its silent way out is there because Safari may skip what leads nowhere. */
async function wire() {
  const m = mic; await Promise.race([unlock(), sleep(400)]); if (!running()) { fresh(); await Promise.race([unlock(), sleep(400)]); }
  const c = ctx; await ready; if (mic !== m || ctx !== c) return; m.from?.disconnect(); m.node?.disconnect(); if (m.node) m.node.port.onmessage = null;
  m.from = c.createMediaStreamSource(m.stream); m.node = new AudioWorkletNode(c, "ear", { numberOfOutputs: 1 }); const none = c.createGain(); none.gain.value = 0;
  m.node.port.onmessage = e => { if (mic === m) taker?.(e.data); }; m.from.connect(m.node).connect(none).connect(c.destination);
}
function record() {
  drop(); if (!window.MediaRecorder || !mic) return;
  try { const r = rec = new MediaRecorder(mic.stream, { audioBitsPerSecond: 32000 }); r.got = []; r.ondataavailable = e => { if (e.data.size) r.got.push(e.data); }; r.start(); } catch { rec = null; }
}
function drop() { const r = rec; rec = null; if (r && r.state !== "inactive") { r.ondataavailable = null; r.stop(); } }
/** The recording as bytes, if it is needed: nothing was heard live. Otherwise null. */
export function recorded() {
  const r = rec; rec = null; if (!r || n.loud) { rec = r; drop(); return null; }
  return Promise.race([new Promise(ok => { if (r.state === "inactive") ok(); else { r.onstop = ok; r.stop(); } }), sleep(1500)]).then(() => new Blob(r.got).arrayBuffer()).then(b => b.byteLength ? new Uint8Array(b) : null).catch(() => null);
}
/** For glide.log: how the microphone is doing, without anything that was said. */
export const health = () => { const t = track(), s = navigator.audioSession; return `${n.blocks} blocks, ${n.loud} with sound, opened again ${n.again}x; sound system ${ctx?.state} ${ctx?.sampleRate} at ${ctx?.currentTime.toFixed(1)} s; track ${t?.readyState}${t?.muted ? " muted" : ""}${t?.enabled === false ? " off" : ""}; session ${s?.type} ${s?.state ?? ""}; recorder ${window.MediaRecorder ? "yes" : "no"}; ${/(?:OS|Version)[ /][\d_.]+/.exec(navigator.userAgent)?.[0]}`; };
/** Not at once: opening it again takes a moment, and the next sentence often follows directly. One that gave nothing is not kept. */
export function rested() { clearTimeout(rest); clearInterval(watch); watch = 0; taker = null; drop(); if (!n.loud) return shut(); rest = setTimeout(shut, 6000); }
/** again: it is about to be opened anew, so somebody still watches it. */
export function shut(again) { clearTimeout(rest); if (again !== true) { clearInterval(watch); watch = 0; } drop(); if (!mic) return; const m = mic; mic = null; m.stream.getTracks().forEach(t => { t.onended = null; t.stop(); }); m.from?.disconnect(); m.node?.disconnect(); kind(); }
/** The app goes to the background: a sound system from before often stays silent afterwards, so the next tap makes a new one. */
export function leave() { shut(); const old = ctx; ctx = null; old?.close().catch(() => {}); }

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
