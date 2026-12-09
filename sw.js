// Südwest-Touren service worker
// - App shell precached once per version; tour photos in their own stable cache "suedwest-img-v1":
//   an update loads only new or changed photos (content hash from the build), not all ~180 again
// - index.html served cache-first and revalidated in the background (stale-while-revalidate)
// - Map tiles: CORS requests only (no opaque responses → no quota padding), up to 3000 tiles
// - Only caches with the "suedwest-" prefix are ever deleted (the origin is shared with other PWAs)
const VERSION = "suedwest-20261209-091310";
const PREFIX = "suedwest-";
const SHELL = ["./", "./manifest.json", "./icon-192.png", "./icon-512.png", "./icon-maskable-512.png"];
const IMAGES = {"img/w/ahlmuehle-aussichtspunkt-schuhmacherfelsen.webp": "8f1b313cd1", "img/w/alb-murg-bus-baden-baden-gaggenau-ettlingen.webp": "23872b6b52", "img/w/albtal-falkenstein-bad-herrenalb.webp": "854e352acd", "img/w/allerheiligen-wasserfaelle-oppenau.webp": "067284647d", "img/w/almersberg-eusserthal-albersweiler.webp": "f9b533a114", "img/w/annweiler-rehbergturm.webp": "76b2b952eb", "img/w/annweiler-sarnstall-adelberg-aussicht.webp": "d26e34a02a", "img/w/aussicht-bingen-klopp-rochusberg.webp": "ae315e1af8", "img/w/aussicht-burg-hornberg-neckarzimmern.webp": "c1d2592414", "img/w/aussicht-burg-steinsberg-kraichgau.webp": "1bff4d6a84", "img/w/aussicht-ehrenbreitstein-koblenz.webp": "19096e6299", "img/w/aussicht-freiburg-schlossbergturm.webp": "ff6f41b840", "img/w/aussicht-rotenfels-bastei-nahe.webp": "43d4ab1078", "img/w/bad-bergzabern-kurpark-runde.webp": "1e6428a687", "img/w/bad-herrenalb-kullenmuehle.webp": "4822d39be3", "img/w/bad-wildbad-sommerberg-baumwipfelpfad.webp": "7c0df368c0", "img/w/bahnrunde-grosse-schwarzwald-achterbahn.webp": "2065f5a99c", "img/w/bahnrunde-hoellental-dreiseen-schwarzwaldbahn.webp": "953cdef7ae", "img/w/bahnrunde-mittelrhein-hunsrueckbahn-rheinhessen.webp": "02898b9829", "img/w/bahnrunde-nagoldtal-hermann-hesse-bahn.webp": "b2e06d83c7", "img/w/bahnrunde-nordpfalz-lautertal-glan-alsenz.webp": "04c20927c3", "img/w/bahnrunde-oberes-donautal-schwarzwaldbahn.webp": "2f8cf106ec", "img/w/bahnrunde-odenwaldbahn-neckartal-bergstrasse.webp": "e0c04728a0", "img/w/bahnrunde-westfranken-main-madonnenland-neckar.webp": "c5040ebcf0", "img/w/bauland-franken-bus-buchen-odenw-wuerzburg-hbf.webp": "67c4785cc6", "img/w/bergstrasse-auerbacher-schloss-weinlagen.webp": "cbffc908a3", "img/w/bergstrasse-starkenburg-heppenheim.webp": "05dbd56a89", "img/w/boppard-buchholz-vierseenblick-mittelrhein.webp": "c52e228c82", "img/w/buchen-odenwald-bus-rueckfahrt.webp": "69d9f9afa7", "img/w/buchklingen-weinheim-schlossbergterrasse.webp": "3f02f80ed0", "img/w/burg-trifels-leinsweiler.webp": "055ff60335", "img/w/burg-windeck-buehlertal-bosch.webp": "de9cbf662f", "img/w/busrunde-albtal-kaeppele-murgtal-x44.webp": "62e5884491", "img/w/busrunde-elztal-simonswald-furtwangen-triberg.webp": "10d3621efb", "img/w/busrunde-enztal-x78-murgtal.webp": "a757865350", "img/w/busrunde-kandel-glottertal-st-maergen-120-112.webp": "a3f35d4cf0", "img/w/busrunde-nationalpark-erbeskopf-800-890.webp": "fe6820bcc7", "img/w/busrunde-rheinhessen-hiwwel-schweiz-660-440.webp": "21ff350a2c", "img/w/busrunde-schauinsland-notschrei-feldberg-140-7300.webp": "c1f46ae370", "img/w/busrunde-suedpfalz-weintor-wissembourg-lauterbourg.webp": "c9c03f76bc", "img/w/busrunde-taunus-x72-idstein-lahn.webp": "176cd04915", "img/w/busrunde-ueberwald-neckartal-681-685.webp": "29bffadc7e", "img/w/busrunde-wolftal-kniebis-murgtal-f13.webp": "6f4cc5baa6", "img/w/calw-kloster-hirsau-nagoldtal.webp": "21083a9443", "img/w/chain-drei-buchen-orensfelsen-godramstein.webp": "2bf6638802", "img/w/chain-edenkoben-rietburgbahn-ludwigsturm-weyher.webp": "e4abe82690", "img/w/chain-gertelbach-sand-schwarzenbach.webp": "1222e1a7ce", "img/w/chain-korsika-eiterbach-siedelsbrunn.webp": "ae9e5457e5", "img/w/chain-rhodt-rietburg-loop.webp": "1d6900c4b5", "img/w/chain-rietburg-weyher-loop.webp": "7130ca9494", "img/w/cramerhaus-burg-lindelbrunn.webp": "9333979f5b", "img/w/deidesheim-wachtenburg-wachenheim.webp": "5d29b803e7", "img/w/dimbach-darstein-wasgau-felsenweg.webp": "2960e48f1a", "img/w/doerrenbach-staeffelsberg-runde.webp": "86d272d9e9", "img/w/dossenheim-strahlenburg-schriesheim.webp": "9cd510f436", "img/w/drei-buchen-burg-meistersel.webp": "98852d408f", "img/w/drei-buchen-orensfelsen.webp": "2bf6638802", "img/w/drei-eichen-burg-guttenberg.webp": "a20f85b3d1", "img/w/eberbach-ledigsberg-neckarblick.webp": "d0513bd92e", "img/w/ebersteinburg-battertfelsen-altes-schloss-westrunde.webp": "e25a427f3c", "img/w/ebersteinburg-nordost-rundtour.webp": "9a531bcdd8", "img/w/edenkoben-ludwigshoehe-rietburgbahn.webp": "e4abe82690", "img/w/enz-albtal-verbindung-pforzheim-bad-herrenalb.webp": "d89a705de0", "img/w/enztal-schwarzwaldtour-bad-wildbad-via-calw.webp": "e8f9e54f1e", "img/w/erlenbach-bei-dahn-niederschlettenbach.webp": "35baf61727", "img/w/eschbach-burg-madenburg.webp": "7f803b7cda", "img/w/eschkopfturm-elmstein-pfalz.webp": "49c8e5467d", "img/w/freiolsheim-mahlberg-rundtour.webp": "85cafc5995", "img/w/gengenbach-altstadt-kastelberg.webp": "4a0225389b", "img/w/geroldsauer-wasserfall-baden-baden.webp": "eb0e991d67", "img/w/gmaps-fuerth-odenwald-weschnitztal.webp": "3b04dd4898", "img/w/gmaps-grosse-wiese-gernsbach.webp": "834202b096", "img/w/gmaps-historische-walddusche-gleisweiler.webp": "acb6e50eb3", "img/w/gmaps-kallstadt-bismarckturm-weinstrasse.webp": "733de0561b", "img/w/gmaps-rosskopf-freiburg-schwarzwald.webp": "9f5ce8fffd", "img/w/gmaps-xxl-liegebank-goetzenstein-birkenau.webp": "0cd7066ec2", "img/w/godramstein-frankweiler-orensfelsen.webp": "2bf6638802", "img/w/hambacher-schloss-neustadt.webp": "5a9d8c5214", "img/w/hauenstein-felsenrunde-ortsmitte.webp": "1644ecccbd", "img/w/hauenstein-schwanheim.webp": "5040cbc8f9", "img/w/heidelberg-heiligenberg-handschuhsheim-neuenheim.webp": "33bb8163d7", "img/w/heidelberger-hoehenbus-neuenheim-ziegelhausen-langer.webp": "76ef0d4220", "img/w/herrenwies-badener-hoehe-friedrichsturm-rundtour.webp": "1222e1a7ce", "img/w/hoeningen-sonnenwende-bad-duerkheim.webp": "c3a4e2a7ff", "img/w/hornisgrinde-turm-kaltenbrunnen.webp": "9d84df30f5", "img/w/idar-oberstein-markt-felsenkirche-schloss.webp": "46e25d2778", "img/w/kaiserslautern-betzenberg-moelschbach.webp": "5d34feb625", "img/w/kalmit-gipfel-maikammer.webp": "79cc94f6a3", "img/w/kaltenbronn-gaistal-talwiese.webp": "8388b61dc5", "img/w/kaltenbronn-teufelsmuehle-gaistal-bernbach.webp": "62e5884491", "img/w/karlstalschlucht-trippstadt-pavillon.webp": "3d5e7f3a03", "img/w/katzenbuckel-gipfelrunde-waldkatzenbach.webp": "8228a95030", "img/w/klingenmuenster-burg-landeck-pfalzklinikum.webp": "4b9e979145", "img/w/kraichgau-panoramatour-nach-karlsruhe-ueber-eppingen.webp": "e345846bf7", "img/w/kurpfalz-bus-s6-grosssachsen-schwetzingen-wiesloch.webp": "6adf47281b", "img/w/limburg-hardenburg-bad-duerkheim.webp": "d2518d57ea", "img/w/loehrbach-unter-abtsteinach.webp": "ddad01c10e", "img/w/loffenau-hoerden-murgtal.webp": "b245ebadc1", "img/w/ludwigsdorf-korsika-eiterbach.webp": "128f2fb083", "img/w/ludwigsturm-weyher-altes-rathaus.webp": "7b265c9fd3", "img/w/lug-wernersberger-geierstein.webp": "f9870324ec", "img/w/main-tauber-tour-wertheim-wuerzburg-hbf.webp": "111ce0dbdd", "img/w/mainviereck-bus-miltenberg-wuerzburg-hbf.webp": "38a6762457", "img/w/mummelsee-hornisgrinde-rundtour.webp": "832627c38f", "img/w/mummelsee-hornisgrinde-unterstmatt.webp": "42f995723b", "img/w/nationalpark-querung-ottenhoefen-hornisgrinde-oppena.webp": "816882ec42", "img/w/neckartal-heidelberg-koenigstuhl-schloss.webp": "787ed80582", "img/w/neckartal-ladenburg-altstadt-neckarwiese.webp": "246ea5f49f", "img/w/neckartal-stauferstadt-bad-wimpfen-via-heinsheim.webp": "64042ae303", "img/w/neckartal-vierburgensteig-dilsberg.webp": "35ad9304ce", "img/w/nieder-liebersbach-weinheim-bergstrasse.webp": "affc64670e", "img/w/nordpfalz-bahn-bus-bad-duerkheim-kirchheimbolanden.webp": "2e0d401af4", "img/w/not-gottes-kapelle-melibokus-turm.webp": "960055296d", "img/w/nothweiler-rundtour-weglenburg-felsland.webp": "377f095d54", "img/w/oberzent-kortelshuette-hirschhorn-bf.webp": "646fac596c", "img/w/oberzent-rothenberg-hirschhorn-bf.webp": "81bf69cf83", "img/w/odenwald-felsenmeer-lautertal.webp": "2c1e27bb1d", "img/w/odenwald-franken-tour-mosbach-wuerzburg-hbf.webp": "359105fd51", "img/w/odenwald-kraehberg-kailbach.webp": "129f975a9e", "img/w/odenwald-main-buslinie-eberbach-wuerzburg-hbf.webp": "d9893bbae4", "img/w/odenwald-michelstadt-erbach-fachwerk.webp": "072633e977", "img/w/odenwald-ohrsberg-tower-eberbach.webp": "301e928d96", "img/w/ortenau-korridor-kehl-rathaus-offenburg-buehl.webp": "62b940db16", "img/w/pair-gertelbachschlucht-sand-kapelle-buehlertal.webp": "576ea1ea3b", "img/w/pair-loreley-plateau-taunus-runde-st-goarshausen-nas.webp": "b255777158", "img/w/pair-neckar-odenwald-runde-eberbach-mosbach-aglaster.webp": "56dc1b46ba", "img/w/pair-odenwald-dreilaender-runde-eulbach-amorbach-mud.webp": "887196a605", "img/w/pair-odenwald-main-querung-mudau-miltenberg-moemling.webp": "225040406c", "img/w/pair-pfaelzerwald-busrunde-ramstein-fischbach-franke.webp": "08471a1edb", "img/w/pair-rastatt-rhein-runde-via-blankenloch-illingen.webp": "2cb176d719", "img/w/pair-renchtal-ortenau-runde-sasbachried-oppenau-offe.webp": "067284647d", "img/w/pair-spessart-main-runde-rothenbuch-lohr-am-main-wue.webp": "ff88545e5a", "img/w/r360-achern-freudenstadt.webp": "6f4cc5baa6", "img/w/r360-bad-bergzabern-annweiler.webp": "b4eb5de752", "img/w/r360-bad-herrenalb-buehl-rastatt.webp": "3e54c7c858", "img/w/r360-bad-herrenalb-buehl.webp": "29a00c9307", "img/w/r360-baumholder-idar-oberstein.webp": "8c51ed3058", "img/w/r360-bd-gruenstadt-wo.webp": "8767e4cfc6", "img/w/r360-eberbach-miltenberg.webp": "4b841e8c79", "img/w/r360-forbach-buehl.webp": "971d0b995a", "img/w/r360-grosser-feldberg.webp": "35e84f3d1d", "img/w/r360-homburg-kusel.webp": "990c1b6de3", "img/w/r360-k-town-trippstadt-waldfischbach.webp": "805fb66aec", "img/w/r360-karlsruhe-heilbronn.webp": "b8eabf484c", "img/w/r360-koblenz-limburg.webp": "d7cffb4c07", "img/w/r360-lambrecht.webp": "9332679761", "img/w/r360-landau-germersheim.webp": "448742c439", "img/w/r360-neue-buslinie-gross-rohrheim-huettenfeld.webp": "58bbc6e8d4", "img/w/r360-neue-runde-gernsheim.webp": "6e2ff4c094", "img/w/r360-nothweiler-oder-dahn-stunde-pause-tour.webp": "3deef4b34c", "img/w/r360-rammstein-landstuhl.webp": "fff40ec480", "img/w/ranschbach-schuhmacherfelsen.webp": "0300cc03bf", "img/w/rhodt-mitte-rietburgbahn.webp": "b161d3a09d", "img/w/ried-bergstrasse-bus-610-worms-huettenfeld-bensheim.webp": "b7d3bdfec0", "img/w/rietburg-ludwigsturm.webp": "7130ca9494", "img/w/rietburg-rhodt-unter-rietburg.webp": "991571b677", "img/w/sand-friedrichsturm-schwarzenbachtalsperre.webp": "2d9d0728f3", "img/w/sankenbach-wasserfall-baiersbronn.webp": "fae1466448", "img/w/sasbachwalden-alde-gott-gaisholl.webp": "31c716d620", "img/w/schwarzwald-querspange-karlsruhe-gruenwettersbach-pf.webp": "c7cd4c7d92", "img/w/schwarzwaldhochstrasse-achern-oppenau-ruhestein.webp": "544884cde3", "img/w/siedelsbrunn-buddhas-weg-eiterbach.webp": "0ae91c8a6e", "img/w/spessart-jaegerwiese-rothenbuch.webp": "84ff01044c", "img/w/spessart-odenwald-korridor-miltenberg-wildensee-heid.webp": "60e28fc788", "img/w/stadt-esslingen-ludwigsburg-barock.webp": "bffd30248d", "img/w/stadt-maulbronn-bretten-kraichgau.webp": "cbc0391304", "img/w/stadt-seligenstadt-aschaffenburg-main.webp": "fce1e3689d", "img/w/stadt-speyer-schwetzingen-kurpfalz.webp": "9a58dd2823", "img/w/stadt-staufen-breisach-kaiserstuhl.webp": "7dc097b78d", "img/w/suedpfalz-buslinie-wiesloch-walldorf-klingenmuenster.webp": "d1a2e73289", "img/w/teufelstisch-hinterweidenthal.webp": "52d6e96fa3", "img/w/triberger-wasserfaelle-schwarzwaldbahn.webp": "3db7a0d160", "img/w/varnhalt-yburg.webp": "85096069b5", "img/w/voelkersbach-malsch.webp": "3fc0cba7a9", "img/w/wattkopf-bismarckturm-ettlingen.webp": "6955839a2f", "img/w/weinbiet-gimmeldingen-haardt.webp": "d6d33271df", "img/w/weinstrasse-bus-500-st-martin-burrweiler-landau.webp": "f4e5bf3f51", "img/w/wenschdorf-haagsaussicht-miltenberg.webp": "60e5531891", "img/w/weyher-rietburgbahn.webp": "37191ba783", "img/w/winterkasten-bismarckwarte-lindenfels.webp": "24297c6d02", "img/w/zwingenberg-baden-wolfsschlucht.webp": "89fd4bb9b4"};  // {"img/w/<id>.webp": "<content hash>"}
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
