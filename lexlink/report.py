"""HTML-Bericht über einen Pipeline-Lauf."""
from __future__ import annotations

from html import escape
from pathlib import Path

CSS = """
:root{--ink:#1d2433;--muted:#5b6473;--line:#e3e6ec;--bg:#f7f8fa;--acc:#1f5fa8;--ok:#1d7a46;--warn:#a86a00;--bad:#b3261e}
*{box-sizing:border-box}body{margin:0;font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
main{max-width:1080px;margin:0 auto;padding:40px 28px 80px}
h1{font-size:30px;margin:0 0 6px}h2{font-size:20px;margin:44px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--line)}
h3{font-size:15px;margin:22px 0 8px}p{margin:6px 0 10px;max-width:78ch}.muted{color:var(--muted)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:22px 0}
.kpi{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 16px}.kpi b{display:block;font-size:24px}.kpi span{color:var(--muted);font-size:13px}
.flow{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:16px 0}
.flow div{background:#fff;border:1px solid var(--line);border-radius:8px;padding:8px 12px;font-size:13px}.flow div b{display:block;font-size:12px;color:var(--acc);letter-spacing:.04em}
.flow i{color:var(--muted);font-style:normal}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:14px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}th{background:#f0f2f5;font-weight:600;font-size:13px}
tr:last-child td{border-bottom:0}td.num{text-align:right;font-variant-numeric:tabular-nums}
.bar{display:inline-block;height:8px;border-radius:4px;background:var(--acc);vertical-align:middle;margin-right:6px}
.tag{display:inline-block;font-size:12px;padding:1px 8px;border-radius:999px;background:#eef2f8}
.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}
pre{background:#11151c;color:#e6e9ef;padding:14px 16px;border-radius:10px;overflow:auto;font-size:12.5px;line-height:1.5}
details{margin:8px 0}summary{cursor:pointer;color:var(--acc)}
.grid2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px}@media(max-width:800px){.grid2{grid-template-columns:1fr}}
footer{margin-top:48px;color:var(--muted);font-size:13px}
"""


def _table(cols, rows, num_cols=()):
    head = "".join(f"<th>{escape(c)}</th>" for c in cols)
    body = ""
    for r in rows:
        body += "<tr>" + "".join(
            f"<td class='num'>{c}</td>" if i in num_cols else f"<td>{c}</td>"
            for i, c in enumerate(r)) + "</tr>"
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _bar(v: float, width=80):
    return f"<span class='bar' style='width:{max(2, v * width):.0f}px'></span>{v:.2f}"


