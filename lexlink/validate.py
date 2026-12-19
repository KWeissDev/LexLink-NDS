"""Qualitätssicherung: XSD für TEI, SHACL für den Knowledge Graph."""
from __future__ import annotations

from pathlib import Path

from lxml import etree
from pyshacl import validate as shacl_validate
from rdflib import Graph, Namespace

SH = Namespace("http://www.w3.org/ns/shacl#")


def xsd_validate(xml_path: Path, xsd_path: Path) -> tuple[bool, list[str]]:
    schema = etree.XMLSchema(etree.parse(str(xsd_path)))
    ok = schema.validate(etree.parse(str(xml_path)))
    return ok, [f"Zeile {e.line}: {e.message}" for e in schema.error_log]


def shacl_check(data: Graph, shapes_path: Path, ontology_path: Path | None = None) -> dict:
    shapes = Graph().parse(str(shapes_path))
    ont = Graph().parse(str(ontology_path)) if ontology_path else None
    conforms, report_g, report_text = shacl_validate(
        data, shacl_graph=shapes, ont_graph=ont, inference="rdfs", advanced=True, allow_warnings=True)
    results = []
    for r in report_g.subjects(predicate=None, object=SH.ValidationResult):
        results.append({
            "severity": str(report_g.value(r, SH.resultSeverity)).split("#")[-1],
            "focus": str(report_g.value(r, SH.focusNode)).rsplit("/", 1)[-1],
            "message": str(report_g.value(r, SH.resultMessage)),
        })
    violations = [r for r in results if r["severity"] == "Violation"]
    return {"conforms": conforms, "results": results,
            "violations": len(violations), "warnings": len(results) - len(violations)}
