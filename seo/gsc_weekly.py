#!/usr/bin/env python3
"""Search Console helper for the MoneyPot SEO site (step 6 of the SEO plan). No dependencies.

  python3 seo/gsc_weekly.py setup --owner you@example.com   # once, after the verification tag is live
  python3 seo/gsc_weekly.py report                          # weekly

setup: the seo-gsc service account verifies the site through the meta tag in
index.html, adds the Search Console property, submits sitemap.xml and adds
--owner as a second owner so the property shows up in that account's UI.

report: last 28 days of Search Console data. Queries with impressions but no
clicks come first (rewrite those titles before writing new pages), then pages,
sitemap status and the index status of every sitemap URL. Writes
seo/reports/gsc-<date>.md and .json (seo/** is not deployed).

Auth: a short-lived token for the service account, minted with
`gcloud auth print-access-token --impersonate-service-account`. The gcloud
account needs roles/iam.serviceAccountTokenCreator on that service account;
pick it with GSC_GCLOUD_ACCOUNT. GSC_ACCESS_TOKEN overrides both. No key file.
"""
import argparse, datetime as dt, html, json, os, re, subprocess, sys
import urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://moneypot.web.app/"
SITEMAP = SITE + "sitemap.xml"
SA = "seo-gsc@api-cost-tracker-appskies.iam.gserviceaccount.com"
WM = "https://www.googleapis.com/webmasters/v3"
SV = "https://www.googleapis.com/siteVerification/v1"
INSPECT = "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect"
SCOPE_READ = "https://www.googleapis.com/auth/webmasters.readonly"
SCOPE_SETUP = "https://www.googleapis.com/auth/webmasters,https://www.googleapis.com/auth/siteverification"
STOP = set("a an and are as at be by can do does for from how i in into is it its me my no not of on or so that the this to vs what when which who why will with without you your".split())


def enc(s):
    return urllib.parse.quote(urllib.parse.unquote(s), safe="")


# ------------------------------------------------------------------ pure helpers
def window(today, days=28, lag=3):
    """GSC data settles about three days late, so the window ends there."""
    end = today - dt.timedelta(days=lag)
    return (end - dt.timedelta(days=days - 1)).isoformat(), end.isoformat()


def zero_click(rows, min_impressions=5):
    keep = [r for r in rows if r["clicks"] == 0 and r["impressions"] >= min_impressions]
    return sorted(keep, key=lambda r: (-r["impressions"], r["position"]))


def local_file(url, site=SITE, root=ROOT):
    """Map a live URL to the HTML file that serves it (firebase cleanUrls)."""
    if not url.startswith(site):
        return None
    path = urllib.parse.urlsplit(url).path.lstrip("/")
    if path == "" or path.endswith("/"):
        f = root / path / "index.html"
    elif path.endswith(".html"):
        f = root / path
    else:
        f = root / (path + ".html")
    return f if f.is_file() else None


