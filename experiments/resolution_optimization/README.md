# EmpaAva Resolution Optimization Experiment

## Objective

Investigate whether reducing avatar rendering resolution can
improve generation efficiency while maintaining visual quality.

## Experimental Setup

- Renderer: GaussianAvatar
- Avatar ID: 306
- Frames: 44
- Playback frame rate: 25 FPS
- Repetitions: 5
- Warm-up frames: 5
- Identical avatar model, motion sequence and camera configuration

## Results

| Setting | Resolution | Mean rendering time | Time reduction | Rendering FPS | SSIM | PSNR |
|---|---|---:|---:|---:|---:|---:|
| R100 | 550x802 | 4.431 s | 0.00% | 9.93 | 1.0000 | Reference |
| R80 | 440x642 | 3.014 s | 31.98% | 14.61 | 0.9940 | 43.109 dB |
| R60 | 330x482 | 1.898 s | 57.16% | 23.23 | 0.9830 | 36.635 dB |
| R40 | 220x320 | 1.138 s | 74.32% | 38.75 | 0.9647 | 33.022 dB |

## Conclusion

For this sequence, R60 reduced mean rendering time by 57.16%
relative to R100, with a mean SSIM of 0.9830. R40 was faster
but showed the largest difference from R100.

## Scope and Limitations

Each timing run covers 44 frames, including the local render requests
and PNG output. The table averages five runs per setting after five
warm-up frames per run. FPS is the mean of the five per-run rates.
The timings exclude dialogue, speech synthesis and motion generation.

For image quality, the script uses the first run only. It resizes the
lower-resolution PNGs to 550 × 802 using bilinear interpolation and
compares each frame with its R100 counterpart. SSIM and PSNR are
averages over those 44 comparisons. The results cover one avatar and
one motion sequence.

## Contents

- [scripts/](scripts/) contains the timing and image quality scripts.
- [results/rendering/](results/rendering/) contains [20 run summaries](results/rendering/metrics.csv) and [880 frame timings](results/rendering/frame_times.csv).
- [results/quality/](results/quality/) contains [quality summaries](results/quality/quality_summary.csv) and [132 frame comparisons](results/quality/quality_per_frame.csv).

## Recompute Table IV on a CPU

From the **root of this repository** (the `code/` directory in the submission), run the following using Python 3.10 or newer. The check uses the standard library and the four CSVs. It validates 20 run records, 880 frame timings and 132 image comparisons.

```bash
python reproduce.py --only render
```

The measured means are reported above. The original 44-frame motion, camera JSON, pre-encoding reference PNGs and the server GPU model are unavailable. The videos in the submission are for viewing. Compression changes pixel values. To repeat the measurement protocol on a new input, use the steps below and label the resulting numbers as a new run.

## Run the renderer on a new 44-frame input

### 1. Start the local worker

Follow [UPSTREAM.md](../../UPSTREAM.md) sections 1, 2, 3.2, 3.4 and 5 to restore the runtime assets and prepare the Gaussian Python environment. Both terminals should use the same absolute `CODE`, `SYSTEM`, `GS_ROOT` and `GS_PY` paths. The worker uses avatar 306's `point_cloud.ply` and `flame_param.npz` from `$GS_ROOT/media/306/`.

Run this in terminal A. The worker reads and writes local paths supplied by the client. Keep it bound to the loopback interface.

```bash
cd "$GS_ROOT"
"$GS_PY" gaussian_render_worker.py --host 127.0.0.1 --port 8792
```

### 2. Select one motion and camera

In terminal B, start at the repository root, set `export CODE="$(pwd -P)"`, repeat the path settings in section 2 of [UPSTREAM.md](../../UPSTREAM.md) and run the following. Each measurement gets its own directory. The worker caches loaded scenes by filename.

```bash
cd "$CODE/experiments/resolution_optimization"
export GAUSSIAN_PORT=8792
curl -fsS "http://127.0.0.1:$GAUSSIAN_PORT/health"
export RES_EXP="$(mktemp -d)"
mkdir "$RES_EXP/inputs"
echo "$RES_EXP"
```

If you have an authorized 44-frame FLAME motion and its matching Three.js camera, place them at `$RES_EXP/inputs/flame_motion.npz` and `$RES_EXP/inputs/camera.json` and proceed to step 3.

Otherwise, the following **synthetic example** makes a 44-frame jaw movement, merges it using the upstream script and supplies a fixed front-facing camera. It exercises the rendering and quality code without needing a speech model or another recording. Its motion is different from the one used for Table IV.

```bash
"$GS_PY" - <<'PY'
import json, os
from pathlib import Path
import numpy as np
root = Path(os.environ["RES_EXP"]) / "inputs"
motion = np.zeros((44, 53), dtype=np.float32)
motion[:, 50] = 0.08 * (1 - np.cos(np.linspace(0, 4*np.pi, 44)))
with (root / "motion.npy").open("xb") as f:
    np.save(f, motion)
with (root / "camera.json").open("x") as f:
    json.dump(dict(position=[0,0,1], target=[0,0,0], up=[0,1,0], fov=20), f)
PY
"$GS_PY" "$SYSTEM/integrations/deeptalk/avatar_system_helpers/deeptalk_to_demo_flame_param.py" \
  --deeptalk_motion "$RES_EXP/inputs/motion.npy" \
  --template "$GS_ROOT/media/306/flame_param.npz" \
  --out "$RES_EXP/inputs/flame_motion.npz" --zero-translation
```

### 3. Render and evaluate

The Gaussian environment prepared above includes NumPy, Pillow and SciPy. Keep the same terminal and `RES_EXP` throughout the run. The following commands assume a single run in the new work directory.

```bash
"$GS_PY" scripts/benchmark_resolution.py --repeats 5 --warmup 5
export FORMAL_RUN="$(find "$RES_EXP/results" -mindepth 1 -maxdepth 1 -type d)"
test -f "$FORMAL_RUN/metrics.csv" && "$GS_PY" scripts/evaluate_quality.py
```

Check the printed `Results` directories. `$FORMAL_RUN` contains `metrics.csv` and `frame_times.csv`. The sibling directory `quality_<run_id>/` contains `quality_per_frame.csv` and `quality_summary.csv`. If you repeat the benchmark in the same directory, set `FORMAL_RUN` to the exact path printed by the desired benchmark before running the quality script. Stop the worker in terminal A with Ctrl+C. Record the GPU model, software versions, input identifiers and camera for comparisons.
