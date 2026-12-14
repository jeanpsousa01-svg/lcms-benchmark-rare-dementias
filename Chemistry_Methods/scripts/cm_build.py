"""Build do manuscrito Chemistry_Methods (.docx): citacoes numeradas, referencias Chicago,
tabelas de tres linhas, figuras embutidas e graphical abstract na ultima pagina.

Uso:  python Chemistry_Methods/scripts/cm_build.py [--date AAAA-MM-DD] [--ms DIR] [--si DIR] [--offline]
                                                    [--out ARQUIVO.docx] [--lang en|pt]

Gera saida/SI_<data>.docx (se a pasta si/ existir; os DOIs citados so no SI vao ao fim da lista
principal) e saida/manuscrito_ChemMethods_<data>.docx, e imprime um JSON com n_referencias,
palavras_total (contadas no .docx), display_items e nao_resolvidos.
Com --out o manuscrito vai para ARQUIVO.docx e o SI e montado so para numerar seus DOIs (nao e
gravado em saida/). --lang pt (versao traduzida de uso do autor): titulos gerados em portugues e
limites de palavras da revista rebaixados a WARNING.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

import docx
import pypandoc
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

import cm_check
from cm_data import CM, REPO
from refs import _clean, _norm, number_citations, resolve_doi

CACHE_DIR = REPO / "referencias" / "cache"
REFERENCE_DOC = CM / "reference_chemmethods.docx"
PANDOC_FMT = "markdown+superscript-smart-auto_identifiers-implicit_figures-inline_notes"
EN_DASH = "–"
COMMENT = re.compile(r"[ \t]*<!--(.*?)-->", re.S)
CAPTION = re.compile(r"^\*\*(?:Figure|Figura) (\d+)\.\*\*")
LABELS = {"en": {"abstract": "Abstract", "keywords": "Keywords", "references": "References"},
          "pt": {"abstract": "Resumo", "keywords": "Palavras-chave", "references": "Referências"}}
# limites de palavras da submissao (ingles); numa traducao viram WARNING
JOURNAL_LIMIT = re.compile(r"^(?:Abstract has \d+ words|Graphical abstract text has \d+ words|"
                           r"Total words \d+ exceed)")
CITE_NUM = re.compile(r"( ?)(\[\d+(?:[–,\-]\d+)*\])([.,;:])?")
KEYWORDS_SLOT = "{{keywords}}"
UNRESOLVED = re.compile(r"^(10\.\S+): (?:not in cache|Crossref lookup failed)")
PAGE_BREAK ='```{=openxml}\n<w:p><w:r><w:br w:type="page"/></w:r></w:p>\n```'
W_1COL, W_GA = "8.4cm", "5.5cm"  # 2-col figures: text width (R26)


# ---------------------------------------------------------------- text utilities
def strip_comments(text: str) -> str:
    """Remove HTML comments keeping the line count (checker line numbers stay valid)."""
    def repl(m):
        nl = "\n" * m.group(1).count("\n")
        nxt = text[m.end():m.end() + 1]
        if nl or nxt == "" or nxt in " \t\n.,;:)":
            return nl
        return " "
    return COMMENT.sub(repl, text)


def initials(given: str) -> str:
    parts = [p for p in re.split(r"[\s.\-]+", given.strip()) if p]
    return " ".join(p[0].upper() + "." for p in parts)


def _esc(s: str) -> str:
    return re.sub(r"([\\`*_\[\]<>$@^~#|])", r"\\\1", s)


def _author(a: dict) -> str:
    family = a.get("family") or a.get("name") or ""
    return f"{initials(a.get('given', ''))} {family}".strip()


def _author_list(authors: list) -> str:
    if len(authors) > 6:
        return ", ".join(authors[:3]) + ", et al."
    if len(authors) <= 2:
        return " and ".join(authors)
    return ", ".join(authors[:-1]) + ", and " + authors[-1]


def format_reference_chicago(meta: dict, n: int) -> str:
    authors = [a for a in (_author(x) for x in meta.get("author", [])) if a]
    title = _clean((meta.get("title") or [""])[0])
    journal = _clean((meta.get("container-title") or [""])[0])
    if not journal and meta.get("type") == "posted-content":  # preprint: o servidor faz as vezes da revista
        journal = _clean(((meta.get("institution") or [{}])[0]).get("name", ""))
    year = ((meta.get("issued") or {}).get("date-parts") or [[None]])[0][0]
    seg = f"*{_esc(journal)}*" if journal else ""
    if meta.get("volume"):
        seg += f" {meta['volume']}"
        if meta.get("issue"):
            seg += f", no. {meta['issue']}"
    if year:
        seg += f" ({year})"
    loc = meta.get("page") or meta.get("article-number") or ""
    if loc:
        seg += f": {loc.replace('-', EN_DASH)}"
    head = _esc(_author_list(authors)) + ", " if authors else ""
    t = _esc(title) + (" [preprint]" if meta.get("type") == "posted-content" else "")
    quoted = f"“{t}” " if t[-1:] in "?!." else f"“{t},” "
    if not title:
        quoted = ""
    return f"[{n}] {head}{quoted}{seg.strip()}. https://doi.org/{meta['DOI']}."


def superscript_after_punct(text: str) -> str:
    def repl(m):
        sp, cite, punct = m.group(1), m.group(2), m.group(3)
        return f"{punct}^{cite}^" if punct else f"{sp}^{cite}^"
    return CITE_NUM.sub(repl, text)


# ---------------------------------------------------------------- docx post-processing
def _border(tag: str, val: str = "single", sz: str = "8") -> OxmlElement:
    el = OxmlElement(f"w:{tag}")
    el.set(qn("w:val"), val)
    if val != "nil":
        el.set(qn("w:sz"), sz)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
    return el


def three_line_tables(docx_path: Path) -> None:
    """Only top, header-bottom and bottom horizontal rules (no vertical rules)."""
    doc = docx.Document(str(docx_path))
    for tbl in doc.tables:
        tblPr = tbl._tbl.tblPr
        for old in tblPr.findall(qn("w:tblBorders")):
            tblPr.remove(old)
        borders = OxmlElement("w:tblBorders")
        borders.append(_border("top"))
        borders.append(_border("bottom"))
        for tag in ("left", "right", "insideH", "insideV"):
            borders.append(_border(tag, "nil"))
        # schema order: tblBorders precedes tblLayout/tblCellMar/tblLook
        anchor = next((tblPr.find(qn(t)) for t in ("w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook")
                       if tblPr.find(qn(t)) is not None), None)
        if anchor is not None:
            anchor.addprevious(borders)
        else:
            tblPr.append(borders)
        for cell in tbl.rows[0].cells:
            tcPr = cell._tc.get_or_add_tcPr()
            for old in tcPr.findall(qn("w:tcBorders")):
                tcPr.remove(old)
            tcb = OxmlElement("w:tcBorders")
            tcb.append(_border("bottom"))
            anchor = next((tcPr.find(qn(t)) for t in ("w:shd", "w:noWrap", "w:tcMar", "w:vAlign")
                           if tcPr.find(qn(t)) is not None), None)
            if anchor is not None:
                anchor.addprevious(tcb)
            else:
                tcPr.append(tcb)
    doc.save(str(docx_path))


def text_width_cm(ref_doc: Path = REFERENCE_DOC) -> float:
    """Text width (page minus side margins) of the reference doc's first section, in cm."""
    sec = docx.Document(str(ref_doc)).sections[0]
    return round((sec.page_width - sec.left_margin - sec.right_margin) / 360000 - 0.005, 2)


