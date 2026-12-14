"""Replicate Cog predictor for BON Movie Translator (Hy-MT2 1.8B 2-bit).

The model is downloaded by llama.cpp on first container startup. The Cog
predictor keeps one llama-server process alive and sends translation requests
to its local OpenAI-compatible API.
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional

import requests


MODEL_REPO = "tencent/Hy-MT2-1.8B-2Bit-GGUF"
SERVER_URL = "http://127.0.0.1:8080"
MODEL_DIR = Path("/root/.cache/llama.cpp")
LOG_PATH = Path("/tmp/bon-hymt2-llama-server.log")

LANGUAGES = {
    "zh": "Chinese",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
}


class Predictor:
    def setup(self) -> None:
        binary = Path("/src/llama.cpp/build/bin/llama-server")
        if not binary.is_file():
            raise RuntimeError(f"llama-server binary not found: {binary}")

        env = os.environ.copy()
        env.setdefault("HF_HOME", "/root/.cache/huggingface")
        env.setdefault("LLAMA_CACHE", str(MODEL_DIR))
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._log = LOG_PATH.open("w", encoding="utf-8")
        self._lock = threading.Lock()
        self._process = subprocess.Popen(
            [
                str(binary),
                "-hf", MODEL_REPO,
                "--host", "127.0.0.1",
                "--port", "8080",
                "-ngl", "0",
                "-c", "4096",
                "-np", "1",
                "--jinja",
            ],
            stdout=self._log,
            stderr=subprocess.STDOUT,
            env=env,
        )

        deadline = time.monotonic() + 1800
        last_error = None
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                self._log.flush()
                tail = LOG_PATH.read_text(encoding="utf-8", errors="replace")[-12000:]
                raise RuntimeError(
                    f"llama-server exited with code {self._process.returncode}. Logs:\n{tail}"
                )
            try:
                response = requests.get(f"{SERVER_URL}/health", timeout=5)
                if response.ok:
                    return
            except requests.RequestException as exc:
                last_error = str(exc)
            time.sleep(3)

        self._process.terminate()
        self._process.wait(timeout=20)
        self._log.flush()
        tail = LOG_PATH.read_text(encoding="utf-8", errors="replace")[-12000:]
        raise TimeoutError(
            f"Hy-MT2 did not become ready within 30 minutes. "
            f"Last health error: {last_error}. Logs:\n{tail}"
        )

    def predict(
        self,
        text: str,
        source_language: str = "auto",
        context: Optional[str] = None,
    ) -> str:
        source_text = (text or "").strip()
        if not source_text:
            raise ValueError("text must not be empty")
        if len(source_text) > 12000:
            raise ValueError("text is too long; split dialogue into smaller chunks")

        lang = (source_language or "auto").lower().strip()
        if lang not in (*LANGUAGES.keys(), "auto"):
            raise ValueError("source_language must be one of: auto, zh, en, ja, ko")
        source_name = LANGUAGES.get(lang, "the detected source language")

        system_prompt = (
            "You are the translation engine for BON Movie Translator. "
            "Translate dialogue into natural spoken Vietnamese suitable for dubbing. "
            "Preserve meaning, emotion, names, relationships, and intent. "
            "Do not summarize, omit, censor, or add explanations. "
            "Return only the Vietnamese translation."
        )
        user_parts = [f"Source language: {source_name}. Target language: Vietnamese."]
        if context and context.strip():
            user_parts.append(
                "Adjacent dialogue for context only (do not translate this part):\n"
                + context.strip()[:4000]
            )
        user_parts.append("Dialogue to translate:\n" + source_text)
        payload = {
            "model": MODEL_REPO,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "\n\n".join(user_parts)},
            ],
            "temperature": 0.1,
            "top_p": 0.6,
            "max_tokens": 1024,
            "stream": False,
        }

        with self._lock:
            try:
                response = requests.post(
                    f"{SERVER_URL}/v1/chat/completions",
                    json=payload,
                    timeout=(15, 300),
                )
                response.raise_for_status()
                data = response.json()
            except requests.RequestException as exc:
                raise RuntimeError(f"Hy-MT2 inference request failed: {exc}") from exc

        try:
            translated = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected llama-server response: {data}") from exc
        if not translated:
            raise RuntimeError("Hy-MT2 returned an empty translation")
        return translated

    def __del__(self) -> None:
        process = getattr(self, "_process", None)
        if process is not None and process.poll() is None:
            process.terminate()
