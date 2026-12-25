"""Optional CPU scoring of authorized B0 and G masters. Never downloads assets."""
import argparse
import csv
import hashlib
import importlib.util
from pathlib import Path
import wave

import numpy as np

from measurements import change_errors, pairwise_distances, references
from recompute import HERE, ARMS, motion_score, read_csv, require, summarize, sync_scores

# Pin the exact measurement code and model assets. These are not bundled here.
DIGESTS = {
    "SyncNetModel.py": "41b85aed0006546cb2d6dc9180c5bc3dac737ab80eff643022e397a349c30c22",
    "syncnet_v2.model": "961e8696f888fce4f3f3a6c3d5b3267cf5b343100b238e79b2659bff2c605442",
    "face_landmarker.task": "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
}


def validated(path, name):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == DIGESTS[name],
            f"Unexpected file content for {name}")
    return path


def load_sync(directory):
    import cv2
    import torch
    source = validated(directory / "SyncNetModel.py", "SyncNetModel.py")
    weights = validated(directory / "syncnet_v2.model", "syncnet_v2.model")
    spec = importlib.util.spec_from_file_location("SyncNetModel", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    model = module.S(num_layers_in_fc_layers=1024)
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True), strict=True)
    return model.eval()


def sync_windows(model, frames, sound, stop):
    import python_speech_features
    import torch
    require(54 <= stop <= min(len(frames), len(sound) // 640), "Insufficient common frames")
    ids = np.arange(5, stop - 9)
    mfcc = python_speech_features.mfcc(sound, 16000).T
    require(mfcc.shape[1] >= 4 * ids[-1] + 20, "Insufficient MFCC frames")
    batch = np.stack([mfcc[:, i * 4:i * 4 + 20] for i in ids])
    with torch.inference_mode():
        af = model.forward_aud(torch.from_numpy(batch[:, None]).float()).numpy()
        parts = []
        for j in range(0, len(ids), 16):
            clips = np.stack([frames[i:i + 5] for i in ids[j:j + 16]])
            tensor = torch.from_numpy(clips).permute(0, 4, 1, 2, 3).contiguous().float()
            parts.append(model.forward_lip(tensor).numpy())
    return pairwise_distances(af, np.concatenate(parts))


def detector(task):
    from mediapipe.tasks.python import BaseOptions, vision
    buf = validated(task, "face_landmarker.task").read_bytes()
    return vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_buffer=buf), num_faces=2))


def lip_gap(tracker, frame):
    import mediapipe as mp
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame.to_ndarray(format="rgb24"))
    faces = tracker.detect(image).face_landmarks
    if len(faces) != 1:
        return np.nan
    pts = np.array([(p.x * frame.width, p.y * frame.height) for p in faces[0]])
    return 205 * np.linalg.norm(pts[13] - pts[14]) / np.linalg.norm(pts[33] - pts[263])


def recordings(args, tracker):
    """Build the held-out panel from locally provided CREMA-D media and scripts."""
    import av
    from empaava_g._align import align, init
    codes = ("IOM", "MTI", "ITS", "IWL", "TAI", "DFA", "IWW")
    scripts = {code: (args.scripts / f"{code}.txt").read_text(encoding="utf-8-sig").strip()
               for code in codes}
    # IWW used a shared decoder over the full panel in the original experiment.
    shared = init()
    for actor in sorted(set(range(1001, 1066, 2)) - {1009}):
        held_out = actor in range(1007, 1064, 8)
        for code in codes if held_out else ("IWW",):
            stem = f"{actor}_{code}_NEU_XX"
            source = args.crema / (stem + ".flv")
            decoder = shared if code == "IWW" else init()
            phones = align(decoder, stem, "eval" if held_out else "fit", source, scripts[code])
            if not held_out:
                continue  # Only matching the decoder history. Never include fit speakers.
            with av.open(str(source)) as movie:
                times, gap = np.array([(f.time, lip_gap(tracker, f))
                                       for f in movie.decode(video=0)], dtype=float).T
            ok = np.isfinite(gap)
            require(np.all(np.diff(times) > 0) and ok.mean() >= .98, f"Tracking failed for {stem}")
            yield actor, times, np.interp(times, times[ok], gap[ok]), phones


def reference(args):
    require(not args.out.exists() and args.out.suffix.lower() == ".npz",
            "Choose a new local .npz path for reference samples")
    with detector(args.face_model) as tracker:
        panel = references(recordings(args, tracker))
    require(len(panel) > 0, "No eligible phone types")
    with args.out.open("xb") as output:
        np.savez_compressed(output, **panel)
    print(f"Held-out panel: {len(panel)} eligible phone types. Original run: 33.")


