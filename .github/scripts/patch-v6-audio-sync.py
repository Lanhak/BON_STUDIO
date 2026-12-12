from pathlib import Path
import sys

root = Path("source")
candidates = list(root.rglob("DialogueSegmenter.java"))
if not candidates:
    raise SystemExit("DialogueSegmenter.java not found")
engine = candidates[0].parent
seg = engine / "DialogueSegmenter.java"
s = seg.read_text(encoding="utf-8")
old = "public static final long DEFAULT_SILENCE_GAP_MS = 1500L;"
new = "public static final long DEFAULT_SILENCE_GAP_MS = 800L;"
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise SystemExit("Silence threshold marker not found; refusing unsafe patch")
s = s.replace("unless the silence gap exceeds 1.5 seconds.", "unless the silence gap exceeds 0.8 seconds.")
seg.write_text(s, encoding="utf-8")

render = engine / "DubbingRenderPipeline.java"
r = render.read_text(encoding="utf-8")
old_call = """                tts.synthesizeToWav(text,part,1.0f,16,targetLanguage);voiceFiles.add(part);"""
new_call = """                // First synthesize naturally. If the speech would run into the next
                // source dialogue start, retry with a small Korva duration adjustment.
                tts.synthesizeToWav(text,part,1.0f,16,targetLanguage);
                if (i + 1 < prep.segments.size()) {
                    long availableMs = prep.segments.get(i + 1).startMs - seg.startMs - 80L;
                    if (availableMs > 0) {
                        long generatedMs;
                        try (PcmWav generated = new PcmWav(part)) {
                            generatedMs = generated.samples() * 1000L / generated.sampleRate;
                        }
                        if (generatedMs > availableMs) {
                            float requiredSpeed = (float) generatedMs / (float) availableMs;
                            // Keep voice natural: never exceed a modest 12% speed increase.
                            float adjustedSpeed = Math.min(1.12f, Math.max(1.0f, requiredSpeed));
                            if (adjustedSpeed > 1.005f) {
                                tts.synthesizeToWav(text,part,adjustedSpeed,16,targetLanguage);
                            }
                        }
                    }
                }
                voiceFiles.add(part);"""
if old_call in r:
    r = r.replace(old_call, new_call, 1)
elif "small Korva duration adjustment" not in r:
    raise SystemExit("TTS synthesis call marker not found; refusing unsafe patch")
render.write_text(r, encoding="utf-8")

mixer = engine / "DubbingAudioMixer.java"
m = mixer.read_text(encoding="utf-8")
old_len = "long outSamples=Math.max(sourceSamples,requiredSamples);"
new_len = "// Keep the dub track on the source timeline; never extend audio past the source duration.\n            long outSamples=sourceSamples;"
if old_len in m:
    m = m.replace(old_len, new_len, 1)
elif new_len not in m:
    raise SystemExit("Mixer output-duration marker not found; refusing unsafe patch")
mixer.write_text(m, encoding="utf-8")

print("Patched 800 ms silence grouping, bounded Korva timing adjustment, and source-length-locked audio timeline.")
