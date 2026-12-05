# Rebaba Zero

Complemento de un solo botón para el editor de PCB de **KiCad 10**.

Cuando una pista recta termina dentro de un pad, su punta redonda (radio = ancho / 2) puede asomar por el otro lado del pad. Rebaba Zero acorta la pista lo justo para que esa punta quede dentro del pad, según el ancho de cada pista.

- Funciona con pads rectangulares, redondeados, circulares, ovalados, girados o custom, y con pistas a cualquier ángulo.
- Si la pista es más ancha de lo que mide el pad a lo largo, el extremo puede quedar un poco antes del borde del pad. Sigue conectada: en KiCad 10 la conexión se decide porque el cobre se toca, y el DRC de extremo colgante acepta extremos a menos de ancho / 2 del pad.
- No toca pistas bloqueadas, arcos, extremos con vía, pistas de otra red, ni extremos de los que dependa otra pista para conectarse.
- Todo queda en un solo paso de deshacer (Ctrl+Z) y al terminar quedan seleccionadas las pistas recortadas.

## Alcance del botón

| Seleccionado | Qué revisa |
|---|---|
| Pistas | Solo esas pistas |
| Pads o huellas | Solo las pistas que llegan a esos pads |
| Nada | Toda la placa |

## Instalación

1. Arma el paquete: `python tools/build_zip.py` (deja `dist/RebabaZero-<versión>.zip`).
2. En KiCad: *Administrador de complementos y contenido* → *Instalar desde archivo…* → elige el zip → aplica los cambios.
3. En *Preferencias → Plugins* activa **Habilitar API de KiCad**. Debe aparecer el texto *Escuchando en ipc://…*.

La primera vez KiCad crea el entorno de Python del complemento e instala `kicad-python` (necesita internet). El botón aparece cuando termina.

## Si el botón no hace nada

Cada ejecución deja un registro en `rebaba_zero.log`, junto a los archivos del complemento (`Documentos\KiCad\10.0\3rdparty\plugins\com_cmgelectronics_rebabazero\`).

- **`Connection refused`**: la API de KiCad no está escuchando. En *Preferencias → Plugins* apaga y vuelve a prender *Habilitar API de KiCad*, o reinicia KiCad.
- **El botón no aparece**: falló la instalación de `kicad-python` en el entorno del complemento. KiCad no lo reintenta hasta reiniciarse.

## Estructura

```
plugins/        complemento (lo que se instala)
  plugin.json     manifiesto IPC de KiCad
  rebaba_zero.py  punto de entrada: habla con KiCad por la API IPC
  rebaba_core.py  geometría pura (sin dependencias de KiCad)
resources/      ícono para el Administrador de complementos
metadata.json   metadatos del paquete
tests/          pruebas (geometría, 4000 casos aleatorios, placa simulada)
tools/          armado del zip e íconos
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
