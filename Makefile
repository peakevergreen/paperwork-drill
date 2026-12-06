PYTHON ?= python3
.DEFAULT_GOAL := help

.PHONY: help list prompts test lint
help:
	@printf '%s\n' 'make list     List the 48 test images' 'make prompts  Print the two prompts the models get' 'make test     Run the tests' 'make lint     Run Ruff (install ruff first)'

list:
	$(PYTHON) -m paperworkdrill list

prompts:
	$(PYTHON) -m paperworkdrill prompts

test:
	$(PYTHON) -m unittest discover -s tests -v

lint:
	ruff check .
