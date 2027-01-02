# -*- coding: utf-8 -*-
"""DNA ERP — Design Important Audit: تدقيق `!important` في الواجهة المرسومة (سطح مكتب + جوال).

يتطلب خادمًا محليًا يعمل (BASE_URL) وحساب عرض (DEMO_EMAIL/DEMO_PASSWORD) وحزمة playwright
(`pip install playwright && playwright install chromium`)؛ ليست جزءًا من اختبارات CI.



Round r removes the priority of the whole candidate set S_r at once (the post-prune state we
are considering), then restores each declaration individually and keeps the ones whose
restoration changes any computed style. S_{r+1} = S_r \\ needed_r. When a round keeps nothing,
every declaration left in S is provably redundant in the final state. Declarations that never
matched an element (unopened modals, hover states, inactive media) are never candidates.

Usage: PAGES_CACHE=<audit.json> python important_audit.py <out.json> [max_pages]
"""
import json
import os
import re
import sys

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:5055")
EMAIL = os.environ.get("DEMO_EMAIL", "admin@demo.local")
PASSWORD = os.environ.get("DEMO_PASSWORD", "Demo#Strong123")
PAGES_CACHE = os.environ.get("PAGES_CACHE", "")
SKIP = re.compile(r"logout|delete|remove|export|download|print|pdf|excel|csv|toggle|activate|"
                  r"deactivate|/run|/sync|/reset|impersonate|/switch|/api/|mailto:|tel:|#|^javascript",
                  re.I)
VIEWPORTS = [("desktop", {"width": 1366, "height": 900}), ("mobile", {"width": 390, "height": 844})]

COLLECT_JS = r"""
() => {
  const out = [];
  const walk = (rules, href, active) => {
    for (const rule of rules) {
      if (rule.type === 4) { walk(rule.cssRules, href, active && window.matchMedia(rule.conditionText || rule.media.mediaText).matches); continue; }
      if (rule.type === 12) { walk(rule.cssRules, href, active && CSS.supports(rule.conditionText)); continue; }
      if (rule.cssRules && rule.type !== 1) { walk(rule.cssRules, href, active); continue; }
      if (rule.type !== 1) continue;
      const sel = rule.selectorText;
      const interactive = /:(hover|focus|active|visited|target|checked|placeholder-shown|focus-within|focus-visible)/i.test(sel);
      let els = [];
      if (active && !interactive) {
        try { els = document.querySelectorAll(sel.replace(/::(?:before|after|placeholder|selection|marker|first-line|first-letter|file-selector-button|backdrop)/g, '')); } catch (e) {}
      }
      for (let i = 0; i < rule.style.length; i++) {
        const p = rule.style[i];
        if (rule.style.getPropertyPriority(p) !== 'important') continue;
        out.push([href + '|' + sel + '|' + p, els ? els.length : 0]);
      }
    }
  };
  for (const sheet of document.styleSheets) {
    let rules; try { rules = sheet.cssRules; } catch (e) { continue; }
    if (!sheet.href) continue;
    walk(rules, sheet.href, true);
  }
  return out;
}
"""

TEST_JS = r"""
(keys) => {
  const want = new Set(keys);
  const removed = [];
  const walk = (rules, href, active) => {
    for (const rule of rules) {
      if (rule.type === 4) { walk(rule.cssRules, href, active && window.matchMedia(rule.conditionText || rule.media.mediaText).matches); continue; }
      if (rule.type === 12) { walk(rule.cssRules, href, active && CSS.supports(rule.conditionText)); continue; }
      if (rule.cssRules && rule.type !== 1) { walk(rule.cssRules, href, active); continue; }
      if (rule.type !== 1) continue;
      const sel = rule.selectorText;
      const interactive = /:(hover|focus|active|visited|target|checked|placeholder-shown|focus-within|focus-visible)/i.test(sel);
      let els = [];
      if (active && !interactive) {
        try { els = Array.from(document.querySelectorAll(sel.replace(/::(?:before|after|placeholder|selection|marker|first-line|first-letter|file-selector-button|backdrop)/g, ''))).slice(0, 12); } catch (e) {}
      }
      for (let i = 0; i < rule.style.length; i++) {
        const p = rule.style[i];
        if (rule.style.getPropertyPriority(p) !== 'important') continue;
        const key = href + '|' + sel + '|' + p;
        if (!want.has(key)) continue;
        const value = rule.style.getPropertyValue(p);
        removed.push({rule, prop: p, value, els, key});
        rule.style.setProperty(p, value);              // drop priority: the candidate final state
      }
    }
  };
  for (const sheet of document.styleSheets) {
    let rules; try { rules = sheet.cssRules; } catch (e) { continue; }
    if (!sheet.href) continue;
    walk(rules, sheet.href, true);
  }
  const out = [];
  for (const it of removed) {
    if (!it.els.length) continue;
    const before = it.els.map(el => getComputedStyle(el).getPropertyValue(it.prop));
    it.rule.style.setProperty(it.prop, it.value, 'important');
    const after = it.els.map(el => getComputedStyle(el).getPropertyValue(it.prop));
    it.rule.style.setProperty(it.prop, it.value);
    out.push([it.key, it.els.length, before.filter((v, i) => v !== after[i]).length]);
  }
  for (const it of removed) it.rule.style.setProperty(it.prop, it.value, 'important');
  return out;
}
"""


