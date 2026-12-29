package com.glide.phone;

import android.Manifest;
import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import android.text.InputFilter;
import android.text.InputType;
import android.text.method.ScrollingMovementMethod;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.PopupMenu;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;
import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/** The whole app: the PC's screen, Glide's answers, and the button to talk. */
public final class MainActivity extends Activity implements ScreenView.Pc, MicButton.Talk {
    private static final int NIGHT = 0xFF160A1C, RAISED = 0xFF2B1734, SOFT = 0xFFB9A3C2, LINE = 0x33FFFFFF, GOOD = 0xFF5BE3A4;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService decoder = Executors.newSingleThreadExecutor();
    private final ScreenView.Pictures wholes = new ScreenView.Pictures(), parts = new ScreenView.Pictures();
    private SharedPreferences saved;
    private float dp;

    private LinearLayout main, column, bar, keysPanel, yesNo;
    private ScrollView door;
    private LinearLayout nap;
    private ScreenView screen;
    private MicButton mic;
    private TextView status, words, answer, doorNote, found, doorGo, napName, napNote, napGo, modeName, askButton, typeButton;
    private ImageView modeIcon, soundButton;
    private View card, dot;
    private EditText line, code, address;
    private final Map<String, TextView> mods = new LinkedHashMap<>();
    private final Set<String> held = new LinkedHashSet<>();

