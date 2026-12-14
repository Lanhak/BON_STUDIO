# BON STUDIO — Movie Translator

BON STUDIO keeps its existing video, Whisper ASR, Korva/TTS, FFmpeg, and user-interface pipeline. The translation stage is being replaced with a local ONNX model.

## Translation architecture

- Translation: NLLB-200 distilled 600M INT8 mobile ONNX, running on-device through ONNX Runtime Android.
- Supported source languages: Chinese (zh), English (en), Japanese (ja), Korean (ko); Vietnamese (vi) is the configured target.
- Model download: about 658 MB, downloaded on first use to app-private storage and checked against pinned SHA-256 hashes. Model weights are not bundled in the APK.
- Inference: local only; translation text is not sent to Groq, Replicate, RunPod, or Vercel.
- Whisper ASR remains on the existing path and is not being rewritten in this change. If the current build uses Groq Whisper, its existing key/network requirements remain for speech recognition only.
- Korva/TTS, FFmpeg, subtitle timing, video muxing, and UI are unchanged.

## Cost and privacy

There is no paid translation inference service or cloud GPU in the translation path. The first model download requires an internet connection; after download, ONNX translation runs locally. The existing ASR path is separate and unchanged.

## Model license and device requirements

The app-side ONNX engine is adapted from the MIT-licensed [Gloss Android project](https://github.com/ADPer0705/gloss). The model weights are separately licensed CC-BY-NC-4.0 (non-commercial use only); see [third-party notices](android/onnx/THIRD_PARTY_NOTICES.md).

The mobile-optimized model is about 658 MB on disk and was reported by its maintainer to peak around 1.4 GB RAM on a Mac benchmark. Actual speed and peak memory must still be verified on the target Samsung device. A successful APK build alone does not prove on-device translation works.

## Build

The Android build workflow patches the existing V6 project to use the local ONNX translator while retaining the existing ASR/TTS pipeline. It builds a debug APK through GitHub Actions.
