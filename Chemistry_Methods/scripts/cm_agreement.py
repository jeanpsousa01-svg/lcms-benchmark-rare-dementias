"""Dupla pontuacao cega e concordancia (kappa ponderado quadratico) do benchmark workflow x metrica.

Subcomandos:
  sample  sorteia a amostra estratificada e grava dados/dupla_pontuacao.xlsx (sem os escores do script)
  kappa   --fonte cega (padrao): dupla_pontuacao_cega.csv + escores.csv -> dados/concordancia.csv
          --fonte consenso: dupla_pontuacao.xlsx (revisada) + escores.csv -> dados/concordancia_consenso.csv
"""
import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from sklearn.metrics import cohen_kappa_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cm_data  # noqa: E402
import cm_reextraction  # noqa: E402
from cm_scoring import METRICS  # noqa: E402

SEED = 20261208
LABELS = [0, 1, 2, 3]
STATUS_NR = ("NR", "FI")
N_BOOT = 2000
HEADER = ["wf_id", "doi", "primeiro_autor", "ano", "camada", "tipo", "texto_integral", *METRICS, "fonte_pendente"]
CONC_COLUMNS = ["metrica", "kappa", "ci_low", "ci_high", "n_pares", "concord_pct", "concord_nr_pct", "status",
                "n_boot_validos"]

_DADOS = cm_data.CM / "dados"
TIPOS_PATH = _DADOS / "tipos_workflow.csv"
REEX_PATH = _DADOS / "reextracao.csv"
ESCORES_PATH = _DADOS / "escores.csv"
SHEET_PATH = _DADOS / "dupla_pontuacao.xlsx"
BLIND_PATH = _DADOS / "dupla_pontuacao_cega.csv"
CONC_PATH = _DADOS / "concordancia.csv"
CONC_CONSENSO_PATH = _DADOS / "concordancia_consenso.csv"
REGRAS_PATH = cm_data.CM / "docs" / "regras_pontuacao.md"

INSTRUCOES = [
    "Instruções para a dupla pontuação (planilha cega)",
    "",
    "Pontuar cada workflow lendo artigo e SI, sem consultar escores.csv.",
    "Use FI quando a fonte não estiver disponível e NR quando o dado estiver ausente do artigo e do SI.",
    "Seguir as regras da aba regras.",
    "Devolver a planilha preenchida.",
    "",
    "Preencher as seis colunas de métricas (cobertura a transferibilidade) da aba pontuacao com 0, 1, 2, 3, NR ou FI.",
    "Nenhuma célula pode ficar vazia. A coluna texto_integral abre o artigo pelo DOI.",
    "A coluna fonte_pendente lista campos cujo SI ainda não foi obtido (FI); não é um escore.",
]


# ---------------------------------------------------------------- amostra
def _allocate(sizes: pd.Series, frac: float) -> pd.Series:
    """Proporcional ao tamanho da camada (maiores restos), total round(frac*N), minimo 3 por camada."""
    total = int(round(frac * sizes.sum()))
    raw = sizes * total / sizes.sum()
    base = np.floor(raw).astype(int)
    rest = int(total - base.sum())
    order = (raw - base).sort_values(ascending=False, kind="stable").index
    for k in order[:rest]:
        base[k] += 1
    return np.minimum(np.maximum(base, 3), sizes)


def draw_sample(workflows: pd.DataFrame, frac: float = 0.20, seed: int = SEED) -> pd.DataFrame:
    sizes = workflows.groupby("camada").size()
    alloc = _allocate(sizes, frac)
    parts = [
        workflows[workflows["camada"] == camada].sort_values("wf_id").sample(n=int(n), random_state=seed)
        for camada, n in alloc.items()
    ]
    return pd.concat(parts).sort_values(["camada", "wf_id"]).reset_index(drop=True)


