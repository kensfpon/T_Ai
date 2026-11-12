"""
OCR Service
Development Comment: Provides OCR text extraction from images and scanned PDFs.

Engines (settings.ocr_engine):
- "openthai" (default): iApp OpenThai 2.0 OCR Markdown, served by the thai_ocr
  container (see ../ocr-service). Each page is sent over HTTP and comes back as
  Markdown, with tables as HTML so merged cells survive.
- "easyocr": the in-process EasyOCR reader (needs `pip install easyocr`).

When the OpenThai service cannot be reached and EasyOCR is installed, EasyOCR is
used instead and the reason is recorded in the metadata.

PDF pages are rendered with PyMuPDF.
Supports: JPG, PNG, JPEG, BMP, TIFF, WebP, GIF and scanned PDF files.
Language support: Thai (th) + English (en).
"""

import asyncio
import io
import logging
import re
from pathlib import Path
from typing import Optional, Tuple

import httpx

from config import settings

logger = logging.getLogger(__name__)

OPENTHAI_ENGINE = "openthai2.0-ocr-markdown"


class OCRError(RuntimeError):
    """OCR could not produce text for a document."""


class OCRUnavailableError(OCRError):
    """The OpenThai OCR service is not reachable or its model is not loaded."""


class OCRPageError(OCRError):
    """One page could not be read (for example, cut off at the token limit)."""


# The model writes sara am as its two parts, nikhahit + sara aa (U+0E4D U+0E32),
# sometimes with a tone mark on either side of the nikhahit. Typed Thai uses
# the single character U+0E33, so join them or searches for words such as
# "บำรุง" would not match the OCR text.
_SARA_AM_PARTS = re.compile("([\u0e48-\u0e4b]?)\u0e4d([\u0e48-\u0e4b]?)\u0e32")


def normalize_thai(text: str) -> str:
    """Rewrite decomposed sara am as U+0E33, keeping any tone mark before it."""
    return _SARA_AM_PARTS.sub(lambda m: m.group(1) + m.group(2) + "\u0e33", text)


# ---------------------------------------------------------------------- #
#  Rendering helpers (blocking; run in an executor)                       #
# ---------------------------------------------------------------------- #

def _image_file_to_png(file_path: str) -> Tuple[bytes, dict]:
    """Load any supported image and re-encode it as an RGB PNG."""
    from PIL import Image

    with Image.open(file_path) as img:
        info = {
            "width": img.width,
            "height": img.height,
            "format": img.format or "UNKNOWN",
        }
        buffer = io.BytesIO()
        img.convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue(), info


def _pdf_page_count(file_path: str) -> int:
    import pymupdf

    with pymupdf.open(file_path) as doc:
        return len(doc)


def _render_pdf_page(file_path: str, page_index: int, dpi: int) -> bytes:
    """Render one PDF page to PNG bytes."""
    import pymupdf

    zoom = dpi / 72.0  # 72 DPI is the PDF base resolution
    with pymupdf.open(file_path) as doc:
        pix = doc[page_index].get_pixmap(
            matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB, alpha=False
        )
        return pix.tobytes("png")


# ---------------------------------------------------------------------- #
#  OpenThai 2.0 OCR Markdown (HTTP)                                       #
# ---------------------------------------------------------------------- #

_CONNECT_ATTEMPTS = 3
_CONNECT_RETRY_SECONDS = 2.0
_LOADING_POLL_SECONDS = 5.0


def _openthai_client() -> httpx.AsyncClient:
    # A page takes seconds on a GPU and minutes on a CPU, and requests queue
    # behind one another inside the service, so the read timeout is generous.
    return httpx.AsyncClient(
        base_url=settings.openthai_ocr_url.rstrip("/"),
        timeout=httpx.Timeout(float(settings.ocr_timeout_seconds), connect=10.0),
    )


def _error_detail(response: httpx.Response):
    try:
        return response.json().get("detail")
    except Exception:
        return response.text[:300]


