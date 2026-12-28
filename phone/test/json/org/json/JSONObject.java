package org.json;
import java.util.*;

/** Just enough of org.json to run the app's Link.java and Finder.java on the PC (tests/test_remote.py). On the phone Android's own is used. */
public class JSONObject {
    private final Map<String, Object> m = new LinkedHashMap<>();
    public JSONObject() { }
    public JSONObject(String s) { Reader r = new Reader(s); Object o = r.value(); r.space(); if (!(o instanceof JSONObject) || r.i != s.length()) throw new JSONException("not an object"); m.putAll(((JSONObject) o).m); }
    public JSONObject put(String k, Object v) { m.put(k, v); return this; }
    public boolean has(String k) { return m.containsKey(k); }
    private Object must(String k) { Object v = m.get(k); if (v == null) throw new JSONException("no " + k); return v; }
    public String getString(String k) { return (String) must(k); }
    public int getInt(String k) { return ((Number) must(k)).intValue(); }
    public String optString(String k) { return optString(k, ""); }
    public String optString(String k, String d) { Object v = m.get(k); return v == null ? d : v.toString(); }
    public int optInt(String k) { return optInt(k, 0); }
    public int optInt(String k, int d) { Object v = m.get(k); return v instanceof Number ? ((Number) v).intValue() : d; }
    public boolean optBoolean(String k) { return Boolean.TRUE.equals(m.get(k)); }
    public JSONArray optJSONArray(String k) { Object v = m.get(k); return v instanceof JSONArray ? (JSONArray) v : null; }
    @Override public String toString() { StringJoiner s = new StringJoiner(",", "{", "}"); for (Map.Entry<String, Object> e : m.entrySet()) s.add(text(e.getKey()) + ":" + text(e.getValue())); return s.toString(); }

    static String text(Object o) {
        if (!(o instanceof String)) return String.valueOf(o);
        StringBuilder s = new StringBuilder("\"");
        for (char c : ((String) o).toCharArray()) if (c == '"' || c == '\\') s.append('\\').append(c); else if (c < 32) s.append(String.format("\\u%04x", (int) c)); else s.append(c);
        return s.append('"').toString();
    }

    private static final class Reader {
        final String s; int i;
        Reader(String s) { this.s = s; }
        void space() { while (i < s.length() && s.charAt(i) <= ' ') i++; }
        char look() { space(); if (i >= s.length()) throw new JSONException("cut off"); return s.charAt(i); }
        Object value() {
            char c = look();
            if (c == '{') {
                JSONObject o = new JSONObject(); i++;
                while (look() != '}') { String k = String.valueOf(value()); if (look() != ':') throw new JSONException("no colon"); i++; o.m.put(k, value()); if (look() == ',') i++; }
                i++; return o;
            }
            if (c == '[') { JSONArray a = new JSONArray(); i++; while (look() != ']') { a.l.add(value()); if (look() == ',') i++; } i++; return a; }
            if (c == '"' || c == '\'') {
                StringBuilder b = new StringBuilder(); i++;
                for (char x; (x = s.charAt(i++)) != c; ) {
                    if (x == '\\') { x = s.charAt(i++); if (x == 'u') { x = (char) Integer.parseInt(s.substring(i, i + 4), 16); i += 4; } else x = x == 'n' ? '\n' : x == 't' ? '\t' : x == 'r' ? '\r' : x == 'b' ? '\b' : x == 'f' ? '\f' : x; }
                    b.append(x);
                }
                return b.toString();
            }
            int from = i; while (i < s.length() && ",:]}".indexOf(s.charAt(i)) < 0) i++;           // a bare word, as the tests write them
            String w = s.substring(from, i).trim();
            if (w.isEmpty()) throw new JSONException("nothing there");
            if (w.equals("true") || w.equals("false")) return w.equals("true");
            if (w.equals("null")) return null;
            try { return Integer.valueOf(w); } catch (NumberFormatException e) { try { return Double.valueOf(w); } catch (NumberFormatException f) { return w; } }
        }
    }
}
