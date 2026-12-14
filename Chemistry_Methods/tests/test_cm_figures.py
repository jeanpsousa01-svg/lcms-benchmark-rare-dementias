import matplotlib
import pandas as pd
import PIL.Image
import pytest

matplotlib.use("Agg")

from cm_figures import (  # noqa: E402
    DPI, apply_style, completeness_table, fig1_scheme, fig2_completeness, fig3_heatmap,
    fig4_quant_vs_transfer, fig5_roadmap, graphical_abstract, main,
)

DOUBLE = [fig1_scheme, fig2_completeness, fig3_heatmap, fig5_roadmap]


def _syn_agg(fi=1):
    rows = []
    for tipo in ("M-UNT", "P-DDA"):
        for m in ("cobertura", "identificacao", "rigor_quant", "precisao_qc", "economia_amostra", "transferibilidade"):
            rows.append(dict(tipo=tipo, metrica=m, mediana="2.0", q1="1.0", q3="3.0", n_pontuados="7",
                             n_nr="2", n_fi=str(fi), frac_nr="0.25"))
    # celula sem pontuados
    rows[-1].update(mediana="", q1="", q3="", n_pontuados="0", n_nr="3", n_fi="0", frac_nr="1.0")
    return pd.DataFrame(rows, dtype=str)


def _size(out):
    return PIL.Image.open(out).size


@pytest.mark.parametrize("fn,width_cm", [(fig3_heatmap, 17.8), (fig4_quant_vs_transfer, 8.4)])
def test_width_and_dpi(fn, width_cm, tmp_path):
    out = tmp_path / "f.png"
    fn(out)
    w, h = _size(out)
    assert abs(w - round(width_cm / 2.54 * 300)) <= 3


@pytest.mark.parametrize("fn", DOUBLE + [fig4_quant_vs_transfer, graphical_abstract])
def test_dpi_300_metadata(fn, tmp_path):
    out = tmp_path / "f.png"
    fn(out)
    assert round(PIL.Image.open(out).info["dpi"][0]) == DPI == 300


@pytest.mark.parametrize("fn", DOUBLE)
def test_double_column_width(fn, tmp_path):
    out = tmp_path / "f.png"
    fn(out)
    w, h = _size(out)
    assert abs(w - round(17.8 / 2.54 * 300)) <= 3 and 300 < h < 2400


def test_ga_fits_box(tmp_path):
    graphical_abstract(tmp_path / "ga.png")
    w, h = PIL.Image.open(tmp_path / "ga.png").size
    assert w <= round(5.5 / 2.54 * 300) + 3 and h <= round(5.0 / 2.54 * 300) + 3


def test_style_minimum_font():
    apply_style()
    assert matplotlib.rcParams["font.size"] >= 7 and matplotlib.rcParams["font.family"] == ["sans-serif"]


def test_heatmap_synthetic_shows_fi_and_nr(tmp_path):
    fig = fig3_heatmap(tmp_path / "h.png", agg=_syn_agg(fi=2))
    texts = [t.get_text() for ax in fig.axes for t in ax.texts]
    assert any("FI 2" in t for t in texts)
    assert any("NR 25%" in t and "n=7" in t for t in texts)
    assert not any(t.strip() == "FI 0" for t in texts)


def test_heatmap_no_fi_marker_when_zero(tmp_path):
    fig = fig3_heatmap(tmp_path / "h.png", agg=_syn_agg(fi=0))
    texts = [t.get_text() for ax in fig.axes for t in ax.texts]
    import re
    assert not any(re.search(r"^FI \d+$", ln) for t in texts for ln in t.split("\n"))


def test_completeness_table_synthetic():
    tipos = pd.DataFrame({"wf_id": ["A-M1", "A-L1", "B-M1"], "id": ["A", "A", "B"],
                          "camada": ["metabolomica", "lipidomica", "metabolomica"],
                          "tipo": ["M-UNT", "L-UNT", "M-UNT"]})
    bio = pd.DataFrame({"id": ["A", "B"],
                        "separacao": ["metabolomica: RP, lipidomica: nao informado", "HILIC"],
                        "ionizacao": ["ESI+", "nao informado"],
                        "aquisicao": ["", "DDA"], "qc": ["pool", "nao informado"]})
    t = completeness_table(tipos, bio)
    assert t.loc["M-UNT", "n"] == 2 and t.loc["L-UNT", "n"] == 1
    assert t.loc["L-UNT", "separacao"] == 1.0 and t.loc["M-UNT", "separacao"] == 0.0
    assert t.loc["M-UNT", "ionizacao"] == 0.5
    assert t.loc["L-UNT", "aquisicao"] == 1.0  # vazio conta como ausente


