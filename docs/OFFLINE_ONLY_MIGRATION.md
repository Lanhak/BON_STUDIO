# Offline-only migration plan

## Non-negotiable requirement

No paid inference provider and no cloud GPU is allowed in the movie processing path. The Android app must not require API keys, billing accounts, or a paid server. Vercel may remain only as a static/status host; it must not proxy inference.

## Candidate source projects

- llama.cpp: https://github.com/ggml-org/llama.cpp — local CPU inference runtime. BON's existing model candidate requires the Tencent STQ/int2 kernel revision already referenced by the previous smoke-test workflow.
- Tencent Hy-MT2 1.8B: https://huggingface.co/tencent/Hy-MT2-1.8B — translation model for Chinese, English, Japanese, and Korean to Vietnamese. The 2-bit GGUF candidate is about 601 MB; weights are not bundled in the APK.
- whisper.cpp: https://github.com/ggml-org/whisper.cpp — local ASR.
- Supertonic: https://github.com/supertone-inc/supertonic — local TTS runtime; BON already has Korva/Supertonic assets in its previous app pipeline.
- aiTranslator: https://github.com/simondrow/aiTranslator — MIT-licensed Android/Flutter reference for local Whisper, ONNX NLLB and system TTS. Its NLLB model weights are CC-BY-NC 4.0, so they must not be assumed suitable for commercial redistribution. This is a reference implementation, not a drop-in movie-dubbing engine.

## Why Hy-MT2 is the first translation candidate

BON already has a Hy-MT2 1.8B 2-bit GGUF packaging experiment and a CPU smoke-test workflow. Keeping that model/runtime family avoids switching to a second large translation stack. The existing Cog/Replicate wrapper has been removed because it was a billed cloud inference path. The model must instead be loaded locally by llama.cpp.

The model archive is downloaded on demand, verified by SHA-256, and stored outside the APK. The app must show download progress and allow retry/resume. No model weights are downloaded or run by a Vercel function.

## Required implementation phases

1. Android local translator: add an arm64 llama.cpp runtime with STQ/int2 support; download the GGUF to app-private storage; start a local inference process/library; translate bounded dialogue chunks with adjacent context; return one result per source segment.
2. ASR: restore/use local whisper.cpp only. Remove WhisperOnlineEngine, Groq key settings, Groq endpoints, and all online-ASR fallbacks.
3. Translation: remove GroqTranslator and its API-key UI. Add an offline HyMt2Translator adapter. No silent fallback to an external API.
4. Dubbing: retain local Korva/Supertonic or Android TTS; preserve the selected male/female/both voice mode. Merge dialogue across continuous speech and split only at silence.
5. Resource management: load one large model at a time where possible; cap CPU threads; release ASR memory before translation and translation memory before TTS. If RAM is insufficient, show a clear error instead of invoking a cloud service.
6. Validation: CPU/arm64 smoke tests for zh/en/ja/ko to vi; checksum verification; peak RSS; tokens/sec; 5–10 minute and long-video tests; missing-segment checks; output audio duration and mux validation.

## Device compatibility gate

Do not claim compatibility based only on GGUF file size. Measure peak resident memory, startup time, translation speed, thermal throttling, and crash rate on the actual target phone. If the device cannot run Hy-MT2 reliably, select a smaller local model or reduce the feature scope; do not silently re-enable paid APIs.

## Status

The Vercel translation endpoint now returns 410 cloud_translation_disabled, and the Replicate/RunPod deployment paths have been removed from the repository. The Android ZIP still contains Groq-related code/patch scripts. Therefore the current APK is not yet fully offline. The next code change must replace those Android components and then build/test the new APK.
