"""Motor de pontuacao do benchmark workflow x metrica (regras em docs/regras_pontuacao.md).

Escores: inteiro, "NR" (nao relatado no artigo nem no SI) ou "FI" (fonte indisponivel).
Valor fora do vocabulario conhecido levanta UnknownValue (estudo e campo na mensagem); nunca vira 0/NR.
"""
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cm_data  # noqa: E402
import cm_reextraction  # noqa: E402
import cm_workflows  # noqa: E402

METRICS = ("cobertura", "identificacao", "rigor_quant", "precisao_qc", "economia_amostra", "transferibilidade")
STATUS = ("NR", "FI", "NA")
UNTARGETED = ("M-UNT", "L-UNT", "O-ORT")
TARGETED = ("M-TGT", "K-KIT", "L-CLS")
DISCOVERY_PROT = ("P-DDA", "P-DIA")
PREANALYTIC = ("hemolise_ou_sangue_LCR", "tempo_ate_congelamento", "material_tubo")
COMPLETUDE_FIELDS = ("separacao", "ionizacao", "aquisicao", "qc")
NI = "nao informado"
TIPOS_PATH = cm_data.CM / "dados" / "tipos_workflow.csv"
REEX_PATH = cm_data.CM / "dados" / "reextracao.csv"
OUT_PATH = cm_data.CM / "dados" / "escores.csv"
OVERRIDES_COB_PATH = cm_data.CM / "dados" / "overrides_cobertura.csv"
OVERRIDES_CORR_PATH = cm_data.CM / "dados" / "overrides_correcao.csv"

_PAIR_KEY = re.compile(r"(?:^|,)\s*(?:metabolomica|lipidomica|proteomica)[^:,()]*:")
# Correcao de lote/deriva em texto livre: termos ancorados (sem "batch" solto nem "deriva", que casava "derivatized").
_DRIFT = re.compile(
    r"correcao_lote|\bSERRF\b|\bLOW?ESS\b|\bQC-R(?:L)?SC\b|combat\b"
    r"|\bbatch[\s-]+(?:effects?[\s-]+)?correct\w*|\bdrift[\s-]+correct\w*|\bcorrect\w*\s+(?:for\s+)?[^.;]{0,40}\bdrifts?\b"
    r"|\bplate[\s-]+factor|\bnormali[sz]\w*\s+(?:to|by|against|using)\s+(?:the\s+)?(?:[\w-]+\s+){0,2}?(?:pool|QC|plate)",
    re.I)
# N2: oracao de correcao negada ("no batch correction ...", "not corrected for drift", "... was not necessary")
# e apagada ate o fim da oracao (. ; ,) antes de _DRIFT; uma correcao afirmada em outra oracao continua valendo.
_CORR_TERM = (r"(?:\bcorrect\w*|\bcorre[cç]\w*|\bnormali[sz]\w*|\bSERRF\b|\bLOW?ESS\b|\bQC-R(?:L)?SC\b"
              r"|\w*combat\b|\bplate[\s-]+factor)")
_CORR_NEG = re.compile(
    r"\b(?:no|not|without|sem|n[aã]o|nenhum\w*)\b[\s-]+(?:[\w-]+[\s-]+){0,3}?" + _CORR_TERM + r"[^.;,]*"
    r"|" + _CORR_TERM + r"[^.;,]{0,40}?\b(?:not\s+(?:necessary|needed|required|applied|performed|done|used)"
    r"|unnecessary|n[aã]o\s+(?:foi|foram|necess\w*))\b[^.;,]*",
    re.I)
_POOL_NEG =re.compile(r"\b(?:sem|no|not|without|nenhum|nenhuma)\b[\s-]+(?:[\w-]+[\s-]+){0,2}?pool\w*", re.I)
_QC_NOT_DESCRIBED = re.compile(r"\b(?:described|reported|stated|mentioned|descrit\w*|relatad\w*)\b", re.I)
_QC_STANDARDS = re.compile(r"standard|padr[aã]o|padroes|\bIS\b|\bISTD\b|blank|branco", re.I)
_SIL = re.compile(r"\bSIL\b|isot|13C|15N|deuter|heavy|pesad|\bd\d+-|\blabell?ed\b", re.I)
_SIL_NEGATED = re.compile(
    r"(?:\b(?:no|not|without)\b[\s-]*|\bnon[\s-]*)(?:stable[\s-]*)?"
    r"(?:isot\w*|SIL\b|13C|15N|deuter\w*|heavy|pesad\w*|label?led\b)(?:[\s-]*label?led\b)?", re.I)
