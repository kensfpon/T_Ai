"""
OCR service tests.
The OpenThai OCR container is replaced by an in-process httpx mock, so these
run without the model, a GPU or Docker.
"""

import io

import httpx
import pytest

from services import ocr_service
from services.ocr_service import (
    OCRError,
    OCRService,
    OCRUnavailableError,
    normalize_thai,
)


def _use_mock_service(monkeypatch, handler):
    """Route the service's HTTP calls to `handler` and skip retry waits."""
    monkeypatch.setattr(ocr_service.settings, "ocr_engine", "openthai")
    monkeypatch.setattr(
        ocr_service,
        "_openthai_client",
        lambda: httpx.AsyncClient(
            base_url="http://thai_ocr:8001", transport=httpx.MockTransport(handler)
        ),
    )
    monkeypatch.setattr(ocr_service, "_CONNECT_RETRY_SECONDS", 0)
    monkeypatch.setattr(ocr_service, "_LOADING_POLL_SECONDS", 0)


def _page_reply(markdown):
    return httpx.Response(
        200,
        json={
            "markdown": markdown,
            "seconds": 1.5,
            "device": "cpu",
            "model": "iapp/OpenThai2.0-OCR-Markdown",
        },
    )


@pytest.fixture
def image_file(tmp_path):
    from PIL import Image

    path = tmp_path / "page.jpg"
    Image.new("RGB", (320, 200), "white").save(path)
    return str(path)


@pytest.fixture
def scanned_pdf(tmp_path):
    """A three-page PDF with no text layer."""
    import pymupdf
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (200, 280), "white").save(buffer, format="PNG")
    doc = pymupdf.open()
    for _ in range(3):
        page = doc.new_page(width=200, height=280)
        page.insert_image(page.rect, stream=buffer.getvalue())
    path = tmp_path / "scan.pdf"
    doc.save(path)
    doc.close()
    return str(path)


@pytest.mark.asyncio
async def test_image_is_sent_as_png_and_markdown_returned(monkeypatch, image_file):
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        seen["body"] = request.content
        return _page_reply("# บันทึกข้อความ\n\n<table><tr><td>1</td></tr></table>")

    _use_mock_service(monkeypatch, handler)
    text, meta = await OCRService.extract_text_from_image(image_file)

    assert seen["path"] == "/ocr"
    assert b"\x89PNG" in seen["body"]  # the JPEG was re-encoded as PNG
    assert text.startswith("# บันทึกข้อความ")
    assert meta["ocr_engine"] == "openthai2.0-ocr-markdown"
    assert (meta["width"], meta["height"], meta["format"]) == (320, 200, "JPEG")
    # ChromaDB metadata must be flat scalars
    assert all(isinstance(v, (str, int, float, bool)) for v in meta.values())


@pytest.mark.asyncio
async def test_waits_while_model_is_loading(monkeypatch, image_file):
    replies = iter([
        httpx.Response(503, json={"detail": {"status": "loading"}}),
        httpx.Response(503, json={"detail": {"status": "loading"}}),
        _page_reply("พร้อมแล้ว"),
    ])
    _use_mock_service(monkeypatch, lambda request: next(replies))

    text, _ = await OCRService.extract_text_from_image(image_file)
    assert text == "พร้อมแล้ว"


@pytest.mark.asyncio
async def test_model_load_failure_is_reported(monkeypatch, image_file):
    _use_mock_service(
        monkeypatch,
        lambda request: httpx.Response(
            503, json={"detail": {"status": "error", "error": "OSError: no weights"}}
        ),
    )
    monkeypatch.setattr(ocr_service, "_easyocr_installed", lambda: False)

    with pytest.raises(OCRUnavailableError, match="no weights"):
        await OCRService.extract_text_from_image(image_file)


@pytest.mark.asyncio
async def test_unreachable_service_raises_without_easyocr(monkeypatch, image_file):
    def handler(request):
        raise httpx.ConnectError("connection refused")

    _use_mock_service(monkeypatch, handler)
    monkeypatch.setattr(ocr_service, "_easyocr_installed", lambda: False)

    with pytest.raises(OCRUnavailableError, match="not reachable"):
        await OCRService.extract_text_from_image(image_file)


