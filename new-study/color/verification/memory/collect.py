"""Build the RSS probe locally and sample each frozen method once."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURE = "chelsea"
METHODS = ("angular", "published", "rival", "indexed", "prune", "oracle")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path, expected):
    actual = digest(path)
    if actual != expected:
        raise ValueError(f"{path}: expected {expected}, got {actual}")
    return actual


def main():
    selection = sys.argv[1:]
    if selection not in ([], ["lookup"]):
        raise SystemExit("Usage: collect.py [lookup]")
    methods = selection or METHODS
    pins = json.loads((ROOT / "confirmation/freeze.json").read_text())["sha256"]
    for path, expected in pins.items():
        verify(ROOT / path, expected)
    fixtures = json.loads((ROOT / "data/manifest.json").read_text())["fixtures"]
    fixture = next(row for row in fixtures if row["id"] == FIXTURE and row["split"] == "heldout")
    pixels, palette = (ROOT / "data" / fixture[f"{key}_rgb"] for key in ("image", "palette"))
    image_hash = verify(pixels, fixture["image_sha256"])
    palette_hash = verify(palette, fixture["palette_sha256"])
    evidence = ROOT / "confirmation/evidence"
    expected_indices = evidence / f"{FIXTURE}.idx"
    accuracy = json.loads((evidence / "accuracy.json").read_text())
    indices_hash = verify(expected_indices, accuracy[FIXTURE]["sha256"])
    raw = pixels.read_bytes()
    if len(raw) != 3 * 16384 or palette.stat().st_size != 3 * 128:
        raise ValueError("Probe constants must match fixture dimensions")

    # Keep compiler temporary files in the requested audit directory.
    with tempfile.TemporaryDirectory(dir=HERE) as work:
        probe = Path(work) / "rss"
        env = dict(os.environ, TMPDIR=work)
        flags = ["-DTABLE_CONTROL"] if selection else []
        subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                        *flags, str(HERE / "rss.c"), "-o", str(probe)], env=env, check=True)

        results = {}
        for name in methods:
            filename = {"published": "adapter.so", "lookup": "controls.so"}.get(name, f"{name}.so")
            lib = ROOT / "confirmation/build" / filename
            sample = json.loads(subprocess.check_output(
                [probe, lib, name, pixels, palette, expected_indices], text=True))
            results[name] = dict(sample, library_file_bytes=lib.stat().st_size,
                                 library_sha256=digest(lib))

    print(json.dumps(dict(
        host=platform.platform(), macos_build=subprocess.check_output(
            ["sw_vers", "-buildVersion"], text=True).strip(),
        page_bytes=os.sysconf("SC_PAGE_SIZE"), freeze_sha256=digest(ROOT / "confirmation/freeze.json"),
        verified_frozen_files=len(pins), fixture=FIXTURE, pixels=len(raw) // 3,
        palette_entries=palette.stat().st_size // 3, image_sha256=image_hash,
        palette_sha256=palette_hash, expected_indices_sha256=indices_hash,
        unique_rgb=len({raw[i:i + 3] for i in range(0, len(raw), 3)}),
        controls_source_sha256=digest(ROOT / "confirmation/controls.c") if selection else None,
        results=results), indent=2))


if __name__ == "__main__":
    main()