def make_reference_doc(path: Path = REFERENCE_DOC) -> Path:
    """pandoc's default reference.docx restyled: Arial 10 pt, single spacing, 2.5 cm margins."""
    path = Path(path)
    out = subprocess.run([pypandoc.get_pandoc_path(), "--print-default-data-file", "reference.docx"],
                         check=True, capture_output=True).stdout
    path.write_bytes(out)
    doc = docx.Document(str(path))
    sizes = {"Title": 14, "Heading 1": 12, "Heading 2": 11, "Heading 3": 10}
    for st in doc.styles:
        if st.type != 1:  # paragraph styles only
            continue
        f = st.font
        f.name = "Arial"
        rpr = st.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), "Arial")
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]
        f.size = Pt(sizes.get(st.name, 10))
        f.italic = False if st.name.startswith(("Heading", "Title")) else f.italic
        f.color.rgb = docx.shared.RGBColor(0, 0, 0)
        st.paragraph_format.line_spacing = 1.0
    for sec in doc.sections:
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)  # A4
        sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Cm(2.5)
    doc.save(str(path))
    return path


# ---------------------------------------------------------------- build
def _read_sources(ms_dir: Path) -> dict:
    return {p.name: strip_comments(p.read_text(encoding="utf-8"))
            for p in sorted(ms_dir.glob("[0-9][0-9]_*.md"))}


