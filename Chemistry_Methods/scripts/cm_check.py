"""Verificador do manuscrito Chemistry_Methods: DOIs, limites da revista, reciclagem de texto.

Falhas de rede ou cache corrompido ao consultar a Crossref geram WARNING (como no verificador da
raiz); por isso a rodada final de submissao deve ser feita ONLINE. JASMS ausente = ERROR."""
import csv
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote

import requests

_ROOT_SCRIPTS = str(Path(__file__).resolve().parents[2] / "scripts")  # check_manuscript.py, refs.py
if _ROOT_SCRIPTS not in sys.path:
    sys.path.insert(0, _ROOT_SCRIPTS)

from check_manuscript import TITLE_SIMILARITY, _similarity  # noqa: E402
from cm_data import CM, REPO  # noqa: E402
from refs import CITE_GROUP, UNCLOSED, DoiNotFound, _clean, _norm, resolve_doi  # noqa: E402

LIMITS = {"abstract_words": 200, "ga_words": 50, "ga_chars": 450, "keywords_max": 5,
          "total_words_max": 14000, "display_min": 5, "display_max": 20}
WARN_WORDS = 12500
WORDS_PER_REF = 25
FORBIDDEN_TITLE = re.compile(r"^\s*(advances|progress|development|trends|recent)\b", re.I)
CAPTION = re.compile(r"^\*\*(?:Figure|Table|Figura|Tabela) \d+\.\*\*", re.M)  # pt: versao traduzida
JASMS_DOCX = REPO / "saida" / "manuscrito_JASMS_final_ING.docx"
CACHE_DIR = REPO / "referencias" / "cache"


class Issue(NamedTuple):
    level: str
    file: str
    line: int
    msg: str


def _sources():
    yield REPO / "Artigos Revisão Qualificação" / "inventario_artigos.csv", "inventario"
    for p in sorted((REPO / "busca").glob("*/registros.csv")):
        yield p, f"busca/{p.parent.name}"
    yield REPO / "dados" / "extracao.csv", "extracao"
    yield CM / "dados" / "dois_novos.csv", "dois_novos"


@lru_cache(maxsize=1)
def valid_dois() -> dict:
    """DOI normalizado -> (titulo registrado ou '', fonte)."""
    out: dict = {}
    for path, fonte in _sources():
        if not path.exists():
            continue
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter=";"):
                doi = (row.get("doi") or "").strip()
                if not doi:
                    continue
                key = _norm(doi)
                tit = (row.get("titulo") or "").strip()
                if key not in out:
                    out[key] = (tit, fonte)
                elif not out[key][0] and tit:
                    out[key] = (tit, out[key][1])
    return out


def count_words(md: str) -> int:
    md = re.sub(r"<!--.*?-->", " ", md, flags=re.S)
    md = re.sub(r"\[@[^\]]*\]", " ", md)
    return len([t for t in md.split() if re.search(r"\w", t)])


_CITE_STRIP = re.compile(r"\[@[^\]]*\]|\[\d+(?:\s*[-\u2013,]\s*\d+)*\]")
_GLUED_REF = re.compile(r"(?<=[A-Za-z.])\d{1,3}(?=[\s,.;:)]|$)")


def _tokens(text: str) -> list:
    text = _GLUED_REF.sub("", _CITE_STRIP.sub(" ", text))
    return re.sub(r"[^\w\s]", " ", text.lower()).split()


def recycled_spans(text: str, reference: str, n: int = 12) -> list:
    """Sequencias comuns de >= n palavras; a referencia e comparada paragrafo a paragrafo (linhas)."""
    a = _tokens(text)
    grams = set()
    for para in reference.split("\n"):
        b = _tokens(para)
        grams.update(tuple(b[i:i + n]) for i in range(len(b) - n + 1))
    spans, i = [], 0
    while i <= len(a) - n:
        if tuple(a[i:i + n]) in grams:
            j = i + n
            while j < len(a) and tuple(a[j - n + 1:j + 1]) in grams:
                j += 1
            spans.append(" ".join(a[i:j]))
            i = j
        else:
            i += 1
    return spans


