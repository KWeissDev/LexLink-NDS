# LexLink-NDS

**Zwei Dialektwörterbücher automatisch miteinander verknüpfen: von XML über
Ähnlichkeitsvektoren und Matching zu einem geprüften Knowledge Graph**

Ein kleines, vollständig lauffähiges Demo-Projekt mit zwei erfundenen
plattdeutschen Beispielwörterbüchern. Es bildet die Arbeitsschritte ab, die in den
Projekten *ADL* und *LIND* anfallen.

> **Zu meiner Perspektive:** Ich bin Informatiker, kein Sprachwissenschaftler.
> Der Schwerpunkt dieses Projekts liegt auf Datenverarbeitung, Matching,
> Linked Data und Qualitätssicherung. Die sprachlichen Regeln sind bewusst
> einfach gehalten. In einem echten Projekt würde ich sie mit Fachleuten aus der
> Dialektforschung abstimmen.

## Worum geht es?

Es gibt zwei Wörterbücher für zwei plattdeutsche Dialekte, eines für
Norddeutschland und eines für Westfalen. Beide beschreiben oft dieselben Wörter,
schreiben sie aber unterschiedlich:

| Norddeutsch | Westfälisch | Bedeutung |
|---|---|---|
| *Huus* | *Hius* | Haus |
| *Peerd* | *Piärd* | Pferd |
| *Foot* | *Faut* | Fuß |
| *Deern* | *Wicht* | Mädchen (ganz anderes Wort!) |

**Die Aufgabe:** Das Programm soll automatisch herausfinden, welcher Eintrag im
einen Wörterbuch zu welchem Eintrag im anderen gehört. Einträge ohne Gegenstück
sollen unverknüpft bleiben.

Aus Informatik-Sicht ist das ein klassisches **Record-Linkage-Problem**
(Dubletten über zwei Datenbestände finden), so wie man es auch vom Abgleich von
Kundendaten kennt. Jeder Eintrag hat zwei nützliche Merkmale:

1. **die Schreibweise** (*Huus*, *Hius*): ähnlich, aber nicht gleich
2. **die Bedeutungsangabe** auf Hochdeutsch (z. B. „Wohnhaus“): hilft, wenn die Wörter ganz verschieden sind (*Deern* / *Wicht*)

## So funktioniert es

```
 XML einlesen ──► Schreibweisen vereinheitlichen ──► Vektoren ──► Begriffsliste ──► Paare finden
                                                                                       │
 Abfragen ◄── Regeln prüfen ◄── als Knowledge Graph speichern ◄── XML ergänzen ◄───────┘
```

1. **Einlesen** ([`tei_io.py`](lexlink/tei_io.py)): Die Wörterbücher liegen als XML im
   Format TEI vor (Standard für Texte in den Geisteswissenschaften). Ein XML-Schema
   (XSD) prüft vorher, ob die Dateien die erwartete Struktur haben.
2. **Schreibweisen vereinheitlichen** ([`normalize.py`](lexlink/normalize.py)): Eine
   Liste einfacher Ersetzungsregeln (reguläre Ausdrücke) bringt Schreibweisen auf eine
   gemeinsame Form. Beispiel: „Doppelbuchstaben vereinfachen“ und „*iu* → *u*“ machen aus
   *Huus* und *Hius* beide `hus`. Jede angewandte Regel wird protokolliert, damit man
   nachvollziehen kann, was passiert ist.
3. **Vektoren berechnen** ([`embeddings.py`](lexlink/embeddings.py)): Jedes Wort wird in
   Buchstabengruppen zerlegt (`hus` → `h`, `hu`, `hus`, `us` …) und mit TF-IDF als Vektor
   dargestellt. Ähnliche Wörter haben ähnliche Vektoren, gemessen über die
   Kosinus-Ähnlichkeit. Dasselbe geschieht mit den Bedeutungsangaben. Es wird kein
   vortrainiertes KI-Modell gebraucht. Über dieselbe Schnittstelle ließe sich aber
   eines einsetzen (z. B. fastText oder Sentence-Transformers).
