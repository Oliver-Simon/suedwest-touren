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



# reads the photo database directly (not the app's in-memory index) – only call while it exists
_IDB_DUMP = """async () => {
  const db = await new Promise((res, rej) => { const r = indexedDB.open('sw-photos'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
  const tx = db.transaction(['photos', 'meta'], 'readonly');
  const g = q => new Promise(res => { q.onsuccess = () => res(q.result); });
  const [all, covers] = await Promise.all([g(tx.objectStore('photos').getAll()), g(tx.objectStore('meta').get('covers'))]);
  db.close();
  return {ids: all.map(r => r.id).sort(), geo: Object.fromEntries(all.map(r => [r.id, [r.lat, r.lon]])), covers: covers || null};
}"""
_IDB_NAMES = "async () => (await indexedDB.databases()).map(d => d.name)"
_SWIPE = """([dx, dy]) => {
  const el = document.querySelector('.ph-view');
  const mk = (x, y) => new Touch({identifier: 1, target: el, clientX: x, clientY: y});
  el.dispatchEvent(new TouchEvent('touchstart', {touches: [mk(200, 400)], changedTouches: [mk(200, 400)], bubbles: true}));
  el.dispatchEvent(new TouchEvent('touchend', {touches: [], changedTouches: [mk(200 + dx, 400 + dy)], bubbles: true}));
}"""


def _enc_poly(pts: list[tuple[float, float]]) -> str:
    """Google polyline (precision 5) for synthetic recorded routes."""
    out: list[str] = []
    plat = plon = 0
    for lat, lon in pts:
        ilat, ilon = round(lat * 1e5), round(lon * 1e5)
        for d in (ilat - plat, ilon - plon):
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 0x20:
                out.append(chr((0x20 | (d & 0x1F)) + 63))
                d >>= 5
            out.append(chr(d + 63))
        plat, plon = ilat, ilon
    return "".join(out)


