#!/usr/bin/env python3
"""MoneyPot SEO page generator. No dependencies. Run: python3 seo/generate.py
Writes problems/, alternatives/, best/, for/, sitemap.xml, robots.txt into the site root."""
import json, html, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://moneypot.web.app"
STORE = "https://apps.apple.com/app/id6778097835"
DATA = json.loads((ROOT / "seo/data/reviews-summary.json").read_text())
APPS = DATA["apps"]
SAMPLE = DATA["overall"]["low_star_sample"]
LASTMOD = DATA["collected"]

# What MoneyPot really does (from index.html). No bank linking, so we say so.
FEATURES = {
    "scan": ("AI receipt scan", "Snap a receipt or price tag and MoneyPot fills in the amount, merchant and category. You confirm and it is saved.", "Assets/fox/FoxScan.png"),
    "networth": ("Net worth", "Cash, savings, gold and crypto in one number, with live gold and crypto prices.", "Assets/fox/FoxSee.png"),
    "budget": ("Budgets and alerts", "A monthly budget with a progress ring and alerts at the thresholds you pick.", "Assets/fox/FoxReminder.png"),
    "widgets": ("Widgets", "Home-screen and lock-screen widgets for monthly spending and net worth.", "Assets/fox/FoxWidgets.png"),
    "privacy": ("Private iCloud sync", "Face ID lock and private iCloud sync. Records live in your Apple account, not on our servers. No third-party analytics.", "Assets/fox/FoxLock.png"),
    "categories": ("Auto-categorize", "Expenses land in a category automatically. Custom categories and icons are supported.", "Assets/fox/FoxSort.png"),
}
HONEST = "MoneyPot does not link to your bank. You add spending by scanning receipts or typing it in, which is the trade-off for never handing over bank credentials."
PRICING = "MoneyPot is free to start with an optional Premium upgrade."

THEME_LABEL = {
    "subscription_cost": "price, subscription, trial or cancellation",
    "bank_sync": "bank connection or syncing",
    "lost_data": "lost, deleted or reset data",
    "crash_bug": "crashes or bugs",
    "support": "support",
    "manual_entry": "data entry",
    "complicated": "complexity or confusing design",
    "receipt_scan": "receipt scanning",
}

def e(s): return html.escape(s, quote=True)

def stat(slug, theme):
    a = APPS[slug]; n = a["low_star_sample"]; c = a["theme_counts"].get(theme, 0)
    return a, n, c