4. **Begriffsliste zuordnen** ([`linking.py`](lexlink/linking.py), `link_concepts`): Jeder
   Eintrag wird über seine Bedeutungsangabe einem Begriff aus einer festen Liste
   zugeordnet ([`concepts.json`](data/concepts.json), z. B. C001 = „Haus“). Das nennt man
   *Entity Linking*. Ist die beste Ähnlichkeit zu gering, bleibt der Eintrag ohne Begriff
   (lieber keine Zuordnung als eine falsche).
5. **Paare finden** ([`linking.py`](lexlink/linking.py), `match`): Für jedes mögliche Paar
   aus beiden Wörterbüchern wird ein Gesamtwert berechnet:

   ```
   score = 1 − (1 − 0,95·Form) · (1 − 0,95·Bedeutung) · (1 − 0,5·gleicherBegriff)
   ```

   Diese Formel (*Noisy-OR*) hat eine nützliche Eigenschaft: Ein einzelnes starkes
   Indiz reicht für einen hohen Wert, und ein schwaches Indiz zieht ihn nicht herunter.
   Bei einem Durchschnitt wäre das anders. Paare mit unterschiedlicher Wortart
   (Substantiv/Verb) sind ausgeschlossen. Danach sucht die **Ungarische Methode**
   (ein Standardalgorithmus für Zuordnungsprobleme) die beste 1:1-Zuordnung insgesamt.
   Paare unter dem Schwellwert 0,6 werden verworfen.
6. **XML ergänzen**: Die Ergebnisse (vereinheitlichte Schreibweise, Begriff, Verweis auf
   den Partner-Eintrag) werden in die XML-Dateien zurückgeschrieben.
7. **Knowledge Graph** ([`rdf_export.py`](lexlink/rdf_export.py)): Alle Daten werden als
   RDF gespeichert, also als Graph aus Tripeln (Subjekt – Prädikat – Objekt). Dafür nutze
   ich das verbreitete Vokabular *OntoLex-Lemon* für Wörterbuchdaten.
8. **Prüfen und Abfragen**: SHACL-Regeln ([`lexicon_shapes.ttl`](shapes/lexicon_shapes.ttl))
   prüfen den Graphen, z. B. „Jeder Eintrag braucht mindestens eine Bedeutung“. Mit SPARQL
   (der Abfragesprache für RDF, vergleichbar mit SQL) werden Auswertungen erstellt
   ([`queries/`](queries)).

## Bezug zur Stellenausschreibung

| Aufgabe laut Ausschreibung | Umsetzung im Projekt |
|---|---|
| Wörterbuchdaten in XML/TEI erschließen, normalisieren und annotieren | XML einlesen und ergänzt zurückschreiben ([`tei_io.py`](lexlink/tei_io.py)), regelbasierte Vereinheitlichung der Schreibweisen mit Protokoll ([`normalize.py`](lexlink/normalize.py)) |
| Semantisches Matching, Embeddings, Entity Linking | Vektoren aus Buchstabengruppen ([`embeddings.py`](lexlink/embeddings.py)), Zuordnung zu einer Begriffsliste und 1:1-Matching mit der Ungarischen Methode ([`linking.py`](lexlink/linking.py)) |
| Knowledge Graphs und Linked Data mit RDF, OWL, SPARQL | RDF-Export nach OntoLex-Lemon ([`rdf_export.py`](lexlink/rdf_export.py)), kleine OWL-Erweiterung ([`lexlink.ttl`](ontology/lexlink.ttl)), vier SPARQL-Abfragen ([`queries/`](queries)) |
| Datenpipelines und Qualitätssicherung (XSD, ETL, SHACL) | ETL-Pipeline ([`run_pipeline.py`](run_pipeline.py)), XSD-Prüfung der Ein- und Ausgabe ([`tei_lex_subset.xsd`](schema/tei_lex_subset.xsd)), SHACL-Regeln inkl. Warnstufe für unsichere Verknüpfungen |
| Java und Python | Pipeline in Python, Validator in Java ([`TeiValidator.java`](java/src/de/lexlink/TeiValidator.java)) |
| Ergebnisse evaluieren und publizieren | Vergleich mit einer von Hand erstellten Lösung (Precision, Recall, F1), automatisch erzeugter HTML-Bericht |