_NEGATIVE = re.compile(r"^(nenhum|nenhuma|none|nao|não|no)\b", re.I)
# M8: oracao de tipo_padrao que nega/declara ausencia de padrao, e oracoes que nao sao padrao de quantificacao
_STD_CLAUSE_NEG = re.compile(r"^(?:nenhum|nenhuma|none|nao|não|no|not|without|sem)\b", re.I)
_STD_CLAUSE_REF = re.compile(
    r"^(?:(?:peptideos\s+)?C?iRT\b|retention[\s-]+time\b|(?:TMT\s+)?(?:master\s+)?pool\b.*\breference\s+channel\b"
    r"|pool\s+TMT\s+como\s+canal\s+de\s+referencia)", re.I)


class UnknownValue(Exception):
    """Valor fora do vocabulario conhecido; a mensagem traz o id do estudo e o campo."""


def _unknown(study, field, value, why=""):
    return UnknownValue(f"estudo {study['id']}, campo {field}: valor inesperado {value!r}" + (f" ({why})" if why else ""))


def _has_sil(text) -> bool:
    """SIL afirmado em texto livre; mencoes negadas ("no stable-isotope-labeled") nao contam."""
    return bool(_SIL.search(_SIL_NEGATED.sub(" ", str(text))))


def _is_val(x) -> bool:
    return str(x).strip() not in STATUS and str(x).strip() != ""


def _layer_value(study, field, camada) -> str:
    value = str(study[field])
    if not _PAIR_KEY.search(value):
        return value
    try:
        return cm_workflows.field_for_layer(value, camada)
    except ValueError as e:
        raise _unknown(study, field, value, str(e)) from None


def _split_top(value: str) -> list[str]:
    """Divide por virgulas fora de parenteses."""
    out, depth, cur = [], 0, []
    for ch in str(value):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return [t for t in out if t]


def _number(text: str):
    m = re.search(r"\d+(?:[.,]\d+)?", str(text))
    return float(m.group(0).replace(",", ".")) if m else None


def _curve_present(rx) -> bool:
    v = str(rx["curva_calibracao"]).strip()
    return _is_val(v) and not _NEGATIVE.match(v)


def _has_fi(rx, *fields) -> bool:
    return any(str(rx[f]).strip() == "FI" for f in fields)


# ---------------------------------------------------------------- identificacao
_MSI_OK = {"1", "2", "3", "4", "NA", NI}


def _msi_tokens(wf, study) -> set[str]:
    raw = _layer_value(study, "nivel_identificacao_MSI", wf["camada"])
    toks = {t.strip() for t in raw.split(",") if t.strip()}
    if not toks:
        raise _unknown(study, "nivel_identificacao_MSI", raw, "vazio")
    bad = toks - _MSI_OK
    if bad:
        raise _unknown(study, "nivel_identificacao_MSI", raw, f"token {sorted(bad)[0]!r} fora do vocabulario")
    return toks


def score_identificacao(wf: pd.Series, study: pd.Series, rx: pd.Series):
    tipo = wf["tipo"]
    if tipo in UNTARGETED:
        toks = _msi_tokens(wf, study)
        levels = sorted(int(t) for t in toks if t.isdigit())
        if levels:
            return {1: 3, 2: 2, 3: 1, 4: 1}[levels[0]]
        if "NA" in toks:
            raise _unknown(study, "nivel_identificacao_MSI", "NA", f"MSI NA em workflow nao-alvo ({tipo})")
        return "NR"
    if tipo in TARGETED:
        toks = _msi_tokens(wf, study)
        if "1" in toks:
            return 3  # MSI 1 decide, mesmo com curva FI (R20)
        if _has_fi(rx, "curva_calibracao"):
            return "FI"
        return 3 if _curve_present(rx) else 2
    if tipo == "P-TGT":
        if _has_fi(rx, "tipo_padrao"):
            return "FI"
        return 3 if _has_sil(rx["tipo_padrao"]) and _is_val(rx["tipo_padrao"]) else 2
    if tipo in DISCOVERY_PROT:
        if _has_fi(rx, "fdr"):
            return "FI"
        fdr = str(rx["fdr"]).strip()
        if not _is_val(fdr):
            if fdr == "NA":
                raise _unknown(study, "fdr", fdr, "NA em proteomica de descoberta")
            return "NR"
        try:
            fdr_v = float(fdr.replace(",", "."))
        except ValueError:
            raise _unknown(study, "fdr", fdr, "esperado fracao, ex. 0.01") from None
        if fdr_v > 0.01:
            return 1  # decidido so pelo FDR (R20)
        if _has_fi(rx, "min_peptideos"):
            return "FI"
        pep = str(rx["min_peptideos"]).strip()
        pep_v = _number(pep) if _is_val(pep) else None
        if _is_val(pep) and pep_v is None:
            raise _unknown(study, "min_peptideos", pep)
        return 2 if (fdr_v <= 0.01 and pep_v is not None and pep_v >= 2) else 1
    raise ValueError(f"{wf['wf_id']}: tipo de workflow sem regra de identificacao: {tipo!r}")


