"""Minimal PNG encoder (stdlib zlib) so capture needs no Pillow."""
from __future__ import annotations

import struct
import zlib


def encode_png(width: int, height: int, rgb: bytes) -> bytes:
    """rgb: width*height*3 bytes, top row first."""
    if len(rgb) != width * height * 3:
        raise ValueError("rgb buffer size does not match dimensions")
    stride = width * 3
    raw = b"".join(b"\x00" + rgb[y * stride:(y + 1) * stride] for y in range(height))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def downscale_rgb(width: int, height: int, rgb: bytes, max_w: int = 1280):
    """Nearest-neighbour downscale; returns (w, h, rgb)."""
    if width <= max_w:
        return width, height, rgb
    scale = max_w / width
    nw, nh = max_w, max(1, round(height * scale))
    out = bytearray(nw * nh * 3)
    for y in range(nh):
        sy = min(height - 1, int(y / scale))
        src_row = sy * width * 3
        dst_row = y * nw * 3
        for x in range(nw):
            sx = min(width - 1, int(x / scale))
            s = src_row + sx * 3
            d = dst_row + x * 3
            out[d:d + 3] = rgb[s:s + 3]
    return nw, nh, bytes(out)
