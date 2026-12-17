#!/usr/bin/env python3
"""Validate browser exports and analyze paired review outcomes."""

import argparse
import csv
import itertools
import json
import math
import random
import re
import statistics as stats
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / "study_design.json").read_text(encoding="utf-8"))
FIELDS = DESIGN["fields"]
LEGACY_FIELDS = FIELDS[:-1]
PARTICIPANT_ID = re.compile(r"ID_(?:0[1-9]|[1-9][0-9]+)")
ANONYMOUS_ID = re.compile(r"[0-9a-f]{16}")
TRACKS = ("code", "text")
LAYOUTS = ("unified", "side_by_side")
LAYOUT_NAMES = {"unified": "Unified", "side_by_side": "Side by side"}
TASKS = {task["id"]: task for task in DESIGN["tasks"]}
SEQUENCES = (("X", LAYOUTS), ("X", LAYOUTS[::-1]), ("Y", LAYOUTS), ("Y", LAYOUTS[::-1]))
SESSION_FIELDS = FIELDS[: FIELDS.index("trial")] + ["session_number"]
MIN_RT_MS = 250
MAX_RT_MS = 60_000
MIN_RT_TRIALS = 3


def shuffle(items, seed):
    """Match the browser's 32-bit shuffle so exports can be audited."""
    result = list(items)
    for index in range(len(result) - 1, 0, -1):
        seed = (1664525 * seed + 1013904223) & 0xFFFFFFFF
        other = (seed * (index + 1)) >> 32
        result[index], result[other] = result[other], result[index]
    return result


def assignment(track, slot):
    index = (slot - 1) % 4
    first_set, layouts = SEQUENCES[index]
    seed = DESIGN["base_seed"] + (10000 if track == "code" else 20000) + slot
    order = []
    for block_index, layout in enumerate(layouts):
        scenario_ids = [
            ident for ident, task in TASKS.items()
            if (task["set"] == first_set) == (block_index == 0)
        ]
        for ident in shuffle(scenario_ids, seed + 65537 * block_index):
            order.append((str(block_index + 1), layout, ident, TASKS[ident]["expected"]))
    return "ABCD"[index], seed, order


def validate(rows):
    first = rows[0]
    if any(any(row[key] != first[key] for key in SESSION_FIELDS) for row in rows):
        raise ValueError("conflicting session metadata")
    if first["version"] not in {"1.0", DESIGN["version"]}:
        raise ValueError("unsupported app version")
    if first["mode"] not in {"pilot", "study"} or first["track"] not in TRACKS:
        raise ValueError("unexpected mode or track")
    if first["version"] == "1.0" or first["mode"] == "pilot":
        if not ANONYMOUS_ID.fullmatch(first["participant_id"]) or first["session_number"]:
            raise ValueError("invalid anonymous participant ID or session number")
    else:
        if not PARTICIPANT_ID.fullmatch(first["participant_id"]):
            raise ValueError("invalid participant ID")
        number = first["session_number"]
        if not re.fullmatch(r"[1-9][0-9]*", number) or int(number) < DESIGN["first_session_number"]:
            raise ValueError("invalid session number")
    if first["programming_frequency"] not in {"never", "occasionally", "weekly", "prefer_not"}:
        raise ValueError("invalid programming frequency")
    if first["diff_familiarity"] not in {"never", "occasionally", "often", "prefer_not"}:
        raise ValueError("invalid diff familiarity")
    slot = int(first["slot"])
    if not 1 <= slot <= 999:
        raise ValueError("invalid slot")
    group, seed, expected_order = assignment(first["track"], slot)
    if (first["sequence"], first["seed"]) != (group, str(seed)):
        raise ValueError("wrong sequence or seed")
    by_trial = {row["trial"]: row for row in rows}
    if len(rows) != 16 or set(by_trial) != {str(i) for i in range(1, 17)}:
        raise ValueError("incomplete session or conflicting copies of a trial")
    sorted_rows = []
    for i, expected in enumerate(expected_order, 1):
        row = by_trial[str(i)]
        if tuple(row[key] for key in ("block", "layout", "scenario", "expected")) != expected:
            raise ValueError("trial does not match the assigned schedule")
        if row["answer"] not in {"yes", "no"}:
            raise ValueError("invalid answer")
        if row["correct"] != str(int(row["answer"] == row["expected"])):
            raise ValueError("incorrect score field")
        if any(row[flag] not in {"0", "1"} for flag in ("attention_lost", "resized")):
            raise ValueError("invalid interruption flag")
        if any(int(row[dimension]) <= 0 for dimension in ("viewport_width", "viewport_height")):
            raise ValueError("invalid viewport size")
        time = float(row["rt_ms"])
        if not math.isfinite(time) or time < 0:
            raise ValueError("invalid response time")
        sorted_rows.append(row)
    return sorted_rows