# ---------------------------------------------------------------- rigor_quant
def _affirms_standard(tp: str) -> bool:
    """Alguma oracao (separada por ';') afirma um padrao? Oracoes negadas ("no spiked-in standard reported")
    e oracoes que so descrevem canal de referencia TMT ou peptideos de tempo de retencao (iRT) nao contam (M8)."""
    clauses = [c.strip() for c in str(tp).split(";") if c.strip()]
    return any(not _STD_CLAUSE_NEG.match(c) and not _STD_CLAUSE_REF.match(c) for c in clauses)


def score_rigor_quant(wf: pd.Series, study: pd.Series, rx: pd.Series):
    if _has_fi(rx, "tipo_padrao"):
        return "FI"
    tp = str(rx["tipo_padrao"]).strip()
    if _is_val(tp):
        if _has_sil(tp):
            if _has_fi(rx, "curva_calibracao"):
                return "FI"
            return 3 if _curve_present(rx) else 2
        if _NEGATIVE.match(tp) or not _affirms_standard(tp):
            return 0
        return 1
    pi = _layer_value(study, "padroes_internos", wf["camada"]).strip()
    if pi == "sim (marcados isotopicamente)":
        return 2
    if pi == "sim (outros)":
        return 1
    if pi == "nao":
        return 0
    if pi == NI:
        return "NR"
    raise _unknown(study, "padroes_internos", pi)


# ---------------------------------------------------------------- precisao_qc
_QC_OK = {"pool", "correcao_lote", "brancos", "nenhum", NI, "deriva", "drift", "QC-RLSC", "LOESS"}
_QC_CORR_TOKENS = {"correcao_lote", "deriva", "drift", "QC-RLSC", "LOESS"}


def score_precisao_qc(wf: pd.Series, study: pd.Series, rx: pd.Series):
    """QC: tipo da amostra de QC vem da reextracao (se tiver valor), senao do `qc` do estudo.
    Correcao de lote/deriva = token do `qc` do estudo (camada) OU termo ancorado em `tipo_qc`/nota da reextracao;
    um override por evidencia (`wf['correcao']` = sim/nao) decide sozinho."""
    if _has_fi(rx, "tipo_qc"):
        return "FI"
    raw = _layer_value(study, "qc", wf["camada"])
    toks = {t.strip() for t in raw.split(",") if t.strip()}
    if not toks or toks - _QC_OK:
        raise _unknown(study, "qc", raw, "fora do vocabulario")
    src = str(rx["tipo_qc"]).strip()
    nota = str(rx.get("nota_tipo_qc", "") or "")
    corr = bool(toks & _QC_CORR_TOKENS)
    if _is_val(src):
        corr = corr or bool(_DRIFT.search(_CORR_NEG.sub(" ", src + " ; " + nota)))
        pool = "pool" in _POOL_NEG.sub(" ", src).lower()
        nenhum = other = False
        if _NEGATIVE.match(src):
            if _QC_STANDARDS.search(src):
                other = True  # "no QC sample ...; internal-standard recovery ..." -> so padroes (1)
            elif not _QC_NOT_DESCRIBED.search(src):
                nenhum = True  # nenhum QC explicito (0); "no QC ... described" fica NR
        else:
            other = not pool and not corr
    else:
        nenhum, pool = "nenhum" in toks, "pool" in toks
        other = "brancos" in toks
    ov = wf.get("correcao", "")
    ov = "" if ov is None or (not isinstance(ov, str) and pd.isna(ov)) else str(ov).strip()
    if ov:
        corr = ov == "sim"
    if pool:
        if corr and _has_fi(rx, "cv_qc_pct"):
            return "FI"  # CV decide 3 vs 2 so neste caso (R20)
        return 3 if (corr and _is_val(rx["cv_qc_pct"])) else 2
    if other or corr:
        return 1
    if nenhum:
        return 0
    return "NR"


