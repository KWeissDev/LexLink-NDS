"""Tests für LexLink-NDS.  Aufruf:  python -m unittest discover -s tests -v"""
import sys
import unittest
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lexlink.normalize import normalize  # noqa: E402
from lexlink.tei_io import read_dictionary  # noqa: E402
from lexlink.validate import shacl_check, xsd_validate  # noqa: E402

XSD = ROOT / "schema" / "tei_lex_subset.xsd"
SHAPES = ROOT / "shapes" / "lexicon_shapes.ttl"
ONT = ROOT / "ontology" / "lexlink.ttl"


class NormalizeTest(unittest.TestCase):
    def test_variants_collapse(self):
        for a, b in [("Huus", "Hius"), ("Peerd", "Piärd"), ("Foot", "Faut"),
                     ("Koh", "Kau"), ("Katt", "Katte"), ("Snee", "Snei"), ("Fisch", "Fisk")]:
            with self.subTest(a=a, b=b):
                self.assertEqual(normalize(a), normalize(b))

    def test_heteronyms_stay_apart(self):
        self.assertNotEqual(normalize("Deern"), normalize("Wicht"))

    def test_trace_lists_rules(self):
        _, steps = normalize("Piärd", trace=True)
        self.assertTrue(any("iä" in d for d, _, _ in steps))


class TeiTest(unittest.TestCase):
    def test_inputs_valid(self):
        for f in (ROOT / "data" / "tei").glob("*.xml"):
            ok, errs = xsd_validate(f, XSD)
            self.assertTrue(ok, errs)

    def test_xsd_rejects_unknown_pos(self, tmp=ROOT / "output" / "_bad.xml"):
        src = (ROOT / "data" / "tei" / "wb_westf.xml").read_text(encoding="utf-8")
        tmp.parent.mkdir(exist_ok=True)
        tmp.write_text(src.replace('norm="NOUN"', 'norm="SUBST"', 1), encoding="utf-8")
        try:
            ok, errs = xsd_validate(tmp, XSD)
            self.assertFalse(ok)
            self.assertTrue(any("SUBST" in e for e in errs))
        finally:
            tmp.unlink()

    def test_reader(self):
        d = read_dictionary(ROOT / "data" / "tei" / "wb_nordnds.xml", "nn")
        e = next(e for e in d.entries if e.id == "nn_huus")
        self.assertEqual((e.lemma, e.pos, e.gender), ("Huus", "NOUN", "n"))
        self.assertEqual(e.gloss_terms, ["Haus", "Wohngebäude"])


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import io
        from contextlib import redirect_stdout
        import run_pipeline
        with redirect_stdout(io.StringIO()):
            cls.stats = run_pipeline.main()

    def test_combined_beats_single_sources(self):
        f1 = {e["config"]: e["f1"] for e in self.stats["evaluation"]}
        combined = f1[self.stats["best"].name]
        self.assertTrue(all(combined >= v for v in f1.values()))

    def test_heteronym_found(self):
        pairs = {(m.source.lemma, m.target.lemma) for m in self.stats["matches"]}
        self.assertIn(("Deern", "Wicht"), pairs)
        self.assertIn(("snacken", "küern"), pairs)

    def test_outputs_valid(self):
        self.assertTrue(all(ok for ok, _ in self.stats["xsd"].values()))
        self.assertTrue(self.stats["shacl"]["conforms"])


class HeldOutTest(unittest.TestCase):
    """Getrennter Testdatensatz: keine falschen Treffer, Fallen werden nicht verknüpft."""

    @classmethod
    def setUpClass(cls):
        import io
        from contextlib import redirect_stdout
        import run_pipeline
        with redirect_stdout(io.StringIO()):
            cls.stats = run_pipeline.main(**run_pipeline.TEST)

    def test_no_false_positives(self):
        best = next(e for e in self.stats["evaluation"] if e["config"] == self.stats["best"].name)
        self.assertEqual(best["fp"], 0)

    def test_traps_not_linked(self):
        linked = {m.source.id for m in self.stats["matches"]}
        self.assertNotIn("tn_bruut", linked)   # Bruut (Braut) vs. westf. Braut (Brot)
        self.assertNotIn("tn_stuut", linked)   # Stuut (Weißbrot) vs. Braut (Brot)
        self.assertIn(("tn_broot", "tw_braut"),
                      {(m.source.id, m.target.id) for m in self.stats["matches"]})

    def test_combined_beats_single_sources(self):
        f1 = {e["config"]: e["f1"] for e in self.stats["evaluation"]}
        self.assertTrue(all(f1[self.stats["best"].name] >= v for v in f1.values()))


class ShaclTest(unittest.TestCase):
    """Absichtlich fehlerhafte Graphen müssen von den SHACL-Regeln erkannt werden."""

    def setUp(self):
        self.g = Graph().parse(str(ROOT / "output" / "knowledge_graph.ttl"))
        self.ONTOLEX = Namespace("http://www.w3.org/ns/lemon/ontolex#")
        self.LIND = Namespace("https://example.org/lexlink-nds/ontology#")
        self.D = Namespace("https://example.org/lexlink-nds/data/")

    def test_missing_sense_detected(self):
        e = self.D["entry/nn_huus"]
        self.g.remove((e, self.ONTOLEX.sense, None))
        self.assertFalse(shacl_check(self.g, SHAPES, ONT)["conforms"])

    def test_same_dictionary_link_detected(self):
        r = self.D["relation/test"]
        self.g.add((r, RDF.type, self.LIND.DialectalCorrespondence))
        V = Namespace("http://www.w3.org/ns/lemon/vartrans#")
        self.g.add((r, V.source, self.D["entry/nn_huus"]))
        self.g.add((r, V.target, self.D["entry/nn_kark"]))
        self.g.add((r, self.LIND.confidence, Literal(0.9)))
        res = shacl_check(self.g, SHAPES, ONT)
        self.assertFalse(res["conforms"])
        self.assertTrue(any("desselben Wörterbuchs" in r["message"] for r in res["results"]))


if __name__ == "__main__":
    unittest.main()
