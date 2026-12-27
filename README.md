# Mapa interactivo de Wuthering Waves en español

Versión local y en español del [mapa interactivo oficial de Wuthering Waves](https://www.kurobbs.com/mc/map/) de Kuro BBS, que solo está disponible en chino.

> **Proyecto de fans, no oficial y para uso personal.** El mapa, las imágenes, los puntos y los textos provienen de la página original y pertenecen a Kuro Games. Este repositorio **no incluye los datos del mapa**: solo contiene el código que los descarga en tu equipo y los muestra traducidos, además de unas capturas de ejemplo. No está afiliado a Kuro Games ni respaldado por ellos.

*Unofficial Spanish version of the Wuthering Waves (WuWa) interactive map from Kuro BBS. For personal use. Map data is not included; it is downloaded from the original site.*

![Mapa con cofres y coleccionables, con los nombres en español](capturas/mapa.webp)

<details>
<summary>Más capturas</summary>

**Detalle de un punto, con su descripción traducida**

![Ventana de un punto con el texto en español](capturas/punto.webp)

**Materiales por personaje**

![Materiales de un personaje señalados en el mapa](capturas/materiales.webp)

</details>

## Qué ofrece

- Todas las regiones del mapa original: Huanglong, Costa Negra, Rinascita, Páramo Helado Roya y Nueva Federación.
- Cofres, balizas, coleccionables, enemigos, jefes, materiales y NPC, con buscador en español.
- Materiales agrupados por personaje y por arma.
- Niveles subterráneos.
- Progreso guardado en una base SQLite en tu equipo, con exportación e importación.
- Funciona sin internet después de la primera descarga.

## Requisitos

- Python 3.9 o superior. No hay que instalar paquetes.
- Un navegador moderno.
- Unos 30 MB de espacio.

## Instalación

```bash
git clone https://github.com/nicolasnna/wuthering-waves-mapa-interactivo.git
cd wuthering-waves-mapa-interactivo
python3 actualizar.py   # descarga y traduce los datos; tarda unos minutos
```

En Windows, usa `python` en lugar de `python3`.

## Uso

Hay dos formas de abrirlo. Muestran el mismo mapa y comparten el progreso; elige la que prefieras.

### En el navegador

```bash
python3 servidor.py
```

El mapa se abre en `http://127.0.0.1:8912/` y solo es accesible desde tu equipo. Deja la terminal abierta mientras lo usas y ciérralo con `Ctrl+C`.

### Como aplicación (opcional)

```bash
python3 servidor.py --app
```

Abre el mapa en una ventana propia y apaga el servidor al cerrarla. Necesita Brave, Chromium, Chrome o Edge. En Linux puedes crear un acceso directo `.desktop` con ese comando, `Terminal=false` e `icono.svg` como icono.

## Actualizar tras un parche del juego

```bash
python3 actualizar.py
```

No modifica tu progreso. Si la descarga se interrumpe, vuelve a ejecutarlo: continúa donde quedó.

## Tu progreso

Se guarda en `progreso.db`, dentro de la carpeta del proyecto. Para respaldarlo, copia ese archivo con el servidor cerrado.

También puedes abrir `index.html` directamente, pero en ese caso el progreso queda solo en el navegador, separado de la base de datos.

## Sobre la traducción

- La mayoría de los nombres usa los textos oficiales en español del juego, obtenidos de [Arikatsu/WutheringWaves_Data](https://github.com/Arikatsu/WutheringWaves_Data).
- `traducciones.json` contiene traducciones propias para lo que no aparece en esos textos. Pueden diferir de las del juego.
- Muchas notas de los puntos las escribieron jugadores y siguen en chino. Cada una incluye un enlace para traducirla con Google.

Para corregir o añadir una traducción, edita `traducciones.json` y ejecuta `python3 actualizar.py --solo-datos`. Los textos pendientes quedan en `sin-traducir.json`.

## Limitaciones

- No incluye las imágenes de guía de cada punto, las rutas ni la sincronización con tu cuenta del juego.
- Depende de la estructura de la página original: si Kuro la cambia, `actualizar.py` puede dejar de funcionar.

## Créditos

- Mapa, datos e imágenes que aparecen en las capturas: [Kuro BBS](https://www.kurobbs.com/mc/map/) y Kuro Games. Wuthering Waves es propiedad de Kuro Games.
- Textos del juego: [Arikatsu/WutheringWaves_Data](https://github.com/Arikatsu/WutheringWaves_Data).
- Bibliotecas incluidas en `vendor/`: [Leaflet](https://leafletjs.com/) (BSD-2-Clause) y [Leaflet.markercluster](https://github.com/Leaflet/Leaflet.markercluster) (MIT).

Si representas a Kuro Games y quieres que se modifique o retire algo, abre un *issue*.
