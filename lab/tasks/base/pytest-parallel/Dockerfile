FROM oci.17166969.xyz/fleet/alpine@sha256:18e8d8bac0133eb0e38c6c29bf0ec278fab454b3af55de7326ef5b7afbddb793
COPY --from=oci.17166969.xyz/owned-tools@sha256:be78618c72ffc8bba93ab4cab1ed965372d6a58050f749af1258f486513c2021 /opt/laputa/cpython /opt/laputa/cpython
COPY --from=ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 /uv /usr/local/bin/uv
ENV PATH=/opt/laputa/cpython/bin:$PATH UV_PYTHON=/opt/laputa/cpython/bin/python3.15 UV_PYTHON_DOWNLOADS=never

WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src ./src
RUN uv sync --frozen
COPY tests ./tests
COPY benchmarks ./benchmarks
COPY Makefile ./

CMD ["sh", "-c", "uv run pytest tests/ -q --serial && uv run pytest tests/ -q --parallel-start-method=forkserver && uv run pytest tests/ -q --parallel-start-method=spawn"]
