"""Fetch abstracts (PubMed -> Crossref), pre-flag records and build screening lots.

Usage:
    python scripts/fetch_abstracts.py busca/2026-11-06

Reads  <dir>/registros.csv; writes <dir>/abstracts.jsonl and <dir>/triagem/lote_NN.md (+ _decisoes.csv).
Raw HTTP responses are cached in <dir>/_cache/ so reruns are offline. No e-mail / API key is used.
"""
import csv, hashlib, html, json, re, sys, time
import xml.etree.ElementTree as ET
from pathlib import Path

UA = {"User-Agent": "systematic-review-env/0.1 (academic script)"}
EU = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
CR = "https://api.crossref.org/works/"
SLEEP = 0.4
BATCH = 200
LOT_SIZE = 100
ABS_MAX = 1800
TIPO_TOKENS = ("review", "meta-analysis", "editorial", "comment", "letter", "erratum", "conference")


# ---------- pure helpers ----------
def strip_jats(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def flag_tipo(pubtypes, tipo):
    txt = (" ; ".join(pubtypes or []) + " ; " + (tipo or "")).lower()
    return "E4?" if any(t in txt for t in TIPO_TOKENS) else ""


def flag_animal(mesh):
    m = set(mesh or [])
    return "E1?" if "Animals" in m and "Humans" not in m else ""


def flag_sem_resumo(abstract):
    return "" if (abstract or "").strip() else "sem_resumo"


def parse_pubmed_xml(xml_text):
    """-> {pmid: {abstract, pubtypes, mesh}}"""
    out = {}
    root = ET.fromstring(xml_text)
    for art in root.findall("PubmedArticle"):
        pmid = art.findtext("MedlineCitation/PMID")
        parts = []
        for at in art.findall("MedlineCitation/Article/Abstract/AbstractText"):
            txt = re.sub(r"\s+", " ", "".join(at.itertext())).strip()
            lab = at.get("Label")
            parts.append(f"{lab}: {txt}" if lab and txt else txt)
        out[pmid] = {
            "abstract": " ".join(p for p in parts if p),
            "pubtypes": [e.text for e in art.findall("MedlineCitation/Article/PublicationTypeList/PublicationType") if e.text],
            "mesh": [e.text for e in art.findall("MedlineCitation/MeshHeadingList/MeshHeading/DescriptorName") if e.text],
        }
    return out


def split_lots(ids, size=LOT_SIZE):
    return [list(ids[i:i + size]) for i in range(0, len(ids), size)]


def format_record(rec):
    flags = " ".join(rec.get("flags") or [])
    head = f"### {rec['id']} | {rec.get('ano','')} | {rec.get('revista','')} | {'; '.join(rec.get('pubtypes') or [])} | {flags}"
    ab = rec.get("abstract") or ""
    if len(ab) > ABS_MAX:
        ab = ab[:ABS_MAX] + "…"
    return "\n".join([head, f"**{rec.get('titulo','')}**", f"DOI: {rec.get('doi','')}", ab or "(sem resumo)", ""])


# ---------- network (cached) ----------
def _cached_get(cache, key, url, params=None, as_json=False):
    import requests
    f = cache / (hashlib.sha1(key.encode()).hexdigest() + (".json" if as_json else ".xml"))
    if f.exists():
        return f.read_text(encoding="utf-8")
    time.sleep(SLEEP)
    r = requests.get(url, params=params, headers=UA, timeout=60)
    if r.status_code == 404:
        txt = ""
    else:
        r.raise_for_status()
        txt = r.text
    f.write_text(txt, encoding="utf-8")
    return txt


def esearch_doi(cache, doi):
    t = _cached_get(cache, "esearch:" + doi, EU + "esearch.fcgi",
                    {"db": "pubmed", "term": f"{doi}[doi]", "retmode": "json"}, as_json=True)
    try:
        ids = json.loads(t)["esearchresult"]["idlist"]
    except Exception:
        ids = []
    return ids[0] if len(ids) == 1 else None


def efetch(cache, pmids):
    import requests
    ids = ",".join(pmids)
    f = cache / ("efetch_" + hashlib.sha1(ids.encode()).hexdigest() + ".xml")
    if not f.exists():
        time.sleep(SLEEP)
        r = requests.post(EU + "efetch.fcgi", data={"db": "pubmed", "id": ids, "rettype": "abstract", "retmode": "xml"},
                          headers=UA, timeout=120)
        r.raise_for_status()
        f.write_text(r.text, encoding="utf-8")
    return parse_pubmed_xml(f.read_text(encoding="utf-8"))


def crossref_abstract(cache, doi):
    t = _cached_get(cache, "cr:" + doi, CR + doi, as_json=True)
    try:
        return strip_jats(json.loads(t)["message"].get("abstract", ""))
    except Exception:
        return ""


# ---------- pipeline ----------
def main(d):
    d = Path(d)
    cache = d / "_cache"
    cache.mkdir(exist_ok=True)
    with open(d / "registros.csv", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    recs = []
    for i, r in enumerate(rows, 1):
        recs.append({"id": f"R{i:04d}", "doi": r["doi"], "pmid": r["pmid"].strip(), "titulo": r["titulo"],
                     "ano": r["ano"], "revista": r["revista"], "tipo": r["tipo"]})
    for r in recs:
        if not r["pmid"] and r["doi"]:
            r["pmid"] = esearch_doi(cache, r["doi"]) or ""
    pm = {}
    pmids = sorted({r["pmid"] for r in recs if r["pmid"]})
    for b in split_lots(pmids, BATCH):
        pm.update(efetch(cache, b))
    for r in recs:
        p = pm.get(r["pmid"]) if r["pmid"] else None
        r["pubtypes"] = p["pubtypes"] if p else []
        r["mesh"] = p["mesh"] if p else []
        r["abstract"], r["fonte_resumo"] = "", "nenhum"
        if p and p["abstract"]:
            r["abstract"], r["fonte_resumo"] = p["abstract"], "pubmed"
        elif r["doi"]:
            a = crossref_abstract(cache, r["doi"])
            if a:
                r["abstract"], r["fonte_resumo"] = a, "crossref"
        r["flags"] = [f for f in (flag_tipo(r["pubtypes"], r["tipo"]), flag_animal(r["mesh"]),
                                  flag_sem_resumo(r["abstract"])) if f]
    keys = ["id", "doi", "pmid", "titulo", "ano", "revista", "tipo", "pubtypes", "mesh", "abstract", "fonte_resumo", "flags"]
    with open(d / "abstracts.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        for r in recs:
            fh.write(json.dumps({k: r[k] for k in keys}, ensure_ascii=False) + "\n")
    tri = d / "triagem"
    tri.mkdir(exist_ok=True)
    byid = {r["id"]: r for r in recs}
    for n, lot in enumerate(split_lots([r["id"] for r in recs]), 1):
        (tri / f"lote_{n:02d}.md").write_text(
            f"# Lote {n:02d} ({lot[0]}–{lot[-1]}, {len(lot)} registros)\n\n" + "\n".join(format_record(byid[i]) for i in lot),
            encoding="utf-8", newline="\n")
        with open(tri / f"lote_{n:02d}_decisoes.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh, delimiter=";", lineterminator="\n")
            w.writerow(["id", "decisao", "motivo", "doenca", "omica", "matriz", "plataforma", "observacao"])
            for i in lot:
                w.writerow([i, "", "", "", "", "", "", ""])
    from collections import Counter
    print(len(recs), Counter(r["fonte_resumo"] for r in recs), Counter(f for r in recs for f in r["flags"]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "busca/2026-11-06")
