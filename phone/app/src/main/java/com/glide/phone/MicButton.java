package com.glide.phone;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Shader;
import android.os.SystemClock;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;

/** The big button. Hold it and talk, or tap it once to keep listening until the next tap. */
final class MicButton extends View {
    interface Talk {
        /** Returns false when there is no microphone to use yet. */
        boolean begin();
        void stay();
        void finish();
    }
    static final int PINK = 0xFFFF5CF0, ROSE = 0xFFFF54B0, CORAL = 0xFFFF585C;
    private static final long TAP = 320;
    private final Talk talk;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG), line = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path shape = new Path();
    private final RectF arc = new RectF();
    private final float dp;
    private boolean on, stays, pressed, was;
    private boolean busy;
    private float loud, shown, grown, work;
    private long at, drawn;

    MicButton(Context c, Talk talk) {
        super(c);
        this.talk = talk;
        dp = getResources().getDisplayMetrics().density;
        line.setStyle(Paint.Style.STROKE); line.setStrokeCap(Paint.Cap.ROUND);
        setClickable(true); setFocusable(true);
        setContentDescription("Talk to Glide. Hold and talk, or tap to keep listening");
    }
    boolean on() { return on; }
    void busy(boolean b) { if (busy != b) { busy = b; invalidate(); } }
    void loud(float v) { loud = v; if (on) invalidate(); }
    void off() { on = stays = pressed = false; loud = 0; invalidate(); }

    @Override protected void onMeasure(int w, int h) { int s = Math.round(112 * dp); setMeasuredDimension(resolveSize(s, w), resolveSize(s, h)); }
    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        float cx = w / 2f, cy = h / 2f, r = 37 * dp;
        shape.reset();
        for (int i = 0; i < 120; i++) {         // the same soft square as Glide's icon
            double a = Math.PI * 2 * i / 120, c = Math.cos(a), s = Math.sin(a), k = Math.pow(Math.pow(Math.abs(c), 4.6) + Math.pow(Math.abs(s), 4.6), -1 / 4.6);
            float x = (float) (cx + r * k * c), y = (float) (cy + r * k * s);
            if (i == 0) shape.moveTo(x, y); else shape.lineTo(x, y);
        }
        shape.close();
        paint.setShader(new LinearGradient(0, cy - r, 0, cy + r, new int[] {PINK, ROSE, CORAL}, null, Shader.TileMode.CLAMP));
    }

    @Override public boolean onTouchEvent(MotionEvent e) {
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                was = on; at = SystemClock.uptimeMillis(); pressed = true;
                if (!on) { on = talk.begin(); if (on) performHapticFeedback(HapticFeedbackConstants.LONG_PRESS); }
                invalidate(); return true;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                pressed = false;
                if (on && !was && SystemClock.uptimeMillis() - at < TAP && e.getActionMasked() == MotionEvent.ACTION_UP) { stays = true; talk.stay(); }
                else if (on) { off(); talk.finish(); }
                invalidate(); return true;
        }
        return true;
    }
    @Override public boolean performClick() {       // for screen readers: on and off
        super.performClick();
        if (on) { off(); talk.finish(); } else if (on = talk.begin()) { stays = true; talk.stay(); }
        invalidate(); return true;
    }

    @Override protected void onDraw(Canvas c) {
        long now = SystemClock.uptimeMillis();
        float dt = Math.min(.05f, (now - drawn) / 1000f), cx = getWidth() / 2f, cy = getHeight() / 2f;
        drawn = now;
        shown += ((on ? loud : 0) - shown) * Math.min(1, dt * 16);
        grown += ((on ? 1 : 0) - grown) * Math.min(1, dt * 12);
        work += ((busy ? 1 : 0) - work) * Math.min(1, dt * 8);
        if (grown > .01f) for (int i = 2; i > 0; i--) {
            float k = 1 + grown * .1f * i + shown * .17f * i;
            c.save(); c.scale(k, k, cx, cy); paint.setAlpha(Math.round(70 * grown / i)); c.drawPath(shape, paint); c.restore();
        }
        float press = pressed ? .95f : 1;
        c.save(); c.scale(press, press, cx, cy); paint.setAlpha(255); c.drawPath(shape, paint);
        line.setColor(Color.WHITE); line.setStrokeWidth(2.6f * dp);
        float u = dp * 1.15f;
        if (stays) {        // a square: tap to end
            line.setStyle(Paint.Style.FILL); c.drawRoundRect(cx - 9 * u, cy - 9 * u, cx + 9 * u, cy + 9 * u, 3 * u, 3 * u, line); line.setStyle(Paint.Style.STROKE);
        } else {
            c.drawRoundRect(cx - 5 * u, cy - 14 * u, cx + 5 * u, cy + 3 * u, 5 * u, 5 * u, line);
            arc.set(cx - 10 * u, cy - 12 * u, cx + 10 * u, cy + 8 * u); c.drawArc(arc, 10, 160, false, line);
            c.drawLine(cx, cy + 8 * u, cx, cy + 14 * u, line);
        }
        c.restore();
        if (work > .01f) {
            line.setColor(ROSE); line.setAlpha(Math.round(255 * work)); line.setStrokeWidth(3 * dp); float r = 51 * dp;
            arc.set(cx - r, cy - r, cx + r, cy + r); c.drawArc(arc, now % 1100 / 1100f * 360, 84, false, line); line.setAlpha(255);
        }
        if (on || busy || grown > .01f || work > .01f) postInvalidateOnAnimation();
    }
}
