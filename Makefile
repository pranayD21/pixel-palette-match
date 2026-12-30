CC ?= cc
COLOR = new-study/color
LIB = build/palette.so

$(LIB): $(COLOR)/angular/angular.c $(COLOR)/angular/rotation.inc $(COLOR)/solver/prune.c $(COLOR)/solver/prune.h
	mkdir -p build
	$(CC) -std=c11 -O3 -fPIC -shared -fno-fast-math -ffp-contract=off $(COLOR)/angular/angular.c -lm -o $@

.PHONY: check
check: $(LIB)
	python3 $(COLOR)/application/check.py $(LIB) angular
