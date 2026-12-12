"""Classical machine-learning candidates.

Candidates: Logistic Regression, Random Forest, Extra Trees, RBF SVM and
Gradient Boosting (plus Histogram-based Gradient Boosting). All are scikit-learn
pipelines that impute missing values and drop zero-variance features; linear and
SVM models are standardised. Hyperparameters are selected with training-only
cross-validation; the holdout set is never used for selection or calibration.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import (
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

SEED = 42

MODEL_NAMES = [
    "logistic_regression",
    "random_forest",
    "extra_trees",
    "rbf_svm",
    "gradient_boosting",
    "hist_gradient_boosting",
]


def candidates(seed: int = SEED) -> Dict[str, Tuple[Pipeline, dict]]:
    """Return ``{name: (pipeline, hyperparameter_space)}``."""
    common = [("imputer", SimpleImputer(strategy="median")), ("variance", VarianceThreshold())]
    return {
        "logistic_regression": (
            Pipeline(
                common
                + [
                    ("scale", StandardScaler()),
                    ("model", LogisticRegression(max_iter=4000, class_weight="balanced", random_state=seed)),
                ]
            ),
            {"model__C": [0.01, 0.1, 1, 10, 100]},
        ),
        "random_forest": (
            Pipeline(
                common
                + [
                    (
                        "model",
                        RandomForestClassifier(
                            class_weight="balanced_subsample", n_jobs=-1, random_state=seed
                        ),
                    )
                ]
            ),
            {
                "model__n_estimators": [200, 400, 700],
                "model__max_depth": [None, 3, 5, 8],
                "model__min_samples_leaf": [1, 2, 3, 5],
                "model__max_features": ["sqrt", 0.5, 1.0],
            },
        ),
        "extra_trees": (
            Pipeline(
                common
                + [
                    (
                        "model",
                        ExtraTreesClassifier(class_weight="balanced", n_jobs=-1, random_state=seed),
                    )
                ]
            ),
            {
                "model__n_estimators": [200, 400, 700],
                "model__max_depth": [None, 3, 5, 8],
                "model__min_samples_leaf": [1, 2, 3, 5],
                "model__max_features": ["sqrt", 0.5, 1.0],
            },
        ),
        "rbf_svm": (
            Pipeline(
                common
                + [
                    ("scale", StandardScaler()),
                    (
                        "model",
                        SVC(kernel="rbf", class_weight="balanced", probability=True, random_state=seed),
                    ),
                ]
            ),
            {"model__C": [0.1, 1, 10, 100], "model__gamma": ["scale", "auto", 0.001, 0.01, 0.1]},
        ),
        "gradient_boosting": (
            Pipeline(
                common
                + [
                    (
                        "model",
                        GradientBoostingClassifier(random_state=seed),
                    )
                ]
            ),
            {
                "model__n_estimators": [100, 200, 300],
                "model__learning_rate": [0.02, 0.05, 0.1],
                "model__max_depth": [2, 3, 5],
                "model__subsample": [0.8, 1.0],
            },
        ),
        "hist_gradient_boosting": (
            Pipeline(
                common
                + [("model", HistGradientBoostingClassifier(random_state=seed))]
            ),
            {
                "model__learning_rate": [0.02, 0.05, 0.1],
                "model__max_iter": [100, 200],
                "model__max_leaf_nodes": [7, 15, 31],
                "model__l2_regularization": [0, 0.1, 1, 10],
            },
        ),
    }


def select_and_fit(
    X_train,
    y_train,
    seed: int = SEED,
    search_iterations: int = 15,
    n_splits: int = 5,
    scoring: str = "balanced_accuracy",
    calibrate: bool = True,
    verbose: bool = False,
) -> Dict:
    """Select the best classical candidate on training data and fit it.

    Returns a dict with ``model`` (best fitted estimator), ``name``,
    ``comparison`` (CV results per candidate) and ``calibration`` description.
    """
    import numpy as np

    X_train = np.asarray(X_train)
    y_train = np.asarray(y_train)
    folds = int(max(2, min(n_splits, int(np.min(np.unique(y_train, return_counts=True)[1])))))
    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    comparison = []
    fitted: Dict[str, object] = {}
    for name, (pipeline, space) in candidates(seed).items():
        try:
            search = RandomizedSearchCV(
                pipeline,
                space,
                n_iter=search_iterations,
                scoring=scoring,
                cv=cv,
                random_state=seed,
                n_jobs=-1,
                refit=True,
                error_score="raise",
            )
            search.fit(X_train, y_train)
            fitted[name] = search.best_estimator_
            comparison.append(
                {
                    "model": name,
                    "inner_cv_score": float(search.best_score_),
                    "best_params": {k: _jsonable(v) for k, v in search.best_params_.items()},
                }
            )
            if verbose:
                print(f"[classical] {name}: CV {search.best_score_:.4f}")
        except Exception as exc:  # pragma: no cover - defensive
            if verbose:
                print(f"[classical] {name} failed: {exc}")
            continue
    if not fitted:
        raise RuntimeError("All classical model candidates failed")

    comparison.sort(key=lambda row: row["inner_cv_score"], reverse=True)
    best_name = comparison[0]["model"]
    model = fitted[best_name]

    calibration = "not performed"
    if calibrate:
        try:
            calibrated = CalibratedClassifierCV(estimator=model, method="sigmoid", cv=3, ensemble=False)
            calibrated.fit(X_train, y_train)
            model = calibrated
            calibration = "sigmoid CV calibration on training participants only"
        except Exception as exc:  # pragma: no cover - defensive
            calibration = f"not performed (calibration failed: {exc})"

    return {
        "model": model,
        "name": best_name,
        "comparison": comparison,
        "calibration": calibration,
        "cv_folds": folds,
    }


def _jsonable(value):
    try:
        import numpy as np

        if isinstance(value, np.generic):
            return value.item()
    except Exception:
        pass
    return value
