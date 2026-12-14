"""Quality gate for the TrAC manuscript (manuscrito/NN_*.md)."""
import csv
import difflib
import os
import re
import sys
from pathlib import Path
from typing import NamedTuple
from urllib.parse import quote

import requests

from refs import CITE_GROUP, DoiNotFound, _clean, _norm, number_citations, resolve_doi

USER_AGENT = "systematic-review-env/0.1"
MAX_ABSTRACT_WORDS = 250
MAX_HIGHLIGHT_CHARS = 85
TITLE_SIMILARITY = 0.6
SKIP_PREFIXES = ("#", "|", "![", "<!--", "**Table", "**Fig")


class Issue(NamedTuple):
    level: str
    file: str
    line: int
    msg: str


def _sections(lines):
    """Map '## Name' (lowercase) -> list of (lineno, text) until the next heading."""
    out, cur = {}, None
    for no, raw in enumerate(lines, 1):
        if raw.startswith("#"):
            m = re.match(r"##\s+(.*?)\s*$", raw)
            cur = m.group(1).lower() if m else None
            if cur is not None:
                out[cur] = []
            continue
        if cur is not None:
            out[cur].append((no, raw))
    return out


def _check_front(path: Path) -> list:
    name, issues = path.name, []
    secs = _sections(path.read_text(encoding="utf-8").splitlines())

    hl = [(n, t.strip()[2:].strip()) for n, t in secs.get("highlights", [])
          if t.strip().startswith("- ")]
    if not 3 <= len(hl) <= 5:
        issues.append(Issue("ERROR", name, 1, f"Highlights: {len(hl)} items (need 3-5)"))
    for n, t in hl:
        if len(t) > MAX_HIGHLIGHT_CHARS:
            issues.append(Issue("ERROR", name, n,
                                f"Highlight has {len(t)} characters (max {MAX_HIGHLIGHT_CHARS})"))

    ab = secs.get("abstract", [])
    text = " ".join(t for _, t in ab).strip()
    first = next((n for n, t in ab if t.strip()), 1)
    words = len(text.split())
    if words > MAX_ABSTRACT_WORDS:
        issues.append(Issue("ERROR", name, first,
                            f"Abstract has {words} words (max {MAX_ABSTRACT_WORDS})"))
    if re.search(r"\[\s*@", text) or re.search(r"\[\d[\d,–\-\s]*\]", text):
        issues.append(Issue("ERROR", name, first, "Abstract contains a citation"))

    kw = secs.get("keywords", [])
    kline = next(((n, t) for n, t in kw if t.strip()), None)
    items = [k.strip() for k in kline[1].split(";") if k.strip()] if kline else []
    if not 1 <= len(items) <= 7:
        issues.append(Issue("ERROR", name, kline[0] if kline else 1,
                            f"Keywords: {len(items)} items (need 1-7)"))
    return issues


def _citation_dois(line: str):
    for m in CITE_GROUP.finditer(line):
        for item in m.group(1).split(";"):
            item = item.strip()
            if item.startswith("@") and item[1:].strip().lower().startswith("10."):
                yield _norm(item[1:])


def _check_body(path: Path):
    """Return (issues, all_dois, table_dois); the dict values are first-seen (file, line)."""
    name, issues = path.name, []
    all_d, table_d = {}, {}
    state = {"start": None, "cited": False, "text": False, "exempt": False}

    def flush():
        if (state["start"] is not None and state["text"] and not state["cited"]
                and not state["exempt"]):
            issues.append(Issue("WARNING", name, state["start"], "Paragraph without citation"))
        state.update(start=None, cited=False, text=False, exempt=False)

    for no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if re.search(r"\[\s*@", line):
            try:
                number_citations(line)
            except ValueError as e:
                issues.append(Issue("ERROR", name, no, str(e)))
            for d in _citation_dois(line):
                all_d.setdefault(d, (name, no))
                if line.startswith("|"):
                    table_d.setdefault(d, (name, no))
        if not line or line.startswith(SKIP_PREFIXES):
            flush()
            continue
        if re.search(r"<!--\s*no-cite.*?-->", line):  # R32: own-methods paragraph
            state["exempt"] = True
        if state["start"] is None:
            state["start"] = no
        if re.search(r"\w{2,}", line):
            state["text"] = True
        if re.search(r"\[\s*@", line):
            state["cited"] = True
    flush()
    return issues, all_d, table_d


