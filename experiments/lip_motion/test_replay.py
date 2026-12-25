"""Offline checks for replay.py. No participant files or real voices required."""

import hashlib
import os
import tempfile
import unittest
import wave
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np

import replay


class ReplayTests(unittest.TestCase):
    def test_catalog(self):
        rows = replay.catalog()
        self.assertEqual(len({r["source"] for r in rows}), 30)
        self.assertEqual(len({r["text_sha256"] for r in rows}), 30)
        self.assertEqual(len({r["wav_sha256"] for r in rows}), 60)
        self.assertEqual(sum(int(r["frames"]) for r in rows), 6905)
        self.assertEqual(Counter(r["first"] for r in rows), {"B0": 30, "G": 30})
        for source in {r["source"] for r in rows}:
            self.assertEqual(len({r["text_sha256"] for r in rows if r["source"] == source}), 1)

    def test_field_guard(self):
        a = {"expr": np.zeros((4, 51)), "rotation": np.zeros((4, 3))}
        b = {k: v.copy() for k, v in a.items()}
        b["expr"][0, 0] = replay.TOL / 2
        replay.validate_scope(a, b)
        replay.compare(a, b, adjusted=True)
        with self.assertRaises(ValueError):
            replay.compare(a, b)
        b["expr"][0, 50] = 1
        with self.assertRaises(ValueError):
            replay.validate_scope(a, b)

    def test_new_pair(self):
        # Fictional prompt, tone, poses and motion. Exercise the real controller.
        row = {"no": "1", "avatar": "306", "first": "G", "clip_id": "example",
               "text_sha256": hashlib.sha256(b"you").hexdigest(), "wav_sha256": "none"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "example"
            out = root / "pairs"
            src.mkdir()
            out.mkdir()
            t = np.arange(48000) / 24000
            tone = np.sin(2 * np.pi * 1.75 * t) ** 2 * (
                0.5 * np.sin(2 * np.pi * 168 * t) + 0.16 * np.sin(2 * np.pi * 480 * t)
            )
            with wave.open(str(src / "speech.wav"), "wb") as w:
                w.setparams((1, 2, 24000, 0, "NONE", ""))
                w.writeframes((tone * 32767).astype("<i2").tobytes())
            (src / "spoken.txt").write_text("You", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "Transcript mismatch"):
                replay.run_pair(row, root, out)
            (src / "spoken.txt").write_text("you\n", encoding="utf8")
            rng = np.random.default_rng(8)
            raw = dict(expr=rng.normal(0, 0.01, (50, 100)).astype("f"),
                       jaw_pose=np.tile(np.array([0.06, 0, 0], dtype="f"), (50, 1)),
                       rotation=np.zeros((50, 3), dtype="f"))
            np.savez(src / "flame_motion.npz", **raw)
            poses = root / "poses.npz"
            q = np.c_[raw["expr"][:, :50], raw["jaw_pose"]]
            np.savez(poses, closed=q[10], near=q[19], relax=q[24], rest=q[1],
                     round=q[32], round_bank=q[[30, 34]], teeth=q[[42, 44]])
            with patch.dict(os.environ, {"EMPAAVA_G_POSES": str(poses)}):
                result = replay.run_pair(row, root, out)
            self.assertFalse(result["audio_matches_archive"])
            self.assertIsNone(result["peak_error_vs_archive"])
            self.assertEqual(result["video_frames"], 50)
            base = replay.load_motion(out / "example/B0/flame_motion.npz")
            corrected = replay.load_motion(out / "example/G/flame_motion.npz")
            replay.compare(raw, base)
            replay.validate_scope(base, corrected)
            self.assertFalse(np.array_equal(corrected["expr"], base["expr"]))
            self.assertEqual((src / "speech.wav").read_bytes(),
                             (out / "example/speech.wav").read_bytes())


if __name__ == "__main__":
    unittest.main()
