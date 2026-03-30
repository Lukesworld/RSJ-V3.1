const CACHE_NAME = "rsj-v3-v2";
const SHELL_ASSETS = [
  "/",
  "/index.html",
  "/manifest.json",
  "/frames/terminal.html",
  "/frames/agent.html",
  "/frames/logs.html",
  "/frames/metrics.html",
  "https://cdn.tailwindcss.com",
  "https://fonts.googleapis.com/css2?family=Fira+Code:wght@300;400;500&display=swap"
];

// Install: cache shell assets
self.addEventListener("install", (e) => {
  e.waitUntil(
    caches.open(CACHE_NAME).then((c) => c.addAll(SHELL_ASSETS))
  );
  self.skipWaiting();
});

// Activate: purge old caches
self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

// Fetch: cache-first for shell assets, network-first for API calls
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);

  // Pass through API/LLM calls without caching
  if (
    url.hostname.includes("googleapis.com") ||
    url.hostname.includes("openai.com") ||
    url.pathname.startsWith("/api/")
  ) {
    return;
  }

  e.respondWith(
    caches.match(e.request).then((cached) =>
      cached ||
      fetch(e.request).then((res) => {
        const clone = res.clone();
        caches.open(CACHE_NAME).then((c) => c.put(e.request, clone));
        return res;
      })
    )
  );
});

// Message broker: relay postMessages between clients
self.addEventListener("message", (e) => {
  if (e.data?.type === "RELAY") {
    self.clients.matchAll().then((clients) => {
      clients.forEach((client) => {
        if (client.id !== e.source.id) {
          client.postMessage(e.data);
        }
      });
    });
  }
});
