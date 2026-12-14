import numpy as np
import pandas as pd
import pytest

import cm_aggregate
from cm_aggregate import aggregate, completeness_by_type, sensitivity
from cm_scoring import METRICS


def scores_df(cols, completude=None):
    n = len(next(iter(cols.values()))) if cols else len(completude)
    d = {"wf_id": [f"W{i}" for i in range(n)]}
    for m in METRICS:
        d[m] = [str(v) for v in cols.get(m, ["NR"] * n)]
    d["completude"] = completude if completude is not None else [""] * n
    return pd.DataFrame(d, dtype=str)


def wfs_df(tipos, ids=None):
    n = len(tipos)
    return pd.DataFrame({"wf_id": [f"W{i}" for i in range(n)],
                         "id": ids or [f"S{i}" for i in range(n)],
                         "camada": ["metabolomica"] * n, "etapa": ["unica"] * n, "tipo": list(tipos)})


def real_scores():
    return pd.read_csv(cm_aggregate.SCORES_PATH, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)


def real_workflows():
    return pd.read_csv(cm_aggregate.TIPOS_PATH, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)


def _row(agg, tipo, metrica):
    return agg.query("tipo==@tipo and metrica==@metrica").iloc[0]


def test_median_iqr_and_counts():
    agg = aggregate(scores_df({"cobertura": [1, 2, 3, "NR"]}), wfs_df(["M-UNT"] * 4))
    row = agg.query("tipo=='M-UNT' and metrica=='cobertura'").iloc[0]
    assert (row.mediana, row.n_pontuados, row.n_nr) == (2.0, 3, 1)
    assert row.frac_nr == pytest.approx(0.25)


def test_fi_excluded_from_nr_fraction():
    agg = aggregate(scores_df({"cobertura": [1, "FI", "NR"]}), wfs_df(["M-UNT"] * 3))
    assert agg.iloc[0].frac_nr == pytest.approx(0.5) and agg.iloc[0].n_fi == 1


def test_sensitivity_uses_target_main_subset(biofluid):
    sens = sensitivity(real_scores(), real_workflows(), biofluid)
    assert (sens["n_37"] <= sens["n_66"]).all()


def test_iqr_known_set():
    agg = aggregate(scores_df({"cobertura": [0, 1, 2, 3]}), wfs_df(["P-DDA"] * 4))
    r = _row(agg, "P-DDA", "cobertura")
    assert (r.mediana, r.q1, r.q3) == (1.5, 0.75, 2.25)


def test_all_nr_cell():
    r = _row(aggregate(scores_df({"cobertura": ["NR"] * 3}), wfs_df(["M-UNT"] * 3)), "M-UNT", "cobertura")
    assert np.isnan(r.mediana) and np.isnan(r.q1) and np.isnan(r.q3)
    assert (r.n_pontuados, r.n_nr, r.n_fi, r.frac_nr) == (0, 3, 0, 1.0)


def test_all_fi_cell_is_not_nr():
    r = _row(aggregate(scores_df({"cobertura": ["FI"] * 2}), wfs_df(["M-UNT"] * 2)), "M-UNT", "cobertura")
    assert np.isnan(r.mediana)
    assert (r.n_pontuados, r.n_nr, r.n_fi) == (0, 0, 2)
    assert np.isnan(r.frac_nr)  # denominador 0: indefinido, nunca 0 nem 1


def test_zero_scored_cell_still_listed():
    agg = aggregate(scores_df({"cobertura": [1, 2]}), wfs_df(["M-UNT", "P-DDA"]))
    assert len(agg) == 2 * len(METRICS)
    assert np.isnan(_row(agg, "P-DDA", "identificacao").mediana)


def test_completeness_by_type_with_empty():
    sc = scores_df({}, completude=["1", "0.5", ""])
    c = completeness_by_type(sc, wfs_df(["M-UNT"] * 3)).iloc[0]
    assert (c.completude_mediana, c.n, c.n_fi) == (0.75, 3, 1)


def test_completeness_all_empty():
    c = completeness_by_type(scores_df({}, completude=["", ""]), wfs_df(["M-UNT"] * 2)).iloc[0]
    assert np.isnan(c.completude_mediana) and (c.n, c.n_fi) == (2, 2)


