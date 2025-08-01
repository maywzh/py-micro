# Makefile for py-micro development

.PHONY: help install install-dev test test-cov lint format clean build upload docs serve-docs

# Default target
help:
	@echo "Available targets:"
	@echo "  install      - Install py-micro in development mode"
	@echo "  install-dev  - Install with development dependencies"
	@echo "  test         - Run tests"
	@echo "  test-cov     - Run tests with coverage"
	@echo "  lint         - Run linting (flake8, mypy)"
	@echo "  format       - Format code with black"
	@echo "  clean        - Clean build artifacts"
	@echo "  build        - Build distribution packages"
	@echo "  upload       - Upload to PyPI"
	@echo "  docs         - Build documentation"
	@echo "  serve-docs   - Serve documentation locally"
	@echo "  example      - Run complete example"

# Installation
install:
	pip install -e .

install-dev:
	pip install -e ".[dev,all]"

install-all:
	pip install -e ".[all]"

# Testing
test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=py_micro --cov-report=html --cov-report=term

test-integration:
	pytest tests/ -v -m integration

# Code quality
lint:
	flake8 py_micro/ tests/
	mypy py_micro/

format:
	black py_micro/ tests/ examples/

format-check:
	black --check py_micro/ tests/ examples/

# Build and distribution
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

build: clean
	python setup.py sdist bdist_wheel

upload: build
	twine upload dist/*

upload-test: build
	twine upload --repository testpypi dist/*

# Documentation
docs:
	cd docs && make html

serve-docs:
	cd docs/_build/html && python -m http.server 8000

# Examples
example:
	python examples/complete_example.py

example-grpc:
	python examples/grpc_service.py

# Development helpers
dev-setup: install-dev
	@echo "Development environment setup complete!"
	@echo "Run 'make test' to verify installation"

check: format-check lint test
	@echo "All checks passed!"

# Docker targets
docker-build:
	docker build -t py-micro .

docker-run:
	docker run -it --rm py-micro

# Service management (for development)
start-consul:
	docker run -d --name consul -p 8500:8500 consul:latest

stop-consul:
	docker stop consul && docker rm consul

start-nats:
	docker run -d --name nats -p 4222:4222 nats:latest

stop-nats:
	docker stop nats && docker rm nats

start-jaeger:
	docker run -d --name jaeger \
		-p 16686:16686 \
		-p 14268:14268 \
		jaegertracing/all-in-one:latest

stop-jaeger:
	docker stop jaeger && docker rm jaeger

start-services: start-consul start-nats start-jaeger
	@echo "All development services started"
	@echo "Consul UI: http://localhost:8500"
	@echo "Jaeger UI: http://localhost:16686"

stop-services: stop-consul stop-nats stop-jaeger
	@echo "All development services stopped"

# Performance testing
benchmark:
	python -m pytest tests/benchmark/ -v

profile:
	python -m cProfile -o profile.stats examples/complete_example.py
	@echo "Profile saved to profile.stats"

# Release helpers
version-patch:
	bump2version patch

version-minor:
	bump2version minor

version-major:
	bump2version major

release: check build upload
	@echo "Release complete!"