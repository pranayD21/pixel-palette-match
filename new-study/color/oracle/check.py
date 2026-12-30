"""Compare candidate output bytes against a trusted oracle library."""
import argparse
import ctypes as ct
from pathlib import Path

BytePointer = ct.POINTER(ct.c_uint8)


def load(path):
    function = ct.CDLL(str(Path(path).resolve())).oracle
    function.argtypes = [ct.c_size_t, BytePointer, ct.c_size_t, BytePointer, BytePointer]
    function.restype = ct.c_int
    return function


def indices(function, pixels, palette):
    if len(pixels) % 3 or len(palette) % 3 or not 3 <= len(palette) <= 768:
        raise ValueError("Expected packed RGB pixels and a packed RGB palette of 1 to 256 entries")
    n, k = len(pixels) // 3, len(palette) // 3
    pixel_buffer = (ct.c_uint8 * len(pixels)).from_buffer_copy(pixels)
    palette_buffer = (ct.c_uint8 * len(palette)).from_buffer_copy(palette)
    output = (ct.c_uint8 * n)()
    status = function(n, pixel_buffer, k, palette_buffer, output)
    if status:
        raise RuntimeError(f"Oracle returned status {status}")
    return bytes(output)


def compare(expected, actual):
    if len(actual) != len(expected):
        raise ValueError(f"Expected {len(expected)} output bytes, got {len(actual)}")
    for offset, (want, got) in enumerate(zip(expected, actual)):
        if got != want:
            raise ValueError(f"Pixel {offset}: expected palette index {want}, got {got}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("oracle_library", "pixels_rgb", "palette_rgb", "candidate_indices"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        expected = indices(load(args.oracle_library), args.pixels_rgb.read_bytes(),
                           args.palette_rgb.read_bytes())
        compare(expected, args.candidate_indices.read_bytes())
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Exact index agreement for {len(expected)} pixels")


if __name__ == "__main__":
    main()