# ---------------------------------------------------------------- economia_amostra
def score_economia_amostra(wf: pd.Series, study: pd.Series, rx: pd.Series):
    vol = str(rx["volume_uL"]).strip()
    if vol == "FI":
        return "FI"
    if vol == "NR":
        return "NR"
    n = _number(vol) if _is_val(vol) else None
    if n is None:
        raise _unknown(study, "volume_uL", vol, "esperado numero em uL")
    if re.search(r"m\s*[lL]\b", vol) and not re.search(r"[uµμ]\s*[lL]", vol):
        n *= 1000
    base = 3 if n <= 20 else 2 if n <= 100 else 1
    items = list(PREANALYTIC)
    if re.search(r"plasma|soro", str(study["matriz"]), re.I):
        items.append("jejum")
    reported = sum(_is_val(rx[i]) for i in items)
    n_fi = sum(str(rx[i]).strip() == "FI" for i in items)
    if reported < 2 <= reported + n_fi:
        return "FI"  # o desconto depende de dado indisponivel (R20)
    return max(0, base - 1) if reported < 2 else base


# ---------------------------------------------------------------- transferibilidade
def score_transferibilidade(wf: pd.Series, study: pd.Series, rx: pd.Series):
    raw = _layer_value(study, "validacao", wf["camada"])
    toks = _split_top(raw)
    if not toks:
        raise _unknown(study, "validacao", raw, "vazio")
    levels = []
    for t in toks:
        if t.startswith("externa"):
            levels.append(3)
        elif t.startswith("holdout"):
            levels.append(2)
        elif t.startswith("CV"):
            levels.append(1)
        elif t in ("nenhuma", "NA"):
            levels.append(0)
        elif t == NI:
            continue
        else:
            raise _unknown(study, "validacao", raw, f"token {t!r} fora do vocabulario")
    return max(levels) if levels else "NR"


# ---------------------------------------------------------------- completude / cobertura
def qc_type_status(wf: pd.Series, study: pd.Series, rx: pd.Series) -> str:
    """Status do tipo de QC ('valor', 'NR' ou 'FI') com a mesma fonte e precedencia de score_precisao_qc (I2):
    `tipo_qc` da reextracao primeiro; `tipo_qc` NR/NA cai para o `qc` do estudo (camada)."""
    if _has_fi(rx, "tipo_qc"):
        return "FI"
    src = str(rx["tipo_qc"]).strip()
    if _is_val(src):
        if _NEGATIVE.match(src) and not _QC_STANDARDS.search(src) and _QC_NOT_DESCRIBED.search(src):
            return "NR"
        return "valor"
    return "NR" if _layer_value(study, "qc", wf["camada"]).strip() in ("", NI) else "valor"


def _field_flags(study: pd.Series, camada: str, qc_status: str | None = None) -> dict:
    """1.0 = campo nao relatado, 0.0 = relatado, NaN = FI (fora do denominador)."""
    out = {f: float(_layer_value(study, f, camada).strip() in ("", NI)) for f in COMPLETUDE_FIELDS}
    if qc_status is not None:
        out["qc"] = np.nan if qc_status == "FI" else float(qc_status == "NR")
    return out


def completude(study: pd.Series, camada: str, fi: bool = False, qc_status: str | None = None):
    """Fracao dos quatro campos nao relatados. `qc_status` (de qc_type_status) substitui o `qc` do estudo;
    QC FI sai do denominador. None (R19) so com a fonte totalmente indisponivel."""
    if fi:
        return None
    flags = [v for v in _field_flags(study, camada, qc_status).values() if not np.isnan(v)]
    return sum(flags) / len(flags)