@pytest.mark.asyncio
async def test_unreachable_service_falls_back_to_easyocr(monkeypatch, image_file):
    def handler(request):
        raise httpx.ConnectError("connection refused")

    async def fake_easyocr(file_path):
        return "easyocr text", {"ocr_engine": "easyocr"}

    _use_mock_service(monkeypatch, handler)
    monkeypatch.setattr(ocr_service, "_easyocr_installed", lambda: True)
    monkeypatch.setattr(ocr_service, "_easyocr_image", fake_easyocr)

    text, meta = await OCRService.extract_text_from_image(image_file)
    assert text == "easyocr text"
    assert meta["ocr_engine"] == "easyocr"
    assert "not reachable" in meta["ocr_fallback_reason"]


@pytest.mark.asyncio
async def test_pdf_pages_are_read_in_order_and_failed_pages_recorded(
    monkeypatch, scanned_pdf
):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 2:
            return httpx.Response(422, json={"detail": "Page could not be read completely"})
        return _page_reply(f"หน้า {calls['n']}")

    _use_mock_service(monkeypatch, handler)
    text, meta = await OCRService.extract_text_from_scanned_pdf(scanned_pdf, dpi=72)

    assert text == "--- Page 1 ---\nหน้า 1\n\n--- Page 3 ---\nหน้า 3"
    assert meta["page_count"] == 3
    assert meta["pages_processed"] == 3
    assert meta["pages_failed"] == 1
    assert meta["failed_pages"] == "2"
    assert meta["ocr_seconds"] == 3.0


@pytest.mark.asyncio
async def test_pdf_with_no_readable_page_raises(monkeypatch, scanned_pdf):
    _use_mock_service(
        monkeypatch,
        lambda request: httpx.Response(422, json={"detail": "cut off"}),
    )
    with pytest.raises(OCRError, match="could not read any"):
        await OCRService.extract_text_from_scanned_pdf(scanned_pdf, dpi=72)


@pytest.mark.asyncio
async def test_scanned_pdf_falls_through_native_extraction_to_ocr(
    monkeypatch, scanned_pdf
):
    _use_mock_service(monkeypatch, lambda request: _page_reply("ข้อความจากภาพสแกน"))
    text, meta = await OCRService.smart_extract_pdf(scanned_pdf)

    assert "ข้อความจากภาพสแกน" in text
    assert meta["extraction_method"] == "ocr"


@pytest.mark.asyncio
async def test_unknown_engine_is_rejected(monkeypatch, image_file):
    monkeypatch.setattr(ocr_service.settings, "ocr_engine", "tesseract")
    with pytest.raises(OCRError, match="Unknown OCR_ENGINE"):
        await OCRService.extract_text_from_image(image_file)


def test_decomposed_sara_am_is_joined():
    nikhahit, aa, am, mai_tho = "\u0e4d", "\u0e32", "\u0e33", "\u0e49"
    assert normalize_thai(f"บ{nikhahit}{aa}รุง") == f"บ{am}รุง"
    # tone mark on either side of the nikhahit ends up before sara am
    assert normalize_thai(f"น{nikhahit}{mai_tho}{aa}") == f"น{mai_tho}{am}"
    assert normalize_thai(f"น{mai_tho}{nikhahit}{aa}") == f"น{mai_tho}{am}"
    # text that is already composed, or has no sara am, is left alone
    assert normalize_thai(f"น{mai_tho}{am}มัน M-204") == f"น{mai_tho}{am}มัน M-204"


@pytest.mark.asyncio
async def test_ocr_text_is_normalized(monkeypatch, image_file):
    _use_mock_service(monkeypatch, lambda request: _page_reply("บ\u0e4d\u0e32รุง"))
    text, _ = await OCRService.extract_text_from_image(image_file)
    assert text == "บ\u0e33รุง"