def _load_titles(sources):
    titles = {}
    for src in sources:
        src = Path(src)
        if not src.exists():
            continue
        with src.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter=";"):
                doi = (row.get("doi") or "").strip()
                tit = (row.get("titulo") or "").strip()
                if doi and tit:
                    titles.setdefault(_norm(doi), tit)
    return titles


def _simplify(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s.lower())).strip()


def _similarity(a, b):
    return difflib.SequenceMatcher(None, _simplify(a), _simplify(b)).ratio()


def _indexed(doi: str) -> bool:
    """True if DOI is found in PubMed or (when ELSEVIER_API_KEY is set) Scopus."""
    hdr = {"User-Agent": USER_AGENT}
    try:
        r = requests.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                         params={"db": "pubmed", "term": f"{doi}[doi]", "retmode": "json"},
                         headers=hdr, timeout=30)
        if r.ok and int(r.json()["esearchresult"].get("count", 0)) > 0:
            return True
    except (requests.RequestException, ValueError, KeyError):
        pass
    key = os.environ.get("ELSEVIER_API_KEY")
    if key:
        try:
            r = requests.get("https://api.elsevier.com/content/search/scopus",
                             params={"query": f"DOI({doi})"},
                             headers={**hdr, "X-ELS-APIKey": key, "Accept": "application/json"},
                             timeout=30)
            if r.ok:
                return int(r.json()["search-results"]["opensearch:totalResults"]) > 0
        except (requests.RequestException, ValueError, KeyError):
            pass
    return False


def check(manuscript_dir: Path, offline: bool = False, cache_dir: Path | None = None,
          title_sources: list[Path] | None = None) -> list:
    manuscript_dir = Path(manuscript_dir)
    repo = manuscript_dir.resolve().parent
    cache_dir = Path(cache_dir) if cache_dir else repo / "referencias" / "cache"
    if title_sources is None:
        title_sources = [repo / "Artigos Revisão Qualificação" / "inventario_artigos.csv",
                         repo / "dados" / "extracao.csv"]
    issues, all_d, table_d = [], {}, {}

    for path in sorted(manuscript_dir.glob("[0-9][0-9]_*.md")):
        num = int(path.name[:2])
        if num == 0:
            issues += _check_front(path)
        elif 1 <= num <= 9:
            i, a, t = _check_body(path)
            issues += i
            for k, v in a.items():
                all_d.setdefault(k, v)
            for k, v in t.items():
                table_d.setdefault(k, v)

    titles = _load_titles(title_sources)
    for doi, (f, ln) in all_d.items():
        if offline and not (cache_dir / (quote(doi, safe="") + ".json")).exists():
            issues.append(Issue("WARNING", f, ln, f"{doi}: not in cache (offline)"))
            continue
        try:
            meta = resolve_doi(doi, cache_dir)
        except DoiNotFound:
            issues.append(Issue("ERROR", f, ln, f"{doi}: DOI not found in Crossref"))
            continue
        except requests.RequestException as e:
            issues.append(Issue("WARNING", f, ln, f"{doi}: Crossref lookup failed ({e})"))
            continue
        if doi in titles:
            cr = _clean((meta.get("title") or [""])[0])
            if _similarity(cr, titles[doi]) < TITLE_SIMILARITY:
                issues.append(Issue("ERROR", f, ln,
                                    f"{doi}: title mismatch (Crossref: {cr!r}; registered: {titles[doi]!r})"))
        if not offline and doi in table_d and not _indexed(doi):
            issues.append(Issue("WARNING", f, ln, f"{doi}: primary study not indexed in PubMed/Scopus"))
    return issues


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    offline = "--offline" in argv
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print("usage: check_manuscript.py MANUSCRIPT_DIR [--offline]", file=sys.stderr)
        return 2
    issues = check(Path(args[0]), offline=offline)
    for i in issues:
        print(f"{i.level}: {i.file}:{i.line}: {i.msg}")
    return 1 if any(i.level == "ERROR" for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
