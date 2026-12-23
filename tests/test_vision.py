import numpy as np
from vision.dirt_scorer import (
    MLDirtScorer,
    classical_dirt_score,
    generate_synthetic_cell,
)


def test_classical_vs_ml_dirt_scoring():
    ml = MLDirtScorer()
    train_mae = ml.train_synthetic(n_samples=250, seed=7)
    assert train_mae < 0.08

    # Compare on unseen test set
    rng = np.random.default_rng(99)
    classical_errs, ml_errs = [], []
    for i in range(60):
        lvl = float(rng.uniform(0.0, 1.0))
        img = generate_synthetic_cell(lvl, has_crack=False, seed=1000 + i)
        c_score, crack = classical_dirt_score(img)
        m_score = ml.predict(img)
        assert not crack
        classical_errs.append(abs(c_score - lvl))
        ml_errs.append(abs(m_score - lvl))

    assert np.mean(classical_errs) < 0.25
    assert np.mean(ml_errs) < 0.10


def test_crack_detection_flag():
    img = generate_synthetic_cell(0.1, has_crack=True, seed=12)
    _, crack = classical_dirt_score(img)
    assert crack is True
