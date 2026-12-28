package com.glide.phone;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.os.SystemClock;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;

/** The PC's screen, and what the fingers do on it. */
final class ScreenView extends View implements Gestures.Out {
    interface Pc { void send(Mic.Msg m); }
    private static final float MOST = 8;
    private final Pc pc;
    final Gestures fingers;
    private final float dp;
    private final Paint picture = new Paint(Paint.FILTER_BITMAP_FLAG), ink = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path arrow = new Path();
    private final RectF at = new RectF();
    private volatile int wide = 1920, high = 1080;       // the PC's screen in its own pixels
    private Bitmap whole, part;
    private final RectF partAt = new RectF();
    private float zoom = 1, midX = 960, midY = 540, left, top, scale = 1;
    private float curX, curY, wheelX, wheelY, ringX, ringY;
    private long movedAt, ringAt = -9999, saidAt;
    private boolean live, saying, ringRight;
    private String dark;

    ScreenView(Context c, Pc pc) {
        super(c);
        this.pc = pc;
        dp = getResources().getDisplayMetrics().density;
        fingers = new Gestures(this, ViewConfiguration.get(c).getScaledTouchSlop());
        arrow.moveTo(0, 0); arrow.lineTo(0, 17); arrow.lineTo(4.2f, 13.2f); arrow.lineTo(7, 19.4f); arrow.lineTo(9.9f, 18.1f); arrow.lineTo(7.2f, 12.2f); arrow.lineTo(12.6f, 12); arrow.close();
        setContentDescription("The screen of the PC");
    }

    // -- from the PC ------------------------------------------------------------------
    void size(int w, int h) {
        if (w < 1 || h < 1) return;
        if (w != wide || h != high) { wide = w; high = h; zoom = 1; midX = w / 2f; midY = h / 2f; whole = part = null; }
        place();
    }
    void live(boolean on) { live = on; if (on) say(true); invalidate(); }
    void dark(String why) { dark = why; invalidate(); }
    void show(Bitmap b, int x0, int y0, int x1, int y1) {
        dark = null;
        if (x0 == 0 && y0 == 0 && x1 >= wide && y1 >= high) { whole = b; if (zoom < 1.01f) part = null; }
        else { part = b; partAt.set(x0, y0, x1, y1); }
        invalidate();
    }
    void pointer(int x, int y) {
        if (SystemClock.uptimeMillis() - movedAt < 250) return;      // the finger knows better
        curX = x; curY = y; invalidate();
    }

    // -- where things are -----------------------------------------------------------------
    private void place() {
        int w = getWidth(), h = getHeight();
        if (w == 0 || h == 0) return;
        scale = Math.min((float) w / wide, (float) h / high) * zoom;
        float pw = wide * scale, ph = high * scale;
        left = pw <= w ? (w - pw) / 2 : Math.max(w - pw, Math.min(0, w / 2f - midX * scale));
        top = ph <= h ? (h - ph) / 2 : Math.max(h - ph, Math.min(0, h / 2f - midY * scale));
        if (pw > w) midX = (w / 2f - left) / scale;
        if (ph > h) midY = (h / 2f - top) / scale;
        invalidate();
        say(false);
    }
    private final Runnable later = () -> { saying = false; say(true); };
    /** Tells the PC which part is looked at, a few times a second at most. */
    private void say(boolean now) {
        if (!live || getWidth() == 0) return;
        long t = SystemClock.uptimeMillis();
        if (!now && t - saidAt < 100) { if (!saying) { saying = true; postDelayed(later, 100); } return; }
        saidAt = t;
        pc.send(new Mic.Msg("view").tap("on", true).tap("w", Math.min(1920, getWidth())).tap("x0", part(-left, wide)).tap("y0", part(-top, high)).tap("x1", part(getWidth() - left, wide)).tap("y1", part(getHeight() - top, high)));
    }
    private double part(float px, int all) { return Math.max(0, Math.min(1, px / scale / all)); }
    @Override protected void onSizeChanged(int w, int h, int ow, int oh) { place(); }
    void fit() { zoom = 1; place(); }
    int wide() { return wide; }
    private float pcX(float x) { return Math.max(0, Math.min(wide - 1, (x - left) / scale)); }
    private float pcY(float y) { return Math.max(0, Math.min(high - 1, (y - top) / scale)); }

