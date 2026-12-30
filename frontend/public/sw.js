const CACHE_NAME = 'mizanify-shell-v1';
const SHELL_URLS = ['/', '/index.html'];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_URLS)));
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  // Network-only for API and sensitive routes
  if (url.pathname.startsWith('/api') || url.pathname.startsWith('/api/v1')) {
    event.respondWith(fetch(event.request));
    return;
  }
  // Cache-first for static shell only
  event.respondWith(
    caches.match(event.request).then((cached) => cached || fetch(event.request))
  );
});
