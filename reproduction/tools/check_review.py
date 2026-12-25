"""Check the real analysis adapter with synthetic input and an offline stand-in.

The stand-in does not predict emotions. Table I contains separate human-reviewed
observations. Never call the hosted endpoint or read an API key in this test.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/user_review"
STUB = '''
OpenAI = object
def build_messages(obj):
    return [{"role": "system", "content": "Offline test."}]

def call_llm(perception_obj, model, base_url, api_key):
    if api_key or base_url != "offline":
        raise ValueError("Unexpected runtime settings")
    coe = {name: "fixture" for name in ("speaker_emotion", "event_scenario", "emotion_cause", "goal_to_response")}
    if model == "invalid":
        coe["goal_to_response"] = ""
    return {"conversations": [{"coe": coe}]}

def finalize_task1_result(obj):
    return obj

def validate_task1_schema(obj):
    return None
'''


def require(value, message):
    if not value:
        raise ValueError(message)


def run(root, name, model):
    directory = root / name
    directory.mkdir()
    mode = "original" if name == "A" else "corrected"
    data = {"text": "a fee", "audio_emotion": {"label": "neutral", "score": 0.9}}
    change = {"transcript": "a tree", "intendedEmotion": "glad", "extraDetail": "in a park"}
    req = {"mode": mode, "perception": data, "correction": change}
    (directory / "request.json").write_text(json.dumps(req), encoding="utf-8")
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP", "TMPDIR") if k in os.environ}
    env.update(LLM_MODEL=model, OPENAI_BASE_URL="offline", OPENAI_API_KEY="")
    runner = MODULE / "payload/scripts/booth_analysis_runner.py"
    process = subprocess.run([sys.executable, "-I", "-B", str(runner), str(root), str(directory)],
                             env=env, cwd=root, check=False)
    def read(filename):
        return json.loads((directory / filename).read_text(encoding="utf-8"))
    result = read("result.json")
    if model == "invalid":
        require(process.returncode != 0 and not result["ok"] and result["fallback_used"] is False,
                "Adapter should reject a missing strategy")
        return
    require(process.returncode == 0 and result["ok"], "Unexpected adapter failure")
    sent = read("perception_input.json")
    require(sent["audio_emotion"] == data["audio_emotion"], "Acoustic observation changed")
    if mode == "original":
        require(sent == data, "Original input modified")
    else:
        note = sent["user_correction"]
        require(sent["text"] == change["transcript"] and note["original_asr_text"] == data["text"]
                and note["user_intended_emotion"] == change["intendedEmotion"]
                and note["user_correction_note"] == change["extraDetail"], "Review fields lost")
        require("user_correction" in read("messages.json")[0]["content"], "Missing review instructions")


def main():
    entries = json.loads((MODULE / "manifest.json").read_text(encoding="utf-8"))
    require(len(entries) == 7, "Expected seven installed files")
    for item in entries:
        blob = (MODULE / "payload" / item["path"]).read_bytes()
        require(hashlib.sha256(blob).hexdigest() == item["sha256"], "Payload changed: " + item["path"])
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        script = root / "integrations/perception/scripts/build_task1_input.py"
        script.parent.mkdir(parents=True)
        script.write_text(STUB, encoding="utf-8")
        for case in ["A", "B", "bad"]:
            run(root, case, "invalid" if case == "bad" else "offline")
    print("7 payload hashes and 3 offline adapter checks passed. No model calls.")
    print("Table I: transcribed observations only. Check the four screens in the course package.")
    with (ROOT / "reproduction/data/review_cases.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            print(f"{r['case']:3s} {r['acoustic_label']} {r['score']}  {r['semantic_label']:8s} {r['strategy_summary']}")


if __name__ == "__main__":
    main()