# ---------------------------------------------------------------- data
PROBLEMS = [
    dict(slug="expense-tracker-without-bank-linking", theme="bank_sync", title="How to track expenses without linking your bank account",
         h1="How to track expenses without linking your bank account",
         answer="Skip the bank connection and log spending at the moment it happens: scan the receipt or type the amount, pick a category, done. MoneyPot reads a receipt photo with AI and fills in the amount, merchant and category, so it takes a few taps and no bank login.",
         why="Bank syncing is the most common reason people give up on budgeting apps. In our sample of {n} recent 1 and 2 star US App Store reviews of popular money apps, {c} mention bank connection or syncing trouble. A manual or scan-based flow cannot break when a bank changes its login.",
         steps=["Open MoneyPot and tap scan.", "Point the camera at a receipt or price tag.", "Check the amount, merchant and category the AI filled in.", "Confirm. The expense is saved and your budget ring updates."],
         features=["scan", "categories", "privacy"], honest=True),
    dict(slug="budget-app-without-subscription-paywall", theme="subscription_cost", title="Budget app that is useful before you pay: how to find one",
         h1="How to budget without hitting a paywall on day one",
         answer="Pick an app where the core loop, adding expenses, a monthly budget and seeing where money went, works free, and treat Premium as optional. MoneyPot is free to start and Premium is an optional upgrade, so you can judge it with your own data first.",
         why="Price and trials are the top complaint category. Of {n} sampled 1 and 2 star reviews, {c} mention price, subscriptions, free trials or cancellation. Check three things before installing any budgeting app: what is free, what the trial converts into, and how you cancel.",
         steps=["Install the app and add three days of real expenses before deciding anything.", "Set one monthly budget and see whether alerts work on the free tier.", "Open Settings, then Subscriptions on your iPhone to confirm you can cancel in two taps.", "Only upgrade when a specific Premium feature saves you time."],
         features=["budget", "scan", "widgets"], honest=False),
    dict(slug="stop-losing-budget-data", theme="lost_data", title="Budget app lost my data: how to keep your records safe",
         h1="How to stop a budget app from losing your data",
         answer="Use an app that stores your records in your own iCloud account and syncs across your devices, so a reinstall or a new phone does not wipe your history. MoneyPot syncs privately through iCloud and locks with Face ID.",
         why="Of {n} sampled 1 and 2 star reviews of popular money apps, {c} mention lost, deleted or reset data. Data that lives only on a vendor server or only on one device is the common failure.",
         steps=["Turn on iCloud sync in the app and in iOS Settings.", "Add the app to a second device and confirm both show the same history.", "Keep Face ID on so the data stays private too.", "Before any big iOS update, open the app once to let it finish syncing."],
         features=["privacy", "networth", "widgets"], honest=False),
    dict(slug="track-expenses-without-typing", theme="manual_entry", title="Track expenses without typing every purchase",
         h1="How to track expenses without typing every purchase",
         answer="Scan receipts instead of typing them. MoneyPot's AI reads the amount, merchant and category from a receipt or a price tag, so you only confirm. Recurring bills log themselves on schedule.",
         why="Data entry is why spreadsheets and manual trackers get abandoned: {c} of {n} sampled 1 and 2 star reviews mention it. Cutting each entry to one scan and one confirm is the difference between a habit and a chore.",
         steps=["Scan the receipt right after paying, while you still have it.", "Confirm the pre-filled amount and category.", "Set rent, subscriptions and bills as recurring so they never need entering.", "Glance at the home-screen widget instead of opening the app."],
         features=["scan", "categories", "widgets"], honest=True),
    dict(slug="simple-budget-app-not-complicated", theme="complicated", title="A simple budget app that is not complicated",
         h1="How to budget without a complicated app",
         answer="Use one monthly budget and one number for net worth, and ignore envelopes, zero-based rules and dashboards until you need them. MoneyPot is built around a budget ring, smart categories and a net worth number, a few taps a day.",
         why="Complexity drives churn: {c} of {n} sampled 1 and 2 star reviews call apps confusing, clunky or hard to use. A simple setup you actually open beats a perfect one you do not.",
         steps=["Set a single monthly budget for the whole month.", "Let auto-categorize sort expenses.", "Check the progress ring once a day.", "Add savings, gold or crypto once to see net worth."],
         features=["budget", "categories", "networth"], honest=False),
]
# Problem-page quotes are picked per theme by hand: first-match selection with
# substring regexes put a billing review on the lost-data page ("deleted the
# app") and a payroll review on the typing page ("Kennedy Center" ~ "enter").
# The build fails if a pick does not match its theme on word boundaries.
PROBLEM_QUOTE_APP = {"bank_sync": "empower", "subscription_cost": "rocket-money", "lost_data": "expensify", "manual_entry": "copilot", "complicated": "empower"}
QUOTE_OK = {"bank_sync": re.compile(r"\b(bank|sync\w*|connect\w*)\b", re.I), "subscription_cost": re.compile(r"\b(subscri\w*|pay\w*|premium|trial|fee|cancel\w*)\b", re.I), "lost_data": re.compile(r"\b(lost|lose|losing|disappear\w*|wiped|recover\w*)\b", re.I), "manual_entry": re.compile(r"\b(enter\w*|manual\w*|typ\w*)\b", re.I), "complicated": re.compile(r"\b(confus\w*|complicat\w*|clunky|difficult|hard)\b", re.I)}
# Verbatim reviews that read wrong out of context: garbled, or "support is
# helping" which reads as praise inside a 1-star review.
QUOTE_SKIP = ("If your bank into", "support is helping")

