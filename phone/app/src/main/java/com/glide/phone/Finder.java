package com.glide.phone;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.json.JSONException;
import org.json.JSONObject;

/** Asks the home network "is there a Glide here?". */
public final class Finder {
    public static final class Pc {
        public final String host, name, key;
        public final int port;
        Pc(String host, String name, String key, int port) { this.host = host; this.name = name; this.key = key; this.port = port; }
    }

    /** Everything that answered within ms, or the first with this key as soon as it answers. */
    public static List<Pc> look(int port, String key, int ms) {
        Map<String, Pc> found = new LinkedHashMap<>();
        try (DatagramSocket s = new DatagramSocket()) {
            s.setBroadcast(true);
            byte[] q = "glide?".getBytes(StandardCharsets.UTF_8);
            List<InetAddress> to = everywhere();
            long end = System.nanoTime() + ms * 1_000_000L, next = 0;
            byte[] b = new byte[600];
            while (System.nanoTime() < end) {
                if (System.nanoTime() >= next) {            // one packet is easily lost on Wi-Fi
                    for (InetAddress a : to) try { s.send(new DatagramPacket(q, q.length, a, port)); } catch (IOException e) { /* that network is not there */ }
                    next = System.nanoTime() + 400_000_000L;
                }
                DatagramPacket p = new DatagramPacket(b, b.length);
                s.setSoTimeout(150);
                try { s.receive(p); } catch (SocketTimeoutException e) { continue; }
                try {
                    JSONObject m = new JSONObject(new String(p.getData(), 0, p.getLength(), StandardCharsets.UTF_8));
                    if (m.optInt("glide") != 1) continue;
                    Pc pc = new Pc(p.getAddress().getHostAddress(), m.optString("pc"), m.optString("key"), m.optInt("port", port));
                    if (pc.key.equals(key)) return Collections.singletonList(pc);
                    found.put(pc.key, pc);
                } catch (JSONException e) { /* something else on this port */ }
            }
        } catch (IOException | RuntimeException e) { /* no network */ }
        return key == null ? new ArrayList<>(found.values()) : new ArrayList<>();
    }

    private static List<InetAddress> everywhere() throws IOException {
        List<InetAddress> to = new ArrayList<>();
        to.add(InetAddress.getByName("255.255.255.255"));
        for (NetworkInterface n : Collections.list(NetworkInterface.getNetworkInterfaces())) {
            if (!n.isUp() || n.isLoopback()) continue;
            for (InterfaceAddress a : n.getInterfaceAddresses()) if (a.getBroadcast() != null) to.add(a.getBroadcast());
        }
        return to;
    }

    private Finder() {}
}