    @Override protected void onDraw(Canvas c) {
        at.set(left, top, left + wide * scale, top + high * scale);
        if (dark != null || whole == null) {
            ink.setStyle(Paint.Style.FILL); ink.setColor(0xFF26132E); c.drawRoundRect(at, 14 * dp, 14 * dp, ink);
            ink.setColor(0xFFB9A3C2); ink.setTextSize(14 * getResources().getDisplayMetrics().scaledDensity); ink.setTextAlign(Paint.Align.CENTER);
            c.drawText(dark != null ? dark : live ? "Getting the picture" : "", at.centerX(), at.centerY(), ink); return;
        }
        c.drawBitmap(whole, null, at, picture);
        if (part != null && zoom > 1.01f) { at.set(left + partAt.left * scale, top + partAt.top * scale, left + partAt.right * scale, top + partAt.bottom * scale); c.drawBitmap(part, null, at, picture); }
        c.save(); c.translate(left + curX * scale, top + curY * scale); float k = dp * (fingers.pointer ? 1.15f : .85f); c.scale(k, k);
        ink.setStyle(Paint.Style.FILL); ink.setColor(Color.WHITE); c.drawPath(arrow, ink); ink.setStyle(Paint.Style.STROKE); ink.setStrokeWidth(1.3f); ink.setColor(0xFF160A1C); c.drawPath(arrow, ink); c.restore();
        float t = (SystemClock.uptimeMillis() - ringAt) / 320f;
        if (t < 1) {        // where the click went
            float e = 1 - (1 - t) * (1 - t) * (1 - t); ink.setStyle(Paint.Style.STROKE); ink.setStrokeWidth(2.5f * dp * (1 - t) + .5f); ink.setColor(ringRight ? MicButton.CORAL : MicButton.ROSE); ink.setAlpha(Math.round(255 * (1 - t)));
            c.drawCircle(left + ringX * scale, top + ringY * scale, (8 + 18 * e) * dp, ink); ink.setAlpha(255); postInvalidateOnAnimation();
        }
    }

