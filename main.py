import argparse
import functools
import http.server
import threading
import webbrowser
from pathlib import Path

import builder


def serve(directory: Path, port: int):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


def main():
    parser = argparse.ArgumentParser(description="Меню «Чайный таун» с фотографиями")
    parser.add_argument("--offline", action="store_true", help="не ходить в интернет")
    parser.add_argument("--refresh", action="store_true", help="перекачать фотографии")
    parser.add_argument("--serve", action="store_true", help="поднять локальный сервер")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-open", action="store_true", help="не открывать браузер")
    args = parser.parse_args()

    print("Собираю меню…")
    target, stats = builder.build(offline=args.offline, refresh=args.refresh)
    print("Фотографий из интернета: %d, векторных иллюстраций: %d"
          % (stats["photos"], stats["vectors"]))
    print("Готово: %s" % target)

    if args.serve:
        serve(target.parent, args.port)
        url = "http://127.0.0.1:%d/" % args.port
        print("Сервер: %s  (Ctrl+C — остановить)" % url)
        if not args.no_open:
            webbrowser.open(url)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            print("\nОстановлено.")
    elif not args.no_open:
        webbrowser.open(target.as_uri())


if __name__ == "__main__":
    main()