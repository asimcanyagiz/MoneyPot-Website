import datetime as dt, sys, unittest, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "seo"))
import gsc_weekly as g

SITE = "https://moneypot.web.app/"

def row(q, page, clicks, impr, pos=9.0):
    return {"keys": [q, page], "clicks": clicks, "impressions": impr, "ctr": 0, "position": pos}

class Window(unittest.TestCase):
    def test_28_days_ending_3_days_ago(self):
        self.assertEqual(g.window(dt.date(2026, 12, 14)), ("2026-11-14", "2026-12-11"))

class ZeroClick(unittest.TestCase):
    def test_keeps_unclicked_rows_above_threshold_sorted_by_impressions(self):
        rows = [row("a", SITE, 0, 4), row("b", SITE, 0, 30), row("c", SITE, 1, 90), row("d", SITE, 0, 12)]
        self.assertEqual([r["keys"][0] for r in g.zero_click(rows, 5)], ["b", "d"])

class LocalFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.root = Path(self.tmp.name)
        for p in ("index.html", "guides/index.html", "alternatives/monarch-alternative.html"):
            (self.root / p).parent.mkdir(parents=True, exist_ok=True)
            (self.root / p).write_text(f"<html><head><title>T {p} &amp; more | MoneyPot</title></head></html>")
    def tearDown(self): self.tmp.cleanup()

    def test_clean_urls_map_to_html_files(self):
        f = lambda u: g.local_file(u, SITE, self.root)
        self.assertEqual(f(SITE), self.root / "index.html")
        self.assertEqual(f(SITE + "guides/"), self.root / "guides/index.html")
        self.assertEqual(f(SITE + "alternatives/monarch-alternative?x=1#y"), self.root / "alternatives/monarch-alternative.html")
        self.assertIsNone(f(SITE + "missing"))
        self.assertIsNone(f("https://other.example/"))

    def test_title_is_unescaped(self):
        self.assertEqual(g.title_of(SITE + "guides/", SITE, self.root), "T guides/index.html & more | MoneyPot")

class MissingWords(unittest.TestCase):
    def test_ignores_stopwords_and_plurals(self):
        t = "How to track expenses without linking your bank account | MoneyPot"
        self.assertEqual(g.missing_words("budget app without bank accounts", t), ["budget", "app"])
        self.assertEqual(g.missing_words("track expense", t), [])

class Report(unittest.TestCase):
    def test_sections_and_pipe_escaping(self):
        rows = [row("monarch alternative", SITE + "alternatives/monarch-alternative", 0, 40, 7.2), row("moneypot", SITE, 3, 10, 1.0)]
        pages = [{"keys": [SITE], "clicks": 3, "impressions": 10, "ctr": 0.3, "position": 1.0},
                 {"keys": [SITE + "alternatives/monarch-alternative"], "clicks": 0, "impressions": 40, "ctr": 0, "position": 7.2}]
        insp = {SITE: {"verdict": "PASS", "coverageState": "Submitted and indexed"},
                SITE + "guides/": {"verdict": "NEUTRAL", "coverageState": "Discovered - currently not indexed"}}
        sm = [{"path": SITE + "sitemap.xml", "lastSubmitted": "2026-12-14", "errors": "0", "warnings": "0"}]
        md = g.build_report("2026-11-14", "2026-12-11", rows, pages, insp, sm, root=ROOT)
        self.assertIn("## Kolay kazanç", md)
        self.assertIn("| monarch alternative | /alternatives/monarch-alternative | 40 | 7.2 |", md)
        self.assertIn("\\| MoneyPot", md)          # title pipe escaped inside the table
        self.assertNotIn("| moneypot | / |", md)     # clicked query is not a quick win
        self.assertIn("1/2 indeksli", md)
        self.assertIn("Discovered - currently not indexed", md)
        self.assertIn("## Sitemap", md)

    def test_empty_data_still_renders(self):
        md = g.build_report("2026-11-14", "2026-12-11", [], [], None, [], root=ROOT)
        self.assertIn("Bu pencerede yok", md)

class Setup(unittest.TestCase):
    def test_verifies_adds_property_submits_sitemap_then_adds_owner(self):
        calls = []
        def call(method, url, body=None):
            calls.append((method, url, body))
            if url.endswith("verificationMethod=META"):
                return {"id": "https%3A%2F%2Fmoneypot.web.app%2F", "site": body["site"], "owners": ["sa@x"]}
            return {"id": "https%3A%2F%2Fmoneypot.web.app%2F", "site": {}, "owners": (body or {}).get("owners", [])}
        res = g.setup(call, SITE, SITE + "sitemap.xml", owner="me@example.com")
        e = "https%3A%2F%2Fmoneypot.web.app%2F"
        self.assertEqual([(m, u) for m, u, _ in calls], [
            ("POST", g.SV + "/webResource?verificationMethod=META"),
            ("PUT", g.WM + "/sites/" + e),
            ("PUT", g.WM + "/sites/" + e + "/sitemaps/" + e + "sitemap.xml"),
            ("PUT", g.SV + "/webResource/" + e),
        ])
        self.assertEqual(calls[0][2], {"site": {"type": "SITE", "identifier": SITE}})
        self.assertEqual(calls[3][2]["owners"], ["sa@x", "me@example.com"])
        self.assertIn("me@example.com", res["owners"])

    def test_owner_already_present_is_not_re_added(self):
        calls = []
        def call(method, url, body=None):
            calls.append(url)
            return {"id": "x", "site": {}, "owners": ["sa@x", "me@example.com"]}
        g.setup(call, SITE, SITE + "sitemap.xml", owner="me@example.com")
        self.assertEqual(len(calls), 3)

class VerificationTag(unittest.TestCase):
    def test_homepage_keeps_the_search_console_tag(self):
        # Removing it un-verifies the seo-gsc service account and stops the weekly scan.
        self.assertIn('<meta name="google-site-verification" content="zkqAx9HTTE9ZFikqvdOaNHPxkpjVO2G-cQnrAUO8O5I">',
                      (ROOT / "index.html").read_text())

if __name__ == "__main__":
    unittest.main()
