"""DOI reference engine (TrAC style): Crossref lookup, citation numbering, formatting."""
import csv
import html
import json
import re
import time
from pathlib import Path
from urllib.parse import quote

import requests

USER_AGENT = "systematic-review-env/0.1"
CITE_GROUP = re.compile(r"\[([^\[\]\n]*)\]")
UNCLOSED = re.compile(r"\[\s*@[^\[\]\n]*(?=\n|$|\[)", re.M)
DOI_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/|doi:)", re.I)
EN_DASH = "–"


class DoiNotFound(Exception):
    pass


def _norm(doi: str) -> str:
    return DOI_PREFIX.sub("", doi.strip()).strip().lower()


def resolve_doi(doi: str, cache_dir: Path = Path("referencias/cache")) -> dict:
    doi = _norm(doi)
    cache_dir = Path(cache_dir)
    cache_file = cache_dir / (quote(doi, safe="") + ".json")
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))
    resp = requests.get(
        f"https://api.crossref.org/works/{quote(doi, safe='/')}",
        headers={"User-Agent": USER_AGENT},
        timeout=30,
    )
    if resp.status_code == 404:
        raise DoiNotFound(doi)
    resp.raise_for_status()
    meta = resp.json()["message"]
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return meta


def _fmt_numbers(nums):
    nums = sorted(set(nums))
    parts, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        if j - i >= 2:
            parts.append(f"{nums[i]}{EN_DASH}{nums[j]}")
        else:
            parts.extend(str(n) for n in nums[i:j + 1])
        i = j + 1
    return ",".join(parts)


def number_citations(text: str):
    order, index = [], {}
    m = UNCLOSED.search(text)
    if m:
        raise ValueError(f"Unclosed citation group: {m.group(0)!r}")

    def repl(m):
        items = [i.strip() for i in m.group(1).split(";")]
        if not any(i.startswith("@") for i in items):
            return m.group(0)  # not a citation group
        nums = []
        for item in items:
            if not item.startswith("@") or not item[1:].strip().lower().startswith("10."):
                raise ValueError(f"Malformed citation group: {m.group(0)!r}")
            doi = _norm(item[1:])
            if doi not in index:
                order.append(doi)
                index[doi] = len(order)
            nums.append(index[doi])
        return f"[{_fmt_numbers(nums)}]"

    return CITE_GROUP.sub(repl, text), order


def _clean(s: str) -> str:
    prev = None
    while prev != s:
        prev, s = s, html.unescape(s)
    return re.sub(r"<[^>]+>", "", s).strip()


def _initials(given: str) -> str:
    parts = re.split(r"[\s.\-]+", given.strip())
    return "".join(p[0].upper() + "." for p in parts if p)


def _author(a: dict) -> str:
    family = a.get("family") or a.get("name") or ""
    ini = _initials(a.get("given", ""))
    return f"{ini} {family}".strip()


# ---------------------------------------------------------------- journal abbreviations (R47)
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_OMIT = {"of", "the", "and", "for", "in", "on", "a", "an", "&", "de", "la", "et"}


def _alnum(w: str) -> str:
    return re.sub(r"[^0-9a-z]", "", w.lower())


def add_periods(abbr: str, full: str) -> str:
    """Add '.' to each abbreviation word that is a proper truncation of the full-title word
    it stands for (J -> J., Dis -> Dis.); whole words (Lancet, Brain, Alzheimers) get none."""
    words = [w for w in re.split(r"\s+", full.strip()) if _alnum(w)]
    out, i = [], 0
    for tok in abbr.split():
        t = _alnum(tok)
        j = i
        while j < len(words) and not _alnum(words[j]).startswith(t):
            j += 1
        if j < len(words) and t:
            out.append(tok + "." if len(t) < len(_alnum(words[j])) else tok)
            i = j + 1
        else:
            out.append(tok)
    return " ".join(out)


