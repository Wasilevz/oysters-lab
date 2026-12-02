"""Read-only smoke/regression tests for oysters-lab.com.

    python -I tests/smoke.py --base https://www.oysters-lab.com
    python -I tests/smoke.py --local          # serves the repo with cleanUrls on 127.0.0.1

Never logs in, never sends anything but GET. Exit code 0 = all checks passed.
"""
import argparse, json, os, re, sys, threading, traceback, urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
MOBILE, DESKTOP = {"width": 390, "height": 844}, {"width": 1366, "height": 900}
# Vercel Web Analytics script: 404 locally and until it is enabled in the Vercel dashboard; reported, not failed
KNOWN_ISSUES = ["/_vercel/insights/"]
SITE = "https://www.oysters-lab.com"
ACTION_BAR = ["tel:+37376870870", "https://wa.me/37376870870?text=", "https://t.me/+37376870870",
              "viber://chat?number=%2B37376870870", "/about#delivery"]
RESULTS, KNOWN = [], set()


def check(name):
    def deco(fn):
        try:
            fn()
            RESULTS.append((name, True, ""))
            print(f"PASS  {name}", flush=True)
        except Exception as e:  # noqa: BLE001 - report every failure and keep going
            msg = str(e) or traceback.format_exc(limit=1).strip()
            RESULTS.append((name, False, msg))
            print(f"FAIL  {name}: {msg}", flush=True)
        return fn
    return deco


VERCEL_JWT = None  # set by --share for SSO-protected Vercel previews


def get(url, headers=None):
    h = {"User-Agent": "oysters-lab-smoke", **(headers or {})}
    if VERCEL_JWT and urlparse(url).hostname.endswith(".vercel.app"):
        h["Cookie"] = f"_vercel_jwt={VERCEL_JWT}"
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers.get("content-type", ""), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("content-type", ""), ""


class CleanUrls(SimpleHTTPRequestHandler):
    """Minimal stand-in for Vercel cleanUrls: /about -> about.html."""
    def translate_path(self, path):
        p = super().translate_path(path)
        return p + ".html" if not os.path.exists(p) and os.path.exists(p + ".html") else p

    def log_message(self, *a):
        pass


