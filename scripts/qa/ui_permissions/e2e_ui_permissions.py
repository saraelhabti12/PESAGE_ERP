"""End-to-end UI permission / notification / branding checks with Chromium (Playwright).

usage:  python e2e_ui_permissions.py <label> <screenshot_dir>
env:    QA_FRONTEND_URL (default http://127.0.0.1:5173), QA_API_URL (default http://localhost:8001)
Requires the application running on a TEST database seeded with seed_qa_accounts.py.
"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

LABEL, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
BASE = os.environ.get("QA_FRONTEND_URL", "http://127.0.0.1:5173")
API = os.environ.get("QA_API_URL", "http://localhost:8001")
ACCOUNTS = {
    "admin": ("admin@example.com", "CHANGE_THIS_PASSWORD"),
    "comptable": ("comptable@pesage2000.ma", "Password123!"),
    "limited": ("limited@pesage2000.ma", "Password123!"),
    "noperm": ("noperm@pesage2000.ma", "Password123!"),
}
results = {"label": LABEL}


def new_page(browser, theme="light", viewport=(1440, 900)):
    ctx = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]})
    ctx.add_init_script(f"try {{ if (!localStorage.getItem('pesage_theme_set')) {{ localStorage.setItem('pesage_theme','{theme}'); localStorage.setItem('pesage_theme_set','1'); }} }} catch(e) {{}}")
    page = ctx.new_page()
    page.api_calls = []
    page.on("request", lambda r: page.api_calls.append("/api/v1/" + r.url.split("/api/v1/", 1)[1]) if "/api/v1/" in r.url else None)
    page.console_errors = []
    page.on("console", lambda m: page.console_errors.append(m.text) if m.type == "error" else None)
    return ctx, page


def login(page, who):
    email, pwd = ACCOUNTS[who]
    page.goto(f"{BASE}/login")
    page.fill("input[type=email]", email)
    page.fill("input[type=password]", pwd)
    page.click("button[type=submit]")
    page.wait_for_url(re.compile(r".*/dashboard"), timeout=15000)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)


def sidebar_links(page):
    return [t.strip() for t in page.locator("aside a, aside button").all_inner_texts() if t.strip()]


with sync_playwright() as p:
    browser = p.chromium.launch()

    # ---------------- per-account dashboard / navigation / URL access ----------------
    for who in ACCOUNTS:
        r = {}
        ctx, page = new_page(browser)
        login(page, who)
        page.wait_for_timeout(800)
        r["welcome"] = page.locator("h2").first.inner_text()
        r["welcome_sub"] = page.locator("h2").first.locator("xpath=../..").locator("p").first.inner_text()
        r["sidebar"] = sidebar_links(page)
        r["dashboard_sections"] = [t.strip() for t in page.locator("main h3").all_inner_texts()]
        r["dashboard_api_calls"] = sorted({c.split("?")[0] for c in page.api_calls})
        stats_resp = page.evaluate("""async (API) => { const t = localStorage.getItem('access_token');
            const r = await fetch(API + '/api/v1/dashboard/stats', {headers: {Authorization: 'Bearer ' + t}});
            const j = await r.json(); return Object.fromEntries(Object.entries(j).map(([k, v]) => [k, Array.isArray(v) ? v.length : (v === null ? null : 'data')])); }""", API)
        r["stats_api_sections"] = stats_resp
        page.screenshot(path=f"{OUT}/{who}_dashboard_light.png", full_page=True)
        # Direct URL access to admin pages
        url_checks = {}
        for path in ["/users", "/parametres", "/stock", "/planning", "/products", "/ventes"]:
            page.api_calls.clear()
            page.goto(f"{BASE}{path}")
            page.wait_for_load_state("networkidle"); page.wait_for_timeout(400)
            denied = page.locator("text=Accès non autorisé").count() > 0
            url_checks[path] = {"denied": denied, "api": sorted({c.split("?")[0] for c in page.api_calls if "notifications" not in c and "auth/me" not in c})}
        r["url_checks"] = url_checks
        if who == "limited":
            page.goto(f"{BASE}/planning"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(600)
            page.screenshot(path=f"{OUT}/{who}_planning.png", full_page=False)
            r["planning_title"] = page.locator("main h1").first.inner_text() if page.locator("main h1").count() else None
            ev = page.evaluate("""async (API) => { const t = localStorage.getItem('access_token');
                const r = await fetch(API + '/api/v1/planning/events', {headers: {Authorization: 'Bearer ' + t}});
                return r.status === 200 ? (await r.json()).map(e => e.title) : r.status; }""", API)
            r["planning_events_api"] = ev
            r["planning_has_new_event_button"] = page.locator("text=Nouvel Événement").count() > 0
        r["console_errors"] = page.console_errors[:10]
        results[who] = r
        ctx.close()

    # ---------------- notifications (admin) ----------------
    n = {}
    ctx, page = new_page(browser)
    login(page, "admin")
    bell = page.locator("header button[title^='Notifications']").first
    badge = bell.locator("span").last
    def badge_text():
        return badge.inner_text().strip() if bell.locator("span").count() else "(none)"
    n["badge_initial"] = badge_text()
    n["badge_animation"] = page.evaluate("el => getComputedStyle(el).animationName", badge.element_handle()) if bell.locator("span").count() else None
    samples = []
    for _ in range(4):
        page.wait_for_timeout(700); samples.append(badge_text())
    n["badge_samples_over_3s"] = samples
    bell.click(); page.wait_for_timeout(1200)
    n["badge_after_open_panel"] = badge_text()
    page.screenshot(path=f"{OUT}/admin_notifications_panel.png")
    items = page.locator("header div[class*='divide-y'] > div")
    n["panel_items"] = items.count()
    n["unread_items_in_panel"] = page.locator("header [data-read='false']").count()
    items.first.click(); page.wait_for_timeout(1200)
    n["badge_after_click_one"] = badge_text()
    page.goto(f"{BASE}/dashboard"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(800)
    n["badge_after_reload"] = badge_text()
    bell.click(); page.wait_for_timeout(1000)
    n["read_items_after_reload"] = page.locator("header [data-read='true']").count()
    page.screenshot(path=f"{OUT}/admin_notifications_after_read.png")
    page.keyboard.press("Escape"); page.mouse.click(700, 600)
    # logout / login
    page.locator("aside button:has-text('Déconnexion')").first.click()
    page.wait_for_url(re.compile(r".*/login"), timeout=10000)
    n["logout_ok"] = True
    login(page, "admin")
    n["badge_after_relogin"] = badge_text()
    results["notifications"] = n

    # ---------------- sidebar / logo / theme ----------------
    s = {}
    page.goto(f"{BASE}/dashboard"); page.wait_for_load_state("networkidle")
    page.screenshot(path=f"{OUT}/admin_sidebar_expanded_light.png", clip={"x": 0, "y": 0, "width": 320, "height": 420})
    logo_imgs = page.locator("aside img")
    s["expanded_logo_visible_srcs"] = [img.get_attribute("src") for img in logo_imgs.all() if img.is_visible()]
    page.locator("aside button[title='Replier le menu']").click(); page.wait_for_timeout(500)
    s["collapsed_logo_visible_srcs"] = [img.get_attribute("src") for img in page.locator("aside img").all() if img.is_visible()]
    s["collapsed_visible_text"] = page.locator("aside").inner_text().strip()[:200]
    s["collapsed_link_titles"] = [a.get_attribute("title") for a in page.locator("aside a, aside button").all() if a.is_visible()][:8]
    page.screenshot(path=f"{OUT}/admin_sidebar_collapsed_light.png", clip={"x": 0, "y": 0, "width": 200, "height": 420})
    page.locator("header button:has-text('Sombre')").click(); page.wait_for_timeout(500)
    page.screenshot(path=f"{OUT}/admin_sidebar_collapsed_dark.png", clip={"x": 0, "y": 0, "width": 200, "height": 420})
    s["collapsed_logo_visible_srcs_dark"] = [img.get_attribute("src") for img in page.locator("aside img").all() if img.is_visible()]
    page.locator("aside button[title*='Déplier'], header button[title*='Déplier']").first.click(); page.wait_for_timeout(500)
    s["expanded_logo_visible_srcs_dark"] = [img.get_attribute("src") for img in page.locator("aside img").all() if img.is_visible()]
    page.screenshot(path=f"{OUT}/admin_dashboard_dark.png", full_page=True)
    # navigation still works while collapsed
    results["sidebar"] = s
    # dialogs / dropdowns in dark mode
    page.locator("header button[title^='Notifications']").first.click(); page.wait_for_timeout(800)
    page.screenshot(path=f"{OUT}/admin_notifications_dark.png")
    page.mouse.click(700, 600)
    page.goto(f"{BASE}/products"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(600)
    page.screenshot(path=f"{OUT}/admin_products_dark.png")
    ctx.close()

    # ---------------- responsive ----------------
    for name, vp in {"laptop": (1280, 800), "tablet_landscape": (1024, 768), "tablet_portrait": (768, 1024)}.items():
        ctx, page = new_page(browser, viewport=vp)
        login(page, "comptable")
        page.screenshot(path=f"{OUT}/comptable_{name}.png")
        results.setdefault("responsive", {})[name] = {
            "horizontal_overflow": page.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth"),
        }
        ctx.close()

    # ---------------- login page / favicon ----------------
    ctx, page = new_page(browser)
    page.goto(f"{BASE}/login"); page.wait_for_load_state("networkidle")
    page.screenshot(path=f"{OUT}/login_light.png")
    f = {"links": page.evaluate("[...document.querySelectorAll('link[rel*=icon],link[rel=manifest],link[rel=apple-touch-icon]')].map(l => l.rel + ' ' + (l.sizes?.value||'') + ' ' + l.getAttribute('href'))")}
    for href in ["/favicon.ico", "/favicon-32x32.png", "/favicon-16x16.png", "/apple-touch-icon.png", "/site.webmanifest", "/favicon.svg"]:
        resp = page.request.get(f"{BASE}{href}")
        ctype = resp.headers.get("content-type", "")
        f[href] = f"{resp.status} {ctype}"
    results["favicon"] = f
    ctx.close()
    browser.close()

json.dump(results, open(f"{OUT}/results.json", "w"), indent=2, ensure_ascii=False)
print(json.dumps(results, indent=1, ensure_ascii=False)[:6000])
