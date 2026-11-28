FROM public.ecr.aws/docker/library/python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-base', revision='ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66', allow_patterns=['config.json','model.bin','tokenizer.json','vocabulary.txt'], local_dir='/opt/whisper')"
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('sulabhkatiyar/indic-tiny-tts-english', revision='eea5d4a578c0f18173825a037487cf9c47ed4247', allow_patterns=['config.json','onnx/*','indic_tiny_tts/*','LICENSE.md'], local_dir='/opt/indic-voice')"
COPY app/ app/
RUN useradd --system --no-create-home thali
USER thali
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/health', timeout=3).close()"]
CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "3000", "--log-level", "warning"]
