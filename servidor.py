#!/usr/bin/env python3
"""Sirve el mapa solo en este equipo y guarda el progreso en progreso.db (SQLite).

Uso: python3 servidor.py [--app | --sin-navegador]

--app abre el mapa en una ventana propia y apaga el servidor al cerrarla.
Necesita Brave, Chromium, Chrome o Edge.
"""
import errno
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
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
NAVEGADORES_APP = ("brave", "brave-browser", "chromium", "chromium-browser", "google-chrome-stable", "google-chrome", "microsoft-edge")
PERFIL_APP = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "mapa-wuwa" / "navegador"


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


def terminar(mensaje):
    """Sale con un error; en modo app no hay terminal, así que también lo notifica."""
    if "--app" in sys.argv and shutil.which("notify-send"):
        subprocess.run(["notify-send", "Mapa WuWa", mensaje], check=False)
    sys.exit(mensaje)


def abrir_ventana():
    """Abre la ventana y espera a que se cierre. El perfil propio evita mezclarla con tu navegador."""
    navegador = next(filter(None, map(shutil.which, NAVEGADORES_APP)), None)
    if not navegador:
        terminar("El modo app necesita Brave, Chromium, Chrome o Edge.")
    PERFIL_APP.mkdir(parents=True, exist_ok=True)
    subprocess.run([navegador, f"--app={URL}", f"--user-data-dir={PERFIL_APP}", "--no-first-run",
                    "--no-default-browser-check", "--disable-background-mode"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def main():
    if not (BASE / "datos" / "regiones.js").exists():
        terminar("Faltan los datos del mapa. Ejecuta una vez: python3 actualizar.py")
    app = "--app" in sys.argv
    navegador = "--sin-navegador" not in sys.argv
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Mapa)
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        print(f"El puerto {PUERTO} ya está en uso; probablemente el mapa ya está abierto en {URL}")
        if app:
            abrir_ventana()
        elif navegador:
            webbrowser.open(URL)
        return
    preparar_bd()
    print(f"Mapa en {URL}\nProgreso en {BD}\nCtrl+C para cerrar.", flush=True)
    if app:
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        abrir_ventana()
        servidor.shutdown()
        return
    if navegador:
        webbrowser.open(URL)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrado.")


if __name__ == "__main__":
    main()