def alt_quote(a):
    return next((q for q in a["quotes"].values() if not any(s in q for s in QUOTE_SKIP)), None)
# which app each problem page pulls its stats from (largest relevant sample)
PROBLEM_STAT_APP = {"bank_sync": "pocketguard", "subscription_cost": "rocket-money", "lost_data": "goodbudget", "manual_entry": "expensify", "complicated": "goodbudget"}

COMPETITORS = {
    "rocket-money": dict(kind="Bill and subscription manager with bank linking", good="finding and cancelling recurring subscriptions, and bank-linked spending", differ="MoneyPot is manual and scan based, with no bank linking and no bill negotiation. It adds net worth with gold and crypto."),
    "ynab": dict(kind="Zero-based budgeting method and app", good="a strict give-every-dollar-a-job budgeting method", differ="MoneyPot is lighter: one monthly budget, auto categories and a net worth number, without learning a method."),
    "empower": dict(kind="Investment and net worth dashboard linked to your accounts", good="pulling bank, card and investment accounts into one dashboard", differ="MoneyPot never asks for bank credentials. You enter cash, savings, gold and crypto yourself and get live gold and crypto prices."),
    "monarch": dict(kind="Bank-linked budgeting and net worth app", good="a full bank-linked dashboard shared with a partner", differ="MoneyPot skips bank linking and focuses on fast receipt scanning, widgets and iCloud privacy."),
    "copilot": dict(kind="Bank-linked budgeting app with a polished interface", good="automatic categorization of linked transactions", differ="MoneyPot is for people who prefer scanning and logging to connecting accounts."),
    "goodbudget": dict(kind="Envelope budgeting app", good="the envelope method, shared between two people", differ="MoneyPot replaces envelopes with one monthly budget, AI receipt scan and net worth tracking."),
    "pocketguard": dict(kind="Bank-linked spending limit app", good="an in-my-pocket spendable number from linked accounts", differ="MoneyPot has no bank connection to break, plus AI scan, widgets and a net worth view."),
    "expensify": dict(kind="Business expense reporting and receipt app", good="business expense reports and reimbursement workflows", differ="MoneyPot is for personal money: simple scanning, budgets and net worth, not reimbursement workflows."),
    "everydollar": dict(kind="Zero-based budgeting app", good="a Dave Ramsey style zero-based plan", differ="MoneyPot is a lighter daily habit: scan, categorize, one budget ring, net worth."),
    "monefy": dict(kind="Simple manual expense tracker", good="very fast manual entry with a pie chart", differ="MoneyPot adds AI receipt scanning, net worth with gold and crypto, iCloud sync and widgets."),
}

BEST = [
    dict(slug="best-expense-tracker-apps-iphone", title="Best expense tracker apps for iPhone (2026)", h1="Best expense tracker apps for iPhone in 2026",
         answer="For most people, the best iPhone expense tracker is the one you will open daily. MoneyPot is best for fast receipt scanning and net worth without bank linking, YNAB for strict zero-based budgeting, Monefy for the quickest manual entry, and Rocket Money for subscriptions. Pick by how you want to enter data.",
         order=["moneypot", "monefy", "ynab", "rocket-money", "pocketguard", "goodbudget", "everydollar"]),
    dict(slug="best-net-worth-tracker-apps", title="Best net worth tracker apps with gold and crypto (2026)", h1="Best net worth tracker apps in 2026",
         answer="If you want net worth without linking accounts, MoneyPot lets you add cash, savings, gold and crypto yourself with live gold and crypto prices. If you want everything pulled in automatically from your banks and brokerages, Empower and Monarch do that.",
         order=["moneypot", "empower", "monarch", "copilot"]),
    dict(slug="best-receipt-scanner-expense-apps", title="Best receipt scanner apps for tracking expenses (2026)", h1="Best receipt scanner expense apps in 2026",
         answer="For personal budgets, MoneyPot's AI scan fills in amount, merchant and category from a receipt or price tag and saves after one confirmation. For business reimbursements, Expensify is the established choice.",
         order=["moneypot", "expensify"]),
    dict(slug="best-budget-apps-no-bank-link", title="Best budget apps that do not need your bank login (2026)", h1="Best budget apps that do not need your bank login",
         answer="Apps that work without bank linking are MoneyPot (receipt scan plus a budget ring), Monefy (fast manual entry) and Goodbudget (envelopes, manual). You trade automatic imports for privacy and no connection errors.",
         order=["moneypot", "monefy", "goodbudget"]),
]
BEST_NOTES = {
    "moneypot": "AI receipt scan, one monthly budget with alerts, net worth with gold and crypto, widgets, Face ID and iCloud. No bank linking. Free to start.",
}
for k, v in COMPETITORS.items():
    BEST_NOTES[k] = "%s. Best for %s." % (v["kind"], v["good"])