    // -- fingers -------------------------------------------------------------------------------
    private final Runnable holding = this::stillHolding;
    private void stillHolding() { fingers.hold(SystemClock.uptimeMillis()); }
    @Override public boolean onTouchEvent(MotionEvent e) {
        if (!live) return false;
        long t = e.getEventTime();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                wheelX = wheelY = 0; fingers.down(e.getX(), e.getY(), t); removeCallbacks(holding); postDelayed(holding, Gestures.HOLD + 5); break;
            case MotionEvent.ACTION_POINTER_DOWN:
                removeCallbacks(holding); if (e.getPointerCount() == 2) fingers.second(e.getX(0), e.getY(0), e.getX(1), e.getY(1)); break;
            case MotionEvent.ACTION_MOVE:
                if (e.getPointerCount() > 1) fingers.move(e.getX(0), e.getY(0), e.getX(1), e.getY(1)); else fingers.move(e.getX(), e.getY(), t);
                break;
            case MotionEvent.ACTION_POINTER_UP: fingers.lift(t); break;
            case MotionEvent.ACTION_UP: removeCallbacks(holding); fingers.up(t); break;
            case MotionEvent.ACTION_CANCEL: removeCallbacks(holding); fingers.cancel(); break;
        }
        return true;
    }
    private Mic.Msg here(String t) { return new Mic.Msg(t).tap("x", Math.round(curX)).tap("y", Math.round(curY)); }
    private void go(float x, float y) { curX = Math.max(0, Math.min(wide - 1, x)); curY = Math.max(0, Math.min(high - 1, y)); movedAt = SystemClock.uptimeMillis(); invalidate(); }
    private boolean outside(float x, float y) { float m = 12 * dp; return x < left - m || y < top - m || x > left + wide * scale + m || y > top + high * scale + m; }

    @Override public void tap(float x, float y, boolean right) {
        if (!fingers.pointer) { if (outside(x, y)) return; go(pcX(x), pcY(y)); }
        ringX = curX; ringY = curY; ringRight = right; ringAt = SystemClock.uptimeMillis(); invalidate();
        pc.send(here("click").tap("b", right ? "right" : "left"));
    }
    @Override public void held() { performHapticFeedback(HapticFeedbackConstants.LONG_PRESS); }
    @Override public void grab(float x, float y) { if (!fingers.pointer) go(pcX(x), pcY(y)); pc.send(here("down")); }
    @Override public void drag(float x, float y, float dx, float dy) { if (fingers.pointer) point(dx, dy); else { go(pcX(x), pcY(y)); pc.send(here("move")); } }
    @Override public void drop() { pc.send(here("up")); }
    @Override public void point(float dx, float dy) {
        float fast = (float) Math.hypot(dx, dy) / dp, gain = (.8f + Math.min(1.6f, fast * .09f)) * Math.max(1, wide / (420 * dp)) / (float) Math.sqrt(zoom);        // slow = exact, quick = far
        go(curX + dx * gain, curY + dy * gain); pc.send(here("move"));
        if (zoom > 1.01f) {         // the picture follows
            float vw = getWidth() / scale / 2 * .7f, vh = getHeight() / scale / 2 * .7f;
            midX = Math.max(curX - vw, Math.min(curX + vw, midX)); midY = Math.max(curY - vh, Math.min(curY + vh, midY)); place();
        }
    }
    @Override public void slide(float x, float y, float dx, float dy) { if (zoom > 1.01f) { midX -= dx / scale; midY -= dy / scale; place(); } else scroll(x, y, dx, dy); }
    @Override public void scroll(float x, float y, float dx, float dy) {
        wheelX += dx; wheelY += dy; float step = 26 * dp; int nx = (int) (wheelX / step), ny = (int) (wheelY / step);
        if (Math.abs(wheelY) > Math.abs(wheelX) * 1.5f) { nx = 0; wheelX = 0; }          // a slanted finger still means up or down
        if (nx == 0 && ny == 0) return;
        wheelX -= nx * step; wheelY -= ny * step;
        if (!fingers.pointer) go(pcX(x), pcY(y));
        pc.send(here("wheel").tap("dy", ny).tap("dx", -nx));
    }
    @Override public void pinch(float x, float y, float dx, float dy, float by) {
        float px = (x - dx - left) / scale, py = (y - dy - top) / scale;          // this spot of the PC's screen stays between the fingers
        zoom = Math.max(1, Math.min(MOST, zoom * by));
        float s = Math.min((float) getWidth() / wide, (float) getHeight() / high) * zoom;
        midX = px + (getWidth() / 2f - x) / s; midY = py + (getHeight() / 2f - y) / s; place();
    }

    /** Pictures for reuse, so the memory is not filled twenty times a second. One thread only. */
    static final class Pictures {
        private final Bitmap[] ring = new Bitmap[5];
        private int i;
        Bitmap read(byte[] b, int from, int length) {
            i = (i + 1) % ring.length;
            BitmapFactory.Options o = new BitmapFactory.Options(); o.inMutable = true; o.inBitmap = ring[i];
            try { ring[i] = BitmapFactory.decodeByteArray(b, from, length, o); }
            catch (IllegalArgumentException e) { o.inBitmap = null; ring[i] = BitmapFactory.decodeByteArray(b, from, length, o); }       // another size than before
            return ring[i];
        }
    }
}
