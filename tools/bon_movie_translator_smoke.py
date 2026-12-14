#!/usr/bin/env python3
"""CPU smoke test for the BON Movie Translator Hy-MT2 GGUF candidate.

The script intentionally checks runtime viability, not translation quality.
Human review is required for idioms, context, names, pronouns and subtitle style.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

MODEL_REPO = "tencent/Hy-MT2-1.8B-2Bit-GGUF"
CASES = [
    {
        "id": "zh_vi",
        "source": "zh",
        "source_name": "Chinese",
        "text": "你以为我会相信你吗？上次你也是这么说的。别再骗我了。",
        "must_contain": ["",],
    },
    {
        "id": "en_vi",
        "source": "en",
        "source_name": "English",
        "text": "You said you'd come back for me. I waited all night. Don't make promises you can't keep.",
        "must_contain": ["",],
    },
    {
        "id": "ja_vi",
        "source": "ja",
        "source_name": "Japanese",
        "text": "どうして何も言ってくれなかったの？ずっとあなたを信じていたのに。",
        "must_contain": ["",],
    },
    {
        "id": "ko_vi",
        "source": "ko",
        "source_name": "Korean",
        "text": "왜 이제 와서 그런 말을 해요? 난 아직도 당신을 기다리고 있었어요.",
        "must_contain": ["",],
    },
]


def run_case(binary: str, case: dict, timeout: int) -> dict:
    prompt = (
        f"Translate the following {case['source_name']} dialogue into Vietnamese. "
        "Use natural spoken Vietnamese suitable for a film dub. Preserve the meaning, "
        "emotion, names and relationship implied by the dialogue. Use concise wording. "
        "Output only the Vietnamese translation, without explanations.\n\n"
        f"{case['text']}"
    )
    cmd = [
        binary, "cli", "-hf", MODEL_REPO,
        "-p", prompt, "--jinja", "-ngl", "0", "-n", "160",
        "--temp", "0.2", "--top-p", "0.6", "--top-k", "20",
        "--repeat-penalty", "1.05", "--no-display-prompt",
    ]
    started = time.time()
    proc = subprocess.run(cmd, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=timeout)
    elapsed = time.time() - started
    output = proc.stdout.strip()
    if proc.returncode != 0:
        raise RuntimeError(f"{case['id']} failed (exit {proc.returncode}):\n{output[-5000:]}")
    if not output:
        raise RuntimeError(f"{case['id']} returned empty output")
    return {
        "id": case["id"],
        "source_language": case["source"],
        "seconds": round(elapsed, 2),
        "exit_code": proc.returncode,
        "raw_output": output,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=os.environ.get("LLAMA_APP", "./llama.cpp/build/bin/llama"))
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--output", default="bon-movie-translator-smoke.json")
    parser.add_argument("--languages", default="zh,en,ja,ko")
    args = parser.parse_args()

    wanted = set(args.languages.split(","))
    selected = [case for case in CASES if case["source"] in wanted]
    if wanted != {case["source"] for case in selected}:
        print("Unsupported language requested", file=sys.stderr)
        return 2

    results = []
    failures = []
    for case in selected:
        print(f"=== Testing {case['id']} ===", flush=True)
        try:
            result = run_case(args.binary, case, args.timeout)
            results.append(result)
            print(f"PASS {case['id']} in {result['seconds']}s", flush=True)
            print(result["raw_output"][-2500:], flush=True)
        except Exception as exc:
            failures.append({"id": case["id"], "error": str(exc)})
            print(f"FAIL {case['id']}: {exc}", file=sys.stderr, flush=True)

    report = {
        "model": MODEL_REPO,
        "target_language": "vi",
        "test_type": "runtime_smoke_only_not_quality_score",
        "passed": len(results),
        "failed": len(failures),
        "results": results,
        "failures": failures,
    }
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Report written to {args.output}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
