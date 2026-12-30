CC = clang
PYTHON ?= python3
CFLAGS ?= -O3
STRICT = -std=c11 -Wall -Wextra -Werror -fPIC -fno-fast-math -ffp-contract=off

.PHONY: all check clean
all: librival.so

librival.so: rival.c rival.h
	$(CC) $(CPPFLAGS) $(CFLAGS) $(STRICT) -shared $(LDFLAGS) rival.c -lm -o $@

check: librival.so
	PYTHONDONTWRITEBYTECODE=1 $(PYTHON) validate.py ./librival.so

clean:
	rm -f librival.so