class TestTier4Photos(unittest.TestCase):
    def test_t4_018_own_photos_diary_tour_map_viewer_and_removal(self) -> None:
        """Own photos (synthetic images only), checked in the database itself: chunks keep covers, no GPS → no pin,
        failed writes roll back, viewer (keys, swipe, browser back, native back), diary map pin, removal."""
        cfg, loader = _cfg_loader()
        storage, _meta = _diary_storage(loader, with_legs=True)
        own_id = "user-tl-2025-07-12"
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, storage)
            # a visitor without photos gets no photo database and sees nothing of the feature
            self.assertNotIn("sw-photos", h.page.evaluate(_IDB_NAMES))
            self.assertEqual(h.page.locator(".jr-photos, .ph-box, #phClearBtn").count(), 0)
            imp = """async ([own, chunk]) => {
                const pic = c => { const cv = document.createElement('canvas'); cv.width = 64; cv.height = 48;
                  const g = cv.getContext('2d'); g.fillStyle = c; g.fillRect(0, 0, 64, 48); return cv.toDataURL('image/png'); };
                const ph = (id, t, lat, lon, c) => ({id, tour: own, d: '2025-07-12', t, lat, lon, w: 64, h: 48, s: pic(c), m: pic(c)});
                if (chunk === 1) return swPhotosImport({kind: 'sw-photos', v: 1, reset: true, covers: {[own]: 'p2', toString: 'p1'}, photos: [
                  ph('p1', '10:05', 49.680, 8.78, '#c00'), ph('p2', '11:40', 49.684, 8.78, '#0a0'), ph('p3', '13:15', 49.688, 8.78, '#00c'),
                  {id: 'x1', tour: 'toString', d: '2025-07-12', s: pic('#000')},
                  {id: 'x2', tour: own, d: '2025-02-30', s: pic('#000')},
                  {id: 'x3', tour: own, d: '2025-07-12', s: 'data:text/html;base64,PGI+eDwvYj4='},
                  {id: 'x4', tour: own, d: '2025-07-12', s: 'data:image/png;base64,A'}]});
                return swPhotosImport({kind: 'sw-photos', v: 1, covers: {}, photos: [
                  ph('p4', '14:00', null, null, '#880'), ph('p5', '15:30', '', '', '#088')]});
            }"""
            r1 = h.page.evaluate(imp, [own_id, 1])
            self.assertTrue(r1["ok"], r1)
            self.assertEqual((r1["stored"], r1["skipped"]), (3, 4))
            r2 = h.page.evaluate(imp, [own_id, 2])
            self.assertTrue(r2["ok"], r2)
            db = h.page.evaluate(_IDB_DUMP)
            self.assertEqual(db["ids"], ["p1", "p2", "p3", "p4", "p5"])
            self.assertEqual(db["covers"], {own_id: "p2"}, "a later chunk must not drop the covers of earlier ones")
            self.assertEqual((db["geo"]["p4"], db["geo"]["p5"]), ([None, None], [None, None]), "missing GPS must not become 0,0")

            # after a reload: diary row with 4 photos and "+1", own cover (small preview) instead of the stock image
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            entry = h.page.locator(f'.jr-entry[data-saved-id="{own_id}"]')
            entry.locator(".jr-photos .ph-th").first.wait_for(timeout=8000)
            self.assertEqual(entry.locator(".jr-photos .ph-th").count(), 4)
            self.assertEqual(entry.locator(".jr-photos .ph-more").inner_text().strip(), "+1")
            self.assertTrue(entry.locator(".jr-img").get_attribute("src").startswith("blob:"))
            self.assertIn("5 eigene Fotos", h.page.locator(".jr-ph-note").inner_text())

            # keyboard: Enter on a photo opens the photo, not the tour; arrows and Esc
            entry.locator(".jr-photos .ph-th").first.focus()
            h.page.keyboard.press("Enter")
            view = h.page.locator(".ph-view")
            view.wait_for(state="visible", timeout=4000)
            cap = view.locator(".ph-cap")
            self.assertIn("1/5", cap.inner_text())
            self.assertIn("10:05", cap.inner_text())
            self.assertFalse(h.page.locator("#detail .hero-img").is_visible(), "Enter on a photo must not open the tour")
            h.page.keyboard.press("ArrowRight")
            self.assertIn("2/5", cap.inner_text())
            # swipe: sideways goes on, a mostly vertical gesture does not
            h.page.evaluate(_SWIPE, [-120, 10])
            self.assertIn("3/5", cap.inner_text())
            h.page.evaluate(_SWIPE, [-60, 260])
            self.assertIn("3/5", cap.inner_text())
            h.page.keyboard.press("Escape")
            view.wait_for(state="hidden", timeout=3000)

            # tour page: all 5 in the gallery, own cover without stock credit, pins only for the 3 photos with GPS
            entry.locator(".jr-title").click()
            h.page.locator(".ph-box .ph-th").first.wait_for(timeout=8000)
            self.assertEqual(h.page.locator(".ph-box .ph-th").count(), 5)
            self.assertTrue(h.page.locator(".hero-img").get_attribute("src").startswith("blob:"))
            self.assertEqual(h.page.locator("#detail .hero .credit").count(), 0)
            self.assertEqual(h.page.locator(".leaflet-marker-icon.ph-pin").count(), 3)
            # browser back (PWA) closes the photo, the tour stays open
            h.page.locator(".ph-box .ph-th").nth(1).click()
            view.wait_for(state="visible", timeout=4000)
            h.page.go_back()
            view.wait_for(state="hidden", timeout=3000)
            self.assertTrue(h.page.locator("#detail .hero-img").is_visible(), "back must close the photo, not the tour")
            # native back gesture: same
            h.page.locator(".ph-box .ph-th").first.click()
            view.wait_for(state="visible", timeout=4000)
            self.assertTrue(h.page.evaluate("() => swHandleBack()"))
            view.wait_for(state="hidden", timeout=3000)
            self.assertTrue(h.page.locator("#detail .hero-img").is_visible())

            # failed writes leave the database exactly as it was – checked in the database, not in memory
            sync_fail = h.page.evaluate("""async (own) => { const orig = IDBObjectStore.prototype.put; let n = 0;
                IDBObjectStore.prototype.put = function (v, k) { if (this.name === 'photos' && ++n === 2) throw new DOMException('full', 'QuotaExceededError'); return orig.call(this, v, k); };
                try { return await swPhotosImport({kind: 'sw-photos', reset: true, photos: [
                  {id: 'q1', tour: own, d: '2025-07-12', s: 'data:image/png;base64,iVBORw0KGgo='},
                  {id: 'q2', tour: own, d: '2025-07-12', s: 'data:image/png;base64,iVBORw0KGgo='}]}); }
                finally { IDBObjectStore.prototype.put = orig; } }""", own_id)
            self.assertEqual((sync_fail["ok"], sync_fail["error"]), (False, "quota"))
            async_fail = h.page.evaluate("""async (own) => { const orig = IDBObjectStore.prototype.put; let n = 0;
                IDBObjectStore.prototype.put = function (v, k) { if (this.name === 'photos' && ++n === 2) return this.add(Object.assign({}, v, {id: 'a1'})); return orig.call(this, v, k); };
                try { return await swPhotosImport({kind: 'sw-photos', reset: true, photos: [
                  {id: 'a1', tour: own, d: '2025-07-12', s: 'data:image/png;base64,iVBORw0KGgo='},
                  {id: 'a2', tour: own, d: '2025-07-12', s: 'data:image/png;base64,iVBORw0KGgo='}]}); }
                finally { IDBObjectStore.prototype.put = orig; } }""", own_id)
            self.assertEqual((async_fail["ok"], async_fail["error"]), (False, "ConstraintError"), "a failed request must report its cause")
            db = h.page.evaluate(_IDB_DUMP)
            self.assertEqual(db["ids"], ["p1", "p2", "p3", "p4", "p5"], "reset + first put must be rolled back")
            self.assertEqual(db["covers"], {own_id: "p2"})

            # diary map: one photo pin for the tour and day
            h.page.locator("#backBtn").click()
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            h.page.locator("#jrMapBtn").click()
            h.page.locator(".leaflet-marker-icon.ph-pin").first.wait_for(timeout=6000)
            self.assertEqual(h.page.locator(".leaflet-marker-icon.ph-pin").count(), 1)

            # removal: database deleted, flag cleared, nothing back after a reload
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            h.page.once("dialog", lambda d: d.accept())
            h.page.locator("#phClearBtn").click()
            h.page.wait_for_function("() => !document.querySelector('.jr-photos')", timeout=6000)
            self.assertNotIn("sw-photos", h.page.evaluate(_IDB_NAMES))
            h.page.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            entry.first.wait_for(timeout=8000)
            self.assertEqual(h.page.locator(".jr-photos, #phClearBtn").count(), 0)
            self.assertFalse(entry.locator(".jr-img").get_attribute("src").startswith("blob:"))
            self.assertNotIn("sw-photos", h.page.evaluate(_IDB_NAMES))
            h.assert_zero_errors("T4-018")

    def test_t4_019_map_no_straight_line_from_base_and_real_routes_on_diary_map(self) -> None:
        """0edaeda: a tour without any route shows only its place (no line from the base), the diary map draws the
        recorded route of the day in its colours and a long recording gap only dashed."""
        cfg, _loader = _cfg_loader()
        own_id = "user-tl-2025-09-20"
        # recorded day: train with a 20 km gap in the points, then a walk in Heidelberg
        ride = [(49.7476, 8.6206), (49.7000, 8.6300), (49.5200, 8.6600), (49.4100, 8.6900)]
        walk = [(49.4100, 8.6900), (49.4120, 8.7050), (49.4105, 8.7150)]
        own = {
            "id": own_id, "source": "user", "region": "weitere", "category": "eigene", "ring": False,
            "difficulty": "leicht", "title": {"de": "Ausflug: Heidelberg", "en": "Trip: Heidelberg"},
            "subtitle": {"de": "20.09.2025", "en": "20/09/2025"}, "places": ["Heidelberg", "Heidelberg"],
            "transit": {"kind": "curated", "startStop": {"name": "Heidelberg", "lat": 49.4100, "lon": 8.6900},
                        "endStop": {"name": "Heidelberg", "lat": 49.4100, "lon": 8.6900}, "vias": []},   # same stop: the case of most real own trips
            "hike": {"hasGpx": False, "distKm": 2.0, "elevGainM": 0, "elevLossM": 0, "walkMin": 0, "poly5": "", "elevProfile": [],
                     "startCoord": None, "endCoord": None},
            "durationMin": 300, "plans": {}, "fromTimeline": {"d": "2025-09-20", "part": 0},
            "recon": {"d": "2025-09-20", "path": "", "legs": [
                {"m": "rb", "t0": "09:00", "t1": "09:40", "from": "Bickenbach(Bergstr)", "to": "Heidelberg Hbf", "km": 40.0, "line": "RB 68", "p": _enc_poly(ride)},
                {"m": "stay", "t0": "09:40", "t1": "13:00", "at": "Heidelberg", "walkKm": 2.0, "walk": _enc_poly(walk)},
            ]},
        }
        storage = {
            "sw:base": json.dumps("karlsruhe"),
            "sw:done": json.dumps({own_id: "2025-09-20"}),
            "sw:doneLog": json.dumps({own_id: ["2025-09-20"]}),
            "sw:userTours": json.dumps([own]),
            "sw:tlReview": json.dumps({"created": "", "range": [], "days": {}, "items": []}),
        }
        paths_js = """() => [...document.querySelectorAll('#map .leaflet-overlay-pane path')].map(p => ({
            d: p.getAttribute('d') || '', dash: p.getAttribute('stroke-dasharray'), stroke: p.getAttribute('stroke'), fill: p.getAttribute('fill')}))"""
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, storage)
            # Karte tab, only own tours (catalog tours legitimately start their real route at the base):
            # no line starts at the base marker (red, Karlsruhe)
            h.page.locator('.bnav-btn[data-tab="entdecken"]').click()
            h.page.locator('#pills .pill[data-f="own"]').click()
            h.page.locator('.bnav-btn[data-tab="karte"]').click()
            h.page.wait_for_timeout(800)
            paths = h.page.evaluate(paths_js)
            base = [p for p in paths if (p["fill"] or "").lower() == "#e11d48"]
            self.assertEqual(len(base), 1, "base marker not found")
            m = re.match(r"M([-\d.]+),([-\d.]+)a([\d.]+)", base[0]["d"])
            self.assertIsNotNone(m)
            bx, by = float(m.group(1)) + float(m.group(3)), float(m.group(2))
            from_base = []
            for p in paths:
                mm = re.match(r"M([-\d.]+) ([-\d.]+)L", p["d"])
                if mm and math.hypot(float(mm.group(1)) - bx, float(mm.group(2)) - by) < 3:
                    from_base.append(p["d"][:60])
            self.assertEqual(from_base, [], "straight line from the base")
            self.assertGreaterEqual(sum(1 for p in paths if (p["fill"] or "").lower() == "#0f4c5c"), 1, "the own tour's place marker is missing")
            # diary map: the recorded route – solid stretches plus exactly one thin dashed gap (> 15 km)
            h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
            h.page.locator("#jrMapBtn").click()
            h.page.wait_for_timeout(1000)
            paths = h.page.evaluate(paths_js)
            gaps = [p for p in paths if p["dash"] == "2 7"]
            walk_lines = [p for p in paths if (p["stroke"] or "").lower() == "#15803d" and not p["dash"] and "L" in p["d"]]
            self.assertEqual(len(gaps), 1, f"expected one dashed recording gap, got {len(gaps)}")
            self.assertGreaterEqual(len(walk_lines), 1, "the walk of that day is missing")
            self.assertGreaterEqual(sum(1 for p in paths if not p["dash"] and "L" in p["d"] and p["stroke"] == gaps[0]["stroke"]), 1,
                                    "the train stretches before/after the gap are missing")
            h.assert_zero_errors("T4-019")


