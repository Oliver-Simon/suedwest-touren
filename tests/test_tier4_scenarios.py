"""Tier 4 — Real-World End-to-End Scenario Tests (17 tests: T4-001 .. T4-017)."""

from __future__ import annotations

import json
import math
import re
import unittest
from typing import Any

from tests.common import (
    AppUI,
    ContractLoader,
    MobileAppHarness,
    StaticServer,
    TestConfig,
    compute_hike_stay,
    compute_transfers,
    is_forbidden_fernverkehr,
    skip_unless_live,
    validate_gpx_xml,
)


def _cfg_loader() -> tuple[TestConfig, ContractLoader]:
    cfg = TestConfig.from_env()
    return cfg, ContractLoader(cfg)


class TestTier4Scenarios(unittest.TestCase):
    def test_t4_001_weekend_pfaelzerwald_hike_from_jugenheim(self) -> None:
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.select_day("sa")
            ui.click_filter(r"Pfälzerwald")
            self.assertGreater(ui.card_count(), 0)
            ui.open_card_index(0)
            txt = ui.detail_text()
            self.assertRegex(txt, r"\d{2}:\d{2}")
            self.assertGreater(ui.map_path_count(), 0)
            exp = h.page.locator("#detail details summary, #detail button").filter(
                has_text=re.compile(r"Zwischenhalt|Stops", re.I)
            ).first
            if exp.count() > 0:
                exp.click()
            fname, gpx_txt = ui.download_gpx()
            self.assertTrue(fname.endswith(".gpx"))
            validate_gpx_xml(gpx_txt)
            links = ui.detail_links()
            self.assertTrue(links["db"], "Missing DB deep link")
            self.assertIn("#sts=true", links["db"][0])
            h.assert_zero_errors("T4-001")

    def test_t4_002_spontaneous_after_work_evening_sun_from_karlsruhe(self) -> None:
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.switch_base("karlsruhe")
            ui.select_day("wd")
            ui.click_filter(r"Abendsonne")
            ui.set_feasible_time("15:30")
            if ui.card_count() == 0:
                ui.set_feasible_time("12:00")
            self.assertGreater(ui.card_count(), 0)
            ui.open_card_index(0)
            links = ui.detail_links()
            self.assertTrue(links["gmaps"] and links["mvv"])
            h.assert_zero_errors("T4-002")

    def test_t4_003_visiting_heidelberg_home_modal_and_dark_mode(self) -> None:
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.open_home_modal()
            ui.home_modal_locator().locator("button").filter(has_text=re.compile(r"Heidelberg Hbf", re.I)).first.click()
            h.page.wait_for_timeout(200)
            self.assertIn("Heidelberg", ui.header_text())
            ui.toggle_theme()
            ui.click_filter(r"Odenwald")
            self.assertGreater(ui.card_count(), 0)
            ui.open_card_index(0)
            loaded = h.page.evaluate(
                "() => Array.from(document.querySelectorAll('#detail img, main img')).some(i => i.complete && i.naturalWidth > 0)"
            )
            self.assertTrue(loaded)
            ui.go_back()
            ui.open_home_modal()
            ui.home_modal_locator().locator("#resetHomeBtn, button").filter(
                has_text=re.compile(r"Zurücksetzen|Reset", re.I)
            ).first.click()
            h.assert_zero_errors("T4-003")

    def test_t4_004_english_guest_full_journey_with_reload_persistence(self) -> None:
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.switch_base("karlsruhe")
            ui.toggle_lang()
            ui.click_filter(r"New Discoveries")
            ui.click_filter(r"Black Forest")
            self.assertGreater(ui.card_count(), 0)
            ui.open_card_index(0)
            self.assertNotIn("undefined", ui.detail_text())
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            self.assertIn("Karlsruhe", ui.header_text())
            self.assertRegex(h.page.locator("body").inner_text(), r"Black Forest|New Discoveries")
            h.assert_zero_errors("T4-004")

    def test_t4_005_true_offline_trail_usage_in_pwa(self) -> None:
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness(offline_allowed=True) as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            h.page.evaluate("() => navigator.serviceWorker ? navigator.serviceWorker.ready.then(() => true) : false")
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            ui.open_card_index(0)
            ui.go_back()
            h.context.set_offline(True)
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            ui.click_filter(r"Meine Mapy")
            self.assertGreater(ui.card_count(), 0)
            ui.open_card_index(0)
            self.assertGreater(ui.map_path_count(), 0)
            _, gpx_txt = ui.download_gpx()
            validate_gpx_xml(gpx_txt)
            h.assert_zero_errors("T4-005")

    def test_t4_006_standalone_single_file_full_offline_journey(self) -> None:
        cfg, _ = _cfg_loader()
        with MobileAppHarness(offline_allowed=True) as h:
            h.page.route("http*://**", lambda route: route.abort())
            ui = AppUI(h.page)
            ui.open_url(cfg.standalone_path.resolve().as_uri())
            ui.switch_base("karlsruhe")
            ui.select_day("sa")
            ui.click_filter(r"Schwarzwald")
            ui.click_filter(r"^Alle$")
            ui.fill_search("Bad")
            ui.fill_search("")
            ui.toggle_lang()
            ui.toggle_theme()
            ui.open_card_index(0)
            fname, gpx_txt = ui.download_gpx()
            self.assertTrue(fname.endswith(".gpx"))
            validate_gpx_xml(gpx_txt)
            self.assertEqual(h.external_requests, [])
            h.assert_zero_errors("T4-006")

    def test_t4_007_rural_sunday_and_ruftaxi_or_unroutable_journey(self) -> None:
        cfg, loader = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.select_day("so")
            ui.open_card_index(0)
            ui.select_day("sa")
            self.assertRegex(ui.detail_text(), r"\d{2}:\d{2}")
            h.assert_zero_errors("T4-007")

    def test_t4_008_exhaustive_catalog_and_ui_smoke_sweep(self) -> None:
        cfg, loader = _cfg_loader()
        data = loader.data_json()
        for t in data["tours"]:
            wmin = loader.walk_min(t)
            for b in ("jugenheim", "karlsruhe"):
                for d in ("wd", "sa", "so"):
                    p = loader.plans_for(t)[b][d]
                    if not loader.is_plan_routable(p):
                        continue
                    for seg in p["fwd"] + p["rev"]:
                        self.assertIsNone(is_forbidden_fernverkehr(seg))
                    for _, _, gap, _ in compute_transfers(p["fwd"]) + compute_transfers(p["rev"]):
                        self.assertGreaterEqual(gap, 4)
                    if wmin > 0:
                        self.assertGreaterEqual(compute_hike_stay(p["fwd"], p["rev"]), wmin + 30)
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            for idx in range(min(10, ui.card_count())):
                ui.open_card_index(idx)
                ok = h.page.evaluate(
                    "() => Array.from(document.querySelectorAll('#detail img, main img')).some(i => i.complete && i.naturalWidth > 0)"
                )
                self.assertTrue(ok)
                ui.go_back()
            h.assert_zero_errors("T4-008")

    def test_t4_009_map_timeline_navigation_and_gps_tracking(self) -> None:
        cfg, loader = _cfg_loader()
        gpx_tour = next((t for t in loader.data_json()["tours"] if (t.get("hike") or {}).get("hasGpx")), loader.data_json()["tours"][0])
        sc = (gpx_tour.get("hike") or {}).get("startCoord") or [49.46, 8.17]
        with StaticServer(cfg.root) as srv, MobileAppHarness(
            geolocation={"latitude": float(sc[0]), "longitude": float(sc[1])}
        ) as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.open_card_matching(re.escape(loader.tour_title(gpx_tour, "de")[:18]))
            for sel in ("#layerBtn", "#fitBtn", "#fullBtn", "#miniBtn", "#gpsBtn"):
                b = h.page.locator(sel).first
                if b.count() > 0 and b.is_visible():
                    b.click()
                    h.page.wait_for_timeout(120)
            h.assert_zero_errors("T4-009")

    def test_t4_010_commute_hygiene_and_gpx_dedup_e2e_audit(self) -> None:
        cfg, loader = _cfg_loader()
        excl_blob = json.dumps(loader.excluded_shortcuts(), ensure_ascii=False).lower()
        for kw in ("hochschule süd", "moltkestraße 30", "clay kaserne", "stuttgart universität", "waiblingen", "buy tickets"):
            self.assertIn(kw, excl_blob)
        cat = loader.tours_catalog()
        self.assertEqual(len(cat.get("waypoints") or []), 19)
        loehrbach = [
            gf
            for t in cat.get("tours", [])
            for gf in ((t.get("hike") or {}).get("gpxFiles") or [])
            if "löhrbach" in gf.lower() and "abtsteinach" in gf.lower()
        ]
        self.assertEqual(len(loehrbach), 1)
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            for kw in ("Hochschule Süd", "Moltkestraße 30", "Clay Kaserne", "Buy tickets"):
                ui.fill_search(kw)
                self.assertEqual(ui.card_count(), 0)
            h.assert_zero_errors("T4-010")

    def test_t4_011_responsive_transitions_412_360_1280(self) -> None:
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness(viewport=(412, 915)) as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.open_card_index(0)
            for w, ht in ((412, 915), (360, 740), (1280, 800)):
                h.page.set_viewport_size({"width": w, "height": ht})
                h.page.wait_for_timeout(200)
                sw, iw = ui.scroll_overflow_ok()
                self.assertLessEqual(sw, iw, f"Overflow at {w}x{ht}: {sw} > {iw}")
            h.assert_zero_errors("T4-011")

    def test_t4_012_persistence_and_clean_state_recovery_across_reloads(self) -> None:
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            ui.open_url(srv.base_url)
            ui.switch_base("karlsruhe")
            ui.toggle_lang()
            ui.toggle_theme()
            ui.select_day("sa")
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            ls = h.page.evaluate("() => JSON.stringify(localStorage)")
            self.assertIn("karlsruhe", ls.lower())
            self.assertIn("en", ls.lower())
            # Restore defaults
            ui.switch_base("jugenheim")
            ui.toggle_lang()
            ui.toggle_theme()
            ui.select_day("wd")
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            h.assert_zero_errors("T4-012")

    def test_t4_013_live_github_pages_e2e_acceptance_journey(self) -> None:
        cfg, _ = _cfg_loader()
        skip_unless_live(self, cfg, "Live GitHub Pages full acceptance journey")
        with MobileAppHarness(offline_allowed=True) as h:
            ui = AppUI(h.page)
            ui.open_url(cfg.live_url)
            h.page.evaluate("() => navigator.serviceWorker.ready.then(() => true)")
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            self.assertTrue(h.page.evaluate("() => Boolean(navigator.serviceWorker.controller)"))
            ui.switch_base("karlsruhe")
            ui.click_filter(r"Neue Entdeckungen")
            self.assertGreater(ui.card_count(), 0)
            ui.open_card_index(0)
            fname, gpx_txt = ui.download_gpx()
            self.assertTrue(fname.endswith(".gpx"))
            validate_gpx_xml(gpx_txt)
            links = ui.detail_links()
            self.assertTrue(links["db"] and links["mvv"] and links["gmaps"])
            h.context.set_offline(True)
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            h.assert_zero_errors("T4-013")


