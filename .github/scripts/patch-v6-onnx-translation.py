from pathlib import Path
import re
import shutil

repo_root = Path(__file__).resolve().parents[2]
source_root = Path("source")
settings = next(source_root.rglob("settings.gradle"), None) or next(source_root.rglob("settings.gradle.kts"), None)
if settings is None:
    raise SystemExit("Cannot locate Android settings.gradle")
project = settings.parent
app_gradle = project / "app" / "build.gradle"
root_gradle = project / "build.gradle"
if not app_gradle.is_file() or not root_gradle.is_file():
    raise SystemExit("Expected Groovy root and app build.gradle")

root_text = root_gradle.read_text()
app_text = app_gradle.read_text()

# Support both legacy buildscript/classpath and modern plugins DSL.
if "kotlin-gradle-plugin" not in root_text and "org.jetbrains.kotlin.android" not in root_text:
    match = re.search(r"(buildscript\s*\{[\s\S]*?dependencies\s*\{)", root_text)
    if match:
        root_text = root_text[:match.end()] + "\n        classpath 'org.jetbrains.kotlin:kotlin-gradle-plugin:2.1.20'\n" + root_text[match.end():]
    else:
        plugins = re.search(r"plugins\s*\{", root_text)
        if not plugins:
            raise SystemExit("Root Gradle has neither buildscript dependencies nor plugins DSL")
        root_text = root_text[:plugins.end()] + "\n    id 'org.jetbrains.kotlin.android' version '2.1.20' apply false" + root_text[plugins.end():]
    root_gradle.write_text(root_text)


if "kotlin-android" not in app_text and "org.jetbrains.kotlin.android" not in app_text:
    plugins = re.search(r"plugins\s*\{", app_text)
    if plugins:
        app_text = app_text[:plugins.end()] + "\n    id 'org.jetbrains.kotlin.android'\n" + app_text[plugins.end():]
    else:
        match = re.search(r"apply plugin:\s*['\"]com\.android\.application['\"]", app_text)
        if not match:
            raise SystemExit("Android application plugin declaration not found")
        app_text = app_text[:match.end()] + "\napply plugin: 'kotlin-android'" + app_text[match.end():]

match = re.search(r"dependencies\s*\{", app_text)
if not match:
    raise SystemExit("App dependencies block not found")
dependency_lines = ""
    dependency_lines += "\n    implementation 'com.microsoft.onnxruntime:onnxruntime-android:1.20.0'"
    dependency_lines += "\\n    implementation 'com.microsoft.onnxruntime:onnxruntime-android:1.20.0'"
    dependency_lines += "\n    implementation 'com.google.code.gson:gson:2.10.1'"
    dependency_lines += "\\n    implementation 'com.google.code.gson:gson:2.10.1'"
if dependency_lines:
    app_text = app_text[:match.end()] + dependency_lines + app_text[match.end():]
app_gradle.write_text(app_text)

package_dir = project / "app/src/main/java/com/bon/studio/engine/onnx"
package_dir.mkdir(parents=True, exist_ok=True)
for name in ("NllbTokenizer.kt", "NllbTranslatorEngine.kt", "OnnxTranslationManager.kt"):
    src = repo_root / "android" / "onnx" / name
    if not src.is_file():
        raise SystemExit("Missing ONNX source: " + str(src))
    shutil.copy2(src, package_dir / name)

groq = next((project / "app/src/main/java").rglob("GroqTranslator.java"), None)
if groq is None:
    raise SystemExit("GroqTranslator.java not found")
text = groq.read_text()
signature = "public static String translate(Context c,String text,String sourceLanguage,String targetLanguage) throws Exception"
start = text.find(signature)
if start < 0:
    raise SystemExit("Multilingual translate method not found; run patch-v6-multilingual.py first")
brace = text.find("{", start)
depth = 0
end = -1
for i in range(brace, len(text)):
    if text[i] == "{":
        depth += 1
    elif text[i] == "}":
        depth -= 1
        if depth == 0:
            end = i + 1
            break
if end < 0:
    raise SystemExit("Could not parse Groq translate method")
replacement = signature + """ {
        return com.bon.studio.engine.onnx.OnnxTranslationManager.translateBlocking(
            c, text, sourceLanguage, targetLanguage
        );
    }"""
text = text[:start] + replacement + text[end:]
groq.write_text(text)
print("Installed ONNX NLLB translation. Whisper/ASR and TTS sources were not modified.")
