/* تخزين هيكل التطبيق فقط: واجهة تعمل بلا إنترنت، والـ API دائماً من الشبكة. */
const CACHE = "grader-shell-v3";
const SHELL = ["/", "/app.css", "/app.js", "/manifest.webmanifest", "/icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  const isApi = url.pathname.startsWith("/grade") || url.pathname.startsWith("/jobs")
    || url.pathname.startsWith("/regrade") || url.pathname === "/health";
  if (event.request.method !== "GET" || isApi) return;
  event.respondWith(caches.match(event.request).then((cached) => cached || fetch(event.request)));
});
