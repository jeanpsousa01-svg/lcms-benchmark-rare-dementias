import numpy as np
import pandas as pd
import pytest

from cm_scoring import (
    METRICS, load_overrides_cobertura, _has_sil, UnknownValue, completude, score_all, score_cobertura, score_economia_amostra,
    score_identificacao, score_precisao_qc, score_rigor_quant, score_transferibilidade,
)


def _wf(tipo, camada, etapa="unica"):
    return pd.Series({"wf_id": "S1-X1", "id": "S1", "camada": camada, "etapa": etapa, "tipo": tipo})


# ---- identificacao ----
@pytest.mark.parametrize("msi,expected", [("1", 3), ("2", 2), ("3", 1), ("4", 1), ("nao informado", "NR")])
def test_identification_untargeted(msi, expected, wf_m_unt, study, rx_empty):
    assert score_identificacao(wf_m_unt, study(nivel_identificacao_MSI=msi), rx_empty) == expected


@pytest.mark.parametrize("msi,expected", [("1,2,3", 3), ("2,3,4", 2), ("2,4", 2), ("3, nao informado", 1)])
def test_identification_multivalued_scores_best(msi, expected, wf_m_unt, study, rx_empty):
    assert score_identificacao(wf_m_unt, study(nivel_identificacao_MSI=msi), rx_empty) == expected


@pytest.mark.parametrize("tipo,camada", [("M-UNT", "metabolomica"), ("L-UNT", "lipidomica")])
def test_identification_na_untargeted_raises(tipo, camada, study, rx_empty):
    with pytest.raises(UnknownValue, match="S1.*nivel_identificacao_MSI"):
        score_identificacao(_wf(tipo, camada), study(nivel_identificacao_MSI="NA"), rx_empty)


def test_identification_orthogonal_uses_untargeted_rule(study, rx_empty):
    wf = _wf("O-ORT", "metabolomica")
    assert score_identificacao(wf, study(nivel_identificacao_MSI="2"), rx_empty) == 2
    with pytest.raises(UnknownValue):
        score_identificacao(wf, study(nivel_identificacao_MSI="NA"), rx_empty)


def test_identification_unknown_msi_token_raises(wf_m_unt, study, rx_empty):
    with pytest.raises(UnknownValue, match="nivel_identificacao_MSI"):
        score_identificacao(wf_m_unt, study(nivel_identificacao_MSI="5"), rx_empty)


def test_identification_msi_is_layer_scoped(study, rx_empty):
    s = study(nivel_identificacao_MSI="metabolomica:2, lipidomica:3")
    assert score_identificacao(_wf("M-UNT", "metabolomica"), s, rx_empty) == 2
    assert score_identificacao(_wf("L-UNT", "lipidomica"), s, rx_empty) == 1


@pytest.mark.parametrize("tipo,camada", [("M-TGT", "metabolomica"), ("K-KIT", "metabolomica"), ("L-CLS", "lipidomica")])
def test_identification_targeted(tipo, camada, study, rx):
    wf = _wf(tipo, camada)
    assert score_identificacao(wf, study(), rx(curva_calibracao="sim")) == 3
    assert score_identificacao(wf, study(nivel_identificacao_MSI="1"), rx()) == 3
    assert score_identificacao(wf, study(nivel_identificacao_MSI="NA"), rx()) == 2
    assert score_identificacao(wf, study(), rx()) == 2


def test_identification_targeted_fi(study, rx):
    assert score_identificacao(_wf("M-TGT", "metabolomica"), study(), rx(curva_calibracao="FI")) == "FI"


def test_identification_p_tgt_sil(wf_p_tgt, study, rx):
    assert score_identificacao(wf_p_tgt, study(), rx(tipo_padrao="SIL")) == 3
    assert score_identificacao(wf_p_tgt, study(), rx(tipo_padrao="analogo")) == 2
    assert score_identificacao(wf_p_tgt, study(), rx(tipo_padrao="FI")) == "FI"


@pytest.mark.parametrize("fdr,pep,expected", [
    ("0.01", "2", 2), ("0.01", "1", 1), ("0.05", "2", 1), ("0.01", "NR", 1), ("NR", "2", "NR"),
    ("FI", "2", "FI"), ("0.01", "FI", "FI"), ("0.05", "FI", 1), ("NR", "FI", "NR"),
])
def test_identification_discovery_proteomics(fdr, pep, expected, study, rx):
    assert score_identificacao(_wf("P-DDA", "proteomica"), study(), rx(fdr=fdr, min_peptideos=pep)) == expected
    assert score_identificacao(_wf("P-DIA", "proteomica"), study(), rx(fdr=fdr, min_peptideos=pep)) == expected


# ---- SIL negado em tipo_padrao ----
R0106 = "none (no stable isotope-labeled standards used)"
R0188 = ("internal standards (HMT H3304-1002) + authentic external standards; "
         "no stable-isotope-labeled")
R0642 = "chicken ovalbumin protein spike (0.5 ug) as process control; no isotope-labeled standard"


@pytest.mark.parametrize("text", [R0106, R0188, R0642])
def test_has_sil_ignores_negated_mentions(text):
    assert _has_sil(text) is False


@pytest.mark.parametrize("text", [
    "stable isotope-labeled/odd-chain IS: SPLASH II LIPIDOMIX",
    "13C-labeled internal standards",
    "deuterated IS; no 15N standards",
    "SIL",
])
def test_has_sil_keeps_affirmed_mentions(text):
    assert _has_sil(text) is True


def test_quant_negated_sil_none_is_0(wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=R0106)) == 0


@pytest.mark.parametrize("text", [R0188, R0642])
@pytest.mark.parametrize("curva", ["sim", "NR"])
def test_quant_negated_sil_other_standard_is_1(wf_p_tgt, study, rx, text, curva):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=text, curva_calibracao=curva)) == 1


@pytest.mark.parametrize("text", [R0106, R0188, R0642])
def test_identification_ptgt_negated_sil_is_2(wf_p_tgt, study, rx, text):
    assert score_identificacao(wf_p_tgt, study(), rx(tipo_padrao=text)) == 2


# ---- rigor_quant ----
def test_quant_sil_with_curve_is_3(wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao="SIL", curva_calibracao="sim")) == 3


