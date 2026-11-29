const CACHE_NAME = "agrivoice-pwa-v1";
const PRECACHE_URLS = [
  "/",
  "/assistant",
  "/crop-doctor",
  "/mandi",
  "/weather",
  "/irrigation",
  "/knowledge",
  "/schemes",
  "/profile",
  "/diagnostics",
  "/offline",
  "/manifest.webmanifest",
  "/icons/icon-192.svg",
  "/icons/icon-512.svg",
  "/ml/crop_doctor_model.onnx",
  "/ml/crop_doctor_labels.json",
  "/ml/disease_knowledge_registry.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS).catch(() => undefined))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Never cache dynamic backend proxy traffic
  if (url.pathname.startsWith("/api/")) return;

  // Cache-first for ONNX model weights, ORT WASM, Next static assets, and icons
  if (
    url.pathname.startsWith("/ml/") ||
    url.pathname.startsWith("/ort/") ||
    url.pathname.startsWith("/_next/static/") ||
    url.pathname.startsWith("/icons/")
  ) {
    event.respondWith(
      caches.match(request).then(
        (cached) =>
          cached ||
          fetch(request).then((res) => {
            if (res && res.status === 200) {
              const copy = res.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
            }
            return res;
          })
      )
    );
    return;
  }

  // Network-first with cached route + /offline fallback for App Router navigations
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return res;
        })
        .catch(() =>
          caches.match(request).then((hit) => hit || caches.match("/offline") || caches.match("/"))
        )
    );
  }
});
