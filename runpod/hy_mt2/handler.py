import os
import subprocess
import threading
import time
from pathlib import Path

import requests
import runpod

MODEL_REPO = os.getenv("HF_MODEL", "tencent/Hy-MT2-1.8B-2Bit-GGUF")
SERVER_URL = "http://127.0.0.1:8080"
BINARY = "/opt/llama.cpp/build/bin/llama-server"
LOG_PATH = Path("/tmp/bon-hy-mt2.log")
_lock = threading.Lock()
_process = None
_log = None

LANGUAGES = {"zh": "Chinese", "en": "English", "ja": "Japanese", "ko": "Korean"}


def ensure_server():
    global _process, _log
    with _lock:
        if _process is not None and _process.poll() is None:
            try:
                if requests.get(f"{SERVER_URL}/health", timeout=2).ok:
                    return
            except requests.RequestException:
                pass

        if not Path(BINARY).is_file():
            raise RuntimeError(f"llama-server binary missing: {BINARY}")

        env = os.environ.copy()
        env.setdefault("HF_HOME", "/runpod-volume/huggingface")
        env.setdefault("LLAMA_CACHE", "/runpod-volume/llama-cache")
        Path(env["HF_HOME"]).mkdir(parents=True, exist_ok=True)
        Path(env["LLAMA_CACHE"]).mkdir(parents=True, exist_ok=True)
        _log = LOG_PATH.open("a", encoding="utf-8")
        _process = subprocess.Popen(
            [BINARY, "-hf", MODEL_REPO, "--host", "127.0.0.1",
             "--port", "8080", "-ngl", "99", "-c", "4096",
             "-np", "1", "--jinja"],
            stdout=_log, stderr=subprocess.STDOUT, env=env
        )

    deadline = time.monotonic() + 1800
    last_error = None
    while time.monotonic() < deadline:
        if _process.poll() is not None:
            _log.flush()
            tail = LOG_PATH.read_text(encoding="utf-8", errors="replace")[-10000:]
            raise RuntimeError(f"llama-server exited ({_process.returncode}): {tail}")
        try:
            if requests.get(f"{SERVER_URL}/health", timeout=5).ok:
                return
        except requests.RequestException as exc:
            last_error = str(exc)
        time.sleep(3)
    raise TimeoutError(f"Model startup timed out. Last error: {last_error}")


def handler(job):
    payload = job.get("input") or {}
    text = payload.get("text", "")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("input.text is required")
    text = text.strip()
    if len(text) > 12000:
        raise ValueError("text exceeds 12000 characters; split into smaller dialogue chunks")

    source = str(payload.get("source_language", "auto")).lower().strip()
    if source not in (*LANGUAGES.keys(), "auto"):
        raise ValueError("source_language must be auto, zh, en, ja, or ko")
    context = str(payload.get("context", ""))[:4000]
    source_name = LANGUAGES.get(source, "the detected source language")

    ensure_server()
    request = {
        "model": MODEL_REPO,
        "messages": [
            {"role": "system", "content":
             "You are BON Movie Translator. Translate the dialogue into natural spoken Vietnamese suitable for dubbing. "
             "Preserve meaning, emotion, names, relationships and intent. Do not summarize, omit, or explain. "
             "Return only the Vietnamese translation."},
            {"role": "user", "content":
             f"Source language: {source_name}. Target language: Vietnamese.\n"
             + (f"Adjacent dialogue for context only (do not translate):\n{context}\n" if context else "")
             + f"Dialogue to translate:\n{text}"}
        ],
        "temperature": 0.1,
        "top_p": 0.6,
        "max_tokens": 1024,
        "stream": False
    }
    response = requests.post(f"{SERVER_URL}/v1/chat/completions", json=request, timeout=(15, 300))
    response.raise_for_status()
    data = response.json()
    translated = data["choices"][0]["message"]["content"].strip()
    if not translated:
        raise RuntimeError("Hy-MT2 returned an empty translation")
    return {"translation": translated, "source_language": source, "target_language": "vi"}


runpod.serverless.start({"handler": handler})