def test_fig2_synthetic_runs(tmp_path):
    tipos = pd.DataFrame({"wf_id": ["A-M1"], "id": ["A"], "camada": ["metabolomica"], "tipo": ["M-UNT"]})
    bio = pd.DataFrame({"id": ["A"], "separacao": ["RP"], "ionizacao": ["nao informado"],
                        "aquisicao": ["DDA"], "qc": ["pool"]})
    fig = fig2_completeness(tmp_path / "f2.png", tipos=tipos, biofluid=bio)
    texts = [t.get_text() for ax in fig.axes for t in ax.texts]
    assert any("100%" in t and "n=1" in t for t in texts)


def test_fig4_reports_exclusions(tmp_path):
    esc = pd.DataFrame({"wf_id": ["a", "b", "c", "d"], "rigor_quant": ["1", "NR", "FI", "3"],
                        "transferibilidade": ["2", "1", "1", "0"]})
    tipos = pd.DataFrame({"wf_id": list("abcd"), "camada": ["metabolomica", "lipidomica", "proteomica", "proteomica"]})
    fig = fig4_quant_vs_transfer(tmp_path / "f4.png", escores=esc, tipos=tipos)
    texts = " ".join(t.get_text() for ax in fig.axes for t in ax.texts)
    assert "2 excluded" in texts and "NR 1" in texts and "FI 1" in texts


def test_main_real_data(tmp_path):
    main(tmp_path)
    names = sorted(p.name for p in tmp_path.glob("*.png"))
    assert names == ["Fig1_benchmark_scheme.png", "Fig2_completeness.png", "Fig3_heatmap.png",
                     "Fig4_quant_vs_transfer.png", "Fig5_roadmap.png", "GA.png"]


def test_fig1_label_states_core_count(biofluid):
    from cm_figures import fig1_label

    label = fig1_label(biofluid)
    assert "37 rare-dementia core" in label and "LC-MS" not in label
    assert "rare-dementia core" not in fig1_label(biofluid.drop(columns=["alvo_principal"]))

def test_completeness_table_qc_uses_reextraction_first():
    """I2: o campo QC da Fig. 2 le tipo_qc da reextracao antes do qc do estudo; FI sai do denominador."""
    tipos = pd.DataFrame({"wf_id": ["A-M1", "B-M1", "C-M1"], "id": ["A", "B", "C"],
                          "camada": ["metabolomica"] * 3, "tipo": ["M-UNT"] * 3})
    bio = pd.DataFrame({"id": ["A", "B", "C"], "separacao": ["RP"] * 3, "ionizacao": ["ESI+"] * 3,
                        "aquisicao": ["DDA"] * 3, "qc": ["nao informado", "pool", "pool"]})
    fields = ["tipo_qc", "cv_qc_pct", "volume_uL", "lod_loq", "curva_calibracao", "n_pontos_curva",
              "tipo_padrao", "fdr", "min_peptideos", "jejum", "hemolise_ou_sangue_LCR",
              "tempo_ate_congelamento", "material_tubo"]
    rx = pd.DataFrame({f: ["NR"] * 3 for f in fields}, index=pd.Index(["A", "B", "C"], name="id"))
    rx.loc["A", "tipo_qc"] = "pooled QC"
    rx.loc["B", "tipo_qc"] = "no QC sample type described"
    rx.loc["C", "tipo_qc"] = "FI"
    t = completeness_table(tipos, bio, rx=rx)
    assert t.loc["M-UNT", "qc"] == 0.5  # A relatado, B nao relatado, C FI fora
    assert t.loc["M-UNT", "n_qc"] == 2 and t.loc["M-UNT", "n"] == 3


def test_fig3_legend_wording(tmp_path):
    """M5: FI = fonte indisponivel; NR% tem como denominador os workflows com escore numerico ou NR (sem FI)."""
    fig = fig3_heatmap(tmp_path / "h.png", agg=_syn_agg(fi=2))
    texts = " ".join(t.get_text() for ax in fig.axes for t in ax.texts)
    assert "source unavailable" in texts and "insufficient information" not in texts
    assert "numeric or NR score" in texts


def test_fig1_label_does_not_overclaim_si(biofluid):
    from cm_figures import fig1_label

    for lab in (fig1_label(biofluid), fig1_label(biofluid.drop(columns=["alvo_principal"]))):
        assert "re-extracted in full" not in lab and "SI where obtained" in lab


def test_ga_heading_states_scope(tmp_path):
    """M10: o titulo do GA cobre GC/CE/infusao direta e os estudos fora do nucleo."""
    from cm_figures import graphical_abstract

    fig = graphical_abstract(tmp_path / "ga.png")
    texts = " ".join(t.get_text() for t in fig.texts)
    assert "related conditions" in texts and "LC-MS workflows" not in texts