class TestTier4UxReview(unittest.TestCase):
    def test_t4_020_ux_review_fallback_day_undo_quota_touch_search_filters_direct_open_own_tour_offline(self) -> None:
        """UX review 07.12.2026: a day without connection names the day whose times/links are shown, removing
        "done" can be undone, a full storage is reported, small controls have a 44 px tap area, the search applies
        after typing, source pills toggle and the empty list offers a reset, "open directly" keeps a way to the
        app sheet, dark mode dims the map, a GPX imported offline is kept with a retry button."""
        cfg, loader = _cfg_loader()
        data = loader.data_json()
        cand = None
        for t in data.get("tours", []):
            p = ContractLoader.plans_for(t).get("jugenheim") or {}
            if ContractLoader.is_plan_routable(p.get("wd")) and not ContractLoader.is_plan_routable(p.get("so")) and t.get("source") != "user":
                cand = t
                break
        self.assertIsNotNone(cand, "no tour that runs Mon–Fri but not on Sunday")
        title = ContractLoader.tour_title(cand)
        gpx = ('<?xml version="1.0"?><gpx version="1.1" creator="t" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>UX-Testrunde</name><trkseg>'
               + "".join(f'<trkpt lat="{49.70 + i * 0.001:.4f}" lon="{8.70 + i * 0.0012:.4f}"><ele>{200 + i}</ele></trkpt>' for i in range(40))
               + "</trkseg></trk></gpx>")
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            pg = h.page
            pg.route("https://api.transitous.org/**", lambda r: r.fulfill(status=503, body=""))   # own tours: no live data
            ui.open_url(srv.base_url)
            pg.evaluate("() => { localStorage.clear(); localStorage.setItem('sw:base', JSON.stringify('jugenheim')); }")
            pg.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()

            # tap area: 3 px above a 36-px pill still hits the pill
            hit = pg.evaluate("""() => { const el = document.querySelector('#pills .pill'); const b = el.getBoundingClientRect();
                const a = document.elementFromPoint(b.left + b.width / 2, b.top - 3); return {h: b.height, hit: a === el || el.contains(a)}; }""")
            self.assertTrue(hit["hit"], f"pill tap area not enlarged: {hit}")

            # search applies after typing; source pill toggles; empty list offers a reset
            n_all = ui.card_count()
            pg.fill("#q", title[:12])
            pg.wait_for_timeout(600)
            self.assertLess(ui.card_count(), n_all, "search did not filter")
            pg.fill("#q", "")
            pg.wait_for_timeout(300)
            src = pg.locator('#pills .pill[data-f="curated"]')
            src.click()
            pg.wait_for_timeout(300)
            self.assertEqual(src.get_attribute("aria-pressed"), "true")
            src.click()
            pg.wait_for_timeout(300)
            self.assertEqual(src.get_attribute("aria-pressed"), "false", "source pill does not toggle off")
            # a stored filter that leaves nothing (max. 1 min travel): the empty list offers a reset
            pg.evaluate("() => localStorage.setItem('sw:maxRide', '1')")
            pg.reload(wait_until="domcontentloaded")
            pg.wait_for_timeout(1500)
            reset = pg.locator("#emptyResetBtn")
            self.assertTrue(reset.is_visible(), "empty list without reset button")
            reset.click()
            pg.wait_for_timeout(600)
            self.assertEqual(ui.card_count(), n_all, "reset did not bring all tours back")

            # Sunday without connection: the notice names the day used, links search on a weekday
            ui.select_day("so")
            pg.fill("#q", title)
            pg.wait_for_timeout(600)
            ui.open_card_index(0)
            ui.wait_for_detail()
            txt = ui.detail_text()
            self.assertIn("keine passende Verbindung", txt)
            self.assertIn("Werktag (Mo–Fr)", txt)
            self.assertNotRegex(txt, r"\d\.\.(\s|$)", "date in the notice ends with two dots")
            dates = set(re.findall(r"hd=(\d{4}-\d{2}-\d{2})", " ".join(pg.eval_on_selector_all('a[href*="bahn.de"]', "els => els.map(e => e.href)"))))
            self.assertTrue(dates, "no DB links")
            import datetime as _dt
            self.assertTrue(all(_dt.date.fromisoformat(d).weekday() < 5 for d in dates), f"DB links search on a weekend day: {dates}")
            self.assertRegex(txt, r"Fahrplanstand \d{2}\.\d{2}\.\d{4}")

            # done → remove → undo restores date and log
            done = pg.locator("#detailDoneBtn").first
            done.click()
            pg.wait_for_timeout(300)
            self.assertEqual(done.get_attribute("aria-pressed"), "true")
            before = pg.evaluate("() => [localStorage.getItem('sw:done'), localStorage.getItem('sw:doneLog')]")
            done.click()
            pg.wait_for_timeout(300)
            self.assertEqual(done.get_attribute("aria-pressed"), "false")
            pg.locator("#toast button").click()
            pg.wait_for_timeout(300)
            self.assertEqual(done.get_attribute("aria-pressed"), "true", "undo did not restore the mark")
            self.assertEqual(pg.evaluate("() => [localStorage.getItem('sw:done'), localStorage.getItem('sw:doneLog')]"), before)

            # storage full: reported instead of swallowed
            pg.evaluate("""() => { const o = Storage.prototype.setItem; window.__origSet = o;
                Storage.prototype.setItem = function (k, v) { if (k === 'sw:done') throw new DOMException('full', 'QuotaExceededError'); return o.call(this, k, v); }; }""")
            done.click()
            pg.wait_for_timeout(400)
            self.assertIn("Speicher voll", pg.inner_text("#toast"))
            pg.evaluate("() => { Storage.prototype.setItem = window.__origSet; }")

            # "open directly": a visible ⋯ leads to the app sheet
            pg.evaluate("() => localStorage.setItem('sw:directOpen', 'true')")
            pg.reload(wait_until="domcontentloaded")
            pg.wait_for_timeout(1500)
            if not pg.locator("#q").is_visible():   # the reload reopened the tour page
                ui.go_back()
                pg.wait_for_timeout(500)
            ui.wait_for_cards()
            pg.fill("#q", title)
            pg.wait_for_timeout(600)
            ui.open_card_index(0)
            ui.wait_for_detail()
            more = pg.locator("#appSheetMoreBtn")
            self.assertTrue(more.is_visible(), "no ⋯ next to Verbindung with direct opening")
            more.click()
            pg.wait_for_timeout(500)
            self.assertTrue(pg.locator("#appSheet").is_visible(), "⋯ does not open the app sheet")
            pg.keyboard.press("Escape")

            # dark mode dims the base map
            pg.evaluate("() => localStorage.setItem('sw:theme', JSON.stringify('dark'))")
            pg.reload(wait_until="domcontentloaded")
            pg.wait_for_timeout(1500)
            flt = pg.evaluate("() => getComputedStyle(document.querySelector('.leaflet-tile-pane')).filter")
            self.assertIn("brightness", flt, "dark mode leaves the map at full brightness")

            h.assert_zero_errors("T4-020 before the offline import")
            # GPX shared while offline: kept, with provisional start/end and a retry button
            pg.evaluate("g => window.swHandleShared({kind: 'file', name: 'ux.gpx', text: g})", gpx)
            pg.wait_for_timeout(2500)
            ui.wait_for_detail()
            self.assertIn("gespeichert", pg.inner_text("#toast"))
            self.assertIn("Start der GPX-Strecke", ui.detail_text())
            self.assertTrue(pg.locator("#livePlanRetryBtn").first.is_visible(), "no retry button after a failed live plan")
            # only the deliberately blocked live requests may fail
            self.assertEqual(h.page_errors, [])
            self.assertEqual([e for e in h.console_errors if "api.transitous.org" not in e], [])