def test_quant_other_anchors(wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao="SIL", curva_calibracao="NR")) == 2
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao="analogo estrutural")) == 1
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao="nenhum")) == 0
    assert score_rigor_quant(wf_p_tgt, study(), rx()) == "NR"


def test_quant_fallback_to_study_internal_standards(wf_m_unt, study, rx):
    assert score_rigor_quant(wf_m_unt, study(padroes_internos="sim (marcados isotopicamente)"), rx()) == 2
    assert score_rigor_quant(wf_m_unt, study(padroes_internos="sim (outros)"), rx()) == 1
    assert score_rigor_quant(wf_m_unt, study(padroes_internos="nao"), rx()) == 0
    assert score_rigor_quant(wf_m_unt, study(padroes_internos="nao informado"), rx()) == "NR"


def test_quant_fi(wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(padroes_internos="sim (outros)"), rx(tipo_padrao="FI")) == "FI"
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao="SIL", curva_calibracao="FI")) == "FI"


# ---- precisao_qc ----
def test_qc_full_is_3(wf_m_unt, study, rx):
    assert score_precisao_qc(wf_m_unt, study(qc="pool,correcao_lote"), rx(cv_qc_pct="12")) == 3


@pytest.mark.parametrize("qc,cv,expected", [
    ("pool,correcao_lote", "NR", 2), ("pool", "12", 2), ("brancos", "12", 1),
    ("correcao_lote", "NR", 1), ("pool,brancos,correcao_lote", "10", 3),
    ("nenhum", "NR", 0), ("nao informado", "NR", "NR"),
])
def test_qc_study_vocabulary(qc, cv, expected, wf_m_unt, study, rx):
    assert score_precisao_qc(wf_m_unt, study(qc=qc), rx(cv_qc_pct=cv)) == expected


def test_qc_rx_tipo_overrides_study(wf_m_unt, study, rx):
    s = study(qc="nao informado")
    assert score_precisao_qc(wf_m_unt, s, rx(tipo_qc="pooled QC with LOESS drift correction", cv_qc_pct="8")) == 3
    assert score_precisao_qc(wf_m_unt, s, rx(tipo_qc="commercial reference material")) == 1
    # NA em tipo_qc nao e valor: cai para o campo do estudo
    assert score_precisao_qc(wf_m_unt, study(qc="pool"), rx(tipo_qc="NA")) == 2


def test_qc_fi_and_unknown(wf_m_unt, study, rx):
    assert score_precisao_qc(wf_m_unt, study(qc="pool"), rx(tipo_qc="FI")) == "FI"
    assert score_precisao_qc(wf_m_unt, study(qc="pool,correcao_lote"), rx(cv_qc_pct="FI")) == "FI"
    with pytest.raises(UnknownValue, match="S1.*qc"):
        score_precisao_qc(wf_m_unt, study(qc="algo estranho"), rx())


def test_qc_layer_scoped(study, rx):
    s = study(qc="metabolomica:pool, lipidomica:brancos")
    assert score_precisao_qc(_wf("L-UNT", "lipidomica"), s, rx()) == 1
    assert score_precisao_qc(_wf("M-UNT", "metabolomica"), s, rx()) == 2


# ---- economia_amostra ----
def test_economy_penalized_by_missing_preanalytics(wf_m_unt, study, rx):
    assert score_economia_amostra(wf_m_unt, study(matriz="LCR"), rx(volume_uL="50")) == 1


@pytest.mark.parametrize("vol,expected", [("10", 3), ("20", 3), ("21", 2), ("100", 2), ("101", 1), ("0.1 mL", 2)])
def test_economy_volume_bands(vol, expected, wf_m_unt, study, rx):
    full = rx(volume_uL=vol, jejum=">=8 h", hemolise_ou_sangue_LCR="x", tempo_ate_congelamento="1 h")
    assert score_economia_amostra(wf_m_unt, study(matriz="plasma"), full) == expected


def test_economy_penalty_and_applicability(wf_m_unt, study, rx):
    assert score_economia_amostra(wf_m_unt, study(), rx(volume_uL="10")) == 2
    # LCR: jejum nao se aplica; 2 itens relatados bastam
    ok = rx(volume_uL="10", hemolise_ou_sangue_LCR="x", material_tubo="PP", jejum="NA")
    assert score_economia_amostra(wf_m_unt, study(matriz="LCR"), ok) == 3
    # jejum conta so para plasma/soro
    just_jejum = rx(volume_uL="10", jejum=">=8 h")
    assert score_economia_amostra(wf_m_unt, study(matriz="LCR"), just_jejum) == 2
    mixed = rx(volume_uL="10", jejum="8h", material_tubo="x")
    assert score_economia_amostra(wf_m_unt, study(matriz="LCR,plasma"), mixed) == 3


def test_economy_penalty_never_below_zero(wf_m_unt, study, rx):
    assert score_economia_amostra(wf_m_unt, study(), rx(volume_uL="500")) == 0


def test_economy_nr_na_fi(wf_m_unt, study, rx):
    assert score_economia_amostra(wf_m_unt, study(), rx()) == "NR"
    assert score_economia_amostra(wf_m_unt, study(), rx(volume_uL="FI")) == "FI"
    # FI em item pre-analitico decide o desconto -> FI (R20)
    assert score_economia_amostra(wf_m_unt, study(), rx(volume_uL="10", jejum="FI", material_tubo="FI")) == "FI"
    with pytest.raises(UnknownValue, match="volume_uL"):
        score_economia_amostra(wf_m_unt, study(), rx(volume_uL="NA"))
    with pytest.raises(UnknownValue, match="volume_uL"):
        score_economia_amostra(wf_m_unt, study(), rx(volume_uL="pouco"))


# ---- transferibilidade ----
@pytest.mark.parametrize("val,expected", [("externa (n=120)", 3), ("holdout (n=60)", 2),
                                          ("CV 10-fold", 1), ("NA", 0), ("nao informado", "NR"),
                                          ("nenhuma", 0)])
def test_transferability(val, expected, wf_m_unt, study, rx_empty):
    assert score_transferibilidade(wf_m_unt, study(validacao=val), rx_empty) == expected


