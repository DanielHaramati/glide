package com.glide.phone;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.Mac;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * The encrypted connection to Glide on the PC. Plain Java without Android, so test/LinkTest.java can try it on the PC.
 * There is no certificate authority: the PC is recognised by the fingerprint of its key, which is learned once, with the code.
 */
public final class Link {
    public interface Ear {
        void json(JSONObject m);
        void picture(int n, int x0, int y0, int x1, int y1, byte[] b, int from, int length);
        /** What the PC plays: see Sound.put. */
        void sound(byte[] b);
        void closed(String why);
    }

    /** The PC answered, and said no. */
    public static final class Refused extends IOException {
        public final String why;
        public Refused(String why) { super(why); this.why = why; }
    }

    public static final int PORT = 47800;
    private static final int BIGGEST = 16 * 1024 * 1024;
    public final String host;
    /** Fingerprint of the key the PC really showed. */
    public final String key;
    private final SSLSocket socket;
    private final DataInputStream in;
    private final OutputStream out;
    private final BlockingQueue<byte[]> queue = new LinkedBlockingQueue<>(400);
    private volatile boolean closed;

    private Link(String host, String key, SSLSocket s) throws IOException {
        this.host = host;
        this.key = key;
        socket = s;
        in = new DataInputStream(new BufferedInputStream(s.getInputStream(), 65536));
        out = s.getOutputStream();
    }

    /** key: the fingerprint it must have, or null while pairing (the code then proves who it is). */
    public static Link open(String host, int port, final String key, int ms) throws IOException {
        final AtomicReference<String> seen = new AtomicReference<>();
        Socket plain = new Socket();
        try {
            plain.setTcpNoDelay(true);
            plain.connect(new InetSocketAddress(host, port), ms);
            plain.setSoTimeout(ms + 3000);
            SSLContext c = SSLContext.getInstance("TLS");
            c.init(null, new TrustManager[] {new X509TrustManager() {
                @Override public void checkClientTrusted(X509Certificate[] x, String a) throws CertificateException { throw new CertificateException("not a server"); }
                @Override public void checkServerTrusted(X509Certificate[] x, String a) throws CertificateException {
                    if (x == null || x.length == 0) throw new CertificateException("no key");
                    String is;
                    try { is = hex(MessageDigest.getInstance("SHA-256").digest(x[0].getEncoded())); }
                    catch (java.security.NoSuchAlgorithmException e) { throw new CertificateException(e); }
                    if (key != null && !key.equals(is)) throw new CertificateException("another PC, or somebody in between");
                    seen.set(is);
                }
                @Override public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
            }}, new SecureRandom());
            SSLSocket s = (SSLSocket) c.getSocketFactory().createSocket(plain, host, port, true);
            s.startHandshake();
            if (seen.get() == null) throw new IOException("the PC showed no key");
            return new Link(host, seen.get(), s);
        } catch (IOException e) {
            close(plain);
            throw e;
        } catch (Exception e) {
            close(plain);
            throw new IOException(e);
        }
    }