## Schnellstart

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run_pipeline.py              # Entwicklungsdaten -> output/
.venv/bin/python run_pipeline.py --test       # getrennte Testdaten -> output/test/
.venv/bin/python -m unittest discover -s tests -v
open output/report.html
```

Java-Validator (JDK 8 oder neuer):

```bash
javac -encoding UTF-8 -d java/build java/src/de/lexlink/TeiValidator.java
java -cp java/build de.lexlink.TeiValidator schema/tei_lex_subset.xsd output/*.xml
```

Beispielausgabe:

```
wb_nordnds_enriched.xml       27 Einträge | XSD: gültig | Dubletten: 0
wb_westf_enriched.xml         27 Einträge | XSD: gültig | Dubletten: 0
50 Querverweise geprüft, 0 Fehler insgesamt.
```

Der Validator meldet Verstöße gegen das XML-Schema, doppelte Einträge (gleiche
Schreibung und Wortart) und Verweise auf Einträge, die es nicht gibt. In diesem Fall
endet er mit Exit-Code 1 und eignet sich so für automatische Prüfungen in einer CI.

## Ergebnisse

Gemessen wird gegen eine von Hand erstellte Liste der richtigen Paare (Goldstandard):

* **Precision:** Wie viele der gefundenen Paare sind richtig?
* **Recall:** Wie viele der richtigen Paare wurden gefunden?
* **F1:** Mittelwert aus beiden (harmonisches Mittel)

### Entwicklungsdaten (25 richtige Paare)

| Verfahren | Precision | Recall | F1 |
|---|---|---|---|
| nur Schreibweise | 1,00 | 0,80 | 0,89 |
| nur Bedeutungsangabe | 1,00 | 0,68 | 0,81 |
| **kombiniert** | **1,00** | **1,00** | **1,00** |

* **Nur die Schreibweise** versagt, wenn die Wörter ganz verschieden sind: *Deern* / *Wicht* („Mädchen“), *snacken* / *küern* („sprechen“).
* **Nur die Bedeutungsangabe** versagt, wenn sie unterschiedlich formuliert ist: „Fuß“ gegenüber „unterer Teil des Beines“.
* **Die Kombination** gleicht beide Schwächen aus. Einträge ohne Gegenstück (*Hingst*, *Eekhoorn*, *Pogge*, *Kiepe*) bleiben korrekt unverknüpft.
* Der Knowledge Graph (rund 1.200 Tripel) erfüllt alle SHACL-Regeln, das ergänzte XML ist gültig.

### Getrennter Testdatensatz (11 richtige Paare)

Formel, Gewichte und Schwellwerte habe ich an den Entwicklungsdaten ausgewählt. Ein
Ergebnis von 1,00 dort sagt deshalb wenig aus. Zur fairen Messung gibt es einen
**getrennten Testdatensatz** (`data/test/`) mit neuen Einträgen, auf dem das Verfahren
**unverändert** läuft. Er enthält auch absichtliche Fallen, zum Beispiel
norddeutsch *Bruut* („Braut“), das fast so aussieht wie westfälisch *Braut* („Brot“).

| Verfahren | Precision | Recall | F1 |
|---|---|---|---|
| nur Schreibweise | 1,00 | 0,45 | 0,62 |
| nur Bedeutungsangabe | 1,00 | 0,55 | 0,71 |
| **kombiniert** | **1,00** | **0,73** | **0,84** |

Die Kombination bleibt besser als jedes Merkmal allein. Es gibt keine falschen Treffer,
auch die Fallen werden nicht verknüpft. Drei von elf Paaren werden aber nicht gefunden:

| Verpasstes Paar | Warum? | Mögliche Abhilfe |
|---|---|---|
| *arbeiden* / *arbaiten* („arbeiten“ / „schaffen“) | Für *ai* und den Wechsel *d/t* gibt es keine Regel. Die Bedeutungsangaben sind Synonyme ohne gemeinsame Buchstaben. | Zwei zusätzliche Regeln. Ein KI-Modell, das Synonyme erkennt. |
| *Tiet* / *Tied* („Zeit“ / „Zeitpunkt“) | *d* und *t* am Wortende klingen gleich, werden aber nicht gleich behandelt. | Regel „*d* am Wortende → *t*“. |
| *Tüffel* / *Ärpel* („Kartoffel“ / „Erdapfel“) | Völlig verschiedene Wörter mit synonymer Bedeutungsangabe. | KI-Modell oder Synonymwörterbuch. |

Die Abhilfen habe ich bewusst **nicht** eingebaut. Sonst hätte ich das Verfahren an die
Testdaten angepasst, und für eine faire Messung bräuchte es neue Testdaten.

## Ausgaben (`output/`)

* `wb_*_enriched.xml`: XML mit vereinheitlichter Schreibweise, Begriff und Verweisen auf den Partner-Eintrag
* `knowledge_graph.ttl`: der Knowledge Graph (RDF)
* `report.html`: Bericht mit Ergebnissen, Protokoll der Regeln, Zuordnungen, Prüfergebnissen und Abfragen

## Grenzen und nächste Schritte

Das Projekt ist bewusst klein. Die Daten sind **erfunden**, nur an echte plattdeutsche
Schreibweisen angelehnt und **nicht zitierfähig**. Auch der Testwert (F1 0,84) beruht
auf nur 11 Paaren. Belastbar wird die Messung erst mit echten Wörterbuchauszügen, die
Fachleute verknüpft haben.

Für echte Daten wären die nächsten Schritte:

1. **Bessere Vektoren:** ein vortrainiertes Sprachmodell für die Bedeutungsangaben einsetzen, damit auch Synonyme erkannt werden. Eine Funktion dafür ist vorbereitet (`try_transformer_embedder`), aber noch nicht eingebunden.
2. **Mehr Regeln:** die Regeln zusammen mit der Dialektforschung ausbauen. Die Abfrage `03_heteronyme.rq` zeigt Paare mit sehr unterschiedlicher Schreibweise und damit, wo Regeln fehlen könnten.
3. **Externe Begriffsdatenbanken:** statt der eigenen Liste auf Wikidata oder die GND (Normdatei der Deutschen Nationalbibliothek) verlinken.
4. **Infrastruktur:** eine Graph-Datenbank (z. B. Apache Jena Fuseki) aufsetzen und die Prüfungen in die CI einbinden.
5. **Manuelle Prüfung:** unsichere Verknüpfungen in einer Oberfläche anzeigen, damit Fachleute sie bestätigen oder ablehnen können.

## Glossar

| Begriff | Bedeutung |
|---|---|
| **Lemma** | Das Stichwort eines Wörterbucheintrags (z. B. *Huus*) |
| **Glosse / Bedeutungsangabe** | Die hochdeutsche Erklärung zum Stichwort (z. B. „Wohnhaus“) |
| **Normalisierung** | Unterschiedliche Schreibweisen auf eine gemeinsame Form bringen |
| **Heteronym** | Ganz verschiedene Wörter für dieselbe Sache (*Deern* / *Wicht*) |
| **Onomasiologie** | Fragestellung „Welche Wörter gibt es für Begriff X?“ (Abfrage `02_onomasiologie.rq`) |
| **TEI** | XML-Standard für Texte und Wörterbücher in den Geisteswissenschaften |
| **Entity Linking** | Einen Eintrag einem Objekt aus einer Referenzliste zuordnen. Gibt es keinen passenden Treffer, spricht man von „NIL“. |
| **RDF / Tripel** | Daten als Graph: jede Aussage ist ein Tripel aus Subjekt, Prädikat und Objekt |
| **OntoLex-Lemon** | Standardvokabular, um Wörterbuchdaten in RDF zu beschreiben |
| **OWL** | Sprache, um Klassen und Beziehungen in RDF formal zu definieren |
| **SHACL** | Regeln, die prüfen, ob ein RDF-Graph bestimmte Bedingungen erfüllt (ähnlich wie XSD für XML) |
| **SPARQL** | Abfragesprache für RDF, vergleichbar mit SQL |
