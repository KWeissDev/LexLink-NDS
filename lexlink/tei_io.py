"""Extract/Load: TEI-Wörterbücher lesen und angereichert wieder schreiben."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from . import TEI_NS, XML_NS

NS = {"tei": TEI_NS}
XML_ID = f"{{{XML_NS}}}id"
XML_LANG = f"{{{XML_NS}}}lang"


@dataclass
class Entry:
    id: str
    lemma: str
    pos: str
    gender: str | None
    definition: str
    sense_id: str
    dictionary: str                 # Kürzel des Quellwörterbuchs
    normalized: str = ""            # wird in der Transformation gesetzt
    concept: str | None = None      # Ergebnis des Entity Linking
    concept_score: float = 0.0

    @property
    def gloss_terms(self) -> list[str]:
        """Bedeutungsangabe in einzelne Glossen zerlegen ("Haus, Wohngebäude" -> [...])."""
        import re
        text = re.sub(r"\([^)]*\)", " ", self.definition)
        return [t.strip() for t in text.split(",") if t.strip()]


@dataclass
class Dictionary:
    key: str
    title: str
    path: Path
    tree: etree._ElementTree
    entries: list[Entry] = field(default_factory=list)


def read_dictionary(path: Path, key: str) -> Dictionary:
    tree = etree.parse(str(path))
    title = tree.findtext(".//tei:titleStmt/tei:title", namespaces=NS) or path.stem
    d = Dictionary(key=key, title=title, path=path, tree=tree)
    for e in tree.iterfind(".//tei:body/tei:entry", namespaces=NS):
        sense = e.find("tei:sense", NS)
        d.entries.append(Entry(
            id=e.get(XML_ID),
            lemma=e.findtext("tei:form[@type='lemma']/tei:orth", namespaces=NS).strip(),
            pos=e.find("tei:gramGrp/tei:pos", NS).get("norm"),
            gender=e.findtext("tei:gramGrp/tei:gen", namespaces=NS),
            definition=sense.findtext("tei:def", namespaces=NS).strip(),
            sense_id=sense.get(XML_ID),
            dictionary=key,
        ))
    return d


def _cert(score: float) -> str:
    return "high" if score >= 0.85 else "medium" if score >= 0.70 else "low"


def write_enriched(d: Dictionary, links: dict[str, list[tuple[str, str, float]]],
                   concept_base: str, out: Path) -> None:
    """Annotationen in den TEI-Baum zurückschreiben.

    * <form type="normalized"> mit der normalisierten Schreibung
    * <ref type="concept"> im <sense> (Entity Linking)
    * <xr type="correspondence"> zu Einträgen anderer Wörterbücher (Matching)
    """
    t = lambda name: f"{{{TEI_NS}}}{name}"
    by_id = {e.id: e for e in d.entries}
    for el in d.tree.iterfind(".//tei:body/tei:entry", namespaces=NS):
        entry = by_id[el.get(XML_ID)]
        lemma_form = el.find("tei:form[@type='lemma']", NS)
        nf = etree.Element(t("form"), type="normalized")
        etree.SubElement(nf, t("orth")).text = entry.normalized
        nf.tail = lemma_form.tail
        lemma_form.addnext(nf)

        if entry.concept:
            sense = el.find("tei:sense", NS)
            ref = etree.SubElement(sense, t("ref"), type="concept",
                                   target=f"{concept_base}{entry.concept}",
                                   cert=_cert(entry.concept_score))
            ref.text = entry.concept

        for target_file, target_id, score in links.get(entry.id, []):
            xr = etree.SubElement(el, t("xr"), type="correspondence")
            r = etree.SubElement(xr, t("ref"), target=f"{target_file}#{target_id}", cert=_cert(score))
            r.text = target_id

    out.parent.mkdir(parents=True, exist_ok=True)
    etree.indent(d.tree, space="  ")
    d.tree.write(str(out), encoding="UTF-8", xml_declaration=True, pretty_print=True)
