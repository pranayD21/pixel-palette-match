"""Convert an opaque RGB PNG to an indexed PNG using an ordered hex palette."""
import argparse
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "new-study/color/application"))
from remap import load, remap


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("palette", type=Path, help="one RRGGBB or #RRGGBB color per line")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    colors = bytearray()
    for line_number, line in enumerate(args.palette.read_text().splitlines(), 1):
        color = line.strip().removeprefix("#")
        if not line.strip():
            continue
        if len(color) != 6 or any(c not in "0123456789abcdefABCDEF" for c in color):
            parser.error(f"expected a six-digit RGB color on line {line_number}")
        colors.extend(bytes.fromhex(color))
    if not 6 <= len(colors) <= 768:
        parser.error("supply between 2 and 256 colors")
    library = root / "build/palette.so"
    if not library.exists():
        parser.error("build the matcher with make first")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "palette.rgb"
        path.write_bytes(colors)
        remap(load(library, "angular"), args.image, path, args.output)


if __name__ == "__main__":
    main()
