// Service worker: app-bestanden bewaren zodat de app snel en offline opent; gegevens altijd eerst van het netwerk.
// Verhoog CACHE na elke wijziging, anders blijft een geïnstalleerde app de oude versie tonen.
const CACHE = "wingfoil-v28";
const SHELL = ["./", "./index.html", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png", "./apple-touch-icon.png", "./favicon-32.png", "./bg.jpg", "./bg-wide.jpg", "./bg-mooienel.jpg", "./bg-mooienel-wide.jpg", "./bg-uitgeestermeer.jpg", "./bg-uitgeestermeer-wide.jpg", "./bg-amstelmeer.jpg", "./bg-amstelmeer-wide.jpg", "./lib/leaflet.js", "./lib/leaflet.css", "./spots/ijmuiden.jpg", "./spots/mooienel.jpg", "./spots/uitgeestermeer.jpg", "./spots/amstelmeer.jpg"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url), same = url.origin === self.location.origin;
  // Eigen bestanden en de data zonder ?t=... bewaren, zodat er niet bij elke verversing een nieuwe kopie bij komt.
  const key = (same || url.hostname === "raw.githubusercontent.com") ? url.origin + url.pathname : e.request;
  e.respondWith(
    (same ? fetch(e.request.url, { cache: "no-cache" }) : fetch(e.request))
      .then((r) => {
        if (r.ok) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(key, copy)); }
        return r;
      })
      .catch(() => caches.match(key, { ignoreSearch: true }))
  );
});
