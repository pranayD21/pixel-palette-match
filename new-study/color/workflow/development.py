"""Public development comparison for the unmodified image-q remapper."""
import json
from itertools import product
from pathlib import Path
from random import Random
from subprocess import check_output
import sys

from importlib.util import module_from_spec, spec_from_file_location

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("gen1", HERE / "../../gen1/color/probe.py")
gen1 = module_from_spec(spec)
spec.loader.exec_module(gen1)


def triplet(lab):
    return tuple(lab[channel] for channel in ("L", "a", "b"))


def winner(query, palette):
    return min(range(len(palette)), key=lambda i: gen1.score(query, palette[i]))


def evaluate(data, colors):
    native_labs = list(map(triplet, data["paletteLab"]))
    gen1_labs = list(map(gen1.lab, colors))
    groups = {}
    for name, rows in data["groups"].items():
        same_lab_misses = 0
        different_lab_misses = []
        for row in rows:
            native = row["native"]
            same_lab_misses += native != winner(triplet(row["lab"]), native_labs)
            gen1_index = winner(gen1.lab(row["rgb"]), gen1_labs)
            if native != gen1_index:
                different_lab_misses.append({
                    "rgb": row["rgb"],
                    "image_q_slot": native,
                    "gen1_slot": gen1_index,
                })
        groups[name] = {
            "queries": len(rows),
            "native_vs_gen1_score_on_native_lab": same_lab_misses,
            "native_vs_full_gen1": len(different_lab_misses),
            "first_disagreement": next(iter(different_lab_misses), None),
        }
    sharma_misses = []
    for i, entry in enumerate(data["sharma"], start=1):
        row = entry["row"]
        expected = row[6]
        assert abs(gen1.score(row[:3], row[3:6]) - expected) < 5e-5
        if abs(entry["native"] - expected) >= 5e-5:
            sharma_misses.append({"row": i, "expected": expected, "native": round(entry["native"], 9)})
    return {"image": data["image"], "groups": groups, "sharma_fixture_misses": sharma_misses}


def main():
    image_path, sharma_path, canvases_path, workdir = map(Path, sys.argv[1:])
    workdir = workdir.resolve()
    rng = Random(20261229)
    uniform = [tuple(rng.randrange(256) for _ in range(3)) for _ in range(2048)]
    canvas = json.loads(canvases_path.read_text())["0"]
    palettes = {
        "xterm_16_to_255": gen1.PALETTE,
        "pixworld_canvas_0": canvas["colors"][canvas["cli"]:],
    }
    report = {}
    for name, colors in palettes.items():
        groups = {
            "uniform_rgb": uniform,
            "neutral_axis": [(g, g, g) for g in range(256)],
            "palette_exact": colors,
            "palette_jitter": [tuple(max(0, min(255, v + rng.randint(-12, 12))) for v in rgb)
                               for rgb in colors],
        }
        if name.startswith("xterm"):
            groups["cube_axis_midpoints"] = [
                (a, b, (c + d) // 2)
                for a, b in product(gen1.LEVELS, repeat=2)
                for c, d in zip(gen1.LEVELS, gen1.LEVELS[1:])
            ]
        fixture = workdir / "queries.json"
        fixture.write_text(json.dumps({"colors": colors, "groups": groups}))
        output = workdir / (name + ".png")
        data = json.loads(check_output(["node", HERE / "check.cjs", image_path,
                                        sharma_path, fixture, output]))
        report[name] = evaluate(data, colors)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
