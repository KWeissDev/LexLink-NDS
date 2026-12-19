"""Load: Überführung in einen Knowledge Graph nach OntoLex-Lemon."""
from __future__ import annotations

from decimal import Decimal

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

from .linking import Match
from .tei_io import Dictionary

ONTOLEX = Namespace("http://www.w3.org/ns/lemon/ontolex#")
LIME = Namespace("http://www.w3.org/ns/lemon/lime#")
VARTRANS = Namespace("http://www.w3.org/ns/lemon/vartrans#")
LEXINFO = Namespace("http://www.lexinfo.net/ontology/3.0/lexinfo#")
LIND = Namespace("https://example.org/lexlink-nds/ontology#")
BASE = Namespace("https://example.org/lexlink-nds/data/")
# eigene Namensräume je Ressourcentyp -> lesbare Präfixe im Turtle (entry:nn_huus)
NS = {k: Namespace(f"{BASE}{k}/") for k in ["entry", "form", "sense", "relation", "concept", "lexicon"]}

POS = {"NOUN": LEXINFO.noun, "VERB": LEXINFO.verb, "ADJ": LEXINFO.adjective, "ADV": LEXINFO.adverb}
GENDER = {"m": LEXINFO.masculine, "f": LEXINFO.feminine, "n": LEXINFO.neuter}


def new_graph() -> Graph:
    g = Graph()
    for p, ns in [("ontolex", ONTOLEX), ("lime", LIME), ("vartrans", VARTRANS),
                  ("lexinfo", LEXINFO), ("lind", LIND), ("skos", SKOS),
                  ("dct", DCTERMS), ("data", BASE), ("owl", OWL), *NS.items()]:
        g.bind(p, ns)
    return g


def concept_uri(cid: str) -> URIRef:
    return NS["concept"][cid]


def entry_uri(eid: str) -> URIRef:
    return NS["entry"][eid]


def add_concepts(g: Graph, concepts: list[dict]) -> None:
    scheme = BASE["concept-scheme"]
    g.add((scheme, RDF.type, SKOS.ConceptScheme))
    g.add((scheme, SKOS.prefLabel, Literal("LexLink-NDS Begriffsliste", lang="de")))
    for c in concepts:
        u = concept_uri(c["id"])
        g.add((u, RDF.type, SKOS.Concept))
        g.add((u, SKOS.inScheme, scheme))
        g.add((u, SKOS.notation, Literal(c["id"])))
        g.add((u, SKOS.prefLabel, Literal(c["label"], lang="de")))
        for alt in c.get("alt", []):
            g.add((u, SKOS.altLabel, Literal(alt, lang="de")))


def add_dictionary(g: Graph, d: Dictionary) -> None:
    lex = NS["lexicon"][d.key]
    g.add((lex, RDF.type, LIME.Lexicon))
    g.add((lex, RDFS.label, Literal(d.title, lang="de")))
    g.add((lex, LIME.language, Literal("nds")))
    g.add((lex, DCTERMS.source, Literal(d.path.name)))
    for e in d.entries:
        u = entry_uri(e.id)
        g.add((lex, LIME.entry, u))
        g.add((u, LIND.sourceDictionary, lex))
        g.add((u, RDF.type, ONTOLEX.LexicalEntry))
        g.add((u, RDF.type, ONTOLEX.Word))
        g.add((u, RDFS.label, Literal(e.lemma, lang="nds")))
        g.add((u, LEXINFO.partOfSpeech, POS[e.pos]))
        if e.gender:
            g.add((u, LEXINFO.gender, GENDER[e.gender]))

        form = NS["form"][e.id]
        g.add((u, ONTOLEX.canonicalForm, form))
        g.add((form, RDF.type, ONTOLEX.Form))
        g.add((form, ONTOLEX.writtenRep, Literal(e.lemma, lang="nds")))
        g.add((form, LIND.normalizedRep, Literal(e.normalized)))

        sense = NS["sense"][e.sense_id]
        g.add((u, ONTOLEX.sense, sense))
        g.add((sense, RDF.type, ONTOLEX.LexicalSense))
        g.add((sense, SKOS.definition, Literal(e.definition, lang="de")))
        if e.concept:
            g.add((sense, ONTOLEX.reference, concept_uri(e.concept)))
            g.add((sense, ONTOLEX.isLexicalizedSenseOf, concept_uri(e.concept)))


def _dec(x: float) -> Literal:
    return Literal(Decimal(f"{float(x):.4f}"), datatype=XSD.decimal)


def add_matches(g: Graph, matches: list[Match], method: str) -> None:
    for m in matches:
        rel = NS["relation"][f"{m.source.id}--{m.target.id}"]
        g.add((rel, RDF.type, LIND.DialectalCorrespondence))
        g.add((rel, RDF.type, VARTRANS.LexicalRelation))
        g.add((rel, VARTRANS.source, entry_uri(m.source.id)))
        g.add((rel, VARTRANS.target, entry_uri(m.target.id)))
        g.add((rel, VARTRANS.category, LIND.correspondence))
        g.add((rel, LIND.confidence, _dec(m.score)))
        g.add((rel, LIND.formSimilarity, _dec(m.form_sim)))
        g.add((rel, LIND.glossSimilarity, _dec(m.gloss_sim)))
        g.add((rel, LIND.matchMethod, Literal(method)))
        g.add((entry_uri(m.source.id), VARTRANS.relates, rel))