PERSONAS = [
    dict(slug="students", who="students", need="a tiny budget that survives a semester", pain="irregular income, tight cash and no patience for setup", feat=["budget", "scan", "widgets"], tip="Set the monthly budget to your real allowance plus job income and let the alert at 80 percent warn you before the last week."),
    dict(slug="freelancers", who="freelancers", need="a record of irregular spending and receipts", pain="receipts pile up and income swings month to month", feat=["scan", "categories", "budget"], tip="Scan every business receipt the day you get it and use a custom category per client or tax bucket."),
    dict(slug="travelers", who="travelers", need="expenses in several currencies", pain="spending in foreign cash and cards is hard to total", feat=["scan", "networth", "privacy"], tip="Scan receipts abroad so MoneyPot reads the amount for you, and keep one budget for the whole trip."),
    dict(slug="crypto-holders", who="crypto holders", need="crypto next to everyday money", pain="coin prices live in one app and your budget in another", feat=["networth", "widgets", "budget"], tip="Add your coins once and put the net worth widget on your lock screen for the live total."),
    dict(slug="gold-investors", who="gold investors", need="physical gold valued at live prices", pain="gold in a drawer or vault does not show up in bank apps", feat=["networth", "widgets", "privacy"], tip="Enter your gold holding once and watch gains and losses in your own currency alongside cash and savings."),
    dict(slug="couples", who="couples", need="one shared picture of monthly spending", pain="two people, two habits and no common view", feat=["budget", "privacy", "categories"], tip="Agree on one monthly budget, use iCloud on both iPhones and review the category breakdown together once a month."),
    dict(slug="new-parents", who="new parents", need="logging spending one-handed", pain="no free hands or time for data entry", feat=["scan", "widgets", "budget"], tip="Scan receipts with one hand and let recurring bills like childcare log themselves."),
    dict(slug="nurses", who="nurses", need="a budget that fits shift work", pain="pay and spending follow shifts, not a nine-to-five month", feat=["budget", "widgets", "scan"], tip="Use the lock-screen widget to check spending between shifts and set alerts so overtime pay does not hide overspending."),
]

