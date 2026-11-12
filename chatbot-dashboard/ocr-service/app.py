"""
OpenThai 2.0 OCR Markdown service.

Wraps iapp/OpenThai2.0-OCR-Markdown (a Thai fine-tune of NVIDIA Nemotron 3.5
Parse) behind a small HTTP API so the RAG backend does not need PyTorch.

    GET  /health  -> 200 once the model is loaded, 503 while it loads or if it failed
    POST /ocr     -> multipart "file" (one page image) -> {"markdown": ...}

The model runs through Transformers on an NVIDIA GPU when one is visible to
the container, otherwise on the CPU (much slower). Loading and decoding follow
iApp's guide: https://iapp.co.th/blog/openthai2p0-ocr-how-to-run
"""

import asyncio
import io
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("thai_ocr")

MODEL_DIR = os.environ.get("MODEL_DIR", "/opt/openthai-ocr")
MODEL_NAME = os.environ.get("MODEL_NAME", "iapp/OpenThai2.0-OCR-Markdown")
# "auto" picks cuda when available, else cpu. Set "cpu" to keep the GPU free.
OCR_DEVICE = os.environ.get("OCR_DEVICE", "auto").lower()
MAX_UPLOAD_BYTES = int(os.environ.get("OCR_MAX_UPLOAD_MB", "50")) * 1024 * 1024

_state = {"status": "loading", "device": None, "error": None}
_parser = None


def _load_parser():
    """Load the model once. Mirrors local_parser() in iApp's ocr_markdown.py."""
    import torch
    from nemotron_parse.inference import (
        DocumentParser,
        GenerationSettings,
        TransformersBackend,
    )
    from transformers import AutoModel, AutoProcessor

    if OCR_DEVICE == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = OCR_DEVICE
    dtype = torch.bfloat16 if device.startswith("cuda") else torch.float32

    logger.info("Loading %s from %s on %s ...", MODEL_NAME, MODEL_DIR, device)
    started = time.perf_counter()
    model = (
        AutoModel.from_pretrained(MODEL_DIR, trust_remote_code=True, dtype=dtype)
        .to(device)
        .eval()
    )
    processor = AutoProcessor.from_pretrained(MODEL_DIR, trust_remote_code=True)

    class Backend(TransformersBackend):
        # A vLLM server reads the prompt after a new line; send the same tokens here.
        def __call__(self, image, *, prompt, **kwargs):
            return super().__call__(image, prompt="\n" + prompt, **kwargs)

    # Greedy decoding (temperature 0), as the guide recommends outside vLLM.
    parser = DocumentParser(
        backend=Backend(model, processor),
        fullpage=GenerationSettings(temperature=0),
    )
    logger.info("Model ready on %s in %.1f s", device, time.perf_counter() - started)
    return parser, device


async def _load_in_background():
    global _parser
    try:
        _parser, device = await asyncio.to_thread(_load_parser)
        _state.update(status="ready", device=device)
    except Exception as exc:  # keep serving /health so the cause is visible
        logger.exception("Model failed to load")
        _state.update(status="error", error=f"{type(exc).__name__}: {exc}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(_load_in_background())
    yield
    task.cancel()


app = FastAPI(title="OpenThai 2.0 OCR Markdown", version="1.0.0", lifespan=lifespan)


def _status_body():
    return {"model": MODEL_NAME, **_state}


@app.get("/health")
async def health():
    if _state["status"] != "ready":
        raise HTTPException(status_code=503, detail=_status_body())
    return _status_body()


def _parse_page(data: bytes):
    from nemotron_parse.inference import GenerationError

    with Image.open(io.BytesIO(data)) as source:
        image = source.convert("RGB")
    started = time.perf_counter()
    try:
        document = _parser.parse(image, mode="single")
    except GenerationError as exc:
        # The page was cut off at the token limit (usually a repetition loop).
        # Its partial text is unreliable, so report the page as unread.
        raise HTTPException(
            status_code=422,
            detail=f"Page could not be read completely ({exc})",
        ) from exc
    seconds = time.perf_counter() - started
    markdown = document.get("markdown") or ""
    logger.info(
        "Read %dx%d page: %d chars in %.1f s",
        image.width, image.height, len(markdown), seconds,
    )
    return {
        "markdown": markdown,
        "blocks": len(document.get("blocks") or []),
        "width": image.width,
        "height": image.height,
        "seconds": round(seconds, 2),
        "device": _state["device"],
        "model": MODEL_NAME,
    }


@app.post("/ocr")
async def ocr(file: UploadFile = File(...)):
    """Read one page image (PNG, JPG, WebP, ...) into Markdown; tables come out as HTML."""
    if _state["status"] != "ready":
        raise HTTPException(status_code=503, detail=_status_body())

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image is too large")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Not a readable image: {exc}") from exc

    # The model is not thread-safe; TransformersBackend serialises calls itself.
    return await asyncio.to_thread(_parse_page, data)
