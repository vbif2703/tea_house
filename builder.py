import json
import re
import shutil
import time
import urllib.request
from pathlib import Path

import data
import images

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
CACHE = ROOT / "cache"
FONTS = ROOT / "static" / "fonts"
OVERRIDES = ROOT / "image_overrides.json"

FONT_URL = ("https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600"
            "&family=Manrope:wght@400;600;800&display=swap")
FONT_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
FONT_LINK = ('<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
             '<link rel="stylesheet" media="print" onload="this.media=\'all\'" href="%s">' % FONT_URL)


def availability(item):
    recipe = item.get("recipe")
    if not recipe:
        return True, []
    missing = [name for name, grams in recipe.items() if data.STOCK.get(name, 0) < grams]
    return not missing, missing


def minify_css(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "".join(line.strip() for line in text.splitlines() if line.strip())


def slim_js(text):
    return "\n".join(line for line in text.splitlines() if line.strip())


def ensure_fonts(offline=False):
    css_file = FONTS / "fonts.css"
    if css_file.exists():
        return css_file.read_text(encoding="utf-8")
    if offline:
        return ""
    try:
        css = urllib.request.urlopen(urllib.request.Request(FONT_URL, headers=FONT_UA), timeout=10).read().decode("utf-8")
    except Exception:
        return ""
    FONTS.mkdir(parents=True, exist_ok=True)
    for index, url in enumerate(dict.fromkeys(re.findall(r"url\((https://[^)]+\.woff2)\)", css))):
        try:
            blob = urllib.request.urlopen(urllib.request.Request(url, headers=FONT_UA), timeout=10).read()
        except Exception:
            return ""
        name = "f%02d.woff2" % index
        (FONTS / name).write_bytes(blob)
        css = css.replace(url, "fonts/" + name)
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css_file.write_text(css, encoding="utf-8")
    return css


def read_overrides():
    if not OVERRIDES.exists():
        return {}
    try:
        return json.loads(OVERRIDES.read_text(encoding="utf-8"))
    except Exception:
        return {}


def payload(photos, sources, stats, page_kb):
    items = []
    for item in data.ITEMS:
        ok, missing = availability(item)
        photo = photos[item["id"]]
        items.append({
            "id": item["id"], "section": item["section"], "name": item["name"],
            "desc": item["desc"], "price": item["price"], "unit": item["unit"],
            "minutes": item["minutes"], "tags": item["tags"], "available": ok,
            "missing": missing, "img": photo["src"], "srcset": photo["srcset"],
            "w": photo["w"], "h": photo["h"], "source": sources[item["id"]],
            "ceremony": item["section"] == data.SECTIONS[0],
        })
    return {
        "house": data.HOUSE, "sections": data.SECTIONS, "halls": data.HALLS, "items": items,
        "build": {"time": time.strftime("%d.%m.%Y %H:%M"), "photos": stats["photos"],
                  "vectors": stats["vectors"], "page_kb": page_kb, "count": len(items),
                  "webp": stats["webp"], "image_kb": round(stats["bytes"] / 1024)},
    }


def hero_ids():
    picks = []
    for section, offset in ((data.SECTIONS[0], 0), ("Выпечка", 4), ("Сыры", 0)):
        rows = [i for i in data.ITEMS if i["section"] == section]
        if rows:
            picks.append(rows[min(offset, len(rows) - 1)]["id"])
    return picks or [data.ITEMS[0]["id"]]


def build(offline=False, refresh=False, refresh_ids=None):
    photos, sources, stats = images.collect(
        data.ITEMS, CACHE, BUILD / "img", offline=offline, refresh=refresh,
        refresh_ids=refresh_ids, overrides=read_overrides())

    missing = [i for i in data.ITEMS if sources[i["id"]] == "векторная иллюстрация"]
    if missing:
        lines = ["%s | %s | попробуй запрос: %s" % (i["id"], i["name"], i["query"]) for i in missing]
        (BUILD / "missing_images.txt").write_text("\n".join(lines), encoding="utf-8")
    elif (BUILD / "missing_images.txt").exists():
        (BUILD / "missing_images.txt").unlink()
    stats["missing"] = len(missing)

    font_css = ensure_fonts(offline)
    if font_css and (FONTS / "fonts.css").exists():
        target_fonts = BUILD / "fonts"
        target_fonts.mkdir(parents=True, exist_ok=True)
        for woff in FONTS.glob("*.woff2"):
            shutil.copy2(woff, target_fonts / woff.name)
        fonts_block = "<style>%s</style>" % minify_css(font_css)
    else:
        fonts_block = FONT_LINK

    css = minify_css((ROOT / "static" / "style.css").read_text(encoding="utf-8"))
    js = slim_js((ROOT / "static" / "app.js").read_text(encoding="utf-8"))
    template = (ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    names = {i["id"]: i["name"] for i in data.ITEMS}

    hero_html, preload = [], ""
    for index, slug in enumerate(hero_ids()):
        photo = photos[slug]
        extra = ' fetchpriority="high"' if index == 0 else ' loading="lazy"'
        srcset = ' srcset="%s" sizes="(max-width:900px) 60vw, 40vw"' % photo["srcset"] if photo["srcset"] else ""
        hero_html.append('<figure class="shot %s"><img src="%s"%s alt="%s" width="%d" height="%d" decoding="async"%s></figure>'
                         % ("abc"[index], photo["src"], srcset, names[slug], photo["w"], photo["h"], extra))
        if index == 0:
            preload = ('<link rel="preload" as="image" href="%s"%s fetchpriority="high">'
                       % (photo["src"], ' imagesrcset="%s" imagesizes="(max-width:900px) 60vw, 40vw"' % photo["srcset"]
                          if photo["srcset"] else ""))

    blob = json.dumps(payload(photos, sources, stats, 0), ensure_ascii=False,
                      separators=(",", ":")).replace("</", "<\\/")
    html = (template.replace("{{CSS}}", css).replace("{{JS}}", js).replace("{{FONTS}}", fonts_block)
            .replace("{{DATA}}", blob).replace("{{TITLE}}", data.HOUSE["name"])
            .replace("{{PRELOAD}}", preload).replace("{{HERO}}", "".join(hero_html))
            .replace("{{COUNT}}", str(len(data.ITEMS)))
            .replace("{{SECTION_COUNT}}", str(len(data.SECTIONS)))
            .replace("{{HALL_COUNT}}", str(len(data.HALLS)))
            .replace("{{MAX_PRICE}}", str(max(i["price"] for i in data.ITEMS)))
            .replace("{{MIN_PRICE}}", str(min(i["price"] for i in data.ITEMS))))

    page_kb = round(len(html.encode("utf-8")) / 1024)
    html = html.replace('"page_kb":0', '"page_kb":%d' % page_kb)

    BUILD.mkdir(parents=True, exist_ok=True)
    target = BUILD / "index.html"
    target.write_text(html, encoding="utf-8")
    stats["page_kb"] = page_kb
    stats["image_kb"] = round(stats["bytes"] / 1024)
    stats["count"] = len(data.ITEMS)
    stats["fonts_local"] = bool(font_css)
    stats["sources"] = sources
    return target, stats