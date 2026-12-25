"""Rebuild the seven local pose fields from authorized development outputs only."""

import argparse
import hashlib
from pathlib import Path

import numpy as np

# Fingerprint of all seven arrays sorted by key, little-endian and in C order.
FINGERPRINT = "7cecbc4edb7330a7a26f347c72bd7737d28556eb1b0a4fd97d6e4edf72e5eb21"


def reconstruct(root):
    def frame(name, i):
        path = root / "Exp_1/runs" / name / "B0/deeptalk.npy"
        return np.load(path, allow_pickle=False)[i].astype("<f8")

    # Numbers denote zero-based frame indices of existing B0 tracks.
    poses = dict(
        closed=frame("dia01931utt1_56", 124).astype("<f4"),
        near=(0.55 * frame("dia02298utt1_52", 13)
              + 0.25 * frame("dia02298utt1_52", 14)
              + 0.20 * frame("dia00155utt1_26", 26)),
        relax=(0.50 * frame("dia02298utt1_52", 76)
               + 0.25 * frame("dia02298utt1_52", 78)
               + 0.25 * frame("dia01816utt1_47", 93)),
        round=(0.50 * frame("dia01931utt1_56", 109)
               + 0.50 * frame("dia00193utt1_7", 66)),
    )

    probes = np.fromfile(root / "Exp_23/cal/probe6.bin", dtype="<f8").reshape(-1, 53)
    ow = 0.70 * probes[132] + 0.30 * probes[86]
    uw = 0.62 * probes[123] + 0.38 * probes[97]
    uw[50] -= 0.004
    poses["round_bank"] = np.stack([ow, uw])

    with np.load(root / "Exp_29/analysis/drives.npz", allow_pickle=False) as drives:
        poses["teeth"] = np.stack([drives["306_dia00112utt1_45_B0"][69],
                                   drives["306_dia01143utt1_34_S"][64]]).astype("<f8")

    # Exclude three blocks of 103 probe frames before ranking relaxed frames.
    with np.load(root / "Exp_43/analysis/observations.npz", allow_pickle=False) as data:
        x, y = data["x"][309:], data["y"][309:]
    step = np.r_[np.full(50, 0.62), 0.018, 0.015, 0.015]
    cost = (((y[:, 0] - 6) / 6) ** 2
            + ((y[:, 1] - 117) / 11) ** 2
            + ((y[:, 2] + 0.5) / 3) ** 2
            + ((y[:, 3:5].mean(1) - 20) / 1.8) ** 2)
    poses["rest"] = (x / step)[np.argsort(cost)[:16]].mean(0) * step
    data = b"".join(poses[k].astype("<f4" if k == "closed" else "<f8").tobytes()
                    for k in sorted(poses))
    if hashlib.sha256(data).hexdigest() != FINGERPRINT:
        raise ValueError("Inputs did not reproduce the frozen G pose fingerprint")
    return poses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True,
                        help="Parent of the local Exp_1, Exp_23, Exp_29 and Exp_43 folders")
    parser.add_argument("--output", type=Path, required=True, help="New private pose file")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".npz":
        parser.error("Output must end in .npz")
    poses = reconstruct(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as f:
        np.savez_compressed(f, **poses)
    print("Seven pose fields verified and saved locally:", args.output)


if __name__ == "__main__":
    main()