# ---------------------------------------------------------------- html
def head(title, desc, path, extra=""):
    url = BASE + path
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="theme-color" content="#FAF4EC">
<title>{e(title)} | MoneyPot</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{BASE}/Assets/appicon.png">
<link rel="icon" type="image/png" href="/Assets/appicon.png">
<link rel="stylesheet" href="/css/style.css">
<link rel="stylesheet" href="/css/seo.css">
{extra}</head>
<body>
"""

NAV = """<nav class="navbar"><div class="container navbar-container">
<a href="/" class="navbar-brand" aria-label="MoneyPot home"><img src="/Assets/appicon.png" alt="MoneyPot app icon" class="navbar-logo" width="40" height="40"><span class="navbar-name">MoneyPot</span></a>
<div class="navbar-menu" id="navbarMenu"><a href="/" class="navbar-link">Home</a><a href="/guides/" class="navbar-link">Guides</a><a href="/contact" class="navbar-link">Contact</a>
<a href="%s" class="navbar-cta seo-btn">Download</a></div>
<button class="navbar-toggle" id="navbarToggle" aria-label="Toggle menu" aria-expanded="false" aria-controls="navbarMenu"><span class="navbar-toggle-icon"></span></button></div></nav>
""" % STORE

FOOT = """<footer class="footer"><div class="container"><nav class="footer-links" aria-label="Footer"><a href="/guides/">Guides</a><a href="/privacy">Privacy Policy</a><a href="/terms">Terms of Service</a><a href="/contact">Contact</a></nav>
<p class="footer-copyright">&copy; 2026 MoneyPot. Made with a fox by appskies.</p></div></footer>
<script src="/js/main.js" defer></script>
</body></html>
"""

def cta(line, feat_key):
    name, _, img = FEATURES[feat_key]
    return f"""<section class="seo-cta"><img src="/{img}" alt="MoneyPot fox showing the {e(name)} feature" width="120" height="120" loading="lazy">
<div><p class="seo-cta-line">{e(line)}</p><a class="seo-btn" href="{STORE}">Download MoneyPot free on the App Store</a></div></section>
"""

def feature_list(keys):
    items = "".join(f"<li><strong>{e(FEATURES[k][0])}.</strong> {e(FEATURES[k][1])}</li>" for k in keys)
    return f"<ul>{items}</ul>"

def faq_ld(pairs):
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}, ensure_ascii=False) + "</script>\n"

def article_ld(title, path):
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": title, "dateModified": LASTMOD, "author": {"@type": "Organization", "name": "MoneyPot"}, "mainEntityOfPage": BASE + path}, ensure_ascii=False) + "</script>\n"

def page(path, title, desc, h1, answer, body, ld=""):
    # answer paragraph is the first paragraph after h1 (answer in first 100 words)
    return (head(title, desc, path, ld) + NAV + f'<main id="main" class="container seo-main"><article>\n<h1>{e(h1)}</h1>\n<p class="seo-answer">{e(answer)}</p>\n{body}</article></main>\n' + FOOT)

def method_note():
    return f'<p class="seo-note">Data note: review counts come from {SAMPLE} recent 1 and 2 star US App Store reviews of 25 popular money apps collected on {LASTMOD}. Counts are keyword matches, not a survey. Product details of other apps can change, check their App Store page.</p>'

def related(links):
    return "<h2>More guides</h2><ul class=\"seo-links\">" + "".join(f'<li><a href="{u}">{e(t)}</a></li>' for u, t in links) + "</ul>"

# ---------------------------------------------------------------- builders
def build_problem(p):
    a, n, c = stat(PROBLEM_STAT_APP[p["theme"]], p["theme"])
    tot_c = DATA["overall"]["theme_counts"][p["theme"]]
    why = p["why"].format(n=SAMPLE, c=tot_c)
    path = f"/problems/{p['slug']}"
    steps = "".join(f"<li>{e(s)}</li>" for s in p["steps"])
    src = PROBLEM_QUOTE_APP[p["theme"]]
    text = APPS[src]["quotes"][p["theme"]]
    if not QUOTE_OK[p["theme"]].search(text) or any(s in text for s in QUOTE_SKIP):
        raise SystemExit(f"quote for {p['slug']} is off-topic or unclear: {text}")
    q = (APPS[src]["name"], text)
    quote = f'<blockquote>"{e(q[1])}"<cite>1 or 2 star App Store review of {e(q[0])}</cite></blockquote>' if q else ""
    honest = f"<p><strong>Trade-off, stated plainly.</strong> {e(HONEST)}</p>" if p["honest"] else ""
    body = f"""<h2>Why this keeps happening</h2><p>{e(why)}</p>{quote}
