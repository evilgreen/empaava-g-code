"""Model-independent local measurements for original, unedited 25 fps clips."""
from collections import defaultdict

import numpy as np

from recompute import require


def pairwise_distances(audio, video):
    """The input matrices contain features of already-trimmed 5-frame windows."""
    require(audio.ndim == 2 and audio.shape == video.shape and len(audio) >= 40,
            "Need matched audio and video features with space for all lags")
    t = np.arange(10, len(audio) - 10)
    return np.stack([np.linalg.norm(audio[t] - video[t + lag], axis=1)
                     for lag in range(-10, 11)], axis=1)


def window(times, gap, center):
    """Gap samples in units of 205 per outer-eye distance, with 40 ms visual lead."""
    query = np.array([-.08, -.04, 0, .04, .08]) + float(center) - .04
    if query[0] < times[0] - .00001 or query[-1] > times[-1] + .00001:
        return None
    return np.interp(query, times, gap)


def references(recordings):
    grouped = defaultdict(lambda: defaultdict(list))
    for actor, times, gap, phones in recordings:
        for row in phones:
            samples = window(times, gap, row["center"])
            if samples is not None:
                grouped[row["phone"]][actor].append(samples)
    return {phone: np.stack([np.median(v, axis=0) for v in speakers.values()])
            for phone, speakers in grouped.items() if len(speakers) >= 4}


def change_errors(gap, phones, refs):
    """Average the unsigned errors over held-out speakers at each of four steps."""
    times = np.arange(len(gap)) / 25
    errors = []
    for row in phones:
        samples = window(times, gap, row["center"])
        panel = refs.get(row["phone"])
        if samples is None or panel is None:
            continue
        require(panel.ndim == 2 and panel.shape[1] == 5 and len(panel) >= 4,
                "Invalid reference panel")
        errors.append(np.abs(np.diff(samples - panel, axis=1)).mean(axis=0))
    require(errors, "No complete phone windows with four reference speakers")
    return np.stack(errors)
