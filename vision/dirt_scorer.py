"""
Phase 3: Dirt Data Collection & Scoring (Classical CV vs. Small ML Model).
"""

import cv2
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error


def generate_synthetic_cell(
    dirt_level: float,
    has_crack: bool = False,
    seed: int | None = None,
) -> np.ndarray:
    """Generate a 64x64 BGR image of a solar panel cell with controlled dirt/crack."""
    rng = np.random.default_rng(seed)
    # Dark blue solar cell base
    img = np.zeros((64, 64, 3), dtype=np.uint8)
    img[:, :] = (90, 45, 20)  # BGR dark blue
    # Subtle busbar lines
    img[:, 31:33] = (140, 110, 90)

    if dirt_level > 0.02:
        # Dust/mud overlay (brownish/grayish)
        noise = rng.normal(0.0, 18.0, (64, 64, 1))
        dirt_color = np.array([110, 130, 145], dtype=np.float32)
        alpha = min(0.9, dirt_level * 0.85)
        blended = img.astype(np.float32) * (1.0 - alpha) + dirt_color * alpha + noise
        img = np.clip(blended, 0, 255).astype(np.uint8)

    if has_crack:
        cv2.line(img, (8, 10), (56, 54), (230, 230, 240), 1)
        cv2.line(img, (32, 32), (50, 14), (220, 220, 235), 1)

    return img


def extract_features(img: np.ndarray) -> np.ndarray:
    """Extract classical CV features: [brightness, contrast, laplacian_var, edge_density]."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    brightness = float(np.mean(gray)) / 255.0
    contrast = float(np.std(gray)) / 128.0
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var()) / 2000.0
    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.mean(edges > 0))
    return np.array([brightness, contrast, lap_var, edge_density], dtype=np.float32)


def classical_dirt_score(img: np.ndarray) -> tuple[float, bool]:
    """
    Heuristic dirt score in [0, 1] and crack_suspected flag.
    Clean solar glass is dark blue & uniform; dirt raises brightness & texture.
    """
    brightness, contrast, _, edge_density = extract_features(img)
    # Baseline clean cell brightness ~0.20
    score = max(0.0, min(1.0, (brightness - 0.18) * 2.6 + contrast * 0.35))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    crack_suspected = float(np.percentile(gray, 99)) > 205.0 and edge_density > 0.03
    return float(score), bool(crack_suspected)


class MLDirtScorer:
    """Small RandomForestRegressor trained on classical features."""

    def __init__(self, n_estimators: int = 30, random_state: int = 42):
        self.model = RandomForestRegressor(
            n_estimators=n_estimators, max_depth=6, random_state=random_state
        )
        self.is_trained = False

    def train_synthetic(self, n_samples: int = 300, seed: int = 42) -> float:
        rng = np.random.default_rng(seed)
        X, y = [], []
        for i in range(n_samples):
            lvl = float(rng.uniform(0.0, 1.0))
            img = generate_synthetic_cell(lvl, has_crack=False, seed=seed + i)
            X.append(extract_features(img))
            y.append(lvl)
        X_arr = np.array(X)
        y_arr = np.array(y)
        self.model.fit(X_arr, y_arr)
        self.is_trained = True
        preds = self.model.predict(X_arr)
        return float(mean_absolute_error(y_arr, preds))

    def predict(self, img: np.ndarray) -> float:
        if not self.is_trained:
            raise RuntimeError("MLDirtScorer must be trained before calling predict()")
        feats = extract_features(img).reshape(1, -1)
        return float(np.clip(self.model.predict(feats)[0], 0.0, 1.0))
