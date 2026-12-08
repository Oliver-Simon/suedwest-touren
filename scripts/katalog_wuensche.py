#!/usr/bin/env python3
"""Own tours marked "⭐ Für den Katalog vormerken" in the app → one GPX + metadata each, as input for adding
them to the catalogue on the computer.

Input: the app's backup file (Gemerkt → Sichern, JSON with "userTours") or a localStorage dump
({"sw:userTours": "<json>"}). The output directory should be a private one (never the repo): the tracks are
the user's own planning.

usage: python3 scripts/katalog_wuensche.py <backup.json> <output-dir>
"""
import json
import os
import sys
from xml.sax.saxutils import escape


def decode_poly5(s: str) -> list[tuple[float, float]]:
    pts, i, lat, lon = [], 0, 0, 0
    while i < len(s):
        vals = []
        for _ in range(2):
            shift = res = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                res |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            vals.append(~(res >> 1) if res & 1 else res >> 1)
        lat += vals[0]
        lon += vals[1]
        pts.append((lat / 1e5, lon / 1e5))
    return pts


def load_tours(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if isinstance(d, dict) and isinstance(d.get("userTours"), list):
        return d["userTours"]
    raw = d.get("sw:userTours") if isinstance(d, dict) else None
    return json.loads(raw) if isinstance(raw, str) else []


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    tours = [t for t in load_tours(sys.argv[1]) if isinstance(t, dict) and t.get("source") == "user" and t.get("catalogWish")]
    out = sys.argv[2]
    os.makedirs(out, mode=0o700, exist_ok=True)
    meta = []
    for t in tours:
        title = (t.get("title") or {}).get("de") or t.get("id")
        h, tr = t.get("hike") or {}, t.get("transit") or {}
        pts = decode_poly5(h.get("poly5") or "")
        gpx = None
        if len(pts) > 1:
            gpx = f"{t['id']}.gpx"
            seg = "".join(f'<trkpt lat="{la:.5f}" lon="{lo:.5f}"/>' for la, lo in pts)
            with open(os.path.join(out, gpx), "w", encoding="utf-8") as f:
                f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="suedwest-touren" xmlns="http://www.topografix.com/GPX/1/1">'
                        f"<trk><name>{escape(title)}</name><trkseg>{seg}</trkseg></trk></gpx>\n")
        meta.append({"id": t["id"], "title": title, "note": t.get("note", ""), "difficulty": t.get("difficulty"), "ring": t.get("ring"),
                     "distKm": h.get("distKm"), "walkMin": h.get("walkMin"), "elevGainM": h.get("elevGainM"),
                     "startStop": (tr.get("startStop") or {}).get("name"), "endStop": (tr.get("endStop") or {}).get("name"),
                     "placeOnly": bool(t.get("placeOnly")), "link": t.get("link", ""), "gpx": gpx})
    with open(os.path.join(out, "katalog_wuensche.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"{len(meta)} vorgemerkte Touren → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
