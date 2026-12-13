"""Train and register EEG engine models (classical or deep).

Examples
--------
Classical from a feature table::

    python scripts/train_eeg_engine.py --mode classical --features data/synthetic/dementia-3class_features.csv \
        --task dementia-3class --positive-class "Alzheimer's" --negative-class Healthy

Deep CNN-LSTM from synthetic raw windows::

    python scripts/generate_synthetic_raw_windows.py --task pd-vs-healthy
    python scripts/train_eeg_engine.py --mode deep --raw-npz data/synthetic_raw/pd-vs-healthy_raw.npz \
        --task pd-vs-healthy --model-type cnn_lstm --epochs 15

All models are registered in ``outputs/eeg_engine/registry.json`` and carry a
model card with limitations. Results are research-only, not clinical evidence.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.eeg_engine.models.train import train_classical_task, train_deep_task  # noqa: E402


def _load_raw(path: str):
    data = np.load(path, allow_pickle=False)
    return (
        data["windows"],
        data["labels"].astype(str),
        data["subject_ids"].astype(str),
        data["class_order"].astype(str).tolist() if "class_order" in data else None,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["classical", "deep"], required=True)
    parser.add_argument("--task", required=True, help="Research task identifier used by the registry/API")
    parser.add_argument("--features", help="Feature CSV for classical training")
    parser.add_argument("--raw-npz", help="Raw-window NPZ for deep training")
    parser.add_argument("--positive-class", action="append", default=None,
                        help="Class to include; repeat for multiclass (e.g. --positive-class Healthy --positive-class Alzheimer's)")
    parser.add_argument("--negative-class", default=None,
                        help="Second class for a binary task (optional if --positive-class is repeated)")
    parser.add_argument("--dataset-id", default=None)
    parser.add_argument("--model-type", choices=["cnn", "lstm", "cnn_lstm"], default="cnn_lstm")
    parser.add_argument("--model-id", default=None)
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--test-size", type=float, default=0.25)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--search-iterations", type=int, default=15)
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--no-register", action="store_true")
    parser.add_argument("--include-qc-flagged", action="store_true")
    parser.add_argument("--notes", default="")
    parser.add_argument("--verbose", type=int, default=0)
    args = parser.parse_args()

    if args.mode == "classical":
        if not args.features:
            raise SystemExit("--features is required for classical training")
        if not args.positive_class:
            raise SystemExit("--positive-class is required for classical training")
        frame = pd.read_csv(args.features)
        positive = args.positive_class[0] if len(args.positive_class) == 1 else args.positive_class
        result = train_classical_task(
            frame,
            task=args.task,
            positive_class=positive,
            negative_class=args.negative_class,
            dataset_id=args.dataset_id,
            test_size=args.test_size,
            seed=args.seed,
            search_iterations=args.search_iterations,
            output_dir=args.output_dir,
            register=not args.no_register,
            model_id=args.model_id,
            version=args.version,
            notes=args.notes,
            include_qc_flagged=args.include_qc_flagged,
        )
    else:
        if not args.raw_npz:
            raise SystemExit("--raw-npz is required for deep training")
        windows, labels, groups, class_order = _load_raw(args.raw_npz)
        result = train_deep_task(
            windows,
            labels,
            groups,
            task=args.task,
            model_type=args.model_type,
            class_order=class_order,
            test_size=args.test_size,
            seed=args.seed,
            epochs=args.epochs,
            batch_size=args.batch_size,
            learning_rate=args.learning_rate,
            output_dir=args.output_dir,
            register=not args.no_register,
            model_id=args.model_id,
            version=args.version,
            notes=args.notes,
            verbose=args.verbose,
        )

    print(json.dumps({k: v for k, v in result.items() if k not in ("model",)}, indent=2, default=str))


if __name__ == "__main__":
    main()
