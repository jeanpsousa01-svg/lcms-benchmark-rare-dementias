"""Supporting Information da review Chemistry_Methods: Tabela S1 (XLSX) e SI (.docx).

- `table_s1(biofluid, workflows, scores, rx)`: uma linha por workflow (estudo, tipo, 6 escores,
  completude e, para cada campo reextraido, o valor e o `local`). `rx` e a folha longa
  `dados/reextracao.csv` (id;doi;campo;status;valor;local;nota).
- `write_xlsx(df, path)`: aba "README" (descricao de cada coluna) + aba "Table S1".
- `build_si(out_docx, ...)`: monta `si/S*.md` (S0 = sumario) num .docx; as citacoes continuam a
  numeracao da lista principal (`main_dois`) e a funcao devolve os DOIs citados so no SI, na ordem
  de aparicao, para `cm_build.build(..., extra_dois=...)`. Marcadores `{{table:nome}}` viram tabelas
  geradas dos CSV de `dados/` (nenhum numero e copiado a mao).

Uso:  python Chemistry_Methods/scripts/cm_supplementary.py [--out DIR] [--deposit]
      (Tabela S1 + copia do GA em saida/; com --deposit, atualiza deposito/ sem tocar README e LICENSE)
"""
import argparse
import fnmatch
import json
import math
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

import pandas as pd

_ROOT_SCRIPTS = str(Path(__file__).resolve().parents[2] / "scripts")  # refs.py, check_manuscript.py
if _ROOT_SCRIPTS not in sys.path:
    sys.path.insert(0, _ROOT_SCRIPTS)

import cm_check  # noqa: E402
import cm_data  # noqa: E402
import cm_reextraction  # noqa: E402
from cm_data import CM, REPO  # noqa: E402
from refs import CITE_GROUP, UNCLOSED, _fmt_numbers, _norm  # noqa: E402