_MAPY_ALPHA = "0ABCD2EFGH4IJKLMN6OPQRST8UVWXYZ-1abcd3efgh5ijklmn7opqrst9uvwxyz."


def _mapy_rc(points: list[tuple[float, float]]) -> str:
    """Mapy's coordinate string (route links, parameter rc): x/y on a 2^28 grid, deltas in 2, 3 or 5 characters."""
    def ser(delta: int, orig: int) -> str:
        if -1024 <= delta < 1024:
            return _MAPY_ALPHA[(delta + 1024) >> 6] + _MAPY_ALPHA[(delta + 1024) & 63]
        if -32768 <= delta < 32768:
            v = 0x20000 | (delta + 32768)
            return "".join(_MAPY_ALPHA[(v >> s) & 63] for s in (12, 6, 0))
        v = 0x30000000 | (orig & 0xFFFFFFF)
        return "".join(_MAPY_ALPHA[(v >> s) & 63] for s in (24, 18, 12, 6, 0))
    out, ox, oy = "", 0, 0
    for lat, lon in points:
        x = round((lon + 180) * (1 << 28) / 360)
        y = round((lat + 90) * (1 << 28) / 180)
        out += ser(x - ox, x) + ser(y - oy, y)
        ox, oy = x, y
    return out


class TestTier4OwnTours(unittest.TestCase):
    def test_t4_021_new_tour_place_link_mapy_kept_connections_daylight_weather_edit_calendar_share(self) -> None:
        """08.12.2026: "+ Neue Tour" creates a tour from a destination, a Komoot link or a Mapy route link; the app
        works out the connections for both bases and all day types and keeps them (shown again without network,
        Sunday without service falls back to Mon–Fri), shows daylight and weather, the tour can be edited, goes into
        the calendar and is shared with a link that opens the same day and base; a shared connection to an unknown
        destination becomes a new tour."""
        import datetime as _dt
        from urllib.parse import parse_qs, urlsplit, unquote

        cfg, loader = _cfg_loader()
        curated = next(t for t in loader.data_json().get("tours", []) if t.get("source") != "user")
        stop = {"name": "Lindenfels, Testhaltestelle", "lat": 49.6835, "lon": 8.7810}
        calls: dict[str, list[str]] = {"plan": [], "brouter": [], "wx": []}
        cors = {"Access-Control-Allow-Origin": "*", "Content-Type": "application/json"}

        def transitous(route: Any) -> None:
            u = urlsplit(route.request.url)
            q = parse_qs(u.query)
            body: Any = {}
            if u.path.endswith("/reverse-geocode"):
                lat, lon = (float(x) for x in q["place"][0].split(","))
                body = [{"name": stop["name"], "lat": lat + 0.001, "lon": lon + 0.001, "id": "t:1"}]
            elif u.path.endswith("/geocode"):
                body = [{"name": stop["name"], "lat": stop["lat"], "lon": stop["lon"], "id": "t:1"}]
            elif u.path.endswith("/plan"):
                calls["plan"].append(route.request.url)
                t0 = _dt.datetime.strptime(q["time"][0], "%Y-%m-%dT%H:%M:%SZ")
                fl = [float(x) for x in q["fromPlace"][0].split(",")]
                tl = [float(x) for x in q["toPlace"][0].split(",")]
                its = []
                if t0.weekday() != 6:   # Sunday: nothing runs
                    for k in range(int(q["searchWindow"][0]) // 3600):
                        dep = t0 + _dt.timedelta(hours=k, minutes=7)
                        arr = dep + _dt.timedelta(minutes=48)
                        its.append({"legs": [{"mode": "REGIONAL_RAIL", "routeShortName": "RB 99", "headsign": "Testziel",
                                              "startTime": dep.strftime("%Y-%m-%dT%H:%M:%SZ"), "endTime": arr.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                              "from": {"name": "Teststart", "lat": fl[0], "lon": fl[1]},
                                              "to": {"name": "Testziel", "lat": tl[0], "lon": tl[1]}}]})
                body = {"itineraries": its}
            route.fulfill(status=200, headers=cors, body=json.dumps(body))

        def brouter(route: Any) -> None:
            calls["brouter"].append(route.request.url)
            ll = unquote(parse_qs(urlsplit(route.request.url).query)["lonlats"][0]).split("|")
            wps = [tuple(float(v) for v in p.split(",")) for p in ll]
            coords = []
            for (lo0, la0), (lo1, la1) in zip(wps, wps[1:]):
                coords += [[lo0 + (lo1 - lo0) * k / 10, la0 + (la1 - la0) * k / 10, 300 + k * 5] for k in range(10)]
            coords.append([wps[-1][0], wps[-1][1], 350])
            route.fulfill(status=200, headers=cors, body=json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords}}]}))

        def weather(route: Any) -> None:
            calls["wx"].append(route.request.url)
            d = parse_qs(urlsplit(route.request.url).query)["start_date"][0]
            route.fulfill(status=200, headers=cors, body=json.dumps({"daily": {"time": [d], "weather_code": [61], "temperature_2m_max": [7.4],
                "temperature_2m_min": [2.1], "precipitation_probability_max": [60], "wind_speed_10m_max": [22]}}))

        komoot = {"name": "Komoot-Testtour", "_embedded": {"coordinates": {"items": [
            {"lat": 49.70 + i * 0.0015, "lng": 8.70 + i * 0.001, "alt": 250 + i} for i in range(60)]}}}
        nominatim = [{"display_name": "Lindenfels, Kreis Bergstraße, Hessen, Deutschland", "name": "Lindenfels", "lat": "49.6840", "lon": "8.7800"}]
        mapy_wps = [(49.6512, 8.6981), (49.6600, 8.7104), (49.6731, 8.7202)]
        shared_db = "\n".join(["Bensheim → Lindenfels, Testhaltestelle", "Di, 08.12.2026", "", "Bus 665", "Richtung Lindenfels",
                               "Ab 08:12 Bensheim", "An 09:01 Lindenfels, Testhaltestelle"])

        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            pg = h.page
            h.context.add_init_script("""window.__shared = [];
                Object.defineProperty(Navigator.prototype, 'share', {configurable: true, get: () => async d => { window.__shared.push(d); }});""")
            pg.route("https://api.transitous.org/**", transitous)
            pg.route("https://brouter.de/**", brouter)
            pg.route("https://api.open-meteo.com/**", weather)
            pg.route("https://api.komoot.de/**", lambda r: r.fulfill(status=200, headers=cors, body=json.dumps(komoot)))
            pg.route("https://nominatim.openstreetmap.org/**", lambda r: r.fulfill(status=200, headers=cors, body=json.dumps(nominatim)))
            ui.open_url(srv.base_url)
            pg.evaluate("() => { localStorage.clear(); localStorage.setItem('sw:base', JSON.stringify('jugenheim')); localStorage.setItem('sw:day', JSON.stringify('wd')); }")
            pg.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()

            # just a destination: search, pick, the tour page opens and fills itself
            pg.locator('#pills .pill[data-f="new"]').click()
            pg.wait_for_selector("#ntPlaceForm", state="visible")
            pg.fill("#ntPlace", "Lindenfels")
            pg.locator("#ntPlaceForm button[type=submit]").click()
            pg.locator(".geo-item[data-nt-place]").first.click()
            ui.wait_for_detail()
            self.assertEqual(pg.locator("#detail h2").inner_text().strip(), "Lindenfels")
            pg.wait_for_function("() => document.querySelector('#detail').innerText.includes('RB 99')", timeout=10000)
            for _ in range(40):
                if len(calls["plan"]) >= 12:
                    break
                pg.wait_for_timeout(250)
            self.assertEqual(len(calls["plan"]), 12, "connections for 2 bases × 3 day types, there and back")
            self.assertIn("Hell von", pg.locator("#detail .daylight").inner_text())
            pg.wait_for_selector("#detail .wx:not([hidden])", timeout=6000)
            wx = pg.locator("#detail .wx").inner_text()
            self.assertIn("2–7 °C", wx)
            self.assertIn("Regen 60 %", wx)
            ui.select_day("so")
            txt = ui.detail_text()
            self.assertIn("keine passende Verbindung", txt)
            self.assertIn("Werktag (Mo–Fr)", txt)
            ui.select_day("wd")

            # calendar (web: .ics file with outbound, hike and return)
            with pg.expect_download(timeout=10000) as dl:
                pg.locator("#calBtn").click()
            from pathlib import Path as _P
            ics = _P(dl.value.path()).read_text(encoding="utf-8")
            self.assertTrue(dl.value.suggested_filename.endswith(".ics"))
            self.assertEqual(ics.count("BEGIN:VEVENT"), 3, ics)
            self.assertRegex(ics, r"DTSTART:\d{8}T\d{6}Z")
            self.assertIn("SUMMARY:Hinfahrt: Lindenfels", ics)

            # edit: name, note, suggestion for the catalogue
            pg.locator('#dtTabs [data-page="info"]').click()
            pg.fill("#ownName", "Lindenfels-Runde")
            pg.fill("#ownNote", "Kaffee im Ort")
            pg.locator("#ownSaveBtn").click()
            self.assertEqual(pg.locator("#detail h2").inner_text().strip(), "Lindenfels-Runde")
            self.assertIn("Kaffee im Ort", pg.locator("#detail .own-note").inner_text())
            pg.locator("#ownCatalogBtn").click()
            self.assertEqual(pg.locator("#ownCatalogBtn").get_attribute("aria-pressed"), "true")

            # kept: without the live service the times are still there (no new request, no error box)
            n_plan = len(calls["plan"])
            pg.unroute("https://api.transitous.org/**")
            pg.route("https://api.transitous.org/**", lambda r: r.fulfill(status=503, headers=cors, body=""))
            pg.goto(srv.base_url)
            ui.wait_for_cards()
            pg.locator('#pills .pill[data-f="own"]').click()
            pg.wait_for_timeout(400)
            ui.open_card_matching("Lindenfels-Runde")
            ui.wait_for_detail()
            pg.wait_for_function("() => document.querySelector('#detail').innerText.includes('RB 99')", timeout=8000)
            self.assertEqual(pg.locator("#livePlanRetryBtn").count(), 0)
            self.assertIn("Verbindungen berechnet am", ui.detail_text())
            self.assertEqual(len(calls["plan"]), n_plan, "kept connections were fetched again")
            ui.go_back()
            pg.unroute("https://api.transitous.org/**")
            pg.route("https://api.transitous.org/**", transitous)

            # Komoot link
            pg.locator('#pills .pill[data-f="new"]').click()
            pg.fill("#ntLink", "https://www.komoot.com/de-de/tour/123456789?share_token=abc&ref=wtd")
            pg.locator("#ntLinkForm button[type=submit]").click()
            pg.wait_for_function("() => (document.querySelector('#detail h2')?.innerText || '').includes('Komoot-Testtour')", timeout=10000)
            self.assertRegex(ui.detail_text(), r"\d+,\d km")
            ui.go_back()

            # Mapy route link (waypoints in rc) → hiking route between exactly these waypoints
            link = f"https://mapy.com/de/turisticka?planovani-trasy&rc={_mapy_rc(mapy_wps)}&rs=coor&rs=coor&rs=coor&x=8.71&y=49.66&z=13"
            pg.locator('#pills .pill[data-f="new"]').click()
            pg.fill("#ntLink", link)
            pg.locator("#ntLinkForm button[type=submit]").click()
            pg.wait_for_function("() => /Testhaltestelle/.test(document.querySelector('#detail h2')?.innerText || '')", timeout=10000)
            self.assertEqual(len(calls["brouter"]), 1)
            got = [tuple(float(v) for v in p.split(",")) for p in unquote(parse_qs(urlsplit(calls["brouter"][0]).query)["lonlats"][0]).split("|")]
            self.assertEqual(len(got), 3)
            for (lon, lat), (wlat, wlon) in zip(got, mapy_wps):
                self.assertAlmostEqual(lat, wlat, places=4)
                self.assertAlmostEqual(lon, wlon, places=4)
            ui.go_back()

            # a shared connection to a place without a tour: "new tour from here"
            pg.evaluate("t => window.swHandleShared({kind: 'text', text: t})", shared_db)
            pg.locator("[data-share-new]").click()
            ui.wait_for_detail()
            pg.wait_for_function("() => (document.querySelector('#detail h2')?.innerText || '').includes('Testhaltestelle')", timeout=10000)
            self.assertGreater(pg.locator("#detail .shared-trip").count(), 0, "the shared connection is not on the new tour")

            # share a catalogue tour: the link opens the same tour, day and base
            pg.goto(f"{srv.base_url}#tour={curated['id']}&day=sa&base=karlsruhe")
            pg.reload(wait_until="domcontentloaded")
            ui.wait_for_detail()
            self.assertEqual(pg.locator('#daySeg button[aria-pressed="true"]').get_attribute("data-d"), "sa")
            self.assertIn("Karlsruhe", ui.header_text() + ui.detail_text())
            pg.locator("#shareTourBtn").click()
            pg.wait_for_timeout(300)
            shared = pg.evaluate("() => window.__shared")
            self.assertEqual(len(shared), 1)
            self.assertIn(f"https://oliver-simon.github.io/suedwest-touren/#tour={curated['id']}&day=sa&base=karlsruhe", shared[0]["text"])

            self.assertEqual(h.page_errors, [])
            self.assertEqual([e for e in h.console_errors if "api.transitous.org" not in e], [])


