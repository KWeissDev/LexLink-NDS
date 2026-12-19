#!/usr/bin/env python3
"""LexLink-NDS - ETL-Pipeline für die Vernetzung dialektaler Wörterbücher.

  Extract   TEI-Wörterbücher lesen, gegen XSD prüfen
  Transform Normalisieren, Embeddings, Entity Linking, Matching
  Load      angereichertes TEI + RDF-Knowledge-Graph (OntoLex-Lemon)
  Validate  XSD (Ausgabe-TEI) + SHACL (Graph)
  Query     SPARQL-Auswertungen
  Evaluate  Precision / Recall / F1 gegen Goldstandard

Aufruf:  python run_pipeline.py          # Entwicklungsdaten -> output/
         python run_pipeline.py --test   # getrennte Testdaten -> output/test/
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from lexlink.embeddings import GlossEmbedder, SubwordEmbedder
from lexlink.evaluate import load_gold, prf
from lexlink.linking import CONFIGS, link_concepts, match, similarity_matrices
from lexlink.normalize import normalize
from lexlink.rdf_export import add_concepts, add_dictionary, add_matches, new_graph
from lexlink.report import write_report
from lexlink.tei_io import read_dictionary, write_enriched
from lexlink.validate import shacl_check, xsd_validate

ROOT = Path(__file__).parent
DATA, OUT = ROOT / "data", ROOT / "output"
XSD = ROOT / "schema" / "tei_lex_subset.xsd"
SHAPES = ROOT / "shapes" / "lexicon_shapes.ttl"
ONTOLOGY = ROOT / "ontology" / "lexlink.ttl"
SOURCES = [("nn", DATA / "tei" / "wb_nordnds.xml"), ("wf", DATA / "tei" / "wb_westf.xml")]
GOLD = DATA / "gold_links.csv"
CONCEPTS = [DATA / "concepts.json"]

# Getrennter Testdatensatz: wurde bei der Wahl von Formel, Gewichten und
# Schwellwerten NICHT verwendet. Das Verfahren läuft darauf unverändert.
TEST = dict(
    sources=[("tn", DATA / "test" / "wb_nordnds_test.xml"), ("tw", DATA / "test" / "wb_westf_test.xml")],
    gold=DATA / "test" / "gold_links_test.csv",
    concepts=[DATA / "concepts.json", DATA / "test" / "concepts_test.json"],
    out=OUT / "test",
    label="Testdaten (nicht zur Entwicklung verwendet)",
)


def log(step: str, msg: str) -> None:
    print(f"[{step:9}] {msg}")


def main(sources=SOURCES, gold=GOLD, concepts=CONCEPTS, out=OUT,
         label="Entwicklungsdaten") -> dict:
    t0 = time.perf_counter()
    OUT, SOURCES = out, sources          # lokale Namen für den Rest der Funktion
    OUT.mkdir(parents=True, exist_ok=True)
    stats: dict = {"steps": [], "label": label}
    concept_files = concepts

    # ---------------------------------------------------------------- Extract
    dicts = []
    for key, path in SOURCES:
        ok, errs = xsd_validate(path, XSD)
        if not ok:
            raise SystemExit(f"XSD-Fehler in {path.name}:\n" + "\n".join(errs))
        d = read_dictionary(path, key)
        dicts.append(d)
        log("EXTRACT", f"{path.name}: {len(d.entries)} Einträge, XSD gültig")
    A, B = dicts[0].entries, dicts[1].entries
    concepts = [c for f in concept_files
                for c in json.loads(f.read_text(encoding="utf-8"))["concepts"]]

    # ---------------------------------------------------------------- Transform
    norm_trace = {}
    for e in A + B:
        e.normalized, steps = normalize(e.lemma, trace=True)
        norm_trace[e.id] = steps
    changed = sum(1 for e in A + B if e.normalized != e.lemma.lower())
    log("NORMALIZE", f"{changed} von {len(A) + len(B)} Schreibungen durch Regeln verändert")

    form_emb = SubwordEmbedder().fit([e.normalized for e in A + B])
    gloss_texts = [t for e in A + B for t in e.gloss_terms]
    gloss_texts += [l for c in concepts for l in [c["label"], *c.get("alt", [])]]
    gloss_emb = GlossEmbedder().fit(gloss_texts)
    log("EMBED", f"Form-Vektorraum: {len(form_emb.vec.vocabulary_)} Dim., "
                 f"Glossen-Vektorraum: {len(gloss_emb.vec.vocabulary_)} Dim.")

    link_concepts(A + B, concepts, gloss_emb)
    linked = [e for e in A + B if e.concept]
    log("LINK", f"Entity Linking: {len(linked)}/{len(A) + len(B)} Einträge mit Konzept verknüpft")

    mats = similarity_matrices(A, B, form_emb, gloss_emb)
    gold = load_gold(gold)
    evaluation, results = [], {}
    for cfg in CONFIGS:
        ms = match(A, B, mats, cfg)
        scores = prf({(m.source.id, m.target.id) for m in ms}, gold)
        evaluation.append({"config": cfg.name, **scores})
        results[cfg.name] = ms
        log("MATCH", f"{cfg.name:42} P={scores['precision']:.2f} R={scores['recall']:.2f} "
                     f"F1={scores['f1']:.2f}")
    best_cfg = CONFIGS[-1]
    matches = results[best_cfg.name]

    # ---------------------------------------------------------------- Load
    links_a = {m.source.id: [(f"{SOURCES[1][1].stem}_enriched.xml", m.target.id, m.score)] for m in matches}
    links_b = {m.target.id: [(f"{SOURCES[0][1].stem}_enriched.xml", m.source.id, m.score)] for m in matches}
    concept_base = "https://example.org/lexlink-nds/data/concept/"
    enriched = []
    for d, links in [(dicts[0], links_a), (dicts[1], links_b)]:
        target = OUT / f"{d.path.stem}_enriched.xml"
        write_enriched(d, links, concept_base, target)
        enriched.append(target)
    log("LOAD", f"angereichertes TEI: {', '.join(p.name for p in enriched)}")

    g = new_graph()
    add_concepts(g, concepts)
    for d in dicts:
        add_dictionary(g, d)
    add_matches(g, matches, best_cfg.name)
    g.serialize(OUT / "knowledge_graph.ttl", format="turtle")
    log("LOAD", f"Knowledge Graph: {len(g)} Tripel -> knowledge_graph.ttl")

    # ---------------------------------------------------------------- Validate
    xsd_out = {p.name: xsd_validate(p, XSD) for p in enriched}
    for name, (ok, errs) in xsd_out.items():
        log("VALIDATE", f"XSD {name}: {'gültig' if ok else 'FEHLER ' + '; '.join(errs)}")
    shacl = shacl_check(g, SHAPES, ONTOLOGY)
    log("VALIDATE", f"SHACL: konform={shacl['conforms']}, Verstöße={shacl['violations']}, "
                    f"Warnungen={shacl['warnings']}")

    # ---------------------------------------------------------------- Query
    queries = {}
    for q in sorted((ROOT / "queries").glob("*.rq")):
        text = q.read_text(encoding="utf-8")
        res = g.query(text)
        cols = [str(v) for v in res.vars]
        rows = [[("" if v is None else str(v)) for v in row] for row in res]
        title = text.splitlines()[0].lstrip("# ").strip()
        queries[q.name] = {"title": title, "query": text, "cols": cols, "rows": rows}
        log("QUERY", f"{q.name}: {len(rows)} Ergebnisse")

    # ---------------------------------------------------------------- Report
    stats.update(
        dicts=dicts, matches=matches, evaluation=evaluation, shacl=shacl, xsd=xsd_out,
        queries=queries, triples=len(g), norm_trace=norm_trace, concepts=concepts,
        gold=gold, runtime=time.perf_counter() - t0, best=best_cfg,
    )
    write_report(stats, OUT / "report.html")
    log("REPORT", f"{(OUT / 'report.html').relative_to(ROOT)} geschrieben ({stats['runtime']:.1f} s)")
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--test", action="store_true",
                    help="auf dem getrennten Testdatensatz auswerten (Ausgabe in output/test/)")
    args = ap.parse_args()
    main(**TEST) if args.test else main()
