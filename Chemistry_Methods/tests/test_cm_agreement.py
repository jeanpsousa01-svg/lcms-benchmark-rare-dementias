import openpyxl
import pandas as pd
import pytest
from sklearn.metrics import cohen_kappa_score

import cm_agreement
from cm_agreement import SEED, draw_sample, kappa, write_blind_sheet
from cm_scoring import METRICS


def test_sample_is_stratified_and_reproducible(workflows_fixture):
    s1, s2 = draw_sample(workflows_fixture), draw_sample(workflows_fixture)
    assert s1["wf_id"].tolist() == s2["wf_id"].tolist()
    assert s1.groupby("camada").size().min() >= 3


def test_blind_sheet_has_no_script_scores(tmp_path, workflows_fixture, biofluid):
    write_blind_sheet(draw_sample(workflows_fixture), biofluid, tmp_path / "d.xlsx")
    ws = openpyxl.load_workbook(tmp_path / "d.xlsx").active
    assert all(c.value in (None, "") for row in ws.iter_rows(min_row=2, min_col=8, max_col=13) for c in row)


def test_perfect_agreement():
    r = kappa([0, 1, 2, 3, 2], [0, 1, 2, 3, 2])
    assert r["kappa"] == pytest.approx(1.0) and r["status"] == "ok"


def test_quadratic_weights_known_value():
    r = kappa([0, 1, 2, 3], [0, 2, 2, 3])
    assert r["kappa"] == pytest.approx(cohen_kappa_score([0, 1, 2, 3], [0, 2, 2, 3], weights="quadratic"))


def test_nr_pairs_excluded_and_reported():
    r = kappa([3, "NR", 2, 1], [3, "NR", 2, "NR"])
    assert r["n_pares"] == 2 and r["concord_nr_pct"] == pytest.approx(75.0)


def test_constant_scores_are_undefined_not_one():
    r = kappa([2, 2, 2], [2, 2, 2])
    assert r["status"] == "indefinido" and r["kappa"] is None and r["concord_pct"] == 100.0


# ---- extras (R41 e normalizacao) ----
def test_kappa_normalizes_strings_and_ints():
    r = kappa([0, "1", 2.0, 3, "NR"], ["0", 1, 2, "3", " nr "])
    assert r["n_pares"] == 4 and r["kappa"] == pytest.approx(1.0) and r["concord_nr_pct"] == 100.0


def test_kappa_empty_cell_raises():
    with pytest.raises(ValueError):
        kappa([1, None], [1, 2])
    with pytest.raises(ValueError):
        kappa([1, 2], [1, ""])


def test_kappa_too_few_pairs_is_undefined():
    r = kappa([1, "FI"], [1, 2])
    assert r["n_pares"] == 1 and r["status"] == "indefinido" and r["ci_low"] is None


def test_sample_proportional_min3_and_total(workflows_fixture):
    s = draw_sample(workflows_fixture, frac=0.5)
    assert len(s) == 9 and set(s["wf_id"]) <= set(workflows_fixture["wf_id"])  # round(0.5*12)=6 sobe a 9 pelo minimo
    assert (s.groupby("camada").size() == 3).all()


def test_blind_sheet_structure(tmp_path, workflows_fixture, biofluid):
    sample = draw_sample(workflows_fixture)
    rx = pd.DataFrame({"volume_uL": "FI", "jejum": "FI", "fdr": "NR"}, index=sample["id"].unique())
    p = tmp_path / "d.xlsx"
    write_blind_sheet(sample, biofluid, p, rx=rx)
    wb = openpyxl.load_workbook(p)
    assert wb.sheetnames == ["pontuacao", "regras", "instrucoes"]
    ws = wb["pontuacao"]
    head = [c.value for c in ws[1]]
    assert head == ["wf_id", "doi", "primeiro_autor", "ano", "camada", "tipo", "texto_integral",
                    *METRICS, "fonte_pendente"]
    first = [c.value for c in ws[2]]
    assert first[0] == sample.iloc[0]["wf_id"]
    assert ws["G2"].hyperlink.target == "https://doi.org/" + first[1]
    assert ws["N2"].value == "FI: volume_uL, jejum"
    assert "H2:M" in str(ws.data_validations.dataValidation[0].sqref)
    assert ws.data_validations.dataValidation[0].formula1 == '"0,1,2,3,NR,FI"'
    assert wb["regras"].max_row > 20
    assert "escores.csv" in " ".join(str(r[0].value) for r in wb["instrucoes"].iter_rows())
    assert all(s.sheet_state == "visible" for s in wb.worksheets)


