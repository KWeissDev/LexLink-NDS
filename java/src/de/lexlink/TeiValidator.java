package de.lexlink;

import java.io.File;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilder;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.transform.stream.StreamSource;
import javax.xml.validation.Schema;
import javax.xml.validation.SchemaFactory;
import javax.xml.validation.Validator;

import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.xml.sax.ErrorHandler;
import org.xml.sax.SAXParseException;

/**
 * Validiert TEI-Wörterbuchdateien gegen das XSD und prüft zusätzlich
 * projektspezifische Regeln, die XSD allein nicht ausdrücken kann:
 * <ul>
 *   <li>doppelte Lemmata innerhalb einer Datei (gleiche Schreibung + Wortart)</li>
 *   <li>Querverweise (&lt;xr&gt;) auf Einträge, die in der Zieldatei nicht existieren</li>
 * </ul>
 * Nur Java-Standardbibliothek (JAXP), keine externen Abhängigkeiten.
 *
 * Aufruf: java -cp java/build de.lexlink.TeiValidator schema/tei_lex_subset.xsd datei1.xml [datei2.xml ...]
 */
public final class TeiValidator {

    private static final String TEI_NS = "http://www.tei-c.org/ns/1.0";
    private static final String XML_NS = XMLConstants.XML_NS_URI;

    private TeiValidator() { }

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("Aufruf: TeiValidator <schema.xsd> <datei.xml> [...]");
            System.exit(2);
        }
        Schema schema = SchemaFactory.newInstance(XMLConstants.W3C_XML_SCHEMA_NS_URI)
                .newSchema(new File(args[0]));

        Map<String, Set<String>> idsByFile = new HashMap<>();
        Map<String, Document> docs = new HashMap<>();
        DocumentBuilderFactory dbf = DocumentBuilderFactory.newInstance();
        dbf.setNamespaceAware(true);
        dbf.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        DocumentBuilder db = dbf.newDocumentBuilder();

        int errors = 0;
        for (int i = 1; i < args.length; i++) {
            File f = new File(args[i]);
            List<String> xsdErrors = validateXsd(schema, f);
            Document doc = db.parse(f);
            docs.put(f.getName(), doc);
            Set<String> ids = new HashSet<>();
            NodeList entries = doc.getElementsByTagNameNS(TEI_NS, "entry");
            for (int k = 0; k < entries.getLength(); k++) {
                ids.add(((Element) entries.item(k)).getAttributeNS(XML_NS, "id"));
            }
            idsByFile.put(f.getName(), ids);

            List<String> dupes = findDuplicateLemmas(entries);
            System.out.printf("%-28s %3d Einträge | XSD: %s | Dubletten: %d%n",
                    f.getName(), entries.getLength(), xsdErrors.isEmpty() ? "gültig" : "FEHLER",
                    dupes.size());
            for (String e : xsdErrors) System.out.println("   XSD  " + e);
            for (String d : dupes) System.out.println("   DUP  " + d);
            errors += xsdErrors.size() + dupes.size();
        }

        // Querverweise dateiübergreifend auflösen
        int refs = 0;
        for (Map.Entry<String, Document> e : docs.entrySet()) {
            NodeList xrs = e.getValue().getElementsByTagNameNS(TEI_NS, "xr");
            for (int k = 0; k < xrs.getLength(); k++) {
                NodeList rs = ((Element) xrs.item(k)).getElementsByTagNameNS(TEI_NS, "ref");
                for (int r = 0; r < rs.getLength(); r++) {
                    String target = ((Element) rs.item(r)).getAttribute("target");
                    String[] parts = target.split("#", 2);
                    Set<String> ids = idsByFile.get(parts[0]);
                    refs++;
                    if (ids != null && parts.length == 2 && !ids.contains(parts[1])) {
                        System.out.println("   REF  " + e.getKey() + ": Ziel fehlt -> " + target);
                        errors++;
                    }
                }
            }
        }
        System.out.printf("%d Querverweise geprüft, %d Fehler insgesamt.%n", refs, errors);
        System.exit(errors == 0 ? 0 : 1);
    }

    static List<String> validateXsd(Schema schema, File f) throws Exception {
        final List<String> errs = new ArrayList<>();
        Validator v = schema.newValidator();
        v.setErrorHandler(new ErrorHandler() {
            @Override public void warning(SAXParseException e) { }
            @Override public void error(SAXParseException e) { errs.add("Zeile " + e.getLineNumber() + ": " + e.getMessage()); }
            @Override public void fatalError(SAXParseException e) { errs.add("Zeile " + e.getLineNumber() + ": " + e.getMessage()); }
        });
        v.validate(new StreamSource(f));
        return errs;
    }

    static List<String> findDuplicateLemmas(NodeList entries) {
        Map<String, String> seen = new HashMap<>();
        List<String> dupes = new ArrayList<>();
        for (int k = 0; k < entries.getLength(); k++) {
            Element entry = (Element) entries.item(k);
            String lemma = "";
            NodeList forms = entry.getElementsByTagNameNS(TEI_NS, "form");
            for (int j = 0; j < forms.getLength(); j++) {
                Element form = (Element) forms.item(j);
                if ("lemma".equals(form.getAttribute("type"))) lemma = form.getTextContent().trim();
            }
            NodeList pos = entry.getElementsByTagNameNS(TEI_NS, "pos");
            String key = lemma + "|" + (pos.getLength() > 0 ? ((Element) pos.item(0)).getAttribute("norm") : "");
            String id = entry.getAttributeNS(XML_NS, "id");
            if (seen.containsKey(key)) dupes.add(id + " doppelt zu " + seen.get(key) + " (" + key + ")");
            else seen.put(key, id);
        }
        return dupes;
    }
}
