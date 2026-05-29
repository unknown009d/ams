const CACHE_NAME = "ams-v2";
const urlsToCache = [
  "/login",
  "/static/output.css",
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => cache.addAll(urlsToCache))
  );
});

self.addEventListener("fetch", event => {
  event.respondWith(
    caches.match(event.request)
      .then(response => response || fetch(event.request))
  );
});

self.addEventListener("push", event => {
  let data = {};
  try { data = event.data.json(); } catch (e) { data = { title: "AMS", body: event.data && event.data.text() }; }
  event.waitUntil(
    self.registration.showNotification(data.title || "AMS", {
      body: data.body || "",
      icon: "/static/icons/192.png",
      badge: "/static/icons/monochrome.png",
      data: { url: data.url || "/" },
    })
  );
});

self.addEventListener("notificationclick", event => {
  event.notification.close();
  const url = event.notification.data.url || "/";
  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then(list => {
      for (const c of list) {
        if (c.url.includes(url) && "focus" in c) return c.focus();
      }
      return clients.openWindow(url);
    })
  );
});