async def _openthai_read_page(client: httpx.AsyncClient, png: bytes) -> dict:
    """Send one page image to the OCR service; returns its JSON reply."""
    loop = asyncio.get_running_loop()
    loading_deadline = loop.time() + settings.ocr_startup_wait_seconds
    connect_failures = 0

    while True:
        try:
            response = await client.post(
                "/ocr", files={"file": ("page.png", png, "image/png")}
            )
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            connect_failures += 1
            if connect_failures >= _CONNECT_ATTEMPTS:
                raise OCRUnavailableError(
                    f"OpenThai OCR service is not reachable at "
                    f"{settings.openthai_ocr_url} ({exc.__class__.__name__})"
                ) from exc
            await asyncio.sleep(_CONNECT_RETRY_SECONDS)
            continue
        except httpx.TimeoutException as exc:
            raise OCRError(
                f"OpenThai OCR timed out after {settings.ocr_timeout_seconds} s"
            ) from exc
        except httpx.HTTPError as exc:
            raise OCRUnavailableError(f"OpenThai OCR request failed: {exc}") from exc

        if response.status_code == 503:
            # The service is up but its model is still loading (or failed to).
            detail = _error_detail(response)
            if isinstance(detail, dict) and detail.get("status") == "error":
                raise OCRUnavailableError(
                    f"OpenThai OCR model failed to load: {detail.get('error')}"
                )
            if loop.time() >= loading_deadline:
                raise OCRUnavailableError(
                    "OpenThai OCR model was still loading after "
                    f"{settings.ocr_startup_wait_seconds} s"
                )
            logger.info("OpenThai OCR model is still loading; waiting...")
            await asyncio.sleep(_LOADING_POLL_SECONDS)
            continue

        if response.status_code == 422:
            raise OCRPageError(str(_error_detail(response)))
        if response.status_code >= 400:
            raise OCRError(
                f"OpenThai OCR returned HTTP {response.status_code}: "
                f"{_error_detail(response)}"
            )
        return response.json()


async def _openthai_image(file_path: str) -> Tuple[str, dict]:
    loop = asyncio.get_running_loop()
    png, info = await loop.run_in_executor(None, _image_file_to_png, file_path)
    async with _openthai_client() as client:
        result = await _openthai_read_page(client, png)

    text = normalize_thai(result.get("markdown") or "").strip()
    metadata = {
        **info,
        "ocr_engine": OPENTHAI_ENGINE,
        "ocr_model": result.get("model") or "iapp/OpenThai2.0-OCR-Markdown",
        "ocr_device": result.get("device") or "unknown",
        "ocr_seconds": result.get("seconds") or 0.0,
        "output_format": "markdown",
        "languages": "th,en",
    }
    logger.info(f"OpenThai OCR image '{file_path}': {len(text)} chars extracted.")
    return text, metadata


async def _openthai_pdf(
    file_path: str, dpi: int, max_pages: Optional[int]
) -> Tuple[str, dict]:
    loop = asyncio.get_running_loop()
    page_count = await loop.run_in_executor(None, _pdf_page_count, file_path)
    pages_to_process = min(page_count, max_pages) if max_pages else page_count

    parts = []
    failed_pages = []
    seconds = 0.0
    device = "unknown"
    model = "iapp/OpenThai2.0-OCR-Markdown"

    async with _openthai_client() as client:
        for index in range(pages_to_process):
            png = await loop.run_in_executor(
                None, _render_pdf_page, file_path, index, dpi
            )
            try:
                result = await _openthai_read_page(client, png)
            except OCRPageError as exc:
                failed_pages.append(index + 1)
                logger.warning(f"OpenThai OCR could not read page {index + 1}: {exc}")
                continue

            page_text = normalize_thai(result.get("markdown") or "").strip()
            seconds += result.get("seconds") or 0.0
            device = result.get("device") or device
            model = result.get("model") or model
            if page_text:
                parts.append(f"--- Page {index + 1} ---\n{page_text}")
            logger.info(
                f"OpenThai OCR PDF page {index + 1}/{pages_to_process}: "
                f"{len(page_text)} chars."
            )

    if pages_to_process and len(failed_pages) == pages_to_process:
        raise OCRError(
            f"OpenThai OCR could not read any of the {pages_to_process} pages"
        )

    full_text = "\n\n".join(parts)
    metadata = {
        "page_count": page_count,
        "pages_processed": pages_to_process,
        "pages_failed": len(failed_pages),
        "ocr_engine": OPENTHAI_ENGINE,
        "ocr_model": model,
        "ocr_device": device,
        "ocr_seconds": round(seconds, 2),
        "output_format": "markdown",
        "dpi": dpi,
        "languages": "th,en",
    }
    if failed_pages:
        metadata["failed_pages"] = ",".join(str(p) for p in failed_pages)
    logger.info(
        f"OpenThai OCR scanned PDF '{file_path}': {len(full_text)} chars "
        f"from {pages_to_process} pages ({len(failed_pages)} failed)."
    )
    return full_text.strip(), metadata


