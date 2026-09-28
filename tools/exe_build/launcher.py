import os
import socket
import threading
import webbrowser

from waitress import serve

from app import create_app


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


port = int(os.environ.get("EVAL_TOOL_PORT", 0)) or free_port()
url = f"http://127.0.0.1:{port}"
if not os.environ.get("NO_BROWSER"):
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
print(f"Bewertungstool läuft unter {url}. Zum Beenden dieses Fenster schließen.", flush=True)
serve(create_app(), host="127.0.0.1", port=port)
