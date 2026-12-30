"""Map an RGB PNG to an indexed PNG using a native nearest-palette solver."""
import argparse
import ctypes
from pathlib import Path

from PIL import Image

Byte = ctypes.c_uint8
Ptr = ctypes.POINTER(Byte)


def load(library, symbol):
    image_library = ctypes.CDLL(str(library.resolve()))
    fn = getattr(image_library, symbol)
    fn.argtypes = [ctypes.c_size_t, Ptr, ctypes.c_size_t, Ptr, Ptr]
    fn.restype = ctypes.c_int
    return fn


def remap(fn, source, palette_path, output):
    palette = palette_path.read_bytes()
    if len(palette) % 3 or not 6 <= len(palette) <= 768:
        raise ValueError("expected 2–256 RGB triples in palette file")
    with Image.open(source) as decoded:
        if decoded.mode != "RGB":
            raise ValueError("input PNG must already use opaque RGB8")
        size = decoded.size
        pixels = decoded.tobytes()
    n = size[0]*size[1]
    result = (Byte*n)()
    status = fn(n, (Byte*len(pixels)).from_buffer_copy(pixels), len(palette)//3,
                (Byte*len(palette)).from_buffer_copy(palette), result)
    if status:
        raise RuntimeError(f"remap returned {status}")
    indexed = Image.frombytes("P", size, bytes(result))
    indexed.putpalette(palette)
    indexed.save(output, format="PNG", compress_level=6, optimize=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("library", type=Path)
    p.add_argument("symbol")
    p.add_argument("source", type=Path)
    p.add_argument("palette", type=Path, help="ordered RGB8 triples in a binary file")
    p.add_argument("output", type=Path)
    a = p.parse_args()
    remap(load(a.library,a.symbol),a.source,a.palette,a.output)
