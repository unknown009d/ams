const VERSION = "ams-v3";
const STATIC_CACHE = `${VERSION}-static`;
const BATCH_CACHE  = `${VERSION}-batches`;

// Must be available offline. Use the EXACT final URLs (trailing slashes!).
const PRECACHE = [
  "/login/",
  "/offline/",
  "/static/output.css",
  "/static/fonts.css",
  "/static/message.css",
  "/static/base.css",
  "/static/main.js",
  "/static/icons/192.png",
  "/static/icons/monochrome.png",
  "/static/icons/favicon.ico",
];

const BATCH_RE = /^\/batches\/batch\/\d+\/students\/?$/;

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then((cache) => cache.addAll(PRECACHE))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;

  // Never touch non-GET (login POST, API writes) — straight to network.
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return; // ignore CDNs, etc.

  // Static assets: fast from cache, refreshed in the background.
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(staleWhileRevalidate(request));
    return;
  }

  // Page navigations: network-first with offline fallback.
  if (request.mode === "navigate") {
    event.respondWith(handleNavigation(request, url));
    return;
  }

  // Everything else (your scroll/API calls): leave alone -> network only.
});

async function staleWhileRevalidate(request) {
  const cache = await caches.open(STATIC_CACHE);
  const cached = await cache.match(request);
  const network = fetch(request)
    .then((resp) => {
      if (resp && resp.ok) cache.put(request, resp.clone());
      return resp;
    })
    .catch(() => cached);
  return cached || network;
}

async function handleNavigation(request, url) {
  const isBatchPage = BATCH_RE.test(url.pathname);
  try {
    let response = await fetch(request);
    response = await stripRedirect(response); // see note below
    if (isBatchPage && response.ok) {
      const cache = await caches.open(BATCH_CACHE);
      cache.put(request, response.clone());    // save this batch for offline
    }
    return response;
  } catch (err) {
    // Offline.
    const cached = await caches.match(request);
    if (cached) return cached;                 // visited this batch before
    const offline = await caches.match("/offline/");
    return offline || Response.error();        // otherwise the offline page
  }
}

// A "redirected" response (Django's APPEND_SLASH) can't be replayed for a
// navigation — the browser throws. Rebuild a clean copy without the flag.
async function stripRedirect(response) {
  if (!response.redirected) return response;
  const body = await response.blob();
  return new Response(body, {
    status: response.status,
    statusText: response.statusText,
    headers: response.headers,
  });
}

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