# ---------------------------------------------------------------------- #
#  EasyOCR (in-process, optional)                                         #
# ---------------------------------------------------------------------- #

_easyocr_reader = None


def _easyocr_installed() -> bool:
    import importlib.util

    return importlib.util.find_spec("easyocr") is not None


def _get_easyocr_reader():
    """
    Return a cached EasyOCR Reader instance.
    First call will download models (~100 MB) if not already cached.
    Languages: Thai + English.
    """
    global _easyocr_reader
    if _easyocr_reader is None:
        try:
            import easyocr
        except ImportError:
            raise OCRError("easyocr is not installed. Install with: pip install easyocr")
        logger.info("Initializing EasyOCR reader (Thai + English)...")
        _easyocr_reader = easyocr.Reader(
            ["th", "en"],
            gpu=False,          # Set True if CUDA GPU is available
            verbose=False
        )
        logger.info("EasyOCR reader initialized successfully.")
    return _easyocr_reader


def _easyocr_png(png: bytes) -> str:
    """Run EasyOCR on PNG bytes and return the concatenated text."""
    import numpy as np
    from PIL import Image

    with Image.open(io.BytesIO(png)) as img:
        img_array = np.array(img.convert("RGB"))
    results = _get_easyocr_reader().readtext(img_array, detail=0, paragraph=True)
    return "\n".join(results)


async def _easyocr_image(file_path: str) -> Tuple[str, dict]:
    loop = asyncio.get_running_loop()
    png, info = await loop.run_in_executor(None, _image_file_to_png, file_path)
    text = await loop.run_in_executor(None, _easyocr_png, png)
    metadata = {**info, "ocr_engine": "easyocr", "languages": "th,en"}
    logger.info(f"EasyOCR image '{file_path}': {len(text)} chars extracted.")
    return text.strip(), metadata


async def _easyocr_pdf(
    file_path: str, dpi: int, max_pages: Optional[int]
) -> Tuple[str, dict]:
    loop = asyncio.get_running_loop()
    page_count = await loop.run_in_executor(None, _pdf_page_count, file_path)
    pages_to_process = min(page_count, max_pages) if max_pages else page_count

    parts = []
    for index in range(pages_to_process):
        png = await loop.run_in_executor(None, _render_pdf_page, file_path, index, dpi)
        page_text = await loop.run_in_executor(None, _easyocr_png, png)
        if page_text.strip():
            parts.append(f"--- Page {index + 1} ---\n{page_text}")
        logger.info(
            f"EasyOCR PDF page {index + 1}/{pages_to_process}: {len(page_text)} chars."
        )

    full_text = "\n\n".join(parts)
    metadata = {
        "page_count": page_count,
        "pages_processed": pages_to_process,
        "ocr_engine": "easyocr+pymupdf",
        "dpi": dpi,
        "languages": "th,en",
    }
    return full_text.strip(), metadata


# ---------------------------------------------------------------------- #
#  Engine selection                                                       #
# ---------------------------------------------------------------------- #

async def _run_ocr(openthai_call, easyocr_call) -> Tuple[str, dict]:
    """Run the configured engine; fall back to EasyOCR if OpenThai is unreachable."""
    engine = (settings.ocr_engine or "openthai").strip().lower()
    if engine == "easyocr":
        return await easyocr_call()
    if engine != "openthai":
        raise OCRError(
            f"Unknown OCR_ENGINE '{settings.ocr_engine}'. Use 'openthai' or 'easyocr'."
        )

    try:
        return await openthai_call()
    except OCRUnavailableError as exc:
        if not _easyocr_installed():
            raise
        logger.warning(f"{exc}. Falling back to EasyOCR.")
        text, metadata = await easyocr_call()
        metadata["ocr_fallback_reason"] = str(exc)
        return text, metadata