_CORS = {"Access-Control-Allow-Origin": "*", "Content-Type": "application/json"}


def _fake_transitous(calls: dict[str, list[str]], stop: dict[str, Any], late_return: bool = False) -> Any:
    """Transitous stand-in: stops next to any point, hourly trains (none on Sunday); with late_return the return
    query (10:00 local) also yields a train at 00:05 the next night, as Transitous does when a day has few trains."""
    import datetime as _dt
    from urllib.parse import parse_qs, urlsplit

    def handler(route: Any) -> None:
        u = urlsplit(route.request.url)
        q = parse_qs(u.query)
        body: Any = {}
        if u.path.endswith("/reverse-geocode"):
            lat, lon = (float(x) for x in q["place"][0].split(","))
            body = [{"name": stop["name"], "lat": lat + 0.001, "lon": lon + 0.001, "id": "t:1"}]
        elif u.path.endswith("/geocode"):
            body = [{"name": stop["name"], "lat": stop["lat"], "lon": stop["lon"], "id": "t:1"}]
        elif u.path.endswith("/plan"):
            calls.setdefault("plan", []).append(route.request.url)
            t0 = _dt.datetime.strptime(q["time"][0], "%Y-%m-%dT%H:%M:%SZ")
            fl = [float(x) for x in q["fromPlace"][0].split(",")]
            tl = [float(x) for x in q["toPlace"][0].split(",")]
            deps = [] if t0.weekday() == 6 else [t0 + _dt.timedelta(hours=k, minutes=7) for k in range(int(q["searchWindow"][0]) // 3600)]
            if late_return and deps and t0.hour == 9:
                deps.append(t0 + _dt.timedelta(hours=14, minutes=5))   # 23:05Z = 00:05 Berlin, next day
            its = [{"legs": [{"mode": "REGIONAL_RAIL", "routeShortName": "RB 99", "headsign": "Testziel",
                              "startTime": d.strftime("%Y-%m-%dT%H:%M:%SZ"), "endTime": (d + _dt.timedelta(minutes=48)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                              "from": {"name": "Teststart", "lat": fl[0], "lon": fl[1]}, "to": {"name": "Testziel", "lat": tl[0], "lon": tl[1]}}]}
                   for d in deps]
            body = {"itineraries": its}
        route.fulfill(status=200, headers=_CORS, body=json.dumps(body))
    return handler


def _gpx(name: str, lat0: float, lon0: float, n: int = 40) -> str:
    return ('<?xml version="1.0"?><gpx version="1.1" creator="t" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>' + name + "</name><trkseg>"
            + "".join(f'<trkpt lat="{lat0 + i * 0.001:.5f}" lon="{lon0 + i * 0.0012:.5f}"><ele>{200 + i}</ele></trkpt>' for i in range(n))
            + "</trkseg></trk></gpx>")


def _fresh_app(h: MobileAppHarness, ui: AppUI, url: str) -> None:
    ui.open_url(url)
    h.page.evaluate("() => { localStorage.clear(); localStorage.setItem('sw:base', JSON.stringify('jugenheim')); localStorage.setItem('sw:day', JSON.stringify('wd')); }")
    h.page.reload(wait_until="domcontentloaded")
    ui.wait_for_cards()


class TestTier4OwnToursReview(unittest.TestCase):
    """Antigravity's review of the own-tour features (09.12.2026), one scenario per confirmed P1 finding."""

    def test_t4_022_mapy_link_with_every_rc_character_and_rc_at_the_end(self) -> None:
        """Mapy's rc alphabet has 64 characters (the 64th is "."); a link whose rc ends with "." keeps it."""
        from urllib.parse import parse_qs, urlsplit, unquote
        cfg, _ = _cfg_loader()
        # waypoints whose code uses the 64th character and ends with it
        base = [(49.6512, 8.6981), (49.6600, 8.7104)]
        wps = None
        for k in range(4000):
            cand = base + [(49.6731 + k * 0.00001, 8.7202)]
            rc = _mapy_rc(cand)
            if rc.endswith("."):
                wps = cand
                break
        self.assertIsNotNone(wps, "no waypoint set whose code ends with '.'")
        calls: dict[str, list[str]] = {}
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            pg = h.page
            pg.route("https://api.transitous.org/**", _fake_transitous(calls, {"name": "Testhalt", "lat": 49.66, "lon": 8.71}))

            def brouter(route: Any) -> None:
                calls.setdefault("brouter", []).append(route.request.url)
                ll = [tuple(float(v) for v in p.split(",")) for p in unquote(parse_qs(urlsplit(route.request.url).query)["lonlats"][0]).split("|")]
                coords = [[lo, la, 300] for lo, la in ll]
                route.fulfill(status=200, headers=_CORS, body=json.dumps({"features": [{"geometry": {"coordinates": coords}}]}))
            pg.route("https://brouter.de/**", brouter)
            _fresh_app(h, ui, srv.base_url)
            pg.locator('#pills .pill[data-f="new"]').click()
            pg.fill("#ntLink", f"Schau mal: https://mapy.com/de/turisticka?planovani-trasy&x=8.71&y=49.66&z=13&rc={_mapy_rc(wps)}")
            pg.locator("#ntLinkForm button[type=submit]").click()
            pg.wait_for_function("() => /Testhalt/.test(document.querySelector('#detail h2')?.innerText || '')", timeout=10000)
            got = [tuple(float(v) for v in p.split(",")) for p in unquote(parse_qs(urlsplit(calls["brouter"][0]).query)["lonlats"][0]).split("|")]
            self.assertEqual(len(got), len(wps))
            for (lon, lat), (wlat, wlon) in zip(got, wps):
                self.assertAlmostEqual(lat, wlat, places=4)
                self.assertAlmostEqual(lon, wlon, places=4)
            self.assertEqual(h.page_errors, [])

    def test_t4_023_replacing_the_track_updates_map_and_mapy_link_at_once(self) -> None:
        """Replacing an own tour's track shows the new track right away (map line, Mapy route link), not after a reload."""
        from urllib.parse import parse_qs, urlsplit
        cfg, _ = _cfg_loader()
        calls: dict[str, list[str]] = {}
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            pg = h.page
            pg.route("https://api.transitous.org/**", _fake_transitous(calls, {"name": "Testhalt", "lat": 49.7, "lon": 8.7}))
            _fresh_app(h, ui, srv.base_url)
            pg.evaluate("g => window.swHandleShared({kind: 'file', name: 'a.gpx', text: g})", _gpx("Strecke A", 49.70, 8.70))
            ui.wait_for_detail()
            mapy = lambda: parse_qs(urlsplit(pg.locator('#detail a[data-app="mapy"]').first.get_attribute("href") or "").query).get("start", [""])[0]
            pg.wait_for_function("() => /start=8\\.70000,49\\.70000/.test(document.querySelector('#detail a[data-app=\"mapy\"]')?.href || '')", timeout=8000)
            pg.locator('#dtTabs [data-page="info"]').click()
            pg.set_input_files("#ownGpxFile", files=[{"name": "b.gpx", "mimeType": "application/gpx+xml", "buffer": _gpx("Strecke B", 49.40, 8.60).encode()}])
            try:
                pg.wait_for_function("() => /start=8\\.60000,49\\.40000/.test(document.querySelector('#detail a[data-app=\"mapy\"]')?.href || '')", timeout=8000)
            except Exception:
                pass
            self.assertEqual(mapy(), "8.60000,49.40000", "Mapy link still shows the old track")
            self.assertEqual(h.page_errors, [])

    def test_t4_024_return_after_midnight_is_the_last_safe_return(self) -> None:
        """Live returns are ordered over midnight: a train at 00:05 is the last one, not the first."""
        cfg, _ = _cfg_loader()
        calls: dict[str, list[str]] = {}
        nominatim = [{"display_name": "Lindenfels, Hessen", "name": "Lindenfels", "lat": "49.6840", "lon": "8.7800"}]
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            pg = h.page
            pg.route("https://api.transitous.org/**", _fake_transitous(calls, {"name": "Testhalt", "lat": 49.68, "lon": 8.78}, late_return=True))
            pg.route("https://nominatim.openstreetmap.org/**", lambda r: r.fulfill(status=200, headers=_CORS, body=json.dumps(nominatim)))
            _fresh_app(h, ui, srv.base_url)
            pg.locator('#pills .pill[data-f="new"]').click()
            pg.fill("#ntPlace", "Lindenfels")
            pg.locator("#ntPlaceForm button[type=submit]").click()
            pg.locator(".geo-item[data-nt-place]").first.click()
            ui.wait_for_detail()
            pg.wait_for_function("() => document.querySelector('#detail').innerText.includes('RB 99')", timeout=10000)
            txt = ui.detail_text() + pg.locator("#dtPage-fahrten").inner_text()
            self.assertRegex(txt, r"00:05\D", "the 00:05 train is missing")
            self.assertIn("00:05", pg.locator("#dtPage-fahrten .chip.ok").first.inner_text(), "00:05 is not the last safe return")
            self.assertNotRegex(txt, r"\b24:\d\d\b")
            self.assertEqual(h.page_errors, [])

    def test_t4_025_broken_deep_link_and_weather_failure_do_not_break_the_app(self) -> None:
        """A cut-off link (#tour=%E0%A4%A) must not stop the start; a failing weather service only hides the weather."""
        cfg, _ = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            pg = h.page
            pg.route("https://api.open-meteo.com/**", lambda r: r.fulfill(status=503, headers=_CORS, body=""))
            ui.open_url(srv.base_url)
            pg.goto(f"{srv.base_url}#tour=%E0%A4%A")
            pg.reload(wait_until="domcontentloaded")
            ui.wait_for_cards()
            self.assertEqual(h.page_errors, [], "the broken link stopped the app start")
            ui.open_card_index(0)
            ui.wait_for_detail()
            pg.wait_for_timeout(2500)
            self.assertNotIn("°C", ui.detail_text())
            self.assertEqual(h.page_errors, [])
            self.assertEqual([e for e in h.console_errors if "open-meteo" not in e], [])


class TestTier4OwnToursNoStop(unittest.TestCase):
    def test_t4_026_track_end_without_nearby_stop_still_gets_connections(self) -> None:
        """Device test 09.12.2026: a track ending deep in the forest has no stop nearby (Transitous answers with no
        stops). That is not "offline": the tour plans from the track ends themselves and shows its connections."""
        from urllib.parse import urlsplit
        cfg, _ = _cfg_loader()
        calls: dict[str, list[str]] = {}
        inner = _fake_transitous(calls, {"name": "Testhalt", "lat": 49.7, "lon": 8.7})

        def no_stops(route: Any) -> None:
            if urlsplit(route.request.url).path.endswith("/reverse-geocode"):
                route.fulfill(status=200, headers=_CORS, body="[]")
            else:
                inner(route)
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            pg = h.page
            pg.route("https://api.transitous.org/**", no_stops)
            _fresh_app(h, ui, srv.base_url)
            pg.evaluate("g => window.swHandleShared({kind: 'file', name: 'wald.gpx', text: g})", _gpx("Waldrunde", 49.67, 8.72))
            ui.wait_for_detail()
            try:
                pg.wait_for_function("() => document.querySelector('#detail').innerText.includes('RB 99')", timeout=10000)
            except Exception:
                pass
            self.assertIn("RB 99", ui.detail_text(), "no connections for a track without a stop at its end")
            self.assertEqual(pg.locator("#livePlanRetryBtn").count(), 0)
            self.assertGreaterEqual(len(calls.get("plan", [])), 2)
            self.assertEqual(h.page_errors, [])