@pytest.mark.parametrize("val,expected", [
    ("CV 10-fold, externa (replication cohort n=208)", 3),
    ("CV 5-fold,holdout (conjunto teste),externa (n=3495)", 3),
    ("CV (n-fold), holdout (20% test set)", 2),
    ("holdout (n=37, 80/20 split)", 2),
    ("externa (cohort A, cohort B)", 3),
])
def test_transferability_multivalued_highest(val, expected, wf_m_unt, study, rx_empty):
    assert score_transferibilidade(wf_m_unt, study(validacao=val), rx_empty) == expected


def test_unknown_vocabulary_raises(wf_m_unt, study, rx_empty):
    with pytest.raises(UnknownValue, match="validacao"):
        score_transferibilidade(wf_m_unt, study(validacao="meta-analise"), rx_empty)


def test_unknown_ml_declared_raises_with_study_id(wf_m_unt, study, rx_empty):
    with pytest.raises(UnknownValue, match="S1.*validacao"):
        score_transferibilidade(wf_m_unt, study(validacao="nao informado (ML declarado)"), rx_empty)
    with pytest.raises(UnknownValue, match="validacao"):
        score_transferibilidade(wf_m_unt, study(validacao="CV 10-fold, meta-analise"), rx_empty)


# ---- FI / completude ----
def test_source_unavailable_is_fi_not_nr(wf_m_unt, study, rx):
    assert score_economia_amostra(wf_m_unt, study(), rx(volume_uL="FI")) == "FI"
    assert completude(study(), "metabolomica", fi=True) is None


def test_completude_fraction_layer_scoped(study):
    s = study(separacao="RP", ionizacao="ESI+", aquisicao="DDA", qc="nao informado")
    assert completude(s, "metabolomica") == 0.25
    s2 = study(separacao="metabolomica:RP, lipidomica:nao informado", ionizacao="nao informado",
               aquisicao="DDA", qc="pool")
    assert completude(s2, "metabolomica") == 0.25
    assert completude(s2, "lipidomica") == 0.5


# ---- cobertura ----
def test_coverage_terciles_within_layer():
    wfs = pd.DataFrame({"camada": ["metabolomica"] * 3 + ["proteomica"] * 3,
                        "n_features": ["10", "100", "1000", "50", "500", "5000"]})
    assert list(score_cobertura(wfs)) == [1, 2, 3, 1, 2, 3]


def test_coverage_parsing_nr_and_verification():
    wfs = pd.DataFrame({
        "camada": ["metabolomica"] * 5,
        "etapa": ["unica", "unica", "unica", "descoberta", "verificacao"],
        "n_features": ["842 metabolitos (49 dif.)", "cerca de 2000 picos", "nao informado",
                       "18970 (PP-Tube) 10412", "99999"],
    })
    # tercis so sobre 842, 2000, 18970 (a verificacao e excluida)
    assert list(score_cobertura(wfs)) == [1, 2, "NR", 3, "NR"]


@pytest.mark.parametrize("txt", [
    "nao informado (42 dif. AD vs HC)", "não informado (painel de 6 proteinas)",
    "  Nao Informado (12 especies de acilcarnitina, 1 cardiolipina)", "NÃO INFORMADO (11 dif.)",
])
def test_coverage_nao_informado_with_number_is_nr(txt):
    wfs = pd.DataFrame({"camada": ["proteomica"], "n_features": [txt]})
    assert list(score_cobertura(wfs)) == ["NR"]


@pytest.mark.parametrize("txt", [
    "cerca de 2000 picos", "approx. 530 lipid species", "54-protein MRM panel (11 quantified)",
    "descoberta: 9678 peptideos/ 3000 proteinas",
])
def test_coverage_measured_count_stays_numeric(txt):
    wfs = pd.DataFrame({"camada": ["proteomica"], "n_features": [txt]})
    assert list(score_cobertura(wfs)) != ["NR"]


def test_coverage_nao_informado_numbers_excluded_from_cutoffs():
    # sem vazamento: tercis de 10, 20, 30 -> 1, 2, 3; com o 1000 vazado viraria [1, 1, 2]
    wfs = pd.DataFrame({"camada": ["proteomica"] * 4,
                        "n_features": ["10", "20", "30", "nao informado (1000 dif.)"]})
    assert list(score_cobertura(wfs)) == [1, 2, 3, "NR"]
    wfs2 = pd.DataFrame({"camada": ["proteomica"] * 4,
                         "n_features": ["10", "100", "1000", "nao informado (5000 dif.)"]})
    assert list(score_cobertura(wfs2)) == [1, 2, 3, "NR"]


def test_coverage_without_etapa_column_and_index_kept():
    wfs = pd.DataFrame({"camada": ["metabolomica", "metabolomica"], "n_features": ["5", "9"]}, index=[7, 9])
    assert list(score_cobertura(wfs).index) == [7, 9]


# ---- overrides de cobertura ----
def _ov_frames():
    wfs = pd.DataFrame({
        "wf_id": [f"S{i}-M1" for i in range(1, 5)], "id": [f"S{i}" for i in range(1, 5)],
        "camada": ["metabolomica"] * 4, "etapa": ["unica"] * 4, "tipo": ["M-UNT"] * 4})
    bio = pd.DataFrame([
        {"id": f"S{i}", "matriz": "plasma", "qc": "pool", "nivel_identificacao_MSI": "2", "validacao": "CV",
         "padroes_internos": "nao", "n_features": n, "separacao": "RP", "ionizacao": "ESI+", "aquisicao": "DDA"}
        for i, n in zip(range(1, 5), ["10", "20", "30", "45 diferenciais VCIS vs C"])])
    fields = ["tipo_qc", "cv_qc_pct", "volume_uL", "lod_loq", "curva_calibracao", "n_pontos_curva",
              "tipo_padrao", "fdr", "min_peptideos", "jejum", "hemolise_ou_sangue_LCR",
              "tempo_ate_congelamento", "material_tubo"]
    rxw = pd.DataFrame({f: ["NR"] * 4 for f in fields}, index=pd.Index([f"S{i}" for i in range(1, 5)], name="id"))
    return wfs, bio, rxw


