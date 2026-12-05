<p align="center">
  <img src="assets/banner.png" alt="Rebaba Zero" width="100%">
</p>

Complemento de un solo botón para el editor de PCB de **KiCad 10**.

Cuando una pista recta termina dentro de un pad, su punta redonda (radio = ancho / 2) puede asomar por el otro lado del pad: esa es la *rebaba*. Rebaba Zero acorta la pista lo justo para que la punta quede dentro del pad, calculado con el ancho de cada pista.

<p align="center">
  <img src="assets/antes-despues.png" alt="Antes y después" width="100%">
</p>

## Qué hace

- Funciona con pads rectangulares, redondeados, circulares, ovalados, girados o custom, y con pistas a cualquier ángulo.
- Si la pista es más ancha de lo que mide el pad a lo largo, el extremo puede quedar un poco antes del borde del pad. Sigue conectada: en KiCad 10 la conexión se decide porque el cobre se toca, y el DRC de extremo colgante acepta extremos a menos de ancho / 2 del pad.
- No toca pistas bloqueadas, arcos, extremos con vía, pistas de otra red, ni extremos de los que dependa otra pista para conectarse.
- Todo queda en un solo paso de deshacer (Ctrl+Z) y al terminar quedan seleccionadas las pistas recortadas.
- Apretarlo dos veces no cambia nada más.

## El botón

<img src="plugins/icon-light-48.png" alt="Ícono claro" width="32"> <img src="plugins/icon-dark-48.png" alt="Ícono oscuro" width="32">

Aparece en la barra superior del editor de PCB.

| Seleccionado | Qué revisa |
|---|---|
| Pistas | Solo esas pistas |
| Pads o huellas | Solo las pistas que llegan a esos pads |
| Nada | Toda la placa |

## Cómo calcula el recorte

<p align="center">
  <img src="assets/como-funciona.png" alt="Cómo calcula el recorte" width="90%">
</p>

En el marco de la pista, *u* va a lo largo del eje y *v* de lado. En cada línea lateral *v* dentro del ancho de la pista, la punta redonda llega hasta *u(E') + √(r² − v²)*, y el pad termina en *F(v)*. El nuevo extremo *E'* es el más lejano que cumple *u(E') + √(r² − v²) ≤ F(v)* en todas las líneas que llegan más allá del centro del pad, con un traslape mínimo de cobre para no perder la conexión. Todo el cálculo está en [`plugins/rebaba_core.py`](plugins/rebaba_core.py), sin dependencias de KiCad.

## Instalación

1. Descarga **[RebabaZero-1.0.1.zip](release/RebabaZero-1.0.1.zip)** (botón *Download raw file*), o ármalo tú con `python tools/build_zip.py` (queda en `dist/`).
2. En KiCad: *Administrador de complementos y contenido* → *Instalar desde archivo…* → elige el zip → aplica los cambios.
3. En *Preferencias → Plugins* activa **Habilitar API de KiCad**. Debe aparecer el texto *Escuchando en ipc://…*.

La primera vez KiCad crea el entorno de Python del complemento e instala `kicad-python` (necesita internet). El botón aparece cuando termina.

## Si el botón no hace nada

Cada ejecución deja un registro en `rebaba_zero.log`, junto a los archivos del complemento (`Documentos\KiCad\10.0\3rdparty\plugins\com_cmgelectronics_rebabazero\`). Dice cuántas pistas revisó, en qué pad cayó cada extremo y por qué no recortó alguna.

- **`Connection refused`**: la API de KiCad no está escuchando. En *Preferencias → Plugins* apaga y vuelve a prender *Habilitar API de KiCad*, o reinicia KiCad.
- **El botón no aparece**: falló la instalación de `kicad-python` en el entorno del complemento. KiCad no lo reintenta hasta reiniciarse.

## Estructura

```
plugins/        complemento (lo que se instala)
  plugin.json     manifiesto IPC de KiCad
  rebaba_zero.py  punto de entrada: habla con KiCad por la API IPC
  rebaba_core.py  geometría pura (sin dependencias de KiCad)
resources/      ícono para el Administrador de complementos
release/        zip listo para instalar
assets/         logo, banner e imágenes de este README
metadata.json   metadatos del paquete
tests/          pruebas (geometría, 4000 casos aleatorios, placa simulada)
tools/          armado del zip, íconos, logo e imágenes
```

## Pruebas

```
pip install -r tests/requirements-dev.txt
cd tests
python test_core.py
python test_fuzz.py
python test_plugin.py
```

`test_plugin.py` usa objetos reales de `kicad-python` con una placa simulada; no necesita KiCad abierto.

## Licencia

MIT. CMG-Electronics.
