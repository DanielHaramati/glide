package com.glide.phone;

import android.annotation.SuppressLint;
import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.os.Process;
import org.json.JSONException;
import org.json.JSONObject;

/** One stretch of talking: from pressing the button until letting go. The sound is not kept anywhere, it only goes to the PC. */
final class Mic extends Thread {
    interface Level { void level(float v); }
    private static final int RATE = 16000, BLOCK = 1024;
    private final Link link;
    private final Level level;
    private final Mic before;
    private volatile boolean stopping;
    /** Glide's own voice is coming out of the phone: send silence, or it would obey itself. */
    volatile boolean deaf;
    volatile boolean broken;

    Mic(Link link, Mic before, Level level) { super("glide-mic"); this.link = link; this.before = before; this.level = level; }

    private boolean held = true, begun;
    /** They tapped instead of holding: it goes on until the next tap, and pauses end a sentence. */
    synchronized void stay() { held = false; if (begun) say(); }
    private synchronized void say() { begun = true; link.send(talk(true).tap("held", held)); }
    void end() { stopping = true; }

    @SuppressLint("MissingPermission")      // MainActivity asks before it makes one
    @Override public void run() {
        Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO);
        if (before != null) try { before.join(600); } catch (InterruptedException e) { return; }
        say();
        AudioRecord r = null;
        try {
            int least = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            r = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(least, BLOCK * 8));
            if (r.getState() != AudioRecord.STATE_INITIALIZED) { broken = true; return; }
            r.startRecording();
            byte[] b = new byte[BLOCK];
            long last = 0;
            while (link.open()) {
                if (stopping && last == 0) last = System.nanoTime() + 140_000_000L;        // the end of the last word is still on its way
                if (last != 0 && System.nanoTime() > last) break;
                int n = r.read(b, 0, BLOCK);
                if (n <= 0) { broken = n < 0; if (n < 0) break; continue; }
                if (deaf) java.util.Arrays.fill(b, (byte) 0);
                link.sound(b, n);
                long sum = 0;
                for (int i = 0; i + 1 < n; i += 2) { int v = (short) (b[i] & 255 | b[i + 1] << 8); sum += (long) v * v; }
                level.level((float) Math.min(1, Math.sqrt(sum / (n / 2.0)) / 32768 * 12));
            }
        } catch (RuntimeException e) {
            broken = true;
        } finally {
            if (r != null) { try { r.stop(); } catch (IllegalStateException e) { /* never started */ } r.release(); }
            link.send(talk(false));
            level.level(broken ? -1 : 0);
        }
    }

    private static Msg talk(boolean on) { return new Msg("talk").tap("on", on); }

    /** A message, without the checked exception that org.json has for every value. */
    static final class Msg extends JSONObject {
        Msg(String t) { tap("t", t); }
        Msg tap(String k, Object v) {
            try { put(k, v); } catch (JSONException e) { throw new IllegalArgumentException(e); }
            return this;
        }
    }
}
