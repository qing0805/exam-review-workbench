.PHONY: install build run test clean

install:
	python3 -m pip install -r requirements.txt

build:
	python3 build.py

run:
	./run.sh

test:
	python3 tests/test_smoke.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache
	find . -name '*.pyc' -delete
