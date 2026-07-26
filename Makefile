.PHONY: install test dry webui skill-link
install:
	pip install -e ".[dev]"
test:
	pytest -q
dry:
	python skills/nano-through.skill/scripts/run_dry_job.py
webui:
	python -m nano_through.webui.app
skill-link:
	bash scripts/install_skill.sh