    /** Tries all addresses at once; the first that answers with the right key wins. Null when none did. */
    public static Link any(List<String> hosts, final int port, final String key, final int ms) {
        final AtomicReference<Link> won = new AtomicReference<>();
        final CountDownLatch over = new CountDownLatch(1);
        final java.util.concurrent.atomic.AtomicInteger left = new java.util.concurrent.atomic.AtomicInteger(hosts.size());
        if (hosts.isEmpty()) return null;
        for (final String h : new ArrayList<>(hosts)) {
            Thread t = new Thread(() -> {
                try {
                    Link l = open(h, port, key, ms);
                    if (won.compareAndSet(null, l)) over.countDown(); else l.close();
                } catch (IOException | RuntimeException e) {
                    // that address is not it
                } finally {
                    if (left.decrementAndGet() == 0) over.countDown();
                }
            }, "try " + h);
            t.setDaemon(true);
            t.start();
        }
        try { over.await(2L * ms + 4000, TimeUnit.MILLISECONDS); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        Link l = won.get();
        if (l == null && !won.compareAndSet(null, CLOSED)) l = won.get();       // too late ones close themselves
        return l;
    }
    private static final Link CLOSED = new Link();
    private Link() { host = ""; key = ""; socket = null; in = null; out = null; closed = true; }

    // -- who are you ------------------------------------------------------------------
    /** Returns {id, token}. Slow on purpose (a second or so): that is what protects a short code. */
    public JSONObject pair(String code, String name) throws IOException {
        try {
            byte[] r = new byte[16];
            new SecureRandom().nextBytes(r);
            String nonce = hex(r);
            byte[] k = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256").generateSecret(new PBEKeySpec(clean(code).toCharArray(), "glide-pair".getBytes(StandardCharsets.UTF_8), 200000, 256)).getEncoded();
            write(new JSONObject().put("t", "pair").put("name", name).put("nonce", nonce).put("proof", sign(k, "phone|" + key + "|" + nonce)));
            JSONObject a = answer("paired");
            if (!MessageDigest.isEqual(sign(k, "pc|" + key + "|" + nonce).getBytes(StandardCharsets.UTF_8), a.optString("proof").getBytes(StandardCharsets.UTF_8))) throw new Refused("fake");
            return a;
        } catch (java.security.GeneralSecurityException | JSONException e) {
            throw new IOException(e);
        }
    }

    public JSONObject hello(String id, String token) throws IOException {
        try { write(new JSONObject().put("t", "hello").put("id", id).put("token", token)); } catch (JSONException e) { throw new IOException(e); }
        return answer("ok");
    }

    /** The first message after pair() or hello(). */
    public JSONObject answer(String want) throws IOException {
        int n = in.readInt();
        if (n < 1 || n > 65536 || in.readByte() != 'J') throw new IOException("that is not Glide");
        byte[] b = new byte[n - 1];
        in.readFully(b);
        try {
            JSONObject m = new JSONObject(new String(b, StandardCharsets.UTF_8));
            if (m.optString("t").equals("no")) throw new Refused(m.optString("why"));
            if (!m.optString("t").equals(want)) throw new IOException("unexpected answer");
            return m;
        } catch (JSONException e) {
            throw new IOException(e);
        }
    }

    // -- talking --------------------------------------------------------------------------
    /** From now on everything that arrives goes to ear, on a thread of its own. */
    public void start(final Ear ear) throws IOException {
        socket.setSoTimeout(10000);
        Thread w = new Thread(() -> {
            try {
                byte[] ping = frame('J', "{\"t\":\"ping\"}".getBytes(StandardCharsets.UTF_8), -1);
                long next = System.nanoTime();
                while (!closed) {
                    byte[] b = queue.poll(1, TimeUnit.SECONDS);
                    if (b != null) out.write(b);
                    // by the clock, not only when idle: the answers are what shows that the PC is still there
                    if (System.nanoTime() >= next) { out.write(ping); next = System.nanoTime() + 3_000_000_000L; }
                }
            } catch (IOException | InterruptedException e) {
                close();
            }
        }, "glide-write");
        w.setDaemon(true);
        w.start();
        Thread r = new Thread(() -> {
            String why = "";
            try {
                while (!closed) {
                    int n = in.readInt();
                    if (n < 1 || n > BIGGEST) throw new IOException("bad message");
                    byte kind = in.readByte();
                    byte[] b = new byte[n - 1];
                    in.readFully(b);
                    if (kind == 'J') {
                        JSONObject m = new JSONObject(new String(b, StandardCharsets.UTF_8));
                        if (m.optString("t").equals("gone")) why = "gone";
                        ear.json(m);
                    } else if (kind == 'V' && b.length > 12) {
                        ear.picture(int4(b, 0), int2(b, 4), int2(b, 6), int2(b, 8), int2(b, 10), b, 12, b.length - 12);
                    } else if (kind == 'S' && b.length > 0) {
                        ear.sound(b);
                    }
                }
            } catch (IOException | JSONException e) {
                // closed below
            }
            close();
            ear.closed(why);
        }, "glide-read");
        r.setDaemon(true);
        r.start();
    }

    public void send(JSONObject m) { put(frame('J', m.toString().getBytes(StandardCharsets.UTF_8), -1)); }

    /** 16 bit, 16000 a second, one channel. */
    public void sound(byte[] pcm, int length) { put(frame('A', pcm, length)); }

    private void put(byte[] b) {
        if (!closed && !queue.offer(b)) close();        // 400 messages behind: the line is dead
    }

    private void write(JSONObject m) throws IOException { out.write(frame('J', m.toString().getBytes(StandardCharsets.UTF_8), -1)); }

    public boolean open() { return !closed; }

    public void close() {
        closed = true;
        close(socket);
    }

    private static void close(Socket s) {
        if (s == null) return;
        // closing an encrypted socket writes to it, which Android does not allow on the main thread
        Thread t = new Thread(() -> { try { s.close(); } catch (IOException e) { /* gone anyway */ } });
        t.setDaemon(true);
        t.start();
    }

    // -- small things ------------------------------------------------------------------------
    private static byte[] frame(char kind, byte[] b, int length) {
        int n = length < 0 ? b.length : length;
        byte[] f = new byte[n + 5];
        int k = n + 1;
        f[0] = (byte) (k >> 24); f[1] = (byte) (k >> 16); f[2] = (byte) (k >> 8); f[3] = (byte) k; f[4] = (byte) kind;
        System.arraycopy(b, 0, f, 5, n);
        return f;
    }
    private static int int2(byte[] b, int i) { return (b[i] & 255) << 8 | b[i + 1] & 255; }
    private static int int4(byte[] b, int i) { return int2(b, i) << 16 | int2(b, i + 2); }
    /** What was typed as a code, without dashes and spaces and in capitals. */
    public static String clean(String code) { return code.toUpperCase(java.util.Locale.ROOT).replaceAll("[^A-Z0-9]", ""); }
    private static String sign(byte[] key, String s) throws java.security.GeneralSecurityException {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(key, "HmacSHA256"));
        return hex(m.doFinal(s.getBytes(StandardCharsets.UTF_8)));
    }
    private static String hex(byte[] b) {
        StringBuilder s = new StringBuilder();
        for (byte x : b) s.append(Character.forDigit(x >> 4 & 15, 16)).append(Character.forDigit(x & 15, 16));
        return s.toString();
    }
}
