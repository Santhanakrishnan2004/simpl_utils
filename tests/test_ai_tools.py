import io
import json
import urllib.error
from unittest.mock import patch

import pytest

import simplutils
from simplutils.logs import log_path, setup_logging
from simplutils.cli import main
from simplutils.registry import ToolError


def _response(payload):
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


def _clear_ai_environment(monkeypatch):
    for name in (
        "SIMPLUTILS_AI_MODEL",
        "SIMPLUTILS_AI_BASE_URL",
        "SIMPLUTILS_AI_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_ai_summarize_calls_ollama_by_default(monkeypatch):
    _clear_ai_environment(monkeypatch)
    with patch(
        "simplutils.tools.ai.urllib.request.urlopen",
        return_value=_response({"message": {"content": "A concise summary."}}),
    ) as urlopen:
        result = simplutils.ai_summarize("Long source text")

    assert result == "A concise summary."
    request = urlopen.call_args.args[0]
    assert request.full_url == "http://localhost:11434/api/chat"
    payload = json.loads(request.data)
    assert payload["model"] == "llama3.2"
    assert payload["messages"][1]["content"] == "Long source text"
    assert payload["stream"] is False


def test_ai_tool_is_available_in_cli(monkeypatch, capsys):
    _clear_ai_environment(monkeypatch)
    with patch(
        "simplutils.tools.ai.urllib.request.urlopen",
        return_value=_response({"message": {"content": "CLI summary."}}),
    ):
        assert main(["ai-summarize", "Some input text"]) == 0
    assert capsys.readouterr().out.strip() == "CLI summary."


def test_ai_extract_json_uses_openai_compatible_api(monkeypatch):
    _clear_ai_environment(monkeypatch)
    monkeypatch.setenv("SIMPLUTILS_AI_API_KEY", "test-token")
    response = _response({
        "choices": [{"message": {"content": '{"name":"Ada","age":37}'}}],
    })
    with patch("simplutils.tools.ai.urllib.request.urlopen", return_value=response) as urlopen:
        result = simplutils.ai_extract_json(
            "Ada is 37.", fields="name, age", provider="openai", model="test-model",
            base_url="https://api.example/v1",
        )

    assert json.loads(result) == {"name": "Ada", "age": 37}
    request = urlopen.call_args.args[0]
    assert request.full_url == "https://api.example/v1/chat/completions"
    assert request.get_header("Authorization") == "Bearer test-token"
    payload = json.loads(request.data)
    assert payload["response_format"] == {"type": "json_object"}
    assert "name" in payload["messages"][0]["content"]


def test_ai_classify_rejects_unrequested_label(monkeypatch):
    _clear_ai_environment(monkeypatch)
    response = _response({
        "message": {"content": '{"label":"uncertain"}'},
    })
    with patch("simplutils.tools.ai.urllib.request.urlopen", return_value=response):
        with pytest.raises(ToolError, match="requested labels"):
            simplutils.ai_classify("It might be good.", labels="positive, negative")


@pytest.mark.parametrize(
    "call, message",
    [
        (lambda: simplutils.ai_extract_json("text", fields="name, name"), "unique"),
        (lambda: simplutils.ai_classify("text", labels="positive"), "at least two"),
        (lambda: simplutils.ai_summarize("text", provider="openai"), "needs a model"),
        (lambda: simplutils.ai_summarize("text", base_url="file:///tmp"), "base-url"),
        (lambda: simplutils.ai_summarize("text", base_url="http://localhost:bad"), "invalid port"),
        (lambda: simplutils.ai_summarize("text", timeout=0), "timeout"),
    ],
)
def test_ai_tools_validate_inputs_before_request(call, message):
    with pytest.raises(ToolError, match=message):
        call()


def test_ai_http_errors_are_reported_without_response_body(monkeypatch):
    _clear_ai_environment(monkeypatch)
    error = urllib.error.HTTPError(
        "http://localhost:11434/api/chat", 429, "Too Many Requests", {}, io.BytesIO(b"private")
    )
    with patch("simplutils.tools.ai.urllib.request.urlopen", side_effect=error):
        with pytest.raises(ToolError, match="HTTP 429") as caught:
            simplutils.ai_summarize("source")
    assert "private" not in str(caught.value)


def test_ai_tool_logs_metadata_without_prompt_or_model(monkeypatch):
    _clear_ai_environment(monkeypatch)
    setup_logging()
    with patch(
        "simplutils.tools.ai.urllib.request.urlopen",
        return_value=_response({"message": {"content": "Summary."}}),
    ):
        simplutils.TOOLS["ai-summarize"].run(
            "sensitive prompt text", model="private-model"
        )

    log = log_path().read_text(encoding="utf-8")
    assert "tool=ai-summarize ok" in log
    assert "sensitive prompt text" not in log
    assert "private-model" not in log
