"""
The drift judge must be shown the panel it is judging.

Before 2026-12-27 the live Anthropic call sent only text: the prompt named
the panel's file path ("Image: output/p01_01_attempt1.png") and the model
never received the picture, so every verdict was a guess. These tests drive
judge_panel through a fake Anthropic client that records what would be sent.
"""
import asyncio
import base64
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from grimoire.bible.character import CharacterRecord
from grimoire.drift.gate import judge_panel

BIBLE_PATH = Path(__file__).parent.parent / "data/bible/xara/character.yaml"

PNG_1x1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8"
    "z8BQDwADhQGAWjR9awAAAABJRU5ErkJggg=="
)
JPEG_START = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 16
GIF_START = b"GIF89a" + b"\x00" * 16
WEBP_START = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 16


class FakeMessages:
    def __init__(self, reply: str):
        self.reply = reply
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(text=self.reply)])


def fake_anthropic(char: CharacterRecord) -> tuple[dict, FakeMessages]:
    reply = json.dumps({
        "invariant_checks": [
            {"invariant": inv, "verdict": "PASS", "note": ""} for inv in char.visual.invariants
        ],
        "style_adherence": 8,
        "text_contamination": False,
    })
    messages = FakeMessages(reply)
    return {"type": "anthropic", "client": SimpleNamespace(messages=messages)}, messages


def char_without_sheet() -> CharacterRecord:
    char = CharacterRecord.from_yaml(BIBLE_PATH)
    char.visual.canonical_refs = []
    return char


def sent_content(messages: FakeMessages, call: int = 0) -> list[dict]:
    content = messages.calls[call]["messages"][0]["content"]
    assert isinstance(content, list), "the judge was sent text only, no image"
    return content


def image_blocks(content: list[dict]) -> list[dict]:
    return [b for b in content if b.get("type") == "image"]


def test_panel_image_is_sent_to_the_judge(tmp_path):
    panel = tmp_path / "p01_01_attempt1.png"
    panel.write_bytes(PNG_1x1)
    char = char_without_sheet()
    client, messages = fake_anthropic(char)

    report = asyncio.run(judge_panel("p01_01", str(panel), [char], llm_client=client))

    assert report.gate_decision == "PASS"
    images = image_blocks(sent_content(messages))
    assert len(images) == 1
    source = images[0]["source"]
    assert source["type"] == "base64"
    assert source["media_type"] == "image/png"
    assert base64.b64decode(source["data"]) == PNG_1x1


def test_images_come_before_the_text(tmp_path):
    panel = tmp_path / "panel.png"
    panel.write_bytes(PNG_1x1)
    char = char_without_sheet()
    client, messages = fake_anthropic(char)

    asyncio.run(judge_panel("p01_01", str(panel), [char], llm_client=client))

    content = sent_content(messages)
    assert [b["type"] for b in content] == ["image", "text"]
    text = content[-1]["text"]
    assert "attached as image 1" in text
    assert "Model sheet: not available" in text
    for inv in char.visual.invariants:
        assert f"- {inv}" in text


def test_model_sheet_is_sent_as_the_second_image(tmp_path):
    panel = tmp_path / "panel.png"
    panel.write_bytes(PNG_1x1)
    sheet = tmp_path / "front_neutral.jpg"
    sheet.write_bytes(JPEG_START)
    char = CharacterRecord.from_yaml(BIBLE_PATH)
    char.visual.canonical_refs = [str(sheet)]
    client, messages = fake_anthropic(char)

    asyncio.run(judge_panel("p01_01", str(panel), [char], llm_client=client))

    content = sent_content(messages)
    images = image_blocks(content)
    assert [i["source"]["media_type"] for i in images] == ["image/png", "image/jpeg"]
    assert base64.b64decode(images[1]["source"]["data"]) == JPEG_START
    assert "attached as image 2" in content[-1]["text"]


def test_model_sheet_path_that_does_not_exist_is_not_attached(tmp_path):
    # The example bible lists refs/xara/front_neutral.png, which is not in the repo.
    panel = tmp_path / "panel.png"
    panel.write_bytes(PNG_1x1)
    char = CharacterRecord.from_yaml(BIBLE_PATH)
    assert not Path(char.visual.canonical_refs[0]).exists()
    client, messages = fake_anthropic(char)

    asyncio.run(judge_panel("p01_01", str(panel), [char], llm_client=client))

    content = sent_content(messages)
    assert len(image_blocks(content)) == 1
    assert "Model sheet: not available" in content[-1]["text"]


