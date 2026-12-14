"""Tipagem dos workflows LC-MS (um por camada omica e por etapa) dos estudos de biofluido."""
import csv
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cm_data  # noqa: E402

WORKFLOW_TYPES = ("P-DDA", "P-DIA", "P-TGT", "K-KIT", "M-TGT", "M-UNT", "L-UNT", "L-CLS", "O-ORT")
LAYER_OF = {
    "P-DDA": "proteomica", "P-DIA": "proteomica", "P-TGT": "proteomica",
    "K-KIT": None, "M-TGT": "metabolomica", "M-UNT": "metabolomica",
    "L-UNT": "lipidomica", "L-CLS": "lipidomica", "O-ORT": None,
}
LAYERS = ("proteomica", "metabolomica", "lipidomica")
OUT = cm_data.CM / "dados" / "tipos_workflow.csv"
OVERRIDES = cm_data.CM / "dados" / "overrides_tipos.csv"
OV_COLS = ["wf_id", "tipo", "evidencia"]
OUT_COLS = ["wf_id", "id", "camada", "etapa", "tipo", "regra", "origem"]
KIT_RE = re.compile(r"Biocrates|AbsoluteIDQ|MxP|\bp150\b|\bp180\b|Lipidyzer|HM Meta|HM Lipid|\bQ[0-9]{3}\b", re.I)


def _tokens(value: str) -> list[str]:
    return [t.strip() for t in str(value).split(",") if t.strip()]


def _pairs(value: str):
    return [(p.split(":", 1)[0].strip(), p.split(":", 1)[1].strip()) if ":" in p else (None, p)
            for p in _tokens(value)]


def field_for_layer(value: str, camada: str, sub: str | None = None) -> str:
    """Valor do campo para a camada: pares `camada:valor` (chave comeca pela camada) ou o valor inteiro.

    Valor misto (pares + token sem `:`) e erro. Com `sub` ("alvo"/"nao-alvo"), so entram as chaves
    `camada` (sem sufixo) e `camada <sub>`.
    """
    value = str(value)
    pairs = _pairs(value)
    if not any(k for k, _ in pairs):
        return value
    bare = [v for k, v in pairs if k is None]
    if bare:
        raise ValueError(f"valor misto com token sem camada {bare!r} em {value!r}")
    picked = []
    for k, v in pairs:
        if not k.startswith(camada):
            continue
        if sub is not None and k not in (camada, f"{camada} {sub}"):
            continue
        picked.append(v)
    return ", ".join(picked)


def _subapproaches(row, camada) -> list[str]:
    subs = []
    for c in ("separacao", "ionizacao", "analisador", "aquisicao"):
        for k, _ in _pairs(row[c]):
            if k and k.startswith(camada + " "):
                sub = k[len(camada) + 1:].strip()
                if sub in ("alvo", "nao-alvo") and sub not in subs:
                    subs.append(sub)
    return subs if len(subs) > 1 else []


def read_overrides(path: Path = OVERRIDES) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    return df[OV_COLS].copy() if len(df) else pd.DataFrame(columns=OV_COLS)


def _protein(row, layer_acq):
    acq = set(_tokens(layer_acq))
    disc = acq & {"DDA", "DIA"}
    tgt = acq & {"PRM", "MRM"}
    tmt = "TMT" in row["preparo_amostra"].upper()
    if disc and tgt:
        d = "P-DIA" if "DIA" in disc else "P-DDA"
        return [("descoberta", d, "R1: DDA/DIA + PRM/MRM -> descoberta (DIA->P-DIA, senao P-DDA) + verificacao P-TGT"),
                ("verificacao", "P-TGT", "R1: DDA/DIA + PRM/MRM -> verificacao P-TGT")]
    if tgt:
        return [("unica", "P-TGT", "R1: so PRM/MRM -> P-TGT")]
    if "DIA" in acq:
        return [("unica", "P-DIA", "R1: so DIA -> P-DIA")]
    if "DDA" in acq:
        return [("unica", "P-DDA", "R1: DDA -> P-DDA")]
    if tmt:
        return [("unica", "P-DDA", "R1: TMT em preparo_amostra -> P-DDA")]
    return [("unica", "SEM_TIPO", "R6: aquisicao proteomica nao permite tipar")]


