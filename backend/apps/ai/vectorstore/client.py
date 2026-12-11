import math


def cosine(a, b) -> float:
    if len(a) != len(b):
        return 0.0
    return math.sumprod(a, b)


def top_k(query, vectors: dict, k: int | None = None) -> list[tuple[object, float]]:
    scored = sorted(((key, cosine(query, vector)) for key, vector in vectors.items()), key=lambda kv: -kv[1])
    return scored if k is None else scored[:k]
