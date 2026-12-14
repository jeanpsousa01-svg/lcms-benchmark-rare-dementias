"""Carga dos 66 estudos de biofluido (plasma/soro/LCR) e log de decisoes."""
import csv
import re
from datetime import date
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
CM = REPO / "Chemistry_Methods"
EXTRACAO = REPO / "dados" / "extracao.csv"
LOG = CM / "dados" / "log_decisoes.csv"
LOG_HEADER = ["data", "task", "decisao", "motivo", "afeta"]

TARGETS = frozenset(
    {"FTD", "PPA", "CBD/CBS", "PSP", "HD", "VaD", "ARD", "FTD-pre", "HD-pre"}
)


def is_target_main(papel_doenca: str) -> bool:
    for token in str(papel_doenca).split(","):
        token = token.strip()
        base = re.split(r"[(:]", token, maxsplit=1)[0].strip()
        if base in TARGETS and token.endswith("principal"):
            return True
    return False


def load_biofluid(path: Path = EXTRACAO) -> pd.DataFrame:
    df = pd.read_csv(
        path, sep=";", encoding="utf-8-sig", dtype=str, keep_default_na=False
    )
    mask = (df["elegivel_texto_completo"] == "SIM") & df["matriz"].str.contains(
        "plasma|soro|LCR", case=False, regex=True
    )
    out = df[mask].reset_index(drop=True).copy()
    out["alvo_principal"] = out["papel_doenca"].map(is_target_main)
    return out


def append_log(task: str, decisao: str, motivo: str, afeta: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    novo = not LOG.exists() or LOG.stat().st_size == 0
    with open(LOG, "a", encoding="utf-8-sig" if novo else "utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        if novo:
            w.writerow(LOG_HEADER)
        w.writerow([date.today().isoformat(), task, decisao, motivo, afeta])
