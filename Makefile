PREFIX ?= $(HOME)/.local
LIB := $(DESTDIR)$(PREFIX)/lib/port-medium
BIN := $(DESTDIR)$(PREFIX)/bin
MAN := $(DESTDIR)$(PREFIX)/share/man
COMP := $(DESTDIR)$(PREFIX)/share/bash-completion/completions
MODULES := $(notdir $(wildcard port_medium/*.py))

.PHONY: install uninstall test lint demo

# your own ~/.local by default: the medium works without root. only `name` asks for sudo, and only for one file.
# -B: python leaves no __pycache__ behind in the install dir, so uninstall has nothing unexpected to find.
install:
	install -d $(LIB)/port_medium $(BIN) $(MAN)/man1 $(MAN)/tr/man1 $(COMP)
	install -m644 port_medium/*.py $(LIB)/port_medium/
	printf '#!/bin/sh\nPYTHONPATH="%s$${PYTHONPATH:+:$$PYTHONPATH}" exec python3 -B -m port_medium "$$@"\n' \
		"$(PREFIX)/lib/port-medium" > $(BIN)/port-medium
	chmod 755 $(BIN)/port-medium
	ln -sf port-medium $(BIN)/medium
	gzip -9nc man/port-medium.1 > $(MAN)/man1/port-medium.1.gz
	gzip -9nc man/tr/port-medium.1 > $(MAN)/tr/man1/port-medium.1.gz
	install -m644 completion/port-medium.bash $(COMP)/port-medium
	ln -sf port-medium $(COMP)/medium

# removes only what it installed, one file at a time
uninstall:
	rm -f $(addprefix $(LIB)/port_medium/,$(MODULES))
	-rmdir $(LIB)/port_medium $(LIB)
	rm -f $(BIN)/port-medium $(BIN)/medium
	rm -f $(MAN)/man1/port-medium.1.gz $(MAN)/tr/man1/port-medium.1.gz
	rm -f $(COMP)/port-medium $(COMP)/medium

test:
	python3 -m unittest discover -s tests -t . -v

lint:
	python3 -m pyflakes port_medium tests
	bash -n completion/port-medium.bash
	LC_ALL=C.UTF-8 MANWIDTH=80 man --warnings -l man/port-medium.1 >/dev/null
	LC_ALL=C.UTF-8 MANWIDTH=80 man --warnings -l man/tr/port-medium.1 >/dev/null

# needs vhs (https://github.com/charmbracelet/vhs). the boards are fake, the gif is real.
demo:
	vhs docs/demo.tape
