// Installability only, after accanto's sw.js: no fetch handler and no caching,
// so a deploy is never hidden behind a stale copy. Push notifications come later.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