def test_override_none_keeps_current_behaviour():
    wfs, bio, rxw = _ov_frames()
    base = list(score_all(wfs, bio, rxw)["cobertura"])
    assert base == list(score_all(wfs, bio, rxw, overrides_cobertura=None)["cobertura"])
    assert base == list(score_all(wfs, bio, rxw, overrides_cobertura={})["cobertura"])
    # sem override, 45 (diferencial) entra: tercis de 10, 20, 30, 45
    assert base == [1, 1, 2, 3]


def test_override_nr_scores_nr_and_leaves_cutoffs():
    wfs, bio, rxw = _ov_frames()
    bio.loc[3, "n_features"] = "5000 diferenciais"  # se vazasse, deslocaria os cortes
    out = score_all(wfs, bio, rxw, overrides_cobertura={"S4-M1": "NR"})
    assert list(out["cobertura"]) == [1, 2, 3, "NR"]  # tercis so de 10, 20, 30


def test_override_integer_enters_cutoffs_and_scores_by_tercile():
    wfs, bio, rxw = _ov_frames()
    out = score_all(wfs, bio, rxw, overrides_cobertura={"S4-M1": "1000"})
    assert list(out["cobertura"]) == [1, 1, 2, 3]
    out = score_all(wfs, bio, rxw, overrides_cobertura={"S4-M1": "5"})  # o 5 desloca os cortes
    assert list(out["cobertura"]) == [1, 2, 3, 1]


def _write_ov(tmp_path, rows, header="wf_id;n_features;motivo;local;citacao"):
    p = tmp_path / "ov.csv"
    p.write_text(header + chr(10) + chr(10).join(rows) + chr(10), encoding="utf-8-sig")
    return p


def _tipos(tmp_path, ids=("S1-M1", "S2-M1")):
    p = tmp_path / "tipos.csv"
    p.write_text("wf_id;id" + chr(10) + chr(10).join(f"{i};{i.split('-')[0]}" for i in ids) + chr(10), encoding="utf-8-sig")
    return p


def test_load_overrides_ok(tmp_path):
    p = _write_ov(tmp_path, ["S1-M1;NR;m;Methods;q", "S2-M1;59;m;Results;q"])
    assert load_overrides_cobertura(p, tipos_path=_tipos(tmp_path)) == {"S1-M1": "NR", "S2-M1": "59"}


@pytest.mark.parametrize("rows,msg", [
    (["S1-M1;NR;m;l;q", "S1-M1;5;m;l;q"], "duplicado"),
    (["S9-M1;NR;m;l;q"], "tipos_workflow"),
    (["S1-M1;cerca de 5;m;l;q"], "inteiro"),
    (["S1-M1;;m;l;q"], "inteiro"),
    (["S1-M1;NR;m;l;"], "citacao"),
    (["S1-M1;NR;m;;q"], "local"),
])
def test_load_overrides_errors(tmp_path, rows, msg):
    p = _write_ov(tmp_path, rows)
    with pytest.raises(ValueError, match=msg):
        load_overrides_cobertura(p, tipos_path=_tipos(tmp_path))


# ---- score_all ----
def _frames():
    wfs = pd.DataFrame([
        ["S1-M1", "S1", "metabolomica", "unica", "M-UNT"],
        ["S2-M1", "S2", "metabolomica", "unica", "M-UNT"],
    ], columns=["wf_id", "id", "camada", "etapa", "tipo"])
    bio = pd.DataFrame([
        {"id": "S1", "matriz": "plasma", "qc": "pool", "nivel_identificacao_MSI": "2", "validacao": "CV",
         "padroes_internos": "nao", "n_features": "100", "separacao": "RP", "ionizacao": "ESI+", "aquisicao": "DDA"},
        {"id": "S2", "matriz": "LCR", "qc": "nao informado", "nivel_identificacao_MSI": "1",
         "validacao": "externa (n=3)", "padroes_internos": "nao", "n_features": "900",
         "separacao": "RP", "ionizacao": "ESI+", "aquisicao": "DDA"},
    ])
    fields = ["tipo_qc", "cv_qc_pct", "volume_uL", "lod_loq", "curva_calibracao", "n_pontos_curva",
              "tipo_padrao", "fdr", "min_peptideos", "jejum", "hemolise_ou_sangue_LCR",
              "tempo_ate_congelamento", "material_tubo"]
    rxw = pd.DataFrame({f: ["NR", "NR"] for f in fields}, index=pd.Index(["S1", "S2"], name="id"))
    return wfs, bio, rxw


def test_score_all_shape_and_merge():
    wfs, bio, rxw = _frames()
    rxw.loc["S1", "volume_uL"] = "10"
    out = score_all(wfs, bio, rxw)
    assert list(out.columns) == ["wf_id", *METRICS, "completude"]
    assert list(out["wf_id"]) == ["S1-M1", "S2-M1"]
    assert list(out["cobertura"]) == [1, 3]  # n_features vem de biofluid
    assert list(out["identificacao"]) == [2, 3]
    assert out.loc[0, "economia_amostra"] == 2
    assert out.loc[1, "economia_amostra"] == "NR"
    assert out.loc[0, "completude"] == 0.0 and out.loc[1, "completude"] == 0.25


def test_score_all_single_fi_cell_keeps_completude():
    wfs, bio, rxw = _frames()
    rxw.loc["S2", "tipo_qc"] = "FI"
    out = score_all(wfs, bio, rxw)
    assert out.loc[1, "precisao_qc"] == "FI"
    # I2: QC FI sai do denominador (nunca conta como nao relatado); os outros tres campos estao relatados
    assert out.loc[1, "completude"] == 0.0
    rxw.loc["S2", "volume_uL"] = "FI"  # FI em campo fora da completude nao a anula
    assert score_all(wfs, bio, rxw).loc[1, "completude"] == 0.0


def test_score_all_all_fi_has_no_completude():
    wfs, bio, rxw = _frames()
    rxw.loc["S2", :] = "FI"
    out = score_all(wfs, bio, rxw)
    assert pd.isna(out.loc[1, "completude"])
    assert out.loc[0, "completude"] == 0.0


