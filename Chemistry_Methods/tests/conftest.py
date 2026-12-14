import sys
from pathlib import Path

import pytest

_CM = Path(__file__).resolve().parents[1]
for _p in (_CM / "scripts", _CM.parent / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import cm_data  # noqa: E402

# Entradas que nao sao distribuidas no deposito/repositorio GitHub: os testes que dependem delas sao
# pulados quando faltam (no projeto existem, e nada e pulado).
CROSSREF_CACHE = cm_data.REPO / "referencias" / "cache"
JASMS_DOCX = cm_data.REPO / "saida" / "manuscrito_JASMS_final_ING.docx"


def needs(path: Path, what: str):
    """skipif pela ausencia de uma entrada nao distribuida, com o motivo no texto."""
    path = Path(path)
    try:
        rel = path.relative_to(cm_data.REPO).as_posix()
    except ValueError:
        rel = path.as_posix()
    return pytest.mark.skipif(not path.exists(), reason=f"needs {what} (not distributed: {rel})")


NEEDS_CACHE = needs(CROSSREF_CACHE, "the Crossref metadata cache")
NEEDS_JASMS = needs(JASMS_DOCX, "the earlier JASMS manuscript used by the text-recycling check")


@pytest.fixture(scope="session")
def biofluid():
    return cm_data.load_biofluid()


@pytest.fixture
def row_factory():
    import pandas as pd

    cols = list(
        pd.read_csv(cm_data.EXTRACAO, sep=";", encoding="utf-8-sig", dtype=str, nrows=0).columns
    )

    def make(**kw):
        row = {c: "nao informado" for c in cols}
        row["id"] = "R0000"
        row.update(kw)
        return pd.DataFrame([row], dtype=str)

    return make


@pytest.fixture
def ms(tmp_path):
    """ms(**partes) escreve um manuscrito minimo valido em tmp_path e devolve o diretorio."""

    def make(title="Benchmarking Reporting Practice in Biofluid Omics", abstract="A short abstract.",
             keywords=("Benchmarking", "Lipidomics"), ga_text="A short graphical abstract text.",
             body="Plain body text.", display_items=5):
        d = tmp_path / "manuscrito"
        d.mkdir(exist_ok=True)
        kw = "\n".join(keywords)
        (d / "00_front.md").write_text(
            f"## Title\n\n{title}\n\n## Abstract\n\n{abstract}\n\n## Keywords\n\n{kw}\n\n"
            f"## Graphical Abstract Text\n\n{ga_text}\n",
            encoding="utf-8",
        )
        (d / "01_body.md").write_text(f"# Introduction\n\n{body}\n", encoding="utf-8")
        caps = "\n\n".join(f"**Figure {i}.** Caption {i}." for i in range(1, display_items + 1))
        (d / "02_display.md").write_text(caps + "\n", encoding="utf-8")
        return d

    return make


@pytest.fixture
def known_doi():
    import pandas as pd

    df = pd.read_csv(cm_data.EXTRACAO, sep=";", encoding="utf-8-sig", dtype=str)
    return df["doi"].dropna().iloc[0].strip()


# ---- fixtures sinteticas do motor de pontuacao (Task 6) ----
def _wf(tipo, camada, etapa="unica", wf_id="S1-X1"):
    import pandas as pd

    return pd.Series({"wf_id": wf_id, "id": "S1", "camada": camada, "etapa": etapa, "tipo": tipo})


@pytest.fixture
def wf_m_unt():
    return _wf("M-UNT", "metabolomica", wf_id="S1-M1")


@pytest.fixture
def wf_p_tgt():
    return _wf("P-TGT", "proteomica", wf_id="S1-P1")


@pytest.fixture
def study():
    import pandas as pd

    base = {
        "id": "S1", "matriz": "plasma", "omica": "metabolomica", "qc": "nao informado",
        "nivel_identificacao_MSI": "nao informado", "validacao": "nao informado",
        "padroes_internos": "nao informado", "n_features": "nao informado",
        "separacao": "nao informado", "ionizacao": "nao informado", "aquisicao": "nao informado",
    }

    def make(**kw):
        return pd.Series({**base, **kw})

    return make


@pytest.fixture
def rx():
    import pandas as pd

    fields = ["tipo_qc", "cv_qc_pct", "volume_uL", "lod_loq", "curva_calibracao", "n_pontos_curva",
              "tipo_padrao", "fdr", "min_peptideos", "jejum", "hemolise_ou_sangue_LCR",
              "tempo_ate_congelamento", "material_tubo"]

    def make(**kw):
        return pd.Series({**{f: "NR" for f in fields}, **kw})

    return make


@pytest.fixture
def rx_empty(rx):
    return rx()


# ---- fixture sintetica da dupla pontuacao (Task 8) ----
@pytest.fixture
def workflows_fixture(biofluid):
    """12 workflows sinteticos: 4 por camada, ids de estudos reais do biofluid."""
    import pandas as pd

    ids = list(biofluid["id"])
    rows = []
    for k, (camada, tipo) in enumerate((("metabolomica", "M-UNT"), ("lipidomica", "L-UNT"), ("proteomica", "P-DDA"))):
        for j in range(4):
            sid = ids[(k * 4 + j) % len(ids)]
            rows.append({"wf_id": f"{sid}-{camada[0].upper()}{j + 1}", "id": sid, "camada": camada,
                         "etapa": "unica", "tipo": tipo})
    return pd.DataFrame(rows)
