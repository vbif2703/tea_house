import json
import re
import shutil
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    from PIL import Image, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

UA = {"User-Agent": "TeaHouseMenu/2.1 (educational project; image research)"}
TIMEOUT = 10
SIZES = ((400, 300), (800, 600))
FETCH_WIDTH = 900
QUALITY = 82
MIN_BYTES = 3072
MIN_WIDTH = 420
MAX_SOURCE_RAW = 1_500_000
MAX_SOURCE_PIL = 8_000_000
BAD_WORDS = ("icon", "logo", "flag", "coat", "arms", "map", "diagram", "chart",
             "signature", "seal", "crest", "banner", "symbol", "wordmark",
             "text", "poster", "cover", "badge")


def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=TIMEOUT) as r:
        return r.read()


def _bad_name(url):
    low = url.lower()
    return any(word in low for word in BAD_WORDS)


def _extension(data):
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _jpeg_size(data):
    i, n = 2, len(data)
    while i < n - 9:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + length
    return None


def probe(data):
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if data[:3] == b"\xff\xd8\xff":
            return _jpeg_size(data) or (800, 600)
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            chunk = data[12:16]
            if chunk == b"VP8 ":
                return (int.from_bytes(data[26:28], "little") & 0x3FFF,
                        int.from_bytes(data[28:30], "little") & 0x3FFF)
            if chunk == b"VP8L":
                bits = int.from_bytes(data[21:25], "little")
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            if chunk == b"VP8X":
                return (int.from_bytes(data[24:27], "little") + 1,
                        int.from_bytes(data[27:30], "little") + 1)
    except Exception:
        pass
    return 800, 600


def queries_for(item):
    base = [item["query"]]
    base += ["%s %s" % (item["query"], tag) for tag in item.get("tags", [])[:2]]
    base.append("%s food photo" % item["query"])
    base.append(item["name"])
    return list(dict.fromkeys(q for q in base if q))


def _wikipedia(titles):
    for title in titles:
        for lang in ("en", "ru"):
            url = "https://%s.wikipedia.org/api/rest_v1/page/summary/%s" % (
                lang, urllib.parse.quote(title.replace(" ", "_")))
            try:
                info = json.loads(_get(url))
            except Exception:
                continue
            thumb = (info.get("thumbnail") or {}).get("source")
            original = (info.get("originalimage") or {}).get("source")
            src = re.sub(r"/\d+px-", "/%dpx-" % FETCH_WIDTH, thumb) if thumb else original
            if src and not _bad_name(src):
                return src, "wikipedia:%s" % lang
    return None, None


def _commons(queries):
    for query in queries:
        params = urllib.parse.urlencode({
            "action": "query", "generator": "search", "gsrsearch": "%s filetype:bitmap" % query,
            "gsrnamespace": 6, "gsrlimit": 3, "prop": "imageinfo",
            "iiprop": "url|size", "iiurlwidth": FETCH_WIDTH, "format": "json",
        })
        try:
            info = json.loads(_get("https://commons.wikimedia.org/w/api.php?" + params))
            pages = sorted(info.get("query", {}).get("pages", {}).values(),
                           key=lambda p: p.get("index", 99))
        except Exception:
            continue
        for page in pages:
            try:
                ii = page["imageinfo"][0]
            except (KeyError, IndexError):
                continue
            if ii.get("width", 0) < MIN_WIDTH or _bad_name(ii.get("url", "")):
                continue
            return ii.get("thumburl") or ii.get("url"), "commons"
    return None, None


def _openverse(query):
    params = urllib.parse.urlencode({"q": query, "page_size": 3, "mature": "false"})
    try:
        info = json.loads(_get("https://api.openverse.org/v1/images/?" + params))
    except Exception:
        return None, None
    for row in info.get("results", []):
        url = row.get("url")
        if url and not _bad_name(url):
            return url, "openverse"
    return None, None