def video(path, tracker, use_sync):
    import av
    from empaava_g._align import pcm
    if use_sync:
        import cv2
    crops, gaps = [], []
    with av.open(str(path)) as movie:
        require(movie.streams.video[0].average_rate == 25, "Expected 25 fps")
        for index, frame in enumerate(movie.decode(video=0)):
            require((frame.width, frame.height) == (550, 802) and abs(frame.time - index / 25) < .001,
                    "Use an original 550 x 802, 25 fps single-avatar master")
            if use_sync:
                crop = frame.to_ndarray(format="bgr24")[190:740, :550]
                crops.append(cv2.resize(crop, (224, 224), interpolation=cv2.INTER_LINEAR))
            gaps.append(lip_gap(tracker, frame) if tracker is not None else 0.0)
    require(np.isfinite(gaps).all(), "Expected one tracked face in every frame")
    return crops, np.asarray(gaps), np.frombuffer(pcm(path)[0], dtype="<i2")


def score_pair(paths, wav, text, model, tracker, refs):
    from empaava_g._align import init, align
    with wave.open(str(wav), "rb") as w:
        require((w.getframerate(), w.getnchannels(), w.getsampwidth()) == (24000, 1, 2),
                "Expected a mono 24 kHz PCM16 source WAV")
        stop, remainder = divmod(w.getnframes() * 25, 24000)
    phones = None
    if refs is not None:
        phones = align(init(), "reply", "new", wav, text.read_text(encoding="utf-8-sig"))
    rows = []
    previous = None
    for method, path in zip(ARMS, paths, strict=True):
        frames, gaps, sound = video(path, tracker, model is not None)
        require(len(gaps) == stop + bool(remainder), "WAV and video lengths do not agree")
        require(previous is None or np.array_equal(previous, sound),
                "The two videos must have identical decoded 16 kHz audio")
        previous = sound
        row = dict(method=method)
        if model is not None:
            distances = sync_windows(model, frames, sound, stop)
            row.update(windows=len(distances), **sync_scores(distances))
        if refs is not None:
            errors = change_errors(gaps, phones, refs)
            row.update(phones=len(errors), step_mae=motion_score(errors))
        rows.append(row)
    return rows


def score(args):
    require(args.sync_dir or args.refs, "Supply --sync-dir, --refs or both")
    require(bool(args.face_model) == bool(args.refs), "Use --face-model and --refs together")
    require(not args.out.exists(), "Select a new output CSV")
    if args.runs:
        require(not any([args.b0, args.g, args.wav, args.text]), "Do not mix batch and single inputs")
        require(args.texts or not args.refs, "Supply --texts for motion scoring")
    else:
        require(args.b0 and args.g and args.wav, "Supply --b0 --g --wav for one pair")
        require(args.text or not args.refs, "Supply --text for motion scoring")
    model = load_sync(args.sync_dir) if args.sync_dir else None
    refs = None
    if args.refs:
        with np.load(args.refs, allow_pickle=False) as file:
            refs = dict(file)
    rows = {}
    tracker = detector(args.face_model) if args.refs else None
    try:
        if args.runs:
            cases = read_csv(HERE.parent / "lip_motion" / "cases.csv")
            require([int(r["no"]) for r in cases] == list(range(1501, 1561)), "Expected 60 pairs")
            for case in cases:
                name = case["clip_id"]
                root = args.runs / name
                text = args.texts / name / "spoken.txt" if args.texts else None
                pair = score_pair([root / arm / "final_video.mp4" for arm in ARMS],
                                  root / "speech.wav", text, model, tracker, refs)
                for row in pair:
                    no = int(case["no"])
                    rows[no, row["method"]] = dict(no=no, item=int(case["item"]), **row)
                print(f"Measured {name}", flush=True)
        else:
            pair = score_pair([args.b0, args.g], args.wav, args.text, model, tracker, refs)
            rows = {r["method"]: r for r in pair}
    finally:
        if tracker is not None:
            tracker.close()
    with args.out.open("x", newline="", encoding="utf8") as f:
        out = csv.DictWriter(f, list(next(iter(rows.values()))))
        out.writeheader()
        out.writerows(rows.values())
    if args.runs and model is not None and refs is not None:
        for name, stats in summarize(rows).items():
            print(name, stats)
    if not args.runs:
        for row in rows.values():
            print(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = parser.add_subparsers(dest="command", required=True)
    build = tasks.add_parser("reference", help="Create a local reference panel")
    for name in ("crema", "scripts", "face-model", "out"):
        build.add_argument("--" + name, type=Path, required=True)
    evaluate = tasks.add_parser("score", help="Score one pair or 60 original-size pairs")
    for name in ("b0", "g", "wav", "text", "runs", "texts", "sync-dir", "refs", "face-model"):
        evaluate.add_argument("--" + name, type=Path)
    evaluate.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    (reference if args.command == "reference" else score)(args)


if __name__ == "__main__":
    main()
