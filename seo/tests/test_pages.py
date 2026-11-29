import re, unittest, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
BASE = "https://moneypot.web.app"

def pages():
    out = []
    for d in ("problems", "alternatives", "best", "for", "guides"):
        out += list((ROOT / d).rglob("*.html"))
    return out

def words_before_first_h2(h):
    m = re.search(r'<p class="seo-answer">(.*?)</p>', h, re.S)
    return re.sub(r"<[^>]+>", "", m.group(1)).split()

class SeoPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(ROOT / "seo/generate.py")], check=True, capture_output=True)
        cls.files = pages()

    def test_page_count(self):
        self.assertGreaterEqual(len(self.files), 35)

    def test_answer_in_first_100_words(self):
        for f in self.files:
            w = words_before_first_h2(f.read_text())
            self.assertTrue(10 <= len(w) <= 100, f"{f}: {len(w)} words")

    def test_unique_titles_and_descriptions(self):
        titles, descs = {}, {}
        for f in self.files:
            h = f.read_text()
            t = re.search(r"<title>(.*?)</title>", h).group(1)
            d = re.search(r'name="description" content="(.*?)"', h).group(1)
            self.assertNotIn(t, titles, f"dup title {f} {titles.get(t)}")
            self.assertNotIn(d, descs, f"dup desc {f}")
            titles[t] = f; descs[d] = f
            self.assertLessEqual(len(t), 70, t)

    def test_canonical_matches_sitemap(self):
        sm = (ROOT / "sitemap.xml").read_text()
        for f in self.files:
            c = re.search(r'rel="canonical" href="(.*?)"', f.read_text()).group(1)
            self.assertIn(f"<loc>{c}</loc>", sm)

    def test_internal_links_resolve(self):
        for f in self.files:
            for href in re.findall(r'href="(/[^"#]*)"', f.read_text()):
                p = ROOT / href.strip("/")
                ok = p.is_file() or (p.with_suffix(".html")).is_file() or (p / "index.html").is_file() or href == "/"
                self.assertTrue(ok, f"{f}: {href}")

    def test_download_cta_and_single_h1(self):
        for f in self.files:
            h = f.read_text()
            self.assertEqual(h.count("<h1>"), 1, f)
            if "/guides/" not in str(f):
                self.assertIn("apps.apple.com/app/id6778097835", h)

    def test_no_false_bank_claims(self):
        # MoneyPot has no bank linking; pages must never promise it.
        for f in self.files:
            h = f.read_text().lower()
            self.assertNotIn("moneypot syncs with your bank", h)
            self.assertNotIn("connect your bank to moneypot", h)

    def test_robots_points_to_sitemap(self):
        self.assertIn("Sitemap: " + BASE + "/sitemap.xml", (ROOT / "robots.txt").read_text())

if __name__ == "__main__":
    unittest.main()