def test_fi_propagates_only_when_outcome_depends_on_it(study, rx, wf_m_unt):
    wf = _wf("M-TGT", "metabolomica")
    assert score_identificacao(wf, study(nivel_identificacao_MSI="1"), rx(curva_calibracao="FI")) == 3
    assert score_identificacao(wf, study(nivel_identificacao_MSI="2"), rx(curva_calibracao="FI")) == "FI"
    # QC: CV FI so importa quando pool + correcao
    assert score_precisao_qc(wf_m_unt, study(qc="pool"), rx(cv_qc_pct="FI")) == 2
    assert score_precisao_qc(wf_m_unt, study(qc="brancos"), rx(cv_qc_pct="FI")) == 1


def test_score_all_fails_closed_on_sem_tipo():
    wfs, bio, rxw = _frames()
    wfs.loc[1, "tipo"] = "SEM_TIPO"
    with pytest.raises(ValueError, match="S2-M1"):
        score_all(wfs, bio, rxw)


def test_score_all_fails_closed_on_missing_rx():
    wfs, bio, rxw = _frames()
    with pytest.raises(ValueError, match="S2"):
        score_all(wfs, bio, rxw.drop(index="S2"))


def test_economy_fi_preanalytic_only_when_decisive(wf_m_unt, study, rx):
    # 1 relatado + 0 FI: desconto decidido
    assert score_economia_amostra(wf_m_unt, study(), rx(volume_uL="10", material_tubo="PP")) == 2
    # 2 relatados + 1 FI: sem desconto
    ok = rx(volume_uL="10", material_tubo="PP", jejum="8h", tempo_ate_congelamento="FI")
    assert score_economia_amostra(wf_m_unt, study(), ok) == 3
    # 1 relatado + 1 FI: pode chegar a 2 -> FI
    assert score_economia_amostra(wf_m_unt, study(), rx(volume_uL="10", material_tubo="PP", jejum="FI")) == "FI"
    # LCR: jejum FI nao e aplicavel, logo nao conta
    assert score_economia_amostra(wf_m_unt, study(matriz="LCR"), rx(volume_uL="10", jejum="FI")) == 2


# ---- main (R39) ----
def test_main_writes_escores_csv(tmp_path, monkeypatch):
    import cm_scoring

    tipos = tmp_path / "tipos.csv"
    tipos.write_text("wf_id;id;camada;etapa;tipo\nS1-M1;S1;metabolomica;unica;M-UNT\n", encoding="utf-8-sig")
    out = tmp_path / "escores.csv"
    monkeypatch.setattr(cm_scoring, "TIPOS_PATH", tipos)
    monkeypatch.setattr(cm_scoring, "REEX_PATH", tmp_path / "rx.csv")
    monkeypatch.setattr(cm_scoring, "OUT_PATH", out)
    monkeypatch.setattr(cm_scoring.cm_data, "load_biofluid", lambda: pd.DataFrame({"id": ["S1"]}))
    monkeypatch.setattr(cm_scoring.cm_reextraction, "load_wide", lambda p, **k: pd.DataFrame(index=["S1"]))
    scored = pd.DataFrame(
        {"wf_id": ["S1-M1", "S1-M2"], "cobertura": [3, 1], "identificacao": [2, "NR"], "rigor_quant": [0.0, "FI"],
         "precisao_qc": [1, 2], "economia_amostra": [3, 3], "transferibilidade": [2, 2],
         "completude": [0.66666, np.nan]}
    )
    monkeypatch.setattr(cm_scoring, "OVERRIDES_COB_PATH", tmp_path / "sem_override.csv")
    monkeypatch.setattr(cm_scoring, "OVERRIDES_CORR_PATH", tmp_path / "sem_override_corr.csv")
    seen = []
    monkeypatch.setattr(cm_scoring, "score_all", lambda w, b, r, o=None, c=None: seen.append(o) or scored)
    assert cm_scoring.main([]) == 0
    assert seen == [None]  # sem arquivo de override: comportamento atual
    lines = out.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0] == "wf_id;cobertura;identificacao;rigor_quant;precisao_qc;economia_amostra;transferibilidade;completude"
    assert lines[1] == "S1-M1;3;2;0;1;3;2;0.667"
    assert lines[2] == "S1-M2;1;NR;FI;2;3;2;"


def test_main_loads_overrides_file_when_present(tmp_path, monkeypatch):
    import cm_scoring

    tipos = tmp_path / "tipos.csv"
    tipos.write_text("wf_id;id;camada;etapa;tipo\nS1-M1;S1;metabolomica;unica;M-UNT\n", encoding="utf-8-sig")
    ov = tmp_path / "ov.csv"
    ov.write_text("wf_id;n_features;motivo;local;citacao\nS1-M1;NR;m;l;q\n", encoding="utf-8-sig")
    monkeypatch.setattr(cm_scoring, "TIPOS_PATH", tipos)
    monkeypatch.setattr(cm_scoring, "REEX_PATH", tmp_path / "rx.csv")
    monkeypatch.setattr(cm_scoring, "OUT_PATH", tmp_path / "escores.csv")
    monkeypatch.setattr(cm_scoring, "OVERRIDES_COB_PATH", ov)
    monkeypatch.setattr(cm_scoring, "OVERRIDES_CORR_PATH", tmp_path / "sem_override_corr.csv")
    monkeypatch.setattr(cm_scoring.cm_data, "load_biofluid", lambda: pd.DataFrame({"id": ["S1"]}))
    monkeypatch.setattr(cm_scoring.cm_reextraction, "load_wide", lambda p, **k: pd.DataFrame(index=["S1"]))
    seen = []
    scored = pd.DataFrame({"wf_id": ["S1-M1"], **{m: [1] for m in cm_scoring.METRICS}, "completude": [0.0]})
    monkeypatch.setattr(cm_scoring, "score_all", lambda w, b, r, o=None, c=None: seen.append(o) or scored)
    assert cm_scoring.main([]) == 0
    assert seen == [{"S1-M1": "NR"}]


# ---- fix round 1: afirmados que a regex perdia ----
R0684 = "10-50 pmol heavy-labelled peptide standards plus 20 ng yeast enolase protein standard"
R0502 = "peptideo sintetico pesado ELLETGDNR (PENK) como padrao interno"
R0557 = "Avanti lipid internal standard mix (odd-chain, d5- and d3-labelled), 10 pmol/uL"
R0457 = "labelled L-tryptophan (normalization)"
R0769 = "5 internal standard peptides (ISP, 100 ng/mL) + unlabeled synthetic reference peptide mix"
R0142 = "mix of non-physiological and stable isotope-labelled lipid standards (class-specific)"