def _download(item, overrides, stats):
    limit = MAX_SOURCE_PIL if HAS_PIL else MAX_SOURCE_RAW
    manual = overrides.get(item["id"])
    candidates = []
    if manual:
        candidates.append((manual, "override"))
    for fetcher, arg in ((_wikipedia, item.get("wiki", [])),
                         (_commons, queries_for(item)),
                         (_openverse, item["query"])):
        url, source = fetcher(arg)
        if url:
            candidates.append((url, source))
    for url, source in candidates:
        try:
            data = _get(url)
        except Exception:
            continue
        ext = _extension(data)
        if not ext or len(data) < MIN_BYTES:
            continue
        if len(data) > limit:
            stats["skipped_oversize"] = stats.get("skipped_oversize", 0) + 1
            continue
        return item["id"], data, ext, "%s %s" % (source, url)
    return item["id"], None, None, None


def derivatives(slug, original, out_dir):
    if not HAS_PIL:
        name = slug + original.suffix
        shutil.copy2(original, out_dir / name)
        w, h = probe(original.read_bytes())
        return {"src": "img/" + name, "srcset": "", "w": w, "h": h,
                "bytes": (out_dir / name).stat().st_size, "webp": False}
    entries, total = [], 0
    with Image.open(original) as img:
        img = img.convert("RGB")
        for width, height in SIZES:
            fitted = ImageOps.fit(img, (width, height), Image.LANCZOS, centering=(0.5, 0.42))
            name = "%s-%d.webp" % (slug, width)
            target = out_dir / name
            fitted.save(target, "WEBP", quality=QUALITY, method=6)
            total += target.stat().st_size
            entries.append(("img/" + name, width, height))
    big = entries[-1]
    return {"src": big[0], "srcset": ", ".join("%s %dw" % (p, w) for p, w, h in entries),
            "w": big[1], "h": big[2], "bytes": total, "webp": True}


