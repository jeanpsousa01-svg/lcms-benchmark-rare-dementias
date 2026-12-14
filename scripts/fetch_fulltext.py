"""Prepare capped full-text excerpts for data extraction (Task 5A).

Usage:
    python scripts/fetch_fulltext.py busca/2026-11-06

Reads  <dir>/texto_completo.csv, abstracts.jsonl and the PDF inventory.
Writes <dir>/fulltext/Rxxxx.txt (header + capped text) and <dir>/fulltext/indice.csv.
PMC JATS XML is fetched through E-utilities efetch (db=pmc), cached in <dir>/_cache/pmc/ (git-ignored),
>=0.35 s between calls, generic User-Agent, no e-mail / API key.
"""
import csv, json, re, sys, time
import urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

UA = {"User-Agent": "systematic-review-env/0.1 (academic script)"}
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
SLEEP = 0.35
CAP = 4500
DISC_WORDS = 600
INV = Path("Artigos Revisão Qualificação")

METHODS_RE = re.compile(r"method|material|experimental|patient|participant|sample|statistic|data analysis|machine learning", re.I)
RESULTS_RE = re.compile(r"result|finding", re.I)
DISC_RE = re.compile(r"discussion", re.I)
NON_RESULTS_RE = re.compile(r"^\s*(main|intro|background|supplement|reference|acknowledg|abbreviation|conclusion|funding|"
                            r"data availab|code availab|online content|additional|competing|author|ethic)", re.I)


# ---------- pure helpers ----------
def classify_section(title):
    t = (title or "").strip()
    if not t:
        return "outro"
    if RESULTS_RE.search(t):
        return "resultados"
    if METHODS_RE.search(t):
        return "metodos"
    if DISC_RE.search(t):
        return "discussao"
    return "outro"


def count_words(s):
    return len(s.split())


def first_words(paras, n):
    out, left = [], n
    for p in paras:
        w = p.split()
        if left <= 0:
            break
        out.append(" ".join(w[:left]))
        left -= len(w)
    return " ".join(out)


def _txt(el):
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


def _table_text(tw):
    parts = []
    lab, cap = _txt(tw.find("label")), _txt(tw.find("caption"))
    head = " ".join(x for x in (lab, cap) if x)
    if head:
        parts.append(head)
    for tr in tw.iter("tr"):
        cells = [_txt(c) for c in tr if c.tag in ("td", "th")]
        if any(cells):
            parts.append(" | ".join(cells))
    return "\n".join(parts)


def _paras(sec):
    """Paragraph texts of a section (recursive)."""
    out = []
    for ch in sec:
        if ch.tag == "p":
            t = _txt(ch)
            if t:
                out.append(t)
        elif ch.tag == "sec":
            out.extend(_paras(ch))
    return out


def jats_to_sections(xml_text):
    root = ET.fromstring(xml_text)
    art = root if root.tag == "article" else root.find("article")
    art = art if art is not None else root
    s = {"title": _txt(art.find(".//article-meta/title-group/article-title")),
         "abstract": _txt(art.find(".//article-meta/abstract")),
         "metodos": [], "resultados": [], "discussao": [], "tabelas": [], "has_body": False}
    body = art.find("body")
    if body is None or not _txt(body):
        return s
    s["has_body"] = True
    for sec in body:
        if sec.tag != "sec":
            continue
        cls = classify_section(_txt(sec.find("title")))
        if cls != "outro":
            s[cls].extend(_paras(sec))
    if not s["resultados"]:
        # Nature-style articles: results are topic-titled sections between intro and Discussion/Methods
        for sec in body:
            if sec.tag == "sec" and classify_section(_txt(sec.find("title"))) == "outro"                     and not NON_RESULTS_RE.search(_txt(sec.find("title")) or "Main")                     and sec.get("sec-type") not in ("supplementary-material", "intro"):
                s["resultados"].extend(_paras(sec))
    if not (s["metodos"] or s["resultados"] or s["discussao"]):
        # unsectioned body (short reports): use its paragraphs as generic text
        s["metodos"] = [x for x in (_txt(p) for p in body.findall("p")) if x]
    for tw in body.iter("table-wrap"):
        t = _table_text(tw)
        if t:
            s["tabelas"].append(t)
    return s