@pytest.mark.parametrize("text", [R0684, R0502, R0557, R0457, R0142, "deuterated IS; no 15N standards"])
def test_has_sil_affirmed_forms(text):
    assert _has_sil(text) is True


@pytest.mark.parametrize("text", [
    R0769, R0106, R0188, R0642, "nonisotopic standard", "without isotope-labelled standards",
    "not heavy-labelled", "non-isotopic IS",
])
def test_has_sil_negated_or_unlabeled_forms(text):
    assert _has_sil(text) is False


def test_quant_affirmed_forms_scores(wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=R0684, curva_calibracao="sim")) == 3
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=R0557, curva_calibracao="nenhuma (single-point)")) == 2


def test_quant_negated_with_curve_or_fi_keeps_value(wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=R0106, curva_calibracao="sim")) == 0
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=R0106, curva_calibracao="FI")) == 0
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=R0188, curva_calibracao="FI")) == 1


def test_identification_ptgt_heavy_labelled_is_3(wf_p_tgt, study, rx):
    assert score_identificacao(wf_p_tgt, study(), rx(tipo_padrao="heavy-labelled peptide standards")) == 3


# ---- final review C1/M8: correcao = qc do estudo U tipo_qc + nota; _DRIFT ancorado; negacoes ----
import cm_scoring  # noqa: E402
from cm_scoring import load_overrides_correcao  # noqa: E402

Q_R0037 = ("pooled spQC (processed with each workflow) and pooled msQC every 5 injections; "
           "water blanks interleaved")
Q_R0449 = "pooled QC + long-term reference (LTR) serum + QC dilution series (UPLC-MS)"
Q_R0014 = "pooled QC (equal aliquots of all study samples), one QC every 6-8 samples"
Q_R0433 = ("pooled study QC + commercial pooled lab QC every 10 study samples and at start/end "
           "of batches")
Q_R0531 = "pooled QC (10 uL from each of 61 plasma samples) per batch"
Q_R0593 = "pooled QC (20 uL of each derivatized sample), injected after every 5 samples"
Q_R0431 = "replicata tecnica (todas as amostras em duplicata); sem pooled QC relatado"
Q_R0436 = ("no QC sample type described; internal-standard recovery (mean 96%, range 68-129%) "
           "and IS CV reported")
Q_R0042 = ("study-pool QC samples per plate (plate factor = overall study-pool median / plate "
           "study-pool median)")
Q_R0324 = ("QC = separate control CSF split into 10 aliquots (one per batch in 10 of 13 TMT batches), "
           "plus master pool in channel 131C for normalization")
P_R0324 = "TMT master pool (equal-volume mix of all samples) as reference channel; no spiked-in standard reported"
P_R0334 = ("peptideos CiRT de tempo de retencao (15 LCR/13 soro no PRM); pool TMT como canal de "
           "referencia")


def _wfc(tipo, camada, correcao=None):
    s = _wf(tipo, camada)
    if correcao is not None:
        s["correcao"] = correcao
    return s


def test_qc_parent_correction_survives_rx_tipo_qc(study, rx):
    # R0037-M1: o token correcao_lote do qc do estudo nao se perde quando tipo_qc tem valor
    s = study(qc="pool,brancos,correcao_lote")
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica"), s, rx(tipo_qc=Q_R0037, cv_qc_pct="9.7")) == 3
    # R0014-L1 e R0449-L1
    s2 = study(qc="pool,correcao_lote")
    assert score_precisao_qc(_wfc("L-UNT", "lipidomica"), s2, rx(tipo_qc=Q_R0014, cv_qc_pct="30")) == 3
    assert score_precisao_qc(_wfc("L-UNT", "lipidomica"), s2, rx(
        tipo_qc=Q_R0449, nota_tipo_qc="pooled QC/LTR every five injections (SI p. 5)", cv_qc_pct="30")) == 3


def test_qc_correction_from_rx_note(study, rx):
    # R0007-M1: a correcao so aparece na nota da reextracao
    s = study(qc="pool")
    r = rx(tipo_qc="pooled QC injected repeatedly + blanks", nota_tipo_qc="weekly LOESS drift correction",
           cv_qc_pct="10")
    assert score_precisao_qc(_wfc("M-TGT", "metabolomica"), s, r) == 3


def test_qc_correction_override_per_workflow(study, rx):
    # R0449-M1: HILIC+ sem correcao ("not necessary"); override por evidencia vence o qc do estudo
    s = study(qc="pool,correcao_lote")
    r = rx(tipo_qc=Q_R0449, cv_qc_pct="30")
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica", correcao="nao"), s, r) == 2
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica", correcao="sim"), study(qc="pool"), r) == 3


@pytest.mark.parametrize("text", [Q_R0433, Q_R0531, Q_R0593, "pooled QC; deriva do instrumento monitorada"])
def test_qc_drift_regex_ignores_bare_batch_and_derivatized(text, study, rx):
    # nem "batch" solto nem "deriva" (casava "derivatized") contam como correcao
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica"), study(qc="pool"), rx(tipo_qc=text, cv_qc_pct="FI")) == 2


@pytest.mark.parametrize("text", [
    "pooled QC; SERRF correction", "pooled QC with LOWESS", "pooled QC, QC-RSC", "pooled QC, QC-RLSC",
    "pooled QC; ComBat", "pooled QC; neuroCombat batch correction", "pooled QC; batch-effect correction",
    "pooled QC; batch correction", "pooled QC; normalization to the pooled QC",
    "pooled QC; data normalized to plate QC", Q_R0042, "pooled QC; weekly LOESS drift correction",
])
def test_qc_drift_regex_positive_forms(text, study, rx):
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica"), study(qc="nao informado"),
                             rx(tipo_qc=text, cv_qc_pct="12")) == 3


