"""Build or check the frozen RGB8 corpus using only vendored sources."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sha256(payload):
    return hashlib.sha256(payload).hexdigest()


def checked_bytes(path, digest):
    payload = path.read_bytes()
    if sha256(payload) != digest:
        raise ValueError(f"SHA-256 mismatch: {path}")
    return payload


def rgb_image(path, width, height):
    from PIL import Image

    with Image.open(path) as source:
        if source.format != "PNG" or source.convert("RGBA").getchannel("A").getextrema() != (255, 255):
            raise ValueError(f"Expected an opaque PNG: {path}")
        image = source.convert("RGB")
        side = min(image.size)
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        pixels = image.load()
        xs = [left + (2 * x + 1) * side // (2 * width) for x in range(width)]
        ys = [top + (2 * y + 1) * side // (2 * height) for y in range(height)]
        return bytes(channel for y in ys for x in xs for channel in pixels[x, y])


def rgb_palette(source, count):
    rows = re.findall(rb"^[ \t]*(\d+)[ \t]+(\d+)[ \t]+(\d+)(?=\s|$)", source, re.M)
    colors = list(dict.fromkeys(bytes(map(int, row)) for row in rows))
    if len(colors) < count:
        raise ValueError(f"Palette has fewer than {count} distinct RGB entries")
    indices = [(2 * i + 1) * len(colors) // (2 * count) for i in range(count)]
    return b"".join(colors[i] for i in indices)


def stress_image(count, period):
    # Odd multiplier permutes the 24-bit RGB domain, with a fixed offset.
    return b"".join(((0x9E3779 * (i % period) + 0x314159) & 0xFFFFFF).to_bytes(3, "big")
                    for i in range(count))


def distinct_rgb(payload):
    return {payload[i:i + 3] for i in range(0, len(payload), 3)}


def build(row, sources, verify_outputs):
    split, name = row["split"], row["id"]
    width, height = row["width"], row["height"]
    palette = rgb_palette(sources[row["palette_source"]], row["palette_colors"])
    if split == "stress":
        image = stress_image(width * height, row["period"])
    else:
        image = rgb_image(ROOT / row["image_source"], width, height)
    unique = len(distinct_rgb(image))
    if unique != row["unique_image_colors"]:
        raise ValueError(f"{name}: expected {row['unique_image_colors']} unique pixels, got {unique}")

    for kind, payload in (("image", image), ("palette", palette)):
        path = ROOT / row[f"{kind}_rgb"]
        digest = row[f"{kind}_sha256"]
        if sha256(payload) != digest:
            raise ValueError(f"Replay mismatch: {path}")
        if verify_outputs:
            checked_bytes(path, digest)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(payload)
    return frozenset(distinct_rgb(palette))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="restore RGB files from pinned sources")
    args = parser.parse_args()
    manifest = json.loads((ROOT / "manifest.json").read_text())
    sources = {path: checked_bytes(ROOT / path, entry["sha256"])
               for path, entry in manifest["sources"].items()}
    real_palettes = set()
    for row in manifest["fixtures"]:
        palette = build(row, sources, not args.write)
        if row["split"] != "stress":
            if palette in real_palettes:
                raise ValueError(f"Palette color set reused by {row['id']}")
            real_palettes.add(palette)
        print(f"{row['split']:7} {row['id']:23} {row['unique_image_colors']:5} unique pixels, "
              f"{row['palette_colors']:3} palette colors")


if __name__ == "__main__":
    main()
