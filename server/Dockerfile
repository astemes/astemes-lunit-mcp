# Runs the server's Python tests on Linux. They need no LabVIEW.
#   docker build -t lunit-mcp-tests server
#   docker run --rm -v "${PWD}:/repo:ro" -e LUNIT_MCP_REPO=/repo lunit-mcp-tests
# Without the mounted repository, tests/test_repo.py is skipped.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=0 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Dependencies first, so this layer is cached while only the code changes.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY README.md ./
COPY src ./src
COPY tests ./tests
RUN uv sync --frozen

CMD ["uv", "run", "--frozen", "--with", "pytest", "pytest", "-q", "tests"]