def write_report(s: dict, out: Path) -> None:
    A, B = s["dicts"][0], s["dicts"][1]
    ms, gold = s["matches"], s["gold"]
    best = next(e for e in s["evaluation"] if e["config"] == s["best"].name)
    by_id = {e.id: e for e in A.entries + B.entries}
    cmap = {c["id"]: c["label"] for c in s["concepts"]}
    n_entries = len(A.entries) + len(B.entries)
    n_linked = sum(1 for e in A.entries + B.entries if e.concept)
    x = []
    x.append(f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>LexLink-NDS – Pipeline-Bericht</title>
<style>{CSS}</style></head><body><main>
<p class="muted">Demo-Projekt · Computerlinguistik × digitale Lexikographie · <b>{escape(s.get('label', ''))}</b></p>
<h1>LexLink-NDS</h1>
<p>Automatische Erschließung, Normalisierung und Vernetzung zweier (synthetischer) niederdeutscher
Dialektwörterbücher – von TEI-XML über Subword-Vektoren und Entity Linking bis zum validierten
Knowledge Graph nach OntoLex-Lemon.</p>
<div class="flow">
 <div><b>EXTRACT</b>TEI-XML · XSD</div><i>→</i>
 <div><b>NORMALIZE</b>Regelwerk</div><i>→</i>
 <div><b>EMBED</b>Subword &amp; Glossen</div><i>→</i>
 <div><b>LINK</b>Entity Linking</div><i>→</i>
 <div><b>MATCH</b>semantisches Matching</div><i>→</i>
 <div><b>LOAD</b>TEI + RDF/OWL</div><i>→</i>
 <div><b>VALIDATE</b>XSD · SHACL</div><i>→</i>
 <div><b>QUERY</b>SPARQL</div>
</div>
<div class="kpis">
 <div class="kpi"><b>{n_entries}</b><span>Einträge aus 2 TEI-Wörterbüchern</span></div>
 <div class="kpi"><b>{len(ms)}</b><span>dialektale Entsprechungen</span></div>
 <div class="kpi"><b>{best['f1']:.2f}</b><span>F1 gegen Goldstandard</span></div>
 <div class="kpi"><b>{n_linked}/{n_entries}</b><span>Einträge mit Konzept verknüpft</span></div>
 <div class="kpi"><b>{s['triples']}</b><span>RDF-Tripel im Knowledge Graph</span></div>
 <div class="kpi"><b class="{'ok' if s['shacl']['conforms'] else 'bad'}">{'konform' if s['shacl']['conforms'] else 'Fehler'}</b><span>SHACL · {s['shacl']['warnings']} Warnung(en)</span></div>
</div>""")

    # Evaluation
    gold_a = {a for a, _ in gold}
    gold_b = {b for _, b in gold}
    n_open_a = sum(1 for e in A.entries if e.id not in gold_a)
    n_open_b = sum(1 for e in B.entries if e.id not in gold_b)
    rows = [[escape(e["config"]), _bar(e["precision"]), _bar(e["recall"]), _bar(e["f1"]),
             e["tp"], e["fp"], e["fn"]] for e in s["evaluation"]]
    x.append("<h2>1 · Evaluation der Matching-Verfahren</h2>"
             f"<p>Verglichen werden drei Konfigurationen gegen einen manuell erstellten Goldstandard "
             f"({len(gold)} Paare; ohne Gegenstück: {n_open_a} Einträge in {escape(A.title)}, "
             f"{n_open_b} in {escape(B.title)}). "
             "Die Zuordnung ist global 1:1 (Ungarische Methode); die Wortart ist harte Bedingung.</p>"
             + _table(["Verfahren", "Precision", "Recall", "F1", "TP", "FP", "FN"], rows, (4, 5, 6))
             + "<p class='muted'>Reine Formähnlichkeit übersieht Heteronyme (verschiedene Wörter für denselben Begriff), "
               "reine Bedeutungsähnlichkeit scheitert an unterschiedlich formulierten Glossen. "
               "Die Kombination gleicht beide Schwächen teilweise aus.</p>")

    # Matches
    rows = []
    for m in sorted(ms, key=lambda m: -m.score):
        ok = (m.source.id, m.target.id) in gold
        rows.append([f"<b>{escape(m.source.lemma)}</b>", f"<b>{escape(m.target.lemma)}</b>",
                     escape(cmap.get(m.source.concept, "–")), _bar(m.form_sim, 60), _bar(m.gloss_sim, 60),
                     _bar(m.score, 60), "<span class='ok'>✔</span>" if ok else "<span class='bad'>✘</span>"])
    x.append("<h2>2 · Gefundene Entsprechungen</h2>"
             f"<p>{escape(A.title)} ↔ {escape(B.title)}</p>"
             + _table(["Nordniederdt.", "Westfälisch", "Begriff", "Form", "Bedeutung", "Gesamt", "Gold"], rows))
    matched_a = {m.source.id for m in ms}
    matched_b = {m.target.id for m in ms}
    open_ = [e for e in A.entries if e.id not in matched_a] + [e for e in B.entries if e.id not in matched_b]
    x.append("<h3>Ohne Entsprechung (korrekt offen gelassen?)</h3>" + _table(
        ["Eintrag", "Wörterbuch", "Definition"],
        [[escape(e.lemma), e.dictionary, escape(e.definition)] for e in open_]))

    # Normalisierung
    rows = []
    # Beispiele: die Einträge mit den meisten angewandten Regeln
    examples = sorted(by_id, key=lambda i: -len(s["norm_trace"][i]))[:6]
    for eid in examples:
        e = by_id[eid]
        steps = "<br>".join(f"{escape(d)}: <code>{escape(a)}</code> → <code>{escape(b)}</code>"
                            for d, a, b in s["norm_trace"][eid])
        rows.append([f"<b>{escape(e.lemma)}</b>", f"<code>{escape(e.normalized)}</code>", steps])
    x.append("<h2>3 · Orthographische Normalisierung</h2>"
             "<p>Ein transparentes, erweiterbares Regelwerk bildet unterschiedliche Verschriftungen auf einen "
             "gemeinsamen Schlüssel ab. Jede Regelanwendung wird protokolliert und ist damit für "
             "Dialektolog*innen nachprüfbar.</p>"
             + _table(["Lemma", "normalisiert", "angewandte Regeln"], rows))

    # Entity Linking
    rows = [[escape(e.lemma), e.dictionary, escape(e.definition),
             escape(cmap[e.concept]) + f" <span class='tag'>{e.concept}</span>" if e.concept
             else "<span class='warn'>NIL</span>", f"{e.concept_score:.2f}"]
            for e in A.entries + B.entries]
    x.append("<h2>4 · Entity Linking auf die Begriffsliste</h2>"
             "<p>Die standarddeutschen Bedeutungsangaben werden über Glossen-Vektoren (Zeichen-n-Gramme, TF-IDF) mit einem Konzeptinventar "
             "verknüpft (in der Praxis z. B. GND, Wikidata oder ein onomasiologisches Schema). Unter dem "
             "Schwellwert bleibt der Eintrag unverknüpft (NIL).</p>"
             f"<details><summary>Alle {len(rows)} Verknüpfungen anzeigen</summary>"
             + _table(["Lemma", "Wb.", "Definition", "Konzept", "Score"], rows, (4,)) + "</details>")

    # Validierung
    xs = "".join(f"<li>{escape(n)}: <span class='{'ok' if ok else 'bad'}'>{'gültig' if ok else 'ungültig'}</span></li>"
                 for n, (ok, _) in s["xsd"].items())
    sh = s["shacl"]
    shrows = [[f"<span class='{'warn' if r['severity'] == 'Warning' else 'bad'}'>{r['severity']}</span>",
               escape(r["focus"]), escape(r["message"])] for r in sh["results"]]
    x.append("<h2>5 · Qualitätssicherung</h2><div class='grid2'><div>"
             "<h3>XSD (angereichertes TEI)</h3><ul>" + xs + "</ul></div><div>"
             f"<h3>SHACL (Knowledge Graph)</h3><p>Konform: <b class='{'ok' if sh['conforms'] else 'bad'}'>"
             f"{'ja' if sh['conforms'] else 'nein'}</b> · Verstöße: {sh['violations']} · Warnungen: {sh['warnings']}</p>"
             "<p class='muted'>Geprüft u. a.: genau eine Grundform, Wortart aus kontrolliertem Inventar, "
             "Genus nur bei Substantiven, Definition @de, Konfidenz ∈ [0,1], Entsprechungen nur zwischen "
             "verschiedenen Wörterbüchern (SHACL-SPARQL).</p></div></div>"
             + (_table(["Schwere", "Fokusknoten", "Meldung"], shrows) if shrows else ""))

    # SPARQL
    x.append("<h2>6 · SPARQL-Auswertungen auf dem Knowledge Graph</h2>")
    for name, q in s["queries"].items():
        rows = [[escape(v if len(v) < 90 else v[:87] + "…") for v in r] for r in q["rows"][:30]]
        x.append(f"<h3>{escape(q['title'])} <span class='tag'>{escape(name)}</span></h3>"
                 f"<details><summary>Abfrage anzeigen</summary><pre>{escape(q['query'])}</pre></details>"
                 + (_table(q["cols"], rows) if rows else "<p class='muted'>keine Treffer</p>"))

    # Beispiele
    out_dir = out.parent
    # Beispiel: die Entsprechung mit der geringsten Formähnlichkeit (Heteronym)
    ex = min(ms, key=lambda m: m.form_sim) if ms else None
    if ex is None:
        x.append("</main></body></html>")
        out.write_text("\n".join(x), encoding="utf-8")
        return
    a, b = ex.source, ex.target
    tei_ex = _extract_entry(out_dir / f"{A.path.stem}_enriched.xml", a.id)
    ttl = (out_dir / "knowledge_graph.ttl").read_text(encoding="utf-8")
    ttl_ex = _ttl_block(ttl, [f"entry:{a.id} ", f"form:{a.id} ", f"sense:{a.sense_id} ",
                              f"relation:{a.id}--{b.id} "])
    x.append(f"<h2>7 · Ausgabeformate (Beispiel <i>{escape(a.lemma)}</i>)</h2><div class='grid2'>"
             f"<div><h3>Angereichertes TEI</h3><pre>{escape(tei_ex)}</pre></div>"
             f"<div><h3>RDF / OntoLex-Lemon (Turtle)</h3><pre>{escape(ttl_ex)}</pre></div></div>")

    x.append(f"<footer>Erzeugt von <code>run_pipeline.py</code> in {s['runtime']:.1f} s · "
             "Daten sind synthetisch und dienen nur der Demonstration.</footer></main></body></html>")
    out.write_text("\n".join(x), encoding="utf-8")


def _extract_entry(path: Path, eid: str) -> str:
    txt = path.read_text(encoding="utf-8")
    start = txt.find(f'<entry xml:id="{eid}"')
    end = txt.find("</entry>", start) + len("</entry>")
    return txt[start:end]


def _ttl_block(ttl: str, subjects: list[str]) -> str:
    blocks = ttl.split("\n\n")
    return "\n\n".join(b.strip() for b in blocks if any(b.strip().startswith(s) for s in subjects))
