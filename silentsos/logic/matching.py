"""Pure maths for deciding who a face belongs to. No camera or database in here."""
from collections import Counter

import numpy as np

from .. import config


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def user_score(emb: np.ndarray, samples: np.ndarray, k: int = config.MATCH_TOP_K) -> float:
    """How well `emb` matches one user: the average of the k best sample similarities."""
    norms = np.linalg.norm(samples, axis=1) * np.linalg.norm(emb)
    sims = (samples @ emb) / norms
    return float(np.sort(sims)[::-1][:k].mean())


def identify(emb, gallery: dict[int, np.ndarray], threshold: float = config.MATCH_THRESHOLD):
    """Return (user_id, score) of the best user at or above the threshold, else (None, best_score)."""
    best_id, best = None, -1.0
    for uid, samples in gallery.items():
        s = user_score(emb, samples)
        if s > best:
            best_id, best = uid, s
    if best_id is not None and best >= threshold:
        return best_id, best
    return None, best


def majority(votes: list, needed: int = config.VERIFY_AGREE):
    """The person (not None) with at least `needed` votes, else None."""
    counts = Counter(v for v in votes if v is not None)
    if not counts:
        return None
    who, n = counts.most_common(1)[0]
    return who if n >= needed else None
