// Südwest-Touren service worker
// - App shell precached once per version; tour photos in their own stable cache "suedwest-img-v1":
//   an update loads only new or changed photos (content hash from the build), not all ~180 again
// - index.html served cache-first and revalidated in the background (stale-while-revalidate)
// - Map tiles: CORS requests only (no opaque responses → no quota padding), up to 3000 tiles
// - Only caches with the "suedwest-" prefix are ever deleted (the origin is shared with other PWAs)
const VERSION = "__VERSION__";
const PREFIX = "suedwest-";
const SHELL = ["./", "./manifest.json", "./icon-192.png", "./icon-512.png", "./icon-maskable-512.png"];
const IMAGES = __IMAGES__;  // {"img/w/<id>.webp": "<content hash>"}
const IMG_CACHE = "suedwest-img-v1";
const IMG_TAGS_KEY = new URL("./__img_tags__", self.location).href;
const TILE_CACHE = "suedwest-tiles-v2";
const TILE_HOSTS = [
  "tile.openstreetmap.org",
  "a.tile.opentopomap.org",
  "b.tile.opentopomap.org",
  "c.tile.opentopomap.org",
  "tile.waymarkedtrails.org",
  "a.tiles.openrailwaymap.org",
  "b.tiles.openrailwaymap.org",
  "c.tiles.openrailwaymap.org",
  "tile.memomaps.de",
  "a.tile-cyclosm.openstreetmap.fr",
  "b.tile-cyclosm.openstreetmap.fr",
  "c.tile-cyclosm.openstreetmap.fr",
  "server.arcgisonline.com"
];
const MAX_TILES = 3000;
const SHELL_KEY = new URL("./", self.location).href;

// the app itself all-or-nothing; the photos one by one – a single photo missing (dead spot, 404) must not
// stop the update (it is fetched again when shown)
async function readImgTags(c) {
  try { const r = await c.match(IMG_TAGS_KEY); return r ? await r.json() : {}; } catch (err) { return {}; }
}
async function cacheImages() {
  const c = await caches.open(IMG_CACHE);
  const tags = await readImgTags(c);
  const have = new Set((await c.keys()).map(r => r.url));
  const todo = Object.keys(IMAGES).filter(u => {
    const abs = new URL(u, self.location).href;
    return !have.has(abs) || tags[u] !== IMAGES[u];
  });
  for (let i = 0; i < todo.length; i += 12) {
    await Promise.allSettled(todo.slice(i, i + 12).map(async u => {
      const res = await fetch(new Request(u, {cache: "reload"}));
      if (!res.ok) throw new Error(String(res.status));
      await c.put(new URL(u, self.location).href, res);
      tags[u] = IMAGES[u];
    }));
  }
  await c.put(IMG_TAGS_KEY, new Response(JSON.stringify(tags), {headers: {"Content-Type": "application/json"}}));
}
// photos no longer in the catalogue leave the photo cache (only our own cache is touched)
async function pruneImages() {
  const c = await caches.open(IMG_CACHE);
  const keep = new Set(Object.keys(IMAGES).map(u => new URL(u, self.location).href).concat(IMG_TAGS_KEY));
  const keys = await c.keys();
  await Promise.all(keys.filter(r => !keep.has(r.url)).map(r => c.delete(r)));
}
self.addEventListener("install", e => {
  e.waitUntil(
    caches.open(VERSION)
      .then(c => c.addAll(SHELL.map(u => new Request(u, {cache: "reload"}))))
      .then(() => cacheImages().catch(() => {}))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys
      .filter(k => k.startsWith(PREFIX) && k !== VERSION && k !== TILE_CACHE && k !== SHARE_CACHE && k !== IMG_CACHE)
      .map(k => caches.delete(k))))
    .then(() => pruneImages().catch(() => {}))
    .then(() => caches.open(TILE_CACHE).then(trimTiles).catch(() => {}))
    .then(() => self.clients.claim()));
});

