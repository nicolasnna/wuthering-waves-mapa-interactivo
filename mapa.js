"use strict";
if (!window.MAPA) throw new Error("Faltan los datos: ejecuta actualizar.py");
// Una tesela del mapa mide 1024 px y cubre 85000 unidades del juego.
const PX = 1024, UNIDADES = 85000;
const aLatLng = (x, y) => [-y / UNIDADES * PX, x / UNIDADES * PX + PX];
const $ = id => document.getElementById(id);
const CHINO = /[\u4e00-\u9fff]/;

const leer = (clave, defecto) => { try { return JSON.parse(localStorage.getItem(clave)) ?? defecto; } catch { return defecto; } };
const guardar = (clave, valor) => localStorage.setItem(clave, JSON.stringify(valor));
const hechos = new Set();
// Con servidor.py el progreso va a SQLite; abriendo index.html directamente, al navegador.
const conServidor = location.protocol.startsWith("http");

async function api(opciones) {
  const r = await fetch("api/progreso", opciones);
  if (!r.ok) throw new Error(`el servidor respondió ${r.status}`);
  return r.json();
}

async function cargarHechos() {
  for (const id of conServidor ? await api() : leer("wuwa.hechos", [])) hechos.add(id);
}

// Solo cambia lo que se ve en pantalla cuando ya quedó guardado.
async function marcar(ids, hecho) {
  if (conServidor) await api({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ids, hecho }) });
  for (const id of ids) hecho ? hechos.add(id) : hechos.delete(id);
  if (!conServidor) guardar("wuwa.hechos", [...hechos]);
}
const ajustes = leer("wuwa.ajustes", { region: "1-912", seleccion: {}, ocultar: false, agrupar: true, rotulos: true });

const mapa = L.map("mapa", { crs: L.CRS.Simple, minZoom: -4, maxZoom: 3, zoomSnap: .5, attributionControl: false, zoomControl: false, preferCanvas: true });
L.control.zoom({ position: "bottomright" }).addTo(mapa);
const rotulos = L.layerGroup(), capaPiso = L.layerGroup().addTo(mapa);
let region, datos, teselas, marcas;
const claveDe = r => `${r.pais}-${r.estado}`;
const elegidos = () => ajustes.seleccion[claveDe(region)] ??= [];
const puntosDe = id => datos.tipos[id].puntos.filter(p => p[3] === region.pais);
const guardarAjustes = () => guardar("wuwa.ajustes", ajustes);

function crear(etiqueta, props = {}, ...hijos) {
  const e = Object.assign(document.createElement(etiqueta), props);
  e.append(...hijos);
  return e;
}
const imagen = ruta => crear("img", { src: ruta ? "datos/" + ruta : "", alt: "", loading: "lazy" });

function cargarEstado(estado) {
  if (MAPA[estado]) return Promise.resolve(MAPA[estado]);
  return new Promise((ok, mal) => {
    const s = crear("script", { src: `datos/estado-${estado}.js`, onload: () => ok(MAPA[estado]), onerror: () => mal(new Error(`Falta datos/estado-${estado}.js`)) });
    document.head.append(s);
  });
}

const CapaTeselas = L.GridLayer.extend({
  createTile(c) {
    const nombre = `${c.x}_${-c.y}`; // las filas de los archivos van con signo inverso
    return region.teselas.includes(nombre) ? crear("img", { src: region.carpeta + nombre + ".webp", alt: "" }) : crear("div");
  },
});

