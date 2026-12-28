// The two ends of the sound, on the browser's own sound thread.
/** The microphone: whatever rate the phone has, out come blocks of 512 at 16000 a second, 16 bit. */
class Ear extends AudioWorkletProcessor {
  constructor() { super(); this.step = sampleRate / 16000; this.sum = this.n = 0; this.left = this.step; this.b = new Int16Array(512); this.i = 0; }
  process(inputs) {
    const x = inputs[0][0]; if (!x) return true;
    for (const v of x) {
      const part = Math.min(1, this.left); this.sum += v * part; this.n += part; this.left -= 1;
      if (this.left > 0) continue;
      this.b[this.i++] = Math.max(-1, Math.min(1, this.sum / this.n)) * 32767; const rest = 1 - part; this.sum = v * rest; this.n = rest; this.left += this.step;
      if (this.i === 512) { this.port.postMessage(this.b.buffer, [this.b.buffer]); this.b = new Int16Array(512); this.i = 0; }
    }
    return true;
  }
}
/** The PC's sound. Keeps a little in hand: more on a line that stutters, less again when it has calmed down. */
class Mouth extends AudioWorkletProcessor {
  constructor() {
    super(); Object.assign(this, { q: [], have: 0, at: 0, keep: .1, filling: true, calm: 0, step: 48000 / sampleRate, over: false });
    this.port.onmessage = ({ data }) => {
      if (data === "over") this.over = true;
      else if (data === "quiet") this.ended = true;                 // the rest is not late
      else { this.ended = false; this.q.push(data); this.have += data[0].length; if (this.have > 48000 * 1.2) while (this.have > 48000 * this.keep && this.q.length > 1) { this.have -= this.q.shift()[0].length; this.at = 0; } }
    };
  }
  process(_, outputs) {
    const out = outputs[0]; if (this.over) return false;
    if (this.filling) { if (!this.q.length || this.have < 48000 * this.keep && !this.ended) return true; this.filling = false; }
    for (let i = 0; i < out[0].length; i++) {
      while (this.q.length && this.at >= this.q[0][0].length) { const n = this.q.shift()[0].length; this.at -= n; this.have -= n; }
      if (!this.q.length) { this.filling = true; this.at = 0; this.calm = 0; if (!this.ended) this.keep = Math.min(.5, this.keep + .06); return true; }
      const k = Math.floor(this.at), f = this.at - k, b = this.q[0], next = k + 1 < b[0].length ? [b, k + 1] : this.q[1] ? [this.q[1], 0] : [b, k];
      for (let c = 0; c < out.length; c++) { const side = Math.min(c, 1); out[c][i] = b[side][k] * (1 - f) + next[0][side][next[1]] * f; }
      this.at += this.step;
    }
    if (++this.calm > 7000) { this.calm = 0; this.keep = Math.max(.06, this.keep - .02); if (this.have > 48000 * (this.keep + .1) && this.q.length > 3) { this.have -= this.q.shift()[0].length; this.at = 0; } }
    return true;
  }
}
registerProcessor("ear", Ear); registerProcessor("mouth", Mouth);
