package org.json;
import java.util.*;
public class JSONArray {
    final List<Object> l = new ArrayList<>();
    public int length() { return l.size(); }
    public String optString(int i) { return i < l.size() ? String.valueOf(l.get(i)) : ""; }
    @Override public String toString() { StringJoiner s = new StringJoiner(",", "[", "]"); for (Object o : l) s.add(JSONObject.text(o)); return s.toString(); }
}