def looks_iso(abbr: str, full: str) -> bool:
    """Every abbreviation token is a (proper or full) prefix of a full-title word, in order."""
    words = [w for w in re.split(r"\s+", full.strip()) if _alnum(w)]
    i = 0
    for tok in abbr.split():
        t = _alnum(tok)
        if not t or not re.fullmatch(r"[A-Za-z']+\.?", tok):
            return False
        while i < len(words) and not _alnum(words[i]).startswith(t):
            i += 1
        if i >= len(words):
            return False
        i += 1
    return True


def load_overrides(path) -> dict:
    path = Path(path) if path else None
    if not path or not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as fh:
        return {r["full_title"].strip().lower(): r["abbreviation"].strip()
                for r in csv.DictReader(fh) if r.get("full_title") and r.get("abbreviation")}


def nlm_abbreviation(doi: str, cache_dir: Path = Path("referencias/cache")):
    """NLM journal abbreviation (esummary 'source') via the article's PMID; cached.
    Returns the abbreviation or None. Network errors raise (and are not cached)."""
    doi = _norm(doi)
    cache_file = Path(cache_dir) / "nlm" / (quote(doi, safe="") + ".json")
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8")).get("abbr")
    hdr = {"User-Agent": USER_AGENT}
    r = requests.get(f"{EUTILS}/esearch.fcgi", headers=hdr, timeout=30,
                     params={"db": "pubmed", "term": f"{doi}[AID]", "retmode": "json"})
    r.raise_for_status()
    ids = r.json()["esearchresult"].get("idlist", [])
    abbr = pmid = None
    if len(ids) == 1:
        pmid = ids[0]
        time.sleep(0.35)
        r = requests.get(f"{EUTILS}/esummary.fcgi", headers=hdr, timeout=30,
                         params={"db": "pubmed", "id": pmid, "retmode": "json"})
        r.raise_for_status()
        abbr = (r.json()["result"].get(pmid) or {}).get("source") or None
    time.sleep(0.35)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps({"pmid": pmid, "abbr": abbr}), encoding="utf-8")
    return abbr


def journal_abbreviation(meta: dict, cache_dir=Path("referencias/cache"), overrides=None,
                         use_nlm=True):
    """Return (abbreviation, source) with source in override/nlm/crossref/full."""
    full = _clean((meta.get("container-title") or [""])[0])
    if not full:
        return "", "full"
    if overrides and full.lower() in overrides:
        return overrides[full.lower()], "override"
    if len(full.split()) == 1:
        return full, "full"
    if use_nlm:
        try:
            nlm = nlm_abbreviation(meta["DOI"], cache_dir)
        except Exception:
            nlm = None
        if nlm:
            return add_periods(nlm, full), "nlm"
    short = _clean((meta.get("short-container-title") or [""])[0])
    if short and short.lower() != full.lower() and looks_iso(short, full):
        return add_periods(short, full), "crossref"
    return full, "full"


def format_reference(meta: dict, n: int, journal: str = None) -> str:
    authors = [_author(a) for a in meta.get("author", [])]
    authors = [a for a in authors if a]
    if len(authors) > 10:
        authors = authors[:10] + ["et al."]
    parts = [", ".join(authors)] if authors else []
    title = _clean((meta.get("title") or [""])[0])
    if meta.get("type") == "posted-content":
        title += " [preprint]"
    if title:
        parts.append(title)
    if journal is None:
        journal = (meta.get("short-container-title") or meta.get("container-title") or [""])[0]
    journal = _clean(journal)
    year = ((meta.get("issued") or {}).get("date-parts") or [[None]])[0][0]
    seg = " ".join(x for x in (journal, str(meta["volume"]) if meta.get("volume") else "",
                               f"({year})" if year else "") if x)
    loc = meta.get("page") or meta.get("article-number") or ""
    if loc:
        seg = f"{seg} {loc.replace('-', EN_DASH)}".strip()
    if seg:
        parts.append(seg)
    body = ", ".join(parts)
    return f"[{n}] {body}. https://doi.org/{meta['DOI']}."
