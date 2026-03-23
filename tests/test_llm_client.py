"""Unit tests for LLM clients.

All HTTP calls are mocked — no real Ollama or HuggingFace connections.
"""

import json
from unittest.mock import MagicMock, patch

import pytest
import requests

from app.intelligence.llm_client import HuggingFaceClient, OllamaClient, get_llm_client


# ── get_llm_client factory ────────────────────────────────────────────────────


def test_get_llm_client_returns_ollama_for_local():
    with patch("app.intelligence.llm_client.LLM_PROVIDER", "local"):
        client = get_llm_client()
    assert isinstance(client, OllamaClient)


def test_get_llm_client_returns_ollama_for_ollama():
    with patch("app.intelligence.llm_client.LLM_PROVIDER", "ollama"):
        client = get_llm_client()
    assert isinstance(client, OllamaClient)


def test_get_llm_client_returns_huggingface():
    with patch("app.intelligence.llm_client.LLM_PROVIDER", "huggingface"):
        client = get_llm_client()
    assert isinstance(client, HuggingFaceClient)


def test_get_llm_client_defaults_to_ollama_for_unknown_provider():
    with patch("app.intelligence.llm_client.LLM_PROVIDER", "unknown-provider"):
        client = get_llm_client()
    assert isinstance(client, OllamaClient)


# ── OllamaClient.generate ─────────────────────────────────────────────────────


def _ollama_client():
    return OllamaClient(model="test-model", base_url="http://localhost:11434")


def _mock_response(response_text: str):
    mock = MagicMock()
    mock.json.return_value = {"response": response_text}
    mock.raise_for_status = MagicMock()
    return mock


def test_ollama_generate_returns_response_on_success():
    with patch("requests.post", return_value=_mock_response("The mechanism is kinase inhibition.")):
        result = _ollama_client().generate("What is the mechanism?")
    assert result == "The mechanism is kinase inhibition."


def test_ollama_generate_returns_empty_on_request_exception():
    with patch("requests.post", side_effect=requests.exceptions.RequestException("timeout")):
        result = _ollama_client().generate("test")
    assert result == ""


def test_ollama_generate_includes_system_prompt_in_payload():
    with patch("requests.post", return_value=_mock_response("ok")) as mock_post:
        _ollama_client().generate("query", system_prompt="You are a pharma expert.")
    payload = mock_post.call_args[1]["json"]
    assert payload.get("system") == "You are a pharma expert."


def test_ollama_generate_no_system_prompt_omits_system_key():
    with patch("requests.post", return_value=_mock_response("ok")) as mock_post:
        _ollama_client().generate("query")
    payload = mock_post.call_args[1]["json"]
    assert "system" not in payload


# ── OllamaClient.generate_json ────────────────────────────────────────────────


def test_ollama_generate_json_parses_valid_json():
    payload_json = json.dumps({"name": "ABC-123", "phase": "III"})
    with patch("requests.post", return_value=_mock_response(payload_json)):
        result = _ollama_client().generate_json("Extract molecule")
    assert result == {"name": "ABC-123", "phase": "III"}


def test_ollama_generate_json_returns_empty_dict_on_parse_error():
    with patch("requests.post", return_value=_mock_response("This is not JSON.")):
        result = _ollama_client().generate_json("Extract molecule")
    assert result == {}


def test_ollama_generate_json_returns_empty_dict_on_request_exception():
    with patch("requests.post", side_effect=requests.exceptions.RequestException("network")):
        result = _ollama_client().generate_json("Extract molecule")
    assert result == {}


def test_ollama_generate_json_prompt_includes_json_instruction():
    with patch("requests.post", return_value=_mock_response("{}")) as mock_post:
        _ollama_client().generate_json("Extract data")
    prompt = mock_post.call_args[1]["json"]["prompt"]
    assert "JSON" in prompt


# ── HuggingFaceClient.generate ────────────────────────────────────────────────


def _hf_client():
    return HuggingFaceClient(model="test/model")


def test_hf_generate_returns_generated_text():
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{"generated_text": "Semaglutide is a GLP-1 agonist."}]
    mock_resp.raise_for_status = MagicMock()
    with patch("requests.post", return_value=mock_resp):
        result = _hf_client().generate("Describe the drug")
    assert result == "Semaglutide is a GLP-1 agonist."


def test_hf_generate_returns_empty_on_request_exception():
    with patch("requests.post", side_effect=requests.exceptions.RequestException("timeout")):
        result = _hf_client().generate("test")
    assert result == ""


def test_hf_generate_json_parses_json_from_response():
    json_str = '{"name": "Drug-X", "phase": "II"}'
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{"generated_text": json_str}]
    mock_resp.raise_for_status = MagicMock()
    with patch("requests.post", return_value=mock_resp):
        result = _hf_client().generate_json("Extract molecule data")
    assert result["name"] == "Drug-X"


def test_hf_generate_json_returns_empty_dict_on_malformed_json():
    mock_resp = MagicMock()
    mock_resp.json.return_value = [{"generated_text": "Sorry, I cannot extract that."}]
    mock_resp.raise_for_status = MagicMock()
    with patch("requests.post", return_value=mock_resp):
        result = _hf_client().generate_json("Extract molecule data")
    assert result == {}
