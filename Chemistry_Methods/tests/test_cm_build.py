import glob
import os
from urllib.parse import unquote

import docx
import pytest
import requests
from docx.oxml.ns import qn

import cm_build
from cm_build import (build, format_reference_chicago, initials, superscript_after_punct,
                      three_line_tables)
from cm_check import valid_dois
from cm_data import REPO


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network access in test")

    monkeypatch.setattr(requests, "get", boom)
    monkeypatch.setattr(requests.sessions.Session, "request", boom)


def _cached_valid_dois():
    valid = valid_dois()
    cached = [unquote(os.path.basename(f)[:-5])
              for f in sorted(glob.glob(str(REPO / "referencias" / "cache" / "*.json")))]
    return [d for d in cached if d in valid and valid[d][0]]


@pytest.fixture
def cdoi():
    dois = _cached_valid_dois()
    if not dois:
        pytest.skip("needs the Crossref metadata cache (not distributed: referencias/cache)")
    return dois[0]


@pytest.fixture
def cdoi2():
    dois = _cached_valid_dois()
    if len(dois) < 2:
        pytest.skip("needs the Crossref metadata cache (not distributed: referencias/cache)")
    return dois[1]


def _author(g, f):
    return {"given": g, "family": f}


@pytest.fixture
def meta7():
    names = [("Hesham", "Hussein"), ("Ahmed", "Damdam"), ("Lei", "Ren"), ("Four", "Fo"),
             ("Fif", "Fi"), ("Six", "Si"), ("Sev", "Se")]
    return {"DOI": "10.1002/aisy.202300168", "type": "journal-article",
            "author": [_author(g, f) for g, f in names],
            "title": ["Actuation of Mobile Microbots: A Review"],
            "container-title": ["Advanced Intelligent Systems"], "volume": "5", "issue": "9",
            "issued": {"date-parts": [[2023]]}, "article-number": "2300168"}


@pytest.fixture
def meta2():
    return {"DOI": "10.1093/brain/awaa123", "type": "journal-article",
            "author": [_author("Alexander G.", "Murley"), _author("James B.", "Rowe")],
            "title": ["Neuroimaging in Frontotemporal Dementia"],
            "container-title": ["Brain"], "volume": "267",
            "issued": {"date-parts": [[2020]]}, "page": "2228-2238"}


@pytest.fixture
def sample_ms(ms, cdoi):
    def make(body=None, extra_display=True, **kw):
        d = ms(body=body if body is not None else f"Binds [@{cdoi}].", **kw)
        if extra_display:
            with (d / "02_display.md").open("a", encoding="utf-8") as f:
                f.write("\n**Table 1.** A table.\n\n| Study | n |\n|---|---|\n| A | 10 |\n| B | 20 |\n")
        return d

    return make


def table_border_names(tbl):
    b = tbl._tbl.tblPr.find(qn("w:tblBorders"))
    return {c.tag.split("}")[1] for c in b if c.get(qn("w:val")) not in ("nil", "none")}


def header_row_has_bottom_border(tbl):
    for cell in tbl.rows[0].cells:
        tcb = cell._tc.tcPr.find(qn("w:tcBorders"))
        if tcb is None or tcb.find(qn("w:bottom")) is None:
            return False
    return True


# ---------------------------------------------------------------- reference format
def test_initials():
    assert initials("Anna Grace") == "A. G."
    assert initials("Jean-Paul") == "J. P."


def test_chicago_more_than_six_authors(meta7):
    assert format_reference_chicago(meta7, 1) == (
        '[1] H. Hussein, A. Damdam, L. Ren, et al., “Actuation of Mobile Microbots: A Review,” '
        '*Advanced Intelligent Systems* 5, no. 9 (2023): 2300168. https://doi.org/10.1002/aisy.202300168.')


def test_chicago_two_authors_no_issue(meta2):
    assert format_reference_chicago(meta2, 4).startswith('[4] A. G. Murley and J. B. Rowe, “')
    assert ' 267 (2020): 2228–2238. https://doi.org/' in format_reference_chicago(meta2, 4)


def test_chicago_exactly_six_authors(meta7):
    meta7["author"] = meta7["author"][:6]
    ref = format_reference_chicago(meta7, 2)
    assert ref.startswith("[2] H. Hussein, A. Damdam, L. Ren, F. Fo, F. Fi, and S. Si, “")
    assert "et al." not in ref


def test_chicago_no_volume(meta7):
    del meta7["volume"], meta7["issue"]
    assert "*Advanced Intelligent Systems* (2023): 2300168." in format_reference_chicago(meta7, 1)


def test_chicago_no_pages_nor_article_number(meta2):
    del meta2["page"]
    assert "*Brain* 267 (2020). https://doi.org/" in format_reference_chicago(meta2, 1)


