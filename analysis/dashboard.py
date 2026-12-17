"""Summarize the current study CSV for the browser analysis page."""

import math
from collections import Counter

from .analyze import (
    LAYOUT_NAMES, MAX_RT_MS, MIN_RT_MS, MIN_RT_TRIALS, TRACKS,
    collect, holm, metrics, pairs, sign_flip_test, summarize_pairs,
)


def current_analysis(path):
    sessions, intake, _ = collect([path] if path.exists() else [])
    people, exclusions = metrics(sessions, MAX_RT_MS)
    uncapped, _ = metrics(sessions, math.inf)
    values = {measure: pairs(people, measure) for measure in ("accuracy", "rt")}
    raw = {measure: sign_flip_test(data) for measure, data in values.items()}
    adjusted = holm(raw)
    track_counts = Counter(person["track"] for person in people)

    return {
        "intake": intake,
        "tracks": {track: track_counts[track] for track in TRACKS},
        "outcomes": {
            measure: {
                "summary": summarize_pairs(data),
                "pairs": [[unified, side] for unified, side, _ in data],
                "p": raw[measure],
                "adjusted_p": adjusted[measure],
            }
            for measure, data in values.items()
        },
        "timing_rules": {"min_ms": MIN_RT_MS, "max_ms": MAX_RT_MS, "minimum_per_layout": MIN_RT_TRIALS},
        "exclusions": [
            {"track": track.title(), "layout": label, "counts": exclusions[(track, layout)]}
            for track in TRACKS for layout, label in LAYOUT_NAMES.items()
        ],
        "sensitivity": summarize_pairs(pairs(uncapped, "rt")),
    }
