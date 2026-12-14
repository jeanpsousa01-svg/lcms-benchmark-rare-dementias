import pandas as pd
import pytest

from cm_reextraction import FIELDS, STATUS, load_wide, make_template, validate

COLS = ["id", "doi", "campo", "status", "valor", "local", "nota"]


def one_row(id="R0000", campo="volume_uL", status="NR", valor="", local="", nota=""):
    return pd.DataFrame([[id, "10.1/x", campo, status, valor, local, nota]], columns=COLS, dtype=str)


def test_status_vocabulary():
    assert STATUS == ("valor", "NR", "FI", "NA")


def test_template_has_all_ids_and_fields(biofluid, tmp_path):
    make_template(biofluid, tmp_path / "r.csv")
    df = pd.read_csv(tmp_path / "r.csv", sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    assert len(df) == 66 * len(FIELDS)
    assert list(df.columns) == COLS


def test_value_requires_location():
    df = one_row(campo="volume_uL", status="valor", valor="50", local="")
    assert any("local" in e for e in validate(df))


def test_nr_and_fi_must_be_empty():
    assert validate(one_row(status="NR", valor="")) == []
    assert validate(one_row(status="FI", valor="x"))


def test_bad_status():
    assert validate(one_row(status="talvez"))
    assert validate(one_row(status=""))


def test_numeric_fields_checked():
    assert validate(one_row(campo="cv_qc_pct", status="valor", valor="ca. 15", local="Methods"))
    assert validate(one_row(campo="cv_qc_pct", status="valor", valor="15", local="Methods")) == []


def test_fdr_is_fraction():
    assert validate(one_row(campo="fdr", status="valor", valor="1%", local="Methods"))
    assert validate(one_row(campo="fdr", status="valor", valor="1", local="Methods"))
    assert validate(one_row(campo="fdr", status="valor", valor="0.1", local="Methods")) == []
    assert validate(one_row(campo="fdr", status="valor", valor="0.2", local="Methods"))
    assert validate(one_row(campo="fdr", status="valor", valor="0.01", local="Methods")) == []
    assert validate(one_row(campo="fdr", status="valor", valor="5", local="Methods"))


def test_na_only_where_not_applicable(biofluid):
    row = biofluid.iloc[0]
    # NA is never allowed for hemolise, nor for fields outside the NA-able set
    assert validate(one_row(campo="hemolise_ou_sangue_LCR", status="NA"))
    assert validate(one_row(campo="volume_uL", status="NA"))
    assert validate(one_row(campo="fdr", status="NA", valor="x"))
    no_prot = biofluid[~biofluid["omica"].str.contains("proteomica")].iloc[0]
    prot = biofluid[biofluid["omica"].str.contains("proteomica")].iloc[0]
    sub = lambda r: biofluid[biofluid["id"] == r["id"]]
    ok = one_row(id=no_prot["id"], campo="fdr", status="NA")
    assert [e for e in validate(ok, sub(no_prot)) if "NA" in e] == []
    bad = one_row(id=prot["id"], campo="fdr", status="NA")
    assert any("NA" in e for e in validate(bad, sub(prot)))
    bad2 = one_row(id=prot["id"], campo="min_peptideos", status="NA")
    assert any("NA" in e for e in validate(bad2, sub(prot)))


def test_jejum_na_only_for_csf_only(biofluid):
    lcr = biofluid[biofluid["matriz"] == "LCR"].iloc[0]
    other = biofluid[biofluid["matriz"] != "LCR"].iloc[0]
    sub = lambda r: biofluid[biofluid["id"] == r["id"]]
    errs = lambda r: [e for e in validate(one_row(id=r["id"], campo="jejum", status="NA"), sub(r)) if "NA" in e]
    assert errs(lcr) == []
    assert errs(other)


def test_complete_template_flags_missing_and_unknown(biofluid, tmp_path):
    p = tmp_path / "r.csv"
    make_template(biofluid, p)
    df = pd.read_csv(p, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    errs = validate(df, biofluid)
    assert errs  # blank status everywhere
    full = df.assign(status="NR")
    full.loc[(full["campo"].isin(["fdr", "min_peptideos"])) & (~full["id"].isin(
        biofluid[biofluid["omica"].str.contains("proteomica")]["id"])), "status"] = "NA"
    assert validate(full, biofluid) == []
    assert any("falta" in e for e in validate(full.iloc[1:], biofluid))
    assert any("desconhecido" in e for e in validate(pd.concat([full, one_row(id="ZZZ")]), biofluid))


def test_load_wide(biofluid, tmp_path):
    p = tmp_path / "r.csv"
    make_template(biofluid, p)
    df = pd.read_csv(p, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df["status"] = "NR"
    i0 = df.index[(df["campo"] == "volume_uL")][0]
    df.loc[i0, ["status", "valor", "local"]] = ["valor", "50", "Methods"]
    i1 = df.index[(df["campo"] == "jejum")][0]
    df.loc[i1, "status"] = "FI"
    i2 = df.index[(df["campo"] == "fdr")][0]
    df.loc[i2, "status"] = "NA"
    df.to_csv(p, sep=";", index=False, encoding="utf-8-sig")
    w = load_wide(p)
    assert list(w.columns) == FIELDS and len(w) == 66
    first = df.loc[i0, "id"]
    assert w.loc[first, "volume_uL"] == "50"
    assert w.loc[df.loc[i1, "id"], "jejum"] == "FI"
    assert w.loc[df.loc[i2, "id"], "fdr"] == "NA"
    assert w.loc[first, "material_tubo"] == "NR"


def test_load_wide_with_notes(biofluid, tmp_path):
    p = tmp_path / "r.csv"
    make_template(biofluid, p)
    df = pd.read_csv(p, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df["status"] = "NR"
    i0 = df.index[(df["campo"] == "tipo_qc")][0]
    df.loc[i0, ["status", "valor", "local", "nota"]] = ["valor", "pooled QC", "Methods", "weekly LOESS drift correction"]
    df.to_csv(p, sep=";", index=False, encoding="utf-8-sig")
    w = load_wide(p, notes=("tipo_qc",))
    assert list(w.columns) == FIELDS + ["nota_tipo_qc"]
    assert w.loc[df.loc[i0, "id"], "nota_tipo_qc"] == "weekly LOESS drift correction"
    assert list(load_wide(p).columns) == FIELDS
    with pytest.raises(ValueError, match="desconhecido"):
        load_wide(p, notes=("xyz",))


def test_integer_fields():
    for c in ("n_pontos_curva", "min_peptideos"):
        assert validate(one_row(campo=c, status="valor", valor="5.5", local="Methods"))
        assert validate(one_row(campo=c, status="valor", valor="5", local="Methods")) == []
    assert validate(one_row(campo="volume_uL", status="valor", valor="2.5", local="Methods")) == []


def test_duplicate_rows_flagged():
    df = pd.concat([one_row(), one_row()])
    assert any("duplicad" in e for e in validate(df))