@lru_cache(maxsize=1)
def _jasms_text() -> str:
    """Paragrafos do JASMS (antes de 'References'), um por linha. RuntimeError se indisponivel."""
    if not JASMS_DOCX.exists():
        raise RuntimeError(f"JASMS manuscript not found: {JASMS_DOCX}")
    try:
        import docx
    except ImportError as e:
        raise RuntimeError("python-docx is not installed; cannot read the JASMS manuscript") from e
    paras = []
    for p in docx.Document(str(JASMS_DOCX)).paragraphs:  # tabelas ficam de fora
        t = " ".join(p.text.split())
        if t.lower() == "references":
            break
        if t:
            paras.append(t)
    return "\n".join(paras)


def _paragraphs(text: str):
    """(linha inicial, texto) de cada bloco separado por linha em branco; linhas de tabela ignoradas."""
    block, start = [], 0
    for ln, line in enumerate(text.splitlines() + [""], 1):
        if line.strip():
            if not start:
                start = ln
            if not line.lstrip().startswith("|"):
                block.append(line.strip())
        else:
            if block:
                yield start, " ".join(block)
            block, start = [], 0


def _cached(doi: str) -> bool:
    return (CACHE_DIR / (quote(doi, safe="") + ".json")).exists()


def _front_sections(path: Path) -> dict:
    sec, cur = {}, None
    for ln, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"##\s+(.*?)\s*$", line)
        if m:
            cur = m.group(1).lower()
            sec[cur] = []
        elif cur is not None and line.strip():
            sec[cur].append((ln, line.strip()))
    return sec


def _check_front(path: Path) -> list:
    f, issues = path.name, []
    sec = _front_sections(path)
    for name in ("title", "abstract", "keywords", "graphical abstract text"):
        if not sec.get(name):
            issues.append(Issue("ERROR", f, 1, f"Missing or empty section: ## {name.title()}"))

    def text(name):
        return " ".join(t for _, t in sec.get(name, []))

    def first(name):
        return sec[name][0][0] if sec.get(name) else 1

    title = text("title")
    if FORBIDDEN_TITLE.match(title):
        issues.append(Issue("ERROR", f, first("title"), f"Title starts with a forbidden word: {title!r}"))
    if "[@" in title:
        issues.append(Issue("ERROR", f, first("title"), "Title contains a citation"))
    ab = text("abstract")
    if count_words(ab) > LIMITS["abstract_words"]:
        issues.append(Issue("ERROR", f, first("abstract"),
                            f"Abstract has {count_words(ab)} words (max {LIMITS['abstract_words']})"))
    if "[@" in ab:
        issues.append(Issue("ERROR", f, first("abstract"), "Abstract contains a citation"))
    ga = text("graphical abstract text")
    if count_words(ga) > LIMITS["ga_words"] or len(ga) > LIMITS["ga_chars"]:
        issues.append(Issue("ERROR", f, first("graphical abstract text"),
                            f"Graphical abstract text has {count_words(ga)} words / {len(ga)} chars "
                            f"(max {LIMITS['ga_words']} / {LIMITS['ga_chars']})"))
    if "[@" in ga:
        issues.append(Issue("ERROR", f, first("graphical abstract text"),
                            "Graphical abstract text contains a citation"))
    kws = [re.sub(r"^[-*]\s*", "", t) for _, t in sec.get("keywords", [])]
    if len(kws) > LIMITS["keywords_max"]:
        issues.append(Issue("ERROR", f, first("keywords"),
                            f"Keywords: {len(kws)} (max {LIMITS['keywords_max']})"))
    if [k.lower() for k in kws] != sorted(k.lower() for k in kws):
        issues.append(Issue("ERROR", f, first("keywords"), "Keywords are not in alphabetical order"))
    return issues


