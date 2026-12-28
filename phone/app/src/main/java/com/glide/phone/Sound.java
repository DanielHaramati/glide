package com.glide.phone;

import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioTrack;
import android.media.MediaCodec;
import android.media.MediaFormat;
import android.os.Process;
import android.os.SystemClock;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

/** Plays what the PC plays. One for each connection. */
final class Sound extends Thread {
    interface Tell { void first(); void failed(boolean unpacking); }
    static final AudioAttributes KIND = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build();
    private static final int RATE = 48000, BIGGEST = 960 * 4;
    /** What an Opus file would begin with: version 1, 2 channels, 312 samples to skip, 48000. The same as Opus in glide/sound.py makes. */
    private static final byte[] HEAD = {'O', 'p', 'u', 's', 'H', 'e', 'a', 'd', 1, 2, 0x38, 1, (byte) 0x80, (byte) 0xBB, 0, 0, 0, 0, 0};
    private final BlockingQueue<byte[]> queue = new LinkedBlockingQueue<>(400);
    private final Tell tell;
    private final byte form;            // 0: Opus, 1: not packed
    private volatile boolean over;
    private volatile float volume = 1;
    private MediaCodec codec;
    private long at;

    Sound(boolean plain, Tell tell) { super("glide-sound"); setDaemon(true); this.tell = tell; form = (byte) (plain ? 1 : 0); }

    /** One message as it came: 1 byte (1: not packed), then 20 ms of sound; nothing after it: the PC went quiet. */
    void put(byte[] b) { if (!over && b[0] == form /* the last of the other kind may still be on its way */ && !queue.offer(b)) { queue.clear(); queue.offer(b); } }
    /** 0 to 1. At once, also for what is already waiting. */
    void volume(float v) { volume = v; }
    void end() { over = true; interrupt(); }

    @Override public void run() {
        Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO);
        AudioTrack track = null;
        boolean opus = false;
        try {
            byte[] b = queue.take();            // nothing is opened before there is something to hear
            while (b.length <= 1) b = queue.take();
            AudioFormat f = new AudioFormat.Builder().setSampleRate(RATE).setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build();
            int size = Math.max(BIGGEST * 2, AudioTrack.getMinBufferSize(RATE, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT));
            track = new AudioTrack.Builder().setAudioAttributes(KIND).setAudioFormat(f).setBufferSizeInBytes(size).setTransferMode(AudioTrack.MODE_STREAM).setPerformanceMode(AudioTrack.PERFORMANCE_MODE_LOW_LATENCY).build();
            if (track.getState() != AudioTrack.STATE_INITIALIZED) throw new IllegalStateException("no sound");
            int holds = track.getBufferSizeInFrames() * 1000 / RATE;
            Pace pace = new Pace(holds);
            byte[] pcm = new byte[BIGGEST * 8];
            float loud = volume;
            track.setVolume(loud); track.play(); tell.first();
            byte[] next = b;
            while (!over) {
                if (volume != loud) track.setVolume(loud = volume);
                if (next == null) next = queue.poll(pace.resting() ? 500 : holds + 10, TimeUnit.MILLISECONDS);
                if (next == null) { pace.dry(); continue; }
                if (next.length <= 1) { pace.end(); next = null; continue; }
                long now = SystemClock.elapsedRealtime();
                if (!pace.ready(queue.size() + 1, now)) { Thread.sleep(5); continue; }
                for (int n = pace.drop(queue.size(), now); n > 0 && !queue.isEmpty() && queue.peek().length > 1; n--) next = queue.take();
                opus = next[0] == 0;
                int n = opus ? unpack(next, pcm) : plain(next, pcm);
                opus = false;           // from here on it is not the decoder's fault
                for (int i = 0; i < n && !over; ) {
                    int k = track.write(pcm, i, n - i);
                    if (k < 0) throw new IllegalStateException("sound stopped: " + k);
                    i += k;
                }
                next = null;
            }
        } catch (InterruptedException e) {
            // end()
        } catch (IOException | RuntimeException e) {
            if (!over) { over = true; tell.failed(opus); }
        } finally {
            over = true;
            if (track != null) { try { track.pause(); track.flush(); } catch (IllegalStateException e) { /* never played */ } track.release(); }
            if (codec != null) { try { codec.stop(); } catch (IllegalStateException e) { /* it had failed */ } codec.release(); }
        }
    }

    private static int plain(byte[] b, byte[] pcm) { int n = Math.min(b.length - 1, pcm.length) & ~3; System.arraycopy(b, 1, pcm, 0, n); return n; }

    /** One packet in, and out comes what is ready: usually the same one, sometimes the one before. */
    private int unpack(byte[] b, byte[] pcm) throws IOException {
        if (codec == null) {
            MediaFormat f = MediaFormat.createAudioFormat(MediaFormat.MIMETYPE_AUDIO_OPUS, RATE, 2);
            f.setByteBuffer("csd-0", ByteBuffer.wrap(HEAD));
            f.setByteBuffer("csd-1", nanos(312 * 1_000_000_000L / RATE)); f.setByteBuffer("csd-2", nanos(80_000_000L));
            codec = MediaCodec.createDecoderByType(MediaFormat.MIMETYPE_AUDIO_OPUS);
            codec.configure(f, null, null, 0); codec.start();
        }
        int i = codec.dequeueInputBuffer(200_000);
        if (i < 0) throw new IllegalStateException("the decoder hangs");
        ByteBuffer in = codec.getInputBuffer(i);
        in.clear(); in.put(b, 1, b.length - 1);
        codec.queueInputBuffer(i, 0, b.length - 1, at, 0); at += Pace.FRAME * 1000L;
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        int n = 0;
        for (long wait = 8000; ; ) {
            int o = codec.dequeueOutputBuffer(info, wait);
            if (o == MediaCodec.INFO_TRY_AGAIN_LATER) return n;
            if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                MediaFormat f = codec.getOutputFormat();
                if (f.getInteger(MediaFormat.KEY_SAMPLE_RATE) != RATE || f.getInteger(MediaFormat.KEY_CHANNEL_COUNT) != 2) throw new IllegalStateException("unexpected sound");
            }
            if (o < 0) continue;
            ByteBuffer out = codec.getOutputBuffer(o);
            int k = Math.min(info.size, pcm.length - n) & ~3;
            if (out != null && k > 0) { out.position(info.offset); out.get(pcm, n, k); n += k; }
            codec.releaseOutputBuffer(o, false);
            wait = 0;
        }
    }
    private static ByteBuffer nanos(long v) { ByteBuffer b = ByteBuffer.allocateDirect(8).order(ByteOrder.nativeOrder()); b.putLong(v); b.flip(); return b; }
}
