# Nothing here is compiled: the receiver is Python and a page of plain JavaScript and CSS. This is
# a front for deploy/deploy.sh and the tests, for hands that type "make" first. Everything it does
# is one line of its own, and docs/install.md is the account of what a deployment is.

.PHONY: help deb install deploy external test clean

help:
	@echo "make deb        build the Debian package; it lands next to this directory"
	@echo "make install    build it and install it on this machine, with its dependencies"
	@echo "make external   build and install the decoders that nobody packages (external/)"
	@echo "make test       run the receiver's tests"
	@echo "make clean      remove packages built here"
	@echo
	@echo "deploy/drivers.sh hackrf    what an SDR needs; --list, --check"
	@echo "deploy/settings.sh save     a receiver's settings, to take to another machine"
	@echo
	@echo "An installation, and every deployment after a pull, is 'make install' or"
	@echo "deploy/deploy.sh itself, which takes the options. See docs/install.md."

deb:
	deploy/deploy.sh --build-only

install:
	deploy/deploy.sh

deploy: install

external:
	external/manage.py install --all

test:
	python3 -m unittest discover -s test -t .

clean:
	rm -f ../openwebrx_*.deb ../openwebrx_*.buildinfo ../openwebrx_*.changes
