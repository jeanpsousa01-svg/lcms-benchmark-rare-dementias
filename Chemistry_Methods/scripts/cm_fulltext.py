"""Texto integral SEM corte dos 66 estudos de biofluido + inventario de SI (sem baixar nada).

Uso: python Chemistry_Methods/scripts/cm_fulltext.py
Grava fontes/texto_integral/<id>.txt (git-ignorado) e dados/si_inventario.csv.
"""
import csv
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

import cm_data

_ROOT_SCRIPTS = str(cm_data.REPO / "scripts")
if _ROOT_SCRIPTS not in sys.path:
    sys.path.insert(0, _ROOT_SCRIPTS)
import fetch_fulltext as ff  # noqa: E402

BUSCA = cm_data.REPO / "busca" / "2026-11-06"
CACHE = BUSCA / "_cache" / "pmc"
INV = cm_data.REPO / "Artigos Revisão Qualificação"
OUT = cm_data.CM / "fontes" / "texto_integral"
SI_CSV = cm_data.CM / "dados" / "si_inventario.csv"
XLINK = "{http://www.w3.org/1999/xlink}href"
PMC_BIN = "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC{digits}/bin/{href}"
MIN_WORDS = 200  # abaixo disso (PDF escaneado, so resumo) o texto conta como indisponivel


def _tc() -> pd.DataFrame:
    return pd.read_csv(BUSCA / "texto_completo.csv", sep=";", encoding="utf-8-sig", dtype=str,
                       keep_default_na=False).set_index("id")


def _source_of(rid: str) -> str:
    """fonte_extracao do estudo na base (PMC por padrao quando o id nao esta na base)."""
    b = cm_data.load_biofluid()
    hit = b.loc[b["id"] == rid, "fonte_extracao"]
    return hit.iloc[0] if len(hit) else "PMC"


def _pmcid(rid: str) -> str:
    t = _tc()
    return t.loc[rid, "pmcid"] if rid in t.index else ""


def _pmc_xml(rid: str) -> str:
    pmcid = _pmcid(rid)
    if not pmcid:
        return ""
    CACHE.mkdir(parents=True, exist_ok=True)
    return ff.efetch_pmc(pmcid, CACHE)


def _library_pdf(rid: str) -> Path | None:
    b = cm_data.load_biofluid()
    doi = b.loc[b["id"] == rid, "doi"].iloc[0].lower()
    inv = pd.read_csv(INV / "inventario_artigos.csv", sep=";", encoding="utf-8-sig", dtype=str,
                      keep_default_na=False)
    hits = inv[(inv["doi"].str.lower() == doi) & (inv["pasta"] != "00_Duplicatas")]
    for _, h in hits.iterrows():
        p = INV / h["pasta"] / h["arquivo"]
        if p.exists():
            return p
    return None


_SKIP = {"table-wrap", "fig", "ref-list", "ref", "title", "label", "supplementary-material"}
NOTES: dict[str, str] = {}


def _walk(el, out: list[str], depth: int = 3) -> None:
    for ch in el:
        if ch.tag in _SKIP:
            continue
        if ch.tag == "sec":
            title = _txt(ch.find("title"))
            if title:
                out.append("#" * min(depth, 6) + " " + title)
            _walk(ch, out, depth + 1)
        elif ch.tag == "p":
            t = _txt(ch)
            if t:
                out.append(t)
        else:  # list, boxed-text, app-group, fn-group, ack, notes ...
            _walk(ch, out, depth)


def _table_block(tw) -> str:
    head = " ".join(x for x in (_txt(tw.find("label")), _txt(tw.find("caption"))) if x)
    lines = [head] if head else []
    for tr in tw.iter("tr"):
        cells = [_txt(c) for c in tr if c.tag in ("td", "th")]
        if any(cells):
            lines.append(" | ".join(cells))
    foot = _txt(tw.find("table-wrap-foot"))
    if foot:
        lines.append(foot)
    return "\n".join(lines)


def _article(xml_text: str):
    root = ET.fromstring(xml_text)
    if root.tag == "article":
        return root
    art = root.find(".//article")
    return art if art is not None else root


def _full_walk(xml_text: str) -> str:
    """Texto integral por varredura completa: resumos, todas as secoes (corpo e back),
    paragrafos soltos, tabelas (com rodape) e legendas de figuras em qualquer lugar. Sem ref-list."""
    art = _article(xml_text)
    body = art.find("body")
    if body is None or not _txt(body):
        return ""
    parts = []
    abst = [_txt(a) for a in art.iter("abstract") if _txt(a)]
    if abst:
        parts.append("## ABSTRACT\n" + "\n\n".join(abst))
    lines: list[str] = []
    _walk(body, lines)
    back = art.find("back")
    if back is not None:
        _walk(back, lines)
    if lines:
        parts.append("## TEXT\n" + "\n\n".join(lines))
    tabs = [x for x in (_table_block(tw) for tw in art.iter("table-wrap")) if x]
    if tabs:
        parts.append("## TABLES\n" + "\n\n".join(tabs))
    figs = [x for x in (" ".join(y for y in (_txt(f.find("label")), _txt(f.find("caption"))) if y)
                        for f in art.iter("fig")) if x]
    if figs:
        parts.append("## FIGURE CAPTIONS\n" + "\n".join(figs))
    return "\n\n".join(parts)


