#!/bin/sh
set -eu
cd "$(dirname "$0")"
oracle_tmp=$(mktemp -d)
trap 'python3 -c "import shutil, sys; shutil.rmtree(sys.argv[1])" "$oracle_tmp"' EXIT
curl -fsSL https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt -o "$oracle_tmp/sharma.txt"
"${CC:-cc}" -std=c99 -O2 -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror \
    -DORACLE_VALIDATE -fPIC -shared oracle.c -lm -o "$oracle_tmp/oracle.so"
PYTHONDONTWRITEBYTECODE=1 "${PYTHON:-python3}" validate.py "$oracle_tmp/oracle.so" "$oracle_tmp/sharma.txt"