def collect(files):
    by_id = defaultdict(dict)
    counts = Counter()
    audit = []
    for path in files:
        try:
            with path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle, strict=True)
                if reader.fieldnames not in (FIELDS, LEGACY_FIELDS):
                    raise ValueError("CSV header does not match a study export")
                legacy = reader.fieldnames == LEGACY_FIELDS
                rows = list(reader)
            if not rows or any(None in row or None in row.values() for row in rows):
                raise ValueError("empty or malformed rows")
        except (OSError, csv.Error, ValueError) as error:
            counts["unreadable_files"] += 1
            audit.append(("file", path.name, "excluded", str(error)))
            continue
        for row in rows:
            if legacy:
                row["session_number"] = ""
            key = tuple(row[field] for field in FIELDS)
            records = by_id[row["participant_id"]]
            if key in records:
                counts["duplicate_rows"] += 1
            records[key] = row

    counts["distinct_ids"] = len(by_id)
    by_slot = defaultdict(list)
    for ident, row_map in sorted(by_id.items()):
        try:
            rows = validate(list(row_map.values()))
        except (KeyError, ValueError) as error:
            counts["invalid_sessions"] += 1
            audit.append(("session", ident, "excluded", str(error)))
            continue
        first = rows[0]
        if first["mode"] == "pilot":
            counts["pilots"] += 1
            audit.append(("session", ident, "pilot", "Excluded from study analysis"))
            continue
        by_slot[(first["track"], int(first["slot"]))].append(rows)

    accepted = []
    for (track, slot), sessions in sorted(by_slot.items()):
        if len(sessions) != 1:
            counts["colliding_sessions"] += len(sessions)
            for rows in sessions:
                audit.append(("session", rows[0]["participant_id"], "excluded",
                              f"Multiple complete study sessions for {track} slot {slot}"))
            continue
        accepted.extend(sessions)
        audit.append(("session", sessions[0][0]["participant_id"], "included", "Valid study session"))
    return accepted, counts, audit


def rt_status(row, max_time):
    # First applicable reason makes the exclusion counts add to the total.
    if row["correct"] != "1":
        return "incorrect"
    if row["attention_lost"] == "1" or row["resized"] == "1":
        return "interrupted"
    time = float(row["rt_ms"])
    if time < MIN_RT_MS:
        return "short"
    if time > max_time:
        return "long"
    return "eligible"


def metrics(sessions, max_time):
    participants = []
    exclusions = defaultdict(Counter)
    for rows in sessions:
        first = rows[0]
        person = {key: first[key] for key in ("participant_id", "session_number", "track", "slot", "sequence",
                                               "programming_frequency", "diff_familiarity")}
        for layout in LAYOUTS:
            selected = [row for row in rows if row["layout"] == layout]
            person[f"{layout}_accuracy"] = 100 * sum(int(row["correct"]) for row in selected) / 8
            eligible = []
            for row in selected:
                status = rt_status(row, max_time)
                exclusions[(person["track"], layout)][status] += 1
                if status == "eligible":
                    eligible.append(float(row["rt_ms"]) / 1000)
            person[f"{layout}_rt_n"] = len(eligible)
            person[f"{layout}_rt"] = stats.median(eligible) if len(eligible) >= MIN_RT_TRIALS else None
        participants.append(person)
    return participants, exclusions


def pairs(people, measure):
    return [(p[f"unified_{measure}"], p[f"side_by_side_{measure}"], p["track"])
            for p in people if p[f"unified_{measure}"] is not None and p[f"side_by_side_{measure}"] is not None]


