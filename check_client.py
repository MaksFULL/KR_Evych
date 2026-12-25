"""Потрібен Node.js 22+. Для перевірки використовується тимчасова база."""
import subprocess
import tempfile
import threading
from pathlib import Path
from server import make_server, ROOT

with tempfile.TemporaryDirectory() as tmp, make_server(Path(tmp)/'client.db',0,True) as s:
    threading.Thread(target=s.serve_forever,daemon=True).start()
    try:
        subprocess.run(['node',str(ROOT/'check_client.mjs'),
                        f'http://127.0.0.1:{s.server_port}'],check=True)
    finally:
        s.shutdown()