# N2: correcao negada ("no batch correction", "not corrected for drift", "... not necessary") nao conta
@pytest.mark.parametrize("text", [
    "pooled QC; no batch correction was applied",
    "pooled QC; data were not corrected for instrument drift",
    "pooled QC; batch correction was not necessary",
    "pooled QC; no drift correction described",
    "pooled QC; without LOESS or SERRF correction",
    "pooled QC; drift correction not performed",
    "pooled QC; no normalization to the pooled QC",
    "pooled QC; ComBat not applied",
    "pooled QC; sem correcao de lote",
])
def test_qc_drift_regex_ignores_negated_correction(text, study, rx):
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica"), study(qc="pool"),
                             rx(tipo_qc=text, cv_qc_pct="12")) == 2


def test_qc_drift_negation_in_note_is_ignored(study, rx):
    r = rx(tipo_qc="pooled QC every 10 injections", nota_tipo_qc="pooled QC; no drift correction described",
           cv_qc_pct="12")
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica"), study(qc="pool"), r) == 2


def test_qc_drift_negation_keeps_affirmed_clause(study, rx):
    # a negacao so apaga a propria oracao; uma correcao afirmada em outra oracao continua valendo
    r = rx(tipo_qc="pooled QC; no batch correction was applied; LOESS drift correction on QC", cv_qc_pct="12")
    assert score_precisao_qc(_wfc("M-UNT", "metabolomica"), study(qc="pool"), r) == 3


def test_qc_r0042_plate_factor_with_cv_fi_is_fi(study, rx):
    for qc in ("pool,correcao_lote", "pool"):
        assert score_precisao_qc(_wfc("K-KIT", "metabolomica"), study(qc=qc),
                                 rx(tipo_qc=Q_R0042, cv_qc_pct="FI")) == "FI"


def test_qc_r0593_derivatized_pool_is_2(study, rx):
    assert score_precisao_qc(_wfc("O-ORT", "metabolomica"), study(qc="pool"), rx(tipo_qc=Q_R0593, cv_qc_pct="FI")) == 2


def test_qc_negated_pool_is_not_pool(study, rx):
    # R0431-P1: "sem pooled QC relatado" nao e pool; replicata tecnica = outro QC -> 1
    assert score_precisao_qc(_wfc("P-TGT", "proteomica"), study(), rx(tipo_qc=Q_R0431)) == 1
    assert score_precisao_qc(_wfc("P-TGT", "proteomica"), study(), rx(tipo_qc="replicates; no pooled QC")) == 1
    assert score_precisao_qc(_wfc("P-TGT", "proteomica"), study(), rx(tipo_qc="duplicates, without pooled QC")) == 1


def test_qc_not_described_is_nr_unless_standards(study, rx):
    wf = _wfc("L-CLS", "lipidomica")
    assert score_precisao_qc(wf, study(), rx(tipo_qc=Q_R0436)) == 1  # R0436-L1: so padroes
    assert score_precisao_qc(wf, study(), rx(tipo_qc="no QC sample type described")) == "NR"
    assert score_precisao_qc(wf, study(), rx(tipo_qc="nenhum")) == 0
    assert score_precisao_qc(wf, study(), rx(tipo_qc="none")) == 0


def test_qc_r0324_pool_parent_correction_and_cv_is_3(study, rx):
    assert score_precisao_qc(_wfc("P-DDA", "proteomica"), study(qc="pool,correcao_lote"),
                             rx(tipo_qc=Q_R0324, cv_qc_pct="20")) == 3


def test_qc_parent_vocabulary_checked_even_with_rx_value(study, rx):
    with pytest.raises(UnknownValue, match="S1.*qc"):
        score_precisao_qc(_wfc("M-UNT", "metabolomica"), study(qc="algo estranho"), rx(tipo_qc="pooled QC"))


# ---- M8: tipo_padrao que declara ausencia de padrao (sem comecar por negacao) ----
@pytest.mark.parametrize("text", [P_R0324, P_R0334, "no spiked-in standard reported", "sem padrao relatado"])
def test_quant_states_no_standard_is_0(text, wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=text)) == 0


@pytest.mark.parametrize("text", [R0188, R0642, "internal standard mix; iRT peptides"])
def test_quant_affirmed_nonisotopic_still_1(text, wf_p_tgt, study, rx):
    assert score_rigor_quant(wf_p_tgt, study(), rx(tipo_padrao=text)) == 1


# ---- overrides de correcao ----
def _write_ovc(tmp_path, rows):
    p = tmp_path / "ovc.csv"
    p.write_text("wf_id;correcao;motivo;local;citacao" + chr(10) + chr(10).join(rows) + chr(10), encoding="utf-8-sig")
    return p


def test_load_overrides_correcao_ok(tmp_path):
    p = _write_ovc(tmp_path, ["S1-M1;nao;m;Methods;q", "S2-M1;sim;m;Results;q"])
    assert load_overrides_correcao(p, tipos_path=_tipos(tmp_path)) == {"S1-M1": "nao", "S2-M1": "sim"}


@pytest.mark.parametrize("rows,msg", [
    (["S1-M1;nao;m;l;q", "S1-M1;sim;m;l;q"], "duplicado"),
    (["S9-M1;nao;m;l;q"], "tipos_workflow"),
    (["S1-M1;talvez;m;l;q"], "sim ou nao"),
    (["S1-M1;nao;m;l;"], "citacao"),
    (["S1-M1;nao;m;;q"], "local"),
])
def test_load_overrides_correcao_errors(tmp_path, rows, msg):
    with pytest.raises(ValueError, match=msg):
        load_overrides_correcao(_write_ovc(tmp_path, rows), tipos_path=_tipos(tmp_path))


def test_real_override_files_validate():
    cob = load_overrides_cobertura(cm_scoring.OVERRIDES_COB_PATH)
    assert cob and all(v == "NR" or v.isdigit() for v in cob.values())
    cor = load_overrides_correcao(cm_scoring.OVERRIDES_CORR_PATH)
    assert cor and set(cor.values()) <= {"sim", "nao"}


def test_score_all_applies_correction_override():
    wfs, bio, rxw = _frames()
    bio.loc[0, "qc"] = "pool,correcao_lote"
    rxw.loc["S1", "cv_qc_pct"] = "10"
    assert score_all(wfs, bio, rxw).loc[0, "precisao_qc"] == 3
    assert score_all(wfs, bio, rxw, overrides_correcao={"S1-M1": "nao"}).loc[0, "precisao_qc"] == 2


