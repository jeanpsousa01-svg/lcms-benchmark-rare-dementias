"""Agregacao tipo x metrica (mediana/IQR sobre workflows) e analise de sensibilidade 66 vs 37.

NR (nao relatado) entra no denominador de frac_nr; FI (fonte indisponivel) e contado a parte e nunca vira NR.
Unidade de agregacao: workflows de um tipo, nao estudos. Idempotente: reescreve os quatro CSV a cada execucao.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cm_data  # noqa: E402
from cm_scoring import METRICS  # noqa: E402

DADOS = cm_data.CM / "dados"
SCORES_PATH = DADOS / "escores.csv"
TIPOS_PATH = DADOS / "tipos_workflow.csv"
AGG_PATH = DADOS / "agregado.csv"
SENS_PATH = DADOS / "sensibilidade.csv"
COMP_PATH = DADOS / "completude_tipo.csv"
CONTRAST_PATH = DADOS / "transferibilidade_contraste.csv"

AGG_COLS = ["tipo", "metrica", "mediana", "q1", "q3", "n_pontuados", "n_nr", "n_fi", "frac_nr"]
SENS_COLS = ["tipo", "metrica", "mediana_66", "mediana_37", "delta", "n_66", "n_37"]
COMP_COLS = ["tipo", "completude_mediana", "n", "n_fi"]
CONTRAST_COLS = ["grupo", "n_wf", "n_estudos", "n_zero", "n_zero_sem_modelo", "mediana", "n_externa"]


VALID_TOKENS = frozenset({"0", "1", "2", "3", "NR", "FI"})


def _validate(scores: pd.DataFrame, workflows: pd.DataFrame) -> None:
    s_ids, w_ids = set(scores["wf_id"]), set(workflows["wf_id"])
    if s_ids != w_ids:
        raise ValueError(
            f"wf_id divergente entre escores e tipos_workflow: so em escores={sorted(s_ids - w_ids)}; "
            f"so em tipos_workflow={sorted(w_ids - s_ids)}"
        )
    for m in METRICS:
        bad = scores[~scores[m].astype(str).str.strip().isin(VALID_TOKENS)]
        if len(bad):
            r = bad.iloc[0]
            raise ValueError(f"token invalido {r[m]!r} em escores: wf_id={r['wf_id']} metrica={m}")


def _merge(scores: pd.DataFrame, workflows: pd.DataFrame) -> pd.DataFrame:
    _validate(scores, workflows)
    cols = [c for c in ("wf_id", "id", "tipo") if c in workflows.columns]
    return scores.merge(workflows[cols], on="wf_id", how="inner", validate="one_to_one")


def _numeric(series: pd.Series) -> pd.Series:
    s = series.astype(str).str.strip()
    return pd.to_numeric(s.where(~s.isin(["NR", "FI", "NA", ""]), None), errors="raise").dropna()


def _stats(series: pd.Series) -> dict:
    s = series.astype(str).str.strip()
    vals = _numeric(s)
    n_nr, n_fi = int((s == "NR").sum()), int((s == "FI").sum())
    n = len(vals)
    has = n > 0
    return {
        "mediana": float(vals.median()) if has else np.nan,
        "q1": float(vals.quantile(0.25)) if has else np.nan,
        "q3": float(vals.quantile(0.75)) if has else np.nan,
        "n_pontuados": n, "n_nr": n_nr, "n_fi": n_fi,
        "frac_nr": n_nr / (n + n_nr) if (n + n_nr) else np.nan,
    }


def aggregate(scores: pd.DataFrame, workflows: pd.DataFrame) -> pd.DataFrame:
    df = _merge(scores, workflows)
    rows = []
    for tipo in sorted(df["tipo"].unique()):
        sub = df[df["tipo"] == tipo]
        for m in METRICS:
            rows.append({"tipo": tipo, "metrica": m, **_stats(sub[m])})
    return pd.DataFrame(rows, columns=AGG_COLS)


def completeness_by_type(scores: pd.DataFrame, workflows: pd.DataFrame) -> pd.DataFrame:
    df = _merge(scores, workflows)
    rows = []
    for tipo in sorted(df["tipo"].unique()):
        comp = pd.to_numeric(df.loc[df["tipo"] == tipo, "completude"].replace("", np.nan), errors="raise")
        rows.append({"tipo": tipo,
                     "completude_mediana": float(comp.median()) if comp.notna().any() else np.nan,
                     "n": int(len(comp)), "n_fi": int(comp.isna().sum())})
    return pd.DataFrame(rows, columns=COMP_COLS)


def sensitivity(scores: pd.DataFrame, workflows: pd.DataFrame, biofluid: pd.DataFrame) -> pd.DataFrame:
    _validate(scores, workflows)
    target = set(biofluid.loc[biofluid["alvo_principal"].map(bool), "id"])
    wf37 = workflows[workflows["id"].isin(target)]
    scores37 = scores[scores["wf_id"].isin(wf37["wf_id"])]
    a66 = aggregate(scores, workflows).set_index(["tipo", "metrica"])
    a37 = aggregate(scores37, wf37).set_index(["tipo", "metrica"]) if len(wf37) else a66.iloc[0:0]
    rows = []
    for tipo, m in a66.index:
        m66 = a66.loc[(tipo, m), "mediana"]
        if (tipo, m) in a37.index:
            m37, n37 = a37.loc[(tipo, m), "mediana"], int(a37.loc[(tipo, m), "n_pontuados"])
        else:
            m37, n37 = np.nan, 0
        delta = m37 - m66 if not (pd.isna(m37) or pd.isna(m66)) else np.nan
        rows.append({"tipo": tipo, "metrica": m, "mediana_66": m66, "mediana_37": m37, "delta": delta,
                     "n_66": int(a66.loc[(tipo, m), "n_pontuados"]), "n_37": n37})
    return pd.DataFrame(rows, columns=SENS_COLS)


def _any_target(papel_doenca: str) -> bool:
    """Alguma doenca-alvo (rara) no papel_doenca, como grupo principal ou comparador."""
    for token in str(papel_doenca).split(","):
        base = re.split(r"[(:]", token.strip(), maxsplit=1)[0].strip()
        if base in cm_data.TARGETS:
            return True
    return False


def transfer_contrast(scores: pd.DataFrame, workflows: pd.DataFrame, biofluid: pd.DataFrame) -> pd.DataFrame:
    """C2: transferibilidade por grupo de estudo, com o criterio de inclusao a vista.

    nucleo = doenca rara como grupo principal; outros = os demais; outros_com_comparador_raro = outros com
    doenca rara como comparador; outros_so_clausula_ML = outros sem doenca rara (entraram pela clausula de ML
    com validacao); *_com_modelo = workflows cujo `validacao` (camada) nao e 'NA' (ha modelo ou replicacao,
    mesmo sem validacao). n_zero_sem_modelo = zeros com `validacao` NA (sem modelo e sem replicacao).
    """
    import cm_scoring

    st = biofluid.set_index("id", drop=False)
    d = scores.merge(workflows[["wf_id", "id", "camada"]], on="wf_id")
    d["nucleo"] = d["id"].map(st["alvo_principal"]).astype(bool)
    d["comparador_raro"] = d["id"].map(st["papel_doenca"].map(_any_target)).astype(bool)
    d["val"] = [cm_scoring._layer_value(st.loc[i], "validacao", c).strip() for i, c in zip(d["id"], d["camada"])]
    d["modelo"] = d["val"] != "NA"
    t = d["transferibilidade"].astype(str).str.strip()
    groups = {
        "nucleo": d["nucleo"],
        "outros": ~d["nucleo"],
        "outros_com_comparador_raro": ~d["nucleo"] & d["comparador_raro"],
        "outros_so_clausula_ML": ~d["nucleo"] & ~d["comparador_raro"],
        "nucleo_com_modelo": d["nucleo"] & d["modelo"],
        "outros_com_modelo": ~d["nucleo"] & d["modelo"],
    }
    rows = []
    for g, mask in groups.items():
        sub, ts = d[mask], t[mask]
        v = pd.to_numeric(ts, errors="coerce").dropna()
        rows.append({"grupo": g, "n_wf": int(mask.sum()), "n_estudos": int(sub["id"].nunique()),
                     "n_zero": int((ts == "0").sum()), "n_zero_sem_modelo": int(((ts == "0") & ~sub["modelo"]).sum()),
                     "mediana": float(v.median()) if len(v) else np.nan, "n_externa": int((ts == "3").sum())})
    return pd.DataFrame(rows, columns=CONTRAST_COLS)


def _write(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, sep=";", index=False, encoding="utf-8-sig", lineterminator="\n", na_rep="")


def main(argv=None) -> int:
    read = dict(sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    scores = pd.read_csv(SCORES_PATH, **read)
    workflows = pd.read_csv(TIPOS_PATH, **read)
    biofluid = cm_data.load_biofluid()
    agg = aggregate(scores, workflows)
    sens = sensitivity(scores, workflows, biofluid)
    comp = completeness_by_type(scores, workflows)
    _write(agg, AGG_PATH)
    _write(sens, SENS_PATH)
    _write(comp, COMP_PATH)
    _write(transfer_contrast(scores, workflows, biofluid), CONTRAST_PATH)
    big = sens[sens["delta"].abs() >= 1]
    print(f"{len(big)} celulas com |delta| >= 1 (37 vs 66):")
    for r in big.itertuples():
        print(f"  {r.tipo} {r.metrica}: {r.mediana_66:g} -> {r.mediana_37:g} (delta {r.delta:+g}; n {r.n_66}/{r.n_37})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
