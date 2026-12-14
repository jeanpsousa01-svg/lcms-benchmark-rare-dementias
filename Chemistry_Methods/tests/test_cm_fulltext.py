import cm_fulltext
from cm_fulltext import full_text, list_supplementary


def test_list_supplementary_reads_jats():
    xml = '<article><body/><back><supplementary-material><media xlink:href="mmc1.docx" xmlns:xlink="http://www.w3.org/1999/xlink"><caption><p>Table S1</p></caption></media></supplementary-material></back></article>'
    assert list_supplementary(xml) == [{"href": "mmc1.docx", "caption": "Table S1"}]


def test_list_supplementary_empty():
    assert list_supplementary("<article><body/></article>") == []


def test_full_text_is_not_capped(monkeypatch):
    long = "<article><body><sec><title>Methods</title><p>" + "w " * 9000 + "</p></sec></body></article>"
    monkeypatch.setattr(cm_fulltext, "_pmc_xml", lambda rid: long)
    monkeypatch.setattr(cm_fulltext, "_source_of", lambda rid: "PMC")
    text, fonte = full_text("R0001")
    assert fonte == "PMC" and len(text.split()) >= 9000


def test_full_text_unavailable(monkeypatch):
    monkeypatch.setattr(cm_fulltext, "_pmc_xml", lambda rid: "")
    monkeypatch.setattr(cm_fulltext, "_source_of", lambda rid: "PMC")
    assert full_text("R0001") == ("", "indisponivel")


def test_full_text_includes_tables_and_discussion(monkeypatch):
    xml = ("<article><body><sec><title>Discussion</title><p>disc words here</p></sec>"
           "<sec><title>Methods</title><p>meth words</p></sec>"
           "<table-wrap><label>Table 1</label><table><tr><td>a</td><td>b</td></tr></table></table-wrap></body></article>")
    monkeypatch.setattr(cm_fulltext, "_pmc_xml", lambda rid: xml)
    monkeypatch.setattr(cm_fulltext, "_source_of", lambda rid: "PMC")
    text, _ = full_text("R0001")
    assert "disc words here" in text and "a | b" in text


def _pmc(monkeypatch, xml):
    monkeypatch.setattr(cm_fulltext, "_pmc_xml", lambda rid: xml)
    monkeypatch.setattr(cm_fulltext, "_source_of", lambda rid: "PMC")
    return full_text("R0001")[0]


def test_unclassified_section_kept(monkeypatch):
    xml = ("<article><body><sec><title>Introduction</title><p>intro words</p></sec>"
           "<sec><title>LC-MS analysis</title><p>column was C18</p></sec></body></article>")
    t = _pmc(monkeypatch, xml)
    assert "column was C18" in t and "LC-MS analysis" in t and "intro words" in t


def test_body_level_paragraph_and_nested_sections_kept(monkeypatch):
    xml = ("<article><body><p>loose para</p><sec><title>Methods</title>"
           "<sec><title>Sub</title><p>deep text</p></sec></sec></body></article>")
    t = _pmc(monkeypatch, xml)
    assert "loose para" in t and "deep text" in t


def test_table_footnote_and_floats_group_table(monkeypatch):
    xml = ("<article><body><sec><title>Methods</title><p>m</p>"
           "<table-wrap><label>Table 1</label><table><tr><td>a</td></tr></table>"
           "<table-wrap-foot><fn><p>CV below 15% in QC</p></fn></table-wrap-foot></table-wrap></sec></body>"
           "<floats-group><table-wrap><label>Table 2</label><table><tr><td>zz</td><td>yy</td></tr></table></table-wrap>"
           "</floats-group></article>")
    t = _pmc(monkeypatch, xml)
    assert "CV below 15% in QC" in t and "zz | yy" in t


def test_reflist_excluded_and_fig_caption_kept(monkeypatch):
    xml = ("<article><body><sec><title>Results</title><p>r</p>"
           "<fig><label>Figure 1</label><caption><p>QC plot caption</p></caption></fig></sec></body>"
           "<back><ref-list><ref><mixed-citation>Smith reference text</mixed-citation></ref></ref-list>"
           "<sec><title>Appendix</title><p>appendix words</p></sec></back></article>")
    t = _pmc(monkeypatch, xml)
    assert "Smith reference text" not in t and "QC plot caption" in t and "appendix words" in t


def test_malformed_xml_is_unavailable(monkeypatch):
    assert _pmc(monkeypatch, "<article><body>") == ""
    assert full_text("R0001")[1] == "indisponivel"


def test_si_from_sec_type_and_ext_link():
    xml = ('<article><body/><back><sec sec-type="supplementary-material"><title>Supp</title>'
           '<p><ext-link xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="https://x.org/get/file1">file</ext-link></p></sec>'
           '<p><ext-link xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="https://x.org/data.xlsx">Data S2</ext-link></p>'
           '<p><ext-link xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="https://x.org/page">site</ext-link></p>'
           '<ref-list><ref><ext-link xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="https://y.org/r.pdf">r</ext-link></ref></ref-list>'
           '</back></article>')
    hrefs = [d["href"] for d in list_supplementary(xml)]
    assert hrefs == ["https://x.org/get/file1", "https://x.org/data.xlsx"]
