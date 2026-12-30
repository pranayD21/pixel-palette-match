#!/bin/sh
set -eu
cd "$(dirname "$0")"
color_tmp=$(mktemp -d)
trap 'python3 -c "import shutil, sys; shutil.rmtree(sys.argv[1])" "$color_tmp"' EXIT
curl -fsSL https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt -o "$color_tmp/sharma.txt"
printf '%s  %s\n' 44aebb39107128328add54fbef5ac8ee89909e50508f448a1580adea2058a4b8 "$color_tmp/sharma.txt" | shasum -a 256 -c - >&2
curl -fsSL https://raw.githubusercontent.com/michel-leonard/ciede2000-color-matching/83cdecfecbca40e74caceb6b311a846ef0296f7a/ciede-2000.c -o "$color_tmp/reference.c"
python3 - "$color_tmp/reference.c" <<'PY'
from pathlib import Path
import sys

path = Path(sys.argv[1])
source = path.read_text().split("// Compilation is done using GCC or CLang")[0]
old = "h_m += (M_PI < n) * M_PI;"
assert source.count(old) == 1
path.write_text(source.replace(old, "h_m += (M_PI < n) * ((h_m < M_PI) - (M_PI <= h_m)) * M_PI;")
                + "\ndouble reference(double l1, double a1, double b1, double l2, double a2, double b2) {\n"
                  "    return ciede_2000(l1, a1, b1, l2, a2, b2);\n}\n")
PY
cc -std=c99 -O3 -ffp-contract=off -fPIC -shared "$color_tmp/reference.c" -lm -o "$color_tmp/reference.so"
python3 probe.py "$color_tmp/sharma.txt" "$color_tmp/reference.so"