# ---------------------------------------------------------------------------------------------------------
# Tagebuch – Jahresrückblick (T4-014 .. T4-017). Synthetic diary data only (no Timeline data in the repo):
# catalog tours done on dated/undated days, reconstructed days, same-day deduplication and edge cases.
# ---------------------------------------------------------------------------------------------------------
def _js_round(v: float) -> int:
    return int(math.floor(v + 0.5))


def _short_tours(loader: ContractLoader) -> list[dict[str, Any]]:
    # catalog tours with non-zero short walks (<= 8 km), so the own outing (12.4 km) is the longest walk
    return [
        t for t in loader.data_json()["tours"]
        if 0.5 <= float((t.get("hike") or {}).get("distKm") or 0) <= 8.0
    ]


def _diary_storage(
    loader: ContractLoader,
    with_legs: bool = True,
    with_same_day: bool = False,
    with_undated: bool = False,
    with_bad_coords: bool = False,
) -> tuple[dict[str, str], dict[str, Any]]:
    tours = _short_tours(loader)
    a, b, c, d = tours[0], tours[1], tours[2], tours[3]
    a_id, b_id, c_id, d_id = a["id"], b["id"], c["id"], d["id"]
    a_dist = float(a["hike"]["distKm"])
    b_dist = float(b["hike"]["distKm"])
    c_dist = float(c["hike"]["distKm"])
    d_dist = float(d["hike"]["distKm"])

    legs_a = [
        {"m": "re", "t0": "08:10", "t1": "08:50", "from": "Bickenbach(Bergstr)", "to": "Mannheim, Hauptbahnhof", "km": 40.0, "line": "RE 60"},
        {"m": "stay", "t0": "09:00", "t1": "14:00", "at": "Weinheim", "walkKm": 9.5},
        {"m": "bus", "t0": "14:10", "t1": "14:40", "from": "Weinheim", "to": "Bensheim, Bahnhof", "km": 12.0, "line": "Bus 670"},
    ]
    legs_d_ride_only = [
        {"m": "rb", "t0": "09:00", "t1": "09:30", "from": "Bickenbach(Bergstr)", "to": "Heidelberg Hbf", "km": 20.0, "line": "RB 68"},
    ]
    legs_own = [
        {"m": "car", "t0": "10:00", "t1": "10:40", "from": "Jugenheim", "to": "Lindenfels", "km": 30.0},
        {"m": "stay", "t0": "10:40", "t1": "15:00", "at": "Lindenfels", "walkKm": 12.4},
        {"m": "car", "t0": "15:00", "t1": "15:40", "from": "Lindenfels", "to": "Jugenheim", "km": 30.0},
    ]
    if with_bad_coords:
        legs_own[0]["fp"] = [None, 8.62]
        legs_own[0]["tp"] = ["bad", 8.78]
    vias = [{"name": "Kaputter Punkt", "lat": 49.5}] if with_bad_coords else []
    own = {
        "id": "user-tl-2025-07-12", "source": "user", "region": "odenwald", "category": "eigene", "ring": True,
        "difficulty": "mittel", "title": {"de": "Wanderung: Lindenfels", "en": "Hike: Lindenfels"},
        "subtitle": {"de": "12.07.2025", "en": "12/07/2025"}, "places": ["Lindenfels", "Lindenfels"],
        "transit": {"kind": "curated", "startStop": {"name": "Lindenfels", "lat": 49.6836, "lon": 8.7808},
                    "endStop": {"name": "Lindenfels", "lat": 49.6836, "lon": 8.7808}, "vias": vias},
        "hike": {"hasGpx": False, "distKm": 0, "elevGainM": 0, "elevLossM": 0, "walkMin": 0, "poly5": "", "elevProfile": [],
                 "startCoord": None, "endCoord": None},
        "durationMin": 300, "plans": {}, "fromTimeline": {"d": "2025-07-12", "part": 0},
        "recon": {"d": "2025-07-12", "legs": legs_own if with_legs else [], "path": ""},
    }
    done = {a_id: "2025-05-01", b_id: "2024-09-14", own["id"]: "2025-07-12"}
    done_log = {a_id: ["2025-05-01"], b_id: ["2025-10-03", "2024-09-14"], own["id"]: ["2025-07-12"]}
    items = [
        {"k": f"tour:{a_id}:2025-05-01", "type": "tour", "id": a_id, "d": "2025-05-01", "status": "yes", "legs": legs_a if with_legs else []},
    ]
    if with_same_day:
        # c on the same day as a (2025-05-01, Thursday) without legs -> must NOT double-count walk or weekday
        done[c_id] = "2025-05-01"
        done_log[c_id] = ["2025-05-01"]
        # d on 2025-08-14 (Thursday) with ride-only legs (walk === 0) -> must fall back to d_dist
        done[d_id] = "2025-08-14"
        done_log[d_id] = ["2025-08-14"]
        items.append({"k": f"tour:{d_id}:2025-08-14", "type": "tour", "id": d_id, "d": "2025-08-14", "status": "yes", "legs": legs_d_ride_only if with_legs else []})
    if with_undated:
        # undated tour: appears under "All" timeline, but review counts only dated tours + "+ 1 ohne Datum"
        u_id = d_id if not with_same_day else tours[4]["id"]
        done[u_id] = ""
    review = {"created": "", "range": [], "days": {}, "items": items}
    storage = {
        "sw:done": json.dumps(done),
        "sw:doneLog": json.dumps(done_log),
        "sw:userTours": json.dumps([own]),
        "sw:tlReview": json.dumps(review),
    }
    meta = {"a_dist": a_dist, "b_dist": b_dist, "c_dist": c_dist, "d_dist": d_dist}
    return storage, meta