def _check_stripped(sources: dict, offline: bool, lang: str = "en") -> list:
    with tempfile.TemporaryDirectory() as td:
        for name, text in sources.items():
            (Path(td) / name).write_text(text, encoding="utf-8")
        issues = cm_check.check(Path(td), offline=offline)
    if lang != "en":
        issues = [i._replace(level="WARNING") if i.level == "ERROR" and JOURNAL_LIMIT.match(i.msg) else i
                  for i in issues]
    return issues


def _front(text: str) -> dict:
    sec, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"##\s+(.*?)\s*$", line)
        if m:
            cur = m.group(1).lower()
            sec[cur] = []
        elif cur is not None:
            sec[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in sec.items()}


def _meta(doi: str, offline: bool) -> dict:
    if offline:
        f = CACHE_DIR / (quote(doi, safe="") + ".json")
        if not f.exists():
            raise RuntimeError(f"{doi}: not in cache {f} (offline)")
        return json.loads(f.read_text(encoding="utf-8"))
    return resolve_doi(doi, CACHE_DIR)


def _figure_md(n: int, figdir: Path, warnings: list) -> str:
    found = sorted(figdir.glob(f"Fig{n}_*.png"))
    if not found:
        warnings.append(f"Figure {n}: file missing in {figdir}")
        return f"[Figure {n}: file missing]\n\n"
    narrow = "_1col" in found[0].name or n == 4
    width = W_1COL if narrow else f"{text_width_cm():.2f}cm"
    return f"![]({found[0].name}){{width={width}}}\n\n"


def _embed_figures(text: str, figdir: Path, warnings: list) -> str:
    out = []
    for para in re.split(r"\n\s*\n", text):
        m = CAPTION.match(para.strip())
        out.append((_figure_md(int(m.group(1)), figdir, warnings) if m else "") + para)
    return "\n\n".join(out).replace("\n\n\n", "\n\n")


def _body(sources: dict) -> str:
    return "\n\n".join(t for n, t in sources.items() if not n.startswith("00_"))


def main_citation_order(ms_dir: Path) -> list:
    """DOIs citados no manuscrito, na ordem de numeracao (comentarios HTML ignorados)."""
    return number_citations(_body(_read_sources(Path(ms_dir))))[1]


def _docx_words(path: Path) -> int:
    """Palavras do .docx gerado: paragrafos + celulas de tabela (mescladas contadas uma vez)."""
    d = docx.Document(str(path))
    texts = [p.text for p in d.paragraphs]
    for tbl in d.tables:
        for row in tbl.rows:
            seen = set()
            for cell in row.cells:
                if id(cell._tc) not in seen:
                    seen.add(id(cell._tc))
                    texts.append(cell.text)
    return sum(len([w for w in s.split() if re.search(r"\w", w)]) for s in texts)


