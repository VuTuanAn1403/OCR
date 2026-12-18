"""Open the local application once it is ready, reusing a running instance."""

import json
import socket
import threading
import time
import webbrowser
from urllib.request import ProxyHandler, build_opener

from report_app.cli import main
from report_app.core import Settings


def is_ready(url):
    try:
        with build_opener(ProxyHandler({})).open(url + "/openapi.json", timeout=1) as r:
            return json.load(r)["info"]["title"] == "DTI_AR · OCR V8"
    except (OSError, ValueError, KeyError):
        return False


def open_when_ready(url):
    for _ in range(90):
        if is_ready(url):
            webbrowser.open(url)
            return
        time.sleep(0.35)


if __name__ == "__main__":
    settings = Settings()
    url = f"http://127.0.0.1:{settings.port}"
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", settings.port)) == 0:
            if is_ready(url):
                webbrowser.open(url)
                raise SystemExit(0)
            raise SystemExit(
                f"Cổng {settings.port} đang được ứng dụng khác sử dụng. Đổi API_PORT trong backend/.env"
            )
    print(f"Mở {url} · Nhấn Ctrl+C để dừng.", flush=True)
    threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    raise SystemExit(main(["serve", "--host", "127.0.0.1"]))
