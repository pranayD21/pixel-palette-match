#!/bin/sh
set -eu
cd "$(dirname "$0")"
workflow_tmp=$(mktemp -d)
trap 'rm -rf "$workflow_tmp"' EXIT
fetch() {
    curl -fsSL "$1" -o "$workflow_tmp/$2"
    printf '%s  %s\n' "$3" "$workflow_tmp/$2" | shasum -a 256 -c - >&2
}
fetch https://r0k.us/graphics/kodak/kodak/kodim23.png kodim23.png \
    e3111a2fd4da24af15d6459ef9eacfe54106b38e27b4a21821b75c3f5d2d5baf
fetch https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt sharma.txt \
    44aebb39107128328add54fbef5ac8ee89909e50508f448a1580adea2058a4b8
fetch https://raw.githubusercontent.com/TimaPis/pixworld/be1584c0234b93d59afd19e6f237c7e7f5784355/src/canvases.json canvases.json \
    d3e623b12451ab4c323b097d46205e0bf672d8b6312ee6ff2101c0ae2bf02784
npm ci --ignore-scripts --no-audit --no-fund >&2
python3 -B development.py "$workflow_tmp/kodim23.png" "$workflow_tmp/sharma.txt" \
    "$workflow_tmp/canvases.json" "$workflow_tmp"
