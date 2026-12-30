FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY src ./src
RUN pip install --no-cache-dir -c requirements.lock ".[postgres]"
COPY configs ./configs
RUN useradd --uid 10001 pbmm && mkdir -p storage models && chown pbmm storage
USER pbmm
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["uvicorn", "pbmm.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
