import pytest

import cm_check
from cm_check import check, recycled_spans, valid_dois
from conftest import NEEDS_JASMS


@pytest.fixture(autouse=True)
def fake_crossref(monkeypatch):
    def fake(doi, cache_dir=None):
        entry = valid_dois().get(doi)
        return {"title": [entry[0] if entry and entry[0] else "x"]}

    monkeypatch.setattr(cm_check, "resolve_doi", fake)


def test_unknown_doi_is_error(ms):
    assert any(i.level == "ERROR" and "10.9999/fake" in i.msg for i in check(ms(body="X [@10.9999/fake].")))


@NEEDS_JASMS
def test_doi_url_form_is_normalized(ms, known_doi):
    issues = check(ms(body=f"X [@https://doi.org/{known_doi.upper()}]."))
    assert not [i for i in issues if i.level == "ERROR"]


def test_citation_in_abstract_is_error(ms, known_doi):
    assert any("abstract" in i.msg.lower() for i in check(ms(abstract=f"Text [@{known_doi}].")))


def test_ga_text_limits(ms):
    issues = check(ms(ga_text=" ".join(["word"] * 51)))
    assert any("graphical abstract" in i.msg.lower() for i in issues)


def test_keywords_alphabetical_and_max_five(ms):
    assert any("keyword" in i.msg.lower() for i in check(ms(keywords=["Lipidomics", "Benchmarking"])))


def test_forbidden_title_start(ms):
    assert any("title" in i.msg.lower() for i in check(ms(title="Recent Advances in LC-MS")))


def test_recycled_span_detected():
    ref = "the most reproducible signals came from workflows that carried discovery through to targeted assays"
    assert recycled_spans("Here " + ref + " again.", ref, n=12)


@NEEDS_JASMS
def test_pending_marker_is_warning_only(ms):
    issues = check(ms(body="[PENDENTE AUTOR: ORCID]"))
    assert any(i.level == "WARNING" for i in issues) and not any(i.level == "ERROR" for i in issues)


def test_display_item_count(ms):
    assert any("display" in i.msg.lower() for i in check(ms(display_items=2)))


@NEEDS_JASMS
def test_offline_uncached_is_warning(ms, known_doi, monkeypatch):
    monkeypatch.setattr(cm_check, "_cached", lambda doi: False)
    issues = check(ms(body=f"X [@{known_doi}]."), offline=True)
    assert not [i for i in issues if i.level == "ERROR"]
    assert any(i.level == "WARNING" and "offline" in i.msg for i in issues)


def test_title_mismatch_is_error(ms, known_doi, monkeypatch):
    monkeypatch.setattr(cm_check, "resolve_doi", lambda d, c=None: {"title": ["Completely unrelated zebra migration"]})
    if not valid_dois()[known_doi.lower()][0]:
        pytest.skip("known doi has no registered title")
    assert any("mismatch" in i.msg for i in check(ms(body=f"X [@{known_doi}].")))


REF = "the most reproducible signals came from workflows that carried discovery through to targeted assays"


def test_recycled_span_with_citation_inside():
    text = "the most reproducible signals [@10.1/x] came from workflows [3] that carried discovery through to targeted assays"
    assert recycled_spans(text, REF, n=12)


def test_glued_reference_numbers_stripped_in_reference():
    ref = "as shown by Parker et al.12 the most reproducible signals came from workflows that carried discovery"
    text = "as shown by Parker et al the most reproducible signals came from workflows that carried discovery"
    assert recycled_spans(text, ref, n=12)


def test_ordinary_numbers_not_stripped():
    assert "12" in cm_check._tokens("level 12 of")


def test_no_cross_paragraph_shingles():
    ref = "alpha beta gamma delta epsilon zeta\neta theta iota kappa lambda mu"
    assert not recycled_spans("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu", ref, n=12)


def test_hard_wrapped_paragraph_detected(ms, monkeypatch):
    monkeypatch.setattr(cm_check, "_jasms_text", lambda: REF)
    wrapped = "Here the most reproducible signals came\nfrom workflows that carried discovery\nthrough to targeted assays."
    assert any("Recycled" in i.msg for i in check(ms(body=wrapped)))


def test_check_flags_recycled_text_end_to_end(ms, monkeypatch):
    monkeypatch.setattr(cm_check, "_jasms_text", lambda: REF)
    issues = check(ms(body=REF + "."))
    assert any(i.level == "ERROR" and "Recycled" in i.msg for i in issues)


def test_missing_jasms_is_error(ms, monkeypatch):
    def boom():
        raise RuntimeError("gone")

    monkeypatch.setattr(cm_check, "_jasms_text", boom)
    assert any(i.level == "ERROR" and "Recycling" in i.msg for i in check(ms()))


def test_citation_extraction_calls_resolver(ms, known_doi, monkeypatch):
    calls = []
    monkeypatch.setattr(cm_check, "resolve_doi", lambda d, c=None: calls.append(d) or {"title": ["x"]})
    check(ms(body=f"X [@https://doi.org/{known_doi.upper()}]."))
    assert calls == [known_doi.lower()]


@NEEDS_JASMS
def test_grouped_citation_with_unknown(ms, known_doi):
    issues = check(ms(body=f"X [@{known_doi}; @10.9999/fake]."))
    errs = [i for i in issues if i.level == "ERROR"]
    assert len(errs) == 1 and "10.9999/fake" in errs[0].msg


def test_unclosed_citation_is_error(ms):
    issues = check(ms(body="Line one.\n\nX [@10.1/x and more."))
    assert any(i.level == "ERROR" and "Unclosed" in i.msg and i.line == 5 for i in issues)


@pytest.mark.parametrize("section", ["Title", "Abstract", "Keywords", "Graphical Abstract Text"])
def test_missing_front_section_is_error(ms, section):
    d = ms()
    front = d / "00_front.md"
    txt = front.read_text(encoding="utf-8").replace(f"## {section}", "## Other")
    front.write_text(txt, encoding="utf-8")
    assert any(i.level == "ERROR" and "Missing" in i.msg for i in check(d))


@NEEDS_JASMS
def test_corrupt_cache_is_warning(ms, known_doi, monkeypatch):
    def bad(d, c=None):
        raise ValueError("bad json")

    monkeypatch.setattr(cm_check, "resolve_doi", bad)
    issues = check(ms(body=f"X [@{known_doi}]."))
    assert any(i.level == "WARNING" and known_doi.lower() in i.msg for i in issues)
    assert not [i for i in issues if i.level == "ERROR"]