def _small(row, camada, sep, ion, ab):
    """Lista de (etapa, tipo, regra) para uma camada metabolomica/lipidomica."""
    if KIT_RE.search(row["preparo_amostra"]) or KIT_RE.search(row["analisador"]):
        return [("unica", "K-KIT", "R2/R10: kit comercial (Biocrates/AbsoluteIDQ/MxP/p150/p180/Lipidyzer/HM/Q###) -> K-KIT")]
    st, it = set(_tokens(sep)), set(_tokens(ion))
    if ab == "alvo":
        lc = ("M-TGT", "R4: metabolomica alvo -> M-TGT") if camada == "metabolomica" else              ("L-CLS", "R5: lipidomica alvo -> L-CLS")
    elif ab in ("nao-alvo", "semi"):
        lc = ("M-UNT", "R4: metabolomica nao-alvo/semi -> M-UNT") if camada == "metabolomica" else              ("L-UNT", "R5: lipidomica nao-alvo/semi -> L-UNT")
    else:
        lc = None
    if (st & {"GC", "CE", "nenhuma"}) and (st & {"RP", "HILIC"}):
        out = [("unica", "O-ORT", "R9: plataforma ortogonal (GC/CE/nenhuma) + modo LC na mesma camada -> O-ORT")]
        out.append(("unica", lc[0], "R9: " + lc[1]) if lc else
                   ("unica", "SEM_TIPO", "R9: modo LC presente mas abordagem nao permite tipar"))
        return out
    if st & {"GC", "CE"}:
        return [("unica", "O-ORT", "R3: separacao GC/CE -> O-ORT")]
    if "EI" in it:
        return [("unica", "O-ORT", "R3: ionizacao EI -> O-ORT")]
    if st == {"nenhuma"}:
        return [("unica", "O-ORT", "R3: separacao nenhuma (infusao direta) -> O-ORT")]
    if "deriva" in row["preparo_amostra"].lower():
        return [("unica", "O-ORT", "R3: derivatizacao em preparo_amostra -> O-ORT")]
    if lc:
        return [("unica", *lc)]
    return [("unica", "SEM_TIPO", "R6: nenhuma regra se aplica")]


def assign_workflows(df: pd.DataFrame, overrides: pd.DataFrame | None = None) -> pd.DataFrame:
    ov = {}
    if overrides is not None and len(overrides):
        for _, o in overrides.iterrows():
            if o["tipo"] not in WORKFLOW_TYPES:
                raise ValueError(f"override {o['wf_id']}: tipo invalido {o['tipo']!r}")
            ov[o["wf_id"]] = o
    rows = []
    for _, r in df.iterrows():
        layers = [t for t in _tokens(r["omica"]) if t in LAYERS]
        if not layers:
            raise ValueError(f"{r['id']}: campo omica sem camada reconhecida: {r['omica']!r}")
        for camada in layers:
            try:
                if camada == "proteomica":
                    steps = _protein(r, field_for_layer(r["aquisicao"], camada))
                else:
                    subs = _subapproaches(r, camada) or [None]
                    steps = []
                    for sub in subs:
                        f = lambda c: field_for_layer(r[c], camada, sub)  # noqa: E731
                        got = _small(r, camada, f("separacao"), f("ionizacao"), sub or r["abordagem"])
                        if sub:
                            got = [("descoberta" if sub == "nao-alvo" else "verificacao", t, f"R11 ({sub}): {w}")
                                   for _, t, w in got]
                        steps += got
            except ValueError as e:
                raise ValueError(f"{r['id']} ({camada}): {e}") from None
            for k, (etapa, tipo, regra) in enumerate(steps, 1):
                wf_id = f"{r['id']}-{camada[0].upper()}{k}"
                origem = "regra"
                if wf_id in ov:
                    tipo = ov.pop(wf_id)["tipo"]
                    if LAYER_OF[tipo] not in (None, camada):
                        raise ValueError(f"override {wf_id}: tipo {tipo} e de outra camada ({camada})")
                    origem, regra = "override", "override (ver overrides_tipos.csv)"
                rows.append([wf_id, r["id"], camada, etapa, tipo, regra, origem])
    if ov:
        raise ValueError(f"overrides sem workflow correspondente: {sorted(ov)}")
    return pd.DataFrame(rows, columns=OUT_COLS)


def _log_once(decisao, motivo, afeta):
    if cm_data.LOG.exists():
        old = pd.read_csv(cm_data.LOG, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
        if ((old["task"] == "T2") & (old["decisao"] == decisao)).any():
            return
    cm_data.append_log("T2", decisao, motivo, afeta)


def main() -> int:
    df = cm_data.load_biofluid()
    wf = assign_workflows(df, read_overrides())
    wf.to_csv(OUT, sep=";", index=False, encoding="utf-8-sig", lineterminator="\n")
    sil = df.set_index("id")["padroes_internos"]
    nosil = wf[(wf["tipo"] == "P-TGT") & (wf["id"].map(sil) != "sim (marcados isotopicamente)")]
    if len(nosil):
        _log_once("P-TGT sem SIL mantido como P-TGT",
                  "a ausencia de padrao isotopico pesa no rigor quantitativo, nao no tipo",
                  ",".join(sorted(set(nosil["id"]))))
    print(wf.groupby(["tipo", "camada"]).size().to_string())
    sem = wf[wf["tipo"] == "SEM_TIPO"]
    if len(sem):
        print("SEM_TIPO:", ", ".join(sem["wf_id"]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
