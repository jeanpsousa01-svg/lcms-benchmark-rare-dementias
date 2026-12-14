"""Folha de reextracao dirigida (formato longo), validador e leitura em formato largo."""
import re
from pathlib import Path

import pandas as pd

FIELDS = [
    "tipo_qc", "cv_qc_pct", "volume_uL", "lod_loq", "curva_calibracao", "n_pontos_curva",
    "tipo_padrao", "fdr", "min_peptideos", "jejum", "hemolise_ou_sangue_LCR",
    "tempo_ate_congelamento", "material_tubo",
]
STATUS = ("valor", "NR", "FI", "NA")
COLS = ["id", "doi", "campo", "status", "valor", "local", "nota"]
NUMERIC = ("volume_uL", "cv_qc_pct", "n_pontos_curva", "min_peptideos")
INTEGER = ("n_pontos_curva", "min_peptideos")
PROTEOMIC_ONLY = ("fdr", "min_peptideos")
_NUM = re.compile(r"^\d+(\.\d+)?$")


def make_template(biofluid: pd.DataFrame, path) -> None:
    rows = [[r["id"], r["doi"], f, "", "", "", ""] for _, r in biofluid.iterrows() for f in FIELDS]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=COLS).to_csv(path, sep=";", index=False, encoding="utf-8-sig")


def _na_allowed(campo: str, study: pd.Series) -> bool:
    if campo in PROTEOMIC_ONLY:
        return "proteomica" not in study["omica"]
    if campo == "jejum":
        tokens = {t.strip() for t in study["matriz"].split(",") if t.strip()}
        return tokens == {"LCR"}
    return False


def validate(df: pd.DataFrame, biofluid: pd.DataFrame | None = None) -> list[str]:
    """Erros de validacao. Com `biofluid`, checa tambem completude (id x campo) e a regra de NA."""
    errs: list[str] = []
    base = {r["id"]: r for _, r in biofluid.iterrows()} if biofluid is not None else None
    for _, r in df.iterrows():
        tag = f"{r['id']}/{r['campo']}"
        st, val, loc = str(r["status"]).strip(), str(r["valor"]).strip(), str(r["local"]).strip()
        if r["campo"] not in FIELDS:
            errs.append(f"{tag}: campo desconhecido")
        if base is not None and r["id"] not in base:
            errs.append(f"{tag}: id desconhecido (fora da base)")
        if st not in STATUS:
            errs.append(f"{tag}: status invalido {st!r}")
            continue
        if st == "valor":
            if not val:
                errs.append(f"{tag}: status valor exige valor")
            if not loc:
                errs.append(f"{tag}: status valor exige local")
            if val and r["campo"] in NUMERIC and not _NUM.match(val):
                errs.append(f"{tag}: valor numerico esperado, veio {val!r}")
            if val and r["campo"] in INTEGER and _NUM.match(val) and "." in val:
                errs.append(f"{tag}: inteiro esperado, veio {val!r}")
            if val and r["campo"] == "fdr" and (not _NUM.match(val) or not 0 < float(val) <= 0.1):
                errs.append(f"{tag}: fdr deve ser fracao em (0, 0.1] (ex. 0.01), veio {val!r}")
        elif val:
            errs.append(f"{tag}: status {st} exige valor vazio")
        if st == "NA":
            if r["campo"] not in PROTEOMIC_ONLY + ("jejum",):
                errs.append(f"{tag}: NA nao permitido neste campo")
            elif base is not None and r["id"] in base and not _na_allowed(r["campo"], base[r["id"]]):
                errs.append(f"{tag}: NA nao permitido neste estudo (campo se aplica)")
    dup = df[df.duplicated(["id", "campo"], keep="first")]
    for _, r in dup.iterrows():
        errs.append(f"{r['id']}/{r['campo']}: linha duplicada")
    if base is not None:
        have = set(zip(df["id"], df["campo"]))
        for rid in base:
            for f in FIELDS:
                if (rid, f) not in have:
                    errs.append(f"{rid}/{f}: falta linha")
    return errs


def load_wide(path, notes=()) -> pd.DataFrame:
    """Formato largo (id x 13 campos). `notes` acrescenta colunas `nota_<campo>` com a nota da reextracao."""
    df = pd.read_csv(path, sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
    bad = df[~df["status"].isin(STATUS)]
    if len(bad):
        raise ValueError(
            f"status invalido/vazio em {len(bad)} linha(s), ex. {bad.iloc[0]['id']}/{bad.iloc[0]['campo']}"
        )
    df["cel"] = df["valor"].where(df["status"] == "valor", df["status"])
    wide = df.pivot(index="id", columns="campo", values="cel").reindex(columns=FIELDS)
    for campo in notes:
        if campo not in FIELDS:
            raise ValueError(f"nota de campo desconhecido: {campo}")
        nota = df[df["campo"] == campo].set_index("id")["nota"]
        wide[f"nota_{campo}"] = nota.reindex(wide.index).fillna("")
    return wide
