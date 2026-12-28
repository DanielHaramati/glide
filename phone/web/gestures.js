// Works out what the fingers mean: the same rules as Gestures.java, so both phones feel alike. Knows no page and no clock.
export const HOLD = 380, AGAIN = 300;
const far = (ax, ay, bx, by) => Math.hypot(ax - bx, ay - by);

export class Gestures {
  /** out: tap, grab, drag, drop, held, point, slide, scroll, pinch. slop: how far a finger may tremble. */
  constructor(out, slop) { Object.assign(this, { out, slop, pointer: false, is: "none", tapAt: -9999, tapX: 0, tapY: 0 }); }

  down(x, y, t) {
    if (this.is !== "none") this.cancel();
    Object.assign(this, { is: "wait", x0: x, y0: y, x, y, t0: t });
    this.after = t - this.tapAt < AGAIN && (this.pointer || far(x, y, this.tapX, this.tapY) < this.slop * 3);
  }
  /** Another finger. */
  second(ax, ay, bx, by) {
    if (this.is === "drag") return;             // the first one goes on dragging
    this.is = "two"; this.mx = this.mx0 = (ax + bx) / 2; this.my = this.my0 = (ay + by) / 2; this.gap = this.gap0 = Math.max(1, far(ax, ay, bx, by));
  }
  move(px, py, t) {
    this.hold(t);
    let dx = px - this.x, dy = py - this.y;
    if (this.is === "wait" || this.is === "held") {
      if (far(px, py, this.x0, this.y0) <= this.slop) return;
      if (this.is === "held" || this.pointer && this.after) { this.is = "drag"; this.out.grab(this.x0, this.y0); dx = px - this.x0; dy = py - this.y0; }
      else this.is = "slide";                   // the first bit is not made up for, so nothing jumps
    }
    this.x = px; this.y = py;
    if (this.is === "drag") this.out.drag(px, py, dx, dy);
    else if (this.is === "slide") { if (this.pointer) this.out.point(dx, dy); else this.out.slide(px, py, dx, dy); }
  }
  /** Two fingers or more: the first two. */
  move2(ax, ay, bx, by) {
    if (this.is === "drag") { const dx = ax - this.x, dy = ay - this.y; this.x = ax; this.y = ay; this.out.drag(ax, ay, dx, dy); return; }
    if (!["two", "scroll", "pinch"].includes(this.is)) return;
    const cx = (ax + bx) / 2, cy = (ay + by) / 2, d = Math.max(1, far(ax, ay, bx, by));
    if (this.is === "two") {
      if (Math.abs(d - this.gap0) > this.slop * 2.2) this.is = "pinch";
      else if (far(cx, cy, this.mx0, this.my0) > this.slop * 1.2) this.is = "scroll";
      else return;
    } else if (this.is === "pinch") this.out.pinch(cx, cy, cx - this.mx, cy - this.my, d / this.gap);
    else this.out.scroll(cx, cy, cx - this.mx, cy - this.my);
    this.mx = cx; this.my = cy; this.gap = d;
  }
  /** One of several fingers was lifted. */
  lift(t) {
    if (this.is === "two" && t - this.t0 < HOLD) this.out.tap(this.mx, this.my, true);
    if (this.is !== "drag") this.is = "over";
  }
  up(t) {
    this.hold(t);
    if (this.is === "wait") {
      const twice = this.after && !this.pointer, x = twice ? this.tapX : this.x0, y = twice ? this.tapY : this.y0;      // Windows wants both clicks of a double click on the same spot
      this.out.tap(x, y, false); this.tapAt = t; this.tapX = x; this.tapY = y;
    } else if (this.is === "held") this.out.tap(this.x0, this.y0, true);
    else if (this.is === "drag") this.out.drop();
    this.is = "none";
  }
  cancel() { if (this.is === "drag") this.out.drop(); this.is = "none"; }
  /** To be called HOLD ms after down() as well, or a finger that lies still is never noticed. */
  hold(t) { if (this.is === "wait" && t - this.t0 >= HOLD) { this.is = "held"; this.out.held(); } }
}