def full_text(rid: str) -> tuple[str, str]:
    """(texto integral sem corte, fonte) com fonte em PMC|biblioteca|indisponivel."""
    if _source_of(rid) == "PMC":
        xml = _pmc_xml(rid)
        if not xml:
            return "", "indisponivel"
        try:
            text = _full_walk(xml)
        except ET.ParseError as e:
            NOTES[rid] = f"XML malformado ({e})"
            return "", "indisponivel"
        return (text, "PMC") if text else ("", "indisponivel")
    pdf = _library_pdf(rid)
    if pdf is None:
        return "", "indisponivel"
    try:
        text = ff.pdf_text(pdf)
    except Exception as e:  # noqa
        print("ERRO pdf", rid, e, file=sys.stderr)
        return "", "indisponivel"
    if len(text.split()) < MIN_WORDS:
        return "", "indisponivel"
    return text, "biblioteca"


def _txt(el) -> str:
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip() if el is not None else ""


FILE_EXT = re.compile(r"\.(docx?|xlsx?|csv|tsv|zip|rar|7z|gz|pdf|txt|pptx?|json|xml|mp4|mov|tif|tiff)$", re.I)
_SI_TAGS = {"ext-link", "media", "inline-supplementary-material", "supplementary-material"}


def list_supplementary(xml_text: str) -> list[dict]:
    """Arquivos suplementares declarados no JATS (href + legenda). Nao baixa nada."""
    if not xml_text:
        return []
    root = ET.fromstring(xml_text)
    in_refs = {id(e) for rl in root.iter("ref-list") for e in rl.iter()}
    out, seen = [], set()

    def add(href, cap):
        if href and href not in seen:
            seen.add(href)
            out.append({"href": href, "caption": cap})

    for sm in root.iter("supplementary-material"):
        cap = _txt(sm.find(".//caption")) or _txt(sm.find("label"))
        for el in sm.iter():
            add(el.get(XLINK), cap)
    for sec in root.iter("sec"):
        if sec.get("sec-type") == "supplementary-material":
            for el in sec.iter():
                if id(el) not in in_refs:
                    add(el.get(XLINK), _txt(el) or _txt(sec.find("title")))
    for el in root.iter():
        href = el.get(XLINK)
        if el.tag in _SI_TAGS and href and id(el) not in in_refs and FILE_EXT.search(href):
            add(href, _txt(el.find("caption")) or _txt(el))
    return out


def main() -> int:
    b = cm_data.load_biofluid()
    OUT.mkdir(parents=True, exist_ok=True)
    si_rows, summary, missing = [], [], []
    for _, r in b.iterrows():
        rid = r["id"]
        text, fonte = full_text(rid)
        pmcid = _pmcid(rid)
        digits = re.sub(r"\D", "", pmcid)
        cached = CACHE / f"PMC{digits}.xml"
        xml = ""
        if fonte == "PMC":
            xml = _pmc_xml(rid)
        elif digits and cached.exists():  # estudo da biblioteca com PMCID: SI so via cache local
            xml = cached.read_text(encoding="utf-8")
        n_si = 0
        try:
            si_files = list_supplementary(xml)
        except ET.ParseError:
            si_files = []
            NOTES.setdefault(rid, "XML malformado")
        for f in si_files:
            url = PMC_BIN.format(digits=digits, href=f["href"]) if digits else ""
            si_rows.append([rid, fonte, f["href"], url, f["caption"]])
            n_si += 1
        if fonte == "biblioteca":
            si_rows.append([rid, fonte, "", "", f"SI a verificar manualmente (DOI {r['doi']})"])
        if fonte == "indisponivel":
            missing.append(rid + (f" [{NOTES[rid]}]" if rid in NOTES else ""))
        else:
            (OUT / f"{rid}.txt").write_text(
                f"id: {rid}\ndoi: {r['doi']}\nfonte_texto: {fonte}\n---\n{text}\n", encoding="utf-8")
        summary.append((rid, fonte, len(text.split()), n_si))
    with open(SI_CSV, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";", lineterminator="\n")
        w.writerow(["id", "fonte", "href", "url", "legenda"])
        w.writerows(si_rows)
    for s in summary:
        print("%s %-12s %6d %3d" % s)
    print("indisponiveis:", ", ".join(missing) if missing else "nenhum")
    print(len(summary), "estudos;", len(si_rows), "arquivos SI inventariados (nenhum baixado)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
