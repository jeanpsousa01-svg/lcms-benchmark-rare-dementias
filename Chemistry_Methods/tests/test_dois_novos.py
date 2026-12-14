"""Offline checks of Chemistry_Methods/dados/dois_novos.csv (R28)."""
import csv
import json
import re
from datetime import date
from urllib.parse import quote

import pytest

import cm_check
from check_manuscript import TITLE_SIMILARITY, _similarity
from cm_data import CM, REPO
from conftest import NEEDS_CACHE

CSV = CM / "dados" / "dois_novos.csv"
COLS = ["doi", "titulo", "fonte", "consulta", "data", "uso"]
CACHE = REPO / "referencias" / "cache"


def _rows():
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def test_file_and_columns():
    assert CSV.exists()
    assert CSV.read_bytes().startswith(b"\xef\xbb\xbf")
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        assert next(csv.reader(f, delimiter=";")) == COLS
    assert _rows()


def test_cells_nonempty_and_fields():
    for r in _rows():
        assert None not in r.values(), r
        for c in COLS:
            assert (r[c] or "").strip(), (r["doi"], c)
        assert r["fonte"] in {"PubMed", "Scopus"}, r["doi"]
        date.fromisoformat(r["data"])


def test_doi_canonical_unique():
    dois = [r["doi"] for r in _rows()]
    for d in dois:
        assert d == d.strip().lower() and not d.startswith(("http", "doi:")), d
        assert re.match(r"^10\.\d{4,9}/\S+$", d), d
    assert len(dois) == len(set(dois))


def test_not_in_other_sources():
    others = {}
    for path, fonte in cm_check._sources():
        if fonte == "dois_novos" or not path.exists():
            continue
        with path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f, delimiter=";"):
                others[(row.get("doi") or "").strip().lower()] = fonte
    for r in _rows():
        assert r["doi"] not in others, f"{r['doi']} ja em {others.get(r['doi'])}"


@NEEDS_CACHE
@pytest.mark.parametrize("row", _rows(), ids=lambda r: r["doi"])
def test_crossref_cache_title(row):
    f = CACHE / (quote(row["doi"], safe="") + ".json")
    assert f.exists(), f"sem cache Crossref para {row['doi']} (rode refs.resolve_doi)"
    meta = json.loads(f.read_text(encoding="utf-8"))
    title = (meta.get("title") or [""])[0]
    assert _similarity(title, row["titulo"]) >= TITLE_SIMILARITY, (row["doi"], title)