def _shape(kind, base, light, accent):
    if kind in ("gaiwan", "matcha"):
        return ('<path d="M250 300h300l-40 150a110 60 0 0 1-220 0z" fill="%s"/>'
                '<ellipse cx="400" cy="300" rx="150" ry="34" fill="%s"/>'
                '<circle cx="400" cy="238" r="18" fill="%s"/>') % (light, base, accent)
    if kind == "teapot":
        return ('<ellipse cx="400" cy="360" rx="150" ry="112" fill="%s"/>'
                '<path d="M545 330q80 10 92 78l-34 6q-14-50-66-56z" fill="%s"/>'
                '<rect x="352" y="228" width="96" height="26" rx="12" fill="%s"/>') % (light, base, accent)
    if kind in ("leaves", "cake_tea", "ovals", "nuts"):
        return "".join('<ellipse cx="%d" cy="%d" rx="70" ry="30" fill="%s" transform="rotate(%d %d %d)"/>'
                       % (300 + (i % 3) * 100, 300 + (i // 3) * 70, light if i % 2 else base,
                          -28 + i * 19, 300 + (i % 3) * 100, 300 + (i // 3) * 70) for i in range(6))
    if kind in ("cake", "pastry", "quiche"):
        return ('<path d="M250 430l150-190 150 190z" fill="%s"/>'
                '<rect x="250" y="430" width="300" height="34" fill="%s"/>'
                '<circle cx="400" cy="252" r="16" fill="%s"/>') % (light, base, accent)
    if kind in ("roll", "croissant", "mochi"):
        return ('<circle cx="400" cy="360" r="140" fill="%s"/><circle cx="400" cy="360" r="100" fill="%s"/>'
                '<circle cx="400" cy="360" r="58" fill="%s"/>') % (base, light, accent)
    if kind == "diamond":
        return "".join('<path d="M%d %d l70 44 l-70 44 l-70-44z" fill="%s"/>'
                       % (300 + (i % 3) * 108, 292 + (i // 3) * 96, light if i % 2 else accent)
                       for i in range(6))
    if kind == "wedge":
        return ('<path d="M250 440l200-180 110 60-200 180z" fill="%s"/>'
                '<circle cx="392" cy="392" r="16" fill="%s"/><circle cx="450" cy="352" r="12" fill="%s"/>') % (light, accent, base)
    return ('<rect x="252" y="290" width="296" height="52" rx="24" fill="%s"/>'
            '<rect x="252" y="342" width="296" height="56" fill="%s"/>'
            '<rect x="252" y="398" width="296" height="52" rx="24" fill="%s"/>') % (light, accent, light)


def write_fallback(item, destination):
    hue = item.get("hue", 150)
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600" width="800" height="600">'
           '<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1">'
           '<stop offset="0" stop-color="hsl(%d 40%% 13%%)"/><stop offset="1" stop-color="hsl(%d 38%% 25%%)"/>'
           '</linearGradient></defs><rect width="800" height="600" fill="url(#b)"/>'
           '<ellipse cx="400" cy="512" rx="220" ry="30" fill="#000" opacity=".26"/>%s</svg>') % (
        hue, (hue + 30) % 360,
        _shape(item["shape"], "hsl(%d 34%% 27%%)" % hue, "hsl(%d 46%% 62%%)" % hue,
               "hsl(%d 78%% 58%%)" % ((hue + 42) % 360)))
    destination.write_text(svg, encoding="utf-8")
    return {"src": "img/" + destination.name, "srcset": "", "w": 800, "h": 600,
            "bytes": destination.stat().st_size, "webp": False}


def collect(items, cache_dir: Path, out_dir: Path, offline=False, refresh=False,
            refresh_ids=None, overrides=None):
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    overrides = overrides or {}
    refresh_ids = refresh_ids or set()
    stats = {"photos": 0, "vectors": 0, "bytes": 0, "webp": 0, "skipped_oversize": 0, "pillow": HAS_PIL}

    originals = {}
    for item in items:
        if item["id"] in refresh_ids:
            for old in cache_dir.glob(item["id"] + ".*"):
                old.unlink()
            continue
        found = sorted(p for p in cache_dir.glob(item["id"] + ".*")
                       if p.suffix in (".jpg", ".png", ".webp"))
        if found and not refresh:
            if not HAS_PIL and found[0].stat().st_size > MAX_SOURCE_RAW:
                found[0].unlink()
            else:
                originals[item["id"]] = found[0]

    fetched = {}
    todo = [i for i in items if i["id"] not in originals and not offline]
    if todo:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for slug, data, ext, source in pool.map(lambda it: _download(it, overrides, stats), todo):
                if data:
                    path = cache_dir / (slug + ext)
                    path.write_bytes(data)
                    fetched[slug] = (path, source)

    photos, sources, keep = {}, {}, set()

    def work(item):
        slug = item["id"]
        path, source = fetched.get(slug, (originals.get(slug), "кэш"))
        if path and Path(path).exists():
            return slug, derivatives(slug, Path(path), out_dir), source or "кэш"
        return slug, write_fallback(item, out_dir / (slug + ".svg")), "векторная иллюстрация"

    with ThreadPoolExecutor(max_workers=4) as pool:
        for slug, info, source in pool.map(work, items):
            photos[slug], sources[slug] = info, source
            stats["bytes"] += info["bytes"]
            stats["webp"] += 1 if info["webp"] else 0
            stats["vectors"] += 1 if source == "векторная иллюстрация" else 0
            stats["photos"] += 0 if source == "векторная иллюстрация" else 1
            keep.add(info["src"].split("/")[-1])
            for part in info["srcset"].split(","):
                if part.strip():
                    keep.add(part.strip().split(" ")[0].split("/")[-1])

    for old in out_dir.iterdir():
        if old.is_file() and old.name not in keep:
            old.unlink()
    return photos, sources, stats