    private volatile Link link;
    private volatile int round;         // every new try to connect has its own number; older ones give up by themselves
    private boolean seen;
    private boolean dormant;            // the PC is there, Glide is closed, and it waits to be woken
    private boolean wanted;             // wake it as soon as the PC answers
    private long waking;                // since when it is starting; 0 = it is not
    private static final long LONG = 90_000;
    private Mic talking;
    private volatile String waiting = "";        // yesno or text: Glide asked something
    private String title = "", doing = "idle";
    private TextToSpeech voice;
    private boolean voiceReady;
    private volatile Sound sound;       // what the PC plays, while it is on
    private boolean plain, lent, talks, reads;      // Opus does not work here; another app has the loudspeaker for a moment; the button is held; an answer is read aloud
    private AudioFocusRequest focus;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        saved = getSharedPreferences("glide", MODE_PRIVATE);
        dp = getResources().getDisplayMetrics().density;
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(NIGHT);
        root.setFitsSystemWindows(true);
        buildMain();
        buildDoor();
        buildNap();
        root.addView(main, new FrameLayout.LayoutParams(-1, -1));
        root.addView(nap, new FrameLayout.LayoutParams(-1, -1));
        root.addView(door, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        turn(getResources().getConfiguration());
        screen.fingers.pointer = saved.getBoolean("pointer", false);
        mode();
        if (saved.getBoolean("speak", false)) voice();
        setVolumeControlStream(AudioManager.STREAM_MUSIC);
        if (b == null) asked(getIntent());
    }
    @Override protected void onNewIntent(Intent i) { super.onNewIntent(i); asked(i); }
    /** The "Wake Glide" shortcut. Coming back from the list of recent apps repeats the old intent, and that must not wake anything. */
    private void asked(Intent i) {
        if (i == null || !"com.glide.phone.WAKE".equals(i.getAction()) || (i.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0 || !saved.contains("token")) return;
        if (link != null && !dormant) return;       // it is awake already
        wake();
    }

    @Override protected void onStart() { super.onStart(); seen = true; registerReceiver(unplugged, new IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY)); if (saved.contains("token")) connect(); else atDoor(null); }
    @Override protected void onStop() {
        super.onStop();
        seen = false; round++; dormant = wanted = false;
        unregisterReceiver(unplugged);
        quiet(); hush();
        if (voice != null) voice.stop();
        Link l = link; link = null;
        if (l != null) l.close();
        screen.live(false);
    }
    @Override protected void onDestroy() { super.onDestroy(); decoder.shutdown(); if (voice != null) voice.shutdown(); }
    @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); turn(c); }
    @Override public void onBackPressed() { if (keysPanel.getVisibility() == View.VISIBLE) keys(false); else super.onBackPressed(); }

    // -- looks ---------------------------------------------------------------------------------
    private int px(float v) { return Math.round(v * dp); }
    private GradientDrawable box(int color, float corner) { GradientDrawable d = new GradientDrawable(); d.setColor(color); d.setCornerRadius(corner * dp); return d; }
    private GradientDrawable sunset(float corner) { GradientDrawable d = new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[] {MicButton.PINK, MicButton.ROSE, MicButton.CORAL}); d.setCornerRadius(corner * dp); return d; }
    private RippleDrawable press(GradientDrawable d, float corner) { return new RippleDrawable(ColorStateList.valueOf(0x40FFFFFF), d, box(Color.WHITE, corner)); }
    private TextView text(String s, float size, int color) {
        TextView t = new TextView(this);
        t.setText(s); t.setTextSize(size); t.setTextColor(color); t.setTextDirection(View.TEXT_DIRECTION_FIRST_STRONG); t.setTextAlignment(View.TEXT_ALIGNMENT_GRAVITY);
        return t;
    }
    private TextView button(String s, boolean strong, Runnable go) {
        TextView t = text(s, 15, Color.WHITE);
        t.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        t.setGravity(Gravity.CENTER); t.setMinHeight(px(48)); t.setPadding(px(16), 0, px(16), 0);
        t.setBackground(press(strong ? sunset(14) : box(RAISED, 14), 14));
        t.setOnClickListener(v -> go.run());
        return t;
    }
    private static LinearLayout.LayoutParams lay(int w, int h, float weight, int l, int t, int r, int b) { LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(w, h, weight); p.setMargins(l, t, r, b); return p; }
    private EditText field(String hint) {
        EditText e = new EditText(this);
        e.setHint(hint); e.setHintTextColor(0x99B9A3C2); e.setTextColor(Color.WHITE); e.setTextSize(16);
        e.setPadding(px(16), px(12), px(16), px(12)); e.setMinHeight(px(50));
        GradientDrawable d = box(0xFF1E0F26, 14); d.setStroke(px(1), LINE); e.setBackground(d);
        return e;
    }

    private void buildMain() {
        main = new LinearLayout(this); column = new LinearLayout(this); column.setOrientation(LinearLayout.VERTICAL); bar = new LinearLayout(this);
        FrameLayout stage = new FrameLayout(this);
        screen = new ScreenView(this, this);
        stage.addView(screen, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout top = new LinearLayout(this);
        top.setGravity(Gravity.CENTER_VERTICAL); top.setPadding(px(12), px(6), px(14), px(6)); top.setBackground(box(0xCC160A1C, 14));
        dot = new View(this); dot.setBackground(box(SOFT, 4)); top.addView(dot, lay(px(8), px(8), 0, 0, 0, px(8), 0));
        status = text("", 13, SOFT); status.setMaxLines(2); top.addView(status);
        LinearLayout upper = new LinearLayout(this);
        upper.setGravity(Gravity.CENTER_VERTICAL); upper.addView(top, lay(-2, -2, 1, 0, 0, px(8), 0));
        soundButton = new ImageView(this); soundButton.setPadding(px(10), px(10), px(10), px(10)); soundButton.setBackground(press(box(0xCC160A1C, 14), 14)); soundButton.setVisibility(View.GONE);
        soundButton.setOnClickListener(v -> { boolean on = sound == null; saved.edit().putBoolean("sound", on).apply(); if (on) hear(); else { hush(); send(new Mic.Msg("sound").tap("on", false)); } hint(on ? "You hear what the PC plays" : "The PC's sound is off here"); });
        upper.addView(soundButton, new LinearLayout.LayoutParams(px(44), px(44)));
        FrameLayout.LayoutParams tp = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.START); tp.setMargins(px(10), px(10), px(10), 0);
        stage.addView(upper, tp);

        LinearLayout c = new LinearLayout(this);
        c.setOrientation(LinearLayout.VERTICAL); c.setPadding(px(18), px(14), px(18), px(14));
        GradientDrawable cd = box(0xF52B1734, 20); cd.setStroke(px(1), LINE); c.setBackground(cd);
        words = text("", 14, SOFT); words.setMaxLines(3); words.setEllipsize(android.text.TextUtils.TruncateAt.START);
        answer = text("", 17, Color.WHITE); answer.setMaxLines(9); answer.setMovementMethod(new ScrollingMovementMethod()); answer.setLineSpacing(0, 1.12f);
        c.addView(words, lay(-1, -2, 0, 0, 0, 0, 0)); c.addView(answer, lay(-1, -2, 0, 0, px(4), 0, 0));
        yesNo = new LinearLayout(this);
        yesNo.addView(button("Yes", true, () -> reply(true)), lay(0, -2, 1, 0, 0, px(10), 0)); yesNo.addView(button("No", false, () -> reply(false)), lay(0, -2, 1, 0, 0, 0, 0));
        c.addView(yesNo, lay(-1, -2, 0, 0, px(12), 0, 0));
        c.setOnClickListener(v -> { if (waiting.isEmpty()) say("", ""); });
        answer.setOnClickListener(v -> { if (waiting.isEmpty()) say("", ""); });
        card = c; card.setVisibility(View.GONE);
        FrameLayout.LayoutParams cp = new FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL); cp.setMargins(px(12), 0, px(12), px(10));
        stage.addView(card, cp);

        column.addView(stage, lay(-1, 0, 1, 0, 0, 0, 0));
        buildKeys();
        column.addView(keysPanel, lay(-1, -2, 0, 0, 0, 0, 0));

        bar.setGravity(Gravity.CENTER);
        bar.addView(small("Keys", R.drawable.ic_keys, () -> keys(keysPanel.getVisibility() != View.VISIBLE)));
        View m = small("Touch", R.drawable.ic_touch, () -> { screen.fingers.pointer = !screen.fingers.pointer; saved.edit().putBoolean("pointer", screen.fingers.pointer).apply(); mode(); hint(screen.fingers.pointer ? "Your finger moves the pointer. Tap to click" : "Tap where you want to click. Hold, then slide, to drag"); });
        modeIcon = (ImageView) ((ViewGroup) m).getChildAt(0); modeName = (TextView) ((ViewGroup) m).getChildAt(1);
        bar.addView(m);
        mic = new MicButton(this, this);
        bar.addView(mic, new LinearLayout.LayoutParams(px(112), px(112)));
        bar.addView(small("Stop", R.drawable.ic_stop, () -> { send(new Mic.Msg("stop")); if (voice != null) voice.stop(); }));
        View[] more = new View[1];
        more[0] = small("More", R.drawable.ic_more, () -> menu(more[0]));
        bar.addView(more[0]);
    }

    private View small(String name, int icon, Runnable go) {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL); l.setGravity(Gravity.CENTER);
        ImageView i = new ImageView(this); i.setImageResource(icon); l.addView(i, new LinearLayout.LayoutParams(px(26), px(26)));
        TextView t = text(name, 11, SOFT); t.setGravity(Gravity.CENTER); t.setSingleLine(); l.addView(t, lay(-2, -2, 0, 0, px(4), 0, 0));
        l.setBackground(new RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), null, box(Color.WHITE, 16)));
        l.setOnClickListener(v -> go.run()); l.setContentDescription(name);
        return l;
    }

    /** Upright: the buttons are below the picture. On its side: beside it. */
    private void turn(Configuration c) {
        boolean side = c.orientation == Configuration.ORIENTATION_LANDSCAPE;
        main.removeAllViews();
        main.setOrientation(side ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        bar.setOrientation(side ? LinearLayout.VERTICAL : LinearLayout.HORIZONTAL);
        for (int i = 0; i < bar.getChildCount(); i++) if (bar.getChildAt(i) != mic) bar.getChildAt(i).setLayoutParams(side ? lay(-1, 0, 1, 0, 0, 0, 0) : lay(0, px(64), 1, 0, 0, 0, 0));
        main.addView(column, side ? lay(0, -1, 1, 0, 0, 0, 0) : lay(-1, 0, 1, 0, 0, 0, 0));
        main.addView(bar, side ? lay(px(104), -1, 0, 0, 0, 0, 0) : lay(-1, px(120), 0, 0, 0, 0, 0));
        mic.setLayoutParams(side ? new LinearLayout.LayoutParams(px(104), px(104)) : new LinearLayout.LayoutParams(px(112), px(112)));
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController w = getWindow().getInsetsController();
            if (w != null) { if (side) { w.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE); w.hide(WindowInsets.Type.systemBars()); } else w.show(WindowInsets.Type.systemBars()); }
        }
    }
    private void mode() { boolean p = screen.fingers.pointer; modeIcon.setImageResource(p ? R.drawable.ic_pointer : R.drawable.ic_touch); modeName.setText(p ? "Pointer" : "Touch"); screen.invalidate(); }
    private void hint(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }

    private void menu(View at) {
        PopupMenu m = new PopupMenu(this, at);
        boolean speak = saved.getBoolean("speak", false);
        m.getMenu().add(0, 1, 0, "Read answers aloud").setCheckable(true).setChecked(speak);
        m.getMenu().add(0, 2, 1, "Show the whole screen");
        if (link != null) m.getMenu().add(0, 4, 2, "Make Glide dormant");
        m.getMenu().add(0, 3, 3, "Forget this PC");
        m.setOnMenuItemClickListener(i -> {
            if (i.getItemId() == 1) { saved.edit().putBoolean("speak", !speak).apply(); if (!speak) voice(); else if (voice != null) voice.stop(); }
            else if (i.getItemId() == 2) screen.fit();
            else if (i.getItemId() == 4) { send(new Mic.Msg("dormant")); hint("Glide is closing on the PC. You can wake it from here"); }
            else new android.app.AlertDialog.Builder(this).setMessage("Forget this PC? You will need a new code to connect again.").setPositiveButton("Forget", (d, w) -> { forget(); atDoor(null); }).setNegativeButton("Cancel", null).show();
            return true;
        });
        m.show();
    }

    // -- typing ------------------------------------------------------------------------------------
    private void buildKeys() {
        keysPanel = new LinearLayout(this);
        keysPanel.setOrientation(LinearLayout.VERTICAL); keysPanel.setPadding(px(12), px(8), px(12), px(4)); keysPanel.setVisibility(View.GONE);
        LinearLayout row = new LinearLayout(this);
        for (String k : new String[] {"ctrl", "shift", "alt"}) { TextView t = key(k.substring(0, 1).toUpperCase(Locale.ROOT) + k.substring(1), () -> hold(k)); mods.put(k, t); row.addView(t); }
        String[][] all = {{"⌫", "backspace"}, {"Enter", "enter"}, {"Esc", "esc"}, {"Tab", "tab"}, {"←", "left"}, {"↑", "up"}, {"↓", "down"}, {"→", "right"}, {"Copy", "ctrl+c"}, {"Paste", "ctrl+v"}, {"Undo", "ctrl+z"}, {"Select all", "ctrl+a"},
                {"Switch app", "alt+tab"}, {"Start", "win"}, {"Desktop", "win+d"}, {"Del", "delete"}, {"Home", "home"}, {"End", "end"}, {"Page up", "pageup"}, {"Page down", "pagedown"}, {"F5", "f5"}, {"F11", "f11"}};
        for (String[] k : all) row.addView(key(k[0], () -> strike(k[1])));
        HorizontalScrollView s = new HorizontalScrollView(this); s.setHorizontalScrollBarEnabled(false); s.addView(row);
        keysPanel.addView(s, lay(-1, -2, 0, 0, 0, 0, px(8)));
        line = field("Type here"); line.setMaxLines(4); line.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES); line.setTextDirection(View.TEXT_DIRECTION_FIRST_STRONG);
        line.setImeOptions(EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        keysPanel.addView(line, lay(-1, -2, 0, 0, 0, 0, px(8)));
        LinearLayout go = new LinearLayout(this);
        askButton = button("Tell Glide", true, this::ask); typeButton = button("Type it on the PC", false, this::type);
        go.addView(askButton, lay(0, -2, 1, 0, 0, px(8), 0)); go.addView(typeButton, lay(0, -2, 1, 0, 0, 0, 0));
        keysPanel.addView(go, lay(-1, -2, 0, 0, 0, 0, 0));
    }
    private TextView key(String name, Runnable go) {
        TextView t = button(name, false, go); t.setTextSize(14); t.setMinHeight(px(42)); t.setMinWidth(px(48)); t.setPadding(px(13), 0, px(13), 0); t.setLayoutParams(lay(-2, -2, 0, 0, 0, px(6), 0)); return t;
    }
    private void hold(String k) { if (!held.remove(k)) held.add(k); paint(); }
    private void paint() { for (Map.Entry<String, TextView> e : mods.entrySet()) e.getValue().setBackground(press(held.contains(e.getKey()) ? sunset(14) : box(RAISED, 14), 14)); }
    private void strike(String k) {
        StringBuilder s = new StringBuilder();
        for (String m : held) if (!k.contains(m)) s.append(m).append('+');
        send(new Mic.Msg("key").tap("key", s + k)); held.clear(); paint();
    }
    private void ask() {
        String s = line.getText().toString().trim(); if (s.isEmpty() || link == null) return;
        if (waiting.equals("text")) reply(s); else { send(new Mic.Msg("ask").tap("text", s)); say(s, ""); }
        line.setText(""); keys(false);
    }
    private void type() {
        String s = line.getText().toString(); if (s.isEmpty() || link == null) return;
        if (!held.isEmpty() && s.trim().matches("[A-Za-z0-9]")) strike(s.trim().toLowerCase(Locale.ROOT)); else send(new Mic.Msg("type").tap("text", s));
        line.setText("");
    }
    private void keys(boolean on) {
        keysPanel.setVisibility(on ? View.VISIBLE : View.GONE);
        InputMethodManager i = getSystemService(InputMethodManager.class);
        if (on) { line.requestFocus(); ui.postDelayed(() -> i.showSoftInput(line, 0), 60); } else { i.hideSoftInputFromWindow(line.getWindowToken(), 0); line.clearFocus(); }
    }

    // -- talking --------------------------------------------------------------------------------------
    @Override public boolean begin() {
        if (link == null) { hint("Not connected to the PC yet"); return false; }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) { requestPermissions(new String[] {Manifest.permission.RECORD_AUDIO}, 1); return false; }
        if (voice != null) voice.stop();
        if (waiting.isEmpty()) say("Listening", ""); else { words.setText("Listening"); words.setVisibility(View.VISIBLE); }
        Mic[] me = new Mic[1];
        me[0] = new Mic(link, talking, v -> ui.post(() -> {
            if (talking != me[0]) return;
            if (v < 0) { mic.off(); talks = false; loud(); say("", "The microphone is being used by another app, so I could not hear you"); }
            mic.loud(Math.max(0, v));
        }));
        talks = true; loud(); talking = me[0]; talking.start();
        return true;
    }
    @Override public void stay() { if (talking != null) talking.stay(); hint("Listening until you tap again"); }
    @Override public void finish() { if (talking != null) talking.end(); ui.postDelayed(() -> { if (!mic.on()) { talks = false; loud(); } }, 250); }       // the microphone listens a little longer
    private void quiet() { if (mic.on()) { mic.off(); finish(); } }
    @Override public void onRequestPermissionsResult(int r, String[] p, int[] g) {
        if (g.length > 0) hint(g[0] == PackageManager.PERMISSION_GRANTED ? "Now hold the button and talk" : "Glide needs the microphone to hear you. You can allow it in the phone's settings");
    }

    private void voice() {
        if (voice != null) return;
        voice = new TextToSpeech(this, ok -> { voiceReady = ok == TextToSpeech.SUCCESS; });
        voice.setOnUtteranceProgressListener(new android.speech.tts.UtteranceProgressListener() {
            @Override public void onStart(String id) { deaf(true); }
            @Override public void onDone(String id) { ui.postDelayed(() -> deaf(false), 250); }
            @Override public void onError(String id) { deaf(false); }
            @Override public void onStop(String id, boolean cut) { deaf(false); }
        });
    }
    private void deaf(boolean on) { Mic m = talking; if (m != null) m.deaf = on; ui.post(() -> { reads = on; loud(); }); }

    // -- what the PC plays ----------------------------------------------------------------------------
    /** Asks the PC for its sound. Quiet while the button is held, or Glide would take a film or a friend for the user. */
    private void hear() {
        hush();
        Link l = link; if (l == null || dormant) return;
        Sound[] me = new Sound[1];
        me[0] = new Sound(plain, new Sound.Tell() {
            @Override public void first() { ui.post(() -> { if (sound == me[0]) borrow(); }); }
            @Override public void failed(boolean unpacking) { ui.post(() -> {
                if (sound != me[0]) return;
                if (unpacking && !plain) { plain = true; hear(); return; }        // this phone cannot unpack it: then as it is, which is more to send
                noSound("The phone could not play the PC's sound");
            }); }
        });
        sound = me[0]; loud(); sound.start(); show();
        l.send(new Mic.Msg("sound").tap("on", true).tap("as", plain ? "pcm" : "opus"));
    }
    private void hush() {
        Sound s = sound; sound = null; lent = false;
        if (s != null) s.end();
        if (focus != null) { getSystemService(AudioManager.class).abandonAudioFocusRequest(focus); focus = null; }
        show();
    }
    private void noSound(String why) { hush(); send(new Mic.Msg("sound").tap("on", false)); hint(why); }
    private void loud() { Sound s = sound; if (s != null) s.volume(talks || lent ? 0 : reads ? .15f : 1); }
    /** Only now that there is something to hear does the phone's own music stop. */
    private void borrow() {
        AudioFocusRequest[] me = new AudioFocusRequest[1];
        me[0] = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(Sound.KIND).setOnAudioFocusChangeListener(c -> {
            if (focus != me[0]) return;
            if (c == AudioManager.AUDIOFOCUS_LOSS) noSound("Another app is playing now. Press the loudspeaker to hear the PC again");
            else if (c == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT || c == AudioManager.AUDIOFOCUS_GAIN) { lent = c != AudioManager.AUDIOFOCUS_GAIN; loud(); }
        }, ui).build();
        focus = me[0];
        if (getSystemService(AudioManager.class).requestAudioFocus(focus) != AudioManager.AUDIOFOCUS_REQUEST_GRANTED) noSound("Another app needs the loudspeaker now");       // a call, usually
    }
    private final BroadcastReceiver unplugged = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) { if (sound != null) noSound("Headphones gone, so the PC's sound is off. Press the loudspeaker to hear it"); }
    };

    private void aloud(String s) {
        if (!saved.getBoolean("speak", false) || voice == null || !voiceReady || s.isEmpty()) return;
        boolean hebrew = s.codePoints().anyMatch(c -> c >= 0x5D0 && c <= 0x5EA);
        if (voice.setLanguage(hebrew ? new Locale("iw", "IL") : Locale.US) < 0) return;           // no such voice on this phone
        voice.speak(s, TextToSpeech.QUEUE_FLUSH, null, "answer");
    }

    // -- what Glide says ---------------------------------------------------------------------------------
    /** The card over the picture. Empty words and no answer: put it away. */
    private void say(String w, String a) {
        words.setText(w); answer.setText(a); answer.scrollTo(0, 0);
        words.setVisibility(w.isEmpty() ? View.GONE : View.VISIBLE); answer.setVisibility(a.isEmpty() ? View.GONE : View.VISIBLE);
        yesNo.setVisibility(waiting.equals("yesno") ? View.VISIBLE : View.GONE);
        card.setVisibility(w.isEmpty() && a.isEmpty() ? View.GONE : View.VISIBLE);
        ui.removeCallbacks(tidy);
    }
    private final Runnable tidy = () -> { if (answer.getText().length() == 0 && !mic.on()) say("", ""); };
    private void reply(Object v) { send(new Mic.Msg("reply").tap("v", v)); waiting = ""; say("", ""); }

    private void take(JSONObject m) {
        String s = m.optString("text");
        switch (m.optString("t")) {
            case "at": screen.pointer(m.optInt("x"), m.optInt("y")); break;
            case "words":
                if (!waiting.isEmpty()) { words.setText(s); words.setVisibility(s.isEmpty() ? View.GONE : View.VISIBLE); break; }
                if (s.isEmpty() && m.optBoolean("end")) { say("I didn't hear anything", ""); ui.postDelayed(tidy, 1800); }
                else { say(s, ""); if (m.optBoolean("end")) ui.postDelayed(tidy, 5000); }
                break;
            case "answer": if (waiting.isEmpty()) { say(words.getText().toString().equals("Listening") ? "" : words.getText().toString(), s); aloud(s); } break;
            case "ask": waiting = m.optString("kind", "yesno"); say("", s); aloud(s); if (waiting.equals("text")) line.setHint("Your answer"); break;
            case "asked": waiting = ""; line.setHint("Type here"); say("", ""); break;
            case "title": title = s; show(); break;
            case "doing":
                doing = m.optString("s"); mic.busy(doing.equals("busy")); if (!doing.equals("busy")) title = "";
                if (doing.equals("done")) { ui.removeCallbacks(tidy); ui.postDelayed(tidy, 1500); }
                show(); break;
            case "sound": if (m.optBoolean("bad") && sound != null) noSound("Windows does not hand over the PC's sound"); break;
            case "dark": screen.dark("Windows is locked or is asking for permission"); break;
            case "blocked": hint("Windows does not let me click in that window. It may be running as administrator"); break;
        }
    }
    private void show() {
        String pc = saved.getString("pc", "PC");
        status.setText(link == null ? "Connecting to " + pc : doing.equals("busy") ? (title.isEmpty() ? "Working" : title) : doing.equals("asleep") ? "Glide is asleep. Talk to wake it" : pc);
        dot.setBackground(box(link == null ? SOFT : doing.equals("busy") ? MicButton.ROSE : GOOD, 4));
        soundButton.setVisibility(link == null || dormant ? View.GONE : View.VISIBLE);
        soundButton.setImageResource(sound != null ? R.drawable.ic_sound : R.drawable.ic_sound_off); soundButton.setContentDescription(sound != null ? "Turn the PC's sound off" : "Turn the PC's sound on");
    }
    @Override public void send(Mic.Msg m) { Link l = link; if (l != null) l.send(m); }

    // -- connecting ------------------------------------------------------------------------------------------
    private void forget() { round++; Link l = link; link = null; dormant = wanted = false; waking = 0; napped(); quiet(); hush(); if (l != null) l.close(); saved.edit().remove("id").remove("token").remove("key").remove("hosts").remove("pc").apply(); }

    private List<String> hosts() {
        List<String> l = new ArrayList<>();
        try { JSONArray a = new JSONArray(saved.getString("hosts", "[]")); for (int i = 0; i < a.length(); i++) l.add(a.getString(i)); } catch (JSONException e) { /* found again by itself */ }
        return l;
    }

    /** Keeps trying for as long as the app is on the screen. */
    private void connect() {
        final int me = ++round;
        door.setVisibility(View.GONE); main.setVisibility(View.VISIBLE); show(); napped();
        final String key = saved.getString("key", ""), id = saved.getString("id", ""), token = saved.getString("token", "");
        Thread t = new Thread(() -> {
            for (int n = 0; me == round; n++) {
                Link l = Link.any(hosts(), saved.getInt("port", Link.PORT), key, 2500);
                if (l == null && me == round) for (Finder.Pc p : Finder.look(Link.PORT, key, 1500)) try { l = Link.open(p.host, p.port, key, 2500); break; } catch (IOException e) { /* next round */ }
                if (l != null) {
                    try {
                        JSONObject ok = l.hello(id, token);
                        in(me, l, ok); return;
                    } catch (Link.Refused e) {
                        l.close();
                        if (e.why.equals("unknown")) { ui.post(() -> { if (me != round) return; forget(); atDoor("The PC does not know this phone any more. Get a new code."); }); return; }
                    } catch (IOException e) { l.close(); }
                }
                final int tried = n;
                ui.post(() -> {
                    if (me != round || tried < 1) return;
                    String s = "Can't reach " + saved.getString("pc", "the PC") + ". Is it on? Away from home this phone also needs Tailscale.";
                    status.setText(s); if (wanted) napNote.setText(s);
                });
                try { Thread.sleep(Math.min(5000, 800L * (n + 1))); } catch (InterruptedException e) { return; }
            }
        }, "glide-connect");
        t.setDaemon(true);
        t.start();
    }

    /** Let in: from a thread. */
    private void in(int me, Link l, JSONObject ok) {
        Set<String> all = new LinkedHashSet<>();
        all.add(l.host);
        JSONArray at = ok.optJSONArray("at");
        for (int i = 0; at != null && i < at.length(); i++) all.add(at.optString(i));
        saved.edit().putString("hosts", new JSONArray(all).toString()).putString("pc", ok.optString("pc", "PC")).putInt("port", ok.optInt("port", Link.PORT)).apply();
        ui.post(() -> {
            if (me != round || !seen) { l.close(); return; }
            link = l; waiting = ""; title = ""; doing = ok.optString("doing", "idle"); dormant = ok.optBoolean("dormant");
            if (dormant) {
                boolean failed = waking > 0; waking = 0;        // it was starting, and now it is closed again
                door.setVisibility(View.GONE); main.setVisibility(View.VISIBLE); say("", ""); keys(false); show(); napped();
                if (failed) napNote.setText("Glide closed again before it was ready. You can try once more.");
                try { l.start(ear(me, l)); } catch (IOException e) { lost(me, l, ""); return; }
                if (wanted) wake();
                return;
            }
            wanted = false; waking = 0; napped();
            door.setVisibility(View.GONE); main.setVisibility(View.VISIBLE); say("", "");
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            mic.busy(doing.equals("busy")); show();
            try { l.start(ear(me, l)); } catch (IOException e) { lost(me, l, ""); return; }
            screen.size(ok.optInt("w"), ok.optInt("h")); screen.live(true);
            if (saved.getBoolean("sound", true)) hear();
        });
    }

    private Link.Ear ear(final int me, final Link l) {
        return new Link.Ear() {
            @Override public void json(JSONObject m) { ui.post(() -> { if (link == l) take(m); }); }
            @Override public void picture(int n, int x0, int y0, int x1, int y1, byte[] b, int from, int length) {
                try {
                    decoder.execute(() -> {
                        Bitmap p = (x0 == 0 && y0 == 0 && x1 >= screenWide() ? wholes : parts).read(b, from, length);
                        ui.post(() -> {         // asked for the next one only when this one is shown, or a picture could be written over while it is drawn
                            l.send(new Mic.Msg("got").tap("n", n));
                            if (p != null && link == l) screen.show(p, x0, y0, x1, y1);
                        });
                    });
                } catch (java.util.concurrent.RejectedExecutionException e) { /* the app is closing */ }
            }
            @Override public void sound(byte[] b) { Sound s = sound; if (s != null && link == l) s.put(b); }
            @Override public void closed(String why) { ui.post(() -> lost(me, l, why)); }
        };
    }
    private int screenWide() { return screen.wide(); }

    private void lost(int me, Link l, String why) {
        if (link != l && link != null) return;
        boolean mine = link == l;
        link = null; dormant = false; quiet(); hush(); screen.live(false); waiting = ""; mic.busy(false); napped();
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (!mine || me != round || !seen) return;
        if (why.equals("gone")) { round++; status.setText("Another phone is connected now"); say("", "Another phone took over. Close and open Glide here to take it back."); return; }
        say("", ""); connect();
    }

    // -- dormant -------------------------------------------------------------------------------------------------
    private void buildNap() {
        nap = new LinearLayout(this); nap.setOrientation(LinearLayout.VERTICAL); nap.setGravity(Gravity.CENTER); nap.setPadding(px(28), px(20), px(28), px(20)); nap.setBackgroundColor(NIGHT); nap.setVisibility(View.GONE); nap.setClickable(true);
        ImageView i = new ImageView(this); i.setImageResource(R.mipmap.ic_launcher); nap.addView(i, new LinearLayout.LayoutParams(px(88), px(88)));
        napName = text("", 26, Color.WHITE); napName.setGravity(Gravity.CENTER); napName.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL)); nap.addView(napName, lay(-1, -2, 0, 0, px(20), 0, 0));
        napNote = text("", 16, SOFT); napNote.setGravity(Gravity.CENTER); napNote.setLineSpacing(0, 1.15f); nap.addView(napNote, lay(-1, -2, 0, 0, px(8), 0, px(24)));
        napGo = button("Wake Glide", true, this::wake); napGo.setTextSize(18); nap.addView(napGo, lay(-1, px(60), 0, 0, 0, 0, 0));
    }
    /** Starts Glide on the PC. Pressed before the PC has answered: as soon as it does. */
    private void wake() {
        if (waking > 0 && !dormant && !late()) return;
        if (!dormant) waking = 0;
        wanted = !dormant || link == null;
        if (!wanted) { waking = android.os.SystemClock.elapsedRealtime(); dormant = false; send(new Mic.Msg("wake")); ui.postDelayed(this::napped, LONG + 100); }
        napped();
    }
    private boolean late() { return waking > 0 && android.os.SystemClock.elapsedRealtime() - waking > LONG; }
    /** Shows the page as things are now. */
    private void napped() {
        boolean on = dormant || wanted || waking > 0;
        nap.setVisibility(on ? View.VISIBLE : View.GONE);
        if (!on) return;
        String pc = saved.getString("pc", "PC");
        napName.setText(dormant && !wanted ? "Glide is dormant" : wanted ? "Looking for " + pc : "Waking Glide");
        napNote.setText(dormant && !wanted ? pc + " is on and waiting." : wanted ? "Glide starts as soon as the PC answers." : late() ? "This takes longer than it should. The PC may be locked or showing a message." : "This takes about 15 seconds.");
        napGo.setVisibility(dormant && !wanted || late() && !wanted ? View.VISIBLE : View.INVISIBLE);
    }

    // -- the first time -----------------------------------------------------------------------------------------
    private void buildDoor() {
        door = new ScrollView(this); door.setFillViewport(true); door.setVisibility(View.GONE);
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL); l.setGravity(Gravity.CENTER_HORIZONTAL); l.setPadding(px(28), px(40), px(28), px(28));
        ImageView i = new ImageView(this); i.setImageResource(R.mipmap.ic_launcher); l.addView(i, new LinearLayout.LayoutParams(px(88), px(88)));
        TextView t = text("Connect to your PC", 26, Color.WHITE); t.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL)); l.addView(t, lay(-2, -2, 0, 0, px(20), 0, 0));
        TextView h = text("On the PC, click the Glide icon, open Settings and press Phone. Then type the code it shows.", 16, SOFT); h.setGravity(Gravity.CENTER); h.setLineSpacing(0, 1.15f); l.addView(h, lay(-2, -2, 0, 0, px(8), 0, px(24)));
        code = field("Code"); code.setGravity(Gravity.CENTER); code.setTextSize(24); code.setLetterSpacing(.12f); code.setTypeface(Typeface.MONOSPACE); code.setSingleLine();
        code.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
        code.setFilters(new InputFilter[] {new InputFilter.AllCaps(), new InputFilter.LengthFilter(9)}); code.setImeOptions(EditorInfo.IME_ACTION_GO | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        code.setOnEditorActionListener((v, a, e) -> { pair(); return true; });
        l.addView(code, lay(-1, -2, 0, 0, 0, 0, px(12)));
        doorGo = button("Connect", true, this::pair); l.addView(doorGo, lay(-1, px(52), 0, 0, 0, 0, px(16)));
        doorNote = text("", 15, 0xFFFFB3BE); doorNote.setGravity(Gravity.CENTER); l.addView(doorNote, lay(-1, -2, 0, 0, 0, 0, px(8)));
        found = text("", 14, SOFT); found.setGravity(Gravity.CENTER); l.addView(found, lay(-1, -2, 0, 0, 0, 0, px(20)));
        address = field("PC address, only if it is not found"); address.setSingleLine(); address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI); address.setTextSize(15); l.addView(address, lay(-1, -2, 0, 0, 0, 0, 0));
        door.addView(l, new ScrollView.LayoutParams(-1, -2));
    }

    private volatile List<Finder.Pc> near = new ArrayList<>();
    private void atDoor(String note) {
        final int me = ++round;
        keys(false); main.setVisibility(View.GONE); door.setVisibility(View.VISIBLE); doorNote.setText(note == null ? "" : note); code.setText(""); busy(false);
        found.setText("Looking for your PC on this Wi-Fi");
        Thread t = new Thread(() -> {
            while (me == round && link == null) {
                List<Finder.Pc> l = Finder.look(Link.PORT, null, 1500); near = l;
                StringBuilder s = new StringBuilder(); for (Finder.Pc p : l) s.append(s.length() > 0 ? ", " : "").append(p.name);
                ui.post(() -> { if (me == round) found.setText(l.isEmpty() ? "Looking for your PC on this Wi-Fi" : "Found " + s); });
                try { Thread.sleep(1500); } catch (InterruptedException e) { return; }
            }
        }, "glide-find");
        t.setDaemon(true); t.start();
    }
    private void busy(boolean on) { doorGo.setEnabled(!on); doorGo.setAlpha(on ? .6f : 1); doorGo.setText(on ? "Connecting" : "Connect"); }

    private void pair() {
        final String c = Link.clean(code.getText().toString()), typed = address.getText().toString().trim();
        if (c.length() != 8) { doorNote.setText("The code has 8 letters and numbers"); return; }
        final int me = round;
        busy(true); doorNote.setText("");
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(code.getWindowToken(), 0);
        Thread t = new Thread(() -> {
            String bad = "I can't find your PC. Is the phone on the same Wi-Fi, and did you allow Glide when Windows asked?";
            List<Finder.Pc> l = near.isEmpty() && typed.isEmpty() ? Finder.look(Link.PORT, null, 2000) : near;
            List<String[]> to = new ArrayList<>();
            if (!typed.isEmpty()) { String[] p = typed.split(":"); to.add(new String[] {p[0], p.length > 1 && p[1].matches("\\d{1,5}") ? p[1] : "" + Link.PORT}); }
            else for (Finder.Pc p : l) to.add(new String[] {p.host, "" + p.port});
            for (String[] p : to) {
                Link k = null;
                try {
                    k = Link.open(p[0], Integer.parseInt(p[1]), null, 4000);
                    JSONObject a = k.pair(c, Build.MODEL);
                    JSONObject ok = k.answer("ok");
                    if (me != round) { k.close(); return; }
                    saved.edit().putString("id", a.getString("id")).putString("token", a.getString("token")).putString("key", k.key).apply();
                    in(me, k, ok); return;
                } catch (Link.Refused e) { bad = "That code is wrong or has run out. Press Phone on the PC again for a new one."; }
                catch (IOException | JSONException | RuntimeException e) { /* the next one, or the words above */ }
                if (k != null) k.close();
            }
            final String say = bad;
            ui.post(() -> { if (me == round) { busy(false); doorNote.setText(say); } });
        }, "glide-pair");
        t.setDaemon(true); t.start();
    }
}
