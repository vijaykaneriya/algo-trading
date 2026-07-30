# Development image — installs dependencies into the image, but runs
# against a bind-mounted copy of the source (see docker-compose.yml) so
# `--reload` picks up local edits without rebuilding the image.
FROM python:3.12-slim

WORKDIR /app

# Installed as its own layer, cached separately from source code, so
# editing application code never triggers a dependency reinstall.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000 --reload"]
