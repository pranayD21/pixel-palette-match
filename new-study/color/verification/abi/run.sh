#!/bin/sh
set -eu
cd "$(dirname "$0")"

build=$(mktemp -d "$PWD/.build.XXXXXX")
trap 'rm -rf "$build"' EXIT
trap 'exit 1' HUP INT TERM
cc=${CC:-cc}

"$cc" -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off \
    test_angular.c ../../angular/angular.c ../../oracle/oracle.c -lm -o "$build/abi"
"$build/abi"

"$cc" -std=c11 -O1 -g -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off \
    -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer \
    test_angular.c ../../angular/angular.c ../../oracle/oracle.c -lm -o "$build/abi-sanitized"
"$build/abi-sanitized"