@pytest.mark.parametrize("data, media_type", [
    (JPEG_START, "image/jpeg"),
    (GIF_START, "image/gif"),
    (WEBP_START, "image/webp"),
], ids=["jpeg", "gif", "webp"])
def test_media_type_is_read_from_the_file_not_its_name(tmp_path, data, media_type):
    # Renders are saved as .png whatever the model returned.
    panel = tmp_path / "panel.png"
    panel.write_bytes(data)
    char = char_without_sheet()
    client, messages = fake_anthropic(char)

    asyncio.run(judge_panel("p01_01", str(panel), [char], llm_client=client))

    assert image_blocks(sent_content(messages))[0]["source"]["media_type"] == media_type


def test_every_character_call_carries_the_panel(tmp_path):
    panel = tmp_path / "panel.png"
    panel.write_bytes(PNG_1x1)
    first = char_without_sheet()
    second = char_without_sheet()
    second.id = "kellan"
    client, messages = fake_anthropic(first)

    asyncio.run(judge_panel("p01_01", str(panel), [first, second], llm_client=client))

    assert len(messages.calls) == 2
    for call in range(2):
        assert len(image_blocks(sent_content(messages, call))) == 1


def test_missing_panel_image_raises_before_any_call(tmp_path):
    char = char_without_sheet()
    client, messages = fake_anthropic(char)
    missing = tmp_path / "never_rendered.png"

    with pytest.raises(FileNotFoundError, match="never_rendered.png"):
        asyncio.run(judge_panel("p01_01", str(missing), [char], llm_client=client))
    assert messages.calls == []


def test_panel_that_is_not_an_image_raises_before_any_call(tmp_path):
    panel = tmp_path / "panel.png"
    panel.write_text("No image in response")
    char = char_without_sheet()
    client, messages = fake_anthropic(char)

    with pytest.raises(ValueError, match="PNG, JPEG, GIF or WebP"):
        asyncio.run(judge_panel("p01_01", str(panel), [char], llm_client=client))
    assert messages.calls == []


def test_callable_client_still_gets_plain_text(tmp_path):
    # Test doubles and custom adapters keep the (system, user) -> str interface.
    char = char_without_sheet()
    seen: list[tuple] = []

    def client(system, user):
        seen.append((system, user))
        return json.dumps({"invariant_checks": [], "style_adherence": 5})

    asyncio.run(judge_panel("p01_01", "panel.png", [char], llm_client=client))

    assert len(seen) == 1
    assert all(isinstance(part, str) for part in seen[0])
    assert "panel.png" in seen[0][1]


def _sdk_http_module():
    """The HTTP library the installed SDK is built on (httpx2 from 2.x, httpx before)."""
    try:
        import httpx2
        return httpx2
    except ImportError:
        return pytest.importorskip("httpx")


def test_real_sdk_sends_the_image_on_the_wire(tmp_path, monkeypatch):
    # Through the real Anthropic client with a mocked transport: the request
    # body the API would receive carries the panel as a base64 image block.
    anthropic = pytest.importorskip("anthropic")
    httpx = _sdk_http_module()
    panel = tmp_path / "panel.png"
    panel.write_bytes(PNG_1x1)
    char = char_without_sheet()
    bodies: list[dict] = []

    def handler(request):
        bodies.append(json.loads(request.content))
        reply = json.dumps({
            "invariant_checks": [
                {"invariant": inv, "verdict": "PASS"} for inv in char.visual.invariants
            ],
            "style_adherence": 8,
            "text_contamination": False,
        })
        return httpx.Response(200, json={
            "id": "msg_test", "type": "message", "role": "assistant",
            "model": "claude-sonnet-4-6", "stop_reason": "end_turn",
            "stop_sequence": None,
            "content": [{"type": "text", "text": reply}],
            "usage": {"input_tokens": 1, "output_tokens": 1},
        })

    sdk = anthropic.Anthropic(
        api_key="test-key",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    monkeypatch.delenv("LLM_MODEL", raising=False)
    report = asyncio.run(judge_panel(
        "p01_01", str(panel), [char], llm_client={"type": "anthropic", "client": sdk},
    ))

    assert report.gate_decision == "PASS"
    assert len(bodies) == 1
    content = bodies[0]["messages"][0]["content"]
    assert content[0] == {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/png",
            "data": base64.b64encode(PNG_1x1).decode("ascii"),
        },
    }
    assert content[1]["type"] == "text"