def test_blind_sheet_never_contains_script_scores(tmp_path, workflows_fixture, biofluid):
    # a planilha cega nao pode ter nenhum wf_id fora da aba de pontuacao, nem valores de escore
    p = tmp_path / "d.xlsx"
    write_blind_sheet(draw_sample(workflows_fixture), biofluid, p)
    wb = openpyxl.load_workbook(p)
    for name in ("regras", "instrucoes"):
        text = " ".join(str(c.value) for row in wb[name].iter_rows() for c in row if c.value is not None)
        assert not any(w in text for w in workflows_fixture["wf_id"])


def _filled_sheet(path, wf_ids, values):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["wf_id", "doi", "primeiro_autor", "ano", "camada", "tipo", "texto_integral", *METRICS, "fonte_pendente"])
    for wf, vals in zip(wf_ids, values):
        ws.append([wf, "", "", "", "", "", "", *vals, ""])
    wb.save(path)


def _escores(path, rows):
    pd.DataFrame(rows, columns=["wf_id", *METRICS, "completude"]).to_csv(
        path, sep=";", index=False, encoding="utf-8-sig")


def _patch(monkeypatch, tmp_path):
    for attr, name in (("SHEET_PATH", "d.xlsx"), ("ESCORES_PATH", "escores.csv"), ("CONC_PATH", "conc.csv"),
                       ("BLIND_PATH", "cega.csv"), ("CONC_CONSENSO_PATH", "conc_consenso.csv")):
        monkeypatch.setattr(cm_agreement, attr, tmp_path / name)
    return tmp_path


