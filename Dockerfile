FROM python:3.14-slim

# Copy uv binary from official image (lightweight install)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy dependency files first to leverage Docker layer caching.
# As long as pyproject.toml and uv.lock are unchanged, this layer is reused.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy source code (changes here won't invalidate the dependency cache)
COPY main.py ./
RUN uv sync --frozen --no-dev

# Port used in SSE mode
EXPOSE 8000

# Default to stdio; override with -e MCP_TRANSPORT=sse at runtime
ENV MCP_TRANSPORT=stdio
ENV SEARXNG_URL=http://searxng:8080
ENV SEARCH_PROVIDER=searxng

ENTRYPOINT ["uv", "run", "python", "main.py"]
