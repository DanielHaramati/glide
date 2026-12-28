import com.glide.phone.Gestures;
import java.util.*;

/** Fingers in, meanings out. */
public class GesturesTest {
    static List<String> got = new ArrayList<>();
    static Gestures g(boolean pointer) {
        got.clear();
        Gestures g = new Gestures(new Gestures.Out() {
            public void tap(float x, float y, boolean r) { got.add((r ? "right " : "tap ") + (int) x + "," + (int) y); }
            public void grab(float x, float y) { got.add("grab " + (int) x + "," + (int) y); }
            public void drag(float x, float y, float dx, float dy) { got.add("drag " + (int) x + "," + (int) y); }
            public void drop() { got.add("drop"); }
            public void held() { got.add("held"); }
            public void point(float dx, float dy) { got.add("point " + (int) dx + "," + (int) dy); }
            public void slide(float x, float y, float dx, float dy) { got.add("slide " + (int) dx + "," + (int) dy); }
            public void scroll(float x, float y, float dx, float dy) { got.add("scroll " + (int) dx + "," + (int) dy); }
            public void pinch(float x, float y, float dx, float dy, float by) { got.add("pinch " + Math.round(by * 100)); }
        }, 10);
        g.pointer = pointer;
        return g;
    }
    static int bad = 0;
    static void is(String what, String... want) {
        boolean ok = got.equals(Arrays.asList(want));
        if (!ok) bad++;
        System.out.println((ok ? "ok   " : "FAIL ") + what + (ok ? "" : " got " + got));
    }
    public static void main(String[] a) {
        Gestures g = g(false);
        g.down(50, 50, 0); g.move(53, 52, 40); g.up(90); is("tap", "tap 50,50");
        g.down(60, 55, 200); g.up(260); is("double tap hits the same spot", "tap 50,50", "tap 50,50");
        g = g(false); g.down(50, 50, 0); g.up(50); g.down(200, 50, 120); g.up(160); is("two quick taps far apart", "tap 50,50", "tap 200,50");
        g = g(false); g.down(50, 50, 0); g.hold(380); g.up(600); is("hold = right click", "held", "right 50,50");
        g = g(false); g.down(50, 50, 0); g.hold(380); g.move(55, 50, 420); g.move(80, 50, 450); g.move(120, 60, 470); g.up(500); is("hold and slide = drag", "held", "grab 50,50", "drag 80,50", "drag 120,60", "drop");
        g = g(false); g.down(50, 50, 0); g.hold(380); g.move(80, 50, 450); g.second(80, 50, 300, 300); g.move(90, 50, 300, 300); g.lift(500); g.up(520); is("a second finger does not break a drag", "held", "grab 50,50", "drag 80,50", "drag 90,50", "drop");
        g = g(false); g.down(50, 50, 0); g.move(50, 80, 30); g.move(50, 100, 50); g.hold(400); g.up(420); is("slide", "slide 0,30", "slide 0,20");
        g = g(false); g.down(50, 50, 0); g.hold(380); g.move(90, 50, 450); g.cancel(); is("a drag that is taken away is let go", "held", "grab 50,50", "drag 90,50", "drop");
        g = g(false); g.down(100, 100, 0); g.second(100, 100, 200, 100); g.move(80, 100, 220, 100); g.move(60, 100, 240, 100); g.lift(300); g.move(60, 140, 320); g.up(400); is("pinch, and the finger that stays does nothing", "pinch 129");
        g = g(false); g.down(100, 100, 0); g.second(100, 100, 200, 100); g.move(100, 120, 200, 120); g.move(100, 150, 200, 150); g.lift(300); g.up(310); is("two fingers scroll", "scroll 0,30");
        g = g(true); g.down(100, 100, 0); g.second(100, 100, 200, 100); g.lift(120); g.up(130); is("two finger tap = right click", "right 150,100");
        g = g(true); g.down(50, 50, 0); g.move(70, 50, 30); g.move(75, 55, 50); g.up(80); is("pointer moves", "point 20,0", "point 5,5");
        g = g(true); g.down(50, 50, 0); g.up(60); g.down(300, 300, 150); g.move(330, 300, 200); g.up(260); is("tap and slide = drag", "tap 50,50", "grab 300,300", "drag 330,300", "drop");
        g = g(true); g.down(50, 50, 0); g.up(60); g.down(300, 300, 150); g.up(200); is("double tap with the pointer", "tap 50,50", "tap 300,300");
        g = g(false); g.down(50, 50, 0); g.up(400); is("held without being told the time", "held", "right 50,50");
        if (bad > 0) System.exit(1);
    }
}
