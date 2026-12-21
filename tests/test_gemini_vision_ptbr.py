"""Offline-only checks for Gemini as the default webcam vision provider.

No Google calls are made; auth, request payload, and fallback are mocked.
"""

import base64

import httpx

from ultron.server import cloud_router, vision_mode


JPEG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0test").decode()


def test_webcam_can_use_same_gemini_key_as_live(monkeypatch):
    calls = []

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Vejo uma cadeira."}}]}

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(
        vision_mode,
        "CLOUD",
        [
            (
                "https://generativelanguage.googleapis.com/v1beta/openai",
                "GEMINI_API_KEY",
                "gemini-3.8-flash",
            )
        ],
    )
    monkeypatch.setattr(cloud_router, "_load_keys", lambda: {"GEMINI_API_KEY": "test-not-real"})
    monkeypatch.setattr(vision_mode.httpx, "post", fake_post)
    vision_mode._DOWN.clear()

    assert vision_mode.look(JPEG, "O que você vê?") == "Vejo uma cadeira."
    assert len(calls) == 1
    url, args = calls[0]
    assert url.endswith("/chat/completions")
    assert args["headers"]["Authorization"] == "Bearer test-not-real"
    body = args["json"]
    assert body["model"] == "gemini-3.8-flash"
    assert "reasoning_effort" not in body
    parts = body["messages"][0]["content"]
    assert parts[0]["type"] == "text"
    assert parts[1]["image_url"]["url"] == JPEG


def test_google_api_key_fallback_for_webcam(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Câmera ativa."}}]}

    def fake_post(url, **kwargs):
        assert kwargs["headers"]["Authorization"] == "Bearer example-only"
        return FakeResponse()

    monkeypatch.setattr(vision_mode, "CLOUD", [("https://example.com", "GEMINI_API_KEY", "gemini-3.8-flash")])
    monkeypatch.setattr(cloud_router, "_load_keys", lambda: {"GOOGLE_API_KEY": "example-only"})
    monkeypatch.setattr(vision_mode.httpx, "post", fake_post)
    vision_mode._DOWN.clear()

    assert vision_mode.look(JPEG, "teste") == "Câmera ativa."


def test_no_cloud_or_local_model_does_not_invent_camera_description(monkeypatch):
    monkeypatch.setattr(vision_mode, "CLOUD", [])

    def unavailable(*args, **kwargs):
        raise httpx.ConnectError("local inference is not running")

    monkeypatch.setattr(vision_mode.httpx, "post", unavailable)
    result = vision_mode.look(JPEG, "O que está na minha mão?")
    assert "could not be analyzed" in result
    assert "do not claim" in result