def bootstrap_interval(values, seed=4815, repeats=10000):
    if len(values) < 2:
        return None
    strata = defaultdict(list)
    for unified, side, track in values:
        strata[track].append(side - unified)
    rng = random.Random(seed)
    samples = sorted(
        sum(sum(rng.choices(group, k=len(group))) for group in strata.values()) / len(values)
        for _ in range(repeats)
    )
    return samples[int(.025 * repeats)], samples[int(.975 * repeats) - 1]


def sign_flip_test(values, seed=4815, simulations=49999):
    """Test the mean paired difference under a sign-symmetric null."""
    if len(values) < 2:
        return None
    differences = [side - unified for unified, side, _ in values if side != unified]
    if not differences:
        return 1.0
    cutoff = abs(sum(differences)) - 1e-10
    if len(differences) <= 16:
        hits = sum(abs(sum(a * b for a, b in zip(differences, signs))) >= cutoff
                   for signs in itertools.product((-1, 1), repeat=len(differences)))
        return hits / (2 ** len(differences))
    rng = random.Random(seed)
    hits = 0
    for _ in range(simulations):
        mask = rng.getrandbits(len(differences))
        total = sum(value if mask & (1 << i) else -value for i, value in enumerate(differences))
        hits += abs(total) >= cutoff
    return (hits + 1) / (simulations + 1)


def holm(p_values):
    adjusted = {key: None for key in p_values}
    ranks = sorted((value, key) for key, value in p_values.items() if value is not None)
    previous = 0
    # The planned family contains both outcomes, even if one is untestable.
    for rank, (value, key) in enumerate(ranks):
        previous = max(previous, min(1, (len(p_values) - rank) * value))
        adjusted[key] = previous
    return adjusted


def number(value, digits=2):
    return "—" if value is None else f"{value:.{digits}f}"


def summarize_pairs(values, *, relative_time=False):
    if not values:
        return None
    before, after, _ = zip(*values)
    return {
        "n": len(values),
        "unified_mean": stats.mean(before),
        "side_by_side_mean": stats.mean(after),
        "unified_sd": stats.stdev(before) if len(values) > 1 else None,
        "side_by_side_sd": stats.stdev(after) if len(values) > 1 else None,
        "difference": stats.mean(side - unified for unified, side, _ in values),
        "interval": bootstrap_interval(values),
        "relative_change": (stats.mean(100 * (side / unified - 1) for unified, side, _ in values)
                            if relative_time else None),
    }


def effect_row(cohort, measure, values):
    summary = summarize_pairs(values, relative_time=measure == "Time (s)")
    if summary is None:
        return f"| {cohort} | {measure} | 0 | — | — | — | — | — |"
    interval = summary["interval"]
    ci = f"[{number(interval[0])}, {number(interval[1])}]" if interval else "—"
    return (f"| {cohort} | {measure} | {summary['n']} | {number(summary['unified_mean'])} | "
            f"{number(summary['side_by_side_mean'])} | {number(summary['difference'])} | {ci} | "
            f"{number(summary['relative_change'])} |")


