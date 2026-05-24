"""
Document Processing Service
Development Comment: Modular service for extracting text from various document formats.
Supports: PDF, Excel, Word, TXT, Images (OCR via EasyOCR). Handles chunking and preprocessing.
Error Handling: Specific exceptions for each format, fallback to raw content on OCR failure.
OCR: Uses EasyOCR (Thai+English, no Tesseract binary required) + PyMuPDF for PDF rendering.
"""

import asyncio
import logging
from typing import List, Tuple, Optional
from pathlib import Path
import hashlib

try:
    import pypdf as PyPDF2
except ImportError:
    try:
        import PyPDF2
    except ImportError:
        PyPDF2 = None

try:
    from docx import Document as DocxDocument
except ImportError:
    DocxDocument = None

try:
    from openpyxl import load_workbook
except ImportError:
    load_workbook = None

try:
    from PIL import Image
except ImportError:
    Image = None

logger = logging.getLogger(__name__)

# Image extensions supported by OCR
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "bmp", "tiff", "tif", "webp", "gif"}


class DocumentProcessor:
    """
    Process various document formats into text chunks suitable for RAG embedding.
    Implements async I/O for file processing to avoid blocking the event loop.
    """

    DEFAULT_CHUNK_SIZE = 512
    DEFAULT_OVERLAP = 50

    @staticmethod
    async def extract_text(file_path: str, source_type: str) -> Tuple[str, dict]:
        """
        Extract text from various file formats.

        Args:
            file_path: Path to the document file
            source_type: Type of document (pdf, excel, word, txt, image, ocr, etc.)

        Returns:
            Tuple of (extracted_text, metadata)
        """
        try:
            ext = Path(file_path).suffix.lstrip(".").lower()

            # Image file → OCR
            if source_type == "image" or ext in IMAGE_EXTENSIONS:
                return await DocumentProcessor._extract_image_ocr(file_path)

            # PDF → smart extract (native first, then OCR fallback)
            elif source_type in ("pdf", "ocr"):
                return await DocumentProcessor._extract_pdf_smart(file_path, source_type)

            elif source_type == "excel":
                return await DocumentProcessor._extract_excel(file_path)

            elif source_type == "word":
                return await DocumentProcessor._extract_word(file_path)

            elif source_type == "txt":
                return await DocumentProcessor._extract_text_file(file_path)

            else:
                # Default: treat as plain text
                return await DocumentProcessor._extract_text_file(file_path)

        except Exception as e:
            logger.error(f"Error extracting text from {file_path}: {str(e)}")
            raise

    # ------------------------------------------------------------------ #
    #  PDF extraction (native → OCR fallback)                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    async def _extract_pdf_smart(file_path: str, source_type: str) -> Tuple[str, dict]:
        """
        Smart PDF extraction:
        - For source_type='ocr'  → force full OCR regardless of native text.
        - For source_type='pdf'  → try native extraction, OCR if result < 50 chars.
        """
        if source_type == "ocr":
            # Force OCR path for explicitly scanned PDFs
            logger.info(f"Force-OCR mode for PDF: {file_path}")
            from services.ocr_service import OCRService
            text, meta = await OCRService.extract_text_from_scanned_pdf(file_path, dpi=200)
            meta["source_type"] = "ocr"
            return text, meta
        else:
            # Try native first, then OCR
            from services.ocr_service import OCRService
            text, meta = await OCRService.smart_extract_pdf(file_path)
            return text, meta

    # ------------------------------------------------------------------ #
    #  Image file extraction via EasyOCR                                  #
    # ------------------------------------------------------------------ #

    @staticmethod
    async def _extract_image_ocr(file_path: str) -> Tuple[str, dict]:
        """Extract text from an image file via EasyOCR (Thai + English)."""
        from services.ocr_service import OCRService
        text, meta = await OCRService.extract_text_from_image(file_path)
        if not text.strip():
            logger.warning(f"OCR returned empty text for image: {file_path}")
        return text, meta

    # ------------------------------------------------------------------ #
    #  Legacy pytesseract path (kept for compatibility, will warn)         #
    # ------------------------------------------------------------------ #

    @staticmethod
    async def _extract_image(file_path: str) -> Tuple[str, dict]:
        """Deprecated: falls through to EasyOCR."""
        return await DocumentProcessor._extract_image_ocr(file_path)

    # ------------------------------------------------------------------ #
    #  Excel                                                               #
    # ------------------------------------------------------------------ #

    @staticmethod
    async def _extract_excel(file_path: str) -> Tuple[str, dict]:
        """Extract text from Excel files"""
        if not load_workbook:
            raise ImportError("openpyxl not installed. Install with: pip install openpyxl")

        loop = asyncio.get_event_loop()

        def _read_excel():
            text_parts = []
            metadata = {"row_count": 0}

            workbook = load_workbook(file_path, data_only=True)

            for sheet_name in workbook.sheetnames:
                sheet = workbook[sheet_name]
                text_parts.append(f"--- Sheet: {sheet_name} ---")

                for row in sheet.iter_rows(values_only=True):
                    row_text = " | ".join(str(cell) if cell is not None else "" for cell in row)
                    text_parts.append(row_text)
                    metadata["row_count"] += 1

            return "\n".join(text_parts), metadata

        return await loop.run_in_executor(None, _read_excel)

    # ------------------------------------------------------------------ #
    #  Word                                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    async def _extract_word(file_path: str) -> Tuple[str, dict]:
        """Extract text from Word documents"""
        if not DocxDocument:
            raise ImportError("python-docx not installed. Install with: pip install python-docx")

        loop = asyncio.get_event_loop()

        def _read_docx():
            text_parts = []
            metadata = {}

            doc = DocxDocument(file_path)

            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)

            for table in doc.tables:
                text_parts.append("--- Table ---")
                for row in table.rows:
                    row_text = " | ".join(cell.text for cell in row.cells)
                    text_parts.append(row_text)

            return "\n".join(text_parts), metadata

        return await loop.run_in_executor(None, _read_docx)

    # ------------------------------------------------------------------ #
    #  Plain text                                                          #
    # ------------------------------------------------------------------ #

    @staticmethod
    async def _extract_text_file(file_path: str) -> Tuple[str, dict]:
        """Extract text from plain text files"""
        loop = asyncio.get_event_loop()

        def _read_txt():
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            return content, {"lines": len(content.split('\n'))}

        return await loop.run_in_executor(None, _read_txt)

    # ------------------------------------------------------------------ #
    #  Chunking                                                            #
    # ------------------------------------------------------------------ #

    @staticmethod
    def chunk_text(
        text: str,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_OVERLAP
    ) -> List[str]:
        """
        Split text into overlapping chunks for RAG embedding.
        Preserves semantic boundaries by chunking at sentences.

        Args:
            text: Full document text
            chunk_size: Target tokens per chunk (approximate)
            overlap: Token overlap between chunks

        Returns:
            List of text chunks
        """
        # Split by sentences to preserve context
        sentences = text.replace('\n', ' ').split('. ')

        chunks = []
        current_chunk = []
        current_length = 0

        for sentence in sentences:
            sentence_length = len(sentence.split())

            # Check if adding this sentence would exceed chunk_size
            if current_length + sentence_length > chunk_size and current_chunk:
                # Save current chunk
                chunk_text = '. '.join(current_chunk) + '.'
                chunks.append(chunk_text)

                # Create new chunk with overlap
                overlap_sentences = []
                temp_length = 0
                for s in reversed(current_chunk):
                    s_len = len(s.split())
                    if temp_length + s_len <= overlap:
                        overlap_sentences.insert(0, s)
                        temp_length += s_len
                    else:
                        break

                current_chunk = overlap_sentences
                current_length = temp_length

            current_chunk.append(sentence)
            current_length += sentence_length

        # Add remaining chunk
        if current_chunk:
            chunks.append('. '.join(current_chunk) + '.')

        return [c.strip() for c in chunks if c.strip()]

    # ------------------------------------------------------------------ #
    #  Utility                                                             #
    # ------------------------------------------------------------------ #

    @staticmethod
    def compute_hash(content: str) -> str:
        """Compute SHA256 hash of content for deduplication"""
        return hashlib.sha256(content.encode()).hexdigest()
