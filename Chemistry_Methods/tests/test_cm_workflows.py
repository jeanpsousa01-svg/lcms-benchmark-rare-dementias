import pandas as pd

from cm_workflows import WORKFLOW_TYPES, assign_workflows, field_for_layer, read_overrides


def test_discovery_plus_verification_splits(row_factory):
    wf = assign_workflows(row_factory(omica="proteomica", aquisicao="DIA,PRM",
                                      padroes_internos="sim (marcados isotopicamente)"))
    assert list(wf["tipo"]) == ["P-DIA", "P-TGT"]
    assert list(wf["etapa"]) == ["descoberta", "verificacao"]


def test_two_layers_give_two_workflows(row_factory):
    wf = assign_workflows(row_factory(omica="metabolomica,lipidomica", abordagem="nao-alvo",
                                      separacao="metabolomica:HILIC, lipidomica:RP"))
    assert sorted(wf["tipo"]) == ["L-UNT", "M-UNT"]
    assert wf["wf_id"].is_unique


def test_kit_beats_targeted(row_factory):
    wf = assign_workflows(row_factory(omica="metabolomica", abordagem="alvo",
                                      preparo_amostra="kit MxP Quant 500"))
    assert wf["tipo"].item() == "K-KIT"


def test_gc_ei_is_orthogonal(row_factory):
    wf = assign_workflows(row_factory(omica="metabolomica", separacao="GC", ionizacao="EI"))
    assert wf["tipo"].item() == "O-ORT"


def test_unresolvable_is_flagged_not_guessed(row_factory):
    wf = assign_workflows(row_factory(omica="proteomica", aquisicao="nao informado",
                                      preparo_amostra="digestao triptica"))
    assert wf["tipo"].item() == "SEM_TIPO"


def test_override_resolves_and_is_marked(row_factory):
    df = row_factory(omica="proteomica", aquisicao="nao informado", id="R9999")
    ov = pd.DataFrame([{"wf_id": "R9999-P1", "tipo": "P-DDA", "evidencia": "Methods: 'top-20 DDA'"}])
    wf = assign_workflows(df, ov)
    assert (wf["tipo"].item(), wf["origem"].item()) == ("P-DDA", "override")


def test_real_data_every_study_typed(biofluid):
    wf = assign_workflows(biofluid, read_overrides())
    assert set(wf["id"]) == set(biofluid["id"])
    assert set(wf["tipo"]) <= set(WORKFLOW_TYPES) | {"SEM_TIPO"}


def test_field_for_layer_pairs_and_bare():
    assert field_for_layer("RP,HILIC", "metabolomica") == "RP,HILIC"
    v = "metabolomica nao-alvo:full-scan, metabolomica alvo:MRM, lipidomica:MRM"
    assert field_for_layer(v, "metabolomica") == "full-scan, MRM"
    assert field_for_layer(v, "lipidomica") == "MRM"
    assert field_for_layer("metabolomica:HILIC, lipidomica:nenhuma", "proteomica") == ""


def test_targeted_only_and_tmt_and_dda(row_factory):
    assert assign_workflows(row_factory(omica="proteomica", aquisicao="MRM"))["tipo"].item() == "P-TGT"
    assert assign_workflows(row_factory(omica="proteomica", aquisicao="DIA"))["tipo"].item() == "P-DIA"
    assert assign_workflows(row_factory(omica="proteomica", aquisicao="nao informado",
                                        preparo_amostra="digestao triptica + TMT"))["tipo"].item() == "P-DDA"
    wf = assign_workflows(row_factory(omica="proteomica", aquisicao="DDA,PRM"))
    assert list(wf["tipo"]) == ["P-DDA", "P-TGT"]


def test_derivatization_and_infusion_orthogonal(row_factory):
    assert assign_workflows(row_factory(omica="metabolomica", abordagem="alvo",
                                        preparo_amostra="derivatizacao MSTFA"))["tipo"].item() == "O-ORT"
    assert assign_workflows(row_factory(omica="lipidomica", abordagem="nao-alvo",
                                        separacao="nenhuma"))["tipo"].item() == "O-ORT"