def login(browser, viewport, mobile):
    ctx = browser.new_context(viewport=viewport, locale="ar", is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    pg.set_default_timeout(20000)
    pg.goto(BASE + "/auth/login")
    pg.fill('input[name="identifier"], input[name="email"]', EMAIL)
    pg.fill('input[name="password"]', PASSWORD)
    pg.click('button[type="submit"]')
    pg.wait_for_load_state("networkidle")
    return ctx, pg


def crawl_urls():
    if PAGES_CACHE and os.path.exists(PAGES_CACHE):
        return json.load(open(PAGES_CACHE))["pages"]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx, page = login(browser, VIEWPORTS[0][1], False)
        queue, seen, pages = ["/dashboard/"], set(), []
        while queue and len(seen) < MAX_PAGES:
            url = queue.pop(0)
            if url in seen:
                continue
            seen.add(url)
            if len(seen) % 40 == 0:
                ctx.close()
                ctx, page = login(browser, VIEWPORTS[0][1], False)
            try:
                resp = page.goto(BASE + url, wait_until="domcontentloaded", timeout=20000)
            except Exception:  # noqa: BLE001
                continue
            if resp is None or resp.status >= 400 or "/auth/login" in page.url:
                continue
            pages.append(url)
            for href in page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))"):
                if not href or SKIP.search(href):
                    continue
                path = urlparse(urljoin(BASE + url, href)).path
                if path and path not in seen and path not in queue:
                    queue.append(path)
        browser.close()
    return pages


def sweep(browser, pages, js, arg_fn, accumulator):
    """يمرّ على كل الصفحات في كل الأحجام ويغذّي المُراكم بنتائج الصفحة."""
    for name, viewport in VIEWPORTS:
        mobile = name == "mobile"
        ctx, page = login(browser, viewport, mobile)
        for i, url in enumerate(pages):
            if i and i % 40 == 0:
                ctx.close()
                ctx, page = login(browser, viewport, mobile)
            try:
                resp = page.goto(BASE + url, wait_until="domcontentloaded", timeout=20000)
            except Exception:  # noqa: BLE001
                continue
            if resp is None or resp.status >= 400:
                continue
            page.wait_for_timeout(80)
            accumulator(page.evaluate(js, arg_fn()) if arg_fn else page.evaluate(js), name, url)
        ctx.close()
        print(f"  [{name}] done {len(pages)} pages", flush=True)


def main():
    global MAX_PAGES
    out_path = sys.argv[1]
    MAX_PAGES = int(sys.argv[2]) if len(sys.argv) > 2 else 160
    pages = crawl_urls()
    print("pages:", len(pages), flush=True)

    matched = {}       # key -> max matched count on any page (0 = never matched / inactive)
    records = {}       # key -> {href, selector, prop}

    def collect(rows, view, url):
        for key, n in rows:
            href, sel, prop = key.split("|", 2)
            records.setdefault(key, {"href": href, "selector": sel, "prop": prop})
            matched[key] = max(matched.get(key, 0), n)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        print("collecting candidates", flush=True)
        sweep(browser, pages, COLLECT_JS, None, collect)

        candidates = [k for k, n in matched.items() if n > 0]
        needed = set()
        round_no = 0
        while candidates:
            round_no += 1
            changed = {}

            def test(rows, view, url):
                for key, n, c in rows:
                    changed[key] = changed.get(key, 0) + c

            print(f"round {round_no}: testing {len(candidates)} candidates", flush=True)
            sweep(browser, pages, TEST_JS, lambda: candidates, test)
            keep = {k for k, c in changed.items() if c > 0}
            print(f"round {round_no}: {len(keep)} needed, {sum(1 for k in candidates if k not in keep)} still redundant", flush=True)
            needed |= keep
            candidates = [k for k in candidates if k not in keep]
            if not keep:
                break
        browser.close()

    redundant = [records[k] for k in candidates]
    needed_list = [records[k] for k in sorted(needed, key=lambda k: (records[k]["href"], records[k]["selector"], records[k]["prop"]))]
    unknown = [records[k] for k in records if k not in set(candidates) and k not in needed]
    json.dump({"pages": pages, "redundant": redundant, "needed": needed_list, "unknown": unknown},
              open(out_path, "w"), ensure_ascii=False, indent=1)
    print(f"pages={len(pages)} important_decls={len(records)} redundant={len(redundant)} "
          f"needed={len(needed_list)} unknown={len(unknown)}")


if __name__ == "__main__":
    main()
