"""Open the local application once it is ready, reusing a running instance."""

import json
import socket
import threading
import time
import webbrowser
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from urllib.parse import urlsplit

from report_app.access import CONTRACT, SERVER_REVISION
from report_app.cli import main
from report_app.core import Settings


def is_ready(url):
    """Probe only the local listener, without following redirects or using a proxy."""
    try:
        address = urlsplit(url)
        if address.scheme != "http" or address.hostname != "127.0.0.1" or not address.port:
            return False
        with closing(HTTPConnection(address.hostname, address.port, timeout=1)) as client:
            client.request("GET", "/openapi.json")
            with client.getresponse() as response:
                if (
                    response.status != 200
                    or response.getheader("X-Server-Contract") != CONTRACT
                    or response.getheader("X-Server-Revision") != SERVER_REVISION
                ):
                    return False
                return json.load(response)["info"]["title"] == "DTI_AR · OCR V8"
    except (OSError, HTTPException, ValueError, TypeError, KeyError):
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
    raise SystemExit(main(["--client-contract", CONTRACT, "serve", "--host", "127.0.0.1"]))
