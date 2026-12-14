# BON STUDIO — ONNX translation migration

## Scope

Only the translation engine is replaced. Existing Whisper ASR, Korva/Supertonic TTS, FFmpeg, video timeline, subtitle export, and UI must remain unchanged.

## Selected local translation model

- Model: `ADPer/nllb-200-distilled-600M-mobile`, pinned revision `c998583de40ac4331dce8e8d7254d4456696133a`.
- Format/runtime: memory-lean INT8 ONNX + ONNX Runtime Android.
- Languages: `zho_Hans`, `eng_Latn`, `jpn_Jpan`, `kor_Hang` to `vie_Latn`.
- Download: six model/tokenizer files, total 658,182,611 bytes (about 628 MiB), downloaded on demand and SHA-256 verified.
- Storage: app-private `files/models/bon-nllb-onnx`; external ONNX weight files must remain beside their `.onnx` graph files.
- Inference: local CPU, two intra-op threads; no cloud translation fallback.

## Integration

The Android build adds Kotlin Android, ONNX Runtime Android, and Gson; copies the NLLB tokenizer and ONNX engine; and redirects only `GroqTranslator.translate(..., targetLanguage)` to `OnnxTranslationManager`. The API-key helper methods remain for the unchanged WhisperOnlineEngine. `translateLong` retains its existing chunking and calls the new local translator per chunk.

## Model and code licensing

The Android ONNX engine/tokenizer are adapted from the MIT-licensed Gloss project; attribution is in `android/onnx/THIRD_PARTY_NOTICES.md`. Model weights are CC-BY-NC-4.0, inherited from Meta's NLLB-200; non-commercial use only. Do not redistribute commercially without obtaining appropriate rights.

## Validation gates

1. Build the APK and verify no source changes were made to Whisper ASR, Korva/TTS, FFmpeg, or video timeline code.
2. First-run download: verify all six files and SHA-256 hashes; support resume after interrupted download.
3. Run real translation tests for zh/en/ja/ko to vi on Android, checking names, pronouns, idioms, sentence order, and non-empty output.
4. Measure actual RAM, CPU speed, heat, and battery use on the target phone. The upstream mobile model reports approximately 1.4 GB peak RAM in a Mac benchmark; this is not a guarantee for Android.
5. Run a full video test to confirm the unchanged ASR/TTS/mux pipeline still works with translated segments.

## Status

The ONNX tokenizer, engine, model manager, and build patch have been added to the repository. The APK build and device inference test are still required before declaring the replacement complete.