def test_sensitivity_delta_synthetic():
    bio = pd.DataFrame({"id": ["A", "B"], "alvo_principal": [True, False]})
    sc = scores_df({"cobertura": [3, 1]})
    sens = sensitivity(sc, wfs_df(["M-UNT", "M-UNT"], ids=["A", "B"]), bio)
    r = _row(sens, "M-UNT", "cobertura")
    assert (r.mediana_66, r.mediana_37, r.delta, r.n_66, r.n_37) == (2.0, 3.0, 1.0, 2, 1)


def test_sensitivity_delta_empty_when_missing():
    bio = pd.DataFrame({"id": ["A", "B"], "alvo_principal": [True, False]})
    sc = scores_df({"cobertura": ["NR", 1]})
    r = _row(sensitivity(sc, wfs_df(["M-UNT"] * 2, ids=["A", "B"]), bio), "M-UNT", "cobertura")
    assert np.isnan(r.mediana_37) and np.isnan(r.delta) and r.n_37 == 0


def test_real_data_shape():
    agg = aggregate(real_scores(), real_workflows())
    assert len(agg) == 9 * len(METRICS)
    assert (agg["n_pontuados"] + agg["n_nr"] + agg["n_fi"]).groupby(agg["tipo"]).nunique().eq(1).all()


def test_invalid_token_raises_naming_wf_and_metric():
    sc = scores_df({"cobertura": [1, "NA"]})
    with pytest.raises(ValueError, match=r"W1.*cobertura|cobertura.*W1"):
        aggregate(sc, wfs_df(["M-UNT"] * 2))


def test_wf_id_mismatch_raises_both_directions():
    sc = scores_df({"cobertura": [1, 2, 3]})
    with pytest.raises(ValueError, match="W2"):
        aggregate(sc, wfs_df(["M-UNT"] * 2))  # W2 so em escores
    with pytest.raises(ValueError, match="W2"):
        aggregate(sc.iloc[:2], wfs_df(["M-UNT"] * 3))  # W2 so em tipos


# ---- final review C2: contraste de transferibilidade nucleo x outros, com o criterio de inclusao a vista ----
def test_transfer_contrast_groups():
    from cm_aggregate import transfer_contrast

    wfs = wfs_df(["M-UNT"] * 6, ids=["A", "B", "C", "D", "E", "F"])
    sc = scores_df({"transferibilidade": ["0", "2", "0", "3", "1", "0"]})
    bio = pd.DataFrame({
        "id": ["A", "B", "C", "D", "E", "F"],
        "alvo_principal": [True, True, False, False, False, True],
        "papel_doenca": ["FTD (principal)", "PSP (principal)", "AD (principal), FTD (comparador)",
                         "AD (principal)", "MCI (principal)", "HD (principal)"],
        "validacao": ["NA", "holdout (n=10)", "NA", "externa (n=50)", "CV", "nenhuma"],
    })
    out = transfer_contrast(sc, wfs, bio).set_index("grupo")
    assert out.loc["nucleo", "n_wf"] == 3 and out.loc["nucleo", "n_zero"] == 2
    assert out.loc["outros", "n_wf"] == 3 and out.loc["outros", "n_zero"] == 1
    assert out.loc["outros_com_comparador_raro", "n_wf"] == 1 and out.loc["outros_com_comparador_raro", "n_zero"] == 1
    assert out.loc["outros_so_clausula_ML", "n_wf"] == 2 and out.loc["outros_so_clausula_ML", "n_zero"] == 0
    # "com modelo" = validacao diferente de NA (inclui "nenhuma": modelo sem validacao)
    assert out.loc["nucleo_com_modelo", "n_wf"] == 2 and out.loc["nucleo_com_modelo", "n_zero"] == 1
    assert out.loc["outros_com_modelo", "n_wf"] == 2 and out.loc["outros_com_modelo", "mediana"] == 2.0
    assert out.loc["nucleo", "n_zero_sem_modelo"] == 1
    assert out.loc["outros_com_modelo", "n_externa"] == 1


def test_transfer_contrast_real_data_matches_reported_counts():
    from cm_aggregate import transfer_contrast

    out = transfer_contrast(real_scores(), real_workflows(), __import__("cm_data").load_biofluid()).set_index("grupo")
    assert out.loc["nucleo", "n_wf"] + out.loc["outros", "n_wf"] == 88
    assert out.loc["outros_com_comparador_raro", "n_estudos"] + out.loc["outros_so_clausula_ML", "n_estudos"] == 29
