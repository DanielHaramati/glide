import com.glide.phone.*;
import java.util.*;
import java.util.concurrent.*;
import org.json.JSONObject;

/** The app's own connection code against the real server (tests/test_remote.py starts both). args: port, code. Prints one line per check. */
public class LinkTest {
    static int bad = 0;
    static void is(String what, boolean ok) { if (!ok) bad++; System.out.println((ok ? "ok   " : "FAIL ") + what); }
    static JSONObject m(String s) { return new JSONObject(s); }
    public static void main(String[] a) throws Exception {
        int port = Integer.parseInt(a[0]);
        String code = a[1];
        Link l = Link.open("127.0.0.1", port, null, 3000);
        try { l.pair("AAAA-AAAA", "Nobody"); is("wrong code is refused", false); } catch (Link.Refused e) { is("wrong code is refused", e.why.equals("code")); }
        l = Link.open("127.0.0.1", port, null, 3000);
        JSONObject p = l.pair(code.substring(0, 4).toLowerCase() + " " + code.substring(4), "Test phone");
        String id = p.getString("id"), token = p.getString("token");
        is("paired", token.length() == 64);
        JSONObject ok = l.answer("ok");
        is("let in right after pairing", ok.getInt("w") > 0 && ok.has("pc"));
        l.close();
        try { Link.open("127.0.0.1", port, null, 3000).pair(code, "Second"); is("a code works once", false); } catch (Link.Refused e) { is("a code works once", true); }
        try { Link.open("127.0.0.1", port, "00" + l.key.substring(2), 3000); is("another PC is not trusted", false); } catch (java.io.IOException e) { is("another PC is not trusted", true); }
        try { Link.open("127.0.0.1", port, l.key, 3000).hello(id, "0" + token.substring(1) + "x"); is("wrong secret is refused", false); } catch (Link.Refused e) { is("wrong secret is refused", e.why.equals("unknown")); }
        long t = System.nanoTime();
        final Link k = Link.any(Arrays.asList("127.0.0.9", "127.0.0.1", "10.255.255.1"), port, l.key, 2000);
        is("finds the right address (" + (System.nanoTime() - t) / 1000000 + " ms)", k != null && k.host.startsWith("127.0.0."));
        k.hello(id, token);
        final BlockingQueue<String> in = new LinkedBlockingQueue<>();
        final BlockingQueue<int[]> pics = new LinkedBlockingQueue<>();
        final BlockingQueue<byte[]> heard = new LinkedBlockingQueue<>();
        final CountDownLatch shut = new CountDownLatch(1);
        k.start(new Link.Ear() {
            public void json(JSONObject o) { if (!o.optString("t").equals("at") && !o.optString("t").equals("pong")) in.add(o.toString()); }
            public void picture(int n, int x0, int y0, int x1, int y1, byte[] b, int from, int length) {
                pics.add(new int[] {n, x0, y0, x1, y1, length, b[from] & 255, b[from + 1] & 255});
                k.send(m("{t:got}").put("n", n));
            }
            public void sound(byte[] b) { heard.add(b); }
            public void closed(String why) { shut.countDown(); }
        });
        k.send(m("{t:view,on:true,w:1080}"));
        int[] q = pics.poll(5, TimeUnit.SECONDS);
        is("picture of the whole screen", q != null && q[1] == 0 && q[2] == 0 && q[6] == 0xFF && q[7] == 0xD8);
        k.send(m("{t:view,on:true,w:1080,x0:0.5,y0:0.5,x1:0.75,y1:0.75}"));
        boolean part = false;
        for (int i = 0; i < 20 && !part; i++) { q = pics.poll(3, TimeUnit.SECONDS); part = q != null && q[1] > 0 && q[3] < 2000 && q[3] > q[1]; }
        is("zoomed in: only that part", part);
        k.send(m("{t:click,x:100,y:200}")); k.send(m("{t:down,x:10,y:10}")); k.send(m("{t:move,x:20,y:30}")); k.send(m("{t:up,x:20,y:30}"));
        k.send(m("{t:key,key:'ctrl+c'}")); k.send(m("{t:type}").put("text", "שלום a\uD83D\uDE42\n"));
        k.send(m("{t:nonsense}")); k.send(m("{t:click,x:oops,y:1}"));
        k.send(m("{t:ask,text:'open notepad'}"));
        k.send(m("{t:talk,on:true,held:true}"));
        byte[] pcm = java.nio.file.Files.readAllBytes(java.nio.file.Paths.get(a[2]));
        for (int i = 44; i < pcm.length; i += 1024) { byte[] b = Arrays.copyOfRange(pcm, i, Math.min(pcm.length, i + 1024)); k.sound(b, b.length); Thread.sleep(4); }
        k.send(m("{t:talk,on:false}"));
        String words = "";
        for (int i = 0; i < 40; i++) { String s = in.poll(15, TimeUnit.SECONDS); if (s == null) break; JSONObject o = m(s); if (o.optString("t").equals("words")) { words = o.getString("text"); if (o.optBoolean("end")) break; } }
        is("the words come back: " + words, !words.isEmpty());
        k.send(m("{t:sound,on:true,as:opus}"));
        byte[] s1 = heard.poll(5, TimeUnit.SECONDS);
        is("the PC's sound arrives", s1 != null && s1.length > 1 && s1[0] == 0);
        k.send(m("{t:down,x:5,y:5}"));      // and then the line breaks with the button down
        Thread.sleep(300);
        k.close();
        is("closing is noticed", shut.await(3, TimeUnit.SECONDS));
        Thread.sleep(500);
        List<Finder.Pc> f = Finder.look(port, null, 700);
        System.out.println("info found on the network: " + f.size());
        if (bad > 0) System.exit(1);
    }
}