def test_kappa_subcommand_writes_concordancia(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path)
    ids = ["A-1", "A-2", "A-3", "A-4"]
    _filled_sheet(tmp_path / "d.xlsx", ids, [(0, "1", 2, 3, "NR", 2), (1, 1, 2, 3, "FI", 2), (2, 1, 2, 3, 3, 2), (3, 1, 2, 3, 3, 2)])
    _escores(tmp_path / "escores.csv", [[w, i, 1, 2, 3, 3, 2, 0.5] for i, w in enumerate(ids)])
    assert cm_agreement.main(["kappa", "--fonte", "consenso"]) == 0
    assert not (tmp_path / "conc.csv").exists()
    out = pd.read_csv(tmp_path / "conc_consenso.csv", sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    assert list(out.columns) == ["metrica", "kappa", "ci_low", "ci_high", "n_pares", "concord_pct", "concord_nr_pct", "status",
                                 "n_boot_validos"]
    assert list(out["metrica"]) == list(METRICS)
    assert out.loc[out["metrica"] == "cobertura", "kappa"].iloc[0] != ""
    assert out.loc[out["metrica"] == "economia_amostra", "n_pares"].iloc[0] == "2"


def test_kappa_subcommand_rejects_incomplete_sheet(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path)
    _escores(tmp_path / "escores.csv", [["A-1", 1, 1, 1, 1, 1, 1, 0.5], ["A-2", 2, 2, 2, 2, 2, 2, 0.5]])
    _filled_sheet(tmp_path / "d.xlsx", ["A-1", "A-2"], [(1, 1, 1, 1, 1, 1), (2, None, 2, 2, 2, 2)])
    with pytest.raises(ValueError, match=r"A-2.*identificacao"):
        cm_agreement.main(["kappa", "--fonte", "consenso"])
    assert not (tmp_path / "conc_consenso.csv").exists()


def _blind_csv(path, wf_ids, values):
    pd.DataFrame([[w, *v] for w, v in zip(wf_ids, values)], columns=["wf_id", *METRICS]).to_csv(
        path, sep=";", index=False, encoding="utf-8-sig")


def test_kappa_default_source_is_blind_csv(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path)
    ids = ["A-1", "A-2", "A-3", "A-4"]
    _blind_csv(tmp_path / "cega.csv", ids, [(0, 1, 2, 3, "NR", 2), (1, 1, 2, 3, "FI", 2), (2, 1, 2, 3, 3, 2), (3, 1, 2, 3, 3, 2)])
    _escores(tmp_path / "escores.csv", [[w, i, 1, 2, 3, 3, 2, 0.5] for i, w in enumerate(ids)])
    assert cm_agreement.main(["kappa"]) == 0
    out = pd.read_csv(tmp_path / "conc.csv", sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    assert list(out["metrica"]) == list(METRICS)
    assert out.loc[out["metrica"] == "economia_amostra", "n_pares"].iloc[0] == "2"
    assert not (tmp_path / "conc_consenso.csv").exists()


def test_kappa_consenso_source_writes_consenso_file(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path)
    ids = ["A-1", "A-2", "A-3"]
    rows = [(0, 1, 2, 3, 3, 2), (1, 1, 2, 3, 3, 2), (2, 1, 2, 3, 3, 2)]
    _filled_sheet(tmp_path / "d.xlsx", ids, rows)
    _escores(tmp_path / "escores.csv", [[w, i, 1, 2, 3, 3, 2, 0.5] for i, w in enumerate(ids)])
    assert cm_agreement.main(["kappa", "--fonte", "consenso"]) == 0
    assert (tmp_path / "conc_consenso.csv").exists() and not (tmp_path / "conc.csv").exists()


def test_kappa_blind_csv_rejects_empty_cell(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path)
    _escores(tmp_path / "escores.csv", [["A-1", 1, 1, 1, 1, 1, 1, 0.5], ["A-2", 2, 2, 2, 2, 2, 2, 0.5]])
    _blind_csv(tmp_path / "cega.csv", ["A-1", "A-2"], [(1, 1, 1, 1, 1, 1), (2, None, 2, 2, 2, 2)])
    with pytest.raises(ValueError, match=r"A-2.*identificacao"):
        cm_agreement.main(["kappa"])
    assert not (tmp_path / "conc.csv").exists()


def test_kappa_blind_csv_rejects_invalid_token_and_unknown_wf(tmp_path, monkeypatch):
    _patch(monkeypatch, tmp_path)
    _escores(tmp_path / "escores.csv", [["A-1", 1, 1, 1, 1, 1, 1, 0.5]])
    _blind_csv(tmp_path / "cega.csv", ["A-1"], [(1, 1, 7, 1, 1, 1)])
    with pytest.raises(ValueError, match="A-1"):
        cm_agreement.main(["kappa"])
    _blind_csv(tmp_path / "cega.csv", ["Z-9"], [(1, 1, 1, 1, 1, 1)])
    with pytest.raises(ValueError, match="Z-9"):
        cm_agreement.main(["kappa"])


# ---- final review M12: reamostras bootstrap validas sao registradas ----
def test_kappa_reports_valid_bootstrap_resamples():
    from cm_agreement import N_BOOT

    r = kappa([0, 1, 2, 3, 3, 2, 1, 0], [0, 1, 2, 3, 2, 2, 1, 1])
    assert r["n_boot_validos"] == N_BOOT  # sem reamostra degenerada
    small = kappa([0, 3, 3], [0, 3, 2])  # 3 pares: muitas reamostras constantes -> kappa indefinido
    assert 0 < small["n_boot_validos"] < N_BOOT


def test_kappa_undefined_has_no_bootstrap():
    assert kappa([1, "FI"], [1, 2])["n_boot_validos"] == 0
