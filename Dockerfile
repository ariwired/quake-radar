FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
RUN useradd --create-home app
USER app
EXPOSE 5000
CMD ["sh", "-c", "exec uvicorn quakeradar.main:app --host 0.0.0.0 --port ${PORT:-5000} --timeout-graceful-shutdown 5"]
