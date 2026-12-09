"""Exercises the REAL openai SDK code path in shopunow/llm.py against a local fake
OpenAI-compatible server (no internet, no key). Proves request/response wiring, structured-output
parsing, the JSON-instruction retry, and error -> labelled fallback. It does NOT prove that Gemini
itself classifies well - that is what scripts/smoke_test_live.py and the live evaluation are for.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from shopunow.classifier import LLMClassifier, QueryClassifier, _LLMClassificationOut
from shopunow.llm import LLMClient, LLMError

GOOD = {"sentiment": "neutral", "department": "billing", "ambiguous": False, "candidate_departments": [],
        "personal_record_request": False, "sentiment_cues": []}


class FakeProvider(BaseHTTPRequestHandler):
    mode = "good"
    requests = []

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeProvider.requests.append(body)
        if FakeProvider.mode == "auth":
            return self._send(401, {"error": {"message": "bad key", "type": "invalid_request_error"}})
        if FakeProvider.mode == "always_500" or (FakeProvider.mode == "flaky_500" and len(FakeProvider.requests) == 1):
            return self._send(500, {"error": {"message": "server error", "type": "server_error"}})
        if FakeProvider.mode == "rate_limited":
            return self._send(429, {"error": {"message": "quota exceeded", "type": "rate_limit_error"}})
        if FakeProvider.mode == "schema_rejected" and "response_format" in body:
            return self._send(400, {"error": {"message": "response_format not supported"}})
        content = {"good": json.dumps(GOOD), "schema_rejected": "```json\n" + json.dumps(GOOD) + "\n```",
                   "garbage": "I think this is probably billing."}[
                       "good" if FakeProvider.mode == "flaky_500" else FakeProvider.mode]
        self._send(200, {"id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                         "choices": [{"index": 0, "finish_reason": "stop",
                                      "message": {"role": "assistant", "content": content}}]})

    def _send(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture
def provider(tmp_settings, monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    srv = HTTPServer(("127.0.0.1", 0), FakeProvider)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    tmp_settings.llm_api_key = "test-key-not-real"
    tmp_settings.llm_base_url = f"http://127.0.0.1:{srv.server_port}/v1"
    tmp_settings.llm_model = "fake-model"
    FakeProvider.requests = []
    yield tmp_settings
    srv.shutdown()


def test_structured_output_path(provider):
    FakeProvider.mode = "good"
    r = QueryClassifier(primary=LLMClassifier(LLMClient(provider))).classify("Where is my invoice?", "customer")
    assert r.source == "llm" and r.model == "fake-model" and r.classification.department == "billing"
    assert "response_format" in FakeProvider.requests[0]  # schema was sent to the provider


def test_schema_rejected_then_json_instruction_retry(provider):
    FakeProvider.mode = "schema_rejected"
    r = QueryClassifier(primary=LLMClassifier(LLMClient(provider))).classify("Where is my invoice?", "customer")
    assert r.source == "llm" and len(FakeProvider.requests) == 2


def test_auth_error_becomes_labelled_fallback(provider):
    FakeProvider.mode = "auth"
    with pytest.raises(LLMError, match="authentication"):
        LLMClient(provider).complete_json("s", "u", _LLMClassificationOut)
    r = QueryClassifier(primary=LLMClassifier(LLMClient(provider))).classify("Where is my invoice?", "customer")
    assert r.source == "rules_fallback" and "authentication" in r.error


def test_non_json_output_becomes_labelled_fallback(provider):
    FakeProvider.mode = "garbage"
    r = QueryClassifier(primary=LLMClassifier(LLMClient(provider))).classify("Where is my invoice?", "customer")
    assert r.source == "rules_fallback"


@pytest.fixture
def no_waits(monkeypatch):
    import shopunow.llm as llm_module

    monkeypatch.setattr(llm_module, "RETRY_WAITS_S", (0.0, 0.0))


def test_transient_500_is_retried_then_succeeds(provider, no_waits):
    FakeProvider.mode = "flaky_500"
    r = QueryClassifier(primary=LLMClassifier(LLMClient(provider))).classify("Where is my invoice?", "customer")
    assert r.source == "llm" and len(FakeProvider.requests) == 2


def test_persistent_500_exhausts_three_attempts_then_labelled_fallback(provider, no_waits):
    FakeProvider.mode = "always_500"
    r = QueryClassifier(primary=LLMClassifier(LLMClient(provider))).classify("Where is my invoice?", "customer")
    assert r.source == "rules_fallback" and "InternalServerError" in r.error
    assert len(FakeProvider.requests) == 3  # one attempt plus two retries, no more


def test_rate_limit_is_not_retried(provider, no_waits):
    FakeProvider.mode = "rate_limited"
    with pytest.raises(LLMError, match="rate limit"):
        LLMClient(provider).complete_json("s", "u", _LLMClassificationOut)
    assert len(FakeProvider.requests) == 1


def test_no_key_means_no_client(tmp_settings):
    with pytest.raises(LLMError, match="No LLM API key"):
        LLMClient(tmp_settings)
