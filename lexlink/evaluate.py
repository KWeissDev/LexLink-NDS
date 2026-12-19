"""Evaluation gegen einen manuell erstellten Goldstandard."""
from __future__ import annotations

import csv
from pathlib import Path


def load_gold(path: Path) -> set[tuple[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return {(r["source"], r["target"]) for r in csv.DictReader(f)}


def prf(predicted: set[tuple[str, str]], gold: set[tuple[str, str]]) -> dict:
    tp = len(predicted & gold)
    p = tp / len(predicted) if predicted else 0.0
    r = tp / len(gold) if gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": len(predicted - gold), "fn": len(gold - predicted),
            "precision": p, "recall": r, "f1": f}
