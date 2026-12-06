.PHONY: setup dev test lint fmt eval deploy
setup:  ; uv sync
test:   ; uv run pytest -q
lint:   ; uv run ruff check . && uv run ruff format --check .
fmt:    ; uv run ruff format . && uv run ruff check --fix .
eval:   ; uv run python -m evals.run