def completeness_flags(workflows: pd.DataFrame, biofluid: pd.DataFrame, rx: pd.DataFrame | None = None) -> pd.DataFrame:
    """Fonte unica da completude por campo (escores e Fig. 2): linhas = workflows, colunas = COMPLETUDE_FIELDS.
    Sem `rx`, o QC vem so do `qc` do estudo."""
    studies = biofluid.set_index("id", drop=False)
    rows = []
    for _, wf in workflows.iterrows():
        study = studies.loc[wf["id"]]
        qc = qc_type_status(wf, study, rx.loc[wf["id"]]) if rx is not None else None
        rows.append(_field_flags(study, wf["camada"], qc))
    return pd.DataFrame(rows, index=workflows.index, columns=list(COMPLETUDE_FIELDS), dtype=float)


def _first_int(text: str):
    m = re.search(r"\d{1,3}(?:[.,]\d{3})+(?!\d)|\d+", str(text))
    return int(re.sub(r"[.,]", "", m.group(0))) if m else None


def _count_or_none(text):
    """Contagem medida de n_features; 'nao informado (...)' e NR (o numero descreve diferenciais/painel)."""
    plain = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().strip().lower()
    if plain.startswith("nao informado"):
        return None
    return _first_int(text)


_SCOPED_COUNT = re.compile(
    r"\b(?:descoberta|discovery|verificacao|verification|MRM|PRM|SRM)\s*:"
    r"|\bnao-alvo\b.*\balvo\b|\buntargeted\b.*\btargeted\b"
    r"|\blipid\w*\b.*\bmetabol|\bmetabol\w*\b.*\blipid", re.I)


def check_coverage_scope(wfs: pd.DataFrame, overrides: dict[str, str] | None) -> None:
    """I1 (fail-closed): um `n_features` de estudo so vale sozinho para um unico workflow de contagem.
    Falha se o mesmo numero cobriria >= 2 workflows nao-verificacao do estudo, ou se o texto separa
    contagens por etapa/camada ("descoberta:", "MRM:", "nao-alvo/alvo", metabolitos e lipidios),
    sem override por evidencia para o workflow."""
    ov = overrides or {}
    counting = wfs if "etapa" not in wfs.columns else wfs[wfs["etapa"] != "verificacao"]
    bad = []
    for sid, grp in counting.groupby("id"):
        txt = str(grp["n_features"].iloc[0])
        if _count_or_none(txt) is None:
            continue
        scoped = bool(_SCOPED_COUNT.search(unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()))
        if len(grp) > 1 or scoped:
            bad += [w for w in grp["wf_id"] if w not in ov]
    if bad:
        raise ValueError("n_features do estudo usado por varias camadas/etapas sem override de cobertura: "
                         + ", ".join(sorted(bad)))


def score_cobertura(workflows: pd.DataFrame) -> pd.Series:
    out = pd.Series("NR", index=workflows.index, dtype=object)
    n = workflows["n_features"].map(_count_or_none)
    if "etapa" in workflows.columns:
        n = n.where(workflows["etapa"] != "verificacao")
    for _, idx in workflows.groupby("camada").groups.items():
        vals = n.loc[idx].dropna().astype(float)
        if vals.empty:
            continue
        p33, p67 = np.quantile(vals, [1 / 3, 2 / 3])
        for i, v in vals.items():
            out.loc[i] = 1 if v <= p33 else 2 if v <= p67 else 3
    return out


def _load_overrides(path, col, ok, what, tipos_path=None) -> dict[str, str]:
    """Le um arquivo de override com evidencia (wf_id;<col>;motivo;local;citacao). Falha alto em qualquer inconsistencia."""
    df = pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    missing = {"wf_id", col, "motivo", "local", "citacao"} - set(df.columns)
    if missing:
        raise ValueError(f"{Path(path).name}: colunas ausentes: {sorted(missing)}")
    known = set(pd.read_csv(tipos_path or TIPOS_PATH, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)["wf_id"])
    out: dict[str, str] = {}
    for _, r in df.iterrows():
        wf_id, val = r["wf_id"].strip(), r[col].strip()
        if wf_id in out:
            raise ValueError(f"override de {what} duplicado: {wf_id}")
        if wf_id not in known:
            raise ValueError(f"override de {what}: {wf_id} nao existe em tipos_workflow.csv")
        err = ok(val)
        if err:
            raise ValueError(f"override de {what} {wf_id}: {col} {err}, veio {val!r}")
        for c in ("citacao", "local"):
            if not r[c].strip():
                raise ValueError(f"override de {what} {wf_id}: {c} vazio")
        out[wf_id] = val
    return out