def test_chicago_preprint(meta7):
    meta7["type"] = "posted-content"
    assert "Review [preprint],” *" in format_reference_chicago(meta7, 1)


def test_chicago_preprint_names_server_when_no_journal(meta7):
    """M15: preprint sem container-title usa o servidor (institution) no lugar da revista."""
    meta7.update({"type": "posted-content", "container-title": [], "institution": [{"name": "Research Square"}]})
    for k in ("volume", "issue", "page", "article-number"):
        meta7.pop(k, None)
    ref = format_reference_chicago(meta7, 1)
    assert "[preprint],” *Research Square* (" in ref


def test_chicago_markdown_chars_escaped(meta2):
    meta2["title"] = ["A_b *star* [x]"]
    assert "“A\\_b \\*star\\* \\[x\\],”" in format_reference_chicago(meta2, 1)


# ---------------------------------------------------------------- superscript
def test_superscript_after_punctuation():
    assert superscript_after_punct("binds [1]. Then [2–4], and [5]") == "binds.^[1]^ Then,^[2–4]^ and ^[5]^"


def test_superscript_comma_list_and_end():
    assert superscript_after_punct("a [1,3–5]") == "a ^[1,3–5]^"
    assert superscript_after_punct("a [1];") == "a;^[1]^"


def test_superscript_leaves_non_numeric_brackets():
    assert superscript_after_punct("note [a] and [b].") == "note [a] and [b]."


# ---------------------------------------------------------------- build
def test_three_line_tables(sample_ms, tmp_path):
    out = build(sample_ms(), tmp_path / "o.docx", offline=True)["docx"]
    tbl = docx.Document(out).tables[0]
    assert table_border_names(tbl) == {"top", "bottom"} and header_row_has_bottom_border(tbl)


def test_three_line_tables_standalone(sample_ms, tmp_path):
    out = build(sample_ms(), tmp_path / "o.docx", offline=True)["docx"]
    three_line_tables(out)  # idempotent
    assert table_border_names(docx.Document(out).tables[0]) == {"top", "bottom"}


def test_build_aborts_on_checker_error(sample_ms, tmp_path):
    with pytest.raises(RuntimeError, match="ERROR"):
        build(sample_ms(body="X [@10.9999/fake]."), tmp_path / "o.docx", offline=True)


def test_build_numbers_refs_and_superscripts(sample_ms, tmp_path, cdoi):
    res = build(sample_ms(), tmp_path / "o.docx", offline=True)
    assert res["n_refs"] == 1 and res["docx"].exists()
    d = docx.Document(res["docx"])
    texts = [p.text for p in d.paragraphs]
    assert any(t.startswith("[1] ") and f"https://doi.org/{cdoi}" in t for t in texts)
    sup = [r.text for p in d.paragraphs for r in p.runs if r.font.superscript]
    assert "[1]" in sup


def test_html_comment_citation_is_stripped(sample_ms, tmp_path, cdoi):
    body = f"A <!-- [@10.9999/fake] note --> B [@{cdoi}]."
    res = build(sample_ms(body=body), tmp_path / "o.docx", offline=True)
    assert res["n_refs"] == 1
    full = "\n".join(p.text for p in docx.Document(res["docx"]).paragraphs)
    assert "fake" not in full and "note" not in full


def test_extra_dois_appended_after_main(sample_ms, tmp_path, cdoi, cdoi2):
    res = build(sample_ms(), tmp_path / "o.docx", [cdoi2], offline=True)
    assert res["n_refs"] == 2
    texts = [p.text for p in docx.Document(res["docx"]).paragraphs]
    r1 = next(t for t in texts if t.startswith("[1] "))
    r2 = next(t for t in texts if t.startswith("[2] "))
    assert cdoi in r1 and cdoi2 in r2


def test_extra_doi_not_in_cache_offline(sample_ms, tmp_path, cdoi):
    with pytest.raises(RuntimeError, match="10.1000/not-cached"):
        build(sample_ms(), tmp_path / "o.docx", ["10.1000/not-cached"], offline=True)


def test_missing_figure_gives_placeholder_and_warning(sample_ms, tmp_path):
    res = build(sample_ms(), tmp_path / "o.docx", offline=True)
    texts = [p.text for p in docx.Document(res["docx"]).paragraphs]
    assert "[Figure 1: file missing]" in texts
    assert any("Figure 1" in w for w in res["warnings"])
    assert any("Graphical abstract" in w for w in res["warnings"])


