# BON Movie Translator — design and validation plan

## Selected configuration

- Mode: hybrid (offline primary + optional online fallback).
- Quality target: balanced for Android arm64.
- Source languages: Chinese (zh), English (en), Japanese (ja), Korean (ko).
- Target language: Vietnamese (vi).
- Existing BON pipeline remains: Whisper ASR -> translation -> Korva TTS -> timeline/render.

## Model candidate

Primary candidate: Tencent Hy-MT2-1.8B, 2-bit GGUF.

Why this candidate:
- The upstream model explicitly supports zh, en, ja, ko and vi.
- The official 2-bit GGUF release is Apache-2.0.
- It is a translation model, not a general chat model.
- The 2-bit package is the balanced first candidate; the official Q4_K_M GGUF is about 1.13 GB and is too large to assume suitable for this phone.
- Tencent documents llama.cpp deployment and notes that its GGUF needs the STQ kernel from llama.cpp PR #19357. The Android integration must use a llama.cpp revision containing that support.

Upstream:
- Model: https://huggingface.co/tencent/Hy-MT2-1.8B
- 2-bit GGUF: https://huggingface.co/tencent/Hy-MT2-1.8B-2Bit-GGUF
- Runtime: https://github.com/ggml-org/llama.cpp
- Model instructions and license must be checked again at the exact model revision used for release.

## Hybrid behavior

1. Prefer local Hy-MT2 when its model is installed and the device has enough free memory.
2. If local inference cannot start, the user may choose an online translation adapter.
3. Do not hard-code an undocumented public endpoint as if it were a guaranteed free service. Public community endpoints can throttle, disappear, or change terms.
4. If neither route is available, stop with a clear error and preserve the source transcript. Never silently return untranslated text.
5. No Groq key is required for the offline path.

## Dialogue-aware translation pipeline

- Whisper segments are merged by the existing silence policy before translation.
- Keep a rolling context window of adjacent dialogue and speaker/character notes when available.
- Translate small chunks with overlap/context, but emit only the translation for the current chunk.
- Preserve segment IDs, timestamps, punctuation, names, and subtitle ordering.
- Validate that every non-empty source segment has exactly one non-empty translation.
- Retry transient runtime/network errors with bounded backoff; do not loop indefinitely.
- Do not use translation to alter timing. Timing fit remains a separate stage and must not clip speech.

## Memory and performance policy

- Load only one large neural model at a time.
- Release Whisper resources before loading the translator where possible; release translator before Korva synthesis.
- Use a small context window and a conservative thread count on Android.
- Check available RAM before loading. If below the tested threshold, use the optional online adapter or a smaller fallback; do not crash the app.
- Download the model separately from the APK, verify SHA-256, support resume/retry, and keep it in app-private storage.
- The 2-bit file size and real peak RAM must be measured by the smoke test and on the target Samsung device. Do not infer RAM needs from the file size alone.

## Validation gates before APK integration

1. CPU smoke test: model loads and returns non-empty Vietnamese for all four source languages.
2. Translation quality review: compare outputs with human-reviewed references for meaning, naturalness, names/pronouns, idioms, and subtitle brevity.
3. Android arm64 test: measure download size, peak RSS, tokens/second, time per segment, battery/thermal behavior, and crash rate.
4. Long-video test: verify chunk ordering, context carry-over, no missing segments, and stable progress reporting.
5. Only after these gates pass, add the JNI/llama.cpp engine and model installer to the Android app.

## Important limitation

This repository change starts a reproducible model smoke test and documents the architecture. It does not claim that the model has already been fine-tuned on film dialogue or that it has passed Android runtime testing. A BON-specific fine-tune would require a properly licensed parallel subtitle/dialogue corpus and a separate training run; first validate the upstream model before spending effort on fine-tuning.
