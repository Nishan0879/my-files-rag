"""Talks to Ollama on this laptop. Nothing is sent to the internet."""
import json
import time
import urllib.error
import urllib.request

import numpy as np

import config

# Ignore any system proxy, so requests never leave this computer.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class OllamaError(Exception):
    """A problem that we can explain to the user in simple words."""


def _open(path, body=None, timeout=600, tries=2):
    request = urllib.request.Request(
        config.OLLAMA_URL + path,
        None if body is None else json.dumps(body).encode("utf-8"),
        {"Content-Type": "application/json"},
    )
    try:
        return _opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 404 and body:
            raise OllamaError(f"The AI model {body['model']} is missing.") from e
        if e.code >= 500 and tries > 1:    # the model crashed: Ollama restarts it, so try again
            time.sleep(2)
            return _open(path, body, timeout, tries - 1)
        print(f"Ollama error: {e.read().decode('utf-8', 'replace')}")
        raise OllamaError("The AI model stopped working. Close big programs, such as games, and try again.") from e
    except OSError as e:
        raise OllamaError("Ollama is not running or did not answer. Open Ollama and try again.") from e


def post(path, body):
    with _open(path, body) as reply:
        return json.load(reply)


def stream(path, body):
    """Like post, but gives the reply bit by bit."""
    with _open(path, body) as reply:
        try:
            for line in reply:
                part = json.loads(line)
                if "error" in part:
                    raise OllamaError(f"Ollama had a problem: {part['error']}")
                yield part
        except OSError as e:
            raise OllamaError("Ollama stopped while it was writing. Please try again.") from e


def problem():
    """Return "" if Ollama is ready, or a message that says what is wrong."""
    try:
        with _open("/api/tags", timeout=5) as reply:
            names = {m["name"].removesuffix(":latest") for m in json.load(reply)["models"]}
    except OllamaError:
        return "Ollama is not running. Open Ollama from the Start menu, then reload this page."
    missing = [m for m in (config.CHAT_MODEL, config.EMBED_MODEL) if m not in names]
    if missing:
        return f"This AI model is missing: {', '.join(missing)}. Double-click setup.bat to download it."
    return ""


def embed(texts, prefix=""):
    """Turn texts into number lists (vectors) that can be compared by meaning."""
    vectors = []
    for i in range(0, len(texts), 16):
        vectors += post("/api/embed", {
            "model": config.EMBED_MODEL,
            "input": [prefix + t for t in texts[i:i + 16]],
            # Use the processor, so the graphics card is free for the answer model.
            "options": {"num_gpu": 0},
        })["embeddings"]
    v = np.array(vectors, dtype=np.float32)
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)
