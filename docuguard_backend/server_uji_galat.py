"""
Server tiruan untuk menguji penanganan galat aplikasi DocuGuard (Tabel 9).
Matikan backend asli dulu, lalu jalankan salah satu mode di port 8000:

    python server_uji_galat.py hang      # menerima koneksi tetapi tidak pernah menjawab -> uji timeout
    python server_uji_galat.py 500       # menjawab HTTP 500 berformat JSON           -> uji HTTP 5xx
    python server_uji_galat.py 500html   # menjawab HTTP 500 berformat HTML           -> uji respons tidak valid

Hentikan dengan Ctrl+C.
"""
import json
import socket
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8000
mode = sys.argv[1] if len(sys.argv) > 1 else ""


class Handler(BaseHTTPRequestHandler):
    def _jawab(self):
        panjang = int(self.headers.get("Content-Length", 0) or 0)
        if panjang:
            self.rfile.read(panjang)
        if mode == "500":
            isi, tipe = json.dumps({"detail": "Terjadi kesalahan saat inferensi."}).encode(), "application/json"
        else:
            isi, tipe = b"<html><body>Internal Server Error</body></html>", "text/html"
        self.send_response(500)
        self.send_header("Content-Type", tipe)
        self.send_header("Content-Length", str(len(isi)))
        self.end_headers()
        self.wfile.write(isi)
        print(f"{time.strftime('%H:%M:%S')}  {self.command} {self.path} -> 500 ({tipe})")

    do_GET = _jawab
    do_POST = _jawab

    def log_message(self, *args):
        pass


if mode == "hang":
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", PORT))
    s.listen(5)
    s.settimeout(1.0)
    koneksi = []
    print(f"Mode hang di port {PORT}: koneksi diterima tetapi tidak pernah dijawab. Ctrl+C untuk berhenti.")
    try:
        while True:
            try:
                c, alamat = s.accept()
                koneksi.append(c)
                print(f"{time.strftime('%H:%M:%S')}  koneksi masuk dari {alamat}, sengaja tidak dijawab")
            except socket.timeout:
                pass
    except KeyboardInterrupt:
        pass
elif mode in ("500", "500html"):
    print(f"Mode {mode} di port {PORT}. Ctrl+C untuk berhenti.")
    try:
        HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
else:
    print(__doc__)