def serve_local(root):
    handler = lambda *a, **k: CleanUrls(*a, directory=root, **k)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console defaults to cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="site origin, e.g. https://www.oysters-lab.com")
    ap.add_argument("--local", action="store_true", help="serve this repo locally with cleanUrls")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--share", help="Vercel _vercel_share token for a protected preview")
    args = ap.parse_args()
    base = serve_local(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if args.local else (args.base or "").rstrip("/")
    if not base:
        ap.error("--base or --local is required")
    origin = urlparse(base).netloc
    is_local = urlparse(base).hostname in ("127.0.0.1", "localhost")
    print(f"Base: {base}\n")
    if args.share:  # SSO-protected Vercel preview: trade the share token for the _vercel_jwt cookie
        global VERCEL_JWT
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k): return None
        try:
            urllib.request.build_opener(NoRedirect).open(f"{base}/?_vercel_share={args.share}", timeout=30)
        except urllib.error.HTTPError as e:
            m = re.search(r"_vercel_jwt=([^;]+)", e.headers.get("set-cookie", "") or "")
            VERCEL_JWT = m and m.group(1)
        assert VERCEL_JWT, "could not get _vercel_jwt from the share link"

    # Supabase data, fetched exactly like the page does (URL + anon key from page source).
    _, _, index_html = get(base + "/")
    sb_url = re.search(r"SUPABASE_URL\s*=\s*'([^']+)'", index_html).group(1)
    sb_key = re.search(r"SUPABASE_ANON_KEY\s*=\s*'([^']+)'", index_html).group(1)
    def sb(path):
        status, _, body = get(f"{sb_url}/rest/v1/{path}", {"apikey": sb_key, "Authorization": f"Bearer {sb_key}"})
        assert status == 200, f"supabase {path}: HTTP {status}"
        return json.loads(body)
    oysters = sb("oysters?select=*")
    cats = sb("food_categories?select=*&order=sort_order.asc")
    items = sb("food_items?select=*&order=sort_order.asc")
    cat_ids = {c["id"] for c in cats}
    visible = [i for i in items if i.get("hidden") is not True and i.get("category_id") in cat_ids]
    cat_ru = [c["label"]["ru"] if isinstance(c["label"], dict) else c["label"] for c in cats]
    print(f"Supabase: {len(cats)} categories {cat_ru}, {len(visible)} visible dishes, {len(oysters)} oysters\n")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, headless=not args.headed)

        def new_page(viewport=MOBILE):
            ctx = browser.new_context(viewport=viewport, locale="ru-RU")  # ru locale -> site defaults to RU
            if VERCEL_JWT:
                ctx.add_cookies([{"name": "_vercel_jwt", "value": VERCEL_JWT, "domain": origin, "path": "/"}])
            page = ctx.new_page()
            page.set_default_timeout(20000)
            return page

        def open_menu(page):
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_selector("#food-cards-container .dish-card")
            return page

        # 1. Pages
        @check("1. pages /, /about, /robots.txt, /sitemap.xml return 200")
        def _():
            bad = {p: s for p in ["/", "/about", "/robots.txt", "/sitemap.xml"] if (s := get(base + p)[0]) != 200}
            assert not bad, bad

        @check("1. /admin returns 200 and shows a login form (not submitted)")
        def _():
            assert get(base + "/admin")[0] == 200
            page = new_page()
            page.route("**/api/**", lambda r: r.abort())  # belt and braces: admin must not talk to the API
            page.goto(base + "/admin")
            assert page.locator("#passwordInput[type=password]").is_visible(), "no password field"
            page.context.close()

        # 2. Menu at both viewports
        for label, vp in (("mobile 390x844", MOBILE), ("desktop 1366x900", DESKTOP)):
            @check(f"2. menu renders all categories and visible dishes ({label})")
            def _(vp=vp):
                page = open_menu(new_page(vp))
                titles = page.locator("#food-cards-container .section-title").all_inner_texts()
                assert [t.strip() for t in titles] == cat_ru, f"categories {titles} != {cat_ru}"
                dishes = page.locator("#food-cards-container .dish-card")
                assert dishes.count() == len(visible), f"{dishes.count()} dishes rendered, supabase has {len(visible)} visible"
                rows = page.eval_on_selector_all(".dish-card", "els => els.map(e => [e.querySelector('.dish-name')?.textContent.trim(), e.querySelector('.dish-price')?.textContent.trim()])")
                bad = [r for r in rows if not r[0] or not re.search(r"\d.*MDL$", r[1] or "")]
                assert not bad, f"dishes without name/price: {bad[:5]}"
                page.context.close()

        # 3. Oysters tab
        @check(f"3. oysters tab: {len(oysters)} oysters with name, price, origin; carousel next/prev")
        def _():
            page = open_menu(new_page())
            page.click('.nav-btn[data-section="oysters"]')
            assert page.locator("#tabs .tab").count() == len(oysters)
            cards = page.eval_on_selector_all("#cards-container .card", """els => els.map(e => ({
                name: e.querySelector('.oyster-name')?.textContent.trim(),
                price: e.querySelector('.price-tag')?.textContent.replace(/\\s+/g, ' ').trim(),
                origin: e.querySelector('.origin-place')?.textContent.trim()}))""")
            assert len(cards) == len(oysters)
            bad = [c for c in cards if not c["name"] or not re.search(r"\d.*MDL", c["price"] or "") or not c["origin"]]
            assert not bad, f"incomplete oyster cards: {bad}"
            active = lambda: page.locator("#cards-container .card.active").get_attribute("id")
            first = active()
            page.click("#cards-container .card.active .pager-btn.next")
            second = active()
            assert second != first, "next did not change oyster"
            page.click("#cards-container .card.active .pager-btn.prev")
            assert active() == first, "prev did not return to the first oyster"
            page.context.close()

        # 4. Language switch
        for path, probe in (("/", '[data-t="visit_title"]'), ("/about", "h1")):
            @check(f"4. language RU->RO->EN->RU changes UI text on {path}")
            def _(path=path, probe=probe):
                page = new_page()
                page.goto(base + path, wait_until="networkidle")
                state = lambda: (page.evaluate("document.documentElement.lang"), page.locator(probe).first.inner_text())
                seen = [state()]
                assert seen[0][0] == "ru", f"initial lang {seen[0][0]}"
                for lang in ("ro", "en", "ru"):
                    page.click(f'.lang-btn[data-lang="{lang}"]')
                    seen.append(state())
                    assert seen[-1][0] == lang, f"html lang {seen[-1][0]} after clicking {lang}"
                texts = [s[1] for s in seen[:3]]
                assert len(set(texts)) == 3, f"text did not change per language: {texts}"
                assert seen[3] == seen[0], f"back to RU gave {seen[3]} instead of {seen[0]}"
                page.context.close()

        # 5. Links
        @check("5. links: tel:+37376870870, Instagram, /about, delivery anchor")
        def _():
            page = open_menu(new_page())
            assert page.locator('a[href="tel:+37376870870"]').count() > 0, "no tel link"
            assert page.locator('a[href*="instagram.com/"]').count() > 0, "no instagram link"
            page.locator('a.visit-row[href="/about#delivery"]').click()
            page.wait_for_url("**/about#delivery")
            assert page.locator("#delivery").is_visible(), "#delivery section missing on /about"
            expect(page.locator("#delivery")).to_be_in_viewport()
            page.goto(base + "/")
            page.locator('.nav-btn[href="/about"]').click()
            page.wait_for_url("**/about")
            assert page.locator("h1").is_visible()
            page.context.close()

        # 6. Console errors and failed same-origin requests
        api_calls = set()
        for path in ("/", "/about"):
            @check(f"6. no JS/console errors and no failed same-origin requests on {path}")
            def _(path=path):
                page, problems = new_page(), []
                known = lambda url: any(k in url for k in KNOWN_ISSUES) and not KNOWN.add(f"{url} failed (known issue)")
                def on_console(m):
                    url = (m.location or {}).get("url", "")
                    if m.type == "error" and "fonts.g" not in url + m.text and not known(url) and not known(m.text):
                        problems.append(f"console: {m.text} @ {url}")
                def on_response(r):
                    if urlparse(r.url).netloc == origin:
                        if "/api/" in r.url:
                            api_calls.add(r.url)
                        if r.status >= 400 and not known(r.url):
                            problems.append(f"HTTP {r.status} {r.url}")
                def on_failed(r):
                    # ERR_ABORTED = request cancelled by the browser itself (lazy image superseded, etc.)
                    if urlparse(r.url).netloc == origin and "ERR_ABORTED" not in (r.failure or "") and not known(r.url):
                        problems.append(f"failed {r.url}: {r.failure}")
                page.on("console", on_console)
                page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))
                page.on("response", on_response)
                page.on("requestfailed", on_failed)
                page.goto(base + path, wait_until="networkidle")
                page.evaluate("async () => { for (let y = 0; y < document.body.scrollHeight; y += 400) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } }")
                page.wait_for_load_state("networkidle")
                assert not problems, "; ".join(problems)
                page.context.close()

        # 7. Horizontal scroll at 390px
        for path in ("/", "/about"):
            @check(f"7. no horizontal scroll at 390px on {path}")
            def _(path=path):
                page = new_page()
                page.goto(base + path, wait_until="networkidle")
                sw, cw = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                assert sw <= cw, f"scrollWidth {sw} > clientWidth {cw}"
                page.context.close()

        # 8. Images on /
        @check("8. images on / load" + ("" if is_local else " via /_vercel/image"))
        def _():
            page = open_menu(new_page())
            page.evaluate("document.querySelectorAll('img[loading=lazy]').forEach(i => i.loading = 'eager')")
            # evaluate, not wait_for_function: the site's CSP forbids the eval that polling needs
            page.evaluate("() => Promise.all([...document.images].map(i => i.complete || new Promise(r => { i.onload = i.onerror = r; })))")
            imgs = page.eval_on_selector_all("main img", "els => els.map(i => [i.currentSrc || i.src, i.naturalWidth])")
            assert imgs, "no images on the page"
            broken = [s for s, w in imgs if w == 0]
            assert not broken, f"{len(broken)}/{len(imgs)} broken: {broken[:3]}"
            if not is_local:
                direct = [s for s, _ in imgs if "/_vercel/image" not in s]
                assert not direct, f"{len(direct)}/{len(imgs)} not served by /_vercel/image (optimizer fallback?): {direct[:3]}"
            page.context.close()

        # 9. Same-origin API GET endpoints seen in check 6
        @check(f"9. public API endpoints called by pages respond 200 JSON ({len(api_calls)} found)")
        def _():
            bad = []
            for url in sorted(api_calls):
                status, ctype, _ = get(url)
                if status != 200 or "json" not in ctype:
                    bad.append(f"{url}: {status} {ctype}")
            assert not bad, bad

        # 11. SEO head
        for path in ("/", "/about"):
            @check(f"11. canonical {SITE}{path} and og:image resolving 200 on {path}")
            def _(path=path):
                _, _, html = get(base + path)
                canon = re.search(r'<link rel="canonical" href="([^"]+)"', html)
                assert canon and canon.group(1) == SITE + path, f"canonical {canon and canon.group(1)}"
                og = re.search(r'<meta property="og:image" content="([^"]+)"', html)
                assert og and og.group(1).startswith(SITE + "/"), f"og:image {og and og.group(1)}"
                # Absolute prod URL: check the same path on the tested base (prod may not have it yet).
                assert get(base + urlparse(og.group(1)).path)[0] == 200, f"{og.group(1)} not served by {base}"

        @check("11. JSON-LD Restaurant and an H1 on /")
        def _():
            page = new_page()
            page.goto(base + "/", wait_until="networkidle")
            ld = page.eval_on_selector_all('script[type="application/ld+json"]', "els => els.map(e => JSON.parse(e.textContent))")
            rest = [o for o in ld if o.get("@type") == "Restaurant"]
            assert rest, f"no Restaurant JSON-LD: {ld}"
            assert rest[0].get("url") == SITE + "/" and rest[0].get("geo"), rest[0]
            h1 = page.locator("h1")
            assert h1.count() == 1 and h1.first.is_visible() and h1.first.inner_text().strip(), f"{h1.count()} h1"
            page.context.close()

        @check("11. /favicon.ico returns 200")
        def _():
            assert (s := get(base + "/favicon.ico")[0]) == 200, f"HTTP {s}"

        # 12. Mobile action bar
        for path in ("/", "/about"):
            @check(f"12. action bar on {path}: visible at 390px with 5 links, hidden at 1366px, not covering the footer")
            def _(path=path):
                page = new_page()
                page.goto(base + path, wait_until="networkidle")
                bar = page.locator(".action-bar")
                assert bar.is_visible(), "action bar hidden at 390px"
                hrefs = bar.locator("a").evaluate_all("els => els.map(a => a.getAttribute('href'))")
                assert len(hrefs) == 5, hrefs
                for want, got in zip(ACTION_BAR, hrefs):
                    ok = got.startswith(want) and len(got) > len(want) if want.endswith("text=") else got == want
                    assert ok, f"{got!r} != {want!r}"
                small = bar.locator("a").evaluate_all("els => els.filter(a => a.offsetHeight < 44 || a.offsetWidth < 44 || !a.getAttribute('aria-label')).length")
                assert not small, f"{small} links under 44px or without aria-label"
                page.evaluate("async () => { document.documentElement.style.scrollBehavior = 'auto'; for (let y = 0; y < document.body.scrollHeight; y += 400) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } scrollTo(0, document.body.scrollHeight); }")
                page.wait_for_timeout(500)
                last_bottom, bar_top = page.evaluate("""() => {
                    const els = [...document.querySelector('footer').querySelectorAll('*')].filter(e => e.offsetHeight);
                    return [Math.max(...els.map(e => e.getBoundingClientRect().bottom)), document.querySelector('.action-bar').getBoundingClientRect().top];
                }""")
                assert last_bottom <= bar_top + 0.5, f"footer content bottom {last_bottom} > bar top {bar_top}"
                page.context.close()
                page = new_page(DESKTOP)
                page.goto(base + path, wait_until="networkidle")
                assert not page.locator(".action-bar").is_visible(), "action bar visible at 1366px"
                page.context.close()

        # 10. SEO facts + throttled mobile timings (recorded, never fail)
        baseline = {}
        for path in ("/", "/about"):
            page = new_page()
            page.goto(base + path, wait_until="networkidle")
            baseline[path] = page.evaluate("""() => {
                const m = s => document.querySelector(s);
                const types = [];
                document.querySelectorAll('script[type="application/ld+json"]').forEach(s => {
                    try { [].concat(JSON.parse(s.textContent)).forEach(o => types.push(...[].concat(o['@type'] || []), ...[].concat(o['@graph'] || []).map(g => g['@type']))); }
                    catch { types.push('INVALID_JSON'); }
                });
                return {
                    title: document.title,
                    description: m('meta[name=description]')?.content ?? null,
                    canonical: m('link[rel=canonical]')?.href ?? null,
                    h1: m('h1')?.textContent.trim() ?? null,
                    hreflang_count: document.querySelectorAll('link[rel=alternate][hreflang]').length,
                    jsonld_types: types,
                    og_image: !!m('meta[property="og:image"]')?.content,
                    html_lang: document.documentElement.lang,
                };
            }""")
            page.context.close()
            page = new_page()
            page.add_init_script("""
                window.__perf = {cls: 0};
                new PerformanceObserver(l => l.getEntries().forEach(e => { if (e.name === 'first-contentful-paint') __perf.fcp = e.startTime; })).observe({type: 'paint', buffered: true});
                new PerformanceObserver(l => l.getEntries().forEach(e => { __perf.lcp = e.startTime; })).observe({type: 'largest-contentful-paint', buffered: true});
                new PerformanceObserver(l => l.getEntries().forEach(e => { if (!e.hadRecentInput) __perf.cls += e.value; })).observe({type: 'layout-shift', buffered: true});
            """)
            cdp = page.context.new_cdp_session(page)
            cdp.send("Network.enable")
            cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150,
                     "downloadThroughput": 1.6 * 1024 * 1024 / 8, "uploadThroughput": 750 * 1024 / 8})
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            page.goto(base + path, wait_until="load", timeout=90000)
            page.wait_for_timeout(3000)
            perf = page.evaluate("__perf")
            baseline[path]["mobile_throttled_ms"] = {k: round(perf[k], 3 if k == "cls" else None) if k in perf else None for k in ("fcp", "lcp", "cls")}
            page.context.close()
        browser.close()

    print("\nSEO / perf baseline (recorded, not asserted):")
    print(json.dumps(baseline, ensure_ascii=False, indent=2))
    if KNOWN:
        print("\nKnown issues (not failed):\n  " + "\n  ".join(sorted(KNOWN)))
    failed = [r for r in RESULTS if not r[1]]
    print(f"\nSUMMARY: {len(RESULTS) - len(failed)}/{len(RESULTS)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
