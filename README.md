# BON STUDIO — Offline-first movie translator

BON STUDIO is being migrated to a **local-only inference architecture**. Translation, speech recognition, and dubbing are intended to run on the Android device (or an explicitly configured local Termux service), not through paid cloud inference APIs.

## Cost policy

- No Replicate, RunPod, Groq, OpenAI, or other paid inference API in the processing path.
- No cloud GPU deployment.
- Public source repositories and model downloads may be used, but downloading model files requires internet and storage.
- GitHub Actions / Vercel are build and status infrastructure only; they do not run translation inference.

## Target processing pipeline

1. FFmpeg extracts audio and later muxes the dubbed track.
2. whisper.cpp performs local speech recognition.
3. Tencent Hy-MT2 1.8B 2-bit GGUF is the leading local translation candidate, through llama.cpp with the required STQ/int2 support.
4. Korva/Supertonic or Android system TTS generates speech locally.
5. Dialogue segments are joined across continuous speech and split at silence gaps; timing must not clip the generated speech.

## Current migration status

- [x] Disable the Vercel cloud translation endpoint.
- [x] Remove the Replicate deployment workflow and Cog prediction package.
- [x] Remove the RunPod deployment files.
- [ ] Replace Groq Whisper and Groq translation in the Android source archive.
- [ ] Integrate and validate local Hy-MT2 inference on Android/Termux arm64.
- [ ] Verify model download, checksum, memory use, speed, long-video stability, and final audio muxing on the target phone.
- [ ] Build and test a new APK.

**Important:** The migration is not complete yet. The current Android source archive still contains Groq-related build patches. Do not treat the app as offline-only until those are replaced and the APK passes the offline tests.

See docs/OFFLINE_ONLY_MIGRATION.md for the implementation plan and model constraints.