DADOS = CM / "dados"
SI_DIR = CM / "si"
READ = dict(sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")
PLACEHOLDER = re.compile(r"\{\{table:([\w-]+)\}\}")
STATUS = ("NR", "FI", "NA")
TABLE_PT = 8

SCORE_COLUMNS = {
    "coverage": "cobertura", "identification_confidence": "identificacao",
    "quantitative_rigor": "rigor_quant", "precision_drift_control": "precisao_qc",
    "sample_economy": "economia_amostra", "transferability": "transferibilidade",
    "reporting_completeness": "completude",
}
LAYER_EN = {"metabolomica": "metabolomics", "lipidomica": "lipidomics", "proteomica": "proteomics"}
STAGE_EN = {"unica": "single", "descoberta": "discovery", "verificacao": "verification"}
MATRIX_EN = {"plasma": "plasma", "soro": "serum", "LCR": "CSF", "tecido cerebral": "brain tissue"}
METRIC_EN = {
    "cobertura": "Coverage", "identificacao": "Identification confidence",
    "rigor_quant": "Quantitative rigor", "precisao_qc": "Precision and drift control",
    "economia_amostra": "Sample economy", "transferibilidade": "Transferability",
}
TIPO_ORDER = ("M-UNT", "M-TGT", "K-KIT", "L-UNT", "L-CLS", "O-ORT", "P-DDA", "P-DIA", "P-TGT")

FIELD_EN = {
    "tipo_qc": "Type of analytical QC sample (pooled QC, commercial QC, replicate, blank, ...)",
    "cv_qc_pct": "Coefficient of variation in QC samples (median or stated limit), %",
    "volume_uL": "Sample volume used per preparation, µL",
    "lod_loq": "Stated limit of detection or quantification (any analyte), with unit",
    "curva_calibracao": "Presence and type of calibration curve (external, matrix-matched, internal "
                        "standard); entries starting with 'nenhuma' (none) state that no curve was used "
                        "and how quantification was done",
    "n_pontos_curva": "Number of calibration levels",
    "tipo_padrao": "Internal standards used (isotope-labeled, analog, commercial mix, none)",
    "fdr": "False discovery rate of proteomic identification, as a fraction",
    "min_peptideos": "Minimum number of peptides to accept a protein",
    "jejum": "Donor fasting before blood collection",
    "hemolise_ou_sangue_LCR": "Hemolysis criterion (plasma, serum) or blood-contamination criterion (CSF)",
    "tempo_ate_congelamento": "Time from collection to freezing (interval or 'frozen within X')",
    "material_tubo": "Collection or storage tube material or type (anticoagulant, polypropylene, ...)",
}

COLUMN_DOC = {
    "wf_id": "Workflow identifier: study identifier, omics layer initial (M, L, P) and workflow number",
    "study_id": "Study identifier in the review database",
    "doi": "DOI of the study",
    "first_author": "First author of the study",
    "year": "Publication year",
    "matrix": "Biofluid(s) analyzed (plasma, serum, CSF; other matrices of the same study are listed too)",
    "rare_dementia_main_group": "yes if a rare dementia is a main study group (37 of 66 studies), no otherwise",
    "omics_layer": "Omics layer of the workflow (metabolomics, lipidomics, proteomics)",
    "stage": "single, or discovery/verification for a study that combined both stages",
    "workflow_type": "Workflow type code (Table 1 of the main text; assignment rules in Supporting "
                     "Information S2)",
    "assignment": "Typing rule that assigned the type (Table S3) or 'manual' (Table S4)",
    "coverage": "Coverage score, 1-3 (within-layer tertiles), NR or FI",
    "identification_confidence": "Identification-confidence score, 1-3, NR or FI",
    "quantitative_rigor": "Quantitative-rigor score, 0-3, NR or FI",
    "precision_drift_control": "Precision and drift-control score, 0-3, NR or FI",
    "sample_economy": "Sample-economy score, 0-3, NR or FI",
    "transferability": "Transferability score, 0-3, NR or FI",
    "reporting_completeness": "Fraction of four method fields (separation, ionization, acquisition, QC) "
                              "left unreported; not part of the scores; empty when every re-extracted "
                              "source was unavailable",
}
for _f, _d in FIELD_EN.items():
    COLUMN_DOC[_f] = (f"Re-extracted field '{_f}': {_d}. Value as recorded (verbatim, mostly English), or "
                      "NR (absent from article and supplementary material), FI (source unavailable) or "
                      "NA (not applicable)")
    COLUMN_DOC[f"{_f}_local"] = f"Location of the '{_f}' value in the article or supplementary file"

README_HEADER = [
    ("Table S1", "Per-workflow benchmark data for: Benchmarking Liquid Chromatography-Mass Spectrometry "
                 "Workflows for Biofluid Proteomics, Metabolomics and Lipidomics in Rare Dementias"),
    ("Content", "One row per analytical workflow (88 workflows from 66 studies): study identification, "
                "workflow type, the six figure-of-merit scores, reporting completeness, and the 13 "
                "re-extracted fields with the location of every value"),
    ("Statuses", "NR = not reported in the article or its supplementary material; FI = source "
                 "unavailable (article or supplementary file not obtained or unreadable; never counted "
                 "as NR); NA = not applicable. Nothing was imputed"),
    ("Language", "Re-extracted values are kept as recorded. A few entries contain Portuguese words: "
                 "nenhuma/nenhum = none; tubos = tubes; padroes isotopicos marcados = isotope-labeled "
                 "standards; curvas externas = external curves; por proteina = per protein; ou = or"),
    ("", ""),
    ("Column", "Description"),
]


# ---------------------------------------------------------------- Table S1
def _rule_code(regra: str, origem: str) -> str:
    if origem == "override":
        return "manual"
    m = re.match(r"(R\d+(?:/R\d+)?)", regra)
    return m.group(1) if m else regra


def _matrix_en(m: str) -> str:
    return ", ".join(MATRIX_EN.get(t.strip(), t.strip()) for t in m.split(",") if t.strip())


def table_s1(biofluid: pd.DataFrame, workflows: pd.DataFrame, scores: pd.DataFrame,
             rx: pd.DataFrame) -> pd.DataFrame:
    bf = biofluid.set_index("id")
    sc = scores.set_index("wf_id")
    rx = rx.copy()
    rx["cel"] = rx["valor"].where(rx["status"] == "valor", rx["status"])
    rx["loc"] = rx["local"].where(rx["status"] == "valor", "")
    cel = rx.pivot(index="id", columns="campo", values="cel")
    loc = rx.pivot(index="id", columns="campo", values="loc")
    rows = []
    for _, w in workflows.iterrows():
        wf, sid = w["wf_id"], w["id"]
        if wf not in sc.index:
            raise ValueError(f"{wf}: no row in the scores table")
        if sid not in bf.index:
            raise ValueError(f"{wf}: study {sid} not in the biofluid base")
        if sid not in cel.index:
            raise ValueError(f"{wf}: study {sid} has no re-extraction rows")
        s = bf.loc[sid]
        row = {
            "wf_id": wf, "study_id": sid, "doi": s["doi"].strip(), "first_author": s["primeiro_autor"],
            "year": s["ano"], "matrix": _matrix_en(s["matriz"]),
            "rare_dementia_main_group": "yes" if bool(s["alvo_principal"]) else "no",
            "omics_layer": LAYER_EN[w["camada"]], "stage": STAGE_EN[w["etapa"]],
            "workflow_type": w["tipo"], "assignment": _rule_code(w["regra"], w["origem"]),
        }
        for col, src in SCORE_COLUMNS.items():
            row[col] = sc.loc[wf, src]
        for f in cm_reextraction.FIELDS:
            v = cel.loc[sid].get(f)
            if v is None or pd.isna(v):
                raise ValueError(f"{wf}: study {sid} has no re-extraction row for {f}")
            row[f] = v
            row[f"{f}_local"] = loc.loc[sid].get(f) or ""
        rows.append(row)
    return pd.DataFrame(rows)


def write_xlsx(df: pd.DataFrame, path) -> None:
    missing = [c for c in df.columns if c not in COLUMN_DOC]
    if missing:
        raise ValueError(f"columns without description: {missing}")
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    wb = Workbook()
    rd = wb.active
    rd.title = "README"
    for k, v in README_HEADER:
        rd.append([k, v])
    for c in df.columns:
        rd.append([c, COLUMN_DOC[c]])
    for r in rd.iter_rows():
        r[0].font = Font(bold=True)
        r[1].alignment = Alignment(wrap_text=True, vertical="top")
    rd.column_dimensions["A"].width = 28
    rd.column_dimensions["B"].width = 110
    ws = wb.create_sheet("Table S1")
    ws.append(list(df.columns))
    for c in ws[1]:
        c.font = Font(bold=True)
    for rec in df.itertuples(index=False):
        ws.append(["" if (isinstance(v, float) and pd.isna(v)) else v for v in rec])
    ws.freeze_panes = "B2"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(path))