def test_lipidomics_targeted_and_metabolomics_targeted(row_factory):
    assert assign_workflows(row_factory(omica="lipidomica", abordagem="alvo"))["tipo"].item() == "L-CLS"
    assert assign_workflows(row_factory(omica="metabolomica", abordagem="alvo"))["tipo"].item() == "M-TGT"
    assert assign_workflows(row_factory(omica="metabolomica", abordagem="semi"))["tipo"].item() == "M-UNT"


def test_read_overrides_header_only(tmp_path):
    p = tmp_path / "o.csv"
    p.write_text("wf_id;tipo;evidencia\n", encoding="utf-8-sig")
    ov = read_overrides(p)
    assert list(ov.columns) == ["wf_id", "tipo", "evidencia"] and ov.empty


import pytest


def test_mixed_layer_derivatization_does_not_leak(row_factory):
    # kit in one layer's text beats derivatization (R10); HM kit regex
    wf = assign_workflows(row_factory(omica="metabolomica,lipidomica", abordagem="alvo",
                                      preparo_amostra="3-NPH derivatization for HM Meta assay, HM Lipids Assay",
                                      separacao="RP"))
    assert sorted(wf["tipo"]) == ["K-KIT", "K-KIT"]
    wf = assign_workflows(row_factory(omica="metabolomica", abordagem="alvo",
                                      preparo_amostra="Q600 Metabolite Assay Kit"))
    assert wf["tipo"].item() == "K-KIT"


def test_kit_regex_word_boundaries(row_factory):
    wf = assign_workflows(row_factory(omica="metabolomica", abordagem="alvo",
                                      preparo_amostra="gradient 1p1800 and Q60000 run"))
    assert wf["tipo"].item() == "M-TGT"


def test_orthogonal_plus_lc_gives_two_workflows(row_factory):
    wf = assign_workflows(row_factory(omica="metabolomica", abordagem="nao-alvo", separacao="CE, RP"))
    assert list(wf["tipo"]) == ["O-ORT", "M-UNT"]
    assert wf["wf_id"].is_unique
    assert all("R9" in r for r in wf["regra"])


def test_sub_approach_keys_split_layer(row_factory):
    wf = assign_workflows(row_factory(
        omica="metabolomica,lipidomica", abordagem="semi",
        separacao="metabolomica:HILIC, lipidomica:nenhuma",
        analisador="metabolomica nao-alvo:QTOF, metabolomica alvo:QqQ, lipidomica:QqQ"))
    assert list(wf["tipo"]) == ["M-UNT", "M-TGT", "O-ORT"]
    assert wf["wf_id"].is_unique


def test_bare_token_in_mixed_value_errors(row_factory):
    with pytest.raises(ValueError, match="R0000"):
        assign_workflows(row_factory(omica="metabolomica,lipidomica", abordagem="alvo",
                                     separacao="metabolomica:HILIC, RP"))


def test_override_layer_mismatch_rejected(row_factory):
    df = row_factory(omica="proteomica", aquisicao="nao informado", id="R9999")
    ov = pd.DataFrame([{"wf_id": "R9999-P1", "tipo": "M-UNT", "evidencia": "x"}])
    with pytest.raises(ValueError, match="R9999-P1"):
        assign_workflows(df, ov)
    ov = pd.DataFrame([{"wf_id": "R9999-P1", "tipo": "O-ORT", "evidencia": "x"}])
    assert assign_workflows(df, ov)["tipo"].item() == "O-ORT"


def test_real_data_exact_sem_tipo(biofluid):
    wf = assign_workflows(biofluid, read_overrides())
    assert set(wf.loc[wf["tipo"] == "SEM_TIPO", "wf_id"]) == set()
