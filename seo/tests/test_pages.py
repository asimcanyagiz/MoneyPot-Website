import json, re, unittest, subprocess, sys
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

    def test_mobile_nav_is_reachable(self):
        # Below 720px style.css hides .navbar-menu off-screen; only the
        # toggle (driven by js/main.js) can open it. Without them the
        # Guides/Contact/Download links are unreachable on phones.
        for f in self.files:
            h = f.read_text()
            self.assertIn('id="navbarMenu"', h, f)
            self.assertRegex(h, r'<button class="navbar-toggle" id="navbarToggle"[^>]*aria-controls="navbarMenu"', f)
            self.assertIn('<script src="/js/main.js" defer></script>', h, f)

    def test_no_fixed_navbar_offset(self):
        # The navbar is position: sticky (in flow), so .seo-main must not
        # reserve room for a fixed bar; 112px left a blank gap under it.
        css = (ROOT / "css/seo.css").read_text()
        m = re.search(r"\.seo-main\{[^}]*padding:(\d+)px", css)
        self.assertIsNotNone(m)
        self.assertLessEqual(int(m.group(1)), 48)

    def test_table_cells_do_not_collapse(self):
        # overflow-wrap:anywhere on .seo-main shrinks a cell's min-content
        # width to one letter, so on phones the label column rendered as
        # "W h at it is". Cells need break-word, which keeps word widths.
        css = (ROOT / "css/seo.css").read_text()
        m = re.search(r"\.seo-table th,\.seo-table td\{[^}]*overflow-wrap:break-word", css)
        self.assertIsNotNone(m, "seo-table cells must use overflow-wrap:break-word")

    def test_ranked_list_has_no_second_number(self):
        # Rank headings already read "1. Name"; the list marker must be off.
        # ".seo-main ol" (0,1,1) beat ".seo-rank" (0,1,0), so phones showed
        # "2.  2. Monefy". The rule needs at least the same specificity.
        css = (ROOT / "css/seo.css").read_text()
        self.assertRegex(css, r"\.seo-main \.seo-rank\{[^}]*list-style:none")
        ranked = [f for f in self.files if 'class="seo-rank"' in f.read_text()]
        self.assertTrue(ranked)
        for f in ranked:
            self.assertRegex(f.read_text(), r'<ol class="seo-rank"><li><h3>1\. ')

    def test_body_links_look_like_links(self):
        # style.css resets anchors to inherit color with no underline, so the
        # guide lists read as plain text on phones. Article links need a cue.
        css = (ROOT / "css/seo.css").read_text()
        self.assertRegex(css, r"\.seo-main article a:not\(\.seo-btn\)\{[^}]*text-decoration:underline")

    def test_homepage_links_to_guides_hub(self):
        # Without an internal link from / the SEO pages are only discoverable
        # through sitemap.xml and get no link equity from the homepage.
        self.assertRegex((ROOT / "index.html").read_text(), r'<a href="/?guides/">Guides</a>')

    def test_problem_quotes_are_on_topic(self):
        # First-match selection with substring regexes put a billing review on
        # the lost-data page ("deleted the app") and a payroll review on the
        # typing page ("Kennedy Center" matched "enter"). Word boundaries only.
        topic = {
            "expense-tracker-without-bank-linking": r"\b(bank|sync\w*|connect\w*)\b",
            "budget-app-without-subscription-paywall": r"\b(subscri\w*|pay\w*|premium|trial|fee|cancel\w*)\b",
            "stop-losing-budget-data": r"\b(lost|lose|losing|disappear\w*|wiped|recover\w*)\b",
            "track-expenses-without-typing": r"\b(enter\w*|manual\w*|typ\w*)\b",
            "simple-budget-app-not-complicated": r"\b(confus\w*|complicat\w*|clunky|difficult|hard)\b",
        }
        for slug, rx in topic.items():
            h = (ROOT / "problems" / f"{slug}.html").read_text()
            m = re.search(r'<blockquote>"(.*?)"<cite>', h, re.S)
            self.assertIsNotNone(m, slug)
            self.assertRegex(m.group(1).lower(), rx, slug)

    def test_unclear_quotes_are_not_shown(self):
        # Verbatim but unreadable or reads as praise in a 1-star context.
        for f in self.files:
            h = f.read_text()
            self.assertNotIn("If your bank into", h, f)
            self.assertNotIn("support is helping", h, f)

    def test_hosting_does_not_publish_repo_dotfiles(self):
        # firebase.json replaces Firebase's default "**/.*" ignore, so
        # /.gitignore was served publicly. Keep repo files off the site.
        ignore = json.loads((ROOT / "firebase.json").read_text())["hosting"]["ignore"]
        for pattern in (".gitignore", "**/.DS_Store", ".firebase/**"):
            self.assertIn(pattern, ignore)
        self.assertNotIn("**/.*", ignore)  # .well-known/apple-app-site-association must stay public

    def test_robots_points_to_sitemap(self):
        self.assertIn("Sitemap: " + BASE + "/sitemap.xml", (ROOT / "robots.txt").read_text())

if __name__ == "__main__":
    unittest.main()
