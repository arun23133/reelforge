# ReelForge API + web demo. Zero Python dependencies, so the image is small.
FROM python:3.12-slim

WORKDIR /app
COPY reelforge/ ./reelforge/
COPY web/ ./web/
COPY examples/ ./examples/

RUN useradd --create-home reelforge && chown -R reelforge /app
USER reelforge

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["python", "-m", "reelforge.api", "--host", "0.0.0.0", "--port", "8000"]
