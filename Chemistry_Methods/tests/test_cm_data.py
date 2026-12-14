import csv

import cm_data
from cm_data import is_target_main


def test_biofluid_has_66_studies(biofluid):
    assert len(biofluid) == 66
    assert biofluid["id"].is_unique


def test_target_main_count_is_37(biofluid):
    assert int(biofluid["alvo_principal"].sum()) == 37


def test_is_target_main_handles_qualifiers_and_roles():
    assert is_target_main("VaD(PSCI):principal")
    assert is_target_main("HD-pre:principal,HD:principal")
    assert not is_target_main("AD:principal,FTD:comparador")
    assert not is_target_main("outra:principal")


def test_layer_counts_match_jasms(biofluid):
    om = biofluid["omica"]
    assert om.str.contains("proteomica").sum() == 23
    assert om.str.contains("metabolomica").sum() == 34
    assert om.str.contains("lipidomica").sum() == 21


def test_append_log_creates_header_and_row(tmp_path, monkeypatch):
    p = tmp_path / "log.csv"
    monkeypatch.setattr(cm_data, "LOG", p)
    cm_data.append_log("T1", "d", "m", "a")
    cm_data.append_log("T2", "d2", "m2", "a2")
    raw = p.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(raw.decode("utf-8-sig").splitlines(), delimiter=";"))
    assert rows[0] == ["data", "task", "decisao", "motivo", "afeta"]
    assert len(rows) == 3 and rows[2][1] == "T2"
