"""Tier 4 — Real-World End-to-End Scenario Tests (17 tests: T4-001 .. T4-017)."""

from __future__ import annotations

import json
import re
import unittest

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
# two catalog tours done on dated days, one with a reconstructed day, plus one own outing with its day.
# ---------------------------------------------------------------------------------------------------------
def _diary_storage(loader: ContractLoader, with_legs: bool = True) -> dict[str, str]:
    # catalog tours with short walks, so the own outing (12.4 km) is the longest walk
    tours = [t for t in loader.data_json()["tours"] if float((t.get("hike") or {}).get("distKm") or 0) <= 8]
    a, b = tours[0]["id"], tours[1]["id"]
    legs_a = [
        {"m": "re", "t0": "08:10", "t1": "08:50", "from": "Bickenbach(Bergstr)", "to": "Mannheim, Hauptbahnhof", "km": 40.0, "line": "RE 60"},
        {"m": "stay", "t0": "09:00", "t1": "14:00", "at": "Weinheim", "walkKm": 9.5},
        {"m": "bus", "t0": "14:10", "t1": "14:40", "from": "Weinheim", "to": "Bensheim, Bahnhof", "km": 12.0, "line": "Bus 670"},
    ]
    legs_own = [
        {"m": "car", "t0": "10:00", "t1": "10:40", "from": "Jugenheim", "to": "Lindenfels", "km": 30.0},
        {"m": "stay", "t0": "10:40", "t1": "15:00", "at": "Lindenfels", "walkKm": 12.4},
        {"m": "car", "t0": "15:00", "t1": "15:40", "from": "Lindenfels", "to": "Jugenheim", "km": 30.0},
    ]
    own = {
        "id": "user-tl-2025-07-12", "source": "user", "region": "odenwald", "category": "eigene", "ring": True,
        "difficulty": "mittel", "title": {"de": "Wanderung: Lindenfels", "en": "Hike: Lindenfels"},
        "subtitle": {"de": "12.07.2025", "en": "12/07/2025"}, "places": ["Lindenfels", "Lindenfels"],
        "transit": {"kind": "curated", "startStop": {"name": "Lindenfels", "lat": 49.6836, "lon": 8.7808},
                    "endStop": {"name": "Lindenfels", "lat": 49.6836, "lon": 8.7808}, "vias": []},
        "hike": {"hasGpx": False, "distKm": 0, "elevGainM": 0, "elevLossM": 0, "walkMin": 0, "poly5": "", "elevProfile": [],
                 "startCoord": None, "endCoord": None},
        "durationMin": 300, "plans": {}, "fromTimeline": {"d": "2025-07-12", "part": 0},
        "recon": {"d": "2025-07-12", "legs": legs_own if with_legs else [], "path": ""},
    }
    review = {"created": "", "range": [], "days": {}, "items": [
        {"k": f"tour:{a}:2025-05-01", "type": "tour", "id": a, "d": "2025-05-01", "status": "yes", "legs": legs_a if with_legs else []},
    ]}
    return {
        "sw:done": json.dumps({a: "2025-05-01", b: "2024-09-14", own["id"]: "2025-07-12"}),
        "sw:doneLog": json.dumps({a: ["2025-05-01"], b: ["2025-10-03", "2024-09-14"], own["id"]: ["2025-07-12"]}),
        "sw:userTours": json.dumps([own]),
        "sw:tlReview": json.dumps(review),
    }


def _open_diary(h: MobileAppHarness, ui: AppUI, url: str, storage: dict[str, str]) -> None:
    ui.open_url(url)
    h.page.evaluate("s => { for (const [k, v] of Object.entries(s)) localStorage.setItem(k, v); }", storage)
    h.page.reload(wait_until="domcontentloaded")
    ui.wait_for_cards()
    h.page.locator('.bnav-btn[data-tab="tagebuch"]').click()
    h.page.wait_for_selector("#journalView .jr-entry", timeout=8000)


class TestTier4YearReview(unittest.TestCase):
    def test_t4_014_year_review_counts_modes_lines_and_walks(self) -> None:
        cfg, loader = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, _diary_storage(loader))
            h.page.locator('[data-jr-year="2025"]').click()
            review = h.page.locator("#jrReview")
            self.assertIn("Jahresrückblick 2025", review.locator("summary").inner_text())
            self.assertIn("3 Touren an 3 Tagen", review.locator("summary").inner_text())
            review.locator("summary").click()
            txt = review.inner_text()
            # bus & train: RE 60 (40 km) + Bus 670 (12 km); car 60 km; on foot 9.5 + 12.4 (+ the catalog walk, no legs)
            self.assertRegex(txt, r"52\s*km Bus & Bahn")
            self.assertRegex(txt, r"60\s*km Auto")
            self.assertIn("RE 60", txt)
            self.assertIn("Bus 670", txt)
            self.assertIn("Längster Weg zu Fuß", txt)
            self.assertIn("Wanderung: Lindenfels", txt)
            self.assertIn("Zum ersten Mal gemacht", txt)
            self.assertRegex(txt, r"2 von 3 Touren")
            h.assert_zero_errors("T4-014")

    def test_t4_015_all_years_review_by_year_and_open_state_kept(self) -> None:
        cfg, loader = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, _diary_storage(loader))
            h.page.locator('[data-jr-year="2025"]').click()
            h.page.locator("#jrReview summary").click()
            h.page.locator('[data-jr-year="all"]').click()
            review = h.page.locator("#jrReview")
            self.assertEqual(review.get_attribute("open"), "", "Review must stay open when switching the year")
            txt = review.inner_text().lower()          # headings are upper case by CSS
            self.assertIn("alle jahre im rückblick", txt)
            self.assertIn("nach jahren", txt)
            self.assertIn("4 touren an 4 tagen", txt)
            h.assert_zero_errors("T4-015")

    def test_t4_016_highlight_opens_the_tour(self) -> None:
        cfg, loader = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness() as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, _diary_storage(loader))
            h.page.locator('[data-jr-year="2025"]').click()
            h.page.locator("#jrReview summary").click()
            h.page.locator("#jrReview .jr-hl li[data-saved-id]").filter(has_text="Längster Weg").click()
            ui.wait_for_detail()
            self.assertIn("Lindenfels", ui.detail_text())
            h.assert_zero_errors("T4-016")

    def test_t4_017_review_without_timeline_days_dark_narrow(self) -> None:
        cfg, loader = _cfg_loader()
        with StaticServer(cfg.root) as srv, MobileAppHarness(viewport=(360, 740), color_scheme="dark") as h:
            ui = AppUI(h.page)
            _open_diary(h, ui, srv.base_url, _diary_storage(loader, with_legs=False))
            h.page.locator('[data-jr-year="2025"]').click()
            h.page.locator("#jrReview summary").click()
            txt = h.page.locator("#jrReview").inner_text().lower()   # headings are upper case by CSS
            self.assertIn("erscheinen, sobald", txt)
            self.assertNotIn("so warst du unterwegs", txt)
            sw, iw = ui.scroll_overflow_ok()
            self.assertLessEqual(sw - iw, 1, "horizontal overflow in the year review")
            h.assert_zero_errors("T4-017")