# ---------------------------------------------------------------- planilha cega
def _fonte_pendente(rx, study_id) -> str:
    if rx is None or study_id not in rx.index:
        return ""
    row = rx.loc[study_id]
    fi = [str(c) for c in rx.columns if str(row[c]).strip() == "FI"]
    return "FI: " + ", ".join(fi) if fi else ""


def write_blind_sheet(sample: pd.DataFrame, biofluid: pd.DataFrame, path, rx: pd.DataFrame | None = None) -> None:
    info = biofluid.set_index("id")[["doi", "primeiro_autor", "ano"]]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "pontuacao"
    ws.append(HEADER)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="DDDDDD")
    for r, wf in enumerate(sample.itertuples(index=False), start=2):
        meta = info.loc[wf.id] if wf.id in info.index else pd.Series({"doi": "", "primeiro_autor": "", "ano": ""})
        doi = str(meta["doi"]).strip()
        ws.append([wf.wf_id, doi, meta["primeiro_autor"], meta["ano"], wf.camada, wf.tipo,
                   None, *([None] * len(METRICS)), _fonte_pendente(rx, wf.id) or None])
        if doi:
            link = ws.cell(row=r, column=7, value="https://doi.org/" + doi)
            link.hyperlink = "https://doi.org/" + doi
            link.font = Font(color="0563C1", underline="single")
    last = max(len(sample) + 1, 2)
    dv = DataValidation(type="list", formula1='"0,1,2,3,NR,FI"', allow_blank=True, showErrorMessage=True)
    ws.add_data_validation(dv)
    dv.add(f"H2:M{last}")
    for col, w in zip("ABCDEFGHIJKLMN", (12, 34, 18, 6, 14, 8, 36, 10, 13, 12, 12, 16, 17, 30)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "B2"
    regras = wb.create_sheet("regras")
    for line in REGRAS_PATH.read_text(encoding="utf-8").splitlines():
        regras.append([line])
    regras.column_dimensions["A"].width = 160
    instr = wb.create_sheet("instrucoes")
    for line in INSTRUCOES:
        instr.append([line])
    instr.column_dimensions["A"].width = 120
    instr["A1"].font = Font(bold=True)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


# ---------------------------------------------------------------- kappa
def _norm(x):
    """int 0-3, 'NR' ou 'FI'. Vazio ou fora do vocabulario levanta ValueError."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        raise ValueError("celula vazia")
    s = str(x).strip()
    if s == "":
        raise ValueError("celula vazia")
    if s.upper() in STATUS_NR:
        return s.upper()
    try:
        v = float(s.replace(",", "."))
    except ValueError:
        raise ValueError(f"valor fora do vocabulario: {x!r}") from None
    if not v.is_integer() or int(v) not in LABELS:
        raise ValueError(f"valor fora do vocabulario: {x!r}")
    return int(v)


def _wqk(a, b) -> float:
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore")
        k = cohen_kappa_score(a, b, weights="quadratic", labels=LABELS)
    return float(k) if np.isfinite(k) else float("nan")


def kappa(a, b) -> dict:
    a, b = list(a), list(b)
    if len(a) != len(b):
        raise ValueError("avaliadores com numero diferente de itens")
    na, nb = [_norm(x) for x in a], [_norm(x) for x in b]
    num = [(x, y) for x, y in zip(na, nb) if isinstance(x, int) and isinstance(y, int)]
    n = len(na)
    same_class = sum(isinstance(x, int) == isinstance(y, int) for x, y in zip(na, nb))
    out = {"kappa": None, "ci_low": None, "ci_high": None, "n_pares": len(num),
           "concord_pct": round(100.0 * sum(x == y for x, y in num) / len(num), 2) if num else None,
           "concord_nr_pct": round(100.0 * same_class / n, 2) if n else None,
           "status": "indefinido", "n_boot_validos": 0}
    if len(num) < 2:
        return out
    xa, xb = np.array([p[0] for p in num]), np.array([p[1] for p in num])
    k = _wqk(xa, xb)
    if np.isnan(k):
        return out
    rng = np.random.default_rng(SEED)
    boots = []
    for _ in range(N_BOOT):
        idx = rng.integers(0, len(num), len(num))
        bk = _wqk(xa[idx], xb[idx])
        if not np.isnan(bk):
            boots.append(bk)
    out.update(kappa=k, status="ok", n_boot_validos=len(boots))  # reamostras degeneradas (kappa indefinido) saem
    if boots:
        out["ci_low"], out["ci_high"] = (float(v) for v in np.percentile(boots, [2.5, 97.5]))
    return out


# ---------------------------------------------------------------- comandos
def _cmd_sample() -> int:
    wf = pd.read_csv(TIPOS_PATH, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    sample = draw_sample(wf)
    rx = cm_reextraction.load_wide(REEX_PATH)
    write_blind_sheet(sample, cm_data.load_biofluid(), SHEET_PATH, rx=rx)
    per = sample.groupby("camada").size().to_dict()
    cm_data.append_log(
        "T8",
        f"Dupla pontuacao: amostra estratificada por camada (SEED={SEED}, frac=0.20, minimo 3 por camada); "
        f"n={len(sample)} ({', '.join(f'{k}={v}' for k, v in per.items())}); planilha cega gerada",
        "wf_id sorteados: " + ", ".join(sample["wf_id"]),
        "dupla_pontuacao.xlsx",
    )
    print(f"n={len(sample)} {per}")
    print(", ".join(sample["wf_id"]))
    return 0


def _read_filled(path) -> pd.DataFrame:
    ws = openpyxl.load_workbook(path, data_only=True).worksheets[0]  # aba de pontuacao e sempre a primeira
    rows = list(ws.iter_rows(values_only=True))
    head = list(rows[0])
    df = pd.DataFrame([r for r in rows[1:] if r[0] not in (None, "")], columns=head)
    return df.set_index("wf_id", drop=False)


def _read_blind(path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False)
    df = df[df["wf_id"].str.strip() != ""]
    return df.set_index("wf_id", drop=False)


def _cmd_kappa(fonte: str = "cega") -> int:
    if fonte == "cega":
        sheet, out_path = _read_blind(BLIND_PATH), CONC_PATH
    else:
        sheet, out_path = _read_filled(SHEET_PATH), CONC_CONSENSO_PATH
    esc = pd.read_csv(ESCORES_PATH, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False).set_index("wf_id")
    missing = sorted(set(sheet.index) - set(esc.index))
    if missing:
        raise ValueError("wf_id da planilha ausentes em escores.csv: " + ", ".join(missing))
    for wf_id, row in sheet.iterrows():  # nunca calcular sobre pontuacao incompleta
        for m in METRICS:
            try:
                _norm(row[m])
            except ValueError as e:
                raise ValueError(f"wf_id {wf_id}, metrica {m}: {e}") from None
    rows = []
    for m in METRICS:
        r = kappa(esc.loc[sheet.index, m].tolist(), sheet[m].tolist())
        rows.append({"metrica": m, **r})
    out = pd.DataFrame(rows, columns=CONC_COLUMNS).astype(object)
    for c in ("kappa", "ci_low", "ci_high"):
        out[c] = [("" if v is None else f"{v:.4f}") for v in out[c]]
    for c in ("concord_pct", "concord_nr_pct"):
        out[c] = [("" if v is None else f"{v:.2f}") for v in out[c]]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, sep=";", index=False, encoding="utf-8-sig", lineterminator=chr(10))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("sample", "kappa"))
    ap.add_argument("--fonte", choices=("cega", "consenso"), default="cega",
                    help="fonte da segunda pontuacao no subcomando kappa (padrao: cega)")
    args = ap.parse_args(argv)
    return _cmd_sample() if args.cmd == "sample" else _cmd_kappa(args.fonte)


if __name__ == "__main__":
    sys.exit(main())