def test_figures_embedded_with_widths(sample_ms, tmp_path):
    from PIL import Image

    d = sample_ms()
    figs = d.parent / "figuras"
    figs.mkdir()
    for name in ("Fig1_a.png", "Fig2_b_1col.png", "Fig4_c.png", "GA.png"):
        Image.new("RGB", (100, 50), "white").save(figs / name)
    res = build(d, tmp_path / "o.docx", offline=True)
    shapes = docx.Document(res["docx"]).inline_shapes
    widths = sorted(round(s.width.cm, 1) for s in shapes)
    tw = cm_build.text_width_cm()
    assert tw == 16.0 and widths == [5.5, 8.4, 8.4, tw]
    assert not any("Figure 1:" in w or "Figure 2" in w or "Figure 4" in w or "Graphical" in w
                   for w in res["warnings"])
    assert any("Figure 3" in w for w in res["warnings"])


def test_graphical_abstract_on_last_page(sample_ms, tmp_path):
    res = build(sample_ms(ga_text="Last words here."), tmp_path / "o.docx", offline=True)
    d = docx.Document(res["docx"])
    assert d.paragraphs[-1].text == "Last words here."
    assert 'w:type="page"' in "".join(p._p.xml for p in d.paragraphs[-4:])


def test_reference_doc_style():
    d = docx.Document(str(cm_build.REFERENCE_DOC))
    assert d.styles["Normal"].font.name == "Arial" and d.styles["Normal"].font.size.pt == 10
    s = d.sections[0]
    assert round(s.left_margin.cm, 1) == 2.5 and round(s.top_margin.cm, 1) == 2.5


def test_extra_doi_outside_valid_sources_blocks(sample_ms, tmp_path):
    with pytest.raises(RuntimeError, match="10.9999/fake"):
        build(sample_ms(), tmp_path / "o.docx", ["https://doi.org/10.9999/FAKE"], offline=True)


# ---------------------------------------------------------------- main
@pytest.fixture
def cm_tmp(tmp_path, monkeypatch):
    root = tmp_path / "cmroot"
    root.mkdir()
    monkeypatch.setattr(cm_build, "CM", root)
    return root


def test_main_bad_doi_returns_1(sample_ms, cm_tmp, capsys):
    d = sample_ms(body="X [@10.9999/fake].")
    assert cm_build.main(["--ms", str(d), "--offline", "--date", "2026-01-02"]) == 1
    assert "10.9999/fake" in capsys.readouterr().out
    assert not (cm_tmp / "saida").exists()


def test_main_success_names_output(sample_ms, cm_tmp):
    d = sample_ms()
    assert cm_build.main(["--ms", str(d), "--offline", "--date", "2026-01-02"]) == 0
    assert (cm_tmp / "saida" / "manuscrito_ChemMethods_2026-01-02.docx").exists()


def test_main_default_ms_dir_and_date(sample_ms, cm_tmp):
    import datetime

    d = sample_ms()
    d.rename(cm_tmp / "manuscrito")
    assert cm_build.main(["--offline"]) == 0
    today = datetime.date.today().isoformat()
    assert (cm_tmp / "saida" / f"manuscrito_ChemMethods_{today}.docx").exists()


def test_main_catches_build_runtime_error(sample_ms, cm_tmp, monkeypatch, capsys):
    def boom(*a, **k):
        raise RuntimeError("ERROR: boom")

    monkeypatch.setattr(cm_build, "build", boom)
    assert cm_build.main(["--ms", str(sample_ms()), "--offline"]) == 1
    assert "boom" in capsys.readouterr().out


# ---------------------------------------------------------------- Task 16: JSON summary, SI, keywords
def _json_out(capsys):
    import json

    out = capsys.readouterr().out.strip().splitlines()
    return json.loads(out[-1])


def test_main_prints_json_summary(sample_ms, cm_tmp, capsys):
    assert cm_build.main(["--ms", str(sample_ms()), "--offline", "--date", "2026-01-02"]) == 0
    res = _json_out(capsys)
    assert res["n_referencias"] == 1 and res["display_items"] == 6
    assert res["nao_resolvidos"] == [] and res["palavras_total"] > 0
    assert res["si_docx"] is None


def test_build_reports_words_and_display_items(sample_ms, tmp_path):
    res = build(sample_ms(), tmp_path / "o.docx", offline=True)
    d = docx.Document(res["docx"])
    words = sum(len(p.text.split()) for p in d.paragraphs)
    assert res["display_items"] == 6 and res["palavras_total"] >= words


