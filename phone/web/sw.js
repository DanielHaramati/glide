// Keeps a copy of the app, so that it opens and can say "Can't reach the PC" when the PC is off. The newest from the PC always comes first.
const NAME = "glide", ALL = ["/", "/style.css", "/app.js", "/gestures.js", "/sound.js", "/mic-worklet.js", "/manifest.json", "/icon.png"];
self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(NAME).then(c => c.addAll(ALL))); });
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || !ALL.includes(new URL(e.request.url).pathname)) return;
  const late = new AbortController(), t = setTimeout(() => late.abort(), 4000);
  e.respondWith(fetch(e.request.url, { signal: late.signal, cache: "no-store" }).then(async r => {
    if (!r.ok) throw new Error(r.status);          // Tailscale answers by itself while nobody is there
    const b = await r.clone().blob(); clearTimeout(t); (await caches.open(NAME)).put(e.request.url, new Response(b, { headers: r.headers })); return r;
  }).catch(async x => (await caches.match(e.request.url, { ignoreSearch: true })) || Promise.reject(x)));
});
