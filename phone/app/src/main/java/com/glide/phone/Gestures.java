package com.glide.phone;

/**
 * Works out what the fingers mean. Knows no Android and no clock (the time comes with every call), so test/GesturesTest.java can try it.
 *
 * Touch: tap = click there, hold and then slide = drag, hold and let go = right click, slide = scroll, or move the picture when zoomed in.
 * Pointer: slide = move the pointer, tap = click where it is, tap and slide at once (or hold and slide) = drag, tap with two fingers = right click.
 * Both: two fingers slide = scroll, pinch = zoom.
 */
public final class Gestures {
    public interface Out {
        /** A click where the finger is, or where the pointer is in pointer mode (then x and y mean nothing). */
        void tap(float x, float y, boolean right);
        void grab(float x, float y);
        void drag(float x, float y, float dx, float dy);
        void drop();
        /** The hold was long enough: a small buzz. */
        void held();
        void point(float dx, float dy);
        void slide(float x, float y, float dx, float dy);
        void scroll(float x, float y, float dx, float dy);
        void pinch(float x, float y, float dx, float dy, float by);
    }

    public static final long HOLD = 380, AGAIN = 300;
    private static final int NONE = 0, WAIT = 1, HELD = 2, DRAG = 3, SLIDE = 4, TWO = 5, SCROLL = 6, PINCH = 7, OVER = 8;
    private final Out out;
    private final float slop;
    public boolean pointer;
    private int is = NONE;
    private float x0, y0, x, y, far0, far, mx, my, mx0, my0, tapX, tapY;
    private long t0, tapAt = -9999;
    private boolean after;      // this touch came right after a tap

    /** slop: how far a finger may tremble, in pixels. */
    public Gestures(Out out, float slop) { this.out = out; this.slop = slop; }

    public void down(float px, float py, long t) {
        if (is != NONE) cancel();
        is = WAIT; x0 = x = px; y0 = y = py; t0 = t;
        after = t - tapAt < AGAIN && (pointer || Math.hypot(px - tapX, py - tapY) < slop * 3);
    }

    /** Another finger. */
    public void second(float ax, float ay, float bx, float by) {
        if (is == DRAG) return;             // the first one goes on dragging
        is = TWO; mx = mx0 = (ax + bx) / 2; my = my0 = (ay + by) / 2; far = far0 = Math.max(1, (float) Math.hypot(ax - bx, ay - by));
    }

    public void move(float px, float py, long t) {
        hold(t);
        float dx = px - x, dy = py - y;
        if (is == WAIT || is == HELD) {
            if (Math.hypot(px - x0, py - y0) <= slop) return;
            if (is == HELD || pointer && after) { is = DRAG; out.grab(x0, y0); dx = px - x0; dy = py - y0; }
            else is = SLIDE;                // the first bit is not made up for, so nothing jumps
        }
        x = px; y = py;
        if (is == DRAG) out.drag(px, py, dx, dy);
        else if (is == SLIDE) { if (pointer) out.point(dx, dy); else out.slide(px, py, dx, dy); }
    }

    /** Two or more fingers: the first two. */
    public void move(float ax, float ay, float bx, float by) {
        if (is == DRAG) { float dx = ax - x, dy = ay - y; x = ax; y = ay; out.drag(ax, ay, dx, dy); return; }
        if (is != TWO && is != SCROLL && is != PINCH) return;
        float cx = (ax + bx) / 2, cy = (ay + by) / 2, d = Math.max(1, (float) Math.hypot(ax - bx, ay - by));
        if (is == TWO) {
            if (Math.abs(d - far0) > slop * 2.2f) is = PINCH;
            else if (Math.hypot(cx - mx0, cy - my0) > slop * 1.2f) is = SCROLL;
            else return;
            mx = cx; my = cy; far = d; return;
        }
        if (is == PINCH) out.pinch(cx, cy, cx - mx, cy - my, d / far);
        else out.scroll(cx, cy, cx - mx, cy - my);
        mx = cx; my = cy; far = d;
    }

    /** One of several fingers was lifted. */
    public void lift(long t) {
        if (is == TWO && t - t0 < HOLD) out.tap(mx, my, true);
        if (is != DRAG) is = OVER;
    }

    public void up(long t) {
        hold(t);
        if (is == WAIT) {
            boolean twice = after && !pointer;      // Windows wants both clicks of a double click on the same spot
            float cx = twice ? tapX : x0, cy = twice ? tapY : y0;
            out.tap(cx, cy, false); tapAt = t; tapX = cx; tapY = cy;
        } else if (is == HELD) out.tap(x0, y0, true);
        else if (is == DRAG) out.drop();
        is = NONE;
    }

    public void cancel() {
        if (is == DRAG) out.drop();
        is = NONE;
    }

    /** To be called HOLD ms after down() as well, or a finger that lies still is never noticed. */
    public void hold(long t) {
        if (is == WAIT && t - t0 >= HOLD) { is = HELD; out.held(); }
    }
}
