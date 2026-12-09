<p align="center">
  <img src="assets/banner.png" alt="Rebaba Zero" width="100%">
</p>

A one-button plugin for the **KiCad 10** PCB editor.

When a straight track ends inside a pad, its round end cap (radius = width / 2) can stick out of the far side of the pad: that is the *rebaba* (Spanish for burr). Rebaba Zero shortens the track just enough for the cap to stay inside the pad, computed from each track's width.

<p align="center">
  <img src="assets/before-after.png" alt="Before and after" width="100%">
</p>

## What it does

- Works with rectangular, rounded, circular, oval, rotated or custom pads, and with tracks at any angle.
- If the track is wider than the pad is long, the end may sit slightly before the pad edge. It stays connected: in KiCad 10 connectivity is decided by copper touching, and the dangling-track DRC accepts ends closer than width / 2 to the pad.
- It does not touch locked tracks, arcs, ends on a via, tracks of another net, or ends another track depends on to stay connected.
- Everything is a single undo step (Ctrl+Z), and the trimmed tracks are left selected.
- Pressing it twice changes nothing more.

## The button

<img src="plugins/icon-light-48.png" alt="Light icon" width="32"> <img src="plugins/icon-dark-48.png" alt="Dark icon" width="32">

It shows up in the top toolbar of the PCB editor.

| Selected | What it checks |
|---|---|
| Tracks | Only those tracks |
| Pads or footprints | Only the tracks that reach those pads |
| Nothing | The whole board |

## How the trim is computed

<p align="center">
  <img src="assets/how-it-works.png" alt="How the trim is computed" width="90%">
</p>

In the track's frame, *u* runs along the axis and *v* sideways. On every lateral line *v* within the track width, the round tip reaches *u(E') + √(r² − v²)*, and the pad ends at *F(v)*. The new end *E'* is the farthest point that satisfies *u(E') + √(r² − v²) ≤ F(v)* on every line that reaches past the pad center, with a minimum copper overlap so the connection is never lost. All the math lives in [`plugins/rebaba_core.py`](plugins/rebaba_core.py), with no KiCad dependencies.

## Installation

1. Download **[RebabaZero-1.0.2.zip](release/RebabaZero-1.0.2.zip)** (*Download raw file* button), or build it yourself with `python tools/build_zip.py` (it ends up in `dist/`).
2. In KiCad: *Plugin and Content Manager* → *Install from File…* → pick the zip → apply the changes.
3. In *Preferences → Plugins*, enable **Enable KiCad API**. You should see *Listening at ipc://…*.

The first time, KiCad creates the plugin's Python environment and installs `kicad-python` (needs internet). The button appears once that finishes.

## If the button does nothing

Every run writes a log to `rebaba_zero.log`, next to the plugin files (`Documents\KiCad\10.0\3rdparty\plugins\com_cmgelectronics_rebabazero\`). It shows how many tracks were checked, which pad each end landed in, and why a track was not trimmed.

- **`Connection refused`**: the KiCad API is not listening. In *Preferences → Plugins*, turn *Enable KiCad API* off and on again, or restart KiCad.
- **The button does not appear**: installing `kicad-python` into the plugin's environment failed. KiCad does not retry until it is restarted.

## Layout

```
plugins/        the plugin (what gets installed)
  plugin.json     KiCad IPC manifest
  rebaba_zero.py  entry point: talks to KiCad over the IPC API
  rebaba_core.py  pure geometry (no KiCad dependencies)
resources/      icon for the Plugin and Content Manager
release/        ready-to-install zip
assets/         logo, banner and the images in this README
metadata.json   package metadata
tests/          tests (geometry, 4000 random cases, simulated board)
tools/          zip build, icons, logo and images
```

## Tests

```
pip install -r tests/requirements-dev.txt
cd tests
python test_core.py
python test_fuzz.py
python test_plugin.py
```

`test_plugin.py` uses real `kicad-python` objects on a simulated board; it does not need KiCad running.

## License

MIT. CMG-Electronics.