class OCRService:
    """
    Extracts text from:
    - Image files (jpg, png, jpeg, bmp, tiff, webp, gif)
    - Scanned/image-based PDF files (each page rendered, then OCR'd)

    Raises OCRError when no text could be produced, so the caller can mark the
    document as failed instead of storing an empty one.
    """

    SUPPORTED_IMAGE_EXTENSIONS = {
        "jpg", "jpeg", "png", "bmp", "tiff", "tif", "webp", "gif"
    }

    @staticmethod
    def is_image_file(filename: str) -> bool:
        ext = Path(filename).suffix.lstrip(".").lower()
        return ext in OCRService.SUPPORTED_IMAGE_EXTENSIONS

    @staticmethod
    def is_pdf(filename: str) -> bool:
        return Path(filename).suffix.lower() == ".pdf"

    # ------------------------------------------------------------------ #
    #  Public API                                                          #
    # ------------------------------------------------------------------ #

    @staticmethod
    async def extract_text_from_image(file_path: str) -> Tuple[str, dict]:
        """
        Extract text from an image file.

        Returns:
            (text, metadata)  where metadata includes image dimensions & format.
        """
        try:
            return await _run_ocr(
                lambda: _openthai_image(file_path),
                lambda: _easyocr_image(file_path),
            )
        except OCRError:
            logger.error(f"OCR failed for image '{file_path}'", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"OCR failed for image '{file_path}': {e}", exc_info=True)
            raise OCRError(f"OCR failed for image: {e}") from e

    @staticmethod
    async def extract_text_from_scanned_pdf(
        file_path: str,
        dpi: int = 200,
        max_pages: Optional[int] = None,
    ) -> Tuple[str, dict]:
        """
        Render each PDF page to an image with PyMuPDF, then OCR it.

        Args:
            file_path : Path to the PDF file.
            dpi       : Rendering resolution (higher = better quality, slower).
            max_pages : Limit pages processed (None = all pages).

        Returns:
            (full_text, metadata)
        """
        try:
            return await _run_ocr(
                lambda: _openthai_pdf(file_path, dpi, max_pages),
                lambda: _easyocr_pdf(file_path, dpi, max_pages),
            )
        except OCRError:
            logger.error(f"OCR failed for PDF '{file_path}'", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"OCR failed for PDF '{file_path}': {e}", exc_info=True)
            raise OCRError(f"OCR failed for PDF: {e}") from e

    @staticmethod
    async def smart_extract_pdf(file_path: str) -> Tuple[str, dict]:
        """
        Attempt native text extraction first (pypdf).
        If the result is nearly empty (< 50 chars), fall back to OCR.
        This handles both text-based and scanned PDFs automatically.
        """
        native_text = ""
        native_meta: dict = {}

        try:
            import pypdf
            loop = asyncio.get_running_loop()

            def _read_native():
                parts = []
                meta = {}
                with open(file_path, "rb") as f:
                    reader = pypdf.PdfReader(f)
                    meta["page_count"] = len(reader.pages)
                    for i, page in enumerate(reader.pages):
                        t = page.extract_text() or ""
                        if t.strip():
                            parts.append(f"--- Page {i + 1} ---\n{t}")
                return "\n".join(parts), meta

            native_text, native_meta = await loop.run_in_executor(None, _read_native)
        except Exception as e:
            logger.warning(f"Native PDF extraction failed: {e}")

        # If native text is sufficient, return it
        if len(native_text.strip()) >= 50:
            native_meta["extraction_method"] = "native"
            logger.info(
                f"PDF '{file_path}': native text OK "
                f"({len(native_text)} chars)."
            )
            return native_text, native_meta

        # Otherwise, fall back to OCR
        logger.info(
            f"PDF '{file_path}': native text insufficient "
            f"({len(native_text)} chars). Falling back to OCR..."
        )
        ocr_text, ocr_meta = await OCRService.extract_text_from_scanned_pdf(
            file_path, dpi=200
        )
        ocr_meta["extraction_method"] = "ocr"
        ocr_meta["native_char_count"] = len(native_text)
        return ocr_text, ocr_meta