<h2>How to do it in MoneyPot</h2><ol>{steps}</ol>
{cta("MoneyPot was built so this takes a few taps a day.", p["features"][0])}
<h2>Features that help</h2>{feature_list(p["features"])}{honest}
<p>{e(PRICING)}</p>{method_note()}
{related(LINKS_FOR(path))}"""
    faq = [(p["h1"], p["answer"])]
    return path, page(path, p["title"], p["answer"][:155].rsplit(" ", 1)[0] + ".", p["h1"], p["answer"], body, article_ld(p["title"], path) + faq_ld(faq))

def build_alt(slug, c):
    a = APPS[slug]; n = a["low_star_sample"]
    top = sorted([(k, v) for k, v in a["theme_counts"].items() if k in THEME_LABEL], key=lambda x: -x[1])[:3]
    top_txt = ", ".join(f"{THEME_LABEL[k]} ({v} of {n})" for k, v in top)
    name = a["name"]
    path = f"/alternatives/{slug}-alternative"
    answer = f"The best {name} alternative depends on why you are leaving. If it is bank connections, subscriptions or complexity, MoneyPot is a lighter option: scan receipts, one monthly budget, net worth with gold and crypto, no bank login. If you rely on {c['good']}, stay with {name}."
    body = f"""<h2>Why people look for a {e(name)} alternative</h2>
<p>We read {n} recent 1 and 2 star US App Store reviews of {e(name)}. The most frequent topics, by keyword match, were: {e(top_txt)}.</p>
{"<blockquote>" + chr(34) + e(alt_quote(a)) + chr(34) + "<cite>1 or 2 star App Store review of " + e(name) + "</cite></blockquote>" if alt_quote(a) else ""}
<h2>{e(name)} vs MoneyPot</h2>
<table class="seo-table"><thead><tr><th></th><th>{e(name)}</th><th>MoneyPot</th></tr></thead><tbody>
<tr><td>What it is</td><td>{e(c['kind'])}</td><td>Friendly money manager and net worth tracker for iPhone</td></tr>
<tr><td>Best for</td><td>{e(c['good'])}</td><td>Fast receipt scanning, simple budget, net worth with gold and crypto</td></tr>
<tr><td>Bank linking</td><td>Check their App Store page</td><td>No. Scan or type, nothing to disconnect</td></tr>
<tr><td>Privacy</td><td>See their policy</td><td>Face ID, private iCloud sync, no third-party analytics</td></tr>
<tr><td>Price</td><td>See their App Store page</td><td>Free to start, Premium optional</td></tr></tbody></table>
<p>{e(c['differ'])}</p>
{cta("Try MoneyPot with your own data before you commit to anything.", "scan")}
<h2>Stay with {e(name)} if</h2><p>You rely on {e(c['good'])}. {e(HONEST)}</p>
{method_note()}{related(LINKS_FOR(path))}"""
    faq = [(f"What is the best {name} alternative?", answer)]
    return path, page(path, f"Best {name} alternative in 2026", f"Leaving {name}? How MoneyPot compares, who should switch and who should stay.", f"Best {name} alternative in 2026", answer, body, article_ld(f"Best {name} alternative", path) + faq_ld(faq))

def build_vs(slug, c):
    name = APPS[slug]["name"]
    path = f"/alternatives/moneypot-vs-{slug}"
    answer = f"Choose {name} if you need {c['good']}. Choose MoneyPot if you want to scan receipts, keep one simple monthly budget and see net worth with gold and crypto without linking a bank. {PRICING}"
    body = f"""<h2>Side by side</h2>
