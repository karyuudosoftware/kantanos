"""Renders the KantanOS "tv" icon (ocean look) to watchtv.ico for WatchTV.exe.
usage: python make_icon.py <tv.svg> <out.ico>"""
import sys

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer


def png(renderer, size):
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    renderer.render(p)
    p.end()
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(data)


def main(svg, out):
    QGuiApplication(sys.argv[:1])
    r = QSvgRenderer(svg)
    if not r.isValid():
        raise SystemExit(f"can't read {svg}")
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [png(r, s) for s in sizes]
    # ICO with PNG-compressed entries (Windows Vista and later)
    head = (0).to_bytes(2, "little") + (1).to_bytes(2, "little") + len(sizes).to_bytes(2, "little")
    offset = 6 + 16 * len(sizes)
    entries, blobs = b"", b""
    for s, data in zip(sizes, images):
        dim = 0 if s == 256 else s
        entries += bytes([dim, dim, 0, 0]) + (1).to_bytes(2, "little") + (32).to_bytes(2, "little")
        entries += len(data).to_bytes(4, "little") + offset.to_bytes(4, "little")
        offset += len(data)
        blobs += data
    with open(out, "wb") as f:
        f.write(head + entries + blobs)
    print("icon written:", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
