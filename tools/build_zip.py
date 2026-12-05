"""Builds the installable package for KiCad's Plugin and Content Manager.

Usage:   python tools/build_zip.py
Output:  dist/RebabaZero-<version>.zip
"""
import json
import os
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def main():
    with open(os.path.join(ROOT, "metadata.json"), encoding="utf-8") as f:
        version = json.load(f)["versions"][0]["version"]

    files = ["metadata.json", "resources/icon.png"]
    for name in sorted(os.listdir(os.path.join(ROOT, "plugins"))):
        if name.startswith("__") or name.endswith(".log"):
            continue
        files.append(f"plugins/{name}")

    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", f"RebabaZero-{version}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            z.write(os.path.join(ROOT, rel), rel)
    print(out)


if __name__ == "__main__":
    main()