async function abrirRegion(clave) {
  const nueva = MAPA.regiones.find(r => claveDe(r) === clave) ?? MAPA.regiones[0];
  try { datos = await cargarEstado(nueva.estado); } catch (e) { $("lista").textContent = e.message; return; }
  region = nueva;
  ajustes.region = claveDe(region);
  $("region").value = ajustes.region;
  guardarAjustes();

  teselas?.remove();
  teselas = new CapaTeselas({ tileSize: PX, minNativeZoom: 0, maxNativeZoom: 0, minZoom: -4, maxZoom: 3 }).addTo(mapa);
  rotulos.clearLayers();
  for (const [nombre, x, y, nivel] of region.zonas)
    L.marker(aLatLng(x, y), { interactive: false, keyboard: false, icon: L.divIcon({ className: `rotulo n${nivel}`, html: crear("span", { textContent: nombre }) }) }).addTo(rotulos);

  const niveles = new Set(Object.keys(datos.tipos).flatMap(id => puntosDe(id).map(p => p[4])));
  const pisos = datos.pisos.filter(p => niveles.has(p.id));
  $("caja-piso").hidden = !pisos.length;
  $("piso").replaceChildren(new Option("Superficie", ""), ...pisos.map(p => new Option(p.nombre, p.id)));
  verPiso("");
  pintarLista();
  pintarPuntos();
  const extremos = region.zonas.map(z => aLatLng(z[1], z[2]));
  for (const id in datos.tipos) for (const p of puntosDe(id)) extremos.push(aLatLng(p[1], p[2]));
  if (extremos.length) mapa.fitBounds(extremos, { animate: false, padding: [30, 30] });
}

function verPiso(id) {
  $("piso").value = id;
  capaPiso.clearLayers();
  const piso = datos.pisos.find(p => p.id === id);
  teselas.setOpacity(piso ? .35 : 1);
  for (const [x, y, ruta] of piso?.teselas ?? [])
    L.imageOverlay("datos/" + ruta, [[(y - 1) * PX, x * PX], [y * PX, (x + 1) * PX]]).addTo(capaPiso);
}

function botonTipo(nombre, icono, ids) {
  const puntos = ids.flatMap(puntosDe), n = puntos.filter(p => hechos.has(p[0])).length;
  const b = crear("button", { className: "tipo" }, imagen(icono), crear("span", {}, nombre, crear("small", { textContent: `${n}/${puntos.length}` })));
  b.setAttribute("aria-pressed", ids.every(i => elegidos().includes(i)));
  b.onclick = () => {
    const s = new Set(elegidos()), quitar = ids.every(i => s.has(i));
    ids.forEach(i => quitar ? s.delete(i) : s.add(i));
    ajustes.seleccion[claveDe(region)] = [...s];
    guardarAjustes(); pintarLista(); pintarPuntos();
  };
  return b;
}

const simple = t => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
function pintarLista() {
  const abiertos = new Map([...$("lista").querySelectorAll("details")].map(d => [d.dataset.nombre, d.open]));
  const filtro = simple($("buscar").value.trim()), bloques = [];
  const bloque = (nombre, botones, abierto) => {
    if (!botones.length) return;
    const d = crear("details", { open: filtro ? true : abiertos.get(nombre) ?? abierto }, crear("summary", { textContent: `${nombre} (${botones.length})` }), crear("div", { className: "rejilla" }, ...botones));
    d.dataset.nombre = nombre;
    bloques.push(d);
  };
  const cumple = n => simple(n).includes(filtro);
  for (const g of datos.grupos)
    bloque(g.nombre, g.tipos.filter(id => cumple(datos.tipos[id].nombre) && puntosDe(id).length).map(id => botonTipo(datos.tipos[id].nombre, datos.tipos[id].icono, [id])), true);
  for (const m of datos.materiales)
    bloque(`Materiales: ${m.nombre}`, m.elementos.map(([n, i, ids]) => [n, i, ids.filter(id => puntosDe(id).length)]).filter(([n, , ids]) => ids.length && cumple(n)).map(e => botonTipo(...e)), false);
  $("lista").replaceChildren(...(bloques.length ? bloques : [crear("p", { className: "vacio", textContent: "Sin resultados en esta región." })]));
}

function icono(tipo, punto) {
  const clases = ["punto"];
  if (punto[4] !== "0") clases.push("subsuelo");
  if (hechos.has(punto[0])) clases.push("hecho");
  return L.divIcon({ className: clases.join(" "), iconSize: [34, 34], html: imagen(tipo.icono) });
}