PDF_HEAD = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\.?\s+|[IVX]+\.\s+)?(abstract|introduction|background|"
    r"(?:materials?\s+and\s+methods?|methods?(?:\s+and\s+materials?)?|experimental(?:\s+section|\s+procedures?)?|"
    r"patients?\s+and\s+methods?|study\s+design\s+and\s+methods?|methodology|statistical\s+analysis)|"
    r"results?(?:\s+and\s+discussion)?|discussion|conclusions?|references|acknowledg\w*|funding|supplementary\s+\w+)\s*:?\s*$",
    re.I)


def pdf_to_sections(raw):
    s = {"title": "", "abstract": "", "metodos": [], "resultados": [], "discussao": [], "tabelas": [],
         "has_body": True}
    segs, cur, buf = [], None, []
    for line in raw.splitlines():
        m = PDF_HEAD.match(line) if len(line) < 60 else None
        if m:
            segs.append((cur, buf))
            cur, buf = m.group(1).lower(), []
        else:
            buf.append(line)
    segs.append((cur, buf))
    stop = False
    for name, lines in segs:
        if name and name.startswith(("references", "acknowledg", "funding")):
            stop = True
        if stop or name is None:
            continue
        text = re.sub(r"\s+", " ", " ".join(lines)).strip()
        if not text:
            continue
        if name == "abstract":
            s["abstract"] = text
        elif name.startswith("result"):
            s["resultados"].append(text)
        elif name.startswith("discussion"):
            s["discussao"].append(text)
        elif METHODS_RE.search(name):
            s["metodos"].append(text)
    if not (s["metodos"] and s["resultados"]):
        # fallback: first CAP words of raw text (before references if present)
        body = re.split(r"\n\s*references\s*\n", raw, flags=re.I)[0]
        s = {"title": "", "abstract": "", "metodos": [re.sub(r"\s+", " ", body).strip()], "resultados": [],
             "discussao": [], "tabelas": [], "has_body": True, "raw_fallback": True}
    return s


def _cap_tables(tables, left):
    out = []
    for t in tables:
        keep = []
        for line in t.split("\n"):
            n = count_words(line)
            if n > left:
                break
            keep.append(line)
            left -= n
        if keep:
            out.append("\n".join(keep))
        if left <= 0:
            break
    return "\n\n".join(out)


SOFT = {"metodos": 2300, "resultados": 1400, "tabelas": 500, "abstract": 300, "discussao": DISC_WORDS}
PRIORITY = ("metodos", "resultados", "tabelas", "abstract", "discussao")


def assemble(s, cap=CAP):
    """Priority Methods > Results > tables > Abstract > Discussion (first 600 w); output in reading order.

    Pass 1 gives each part its soft cap (in priority order, bounded by the remaining budget) so that
    Results are never starved by a long Methods; pass 2 hands leftover budget to truncated parts, again by priority.
    """
    src = {"metodos": s.get("metodos", []), "resultados": s.get("resultados", []),
           "tabelas": s.get("tabelas", []),
           "abstract": [s["abstract"]] if s.get("abstract") else [],
           "discussao": [first_words(s.get("discussao", []), DISC_WORDS)] if s.get("discussao") else []}

    def take(key, n):
        return _cap_tables(src[key], n) if key == "tabelas" else first_words(src[key], n)

    left = cap
    parts = {}
    for key in PRIORITY:
        parts[key] = take(key, min(SOFT[key], left))
        left -= count_words(parts[key])
    for key in PRIORITY:
        if left <= 0:
            break
        have = count_words(parts[key])
        parts[key] = take(key, have + left)
        left -= count_words(parts[key]) - have
    order = (("abstract", "ABSTRACT"), ("metodos", "METHODS"), ("resultados", "RESULTS"),
             ("tabelas", "TABLES"), ("discussao", "DISCUSSION (first 600 words)"))
    out = "\n\n".join(f"## {lab}\n{parts[k]}" for k, lab in order if parts[k].strip())
    return out, sum(count_words(v) for v in parts.values())