let tilePuts = 0;
let trimming = false;
async function trimTiles(cache) {
  if (trimming) return;
  trimming = true;
  try {
    const keys = await cache.keys();
    const extra = keys.slice(0, Math.max(0, keys.length - MAX_TILES));
    await Promise.all(extra.map(k => cache.delete(k)));
  } finally {
    trimming = false;
  }
}

async function tileResponse(req) {
  const cache = await caches.open(TILE_CACHE);
  const hit = await cache.match(req);
  if (hit) return hit;
  try {
    const res = await fetch(req);
    if (res.ok && res.type !== "opaque") {
      await cache.put(req, res.clone());
      if (++tilePuts % 50 === 0 || Math.random() < 0.02) trimTiles(cache);
    }
    return res;
  } catch (err) {
    return new Response("", {status: 504, statusText: "Offline"});
  }
}

async function shellResponse(e) {
  const cache = await caches.open(VERSION);
  const cached = await cache.match(SHELL_KEY);
  const refresh = fetch(SHELL_KEY, {cache: "no-cache"})
    .then(res => {
      if (res.ok) return cache.put(SHELL_KEY, res.clone()).then(() => res);
      return res;
    })
    .catch(() => null);
  if (cached) {
    e.waitUntil(refresh);
    return cached;
  }
  return (await refresh) || new Response("Offline", {status: 503, headers: {"Content-Type": "text/plain; charset=utf-8"}});
}

async function assetResponse(req, rel) {
  const isImg = Object.prototype.hasOwnProperty.call(IMAGES, rel);
  const cache = await caches.open(isImg ? IMG_CACHE : VERSION);
  const hit = await cache.match(req, {ignoreSearch: true});
  if (hit) return hit;
  try {
    const res = await fetch(req);
    if (res.ok && res.type === "basic") cache.put(req, res.clone());
    return res;
  } catch (err) {
    return (await caches.match(req, {ignoreSearch: true})) || new Response("", {status: 504, statusText: "Offline"});
  }
}

// Web Share Target (manifest.share_target): RegioNavigator text / Mapy GPX → stored, page picks it up via ?share=1
const SHARE_CACHE = "suedwest-share";
async function handleShareTarget(req) {
  try {
    const fd = await req.formData();
    const file = fd.get("file");
    let payload;
    if (file && typeof file === "object" && file.size) {
      payload = {kind: "file", name: file.name || "", text: await file.text(), note: String(fd.get("text") || "")};
    } else {
      const text = [fd.get("title"), fd.get("text"), fd.get("url")].filter(Boolean).join("\n");
      payload = {kind: "text", name: String(fd.get("title") || ""), text};
    }
    const cache = await caches.open(SHARE_CACHE);
    await cache.put(new URL("./__shared__", self.location).href, new Response(JSON.stringify(payload), {headers: {"Content-Type": "application/json"}}));
  } catch (err) {}
  return Response.redirect(new URL("./?share=1", self.location).href, 303);
}

self.addEventListener("fetch", e => {
  if (e.request.method === "POST" && new URL(e.request.url).pathname.endsWith("/share-target")) {
    e.respondWith(handleShareTarget(e.request));
    return;
  }
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (TILE_HOSTS.includes(url.hostname)) {
    e.respondWith(tileResponse(req));
    return;
  }
  if (url.origin !== self.location.origin) return;
  const scope = new URL("./", self.location).pathname;
  if (!url.pathname.startsWith(scope)) return;
  const rel = url.pathname.slice(scope.length);
  if (req.mode === "navigate" || rel === "" || rel === "index.html") {
    e.respondWith(shellResponse(e));
    return;
  }
  if (rel === "sw.js") return;
  e.respondWith(assetResponse(req, rel));
});

// Reminder notifications (shown via registration.showNotification): tap brings the app to the front.
self.addEventListener("notificationclick", e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(list => {
    for (const c of list) if ("focus" in c) return c.focus();
    return self.clients.openWindow ? self.clients.openWindow("./") : undefined;
  }));
});
