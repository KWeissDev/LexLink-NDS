"""Entity Linking (Eintrag -> Konzept) und Matching zwischen Wörterbüchern."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment

from .embeddings import GlossEmbedder, SubwordEmbedder, cosine_matrix
from .tei_io import Entry


# ---------------------------------------------------------------- Entity Linking
def link_concepts(entries: list[Entry], concepts: list[dict], embedder: GlossEmbedder,
                  threshold: float = 0.80) -> None:
    """Jede Bedeutungsangabe mit dem ähnlichsten Konzept der Begriffsliste verknüpfen.

    Kandidaten = Konzeptlabel + Alternativlabel. Liegt die beste Ähnlichkeit
    unter ``threshold``, bleibt der Eintrag unverknüpft (NIL) - lieber kein
    Link als ein falscher.
    """
    labels, owners = [], []
    for c in concepts:
        for lab in [c["label"], *c.get("alt", [])]:
            labels.append(lab)
            owners.append(c["id"])
    L = embedder.encode(labels)
    for e in entries:
        G = embedder.encode(e.gloss_terms)
        sims = cosine_matrix(G, L)
        i, j = np.unravel_index(np.argmax(sims), sims.shape)
        best = float(sims[i, j])
        if best >= threshold:
            e.concept, e.concept_score = owners[j], best
        else:
            e.concept, e.concept_score = None, best


# ---------------------------------------------------------------- Matching
@dataclass
class MatchConfig:
    """Gewichte der Evidenzquellen.

    Kombination als Noisy-OR:  score = 1 - (1 - w_f*F) * (1 - w_g*G) * (1 - w_c*C)
    Jede Quelle kann einen Treffer allein begründen (Form bei *Foot/Faut*,
    Bedeutung bei *Deern/Wicht*), ohne dass eine schwache andere Quelle den
    Wert herunterzieht - anders als bei einem gewichteten Mittel.
    """
    name: str
    w_form: float
    w_gloss: float
    w_concept: float = 0.0
    threshold: float = 0.60


CONFIGS = [
    MatchConfig("nur Form (normalisiert, Subword)", 1.0, 0.0),
    MatchConfig("nur Bedeutung (Glossen-Vektoren)", 0.0, 1.0),
    MatchConfig("kombiniert (Form + Bedeutung + Konzept)", 0.95, 0.95, 0.5),
]


@dataclass
class Match:
    source: Entry
    target: Entry
    score: float
    form_sim: float
    gloss_sim: float


def _gloss_sim(a: Entry, b: Entry, emb: GlossEmbedder) -> float:
    """Ähnlichkeit zweier Bedeutungsangaben = beste Übereinstimmung zweier Glossen."""
    return float(cosine_matrix(emb.encode(a.gloss_terms), emb.encode(b.gloss_terms)).max())


def similarity_matrices(A: list[Entry], B: list[Entry], form_emb: SubwordEmbedder,
                        gloss_emb: GlossEmbedder):
    F = cosine_matrix(form_emb.encode([e.normalized for e in A]),
                      form_emb.encode([e.normalized for e in B]))
    G = np.array([[_gloss_sim(a, b, gloss_emb) for b in B] for a in A])
    C = np.array([[1.0 if a.concept and a.concept == b.concept else 0.0 for b in B] for a in A])
    P = np.array([[1.0 if a.pos == b.pos else 0.0 for b in B] for a in A])
    return F, G, C, P


def match(A: list[Entry], B: list[Entry], mats, cfg: MatchConfig) -> list[Match]:
    """Globale 1:1-Zuordnung (Ungarische Methode) über die gewichtete Ähnlichkeit.

    Wortart muss übereinstimmen (harte Bedingung); Paare unter dem
    Schwellwert werden verworfen, damit Einträge ohne Gegenstück offen bleiben.
    """
    F, G, C, P = mats
    S = (1 - (1 - cfg.w_form * F) * (1 - cfg.w_gloss * G) * (1 - cfg.w_concept * C)) * P
    rows, cols = linear_sum_assignment(-S)
    return [Match(A[i], B[j], float(S[i, j]), float(F[i, j]), float(G[i, j]))
            for i, j in zip(rows, cols) if S[i, j] >= cfg.threshold]