# ---------- I/O ----------
def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def efetch_pmc(pmcid, cache_dir):
    digits = re.sub(r"\D", "", pmcid)
    f = cache_dir / f"PMC{digits}.xml"
    if f.exists():
        return f.read_text(encoding="utf-8")
    url = EFETCH + "?" + urllib.parse.urlencode({"db": "pmc", "id": digits, "retmode": "xml"})
    for attempt in range(4):
        try:
            time.sleep(SLEEP * (attempt + 1))
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                txt = r.read().decode("utf-8")
            f.write_text(txt, encoding="utf-8")
            return txt
        except Exception as e:  # noqa
            print("retry", pmcid, e, file=sys.stderr)
    return ""


def pdf_text(path):
    from pypdf import PdfReader
    return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)


def header(rid, doi, pmcid, fonte, words):
    return f"id: {rid}\ndoi: {doi}\npmcid: {pmcid}\nfonte_texto: {fonte}\nwords: {words}\n---\n"


def main(d):
    d = Path(d)
    out = d / "fulltext"
    out.mkdir(exist_ok=True)
    cache = d / "_cache" / "pmc"
    cache.mkdir(parents=True, exist_ok=True)
    rows = read_csv(d / "texto_completo.csv")
    abst = {}
    with open(d / "abstracts.jsonl", encoding="utf-8") as fh:
        for line in fh:
            j = json.loads(line)
            abst[j["id"]] = j
    inv = {r["doi"].lower(): r for r in read_csv(INV / "inventario_artigos.csv") if r.get("doi")}
    index = []
    for r in rows:
        rid, doi, pmcid, fonte = r["id"], r["doi"], r["pmcid"], r["fonte_texto"]
        a = abst.get(rid, {})
        s, final = None, "resumo"
        try:
            if fonte == "PMC" and pmcid:
                xml = efetch_pmc(pmcid, cache)
                if xml:
                    s = jats_to_sections(xml)
                    if s["has_body"]:
                        final = "PMC"
            elif fonte == "biblioteca":
                p = inv.get(doi.lower())
                if p:
                    s = pdf_to_sections(pdf_text(INV / p["pasta"] / p["arquivo"]))
                    final = "biblioteca"
        except Exception as e:  # noqa
            print("ERRO", rid, e, file=sys.stderr)
            s, final = None, "resumo"
        if final == "resumo":
            s = {"abstract": (s or {}).get("abstract") or a.get("abstract", ""), "metodos": [], "resultados": [],
                 "discussao": [], "tabelas": []}
            title = a.get("titulo", "")
        else:
            title = s.get("title") or a.get("titulo", "")
            if not s.get("abstract"):
                s["abstract"] = a.get("abstract", "")
        text, n = assemble(s)
        (out / f"{rid}.txt").write_text(header(rid, doi, pmcid, final, n) + f"TITLE: {title}\n\n" + text + "\n",
                                        encoding="utf-8")
        nota = ""
        if final != "resumo" and s.get("raw_fallback"):
            nota = "PDF sem secoes detectadas (texto bruto)"
        elif final != "resumo" and "## RESULTS" not in text:
            nota = "sem secao Results"
        index.append((rid, doi, final, n, nota))
    with open(out / "indice.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "doi", "fonte_texto", "palavras", "nota"])
        w.writerows(index)
    print(len(index), "records")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "busca/2026-11-06")