def write_tables(out, people, counts, file_count, exclusions, sensitivity):
    groups = (
        ("All", people),
        ("Code", [p for p in people if p["track"] == "code"]),
        ("Text", [p for p in people if p["track"] == "text"]),
    )
    lines = [
        "# Review study results", "",
        "## Table 1. Session intake and counterbalancing", "",
        f"Read {file_count} CSV files with {counts['distinct_ids']} distinct IDs after file-level checks. "
        f"Excluded {counts['unreadable_files']} unreadable files, {counts['pilots']} valid pilot sessions, "
        f"{counts['invalid_sessions']} invalid sessions and {counts['colliding_sessions']} sessions with reused slots. "
        f"Removed {counts['duplicate_rows']} duplicate rows. Upload counts exclude people who never returned a file.", "",
        "| Cohort | Valid sessions | A | B | C | D | Eligible RT pairs |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, group in groups:
        freq = Counter(p["sequence"] for p in group)
        lines.append(f"| {label} | {len(group)} | {freq['A']} | {freq['B']} | {freq['C']} | {freq['D']} | {len(pairs(group, 'rt'))} |")

    lines.extend([
        "", "## Table 2. Paired layout outcomes", "",
        "| Cohort | Outcome | Pairs | Unified mean | Side-by-side mean | Side minus unified | 95% bootstrap CI | Mean relative time change (%) |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |",
    ])
    for label, group in groups:
        lines.extend([effect_row(label, "Accuracy (%)", pairs(group, "accuracy")),
                      effect_row(label, "Time (s)", pairs(group, "rt"))])
    lines.extend([
        "", "Accuracy differences are in percentage points. The time columns average each participant’s median of eligible correct trials. "
        "Relative change averages each participant’s percent change from their unified median. Negative time differences favor side by side.", "",
        "### Pooled paired tests", "",
        "| Outcome | Raw two-sided p | Holm-adjusted p |",
        "| --- | ---: | ---: |",
    ])
    raw = {measure: sign_flip_test(pairs(people, measure)) for measure in ("accuracy", "rt")}
    adjusted = holm(raw)
    for measure, label in (("accuracy", "Accuracy"), ("rt", "Time")):
        lines.append(f"| {label} | {number(raw[measure], 4)} | {number(adjusted[measure], 4)} |")

    lines.extend([
        "", "## Table 3. Primary timing exclusions", "",
        "| Cohort | Layout | Total trials | Incorrect | Interrupted | <250 ms | >60 s | Eligible |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for track, layout in itertools.product(TRACKS, LAYOUTS):
        values = exclusions[(track, layout)]
        lines.append(f"| {track.title()} | {LAYOUT_NAMES[layout]} | {sum(values.values())} | "
                     + " | ".join(str(values[key]) for key in ("incorrect", "interrupted", "short", "long", "eligible")) + " |")
    lines.extend([
        "", "A timing pair requires at least three eligible responses in each layout. Each trial appears under its first applicable exclusion reason.", "",
        "## Table 4. Timing sensitivity check", "",
        "The sensitivity check removes the 60-second cap and retains every other rule.", "",
        "| Cohort | Outcome | Pairs | Unified mean | Side-by-side mean | Side minus unified | 95% bootstrap CI | Mean relative time change (%) |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: |",
    ])
    for label, group in (("All", sensitivity), *[(t.title(), [p for p in sensitivity if p["track"] == t]) for t in TRACKS]):
        lines.append(effect_row(label, "Time (s)", pairs(group, "rt")))
    lines.extend([
        "", "## Figures", "",
        "- Figure 1 · Accuracy by layout and cohort (`figure_1_accuracy.png`).",
        "- Figure 2 · Correct-answer response time by layout and cohort (`figure_2_time.png`).", "",
    ])
    (out / "report_tables.md").write_text("\n".join(lines), encoding="utf-8")


def write_csv(path, fields, data):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        writer.writerows(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="CSV files or directories containing CSVs")
    parser.add_argument("--out", type=Path, default=Path("results"), help="directory for regenerable outputs")
    args = parser.parse_args()
    files = set()
    for path in args.inputs:
        if not path.exists():
            parser.error(f"input missing: {path}")
        if path.is_dir():
            files.update(p.resolve() for p in path.glob("*.csv"))
        else:
            files.add(path.resolve())
    if not files:
        parser.error("No CSVs found. Provide the study responses CSV and try again.")
    sessions, counts, audit = collect(sorted(files))
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "intake_audit.csv", ("kind", "reference", "status", "detail"), audit)
    if not sessions:
        parser.exit(2, "No valid study sessions. See intake_audit.csv. No tables or figures were generated for this run.\n")

    people, exclusions = metrics(sessions, MAX_RT_MS)
    sensitivity, _ = metrics(sessions, math.inf)
    write_csv(args.out / "accepted_trials.csv", FIELDS,
              ([row[field] for field in FIELDS] for group in sessions for row in group))
    fields = list(people[0])
    write_csv(args.out / "participant_metrics.csv", fields, ([p[field] for field in fields] for p in people))
    write_tables(args.out, people, counts, len(files), exclusions, sensitivity)
    try:
        from plots import save_figures
    except ModuleNotFoundError as error:
        if error.name != "matplotlib":
            raise
        parser.exit(2, "Tables are ready. Install matplotlib with the README command and rerun for the figures.\n")
    save_figures(args.out, people, pairs)
    print(f"Analyzed {len(people)} study sessions. Results written to {args.out}.")


if __name__ == "__main__":
    main()