def title_of(url, site=SITE, root=ROOT):
    f = local_file(url, site, root)
    m = f and re.search(r"<title>(.*?)</title>", f.read_text(), re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def _stem(w):
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def _words(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]


def missing_words(query, title):
    """Content words the searcher typed that the page title does not contain."""
    have = {_stem(w) for w in _words(title)}
    return [w for w in _words(query) if _stem(w) not in have]


def _cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def _short(url, site):
    return "/" + url[len(site):] if url.startswith(site) else url


def build_report(start, end, rows, pages, inspections=None, sitemaps=None, min_impressions=5, site=SITE, root=ROOT):
    clicks = sum(p["clicks"] for p in pages)
    impr = sum(p["impressions"] for p in pages)
    out = [f"# GSC haftalık tarama: {site}", "",
           f"Pencere: {start} .. {end}. Toplam {clicks} tıklama, {impr} gösterim, "
           f"{len(pages)} sayfa, {len(rows)} sorgu+sayfa satırı.", ""]

    out += [f"## Kolay kazanç: gösterim var, tıklama yok (en az {min_impressions} gösterim)", "",
            "Önce bunların title'ını kullanıcının yazdığına göre yeniden yaz, yeni sayfa açma.", ""]
    zc = zero_click(rows, min_impressions)
    if zc:
        out += ["| Sorgu | Sayfa | Gösterim | Ort. sıra | Şu anki title | Title'da olmayan kelimeler |",
                "|---|---|---|---|---|---|"]
        for r in zc[:50]:
            q, page = r["keys"]
            t = title_of(page, site, root)
            out.append(f"| {_cell(q)} | {_cell(_short(page, site))} | {r['impressions']} | {r['position']:.1f} | "
                       f"{_cell(t) or '?'} | {_cell(', '.join(missing_words(q, t))) or '-'} |")
    else:
        out.append("Bu pencerede yok.")
    out.append("")

    out += ["## Sayfalar (gösterime göre)", ""]
    if pages:
        out += ["| Sayfa | Tıklama | Gösterim | CTR | Ort. sıra |", "|---|---|---|---|---|"]
        for p in sorted(pages, key=lambda p: -p["impressions"])[:30]:
            out.append(f"| {_cell(_short(p['keys'][0], site))} | {p['clicks']} | {p['impressions']} | "
                       f"{p['ctr'] * 100:.1f}% | {p['position']:.1f} |")
    else:
        out.append("Bu pencerede yok.")
    out.append("")

    out += ["## Sitemap", ""]
    for s in sitemaps or []:
        out.append(f"- {s.get('path')}: gönderildi {s.get('lastSubmitted', '?')}, "
                   f"son okuma {s.get('lastDownloaded', 'henüz yok')}, hata {s.get('errors', 0)}, uyarı {s.get('warnings', 0)}")
    if not sitemaps:
        out.append("- Gönderilmiş sitemap yok.")
    out.append("")

    if inspections is not None:
        ok = sum(1 for v in inspections.values() if v.get("verdict") == "PASS")
        out += ["## İndeks durumu (sitemap URL'leri)", "", f"{ok}/{len(inspections)} indeksli.", ""]
        states = {}
        for u, v in inspections.items():
            if v.get("verdict") != "PASS":
                states.setdefault(v.get("coverageState", "?"), []).append(_short(u, site))
        for state, urls in sorted(states.items(), key=lambda kv: -len(kv[1])):
            out.append(f"- {state} ({len(urls)}): " + ", ".join(sorted(urls)))
        out.append("")
    return "\n".join(out)


# ------------------------------------------------------------------ API
def setup(call, site=SITE, sitemap=SITEMAP, owner=None):
    res = call("POST", f"{SV}/webResource?verificationMethod=META", {"site": {"type": "SITE", "identifier": site}})
    call("PUT", f"{WM}/sites/{enc(site)}")
    call("PUT", f"{WM}/sites/{enc(site)}/sitemaps/{enc(sitemap)}")
    owners = res.get("owners", [])
    if owner and owner not in owners:
        res = call("PUT", f"{SV}/webResource/{enc(res['id'])}", {"site": res["site"], "owners": owners + [owner]})
    return res


def fetch(call, site, start, end):
    def query(dims, limit):
        body = {"startDate": start, "endDate": end, "dimensions": dims, "rowLimit": limit}
        return call("POST", f"{WM}/sites/{enc(site)}/searchAnalytics/query", body).get("rows", [])
    sitemaps = call("GET", f"{WM}/sites/{enc(site)}/sitemaps").get("sitemap", [])
    return query(["query", "page"], 25000), query(["page"], 1000), sitemaps


def sitemap_urls(root=ROOT):
    return re.findall(r"<loc>(.*?)</loc>", (root / "sitemap.xml").read_text())


def inspect(call, urls, site):
    out = {}
    for u in urls:
        r = call("POST", INSPECT, {"inspectionUrl": u, "siteUrl": site, "languageCode": "en-US"})
        idx = r.get("inspectionResult", {}).get("indexStatusResult", {})
        out[u] = {k: idx.get(k) for k in ("verdict", "coverageState", "lastCrawlTime", "googleCanonical")}
    return out


def token(scopes):
    if os.environ.get("GSC_ACCESS_TOKEN"):
        return os.environ["GSC_ACCESS_TOKEN"]
    cmd = ["gcloud", "auth", "print-access-token", f"--impersonate-service-account={SA}", f"--scopes={scopes}"]
    if os.environ.get("GSC_GCLOUD_ACCOUNT"):
        cmd.append("--account=" + os.environ["GSC_GCLOUD_ACCOUNT"])
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit("gcloud could not mint a token for " + SA + ":\n" + p.stderr[-800:])
    return p.stdout.strip().splitlines()[-1]


def caller(tok):
    def call(method, url, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raise SystemExit(f"{method} {url} -> HTTP {e.code}: {e.read().decode()[:600]}")
        return json.loads(raw) if raw.strip() else {}
    return call


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--owner", help="Google account to add as a second owner")
    r = sub.add_parser("report")
    r.add_argument("--days", type=int, default=28)
    r.add_argument("--min-impressions", type=int, default=5)
    r.add_argument("--no-inspect", action="store_true", help="skip the per-URL index check")
    r.add_argument("--out", default=str(ROOT / "seo/reports"))
    a = ap.parse_args(argv)

    if a.cmd == "setup":
        res = setup(caller(token(SCOPE_SETUP)), owner=a.owner)
        print(json.dumps({"id": res.get("id"), "owners": res.get("owners")}, indent=2))
        return

    call = caller(token(SCOPE_READ))
    start, end = window(dt.date.today(), a.days)
    rows, pages, sitemaps = fetch(call, SITE, start, end)
    insp = None if a.no_inspect else inspect(call, sitemap_urls(), SITE)
    md = build_report(start, end, rows, pages, insp, sitemaps, a.min_impressions)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = dt.date.today().isoformat()
    (out / f"gsc-{stamp}.md").write_text(md + "\n")
    (out / f"gsc-{stamp}.json").write_text(json.dumps(
        {"window": [start, end], "rows": rows, "pages": pages, "sitemaps": sitemaps, "inspections": insp}, indent=1))
    print(md)


if __name__ == "__main__":
    main()
