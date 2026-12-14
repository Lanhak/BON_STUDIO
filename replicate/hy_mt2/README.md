# BON Movie Translator — Replicate Hy-MT2 endpoint

This Cog package exposes Tencent Hy-MT2 1.8B 2-bit GGUF as a Replicate
prediction API. It is a cloud translation service; the Android device does
not load the model into its own RAM.

## Model

- Upstream weights: `tencent/Hy-MT2-1.8B-2Bit-GGUF`
- GGUF file: `Hy-MT2-1.8B-2Bit.gguf` (about 601 MB)
- Runtime: llama.cpp with Tencent's required STQ/int2 support from PR #19357
- Inputs: text, source_language (`auto|zh|en|ja|ko`), optional context
- Output: Vietnamese translation text

## Build and push

Run these commands in a Linux environment with Docker and Cog installed:

```bash
cd replicate/hy_mt2
cog build
cog push r8.im/lanhak/bon_ai
```

The first model startup downloads the public GGUF from Hugging Face. The
container build compiles llama.cpp; startup downloads weights and starts one
persistent local llama-server process.

## API input

```json
{
  "input": {
    "text": "你以为我会相信你吗？",
    "source_language": "zh",
    "context": "Previous line of dialogue, if useful."
  }
}
```

The output is a string containing the Vietnamese translation.

## Important

- This package is an initial deployment candidate, not a validated release.
  It must pass a Cog build, model startup, and all four language smoke tests
  before the Android app is pointed at it.
- The current build is CPU-only (`-ngl 0`) to avoid assuming GPU kernel
  compatibility. Latency and cost must be measured before production use.
- Replicate usage is billed according to the selected compute and runtime.
- Never put a Replicate API token in the Android APK. Keep it on a trusted
  backend/proxy and let the APK call that backend.
- The API handles text only. BON STUDIO should send translated subtitle/dialogue
  chunks, not upload the entire movie to this model.
