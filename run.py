#!/usr/bin/env python3

import argparse
import functools
import gzip
import http.server
import os
import sys
import threading
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED = ["data.py", "images.py", "builder.py", "templates/index.html",
            "static/style.css", "static/app.js"]
TEXT_EXT = {".html", ".css", ".js", ".svg", ".json", ".txt", ".webmanifest"}
STATIC_EXT = {".webp", ".jpg", ".jpeg", ".png", ".gif", ".woff2", ".ico"}


def find_root():
    for base in (HERE, HERE / "tea_menu"):
        if all((base / rel).exists() for rel in REQUIRED):
            return base
    return None


def read_missing_ids():
    path = HERE / "build" / "missing_images.txt"
    if not path.exists():
        path = HERE / "tea_menu" / "build" / "missing_images.txt"
    if not path.exists():
        return set()
    ids = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            ids.add(line.split("|")[0].strip())
    return ids


class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        if "404" in (fmt % args):
            super().log_message(fmt, *args)

    def end_headers(self):
        ext = os.path.splitext(self.path.split("?")[0])[1].lower()
        if ext in STATIC_EXT:
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        else:
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        path = self.translate_path(self.path)
        if os.path.isdir(path):
            path = os.path.join(path, "index.html")
        ext = os.path.splitext(path)[1].lower()
        if ext not in TEXT_EXT or not os.path.isfile(path):
            return super().do_GET()
        with open(path, "rb") as file:
            raw = file.read()
        use_gzip = "gzip" in self.headers.get("Accept-Encoding", "")
        body = gzip.compress(raw, 6) if use_gzip else raw
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Vary", "Accept-Encoding")
        if use_gzip:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        self.wfile.write(body)
        if use_gzip:
            self.log_message("gzip %s: %d -> %d байт", os.path.basename(path), len(raw), len(body))


def serve(directory, port):
    handler = functools.partial(Handler, directory=str(directory))
    for candidate in range(port, port + 12):
        try:
            httpd = http.server.ThreadingHTTPServer(("127.0.0.1", candidate), handler)
        except OSError:
            continue
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        return httpd, candidate
    raise OSError("Свободный порт не найден")


def main():
    if sys.version_info < (3, 8):
        print("Нужен Python 3.8+. Сейчас: %s" % sys.version.split()[0])
        return 1
    parser = argparse.ArgumentParser(description="Меню «Чайный таун»")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="перекачать ВСЕ фото")
    parser.add_argument("--fix-images", action="store_true",
                        help="перекачать только позиции без фото (из build/missing_images.txt)")
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()

    root = find_root()
    if root is None:
        print("Не найдены файлы проекта рядом с run.py:")
        for rel in REQUIRED:
            print("  [%s] %s" % ("есть" if (HERE / rel).exists() else "НЕТ", rel))
        return 1
    sys.path.insert(0, str(root))
    import builder
    import images

    refresh_ids = read_missing_ids() if args.fix_images else None
    print("=" * 60)
    print("  ЧАЙНЫЙ ТАУН — сборка меню")
    print("  Pillow: %s" % ("есть, WebP 400x300 / 800x600" if images.HAS_PIL else "нет, pip install pillow"))
    if refresh_ids:
        print("  Догружаю фото для позиций: %s" % ", ".join(sorted(refresh_ids)))
    print("=" * 60)

    target, stats = builder.build(offline=args.offline, refresh=args.refresh,
                                  refresh_ids=refresh_ids)
    print("Позиций: %d | фото: %d | WebP: %d | без фото: %d"
          % (stats["count"], stats["photos"], stats["webp"], stats["missing"]))
    print("Страница: %d КБ | картинки: %d КБ | шрифты локально: %s"
          % (stats["page_kb"], stats["image_kb"], "да" if stats["fonts_local"] else "нет"))
    if stats["missing"]:
        print("\nБез фото остались (список в build/missing_images.txt):")
        for item_id, source in stats["sources"].items():
            if source == "векторная иллюстрация":
                name = next(i["name"] for i in __import__("data").ITEMS if i["id"] == item_id)
                print("  %s  %s" % (item_id, name))
        print("\nКак починить: положи прямую ссылку в image_overrides.json")
        print('  {"cer03": "https://example.com/matcha.jpg"}')
        print("и запусти: python run.py --fix-images")
    print("Файл: %s" % target)

    if args.serve:
        httpd, port = serve(target.parent, args.port)
        url = "http://127.0.0.1:%d/" % port
        print("\nМеню: %s   (Ctrl+C — остановить)\n" % url)
        if not args.no_open:
            webbrowser.open(url)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            print("\nСервер остановлен.")
            httpd.shutdown()
    elif not args.no_open:
        webbrowser.open(target.as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())