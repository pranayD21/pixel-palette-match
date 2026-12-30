#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p confirmation/build
for spec in angular/angular solver/prune rival/rival index/indexed published/adapter oracle/oracle; do
  cc -O3 -fno-fast-math -ffp-contract=off -std=c11 -shared "$spec.c" -o "confirmation/build/${spec##*/}.so"
done
cc -std=c11 -O3 measurement/paired.c -o confirmation/build/paired
