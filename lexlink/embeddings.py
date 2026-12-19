"""Vektorrepräsentationen für Formen und Glossen.

Zwei Embedding-Räume:

* ``SubwordEmbedder``  - Zeichen-n-Gramme (fastText-Idee) für dialektale
  Schreibformen. Robust gegenüber orthographischer Variation.
* ``GlossEmbedder``    - Embeddings für die standarddeutschen
  Bedeutungsangaben, Grundlage für semantisches Matching.

Beide sind offline lauffähig (TF-IDF über n-Gramme, optional per LSA zu
dichten Vektoren verdichtet). Die Schnittstelle ``encode(texts) -> np.ndarray``
ist bewusst schlicht, damit sich vortrainierte Modelle (fastText,
Sentence-Transformers / BERT-Varianten) ohne Änderung am Rest der Pipeline
einsetzen lassen - siehe ``try_transformer_embedder``.
"""
from __future__ import annotations

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize as l2


class SubwordEmbedder:
    def __init__(self, ngram_range=(1, 4), dims: int | None = None):
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=ngram_range,
                                   lowercase=True, sublinear_tf=True)
        self.dims = dims
        self.svd = None

    def fit(self, texts: list[str]) -> "SubwordEmbedder":
        X = self.vec.fit_transform(texts)
        if self.dims and self.dims < X.shape[1]:
            self.svd = TruncatedSVD(n_components=self.dims, random_state=0).fit(X)
        return self

    def encode(self, texts: list[str]) -> np.ndarray:
        X = self.vec.transform(texts)
        X = self.svd.transform(X) if self.svd is not None else X.toarray()
        return l2(X)


class GlossEmbedder(SubwordEmbedder):
    """Glossen-Vektoren; nutzt dieselbe Technik, eigener Vektorraum."""

    def __init__(self, dims: int | None = None):
        super().__init__(ngram_range=(2, 5), dims=dims)


def cosine_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    return np.clip(A @ B.T, 0.0, 1.0)


def try_transformer_embedder(model_name: str = "paraphrase-multilingual-MiniLM-L12-v2"):
    """Optional: vortrainiertes Satz-Embedding-Modell, falls installiert.

    Gibt ein Objekt mit ``fit``/``encode`` zurück oder ``None``.
    """
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore
    except ImportError:
        return None

    class _ST:
        def __init__(self):
            self.m = SentenceTransformer(model_name)

        def fit(self, texts):
            return self

        def encode(self, texts):
            return l2(np.asarray(self.m.encode(texts)))

    return _ST()