def load_overrides_cobertura(path, tipos_path=None) -> dict[str, str]:
    """Overrides de `n_features` com evidencia (wf_id -> inteiro ou 'NR')."""
    return _load_overrides(path, "n_features", lambda v: "" if v == "NR" or re.fullmatch(r"\d+", v)
                           else "deve ser inteiro ou NR", "cobertura", tipos_path)


def load_overrides_correcao(path, tipos_path=None) -> dict[str, str]:
    """Overrides da correcao de lote/deriva por workflow (wf_id -> 'sim'/'nao'), com local e citacao da fonte."""
    return _load_overrides(path, "correcao", lambda v: "" if v in ("sim", "nao") else "deve ser sim ou nao",
                           "correcao", tipos_path)


# ---------------------------------------------------------------- orquestracao
_SCORERS = {
    "identificacao": score_identificacao, "rigor_quant": score_rigor_quant,
    "precisao_qc": score_precisao_qc, "economia_amostra": score_economia_amostra,
    "transferibilidade": score_transferibilidade,
}


def score_all(workflows: pd.DataFrame, biofluid: pd.DataFrame, rx: pd.DataFrame,
              overrides_cobertura: dict[str, str] | None = None,
              overrides_correcao: dict[str, str] | None = None) -> pd.DataFrame:
    sem = workflows[workflows["tipo"] == "SEM_TIPO"]
    if len(sem):
        raise ValueError("workflows SEM_TIPO (tipar via overrides antes de pontuar): " + ", ".join(sem["wf_id"]))
    studies = biofluid.set_index("id", drop=False)
    for label, have in (("biofluid", studies.index), ("reextracao", rx.index)):
        missing = sorted(set(workflows["id"]) - set(have))
        if missing:
            raise ValueError(f"estudos ausentes em {label}: {', '.join(missing)}")
    wfs = workflows.reset_index(drop=True).copy()
    wfs["n_features"] = wfs["id"].map(studies["n_features"])
    check_coverage_scope(wfs, overrides_cobertura)
    for wf_id, val in (overrides_cobertura or {}).items():  # override com evidencia substitui o n_features do workflow
        wfs.loc[wfs["wf_id"] == wf_id, "n_features"] = val
    wfs["correcao"] = wfs["wf_id"].map(overrides_correcao or {}).fillna("")
    cob = score_cobertura(wfs)
    rows = []
    for i, wf in wfs.iterrows():
        study, rxr = studies.loc[wf["id"]], rx.loc[wf["id"]]
        row = {"wf_id": wf["wf_id"], "cobertura": cob.loc[i]}
        for m, fn in _SCORERS.items():
            row[m] = fn(wf, study, rxr)
        cells = rxr.reindex([c for c in rxr.index if c in cm_reextraction.FIELDS])
        fi = bool((cells.astype(str).str.strip() == "FI").all())  # R19: fonte totalmente indisponivel (so os 13 campos)
        row["completude"] = completude(study, wf["camada"], fi=fi, qc_status=qc_type_status(wf, study, rxr))
        rows.append(row)
    return pd.DataFrame(rows, columns=["wf_id", *METRICS, "completude"])


def _fmt(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (bool, np.bool_)):
        return str(int(v))
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        return str(int(v)) if float(v).is_integer() else repr(float(v))
    return str(v)


def main(argv=None) -> int:
    workflows = pd.read_csv(TIPOS_PATH, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    overrides = load_overrides_cobertura(OVERRIDES_COB_PATH) if OVERRIDES_COB_PATH.exists() else None
    ov_corr = load_overrides_correcao(OVERRIDES_CORR_PATH) if OVERRIDES_CORR_PATH.exists() else None
    rx = cm_reextraction.load_wide(REEX_PATH, notes=("tipo_qc",))
    scores = score_all(workflows, cm_data.load_biofluid(), rx, overrides, ov_corr)
    out = scores[["wf_id", *METRICS, "completude"]].astype(object).copy()
    out["completude"] = [
        "" if (c is None or pd.isna(c)) else f"{round(float(c), 3):.3f}".rstrip("0").rstrip(".") for c in scores["completude"]
    ]
    for m in METRICS:
        out[m] = [_fmt(v) for v in scores[m]]
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_PATH, sep=";", index=False, encoding="utf-8-sig", lineterminator=chr(10))
    return 0


if __name__ == "__main__":
    sys.exit(main())