def test_score_all_ignores_note_columns_for_fi_status():
    wfs, bio, rxw = _frames()
    rxw.loc["S2", :] = "FI"
    rxw["nota_tipo_qc"] = ["", "SI not obtained"]
    out = score_all(wfs, bio, rxw)
    assert pd.isna(out.loc[1, "completude"])


# ---- final review I1: n_features de estudo nao pode valer para varias camadas/etapas sem override ----
def _frames_two_layers(n_features="624"):
    wfs, bio, rxw = _frames()
    wfs = pd.concat([wfs, pd.DataFrame([["S1-L1", "S1", "lipidomica", "unica", "L-UNT"]], columns=wfs.columns)],
                    ignore_index=True)
    bio.loc[0, "n_features"] = n_features
    return wfs, bio, rxw


def test_score_all_fails_on_study_count_shared_by_two_layers():
    wfs, bio, rxw = _frames_two_layers()
    with pytest.raises(ValueError, match="S1-L1|S1-M1"):
        score_all(wfs, bio, rxw)


def test_score_all_shared_count_ok_with_overrides():
    wfs, bio, rxw = _frames_two_layers()
    out = score_all(wfs, bio, rxw, overrides_cobertura={"S1-M1": "106", "S1-L1": "NR"})
    assert out.set_index("wf_id").loc["S1-L1", "cobertura"] == "NR"


def test_score_all_shared_count_ok_when_study_count_is_nr():
    wfs, bio, rxw = _frames_two_layers("nao informado")
    out = score_all(wfs, bio, rxw)
    assert out.set_index("wf_id").loc["S1-L1", "cobertura"] == "NR"


def test_score_all_verification_stage_does_not_need_override():
    wfs, bio, rxw = _frames()
    extra = pd.DataFrame([["S1-P2", "S1", "metabolomica", "verificacao", "M-TGT"]], columns=wfs.columns)
    out = score_all(pd.concat([wfs, extra], ignore_index=True), bio, rxw)
    assert out.set_index("wf_id").loc["S1-P2", "cobertura"] == "NR"


@pytest.mark.parametrize("txt", ["descoberta: 9678 peptideos/1196 proteinas, MRM: 307 peptideos/146 proteinas",
                                 "6735 nao-alvo, 108 alvo, 1070 lipidios"])
def test_score_all_fails_on_stage_or_layer_prefixed_count_without_override(txt):
    wfs, bio, rxw = _frames()
    bio.loc[0, "n_features"] = txt
    with pytest.raises(ValueError, match="S1-M1"):
        score_all(wfs, bio, rxw)
    assert score_all(wfs, bio, rxw, overrides_cobertura={"S1-M1": "146"}).loc[0, "cobertura"] in (1, 2, 3)


# ---- final review I2: o campo QC da completude usa a mesma fonte/precedencia da precisao ----
from cm_scoring import completeness_flags, qc_type_status  # noqa: E402


def test_qc_type_status_precedence(study, rx):
    wf = _wfc("M-UNT", "metabolomica")
    assert qc_type_status(wf, study(qc="nao informado"), rx(tipo_qc="pooled QC")) == "valor"
    assert qc_type_status(wf, study(qc="pool"), rx(tipo_qc="no QC sample type described")) == "NR"
    assert qc_type_status(wf, study(qc="pool"), rx(tipo_qc=Q_R0436)) == "valor"
    assert qc_type_status(wf, study(qc="pool"), rx(tipo_qc="FI")) == "FI"
    assert qc_type_status(wf, study(qc="pool"), rx()) == "valor"  # tipo_qc NR -> qc do estudo
    assert qc_type_status(wf, study(qc="nao informado"), rx()) == "NR"


def test_completude_qc_follows_reextraction(study):
    s = study(separacao="RP", ionizacao="ESI+", aquisicao="DDA", qc="nao informado")
    assert completude(s, "metabolomica", qc_status="valor") == 0.0
    assert completude(s, "metabolomica", qc_status="NR") == 0.25
    assert completude(s, "metabolomica", qc_status="FI") == 0.0  # FI sai do denominador (3 campos)
    s2 = study(separacao="nao informado", ionizacao="ESI+", aquisicao="DDA", qc="pool")
    assert completude(s2, "metabolomica", qc_status="FI") == pytest.approx(1 / 3)


def test_score_all_completude_uses_rx_qc():
    wfs, bio, rxw = _frames()
    rxw.loc["S2", "tipo_qc"] = "pooled QC"  # qc do estudo S2 e "nao informado"
    assert score_all(wfs, bio, rxw).loc[1, "completude"] == 0.0


def test_completeness_flags_match_score_all_and_figure_source():
    wfs, bio, rxw = _frames()
    rxw.loc["S1", "tipo_qc"] = "no QC sample type described"
    flags = completeness_flags(wfs, bio, rxw)
    assert bool(flags.loc[0, "qc"]) is True and bool(flags.loc[1, "qc"]) is True
    out = score_all(wfs, bio, rxw)
    assert list(out["completude"]) == list(flags.mean(axis=1))


def test_real_data_qc_completeness_agrees_with_precision():
    """Uma so fonte de verdade: QC 'nao relatado' na completude <=> precisao NR; FI na completude => precisao FI."""
    import cm_data
    import cm_reextraction

    tipos = pd.read_csv(cm_scoring.TIPOS_PATH, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    bio = cm_data.load_biofluid()
    rxw = cm_reextraction.load_wide(cm_scoring.REEX_PATH, notes=("tipo_qc",))
    flags = completeness_flags(tipos, bio, rxw)
    esc = pd.read_csv(cm_scoring.OUT_PATH, sep=";", encoding="utf-8-sig", dtype=str,
                      keep_default_na=False).set_index("wf_id")
    prec = esc.loc[tipos["wf_id"], "precisao_qc"].to_numpy()
    qc = flags["qc"].to_numpy()
    for p, q, w in zip(prec, qc, tipos["wf_id"]):
        if pd.isna(q):
            assert p == "FI", w
        else:
            assert (p == "NR") == bool(q), w