# ---------------------------------------------------------------- SI tables (markdown)
def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(DADOS / name, **READ)


def _md_cell(s) -> str:
    from cm_build import _esc

    return _esc(" ".join(str(s).split())).replace("|", "\\|")


def _md_table(header: list, rows: list, widths: list | None = None) -> str:
    """Tabela pipe; `widths` (relativas) viram o numero de hifens, que o pandoc usa como largura."""
    widths = widths or [3] * len(header)
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("-" * w for w in widths) + "|"]
    out += ["| " + " | ".join(_md_cell(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def _num(x: str, nd: int = 3, fixed: bool = False) -> str:
    """Arredonda meio para cima (nunca meio-par: 1.75 nao vira 1.8). Por padrao ate 3 casas sem zeros a direita
    (1.75, 2.25, 0.125, 3); `fixed=True` mantem `nd` casas (percentuais: 61.5)."""
    from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

    try:
        if not math.isfinite(float(x)):
            return x
        d = Decimal(str(float(x))).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)
    except (ValueError, InvalidOperation):
        return x
    if fixed:
        return f"{d:.{nd}f}"
    s = f"{d:.{nd}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def table_search_strings() -> str:
    text = (REPO / "busca" / "2026-11-06" / "strings.txt").read_text(encoding="utf-8")
    counts = json.loads((REPO / "busca" / "2026-11-06" / "contagens.json").read_text(encoding="utf-8"))
    names = {"Q1_raras": "Q1 Rare dementias", "Q2_nao_proteinopaticas": "Q2 Non-proteinopathic dementias",
             "Q3_CCL_vs_DA": "Q3 MCI versus AD", "Q4_ML_omicas_demencias": "Q4 Machine learning on omics"}
    rows = []
    for m in re.finditer(r"^## (\S+) \| (\w+)\n(.+?)(?=\n## |\Z)", text, re.S | re.M):
        q, db, s = m.group(1), m.group(2), m.group(3).strip()
        n = counts.get(q, {}).get(db, {}).get("total", "")
        rows.append([names.get(q, q), {"pubmed": "PubMed", "scopus": "Scopus"}[db], n, s])
    if not rows:
        raise RuntimeError("no search strings parsed from strings.txt")
    return _md_table(["Query block", "Database", "Hits", "Search string"], rows, [13, 9, 6, 72])


def table_workflows() -> str:
    wf = _read("tipos_workflow.csv")
    bf = cm_data.load_biofluid().set_index("id")
    rows = []
    for _, w in wf.iterrows():
        s = bf.loc[w["id"]]
        rows.append([w["wf_id"], f"{s['primeiro_autor']} ({s['ano']})", s["doi"].strip(),
                     _matrix_en(s["matriz"]), "yes" if s["alvo_principal"] else "no",
                     LAYER_EN[w["camada"]], STAGE_EN[w["etapa"]], w["tipo"],
                     _rule_code(w["regra"], w["origem"])])
    return _md_table(["Workflow", "Study", "DOI", "Matrix", "RD main group", "Layer",
                      "Stage", "Type", "Rule"], rows, [10, 14, 24, 9, 7, 13, 12, 8, 8])


def table_reextraction_fields() -> str:
    rx = _read("reextracao.csv")
    rows = []
    for f in cm_reextraction.FIELDS:
        c = rx[rx["campo"] == f]["status"].value_counts()
        rows.append([f, FIELD_EN[f]] + [int(c.get(s, 0)) for s in ("valor", "NR", "FI", "NA")])
    tot = rx["status"].value_counts()
    rows.append(["Total", ""] + [int(tot.get(s, 0)) for s in ("valor", "NR", "FI", "NA")])
    return _md_table(["Field", "Definition", "Value", "NR", "FI", "NA"], rows, [22, 50, 7, 7, 7, 7])


def table_coverage_overrides() -> str:
    """Tabela S7: overrides por evidencia de cobertura (n_features) e da correcao de lote/deriva (precisao)."""
    rows = [[r["wf_id"], "Coverage", r["n_features"], r["local"], r["citacao"]]
            for _, r in _read("overrides_cobertura.csv").iterrows()]
    rows += [[r["wf_id"], "Batch or drift correction", {"sim": "yes", "nao": "no"}[r["correcao"]], r["local"],
              r["citacao"]] for _, r in _read("overrides_correcao.csv").iterrows()]
    return _md_table(["Workflow", "Figure of merit", "Value used", "Location", "Quoted passage"], rows,
                     [10, 12, 7, 27, 44])


def _signed(x: str) -> str:
    return f"{float(x):.2f}".replace("-", "−")


def table_agreement() -> str:
    blind = _read("concordancia.csv").set_index("metrica")
    cons = _read("concordancia_consenso.csv").set_index("metrica")
    rows = []
    for m, lab in METRIC_EN.items():
        b = blind.loc[m]
        if b["status"] == "ok":
            k = (f"{_signed(b['kappa'])} ({_signed(b['ci_low'])} to {_signed(b['ci_high'])})")
        else:
            k = "undefined"
        rows.append([lab, k, b["n_pares"], b["n_boot_validos"] or "0", _num(b["concord_pct"], 1, True),
                     _num(b["concord_nr_pct"], 1, True), _num(cons.loc[m, "concord_pct"], 1, True)])
    return _md_table(["Figure of merit", "Blind-round kappa (95% CI)", "Numeric pairs",
                      "Valid bootstrap resamples (of 2,000)", "Exact agreement, %", "Agreement on scorability, %",
                      "Post-consensus exact agreement, %"], rows, [22, 20, 9, 12, 12, 13, 14])


def _fmt_med(r) -> str:
    if r["mediana"] in ("", "nan"):
        return f"– ({r['n_pontuados']}/{r['n_nr']}/{r['n_fi']})"
    return (f"{_num(r['mediana'])} [{_num(r['q1'])}–{_num(r['q3'])}] "
            f"({r['n_pontuados']}/{r['n_nr']}/{r['n_fi']})")


def table_aggregate() -> str:
    ag = _read("agregado.csv")
    rows = []
    for t in TIPO_ORDER:
        sub = ag[ag["tipo"] == t].set_index("metrica")
        rows.append([t] + [_fmt_med(sub.loc[m]) if m in sub.index else "–" for m in METRIC_EN])
    return _md_table(["Type"] + list(METRIC_EN.values()), rows, [10] + [15] * 6)


def table_sensitivity() -> str:
    se = _read("sensibilidade.csv")
    rows = []
    for t in TIPO_ORDER:
        sub = se[se["tipo"] == t].set_index("metrica")
        cells = []
        for m in METRIC_EN:
            if m not in sub.index:
                cells.append("–")
                continue
            r = sub.loc[m]
            a = _num(r["mediana_66"]) if r["mediana_66"] not in ("", "nan") else "–"
            b = _num(r["mediana_37"]) if r["mediana_37"] not in ("", "nan") else "–"
            cells.append(f"{a} / {b} ({r['n_66']}/{r['n_37']})")
        rows.append([t] + cells)
    return _md_table(["Type"] + list(METRIC_EN.values()), rows, [10] + [15] * 6)


def table_completeness() -> str:
    ct = _read("completude_tipo.csv").set_index("tipo")
    return _md_table(["Type", "Median fraction unreported", "Workflows", "Workflows with all sources unavailable"],
                     [[t, _num(ct.loc[t, "completude_mediana"]), ct.loc[t, "n"], ct.loc[t, "n_fi"]]
                      for t in TIPO_ORDER if t in ct.index])


TABLES = {
    "search_strings": table_search_strings,
    "workflows": table_workflows,
    "reextraction_fields": table_reextraction_fields,
    "coverage_overrides": table_coverage_overrides,
    "agreement": table_agreement,
    "aggregate": table_aggregate,
    "sensitivity": table_sensitivity,
    "completeness": table_completeness,
}


# ---------------------------------------------------------------- SI build
def _cached(doi: str) -> bool:
    return (cm_check.CACHE_DIR / (quote(doi, safe="") + ".json")).exists()


def _number_continuing(text: str, main_dois) -> tuple[str, list, list]:
    """Numera as citacoes do SI continuando `main_dois`; devolve (texto, novos, todos citados)."""
    order = [_norm(d) for d in main_dois]
    index = {d: i + 1 for i, d in enumerate(order)}
    new, cited = [], []
    m = UNCLOSED.search(text)
    if m:
        raise RuntimeError(f"Unclosed citation group in SI: {m.group(0)!r}")

    def repl(m):
        items = [i.strip() for i in m.group(1).split(";")]
        if not any(i.startswith("@") for i in items):
            return m.group(0)
        nums = []
        for item in items:
            if not item.startswith("@") or not item[1:].strip().lower().startswith("10."):
                raise RuntimeError(f"Malformed citation group in SI: {m.group(0)!r}")
            doi = _norm(item[1:])
            if doi not in cited:
                cited.append(doi)
            if doi not in index:
                order.append(doi)
                new.append(doi)
                index[doi] = len(order)
            nums.append(index[doi])
        return f"[{_fmt_numbers(nums)}]"

    return CITE_GROUP.sub(repl, text), new, cited


def _verify_dois(dois, offline: bool) -> None:
    from check_manuscript import TITLE_SIMILARITY, _similarity
    from refs import _clean, resolve_doi

    valid = cm_check.valid_dois()
    for doi in dois:
        if doi not in valid:
            raise RuntimeError(f"ERROR: SI DOI {doi} is not in any valid source")
        if offline and not _cached(doi):
            raise RuntimeError(f"ERROR: SI DOI {doi} not in cache (offline)")
        meta = resolve_doi(doi, cm_check.CACHE_DIR)
        reg = valid[doi][0]
        if reg and _similarity(_clean((meta.get("title") or [""])[0]), reg) < TITLE_SIMILARITY:
            raise RuntimeError(f"ERROR: SI DOI {doi}: title mismatch with Crossref")


def small_table_font(docx_path: Path, pt: float = TABLE_PT) -> None:
    """Texto das tabelas do SI em corpo menor (tabelas largas: estrategias de busca, 88 workflows)."""
    import docx
    from docx.shared import Pt

    doc = docx.Document(str(docx_path))
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                for par in cell.paragraphs:
                    for run in par.runs:
                        run.font.size = Pt(pt)
    doc.save(str(docx_path))


def build_si(out_docx: Path, si_dir: Path = SI_DIR, main_dois=(), *, offline: bool = False,
             tables: dict | None = None) -> list[str]:
    """Monta o SI (.docx) e devolve os DOIs citados so no SI (ordem de primeira aparicao)."""
    import pypandoc

    import cm_build

    tables = TABLES if tables is None else tables
    si_dir, out_docx = Path(si_dir), Path(out_docx)
    files = sorted(si_dir.glob("S[0-9]*.md"))
    if not files or not files[0].name.startswith("S0_"):
        raise RuntimeError(f"SI must start with S0_toc.md in {si_dir}")
    text = "\n\n".join(cm_build.strip_comments(p.read_text(encoding="utf-8")) for p in files)

    def expand(m):
        name = m.group(1)
        if name not in tables:
            raise RuntimeError(f"Unknown SI table placeholder: {name}")
        return tables[name]()

    text = PLACEHOLDER.sub(expand, text)
    text, new, cited = _number_continuing(text, main_dois)
    _verify_dois(cited, offline)
    md = cm_build.superscript_after_punct(text)
    if not cm_build.REFERENCE_DOC.exists():
        cm_build.make_reference_doc()
    out_docx.parent.mkdir(parents=True, exist_ok=True)
    pypandoc.convert_text(md, "docx", format=cm_build.PANDOC_FMT, outputfile=str(out_docx),
                          extra_args=[f"--reference-doc={cm_build.REFERENCE_DOC}",
                                      f"--resource-path={si_dir}"])
    cm_build.three_line_tables(out_docx)
    small_table_font(out_docx)
    return new


# ---------------------------------------------------------------- deposito (Zenodo)
DEPOSIT_DIR = CM / "deposito"
# caminhos relativos a raiz do repositorio; o deposito repete a mesma arvore para os scripts rodarem
DEPOSIT_GLOBS = (
    "dados/extracao.csv",
    "busca/2026-11-06/strings.txt", "busca/2026-11-06/contagens.json",
    "busca/2026-11-06/prisma.json", "busca/2026-11-06/S1_nota.md",
    "protocolo/criterios_triagem.md", "protocolo/estrategia_busca.json",
    "scripts/refs.py", "scripts/check_manuscript.py", "scripts/fetch_fulltext.py",
    # camada da revisao-mae (busca, triagem, extracao): registro do que foi feito
    "scripts/search_databases.py", "scripts/fetch_abstracts.py", "scripts/merge_screening.py",
    "scripts/merge_extraction.py",
    "busca/2026-11-06/recontagem.md", "busca/2026-11-06/outros_metodos.csv",
    "busca/2026-11-06/registros.csv", "busca/2026-11-06/revisao_humana.csv",
    "busca/2026-11-06/texto_completo.csv", "busca/2026-11-06/triagem/lote_*_decisoes.csv",
    "busca/2026-11-06/triagem/harmonizacao_log.csv", "busca/2026-11-06/extracao/lote_*.txt",
    "dados/extracao_lotes/*.csv", "dados/extracao_template.csv", "dados/dicionario.md",
    "dados/extracao_harmonizacao_log.csv",
    # dados/extracao_correcoes.csv fica fora: a coluna `evidencia` copia frases dos artigos (decisao do autor)
    "Chemistry_Methods/reference_chemmethods.docx",  # modelo de estilo gerado por cm_build.make_reference_doc
    "Chemistry_Methods/dados/*.csv", "Chemistry_Methods/dados/dupla_pontuacao.xlsx",
    "Chemistry_Methods/docs/regras_pontuacao.md", "Chemistry_Methods/docs/protocolo_reextracao.md",
    "Chemistry_Methods/scripts/cm_*.py", "Chemistry_Methods/tests/*.py",
    "Chemistry_Methods/figuras/*.png", "Chemistry_Methods/si/*.md", "Chemistry_Methods/si/*.png",
)
# texto de terceiros, caches e PDFs nunca entram (padroes fnmatch no caminho relativo POSIX)
DEPOSIT_DENY = ("*abstracts.jsonl", "*/triagem/*.md", "*_cache/*", "*fulltext/*", "*fontes/*",
                "~$*", "*/~$*", "*.pdf", "*saida/*", "*manuscrito/*", "*manuscrito_ptbr/*")
# escritos a mao; nunca sobrescritos nem apagados (entrada terminada em "/" = pasta inteira)
DEPOSIT_KEEP = ("README.md", "LICENSE", "CITATION.cff", ".zenodo.json", "requirements.txt", ".gitignore",
                ".gitattributes", "docs/STEP_BY_STEP.md", ".github/")


def _kept(rel: Path) -> bool:
    """True para arquivos escritos a mao ou sob pastas ocultas (.git/, .github/)."""
    posix = rel.as_posix()
    if rel.parts and rel.parts[0].startswith("."):
        return True
    return any(posix == k or (k.endswith("/") and posix.startswith(k)) for k in DEPOSIT_KEEP)


def deposit_files(root: Path = REPO) -> list:
    """Arquivos do deposito (relativos a raiz). Nunca inclui fontes/ (texto integral e SI de terceiros)."""
    out = []
    for g in DEPOSIT_GLOBS:
        hits = sorted(root.glob(g))
        if not hits:
            raise FileNotFoundError(f"deposit: nothing matches {g}")
        out += [h.relative_to(root) for h in hits]
    bad = [p for p in out if "fontes" in p.parts or p.name.startswith("~$")
           or any(fnmatch.fnmatch(p.as_posix(), d) for d in DEPOSIT_DENY)]
    if bad:
        raise ValueError(f"deposit would include excluded files: {bad}")
    return out


def make_deposit(dest: Path = DEPOSIT_DIR, root: Path = REPO, table_s1_xlsx: Path | None = None) -> list:
    """Copia os arquivos do deposito para `dest` (README.md, LICENSE e Table_S1.xlsx ficam) e remove os que
    nao estao mais na lista (arquivos obsoletos)."""
    dest = Path(dest)
    for f in ("README.md", "LICENSE"):
        if not (dest / f).exists():
            raise FileNotFoundError(f"deposit: {dest / f} must be written by hand first")
    copied = []
    for rel in deposit_files(root):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, target)
        copied.append(rel)
    if table_s1_xlsx is not None:
        shutil.copy2(table_s1_xlsx, dest / "Table_S1.xlsx")
        copied.append(Path("Table_S1.xlsx"))
    keep = {Path(p) for p in copied} | {Path("Table_S1.xlsx")}
    for f in sorted(dest.rglob("*"), reverse=True):  # remove o que saiu da fonte (arquivos e pastas vazias)
        rel = f.relative_to(dest)
        if _kept(rel):
            continue
        if f.is_file() and rel not in keep:
            f.unlink()
        elif f.is_dir() and not any(f.iterdir()):
            f.rmdir()
    return copied


def mirror_deposit(src: Path = DEPOSIT_DIR, dest: Path | None = None) -> list:
    """Espelha `src` (o deposito) em `dest` (pasta do repositorio GitHub): copia todos os arquivos de `src`,
    inclusive os ocultos, e apaga de `dest` o que nao existe em `src`, sem nunca tocar em `dest/.git`."""
    src, dest = Path(src).resolve(), Path(dest).resolve()
    if src == dest or src in dest.parents or dest in src.parents:
        raise ValueError(f"mirror: source and destination must not contain each other ({src} / {dest})")
    if dest.exists() and any(dest.iterdir()) and not ((dest / ".git").is_dir() and (dest / ".zenodo.json").exists()):
        raise ValueError(f"mirror: {dest} is not empty and is not the repository (needs .git/ and .zenodo.json)")
    files = sorted(f.relative_to(src) for f in src.rglob("*") if f.is_file())
    files = [r for r in files if r.parts[0] != ".git"]
    for rel in files:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, target)
    keep = set(files)
    for f in sorted(dest.rglob("*"), reverse=True):
        rel = f.relative_to(dest)
        if rel.parts[0] == ".git":
            continue
        if f.is_file() and rel not in keep:
            f.unlink()
        elif f.is_dir() and not any(f.iterdir()):
            f.rmdir()
    return files


# ---------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(CM / "saida"))
    ap.add_argument("--deposit", action="store_true", help="atualiza Chemistry_Methods/deposito/")
    ap.add_argument("--mirror", metavar="DIR", help="espelha o deposito na pasta do repositorio GitHub (apos --deposit)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    df = table_s1(cm_data.load_biofluid(), _read("tipos_workflow.csv"), _read("escores.csv"),
                  _read("reextracao.csv"))
    write_xlsx(df, out / "Table_S1.xlsx")
    if a.deposit:
        make_deposit(table_s1_xlsx=out / "Table_S1.xlsx")
    if a.mirror:
        mirror_deposit(DEPOSIT_DIR, Path(a.mirror))
    ga = CM / "figuras" / "GA.png"
    if ga.exists():
        shutil.copy2(ga, out / "GA.png")
    print(json.dumps({"table_s1": str(out / "Table_S1.xlsx"), "linhas": len(df),
                      "colunas": len(df.columns), "ga": ga.exists()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
