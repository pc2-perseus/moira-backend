FROM python:3.14-slim

# Install uv.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Install dbmate (the SQLite driver is included in the binary).
COPY --from=ghcr.io/amacneil/dbmate:2.37.0 /usr/local/bin/dbmate /usr/local/bin/dbmate

# Copy the application into the container.
COPY . /app
COPY --chmod=755 containerEntrypoint.sh /app/containerEntrypoint.sh

# Install the application dependencies.
WORKDIR /app
RUN uv sync --frozen --no-cache

ENV DATABASE_URL=sqlite:var/database.db

# Apply migrations before running the application.
ENTRYPOINT ["/app/containerEntrypoint.sh"]
# ROOT_PATH: prefix of a reverse proxy that strips it, e.g. /api. Empty without a prefix.
CMD ["/bin/sh", "-c", "exec /app/.venv/bin/fastapi run moira/main.py --port 9090 --host 0.0.0.0 --root-path \"${ROOT_PATH:-}\""]
