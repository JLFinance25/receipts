"""Talks to a local Ollama server. No API key, no account, notes never leave the user's machine/network."""
from __future__ import annotations

import json
import os

import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
DEFAULT_MODEL = os.getenv("QUIZ_MODEL", "gemma4:e4b")
TIMEOUT = float(os.getenv("LLM_TIMEOUT_S", "240"))


class ServiceDown(Exception):
    """The AI server could not be reached or timed out."""


class BadOutput(Exception):
    """The AI answered, but not in the format we asked for."""


QUESTION_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 4},
                    "answer_index": {"type": "integer"},
                    "source_quote": {"type": "string"},
                    "explanation": {"type": "string"},
                },
                "required": ["question", "options", "answer_index", "source_quote", "explanation"],
            },
        }
    },
    "required": ["questions"],
}


def chat_json(system: str, user: str, model: str | None = None, temperature: float = 0.4) -> dict:
    body = {
        "model": model or DEFAULT_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "format": QUESTION_SCHEMA,
        "stream": False,
        "think": False,
        "options": {"temperature": temperature, "num_ctx": 16384},
    }
    if os.environ.get("QUIZ_NUM_GPU"):  # "0" = processor only, for the ordinary-computer test
        body["options"]["num_gpu"] = int(os.environ["QUIZ_NUM_GPU"])
    try:
        r = httpx.post(f"{OLLAMA_URL}/api/chat", json=body, timeout=TIMEOUT)
    except httpx.HTTPError as e:  # connect/read/write/pool timeouts, dropped connections, protocol errors
        raise ServiceDown("Could not reach the AI model server. Is it running?") from e  # cause kept in the traceback
    if r.status_code == 404:
        raise ServiceDown(f"The AI model '{body['model']}' is not installed on the model server.")
    if r.status_code >= 400:
        raise ServiceDown(f"The AI model server had an error (HTTP {r.status_code}).")
    try:
        reply = r.json()
    except ValueError as e:
        raise BadOutput("The AI model server sent a reply that was not JSON.") from e
    msg = reply.get("message") if isinstance(reply, dict) else None
    content = msg.get("content", "") if isinstance(msg, dict) else ""
    if not isinstance(content, str):
        raise BadOutput("The AI reply had no text in it.")
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise BadOutput("The AI reply was not valid JSON.") from e
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        raise BadOutput("The AI reply had no question list.")
    return data


def is_up() -> bool:
    try:
        return httpx.get(f"{OLLAMA_URL}/api/version", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False