def build(ms_dir: Path, out_docx: Path, extra_dois=(), *, offline: bool = False, lang: str = "en") -> dict:
    ms_dir, out_docx = Path(ms_dir), Path(out_docx)
    label = LABELS[lang]
    sources = _read_sources(ms_dir)
    issues = _check_stripped(sources, offline, lang)
    errors = [i for i in issues if i.level == "ERROR"]
    if errors:
        raise RuntimeError("Checker reported ERROR(s):\n" + "\n".join(
            f"ERROR: {i.file}:{i.line}: {i.msg}" for i in errors))
    warnings = [f"{i.file}:{i.line}: {i.msg}" for i in issues]
    unresolved = [m.group(1) for i in issues if (m := UNRESOLVED.match(i.msg))]
    display = sum(len(cm_check.CAPTION.findall(t)) for t in sources.values())

    figdir = ms_dir.parent / "figuras"
    front = _front(next(t for n, t in sources.items() if n.startswith("00_")))
    body, order = number_citations(_body(sources))
    for d in extra_dois:
        d = _norm(d)
        if d not in cm_check.valid_dois():
            raise RuntimeError(f"ERROR: extra DOI {d} is not in any valid source")
        if d not in order:
            order.append(d)
    body = _embed_figures(superscript_after_punct(body), figdir, warnings)

    refs = []
    for n, doi in enumerate(order, 1):
        line = format_reference_chicago(_meta(doi, offline), n)
        line = re.sub(r"^\[(\d+)\]", r"\\[\1\\]", line)
        refs.append(re.sub(r"(https://doi\.org/\S+?)\.$", lambda m: f"<{m.group(1)}>.", line))

    kws = "; ".join(re.sub(r"^[-*]\s*", "", k.strip()) for k in front["keywords"].splitlines() if k.strip())
    kw_line = f"**{label['keywords']}:** {kws}"
    if KEYWORDS_SLOT in body:  # Wiley: keywords no pos-texto, depois do Data Availability Statement
        body, kw_front = body.replace(KEYWORDS_SLOT, kw_line), ""
    else:
        kw_front = f"{kw_line}\n\n"
    ga = figdir / "GA.png"
    if ga.exists():
        ga_md = f"![]({ga.name}){{width={W_GA}}}\n"
    else:
        warnings.append(f"Graphical abstract: file missing in {figdir}")
        ga_md = "[Graphical abstract: file missing]\n"
    md = (f'::: {{custom-style="Title"}}\n{front["title"]}\n:::\n\n'
          f"**{label['abstract']}**\n\n{front['abstract']}\n\n{kw_front}"
          f"{body}\n\n# {label['references']}\n\n" + "\n\n".join(refs) + f"\n\n{PAGE_BREAK}\n\n"
          + ga_md + f"\n{front['graphical abstract text']}\n")

    if not REFERENCE_DOC.exists():
        make_reference_doc()
    out_docx.parent.mkdir(parents=True, exist_ok=True)
    pypandoc.convert_text(md, "docx", format=PANDOC_FMT, outputfile=str(out_docx),
                          extra_args=[f"--reference-doc={REFERENCE_DOC}",
                                      f"--resource-path={figdir}"])
    three_line_tables(out_docx)
    return {"docx": out_docx, "n_refs": len(order), "warnings": warnings, "dois": order,
            "palavras_total": _docx_words(out_docx), "display_items": display,
            "nao_resolvidos": unresolved}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--ms", default=str(CM / "manuscrito"))
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--si", default=None, help="SI folder (default: Chemistry_Methods/si)")
    ap.add_argument("--out", default=None,
                    help="output .docx (default: saida/manuscrito_ChemMethods_<date>.docx); the SI is then "
                         "built only to number its DOIs and is not written to saida/")
    ap.add_argument("--lang", default="en", choices=sorted(LABELS),
                    help="generated headings; non-en turns journal word limits into warnings")
    a = ap.parse_args(argv)
    ms_dir = Path(a.ms)
    issues = _check_stripped(_read_sources(ms_dir), a.offline, a.lang)
    for i in issues:
        print(f"{i.level}: {i.file}:{i.line}: {i.msg}")
    if any(i.level == "ERROR" for i in issues):
        return 1
    out = Path(a.out) if a.out else CM / "saida" / f"manuscrito_ChemMethods_{a.date}.docx"
    si_dir = Path(a.si) if a.si else CM / "si"
    si_out, si_dois = None, []
    try:
        if si_dir.exists():  # SI primeiro: seus DOIs novos continuam a numeracao da lista principal
            import cm_supplementary

            if a.out:  # SI so para numerar; o SI datado em saida/ nao e sobrescrito
                with tempfile.TemporaryDirectory() as td:
                    si_dois = cm_supplementary.build_si(Path(td) / "SI.docx", si_dir,
                                                        main_citation_order(ms_dir), offline=a.offline)
            else:
                si_out = CM / "saida" / f"SI_{a.date}.docx"
                si_dois = cm_supplementary.build_si(si_out, si_dir, main_citation_order(ms_dir),
                                                    offline=a.offline)
        res = build(ms_dir, out, si_dois, offline=a.offline, lang=a.lang)
    except (RuntimeError, ValueError) as e:
        print(e)
        return 1
    print(json.dumps({"docx": str(res["docx"]), "si_docx": str(si_out) if si_out else None,
                      "n_referencias": res["n_refs"], "dois_so_si": si_dois,
                      "palavras_total": res["palavras_total"], "display_items": res["display_items"],
                      "nao_resolvidos": res["nao_resolvidos"], "avisos": len(res["warnings"])},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
