.PHONY: help install install-dev install-prod test clean run lint typecheck

help:
	@echo "Available commands:"
	@echo "  make install        Install production dependencies"
	@echo "  make install-dev    Install development dependencies"
	@echo "  make test           Run tests"
	@echo "  make lint           Run linter (ruff)"
	@echo "  make typecheck      Run type checker (mypy)"
	@echo "  make clean          Clean temporary files"
	@echo "  make run            Run main application"

install:
	pip install -r requirements/prod.txt

install-dev:
	pip install -r requirements/dev.txt

install-prod:
	pip install -r requirements/prod.txt

test:
	pytest tests/ -v --cov=src --cov-report=html

lint:
	ruff check src/

typecheck:
	mypy src/

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name "*.pyc" -exec rm -rf {} +
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf temp/
	rm -rf uploads/

run:
	python main.py $(ARGS)