def test_main_builds_si_and_appends_si_only_refs(sample_ms, cm_tmp, capsys, cdoi, cdoi2):
    si = cm_tmp / "si"
    si.mkdir()
    (si / "S0_toc.md").write_text("# Supporting Information\n\n## Contents\n", encoding="utf-8")
    (si / "S1_a.md").write_text(f"Main [@{cdoi}] and SI-only [@{cdoi2}].\n", encoding="utf-8")
    assert cm_build.main(["--ms", str(sample_ms()), "--offline", "--date", "2026-01-02"]) == 0
    res = _json_out(capsys)
    assert res["n_referencias"] == 2 and res["dois_so_si"] == [cdoi2]
    si_docx = cm_tmp / "saida" / "SI_2026-01-02.docx"
    assert si_docx.exists() and res["si_docx"] == str(si_docx)
    texts = [p.text for p in docx.Document(cm_tmp / "saida" / "manuscrito_ChemMethods_2026-01-02.docx").paragraphs]
    assert any(t.startswith("[2] ") and cdoi2 in t for t in texts)
    si_text = "\n".join(p.text for p in docx.Document(si_docx).paragraphs)
    assert "Main [1] and SI-only.[2]" in si_text


def test_main_unresolved_lists_uncached_offline_warnings(sample_ms, cm_tmp, capsys, monkeypatch):
    import cm_check

    real = cm_check.check

    def fake(ms_dir, offline=False):
        return real(ms_dir, offline) + [cm_check.Issue("WARNING", "01_body.md", 1,
                                                       "10.1/x: not in cache (offline)")]

    monkeypatch.setattr(cm_check, "check", fake)
    monkeypatch.setattr(cm_build, "_meta", lambda doi, offline: {"DOI": doi, "title": ["T"]})
    assert cm_build.main(["--ms", str(sample_ms()), "--offline"]) == 0
    assert _json_out(capsys)["nao_resolvidos"] == ["10.1/x"]


def test_keywords_placeholder_moves_keywords_to_back_matter(sample_ms, tmp_path):
    d = sample_ms()
    (d / "10_back.md").write_text("# Data Availability\n\nData here.\n\n{{keywords}}\n", encoding="utf-8")
    res = build(d, tmp_path / "o.docx", offline=True)
    texts = [p.text for p in docx.Document(res["docx"]).paragraphs]
    kw = [i for i, t in enumerate(texts) if t.startswith("Keywords:")]
    assert len(kw) == 1 and kw[0] > texts.index("Data here.")
    assert texts[kw[0]] == "Keywords: Benchmarking; Lipidomics"
    assert not any("{{keywords}}" in t for t in texts)


# ---------------------------------------------------------------- --out / --lang (versao traduzida)
def _pt_ms(sample_ms):
    d = sample_ms(abstract=" ".join(["palavra"] * 230))
    caps = "\n\n".join(f"**Figura {i}.** Legenda {i}." for i in range(1, 6))
    (d / "02_display.md").write_text(caps + "\n\n**Tabela 1.** Uma tabela.\n\n| Estudo | n |\n|---|---|\n| A | 10 |\n",
                                     encoding="utf-8")
    return d


def test_lang_pt_headings_captions_and_limits_as_warnings(sample_ms, tmp_path):
    d = _pt_ms(sample_ms)
    with pytest.raises(RuntimeError, match="Abstract has 230 words"):
        build(d, tmp_path / "en.docx", offline=True)
    res = build(d, tmp_path / "pt.docx", offline=True, lang="pt")
    texts = [p.text for p in docx.Document(res["docx"]).paragraphs]
    assert "Resumo" in texts and "Referências" in texts and "Abstract" not in texts
    assert any(t.startswith("Palavras-chave: ") for t in texts)
    assert res["display_items"] == 6 and any("Abstract has 230 words" in w for w in res["warnings"])
    assert "[Figure 1: file missing]" in texts  # legenda "Figura n." recebe a figura


def test_main_out_writes_only_given_path_and_keeps_si_numbering(sample_ms, cm_tmp, capsys, cdoi, cdoi2):
    si = cm_tmp / "si"
    si.mkdir()
    (si / "S0_toc.md").write_text("# Supporting Information\n\n## Contents\n", encoding="utf-8")
    (si / "S1_a.md").write_text(f"Main [@{cdoi}] and SI-only [@{cdoi2}].\n", encoding="utf-8")
    out = cm_tmp / "outra" / "pt.docx"
    assert cm_build.main(["--ms", str(_pt_ms(sample_ms)), "--offline", "--date", "2026-01-02",
                          "--out", str(out), "--lang", "pt"]) == 0
    res = _json_out(capsys)
    assert out.exists() and res["docx"] == str(out) and res["si_docx"] is None
    assert res["n_referencias"] == 2 and res["dois_so_si"] == [cdoi2]
    assert not (cm_tmp / "saida").exists()


def test_main_default_lang_still_blocks_journal_limits(sample_ms, cm_tmp, capsys):
    assert cm_build.main(["--ms", str(_pt_ms(sample_ms)), "--offline"]) == 1
    assert "ERROR: 00_front.md" in capsys.readouterr().out