<table class="seo-table"><thead><tr><th></th><th>MoneyPot</th><th>{e(name)}</th></tr></thead><tbody>
<tr><td>Entering expenses</td><td>AI scan of receipts and price tags, or type</td><td>{e(c['kind'])}</td></tr>
<tr><td>Net worth</td><td>Cash, savings, gold, crypto with live prices</td><td>Check their App Store page</td></tr>
<tr><td>Budget</td><td>One monthly budget, alerts you set</td><td>{e(c['good'])}</td></tr>
<tr><td>Widgets</td><td>Home and lock screen</td><td>Check their App Store page</td></tr>
<tr><td>Privacy</td><td>Face ID, iCloud, no third-party analytics</td><td>See their policy</td></tr></tbody></table>
<h2>Where MoneyPot is different</h2><p>{e(c['differ'])}</p>
{cta("See which fits in five minutes. MoneyPot is free to start.", "networth")}
<h2>Honest limits</h2><p>{e(HONEST)}</p>{method_note()}{related(LINKS_FOR(path))}"""
    return path, page(path, f"MoneyPot vs {name} (2026)", f"MoneyPot vs {name}: who each app is for, side by side.", f"MoneyPot vs {name}", answer, body, article_ld(f"MoneyPot vs {name}", path) + faq_ld([(f"MoneyPot vs {name}, which is better?", answer)]))

def build_best(b):
    path = f"/best/{b['slug']}"
    rows = ""
    for i, k in enumerate(b["order"], 1):
        nm = "MoneyPot" if k == "moneypot" else APPS[k]["name"]
        rows += f"<li><h3>{i}. {e(nm)}</h3><p>{e(BEST_NOTES[k])}</p></li>"
    body = f"""<p>Ranking is by fit for the question in the title, not by popularity. We list the competition honestly, MoneyPot is first only where its approach matches the question, and we say where another app is the better pick.</p>
