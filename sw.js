// Lets phones install the Corporate Development Statistics dashboard as an app. It caches nothing: every request goes to the network as usual,
// so new figures and site updates arrive exactly as they do in the browser.
self.addEventListener("install", function () { self.skipWaiting(); });
self.addEventListener("activate", function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", function (e) {
  if (e.request.mode === "navigate") e.respondWith(fetch(e.request));
});
