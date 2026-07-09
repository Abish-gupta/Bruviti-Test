"""Foundation logic: cache keys, workspace paths, prompt rendering."""

from app.storage import cache
from app.storage.files import DocWorkspace
from app.prompts import get_prompts


def test_content_key_is_stable_and_order_sensitive():
    a = cache.content_key(b"pdf-bytes", "ocr", "haiku", {"dpi": 150})
    b = cache.content_key(b"pdf-bytes", "ocr", "haiku", {"dpi": 150})
    c = cache.content_key(b"pdf-bytes", "ocr", "haiku", {"dpi": 200})
    assert a == b            # identical inputs → identical key
    assert a != c            # a parameter change → different key
    assert len(a) == 64      # sha256 hex


def test_dict_key_is_order_independent():
    # JSON canonicalisation (sort_keys) means logically-equal params match.
    k1 = cache.content_key("q", {"x": 1, "y": 2})
    k2 = cache.content_key("q", {"y": 2, "x": 1})
    assert k1 == k2


def test_cache_roundtrip():
    key = cache.content_key("roundtrip", 123)
    assert cache.get(key) is None
    cache.put(key, {"hello": "world"})
    assert cache.get(key) == {"hello": "world"}


def test_workspace_paths():
    ws = DocWorkspace("doc123")
    assert ws.page_image(1).name == "page-0001.png"
    assert ws.artifact_path("quiz").name == "quiz.json"
    assert ws.source_pdf.name == "source.pdf"


def test_ocr_prompt_has_system_and_user():
    prompt = get_prompts().render("ocr_page", page_label="page 1")
    assert prompt.system and "OCR" in prompt.system
    assert "page 1" in prompt.user
