"""Prepare the released case IDs using a local, authorized EmpaAva installation.

Run the text, voice, and motion stages in separate interpreters. The public
package never fetches the dataset, voices, checkpoints or reference poses.
"""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import wave

ROSTER = Path(__file__).resolve().parents[1] / "experiments/lip_motion/cases.csv"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def selected(args):
    with ROSTER.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 60 or len({r["clip_id"] for r in rows}) != 60:
        raise ValueError("Expected a unique 60-pair roster")
    for r in rows:
        if not re.fullmatch(r"dia\d+utt1_\d+", r["clip_id"]) or not r["avatar"].isdigit():
            raise ValueError("Invalid case file name")
    if args.all:
        return rows
    matches = [r for r in rows if int(r["no"]) == args.case]
    if len(matches) != 1:
        raise ValueError("Choose a pair ID from 1501 to 1560")
    return matches


def tts_line(row, text, lexicon):
    # Exp_56 only used words in the LibriSpeech dictionary. Preserve both
    # boundary pairs used by the historical frontend and wrapper.
    phones = []
    for token in re.findall(r"[a-zA-Z']+|[,.!?]", text):
        if token in ",.!?":
            if phones:
                phones[-1] = "engsp4"
        else:
            phones.extend("[" + ph + "]" for ph in lexicon[token.lower()])
            phones.append("engsp1")
    if phones and phones[-1].startswith("engsp"):
        phones.pop()
    tags = "<sos/eos> <sos/eos> " + " ".join(phones) + " <sos/eos> <sos/eos>"
    return f"{row['speaker']}|{row['prompt']}|{tags}|{text}\n"


def prepare_text(args, rows):
    if not args.dataset:
        raise ValueError("text requires --dataset pointing to the AvaMERG test.json file")
    records = json.loads(args.dataset.read_text(encoding="utf-8-sig"))
    requested = {int(r["source"]) for r in rows}
    replies = {}
    for obj in records:
        key = int(obj["conversation_id"])
        if key in requested:
            if key in replies:
                raise ValueError(f"Ambiguous conversation {key}")
            replies[key] = obj["turns"][0]["response"].strip()
    lexicon = {}
    with (args.ev / "lexicon/librispeech-lexicon.txt").open(encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if parts:
                lexicon.setdefault(parts[0].lower(), parts[1:])
    avatars = json.loads((args.system / "apps/booth/digital_humans.json").read_text(encoding="utf-8"))
    speakers = {str(d["avatar_id"]): str(d["tts_speaker_id"]) for d in avatars["digital_humans"]}
    plan = []
    for r in rows:
        text = replies[int(r["source"])]
        if sha(text.encode()) != r["text_sha256"] or speakers[r["avatar"]] != r["speaker"]:
            raise ValueError(f"Different reply or voice for {r['no']}. Check dataset and upstream versions.")
        plan.append((args.inputs / r["clip_id"], text, tts_line(r, text, lexicon)))
    for folder, text, prompt in plan:
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "spoken.txt").write_bytes((text + "\n").encode())
        (folder / "prompt.txt").write_bytes(prompt.encode())
    print(f"Matched {len(requested)} source replies and prepared {len(plan)} TTS inputs.")


def prepare_voice(args, rows):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    os.chdir(args.ev)
    sys.path.insert(0, str(args.ev))
    import torch
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    from tts_worker import EmotiVoiceEngine

    torch.manual_seed(42)
    torch.set_num_threads(1)
    tts = EmotiVoiceEngine("prompt_tts_open_source_joint", "config/joint", "g_00140000")
    for r in rows:
        d = args.inputs / r["clip_id"]
        with tempfile.TemporaryDirectory(dir=d) as tmp:
            raw = Path(tmp) / "source.wav"
            tts.synthesize_file(str(d / "prompt.txt"), str(raw))
            x, rate = sf.read(raw)
            if rate != 16000 or x.ndim != 1 or not len(x) or not np.isfinite(x).all():
                raise ValueError(f"Expected finite 16 kHz mono audio for {r['clip_id']}")
            wav = Path(tmp) / "speech.wav"
            sf.write(wav, resample_poly(x, 3, 2), 24000, subtype="PCM_16")
            with (d / wav.name).open("xb") as f:
                f.write(wav.read_bytes())
        same = sha((d / "speech.wav").read_bytes()) == r["wav_sha256"]
        print(r["no"], "matched archived WAV" if same else "new WAV differs from archive")


def prepare_motion(args, rows):
    dt = args.system / "integrations/deeptalk"
    gp = args.system / "integrations/gaussian_avatar"
    os.chdir(dt / "DEEPTalk")
    sys.path.insert(0, str(Path.cwd()))
    import torch
    import numpy as np
    if not torch.cuda.is_available():
        raise RuntimeError("DEEPTalk requires a CUDA environment")
    engine = None
    for r in rows:
        d = args.inputs / r["clip_id"]
        random.seed(42)
        np.random.seed(42)
        torch.manual_seed(42)
        torch.cuda.manual_seed_all(42)
        if engine is None:
            from deeptalk_worker import DEEPTalkEngine
            engine = DEEPTalkEngine("./checkpoint/DEEPTalk/DEEPTalk.pth",
                                    "../DEE/checkpoint/DEE.pt", use_sampling=False, tau=0.0001)
        with tempfile.TemporaryDirectory(dir=d) as tmp:
            npy = Path(tmp) / "deeptalk.npy"
            merged = Path(tmp) / "flame_motion.npz"
            engine.infer_file(str(d / "speech.wav"), str(npy))
            subprocess.run([sys.executable, str(dt / "avatar_system_helpers/deeptalk_to_demo_flame_param.py"),
                            "--deeptalk_motion", str(npy), "--template", str(gp / "media" / r["avatar"] / "flame_param.npz"),
                            "--out", str(merged), "--expr-scale", "1", "--jaw-scale", "1",
                            "--mouth-open-bias", "0", "--smooth-window", "1", "--temporal-shift-frames", "0",
                            "--zero-translation"], check=True)
            with wave.open(str(d / "speech.wav"), "rb") as w:
                target = math.ceil(w.getnframes() * 25 / w.getframerate())
            with np.load(merged, allow_pickle=False) as motion:
                n = len(motion["expr"])
                if not target <= n <= target + 4 or len(motion["jaw_pose"]) != n:
                    raise ValueError("Expected 25 fps motion with at most 4 padding frames")
            with (d / merged.name).open("xb") as f:
                f.write(merged.read_bytes())
            print(r["no"], "B0", n, "frames before export")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=["text", "voice", "motion"])
    ap.add_argument("--system", type=Path, required=True)
    ap.add_argument("--dataset", type=Path)
    ap.add_argument("--inputs", type=Path, required=True)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--case", type=int)
    group.add_argument("--all", action="store_true")
    args = ap.parse_args()
    args.system = args.system.resolve(strict=True)
    args.ev = args.system / "integrations/emotivoice"
    args.inputs = args.inputs.resolve()
    rows = selected(args)
    source, target = {"text": (None, None), "voice": ("prompt.txt", "speech.wav"),
                      "motion": ("speech.wav", "flame_motion.npz")}[args.stage]
    for r in rows:
        d = args.inputs / r["clip_id"]
        if source and not (d / source).is_file():
            raise FileNotFoundError(d / source)
        destination = d / target if target else d
        if destination.exists():
            raise FileExistsError(f"Refusing to replace existing {args.stage} output for {d}")
    {"text": prepare_text, "voice": prepare_voice, "motion": prepare_motion}[args.stage](args, rows)


if __name__ == "__main__":
    main()
