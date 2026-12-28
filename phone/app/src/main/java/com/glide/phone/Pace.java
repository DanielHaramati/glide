package com.glide.phone;

/**
 * How much sound to keep in hand. Little, so it goes with the picture; more on a line that stutters, and less again when it has calmed down.
 * All in packets of 20 ms. Plain Java without Android, so test/PaceTest.java can try it on the PC.
 */
final class Pace {
    static final int FRAME = 20, LEAST = 60, MOST = 500, LOOK = 3000, CALM = 7;
    private final int below;            // ms that the phone's own buffer holds
    int target = 100;
    private boolean filling = true;
    private int least = Integer.MAX_VALUE, calm;
    private long since;

    Pace(int below) { this.below = below; }

    /** May the next one be played, with so many waiting? */
    boolean ready(int waiting, long now) {
        if (!filling) return true;
        if (waiting * FRAME < target) return false;
        filling = false; least = Integer.MAX_VALUE; since = now;
        return true;
    }
    boolean resting() { return filling; }
    /** Nothing came in time: the line stutters. */
    void dry() { if (filling) return; filling = true; calm = 0; target = Math.min(MOST, target + 60); }
    /** The PC has gone quiet. Nothing is late. */
    void end() { filling = true; }

    /** How many to leave out now, because more is waiting than was needed for a while. */
    int drop(int waiting, long now) {
        least = Math.min(least, waiting);
        if (waiting * FRAME > 1500) { least = Integer.MAX_VALUE; since = now; return waiting - Math.max(1, target / FRAME); }      // a whole heap at once, after the line hung
        if (now - since < LOOK) return 0;
        int much = least * FRAME + below - target, out = much >= 60 ? Math.min(least, much / FRAME) : 0;
        least = Integer.MAX_VALUE; since = now;
        if (++calm >= CALM) { calm = 0; target = Math.max(LEAST, target - 20); }
        return out;
    }
}
