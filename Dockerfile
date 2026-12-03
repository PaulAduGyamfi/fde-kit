FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN useradd --create-home appuser
WORKDIR /srv
RUN chown appuser:appuser /srv
USER appuser
COPY --chown=appuser:appuser pyproject.toml uv.lock README.md ./
COPY --chown=appuser:appuser src ./src
COPY --chown=appuser:appuser prompts ./prompts
RUN uv sync --locked --no-dev
EXPOSE 8080
CMD ["/srv/.venv/bin/python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
