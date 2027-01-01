# -*- coding: utf-8 -*-
"""DNA ERP — Design Important Prune: حذف `!important` من الإعلانات التي أثبت التدقيق زهرتها.

يقرأ ناتج scripts/design_important_audit.py ويعيد كتابة ملفات CSS فقط للإعلانات التي ثبت أن إزالة
أولويتها لا يغيّر أي نمط محسوب في أي صفحة.



A source declaration (shorthand or longhand) is pruned only when every audited longhand
it expands to was matched on at least one crawled page and never changed a computed style.
Rules with no audit evidence (hover states, unopened modals) keep their priority.

Usage: python scripts/design_important_prune.py <audit.json> [--apply]
"""
import json
import os
import re
import sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECL_RE = re.compile(r"^(\s*)(-{0,2}[a-zA-Z][a-zA-Z-]*)\s*:\s*(.*?)\s*(!important)?\s*$", re.S)

SIDES = ("top", "right", "bottom", "left")
EXPANSION = {
    "background": ("background-image", "background-color", "background-position", "background-size",
                   "background-repeat", "background-origin", "background-clip", "background-attachment"),
    "border": tuple(f"border-{s}-{p}" for s in SIDES for p in ("width", "style", "color")),
    "border-color": tuple(f"border-{s}-color" for s in SIDES),
    "border-width": tuple(f"border-{s}-width" for s in SIDES),
    "border-style": tuple(f"border-{s}-style" for s in SIDES),
    "border-radius": ("border-top-left-radius", "border-top-right-radius", "border-bottom-right-radius",
                      "border-bottom-left-radius"),
    "padding": tuple(f"padding-{s}" for s in SIDES),
    "margin": tuple(f"margin-{s}" for s in SIDES),
    "inset": tuple(f"inset-{s}" for s in ("top", "right", "bottom", "left")),
    "gap": ("row-gap", "column-gap"),
    "overflow": ("overflow-x", "overflow-y"),
    "inset-block": ("inset-block-start", "inset-block-end"),
    "inset-inline": ("inset-inline-start", "inset-inline-end"),
    "margin-inline": ("margin-inline-start", "margin-inline-end"),
    "padding-inline": ("padding-inline-start", "padding-inline-end"),
    "margin-block": ("margin-block-start", "margin-block-end"),
    "padding-block": ("padding-block-start", "padding-block-end"),
    "flex": ("flex-grow", "flex-shrink", "flex-basis"),
    "outline": ("outline-width", "outline-style", "outline-color"),
    "transition": ("transition-property", "transition-duration", "transition-timing-function", "transition-delay"),
    "animation": ("animation-name", "animation-duration", "animation-timing-function", "animation-delay",
                  "animation-iteration-count", "animation-direction", "animation-fill-mode", "animation-play-state"),
    "font": ("font-style", "font-variant", "font-weight", "font-stretch", "font-size", "line-height", "font-family"),
    "border-inline-start": ("border-inline-start-width", "border-inline-start-style", "border-inline-start-color"),
    "place-items": ("align-items", "justify-items"),
}


def norm_sel(sel):
    sel = re.sub(r"\s+", " ", sel).strip()
    return re.sub(r"\s*([>+~,])\s*", r"\1", sel)


def resolve(href):
    """URL كامل أو مسار (/static/x/rest?v=1) → مسار ملف في المستودع."""
    url_path = urlparse(href).path
    rest = url_path.lstrip("/").replace("static/", "", 1)
    mod = rest.split("/", 1)[0]
    for cand in (f"static/{rest}", f"modules/{mod}/static/{rest}", f"modules/{mod}/static/{rest.split('/', 1)[1] if '/' in rest else rest}"):
        if os.path.exists(os.path.join(ROOT, cand)):
            return cand
    return None


def norm_val(v):
    return re.sub(r"\s+", " ", v.replace("\n", " ")).replace(", ", ",").strip()


def main():
    audit_path = sys.argv[1]
    apply = "--apply" in sys.argv
    audit = json.load(open(audit_path))
    index = {}
    for kind, recs in (("redundant", audit["redundant"]), ("needed", audit["needed"]), ("unknown", audit["unknown"])):
        for r in recs:
            path = resolve(r["href"])
            if path is None:
                print("unresolved stylesheet", r["href"])
                continue
            index[(path, norm_sel(r["selector"]), r["prop"])] = kind
    files = sorted({k[0] for k, kind in index.items() if kind == "redundant"})
    total = kept = stripped = 0
    for rel in files:
        full = os.path.join(ROOT, rel)
        src = open(full, encoding="utf-8").read()
        changed = False

        def repl(m):
            nonlocal changed, total, kept, stripped
            selector, body = m.group(1), m.group(2)
            if selector.strip().startswith("@"):
                return m.group(0)
            nsel = norm_sel(selector)
            out = []
            for decl in body.split(";"):
                dm = DECL_RE.match(decl)
                if not dm or not dm.group(4):
                    out.append(decl)
                    continue
                lead, prop, value = dm.group(1), dm.group(2), dm.group(3)
                longhands = EXPANSION.get(prop.lower(), (prop.lower(),))
                states = [index.get((rel, nsel, lh)) for lh in longhands]
                states = [s for s in states if s is not None]
                total += 1
                if states and all(s == "redundant" for s in states):
                    changed = True
                    stripped += 1
                    out.append(f"{lead}{prop}: {value}")
                else:
                    kept += 1
                    out.append(decl)
            return selector + "{" + ";".join(out) + "}"

        new = RULE_RE.sub(repl, src)
        # حماية: البنية يجب أن تبقى سليمة (نفس عدد الأقواس، لا نص برمجي متسرّب)
        assert new.count("{") == src.count("{") and new.count("}") == src.count("}"), f"structure changed in {rel}"
        assert "join(out)" not in new, f"generator leak in {rel}"
        if apply and changed:
            open(full, "w", encoding="utf-8").write(new)
        n_before = src.count("!important")
        n_after = new.count("!important")
        if n_before != n_after:
            print(f"{n_before - n_after:4d} stripped  {rel}")
    print(f"declarations checked={total} kept(needed/unknown)={kept} stripped={stripped} {'applied' if apply else 'dry-run'}")


if __name__ == "__main__":
    main()
