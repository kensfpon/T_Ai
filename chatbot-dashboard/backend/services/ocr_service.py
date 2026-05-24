"""
OCR Service
Development Comment: Provides OCR text extraction from images and scanned PDFs.
Uses EasyOCR (no external binary required) with PyMuPDF for PDF page rendering.
Supports: JPG, PNG, JPEG, BMP, TIFF, WebP, and scanned PDF files.
Language support: Thai (th) + English (en) by default.
"""

import asyncio
import logging
import os
from typing import List, Tuple, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# ---- Lazy-loaded singletons ----
_easyocr_reader = None
_easyocr_lock = asyncio.Lock() if asyncio.get_event_loop().is_running() else None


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
            logger.info("Initializing EasyOCR reader (Thai + English)...")
            _easyocr_reader = easyocr.Reader(
                ["th", "en"],
                gpu=False,          # Set True if CUDA GPU is available
                verbose=False
            )
            logger.info("EasyOCR reader initialized successfully.")
        except ImportError:
            raise ImportError(
                "easyocr is not installed. Install with: pip install easyocr"
            )
        except Exception as e:
            raise RuntimeError(f"Failed to initialize EasyOCR: {e}")
    return _easyocr_reader


def _ocr_image_file(image_path: str) -> str:
    """Run EasyOCR on a single image file and return concatenated text."""
    reader = _get_easyocr_reader()
    results = reader.readtext(image_path, detail=0, paragraph=True)
    return "\n".join(results)


def _ocr_pil_image(pil_image) -> str:
    """Run EasyOCR on a PIL Image object (converted from PDF page)."""
    import numpy as np
    reader = _get_easyocr_reader()
    img_array = np.array(pil_image)
    results = reader.readtext(img_array, detail=0, paragraph=True)
    return "\n".join(results)


class OCRService:
    """
    Async wrapper around EasyOCR for extracting text from:
    - Image files (jpg, png, jpeg, bmp, tiff, webp)
    - Scanned/image-based PDF files (each page rendered then OCR'd)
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
        Extract text from an image file using EasyOCR.

        Returns:
            (text, metadata)  where metadata includes image dimensions & format.
        """
        loop = asyncio.get_event_loop()

        def _run():
            try:
                from PIL import Image
                with Image.open(file_path) as img:
                    width, height = img.size
                    fmt = img.format or "UNKNOWN"

                # Pre-process: convert to RGB for better OCR accuracy
                try:
                    from PIL import Image as PILImage
                    with PILImage.open(file_path) as img:
                        rgb_img = img.convert("RGB")
                        text = _ocr_pil_image(rgb_img)
                except Exception:
                    text = _ocr_image_file(file_path)

                metadata = {
                    "width": width,
                    "height": height,
                    "format": fmt,
                    "ocr_engine": "easyocr",
                    "languages": ["th", "en"],
                }
                logger.info(
                    f"OCR image '{file_path}': {len(text)} chars extracted."
                )
                return text.strip(), metadata
            except Exception as e:
                logger.error(f"OCR failed for image '{file_path}': {e}")
                return "", {"ocr_error": str(e)}

        return await loop.run_in_executor(None, _run)

    @staticmethod
    async def extract_text_from_scanned_pdf(
        file_path: str,
        dpi: int = 200,
        max_pages: Optional[int] = None,
    ) -> Tuple[str, dict]:
        """
        Convert each PDF page to an image with PyMuPDF, then OCR with EasyOCR.

        Args:
            file_path : Path to the PDF file.
            dpi       : Rendering resolution (higher = better quality, slower).
            max_pages : Limit pages processed (None = all pages).

        Returns:
            (full_text, metadata)
        """
        loop = asyncio.get_event_loop()

        def _run():
            try:
                import fitz  # PyMuPDF
                import numpy as np

                doc = fitz.open(file_path)
                page_count = len(doc)
                pages_to_process = (
                    min(page_count, max_pages) if max_pages else page_count
                )

                all_text_parts = []
                reader = _get_easyocr_reader()

                zoom = dpi / 72.0   # 72 DPI is the PDF base resolution
                matrix = fitz.Matrix(zoom, zoom)

                for page_num in range(pages_to_process):
                    page = doc[page_num]
                    pix = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB)
                    # Convert pixmap to numpy array
                    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                        pix.height, pix.width, 3
                    )
                    results = reader.readtext(img_array, detail=0, paragraph=True)
                    page_text = "\n".join(results)
                    if page_text.strip():
                        all_text_parts.append(
                            f"--- Page {page_num + 1} ---\n{page_text}"
                        )
                    logger.info(
                        f"OCR PDF page {page_num + 1}/{pages_to_process}: "
                        f"{len(page_text)} chars."
                    )

                doc.close()
                full_text = "\n\n".join(all_text_parts)
                metadata = {
                    "page_count": page_count,
                    "pages_processed": pages_to_process,
                    "ocr_engine": "easyocr+pymupdf",
                    "dpi": dpi,
                    "languages": ["th", "en"],
                }
                logger.info(
                    f"OCR scanned PDF '{file_path}': {len(full_text)} chars "
                    f"from {pages_to_process} pages."
                )
                return full_text.strip(), metadata

            except Exception as e:
                logger.error(f"OCR failed for PDF '{file_path}': {e}")
                return "", {"ocr_error": str(e), "page_count": 0}

        return await loop.run_in_executor(None, _run)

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
            loop = asyncio.get_event_loop()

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
