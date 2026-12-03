.PHONY: setup dev test lint fmt eval deploy
setup:  ; uv sync
dev:    ; uv run uvicorn app.main:app --reload
test:   ; uv run pytest -q
lint:   ; uv run ruff check . && uv run ruff format --check .
fmt:    ; uv run ruff format . && uv run ruff check --fix .
eval:   ; uv run python -m evals.run
deploy: ; gcloud run deploy $(notdir $(CURDIR)) --source . --region us-central1 --allow-unauthenticated