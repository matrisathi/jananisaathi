/* MatriSathi service worker (W5-B2; hand-written, no dependency, decided 2026-11-21).
 *
 * Caches ONLY the app shell (HTML, JS, CSS, fonts, icons) so the app can
 * reload without a network. It never caches API responses: patient records
 * are never stored by this worker. Offline drafts live in IndexedDB and are
 * handled by the app (src/lib/offline/drafts.ts).
 */
const SHELL = "matrisathi-shell-v1";

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(["/", "/index.html"])).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== SHELL).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

function isShellAsset(url) {
  return url.origin === self.location.origin && /\.(js|css|woff2?|svg|png|ico|webmanifest)$/.test(url.pathname);
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  // Same-origin only; the API (another origin or /api/) is never cached.
  if (url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  if (req.mode === "navigate") {
    // Network first; offline, the cached shell lets the app start.
    event.respondWith(fetch(req).catch(() => caches.match("/index.html").then((r) => r || caches.match("/"))));
    return;
  }
  if (isShellAsset(url)) {
    // Built assets are content-hashed: cache first, fill on first use.
    event.respondWith(
      caches.match(req).then(
        (hit) =>
          hit ||
          fetch(req).then((res) => {
            if (res.ok) {
              const copy = res.clone();
              caches.open(SHELL).then((c) => c.put(req, copy));
            }
            return res;
          }),
      ),
    );
  }
});
