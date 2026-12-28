package com.glide.phone;

import java.util.*;

/** Plays pretend sound over pretend lines, with the same loop as Sound.run and a clock of its own. tests/test_sound.py runs it. */
public class PaceTest {
    static int bad = 0;
    static void is(String what, boolean ok) { if (!ok) bad++; System.out.println((ok ? "ok   " : "FAIL ") + what); }

    /** What came of one line: silent holes, packets left out, and how old the sound was at the end (ms). */
    static int[] play(int secs, int below, java.util.function.IntUnaryOperator late, double drift) {
        Pace p = new Pace(below);
        ArrayDeque<Double> q = new ArrayDeque<>();              // when each packet was recorded
        TreeMap<Double, Double> way = new TreeMap<>();
        double arrived = 0;
        for (int i = 0; i < secs * 50; i++) { double made = i * 20 * drift; arrived = Math.max(arrived + 0.001, made + late.applyAsInt(i)); way.put(arrived, made); }        // one after the other, like TCP
        int holes = 0, lost = 0; double until = 0, age = 0;            // until: when the phone's own buffer runs dry
        Double next = null; double waited = -1;
        for (double t = 0; t < secs * 1000; t++) {
            while (!way.isEmpty() && way.firstKey() <= t) q.add(way.pollFirstEntry().getValue());
            if (until - t > below - 20) continue;           // write() blocks while it is full
            if (next == null) next = q.poll();
            if (next == null) { if (waited < 0) waited = t; if (t - waited > below + 10 && !p.resting()) { p.dry(); holes++; } continue; }
            waited = -1;
            if (!p.ready(q.size() + 1, (long) t)) continue;
            for (int n = p.drop(q.size(), (long) t); n > 0 && !q.isEmpty(); n--) { next = q.poll(); lost++; }
            until = Math.max(until, t) + 20; age = until - next; next = null;
        }
        return new int[] {holes, lost, (int) age, p.target};
    }
    public static void main(String[] a) {
        Random r = new Random(5);
        int[] v = play(120, 60, i -> 8 + r.nextInt(8), 1);
        is("home: no holes, " + v[2] + " ms old", v[0] == 0 && v[2] <= 160);
        v = play(120, 60, i -> 40 + (i % 50 < 9 ? 180 : r.nextInt(30)), 1);
        is("mobile with hiccups of 180 ms: " + v[0] + " holes in 2 minutes, " + v[2] + " ms old", v[0] <= 4 && v[2] <= 500);
        v = play(60, 60, i -> i >= 500 && i < 600 ? 2000 - (i - 500) * 20 + 10 : 10, 1);
        is("line hangs for 2 s once: " + v[2] + " ms old afterwards, " + v[1] + " left out", v[0] >= 1 && v[2] <= 260);
        v = play(1200, 60, i -> 10, .9999);           // the PC's clock is a little faster than the phone's
        is("20 minutes with clocks that differ: " + v[2] + " ms old, " + v[0] + " holes", v[2] <= 220 && v[0] == 0);
        Pace p = new Pace(40);
        is("a short sound waits for a little company", !p.ready(1, 0) && p.ready(5, 40) && p.ready(1, 60));
        int was = p.target; p.end(); p.dry();
        is("silence is not a bad line", p.target == was && p.resting());
        if (bad > 0) System.exit(1);
    }
}
