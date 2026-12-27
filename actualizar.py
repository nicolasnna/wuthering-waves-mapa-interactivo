#!/usr/bin/env python3
"""Descarga el mapa de Wuthering Waves de Kuro BBS y lo traduce al español.

Los nombres salen de los textos oficiales del juego (chino -> español).
traducciones.json cubre lo que no aparece en ellos; lo que falte queda en chino.

Uso: python3 actualizar.py [--solo-datos]
"""
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATOS = BASE / "datos"
CDN = "https://web-static.kurobbs.com/"
API_VERSION = "https://api.kurobbs.com/map/core/config/getMapResource"
REPO_TEXTOS = "Arikatsu/WutheringWaves_Data"
TESELA = 85000  # unidades del juego por tesela
HILOS = 12
CHINO = re.compile(r"[\u4e00-\u9fff]")

# Notas del tipo "lugar + cantidad", p. ej. 树下两个 -> "Bajo el árbol: 2."
LUGARES = {
    "": "", "树下": "Bajo el árbol", "树底下": "Bajo el árbol", "路边": "Junto al camino", "小路边": "Junto al sendero",
    "草地": "En la hierba", "草地上": "En la hierba", "山下草地": "En la hierba, al pie de la montaña",
    "山下草地上": "En la hierba, al pie de la montaña", "灌木丛边": "Junto a los arbustos",
    "灌木丛前": "Delante de los arbustos", "灌木丛周围": "Alrededor de los arbustos",
    "路边灌木丛边": "Junto a los arbustos del camino", "路边树下": "Bajo un árbol del camino",
    "悬崖边": "Al borde del acantilado", "悬崖上": "Sobre el acantilado", "山脚": "Al pie de la montaña",
    "山脚下": "Al pie de la montaña", "山坡上": "En la ladera", "小坡上": "En la loma", "墙边": "Junto al muro",
    "断墙边": "Junto al muro derruido", "断柱边": "Junto a la columna rota", "石头边": "Junto a la roca",
    "木板路边": "Junto a la pasarela de madera", "花丛前": "Delante de las flores", "花圃里": "En el parterre",
    "楼梯边": "Junto a la escalera", "碎石堆": "Entre los escombros", "水边": "Junto al agua", "河边": "Junto al río",
    "海边": "Junto al mar", "路两侧": "A ambos lados del camino", "尸体边": "Junto al cadáver", "尸体旁": "Junto al cadáver",
    "潮汐之遗处": "Junto al Patrimonio de las mareas", "潮汐之遗边": "Junto al Patrimonio de las mareas",
    "战斗中": "En combate", "该藏宝地": "Cofres en esta zona de tesoro", "此片区域": "En esta zona",
}
CIFRAS = {c: i for i, c in enumerate("一二三四五六七八九十", 1)} | {"两": 2}
LUGAR_CANTIDAD = re.compile(r"(.*?)[，,]?(?:有|共计|共|一共)?(\d+|[一二两三四五六七八九十])(?:个|只|处|朵|株)(?:宝箱)?(?:一起|在一起)?")


def normalizar(texto):
    """Quita créditos de jugadores, puntuación final y muletillas."""
    texto = re.sub(r"（(?:标点)?由[^）]*提供）", "", texto).strip()
    return re.sub(r"[。.！!\s]+$", "", texto).removesuffix("哦").strip()


def lineas(texto):
    return [l.strip() for l in re.split(r"\n+", texto) if l.strip()]