function ventana(tipo, punto, marca) {
  const [id, x, y, , nivel, nota] = punto, caja = crear("div", {}, crear("h3", { textContent: tipo.nombre }));
  if (nota) caja.append(crear("p", { textContent: nota }));
  if (CHINO.test(nota)) caja.append(crear("a", { textContent: "Traducir nota (Google)", target: "_blank", rel: "noreferrer", href: "https://translate.google.com/?sl=zh-CN&tl=es&text=" + encodeURIComponent(nota) }));
  const piso = datos.pisos.find(p => p.id === nivel);
  const fila = crear("div", { className: "fila" });
  const hecho = crear("button", { textContent: hechos.has(id) ? "Marcar pendiente" : "Marcar hecho" });
  hecho.onclick = async () => {
    hecho.disabled = true;
    try { await marcar([id], !hechos.has(id)); } catch (e) {
      hecho.disabled = false;
      alert("No se guardó. ¿Sigue abierto servidor.py? (" + e.message + ")");
      return;
    }
    mapa.closePopup(); pintarLista();
    if (ajustes.ocultar) pintarPuntos(); else marca.setIcon(icono(tipo, punto));
  };
  fila.append(hecho);
  if (piso) {
    caja.append(crear("p", { textContent: "Nivel: " + piso.nombre }));
    fila.append(crear("button", { textContent: "Ver nivel", onclick: () => verPiso(piso.id) }));
  }
  caja.append(fila);
  return caja;
}

function pintarPuntos() {
  marcas?.remove();
  marcas = ajustes.agrupar
    ? L.markerClusterGroup({ maxClusterRadius: 38, showCoverageOnHover: false, chunkedLoading: true, iconCreateFunction: c => L.divIcon({ className: "grupo", iconSize: [36, 36], html: String(c.getChildCount()) }) })
    : L.layerGroup();
  const nuevas = [];
  for (const id of elegidos()) {
    const tipo = datos.tipos[id];
    if (!tipo) continue;
    for (const p of puntosDe(id)) {
      if (ajustes.ocultar && hechos.has(p[0])) continue;
      const m = L.marker(aLatLng(p[1], p[2]), { icon: icono(tipo, p), title: tipo.nombre });
      m.bindPopup(() => ventana(tipo, p, m), { minWidth: p[5] ? 280 : 180, maxWidth: 320 });
      nuevas.push(m);
    }
  }
  if (ajustes.agrupar) marcas.addLayers(nuevas); else nuevas.forEach(m => marcas.addLayer(m));
  marcas.addTo(mapa);
}

const verRotulos = () => ajustes.rotulos ? rotulos.addTo(mapa) : rotulos.remove();
for (const [id, accion] of [["ocultar", pintarPuntos], ["agrupar", pintarPuntos], ["rotulos", verRotulos]]) {
  $(id).checked = ajustes[id];
  $(id).onchange = e => { ajustes[id] = e.target.checked; guardarAjustes(); accion(); };
}
mapa.on("zoomend", () => mapa.getContainer().classList.toggle("lejos", mapa.getZoom() < -1.5));
$("region").append(...MAPA.regiones.map(r => new Option(r.nombre, claveDe(r))));
$("region").onchange = e => { $("buscar").value = ""; abrirRegion(e.target.value); };
$("piso").onchange = e => verPiso(e.target.value);
$("buscar").oninput = pintarLista;
$("limpiar").onclick = () => { ajustes.seleccion[claveDe(region)] = []; guardarAjustes(); pintarLista(); pintarPuntos(); };
$("plegar").onclick = () => { document.body.classList.toggle("plegado"); mapa.invalidateSize(); };
$("exportar").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify([...hechos])], { type: "application/json" }));
  crear("a", { href: url, download: "progreso-wuwa.json" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
$("importar").onclick = () => $("archivo").click();
$("archivo").onchange = async e => {
  try {
    const lista = JSON.parse(await e.target.files[0].text());
    if (!Array.isArray(lista) || !lista.every(i => typeof i === "string")) throw new Error("formato no válido");
    await marcar(lista, true);
    pintarLista(); pintarPuntos();
  } catch (err) { alert("No se pudo importar: " + err.message); }
  e.target.value = "";
};
mapa.setView([0, PX], -2);
verRotulos();
$("aviso").hidden = conServidor;
cargarHechos()
  .catch(e => alert("No se pudo leer el progreso: " + e.message))
  .then(() => abrirRegion(ajustes.region));
