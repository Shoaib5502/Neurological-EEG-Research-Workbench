"""Generate *synthetic* raw multichannel EEG windows for deep-learning research.

No patient recordings are loaded. Class effects are the same explicitly authored
simulation assumptions used by ``generate_synthetic_data.py``; they are not
fitted to real patient EEG. Outputs are labelled synthetic and must never be
presented as real-patient evidence or clinical performance.

Output (default ``data/synthetic_raw/``)::

    <task>_raw.npz   windows (n, channels, samples), labels, subject_ids, ...
    synthetic_raw_manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

# Reuse the existing simulator so the synthetic family stays consistent.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_synthetic_data import BANDS, FS, TASKS, WINDOW_SECONDS, simulate_window  # noqa: E402


def generate_task(task: str, subjects_per_class: int, windows_per_subject: int, seed: int):
    cfg = TASKS[task]
    rng = np.random.default_rng(seed)
    windows, labels, subject_ids = [], [], []
    for label in cfg["classes"]:
        for person in range(subjects_per_class):
            safe_label = label.replace(" ", "_").replace("'", "")
            subject_id = f"SYNRAW-{task}-{safe_label}-{person + 1:04d}"
            # Persistent subject fingerprint shared by all windows of one person.
            shift = {k: rng.lognormal(0, 0.12) for k in BANDS}
            for _ in range(windows_per_subject):
                windows.append(
                    simulate_window(label, cfg["channels"], rng, shift).astype(np.float32)
                )
                labels.append(label)
                subject_ids.append(subject_id)
    return (
        np.stack(windows).astype(np.float32),
        np.asarray(labels),
        np.asarray(subject_ids),
        list(cfg["classes"]),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=list(TASKS) + ["all"], default="all")
    parser.add_argument("--output-dir", default="data/synthetic_raw")
    parser.add_argument("--subjects-per-class", type=int, default=30)
    parser.add_argument("--windows-per-subject", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261213)
    args = parser.parse_args()

    if args.subjects_per_class < 6 or args.windows_per_subject < 1:
        raise SystemExit("Use >=6 synthetic participants per class and >=1 window per person.")
    tasks = list(TASKS) if args.task == "all" else [args.task]
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "data_type": "synthetic",
        "real_patient_data_used": False,
        "sampling_rate_hz": FS,
        "window_seconds": WINDOW_SECONDS,
        "warning": (
            "Synthetic-only development data from the hand-authored simulator. "
            "Not real patient evidence and not clinical performance."
        ),
        "tasks": {},
    }
    for index, task in enumerate(tasks):
        windows, labels, subject_ids, classes = generate_task(
            task, args.subjects_per_class, args.windows_per_subject, args.seed + index
        )
        path = out / f"{task}_raw.npz"
        np.savez_compressed(
            path,
            windows=windows,
            labels=labels,
            subject_ids=subject_ids,
            class_order=np.asarray(classes),
            sampling_rate_hz=np.asarray(FS, dtype=np.float32),
            window_seconds=np.asarray(WINDOW_SECONDS, dtype=np.float32),
            channels=np.asarray(TASKS[task]["channels"], dtype=np.int32),
        )
        manifest["tasks"][task] = {
            "file": path.name,
            "windows": int(windows.shape[0]),
            "participants": int(len(np.unique(subject_ids))),
            "channels": int(windows.shape[1]),
            "samples": int(windows.shape[2]),
            "classes": classes,
            "source_reference_only": TASKS[task]["dataset_reference"],
        }
        print(
            f"{task}: {windows.shape[0]} windows / {len(np.unique(subject_ids))} synthetic participants "
            f"-> {path}"
        )
    (out / "synthetic_raw_manifest.json").write_text(json.dumps(manifest, indent=2))
    print("IMPORTANT: synthetic-only development data; not real patient evidence.")


if __name__ == "__main__":
    main()