<ol class="seo-rank">{rows}</ol>
{cta("MoneyPot is free to start. Scan one receipt and judge for yourself.", "scan")}
<p>{e(HONEST)}</p>{method_note()}{related(LINKS_FOR(path))}"""
    return path, page(path, b["title"], b["answer"][:155].rsplit(" ", 1)[0] + ".", b["h1"], b["answer"], body, article_ld(b["title"], path) + faq_ld([(b["h1"], b["answer"])]))

def build_persona(p):
    path = f"/for/money-app-for-{p['slug']}"
    answer = f"{p['who'].capitalize()} need {p['need']}, and the common pain is {p['pain']}. MoneyPot fits with AI receipt scanning, one monthly budget with alerts and widgets for a quick glance. {PRICING}"
    body = f"""<h2>What works for {e(p['who'])}</h2><p>{e(p['tip'])}</p>
{cta(f"MoneyPot for {p['who']}: a few taps a day, no spreadsheets.", p["feat"][0])}
<h2>Features that matter here</h2>{feature_list(p["feat"])}
<p>{e(HONEST)}</p>{related(LINKS_FOR(path))}"""
    return path, page(path, f"Best money app for {p['who']}", f"A simple budget and net worth app for {p['who']}: scan receipts, one budget, widgets.", f"A money app for {p['who']}", answer, body, article_ld(f"Money app for {p['who']}", path) + faq_ld([(f"What is the best money app for {p['who']}?", answer)]))

def build_hub(pages):
    path = "/guides/"
    groups = {}
    for p, t in pages: groups.setdefault(p.split("/")[1], []).append((p, t))
    names = {"problems": "Problems and how to fix them", "alternatives": "Alternatives and comparisons", "best": "Best-of lists", "for": "MoneyPot for you"}
    body = ""
    for g in ("problems", "alternatives", "best", "for"):
        body += f"<h2>{names[g]}</h2><ul class=\"seo-links\">" + "".join(f'<li><a href="{u}">{e(t)}</a></li>' for u, t in groups.get(g, [])) + "</ul>"
    answer = "Plain-language guides on tracking expenses, budgeting and net worth, and how MoneyPot compares with other iPhone money apps."
    return path, page(path, "MoneyPot guides: budgeting, expenses and net worth", answer, "MoneyPot guides", answer, body)

LINKS = {}
def LINKS_FOR(path):
    return [x for x in LINKS.get("all", []) if x[0] != path][:6]

CSS = """/* SEO page extras, layered on style.css */
.seo-main{max-width:760px;padding:32px 20px 64px}
.seo-main h1{font-size:clamp(1.9rem,4vw,2.6rem);line-height:1.15;margin:0 0 16px}
.seo-main h2{margin:36px 0 12px}
.seo-answer{font-size:1.15rem;background:var(--fox-soft);border-radius:16px;padding:18px 20px;margin:0 0 24px}
.seo-note{font-size:.85rem;color:var(--ink-soft);margin-top:32px}
.seo-table{width:100%;border-collapse:collapse;margin:16px 0}
.seo-table th,.seo-table td{border:1px solid var(--line);padding:10px 12px;text-align:left;vertical-align:top;overflow-wrap:break-word}
.seo-table th{background:var(--surface-warm)}
.seo-cta{display:flex;gap:20px;align-items:center;background:var(--sage-soft);border-radius:20px;padding:20px;margin:32px 0}
.seo-cta img{flex:none;height:auto}
.seo-cta-line{margin:0 0 12px;font-weight:600}
.seo-btn{display:inline-block;background:var(--fox);color:#fff;padding:12px 20px;border-radius:999px;text-decoration:none;font-weight:600}
.seo-btn:hover{background:var(--fox-deep)}
blockquote{border-left:4px solid var(--fox);margin:16px 0;padding:4px 16px;color:var(--ink-soft)}
blockquote cite{display:block;font-size:.85rem;margin-top:6px}
.seo-main{overflow-wrap:anywhere}\n.seo-main ul,.seo-main ol{padding-left:22px;list-style:revert}\n.seo-links{padding-left:20px}
.seo-main article a:not(.seo-btn){color:var(--fox-deep);text-decoration:underline;text-underline-offset:3px}
.seo-main .seo-rank{padding-left:0;list-style:none}
.seo-rank li{border:1px solid var(--line);border-radius:16px;padding:4px 20px;margin:12px 0;background:var(--surface)}
@media(max-width:520px){.seo-cta{flex-direction:column;text-align:center}}
"""

def main():
    out = []
    for p in PROBLEMS: out.append((build_problem, p))
    pages = {}
    # first pass for link list needs titles; build with empty links, then rebuild
    def run():
        res = {}
        for p in PROBLEMS:
            k, h = build_problem(p); res[k] = (h, p["title"])
        for slug, c in COMPETITORS.items():
            k, h = build_alt(slug, c); res[k] = (h, f"Best {APPS[slug]['name']} alternative")
            k, h = build_vs(slug, c); res[k] = (h, f"MoneyPot vs {APPS[slug]['name']}")
        for b in BEST:
            k, h = build_best(b); res[k] = (h, b["title"])
        for p in PERSONAS:
            k, h = build_persona(p); res[k] = (h, f"Money app for {p['who']}")
        return res
    LINKS["all"] = []
    first = run()
    # curated related links: spread across groups
    order = sorted(first, key=lambda k: (k.split("/")[1] != "problems", k))
    LINKS["all"] = [(k, first[k][1]) for k in order]
    final = run()
    hub_path, hub_html = build_hub([(k, final[k][1]) for k in final])
    final[hub_path] = (hub_html, "MoneyPot guides")
    for path, (h, _t) in final.items():
        f = ROOT / (path.strip("/") + ("/index.html" if path.endswith("/") else ".html"))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(h)
    (ROOT / "css/seo.css").write_text(CSS)
    urls = [BASE + "/", BASE + "/contact", BASE + "/privacy", BASE + "/terms"] + [BASE + k for k in sorted(final)]
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{u}</loc><lastmod>{LASTMOD}</lastmod></url>\n" for u in urls) + "</urlset>\n"
    (ROOT / "sitemap.xml").write_text(sm)
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    print(f"generated {len(final)} pages")

if __name__ == "__main__":
    main()