def _cited(text: str):
    for ln, line in enumerate(text.splitlines(), 1):
        for m in CITE_GROUP.finditer(line):
            items = [i.strip() for i in m.group(1).split(";")]
            if any(i.startswith("@") for i in items):
                for i in items:
                    if i.startswith("@"):
                        yield ln, _norm(i[1:])


def check(ms_dir: Path, offline: bool = False) -> list:
    ms_dir = Path(ms_dir)
    issues, dois, total, captions = [], {}, 0, 0
    try:
        jasms = _jasms_text()
    except RuntimeError as e:
        jasms = ""
        issues.append(Issue("ERROR", "-", 0, f"Recycling check impossible: {e}"))
    if not list(ms_dir.glob("00_*.md")):
        issues.append(Issue("ERROR", "00_front.md", 0, "00_front.md not found"))
    valid = valid_dois()
    for path in sorted(ms_dir.glob("[0-9][0-9]_*.md")):
        text = path.read_text(encoding="utf-8")
        total += count_words(text)
        captions += len(CAPTION.findall(text))
        if path.name.startswith("00_"):
            issues += _check_front(path)
        for ln, doi in _cited(text):
            dois.setdefault(doi, (path.name, ln))
        for m in UNCLOSED.finditer(text):
            issues.append(Issue("ERROR", path.name, text.count("\n", 0, m.start()) + 1,
                                f"Unclosed citation: {m.group(0).strip()!r}"))
        for ln, line in enumerate(text.splitlines(), 1):
            if "[PENDENTE AUTOR" in line:
                issues.append(Issue("WARNING", path.name, ln, "Pending author item: " + line.strip()[:80]))
        if jasms:
            for ln, para in _paragraphs(text):
                for span in recycled_spans(para, jasms, 12):
                    issues.append(Issue("ERROR", path.name, ln, f"Recycled JASMS text: {span!r}"))
    for doi, (f, ln) in dois.items():
        if doi not in valid:
            issues.append(Issue("ERROR", f, ln, f"{doi}: DOI not in any valid source"))
            continue
        if offline and not _cached(doi):
            issues.append(Issue("WARNING", f, ln, f"{doi}: not in cache (offline)"))
            continue
        try:
            meta = resolve_doi(doi, CACHE_DIR)
        except DoiNotFound:
            issues.append(Issue("ERROR", f, ln, f"{doi}: DOI not found in Crossref"))
            continue
        except (requests.RequestException, ValueError) as e:  # ValueError: cache JSON corrompido
            issues.append(Issue("WARNING", f, ln, f"{doi}: Crossref lookup failed ({e})"))
            continue
        reg = valid[doi][0]
        if reg:
            cr = _clean((meta.get("title") or [""])[0])
            if _similarity(cr, reg) < TITLE_SIMILARITY:
                issues.append(Issue("ERROR", f, ln,
                                    f"{doi}: title mismatch (Crossref: {cr!r}; registered: {reg!r})"))
    total += len(dois) * WORDS_PER_REF
    if total > LIMITS["total_words_max"]:
        issues.append(Issue("ERROR", "-", 0, f"Total words {total} exceed {LIMITS['total_words_max']}"))
    elif total > WARN_WORDS:
        issues.append(Issue("WARNING", "-", 0, f"Total words {total} above {WARN_WORDS}"))
    if not LIMITS["display_min"] <= captions <= LIMITS["display_max"]:
        issues.append(Issue("ERROR", "-", 0,
                            f"{captions} display items (allowed {LIMITS['display_min']}-{LIMITS['display_max']})"))
    return issues


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    offline = "--offline" in argv
    args = [a for a in argv if not a.startswith("--")]
    ms_dir = Path(args[0]) if args else CM / "manuscrito"
    issues = check(ms_dir, offline=offline)
    for i in issues:
        print(f"{i.level}: {i.file}:{i.line}: {i.msg}")
    errors = sum(i.level == "ERROR" for i in issues)
    print(f"{errors} error(s), {len(issues) - errors} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