def descargar(url, datos=None, intentos=3):
    """Devuelve el contenido, o None si no existe (404)."""
    pedido = urllib.request.Request(url, data=datos, headers={"User-Agent": "Mozilla/5.0", "source": "h5"})
    for i in range(intentos):
        try:
            with urllib.request.urlopen(pedido, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if i == intentos - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if i == intentos - 1:
                raise
        time.sleep(1 + i)


def descargar_json(ruta):
    contenido = descargar(ruta if ruta.startswith("http") else CDN + ruta)
    if contenido is None:
        raise SystemExit(f"No existe: {ruta}. Puede que Kuro haya cambiado el mapa.")
    return json.loads(contenido)


class Traductor:
    def __init__(self):
        rama = descargar_json(f"https://api.github.com/repos/{REPO_TEXTOS}")["default_branch"]
        url = f"https://raw.githubusercontent.com/{REPO_TEXTOS}/{rama}/Textmaps/%s/multi_text/MultiText.json"
        with ThreadPoolExecutor(2) as ex:
            zh, es = ex.map(descargar_json, [url % "zh-Hans", url % "es"])
        es = {t["Id"]: t["Content"] for t in es}
        opciones = defaultdict(Counter)
        for t in zh:
            if t["Content"] and es.get(t["Id"]):
                opciones[t["Content"].strip()][es[t["Id"]].strip()] += 1
        for original, cuenta in list(opciones.items()):
            # Las notas suelen copiar solo unas líneas de una descripción oficial.
            traducida = cuenta.most_common(1)[0][0]
            a, b = lineas(original), lineas(traducida)
            if len(a) == len(b) > 1:
                for x, y in zip(a, b):
                    if x not in opciones:
                        opciones[x][y] += 1
        self.oficial = {k: c.most_common(1)[0][0] for k, c in opciones.items()}
        self.manual = json.loads((BASE / "traducciones.json").read_text("utf8"))
        self.pendientes = {"nombres": Counter(), "notas": Counter()}

    def _buscar(self, texto):
        return self.manual.get(texto) or self.oficial.get(texto)

    def _nota(self, texto):
        salida = []
        for linea in lineas(texto):
            corta = normalizar(linea)
            hallado = self._buscar(linea) or self._buscar(corta) or self._buscar(corta + "。")
            if not hallado and (m := LUGAR_CANTIDAD.fullmatch(corta)) and m[1] in LUGARES:
                n = CIFRAS.get(m[2]) or int(m[2])
                hallado = f"{LUGARES[m[1]]}: {n}." if m[1] else f"Hay {n}."
            if not hallado and corta in LUGARES and corta:
                hallado = LUGARES[corta] + "."
            if not hallado:
                return None
            salida.append(hallado)
        return "\n".join(salida)

    def __call__(self, texto, clase="nombres"):
        texto = (texto or "").strip()
        if not CHINO.search(texto):
            return texto
        if hallado := self._buscar(texto):
            return hallado
        partes = re.split(r"[·\-—]", texto)
        if len(partes) > 1:
            traducidas = [self._buscar(p.strip()) for p in partes]
            if all(traducidas):
                if partes[0] in ("一层", "二层", "三层", "入口"):
                    traducidas.append(traducidas.pop(0))
                return ": ".join(traducidas)
        if clase == "notas" and (hallado := self._nota(texto)):
            return hallado
        self.pendientes[clase][texto] += 1
        return texto


def nombre_local(ruta):
    return re.sub(r"[^\w.-]", "_", ruta.strip("/"))


def guardar_js(nombre, clave, valor):
    texto = json.dumps(valor, ensure_ascii=False, separators=(",", ":"))
    (DATOS / f"{nombre}.js").write_text(f"window.MAPA=window.MAPA||{{}};MAPA[{json.dumps(clave)}]={texto};\n", "utf8")


def procesar_estado(estado, version, tr, imagenes):
    """Genera datos/estado-N.js y devuelve las teselas del mapa que hay que buscar."""
    catalogo = descargar_json(f"mcmap/catalog/{version}/{estado}/catalog.json")
    posiciones = descargar_json(f"mcmap/position/{estado}/position.json")
    capas = descargar_json(f"mcmap/layer/{version}/{estado}/layer.json")

    def icono(ruta):
        if not ruta:
            return ""
        local = "iconos/" + nombre_local(ruta) + ".webp"
        imagenes[local] = CDN + ruta + "?x-oss-process=image/format,webp/resize,w_96"
        return local

    con_puntos = {str(p["id"]) for p in posiciones if p["location"]}
    grupos, materiales, vistos = [], [], set()
    for g in catalogo:
        if any(h.get("children") for h in g["children"]):  # personajes y armas
            elementos = []
            for h in g["children"]:
                tipos = [str(t["id"]) for t in h.get("children") or [] if str(t["id"]) in con_puntos]
                if tipos:
                    elementos.append([tr(h["name"]), icono(h.get("icon")), tipos])
            if elementos:
                materiales.append({"nombre": tr(g["name"]), "elementos": elementos})
            continue
        tipos = []
        for h in g["children"]:
            clave = str(h["id"])
            if clave in con_puntos and clave not in vistos:
                vistos.add(clave)
                tipos.append(clave)
        if tipos:
            grupos.append({"nombre": tr(g["name"]), "tipos": tipos})
    sueltos = [str(p["id"]) for p in posiciones if p["location"] and str(p["id"]) not in vistos]
    if sueltos:
        grupos.append({"nombre": "Otros", "tipos": sueltos})

    tipos, cercanas = {}, set()
    for p in posiciones:
        if not p["location"]:
            continue
        puntos = []
        for u in p["location"]:
            # En los nombres de archivo la columna va desplazada en 1 y la fila, con signo inverso.
            columna, fila = int(u["x"] // TESELA) + 1, -int(u["y"] // TESELA)
            cercanas.update((columna + i, fila + j) for i in range(-2, 3) for j in range(-2, 3))
            nota = u.get("description") or ""
            puntos.append([str(u["id"]), round(u["x"]), round(u["y"]), u["countryId"],
                           str(u.get("level") or "0"), tr(nota, "notas")])
        tipos[str(p["id"])] = {"nombre": tr(p["name"]), "icono": icono(p["icon"]), "puntos": puntos}

    pisos = []
    for c in capas:
        for f in c["floors"]:
            teselas = []
            for t in f["tiles"]:
                x, y = re.search(r"(-?\d+)_(-?\d+)\.png$", t).groups()
                local = f"teselas/{version}/{estado}/" + nombre_local(t) + ".webp"
                imagenes[local] = f"{CDN}mcmap/tiles/{version}/{estado}{t}?x-oss-process=image/format,webp"
                teselas.append([int(x), int(y), local])
            cueva, piso = tr(c["name"]), tr(f["name"])
            nombre = piso if piso.startswith(cueva) else f"{cueva}: {piso}"
            pisos.append({"id": f["id"], "nombre": nombre, "teselas": teselas})

    guardar_js(f"estado-{estado}", str(estado), {"grupos": grupos, "materiales": materiales, "tipos": tipos, "pisos": pisos})
    print(f"  región {estado}: {len(tipos)} tipos, {sum(len(t['puntos']) for t in tipos.values())} puntos")
    return cercanas


def regiones(paises, tr):
    """Una entrada por combinación de país y estado, con sus zonas para rotular."""
    salida = []
    for pais in paises:
        nombres = dict(zip(str(pais.get("mapStateId") or "").split(","), str(pais.get("mapStateName") or "").split(",")))
        por_estado = defaultdict(list)
        for zona in pais["countrys"]:
            por_estado[zona["stateId"]].append(zona)
        for estado, zonas in sorted(por_estado.items()):
            nombre = tr(pais["name"])
            if estado != 8:
                propio = zonas[0]["name"] if len(zonas) == 1 else nombres.get(str(zonas[0].get("mapState")), zonas[0]["name"])
                nombre += " · " + tr(propio)
            etiquetas = []
            for z in zonas:
                etiquetas.append([tr(z["name"]), z["xPosition"], z["yPosition"], 2])
                etiquetas += [[tr(s["name"]), s["xPosition"], s["yPosition"], 3] for s in z.get("children") or []
                              if s["stateId"] == estado]
            salida.append({"estado": estado, "pais": pais["countryId"], "nombre": nombre, "zonas": etiquetas})
    return salida


def bajar_imagenes(imagenes):
    """Descarga lo que falte. Devuelve las rutas que no existen en el servidor."""
    faltan = {l: u for l, u in imagenes.items() if not (DATOS / l).exists()}

    def una(par):
        local, url = par
        try:
            contenido = descargar(url)
        except (OSError, TimeoutError) as e:
            return local, str(e)
        if contenido is None:
            return local, None
        destino = DATOS / local
        destino.parent.mkdir(parents=True, exist_ok=True)
        temporal = destino.with_suffix(".tmp")
        temporal.write_bytes(contenido)
        temporal.replace(destino)
        return local, True

    with ThreadPoolExecutor(HILOS) as ex:
        resultado = dict(ex.map(una, faltan.items()))
    errores = {l: e for l, e in resultado.items() if isinstance(e, str)}
    print(f"  {sum(e is True for e in resultado.values())} descargadas, {len(imagenes) - len(faltan)} ya estaban, {len(errores)} con error")
    return errores


def main():
    DATOS.mkdir(exist_ok=True)
    version = json.loads(descargar(API_VERSION, datos=b""))["data"]
    print("Versión del mapa:", version)

    print("Leyendo textos oficiales del juego...")
    tr = Traductor()
    lista = regiones(descargar_json(f"mcmap/country/{version}/country.json"), tr)
    imagenes, candidatas = {}, {}
    for estado in sorted({r["estado"] for r in lista}):
        for x, y in procesar_estado(estado, version, tr, imagenes):
            candidatas[f"teselas/{version}/{estado}/{x}_{y}.webp"] = (
                f"{CDN}mcmap/tiles/{version}/{estado}/{estado}_{x}_{y}.png?x-oss-process=image/format,webp")
    (BASE / "sin-traducir.json").write_text(json.dumps(
        {c: dict(p.most_common()) for c, p in tr.pendientes.items()}, ensure_ascii=False, indent=1), "utf8")
    print("  sin traducir:", ", ".join(f"{len(p)} {c}" for c, p in tr.pendientes.items()), "(ver sin-traducir.json)")

    errores = {}
    if "--solo-datos" not in sys.argv:
        print("Descargando imágenes...")
        errores = bajar_imagenes({**imagenes, **candidatas})
    for r in lista:
        r["carpeta"] = f"datos/teselas/{version}/{r['estado']}/"
        carpeta = BASE / r["carpeta"]
        r["teselas"] = sorted(p.stem for p in carpeta.glob("*.webp") if re.fullmatch(r"-?\d+_-?\d+", p.stem))
    guardar_js("regiones", "regiones", lista)
    if errores:
        print("Hubo errores de descarga; vuelve a ejecutar el script:", list(errores.items())[:3])
        return 1
    if "--solo-datos" not in sys.argv:
        for vieja in (DATOS / "teselas").iterdir():
            if vieja.name != version:  # teselas de una versión anterior del mapa
                shutil.rmtree(vieja)
    print("Listo. Abre index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