def _open_diary(h: MobileAppHarness, ui: AppUI, url: str, storage: dict[str, str]) -> None:
    ui.open_url(url)
    h.page.evaluate(
        "s => { localStorage.clear(); for (const [k, v] of Object.entries(s)) localStorage.setItem(k, v); }",
        storage,
    )
    h.page.reload(wait_until="domcontentloaded")
    ui.wait_for_cards()
    h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
    h.page.wait_for_selector("#journalView .jr-entry", timeout=8000)


class TestTier4YearReview(unittest.TestCase):
    def test_t4_014_year_review_counts_modes_lines_and_walks(self) -> None:
        cfg, loader = _cfg_loader()
        storage, meta = _diary_storage(loader, with_legs=True, with_same_day=True)
        exp_walk = _js_round(9.5 + 12.4 + meta["b_dist"] + meta["d_dist"])
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, storage)
            h.page.locator('[data-jr-year="2025"]').click()
            review = h.page.locator("#jrReview")
            sum_txt = review.locator("summary").inner_text()
            self.assertIn("Jahresrückblick 2025", sum_txt)
            # 5 tours on 4 unique days (a & c share 2025-05-01)
            self.assertIn("5 Touren an 4 Tagen", sum_txt)
            review.locator("summary").click()
            txt = review.inner_text()
            # Tiles: 4 Ausflugstage, 72 km Bus & Bahn (40+12+20), 60 km Auto, exact walk (no c_dist double count, d_dist fallback)
            self.assertRegex(txt, r"4\s*Ausflugs\u00AD?tage")
            self.assertRegex(txt, r"72\s*km Bus & Bahn")
            self.assertRegex(txt, r"60\s*km Auto")
            self.assertRegex(txt, rf"\b{exp_walk}\s*km zu Fuß")
            # the diary tiles above the review show the same km on foot (one number under one label)
            top_txt = h.page.locator("#journalView .jr-shell > .jr-stats").inner_text()
            self.assertRegex(top_txt, rf"\b{exp_walk}\s*km zu Fuß")
            # Mode bars ("So warst du unterwegs")
            modes_txt = review.locator(".jr-modes").inner_text()
            self.assertIn("Zug & S-Bahn", modes_txt)
            self.assertIn("60 km", modes_txt)
            self.assertIn("Bus", modes_txt)
            self.assertIn("12 km", modes_txt)
            self.assertIn("Auto", modes_txt)
            self.assertIn(f"{exp_walk} km", modes_txt)
            # Lines with counts ("Deine Linien")
            lines_txt = review.locator(".jr-toplines").inner_text()
            self.assertRegex(lines_txt, r"RE 60\s*1-mal")
            self.assertRegex(lines_txt, r"Bus 670\s*1-mal")
            self.assertRegex(lines_txt, r"RB 68\s*1-mal")
            # Month bars accessible labels
            col_labels = [
                review.locator(".jr-col").nth(i).get_attribute("aria-label") or ""
                for i in range(review.locator(".jr-col").count())
            ]
            self.assertIn("Mai: 2 Touren", col_labels)
            self.assertIn("Juli: 1 Tour", col_labels)
            self.assertIn("August: 1 Tour", col_labels)
            self.assertIn("Oktober: 1 Tour", col_labels)
            self.assertIn("Januar: 0 Touren", col_labels)
            # Specific highlight <li> checks
            longest_li = review.locator(".jr-hl li").filter(has_text="Längster Weg zu Fuß").inner_text()
            self.assertIn("Wanderung: Lindenfels", longest_li)
            self.assertIn("12,4 km", longest_li)
            # Weekday counts unique days: 2 Thursdays (2025-05-01 counted once + 2025-08-14), NOT 3-mal
            weekday_li = review.locator(".jr-hl li").filter(has_text="Lieblingstag").inner_text()
            self.assertIn("Donnerstag", weekday_li)
            self.assertIn("2-mal", weekday_li)
            first_time_li = review.locator(".jr-hl li").filter(has_text="Zum ersten Mal gemacht").inner_text()
            self.assertIn("4 von 5 Touren", first_time_li)
            # Heading level & emoji accessibility (Befund 10)
            self.assertEqual(review.locator("h3").count(), 0, "Review must use <h2> without skipping heading levels")
            self.assertGreaterEqual(review.locator("h2").count(), 4)
            self.assertGreater(review.locator('.jr-mode-lbl span[aria-hidden="true"]').count(), 0)
            self.assertGreater(review.locator('.jr-toplines span[aria-hidden="true"]').count(), 0)
            h.assert_zero_errors("T4-014")

    def test_t4_015_all_years_review_by_year_and_open_state_kept(self) -> None:
        cfg, loader = _cfg_loader()
        storage, _ = _diary_storage(loader, with_legs=True, with_undated=True)
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, storage)
            h.page.locator('[data-jr-year="2025"]').click()
            h.page.locator("#jrReview summary").click()
            h.page.locator('[data-jr-year="all"]').click()
            review = h.page.locator("#jrReview")
            self.assertEqual(review.get_attribute("open"), "", "Review must stay open when switching the year")
            txt = review.inner_text()
            txt_low = txt.lower()                      # headings are upper case by CSS
            self.assertIn("alle jahre im rückblick", txt_low)
            self.assertIn("nach jahren", txt_low)
            # Undated tour separated cleanly (Befund 1): 4 dated tours on 4 days + 1 without date
            self.assertIn("4 Touren an 4 Tagen · + 1 ohne Datum", txt)
            self.assertNotIn("Zum ersten Mal gemacht", txt)
            # Year bars exact values (2024: 1, 2025: 3)
            yr_labels = [
                review.locator(".jr-col").nth(i).get_attribute("aria-label") or ""
                for i in range(review.locator(".jr-col").count())
            ]
            self.assertEqual(yr_labels, ["2024: 1 Tour", "2025: 3 Touren"])
            # English UI check (header is on Entdecken tab)
            h.page.locator('.bnav-btn[data-tab="entdecken"]').click()
            ui.toggle_lang()
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            h.page.wait_for_selector("#jrReview", timeout=6000)
            review = h.page.locator("#jrReview")
            en_txt = review.inner_text()
            en_low = en_txt.lower()
            self.assertEqual(review.get_attribute("open"), "", "Review must stay open after language switch")
            self.assertIn("all years in review", en_low)
            self.assertIn("4 tours on 4 days · + 1 without a date", en_low)
            self.assertIn("by year", en_low)
            self.assertIn("how you travelled", en_low)
            self.assertIn("your lines", en_low)
            self.assertIn("highlights", en_low)
            self.assertNotIn("done for the first time", en_low)
            en_yr_labels = [
                review.locator(".jr-col").nth(i).get_attribute("aria-label") or ""
                for i in range(review.locator(".jr-col").count())
            ]
            self.assertEqual(en_yr_labels, ["2024: 1 tour", "2025: 3 tours"])
            h.assert_zero_errors("T4-015")

    def test_t4_016_highlight_opens_the_tour(self) -> None:
        cfg, loader = _cfg_loader()
        storage, _ = _diary_storage(loader, with_legs=True, with_bad_coords=True)
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, storage)
            h.page.locator('[data-jr-year="2025"]').click()
            h.page.locator("#jrReview summary").click()
            review = h.page.locator("#jrReview")
            # Incomplete coords must not NaN-poison "Am weitesten weg" (Befund 6)
            far_before = review.locator(".jr-hl li").filter(has_text="Am weitesten weg").inner_text()
            m_before = re.search(r"(\d+)\s*km Luftlinie", far_before)
            self.assertIsNotNone(m_before, f"Expected farthest distance despite bad coords, got: {far_before!r}")
            km_before = int(m_before.group(1))
            self.assertGreater(km_before, 0)
            # Keyboard activation on native <button> highlight (Befund 3)
            hl_btn = review.locator(".jr-hl button[data-saved-id]").filter(has_text="Längster Weg")
            self.assertEqual(hl_btn.count(), 1)
            hl_btn.focus()
            h.page.keyboard.press("Enter")
            ui.wait_for_detail()
            self.assertIn("Lindenfels", ui.detail_text())
            # Return to diary, change custom HOME via Home Modal, and verify "Am weitesten weg" updates (Befund 6)
            ui.go_back()
            h.page.wait_for_selector("#jrReview", timeout=6000)
            h.page.locator('.bnav-btn[data-tab="entdecken"]').click()
            ui.open_home_modal()
            h.page.locator("#customHomeName").fill("Freiburg Test")
            h.page.locator("#customHomeLat").fill("48.0")
            h.page.locator("#customHomeLon").fill("7.85")
            h.page.locator("#saveHomeBtn").click()
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            h.page.wait_for_selector("#jrReview", timeout=6000)
            far_after = h.page.locator("#jrReview .jr-hl li").filter(has_text="Am weitesten weg").inner_text()
            m_after = re.search(r"(\d+)\s*km Luftlinie", far_after)
            self.assertIsNotNone(m_after, f"Expected updated farthest distance, got: {far_after!r}")
            km_after = int(m_after.group(1))
            self.assertNotEqual(km_after, km_before, "Custom HOME must update farthest distance in diary review")
            self.assertGreater(km_after, 150)
            h.assert_zero_errors("T4-016")

    def test_t4_017_review_without_timeline_days_dark_narrow(self) -> None:
        cfg, loader = _cfg_loader()
        storage_no_legs, meta = _diary_storage(loader, with_legs=False)
        exp_fallback_walk = _js_round(meta["a_dist"] + meta["b_dist"])
        with StaticServer(cfg.root) as srv, MobileAppHarness(viewport=(360, 740), color_scheme="dark") as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, storage_no_legs)
            h.page.locator('[data-jr-year="2025"]').click()
            h.page.locator("#jrReview summary").click()
            review = h.page.locator("#jrReview")
            txt = review.inner_text()
            low = txt.lower()                          # headings are upper case by CSS
            self.assertRegex(txt, r"\b0\s*km Bus & Bahn")
            self.assertRegex(txt, r"\b0\s*km Auto")
            self.assertRegex(txt, rf"\b{exp_fallback_walk}\s*km zu Fuß")
            self.assertIn("erscheinen, sobald", low)
            self.assertNotIn("so warst du unterwegs", low)
            self.assertNotIn("deine linien", low)
            sw, iw = ui.scroll_overflow_ok()
            self.assertLessEqual(sw - iw, 1, "horizontal overflow in the year review without legs")

            # Phase 2: edge cases in narrow 360px dark mode — prototype keys, HTML escaping, long line name,
            # wide year gap (1970..2025), invalid ISO dates, and singular 1-day note
            tours = _short_tours(loader)
            t0_id = tours[0]["id"]
            long_xss_line = "<img src=x onerror=alert(1)> SEV Langstrecke Darmstadt – Bensheim – Weinheim – Heidelberg"
            edge_own = {
                "id": "user-tl-2025-06-15", "source": "user", "region": "toString", "category": "eigene", "ring": True,
                "difficulty": "leicht", "title": {"de": "<b>Testort</b>", "en": "<b>Testplace</b>"},
                "subtitle": {"de": "15.06.2025", "en": "15/06/2025"}, "places": ["<b>Testort</b>", "<b>Testort</b>"],
                "transit": {"kind": "curated", "startStop": {"name": "<b>Testort</b>", "lat": 49.68, "lon": 8.78},
                            "endStop": {"name": "<b>Testort</b>", "lat": 49.68, "lon": 8.78}, "vias": []},
                "hike": {"hasGpx": False, "distKm": 0, "elevGainM": 0, "elevLossM": 0, "walkMin": 0, "poly5": "", "elevProfile": [],
                         "startCoord": None, "endCoord": None},
                "durationMin": 120, "plans": {}, "fromTimeline": {"d": "2025-06-15", "part": 0},
                "recon": {"d": "2025-06-15", "legs": [
                    {"m": "bus", "t0": "09:00", "t1": "09:45", "km": 18.0, "line": long_xss_line},
                    {"m": "bus", "t0": "09:50", "t1": "10:00", "km": 4.0, "line": "__proto__"},
                    {"m": "bus", "t0": "10:05", "t1": "10:15", "km": 4.0, "line": "constructor"},
                    {"m": "constructor", "t0": "10:20", "t1": "10:30", "km": 99.0, "line": "BadMode"},
                    {"m": "stay", "t0": "10:30", "t1": "12:00", "at": "<b>Testort</b>", "walkKm": 6.0},
                ], "path": ""},
            }
            edge_storage = {
                "sw:done": json.dumps({edge_own["id"]: "2025-06-15", t0_id: "1970-05-10"}),
                "sw:doneLog": json.dumps({
                    edge_own["id"]: ["2025-06-15", "2025-02-30", "2025-13-01"],
                    t0_id: ["1970-05-10"],
                }),
                "sw:userTours": json.dumps([edge_own]),
                "sw:tlReview": json.dumps({"created": "", "range": [], "days": {}, "items": []}),
            }
            _open_diary(h, ui, srv.base_url, edge_storage)
            h.page.locator('[data-jr-year="2025"]').click()
            h.page.locator("#jrReview summary").click()
            txt25 = h.page.locator("#jrReview").inner_text()
            # Singular 1-day note (Befund 12), invalid ISO dates ignored (not shifted to March!)
            self.assertIn("(1 von 1 Tag)", txt25)
            self.assertIn("1 Tour an 1 Tag", txt25)
            self.assertNotIn("0-mal", txt25)
            self.assertNotIn("[native code]", txt25)
            # HTML escaped (literal text present, no injected <img src="x">)
            self.assertIn("<img src=x onerror=alert(1)>", txt25)
            self.assertEqual(h.page.locator('#jrReview img[src="x"]').count(), 0)
            # Prototype not polluted (Befund 4)
            self.assertFalse(h.page.evaluate("() => Object.prototype.hasOwnProperty.call(Object.prototype, 'n')"))
            # Wide year gap (> 20 years) renders sparse 4-digit years instead of 56 columns (Befund 9)
            h.page.locator('[data-jr-year="all"]').click()
            yr_cols = h.page.locator("#jrReview .jr-col")
            self.assertEqual(yr_cols.count(), 2)
            self.assertEqual(
                [yr_cols.nth(0).get_attribute("aria-label"), yr_cols.nth(1).get_attribute("aria-label")],
                ["1970: 1 Tour", "2025: 1 Tour"],
            )
            self.assertIn("1970", yr_cols.nth(0).inner_text())
            self.assertIn("2025", yr_cols.nth(1).inner_text())
            self.assertNotIn("[native code]", h.page.locator("#jrReview").inner_text())
            sw2, iw2 = ui.scroll_overflow_ok()
            self.assertLessEqual(sw2 - iw2, 1, "horizontal overflow with long line name / wide year gap")
            h.assert_zero_errors("T4-017")


