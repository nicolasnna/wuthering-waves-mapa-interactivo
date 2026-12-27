#!/usr/bin/env python3
"""Sirve el mapa solo en este equipo y guarda el progreso en progreso.db (SQLite).

Uso: python3 servidor.py [--sin-navegador]
"""
import errno
import json
import os
import sqlite3
import sys
import webbrowser
from contextlib import closing
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
BD = Path(os.environ.get("MAPA_WUWA_BD", BASE / "progreso.db"))
PUERTO = int(os.environ.get("MAPA_WUWA_PUERTO", "8912"))
ANFITRION = f"127.0.0.1:{PUERTO}"
URL = f"http://{ANFITRION}/"
MAX_CUERPO = 5_000_000


def conectar():
    return closing(sqlite3.connect(BD, timeout=10))


def preparar_bd():
    with conectar() as bd, bd:
        bd.execute("CREATE TABLE IF NOT EXISTS hechos (id TEXT PRIMARY KEY, fecha TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))")


class Mapa(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=BASE)

    def responder(self, codigo, valor):
        cuerpo = json.dumps(valor).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def permitido(self):
        """Impide que otras páginas web lean o cambien el progreso."""
        if self.headers.get("Host") == ANFITRION and self.headers.get("Origin", URL[:-1]) == URL[:-1]:
            return True
        self.close_connection = True
        self.responder(403, {"error": "origen no permitido"})
        return False

    def do_GET(self):
        if not self.permitido():
            return
        if self.path != "/api/progreso":
            super().do_GET()
            return
        with conectar() as bd:
            self.responder(200, [f[0] for f in bd.execute("SELECT id FROM hechos")])

    def do_POST(self):
        if not self.permitido():
            return
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if self.path != "/api/progreso" or not 0 < largo <= MAX_CUERPO:
                raise ValueError("petición no válida")
            datos = json.loads(self.rfile.read(largo))
            ids, hecho = datos["ids"], datos["hecho"]
            if not isinstance(hecho, bool) or not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
                raise ValueError("formato no válido")
        except (ValueError, KeyError, TypeError) as e:
            self.close_connection = True
            self.responder(400, {"error": str(e)})
            return
        orden = "INSERT OR IGNORE INTO hechos (id) VALUES (?)" if hecho else "DELETE FROM hechos WHERE id = ?"
        try:
            with conectar() as bd, bd:
                bd.executemany(orden, [(i,) for i in ids])
        except sqlite3.Error as e:
            self.responder(500, {"error": str(e)})
            return
        self.responder(200, {"ok": True})

    def log_message(self, *args):
        pass


def main():
    if not (BASE / "datos" / "regiones.js").exists():
        sys.exit("Faltan los datos del mapa. Ejecuta una vez: python3 actualizar.py")
    navegador = "--sin-navegador" not in sys.argv
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Mapa)
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        print(f"El puerto {PUERTO} ya está en uso; probablemente el mapa ya está abierto en {URL}")
        if navegador:
            webbrowser.open(URL)
        return
    preparar_bd()
    print(f"Mapa en {URL}\nProgreso en {BD}\nCtrl+C para cerrar.", flush=True)
    if navegador:
        webbrowser.open(URL)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")


if __name__ == "__main__":
    main()
