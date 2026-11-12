# OpenThai 2.0 OCR Markdown (iapp/OpenThai2.0-OCR-Markdown) as an HTTP service.
# The model code and its 2.5 GB of weights are baked into the image at build
# time, so the container starts without network access.
FROM python:3.11-slim

# CPU wheels by default. For an NVIDIA GPU build with docker-compose.gpu.yml,
# which sets this to a CUDA index.
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
ARG MODEL_REPO=iapp/OpenThai2.0-OCR-Markdown
# Pinned so a rebuild always gets the same weights and the same remote code.
ARG MODEL_REVISION=7a153712e5b50fac7e4a9d42ccf9ec41fb4202f0

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MODEL_DIR=/opt/openthai-ocr \
    MODEL_NAME=${MODEL_REPO}

WORKDIR /app

# torch/torchvision versions are the ones the model's reference environment pins.
RUN pip install --index-url ${TORCH_INDEX_URL} torch==2.11.0 torchvision==0.26.0

# Model weights, tokenizer and NVIDIA's parsing code. Benchmarks, sample
# assets and the vLLM-only drafter are not needed to serve.
RUN pip install "huggingface_hub>=1.24.0,<2" && \
    hf download ${MODEL_REPO} --revision ${MODEL_REVISION} --local-dir ${MODEL_DIR} \
        --exclude "reference/*" --exclude "assets/*" --exclude "dflash2/*" \
        --exclude "model-cards/*" --exclude "tests/*" && \
    rm -rf ${MODEL_DIR}/.cache

# Installs the nemotron_parse package (page -> Markdown) and its pinned deps.
RUN pip install ${MODEL_DIR}

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY app.py .

RUN useradd -m -u 1000 appuser
USER appuser

# Everything is local; never call the Hugging Face Hub at runtime.
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

EXPOSE 8001

# Loading the model takes a while, longer on CPU.
HEALTHCHECK --interval=30s --timeout=10s --start-period=300s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')"

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8001"]