class TestTier4Photos(unittest.TestCase):
    def test_t4_018_own_photos_diary_tour_map_viewer_and_removal(self) -> None:
        """Own photos (synthetic images only): import chunk, diary row, cover, tour gallery, pins, viewer, removal."""
        cfg, loader = _cfg_loader()
        storage, _meta = _diary_storage(loader, with_legs=True)
        own_id = "user-tl-2025-07-12"
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, storage)
            # a visitor without photos gets no photo database at all
            names = h.page.evaluate("async () => (await indexedDB.databases()).map(d => d.name)")
            self.assertNotIn("sw-photos", names)
            self.assertEqual(h.page.locator(".jr-photos, .ph-box, #phClearBtn").count(), 0)
            res = h.page.evaluate("""async (own) => {
                const pic = (c) => { const cv = document.createElement('canvas'); cv.width = 64; cv.height = 48;
                  const g = cv.getContext('2d'); g.fillStyle = c; g.fillRect(0, 0, 64, 48); return cv.toDataURL('image/png'); };
                const ph = (id, t, lat, c) => ({id, tour: own, d: '2025-07-12', t, lat, lon: 8.78, w: 64, h: 48, s: pic(c), m: pic(c)});
                return swPhotosImport({kind: 'sw-photos', v: 1, reset: true, covers: {[own]: 'p2', toString: 'p1'}, photos: [
                  ph('p1', '10:05', 49.680, '#c00'), ph('p2', '11:40', 49.684, '#0a0'), ph('p3', '13:15', 49.688, '#00c'),
                  {id: 'x1', tour: 'toString', d: '2025-07-12', s: pic('#000')},
                  {id: 'x2', tour: own, d: '2025-02-30', s: pic('#000')},
                  {id: 'x3', tour: own, d: '2025-07-12', s: 'data:text/html;base64,PGI+eDwvYj4='}]});
            }""", own_id)
            self.assertTrue(res["ok"], res)
            self.assertEqual((res["stored"], res["skipped"], res["total"]), (3, 3, 3))
            # photos survive a reload (IndexedDB) and show in the diary entry of that day, own cover instead of the stock image
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            entry = h.page.locator(f'.jr-entry[data-saved-id="{own_id}"]')
            entry.first.wait_for(timeout=8000)
            h.page.locator(f'.jr-entry[data-saved-id="{own_id}"] .jr-photos .ph-th').first.wait_for(timeout=5000)
            self.assertEqual(entry.locator(".jr-photos .ph-th").count(), 3)
            self.assertTrue(entry.locator(".jr-img").get_attribute("src").startswith("blob:"))
            self.assertIn("3 eigene Fotos", h.page.locator(".jr-ph-note").inner_text())
            # viewer: opens on the photo, arrows go on, Esc closes – the tour itself does not open
            entry.locator(".jr-photos .ph-th").first.click()
            view = h.page.locator(".ph-view")
            view.wait_for(state="visible", timeout=4000)
            self.assertIn("1/3", view.locator(".ph-cap").inner_text())
            self.assertIn("10:05", view.locator(".ph-cap").inner_text())
            h.page.keyboard.press("ArrowRight")
            self.assertIn("2/3", view.locator(".ph-cap").inner_text())
            view.locator('[data-phx="next"]').click()
            self.assertIn("3/3", view.locator(".ph-cap").inner_text())
            h.page.keyboard.press("Escape")
            view.wait_for(state="hidden", timeout=3000)
            self.assertFalse(h.page.locator("#detail .hero-img").is_visible(), "a photo tap must not open the tour")
            # tour page: gallery with all 3, own cover without stock credit, 3 pins on the tour map
            entry.locator(".jr-title").click()
            h.page.locator(".ph-box .ph-th").first.wait_for(timeout=8000)
            self.assertEqual(h.page.locator(".ph-box .ph-th").count(), 3)
            self.assertTrue(h.page.locator(".hero-img").get_attribute("src").startswith("blob:"))
            self.assertEqual(h.page.locator("#detail .hero .credit").count(), 0)
            self.assertEqual(h.page.locator(".leaflet-marker-icon.ph-pin").count(), 3)
            # a full storage is reported, nothing half-written
            q = h.page.evaluate("""async (own) => { const orig = IDBObjectStore.prototype.put;
                IDBObjectStore.prototype.put = function () { throw new DOMException('full', 'QuotaExceededError'); };
                try { return await swPhotosImport({kind: 'sw-photos', photos: [{id: 'q1', tour: own, d: '2025-07-12', s: 'data:image/png;base64,iVBORw0KGgo='}]}); }
                finally { IDBObjectStore.prototype.put = orig; } }""", own_id)
            self.assertEqual((q["ok"], q["error"]), (False, "quota"))
            self.assertEqual(h.page.evaluate("async () => (await swPhotosStats()).total"), 3)
            # removal: everything gone, database deleted
            h.page.locator("#backBtn").click()
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            h.page.once("dialog", lambda d: d.accept())
            h.page.locator("#phClearBtn").click()
            h.page.wait_for_function("() => !document.querySelector('.jr-photos')", timeout=5000)
            names = h.page.evaluate("async () => (await indexedDB.databases()).map(d => d.name)")
            self.assertNotIn("sw-photos", names)
            self.assertFalse(h.page.locator(f'.jr-entry[data-saved-id="{own_id}"] .jr-img').get_attribute("src").startswith("blob:"))
            h.assert_zero_errors("T4-018")
