import glob
import os
from urllib.parse import unquote

import docx
import openpyxl
import pandas as pd
import pytest
import requests

import cm_supplementary as sup
from cm_check import valid_dois
from cm_data import CM, REPO
from cm_supplementary import build_si, table_s1, write_xlsx
from conftest import NEEDS_CACHE

DADOS = CM / "dados"
READ = dict(sep=";", dtype=str, keep_default_na=False, encoding="utf-8-sig")


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("network access in test")

    monkeypatch.setattr(requests, "get", boom)
    monkeypatch.setattr(requests.sessions.Session, "request", boom)


@pytest.fixture(scope="module")
def real_inputs():
    import cm_data

    return (cm_data.load_biofluid(), pd.read_csv(DADOS / "tipos_workflow.csv", **READ),
            pd.read_csv(DADOS / "escores.csv", **READ), pd.read_csv(DADOS / "reextracao.csv", **READ))


def _cached_valid_dois():
    valid = valid_dois()
    cached = [unquote(os.path.basename(f)[:-5])
              for f in sorted(glob.glob(str(REPO / "referencias" / "cache" / "*.json")))]
    return [d for d in cached if d in valid and valid[d][0]]


# ---------------------------------------------------------------- Table S1
def test_table_s1_one_row_per_workflow(real_inputs):
    df = table_s1(*real_inputs)
    assert len(df) == len(real_inputs[1]) and df["wf_id"].is_unique


def test_reextracted_values_carry_location(real_inputs):
    df = table_s1(*real_inputs)
    assert set(df.columns) >= {"volume_uL", "volume_uL_local"}
    has_value = df["volume_uL"].notna() & ~df["volume_uL"].isin(["NR", "FI"])
    assert (df.loc[has_value, "volume_uL_local"].str.len() > 0).all()


def test_every_field_has_value_and_local_columns(real_inputs):
    import cm_reextraction

    df = table_s1(*real_inputs)
    for f in cm_reextraction.FIELDS:
        assert f in df.columns and f"{f}_local" in df.columns


def test_status_cells_have_empty_local(real_inputs):
    df = table_s1(*real_inputs)
    for f in ("volume_uL", "fdr", "jejum"):
        st = df[f].isin(["NR", "FI", "NA"])
        assert (df.loc[st, f"{f}_local"] == "").all()


def test_scores_copied_unchanged(real_inputs):
    df = table_s1(*real_inputs).set_index("wf_id")
    sc = real_inputs[2].set_index("wf_id")
    for col, src in sup.SCORE_COLUMNS.items():
        assert (df[col].astype(str) == sc.loc[df.index, src].astype(str)).all(), col


def test_study_identification_and_english_labels(real_inputs):
    df = table_s1(*real_inputs)
    assert df["doi"].str.startswith("10.").all()
    assert set(df["omics_layer"]) <= {"metabolomics", "lipidomics", "proteomics"}
    assert set(df["stage"]) <= {"single", "discovery", "verification"}
    assert not df["matrix"].str.contains("soro|LCR").any()
    assert df["rare_dementia_main_group"].isin(["yes", "no"]).all()


def test_missing_score_row_raises(real_inputs):
    bf, wf, sc, rx = real_inputs
    with pytest.raises(ValueError, match=wf.iloc[0]["wf_id"]):
        table_s1(bf, wf, sc.iloc[1:], rx)


def test_missing_reextraction_row_raises(real_inputs):
    bf, wf, sc, rx = real_inputs
    sid = wf.iloc[0]["id"]
    with pytest.raises(ValueError, match=sid):
        table_s1(bf, wf, sc, rx[rx["id"] != sid])


def test_write_xlsx_readme_describes_every_column(real_inputs, tmp_path):
    df = table_s1(*real_inputs)
    out = tmp_path / "Table_S1.xlsx"
    write_xlsx(df, out)
    wb = openpyxl.load_workbook(out)
    assert wb.sheetnames[0] == "README" and "Table S1" in wb.sheetnames
    rd = wb["README"]
    described = {r[0] for r in rd.iter_rows(values_only=True) if r and r[0]}
    assert set(df.columns) <= described
    data = list(wb["Table S1"].iter_rows(values_only=True))
    assert list(data[0]) == list(df.columns) and len(data) == len(df) + 1


def test_write_xlsx_rejects_undescribed_column(tmp_path):
    with pytest.raises(ValueError, match="mystery"):
        write_xlsx(pd.DataFrame({"wf_id": ["A"], "mystery": [1]}), tmp_path / "x.xlsx")


# ---------------------------------------------------------------- SI build
@pytest.fixture
def si_dir(tmp_path):
    def make(s1="Text [@{d}].", toc="# Supporting Information\n\n## Contents\n\nS1 Search\n"):
        d = tmp_path / "si"
        d.mkdir(exist_ok=True)
        (d / "S0_toc.md").write_text(toc, encoding="utf-8")
        (d / "S1_x.md").write_text(s1 + "\n", encoding="utf-8")
        return d

    return make


@NEEDS_CACHE
def test_build_si_numbering_continues_main_list(si_dir, tmp_path):
    d1, d2, d3 = _cached_valid_dois()[:3]
    d = si_dir(s1=f"Old [@{d1}]. New [@{d3}; @{d2}]. Again [@{d3}].")
    out = tmp_path / "SI.docx"
    extra = build_si(out, si_dir=d, main_dois=[d1, d2], offline=True)
    assert extra == [d3]
    text = "\n".join(p.text for p in docx.Document(out).paragraphs)
    assert "Old.[1]" in text and "New.[2,3]" in text and "Again.[3]" in text


@NEEDS_CACHE
def test_build_si_starts_with_table_of_contents(si_dir, tmp_path):
    d1 = _cached_valid_dois()[0]
    out = tmp_path / "SI.docx"
    build_si(out, si_dir=si_dir(s1=f"A [@{d1}]."), main_dois=[d1], offline=True)
    paras = [p.text for p in docx.Document(out).paragraphs if p.text.strip()]
    assert paras[0] == "Supporting Information" and paras[1] == "Contents"


def test_build_si_rejects_doi_outside_valid_sources(si_dir, tmp_path):
    with pytest.raises(RuntimeError, match="10.9999/fake"):
        build_si(tmp_path / "SI.docx", si_dir=si_dir(s1="X [@10.9999/fake]."), offline=True)


@NEEDS_CACHE
def test_build_si_rejects_uncached_doi_offline(si_dir, tmp_path, monkeypatch):
    monkeypatch.setattr(sup, "_cached", lambda doi: False)
    d1 = _cached_valid_dois()[0]
    with pytest.raises(RuntimeError, match="cache"):
        build_si(tmp_path / "SI.docx", si_dir=si_dir(s1=f"X [@{d1}]."), offline=True)


def test_build_si_expands_table_placeholders_with_three_lines(si_dir, tmp_path):
    from test_cm_build import table_border_names

    d = si_dir(s1="**Table S9.** Demo.\n\n{{table:demo}}")
    out = tmp_path / "SI.docx"
    build_si(out, si_dir=d, offline=True,
             tables={"demo": lambda: "| a | b |\n|---|---|\n| 1 | 2 |\n"})
    doc = docx.Document(out)
    assert len(doc.tables) == 1 and doc.tables[0].cell(1, 1).text == "2"
    assert table_border_names(doc.tables[0]) == {"top", "bottom"}


def test_build_si_unknown_placeholder_raises(si_dir, tmp_path):
    with pytest.raises(RuntimeError, match="nope"):
        build_si(tmp_path / "SI.docx", si_dir=si_dir(s1="{{table:nope}}"), offline=True, tables={})


def test_real_si_tables_render():
    for name, fn in sup.TABLES.items():
        md = fn()
        assert md.lstrip().startswith("|") and "|---" in md, name


def test_workflow_table_lists_all_workflows():
    md = sup.TABLES["workflows"]()
    n_rows = len([l for l in md.splitlines() if l.startswith("|")]) - 2
    assert n_rows == len(pd.read_csv(DADOS / "tipos_workflow.csv", **READ))


def test_si_sources_have_no_portuguese_rule_labels():
    md = "\n".join(fn() for fn in sup.TABLES.values())
    for pt in ("metabolomica", "nao-alvo", "descoberta", "verificacao", "unica"):
        assert pt not in md, pt


def test_si_tables_use_small_font(si_dir, tmp_path):
    d = si_dir(s1="{{table:demo}}")
    out = tmp_path / "SI.docx"
    build_si(out, si_dir=d, offline=True, tables={"demo": lambda: "| a | b |\n|---|---|\n| 1 | 2 |\n"})
    sizes = {r.font.size.pt for c in docx.Document(out).tables[0]._cells for p in c.paragraphs
             for r in p.runs}
    assert sizes == {sup.TABLE_PT}


def test_md_table_widths_set_dash_counts():
    md = sup._md_table(["a", "b"], [["1", "2"]], [5, 20])
    assert md.splitlines()[1] == "|-----|--------------------|"


# ---------------------------------------------------------------- deposit
def test_deposit_never_includes_fontes():
    files = sup.deposit_files()
    assert files and not any("fontes" in p.parts for p in files)
    names = {p.as_posix() for p in files}
    assert {"dados/extracao.csv", "Chemistry_Methods/dados/reextracao.csv",
            "Chemistry_Methods/scripts/cm_scoring.py", "Chemistry_Methods/docs/regras_pontuacao.md"} <= names


def test_deposit_rejects_fontes_match(tmp_path, monkeypatch):
    (tmp_path / "Chemistry_Methods" / "fontes").mkdir(parents=True)
    (tmp_path / "Chemistry_Methods" / "fontes" / "a.csv").write_text("x", encoding="utf-8")
    monkeypatch.setattr(sup, "DEPOSIT_GLOBS", ("Chemistry_Methods/*/*.csv",))
    with pytest.raises(ValueError, match="fontes"):
        sup.deposit_files(tmp_path)


def test_make_deposit_keeps_readme_and_license(tmp_path):
    dest = tmp_path / "dep"
    dest.mkdir()
    (dest / "README.md").write_text("mine", encoding="utf-8")
    (dest / "LICENSE").write_text("lic", encoding="utf-8")
    copied = sup.make_deposit(dest)
    assert (dest / "README.md").read_text(encoding="utf-8") == "mine"
    assert all((dest / p).exists() for p in copied)


def test_make_deposit_requires_readme(tmp_path):
    with pytest.raises(FileNotFoundError, match="README"):
        sup.make_deposit(tmp_path / "empty")


# ---- final review M4: arredondamento meio para cima, sem meio-par ----
@pytest.mark.parametrize("x,expected", [("1.75", "1.75"), ("2.25", "2.25"), ("0.25", "0.25"), ("0.125", "0.125"),
                                        ("3.0", "3"), ("0.6666", "0.667"), ("nan", "nan"), ("NR", "NR"), ("0", "0")])
def test_num_half_up_trimmed(x, expected):
    assert sup._num(x) == expected


@pytest.mark.parametrize("x,expected", [("61.54", "61.5"), ("83.35", "83.4"), ("100.00", "100.0")])
def test_num_fixed_percent(x, expected):
    assert sup._num(x, 1, True) == expected


# ---- final review: o deposito nao guarda arquivos removidos da fonte ----
def test_make_deposit_removes_stale_files(tmp_path):
    dest = tmp_path / "dep"
    (dest / "Chemistry_Methods" / "dados").mkdir(parents=True)
    (dest / "README.md").write_text("mine", encoding="utf-8")
    (dest / "LICENSE").write_text("lic", encoding="utf-8")
    (dest / "Table_S1.xlsx").write_bytes(b"x")
    stale = dest / "Chemistry_Methods" / "dados" / "removido.csv"
    stale.write_text("old", encoding="utf-8")
    (dest / "velho" / "sub").mkdir(parents=True)
    (dest / "velho" / "sub" / "a.txt").write_text("old", encoding="utf-8")
    sup.make_deposit(dest)
    assert not stale.exists() and not (dest / "velho").exists()
    assert (dest / "README.md").exists() and (dest / "LICENSE").exists() and (dest / "Table_S1.xlsx").exists()
    assert (dest / "Chemistry_Methods" / "dados" / "escores.csv").exists()


def test_table_s7_lists_coverage_and_correction_overrides():
    md = sup.table_coverage_overrides()
    head = md.splitlines()[0]
    assert "Figure of merit" in head and "Quoted passage" in head
    assert "Coverage" in md and "Batch or drift correction" in md
    assert "R0449-M1" in md and "R0728-M1" in md and "R0433-L1" in md


# ---- repositorio GitHub (plano 2026-12-14, Tarefa 1) ----
def test_deposit_includes_parent_review_layer():
    rel = {p.as_posix() for p in sup.deposit_files()}
    for f in ("scripts/search_databases.py", "scripts/fetch_abstracts.py", "scripts/merge_screening.py",
              "scripts/merge_extraction.py", "busca/2026-11-06/registros.csv",
              "busca/2026-11-06/revisao_humana.csv", "busca/2026-11-06/texto_completo.csv",
              "busca/2026-11-06/recontagem.md", "busca/2026-11-06/outros_metodos.csv",
              "busca/2026-11-06/triagem/lote_01_decisoes.csv", "busca/2026-11-06/triagem/harmonizacao_log.csv",
              "busca/2026-11-06/extracao/lote_01.txt", "dados/extracao_lotes/lote_01.csv",
              "dados/extracao_template.csv", "dados/dicionario.md", "dados/extracao_harmonizacao_log.csv",
              "Chemistry_Methods/reference_chemmethods.docx"):
        assert f in rel, f
    # revisao final: a coluna `evidencia` copia frases dos artigos; fica fora ate decisao do autor
    assert "dados/extracao_correcoes.csv" not in rel
    assert not any(r.endswith("abstracts.jsonl") or "/_cache/" in r or "/fulltext/" in r
                   or ("/triagem/" in r and r.endswith(".md")) for r in rel)


@pytest.mark.parametrize("bad", ["busca/x/abstracts.jsonl", "busca/x/triagem/lote_01.md",
                                 "busca/x/_cache/a.json", "busca/x/fulltext/R1.txt", "a/fontes/b.csv",
                                 "~$tmp.xlsx", "a/artigo.pdf"])
def test_deposit_deny_raises(tmp_path, monkeypatch, bad):
    (tmp_path / bad).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / bad).write_text("x", encoding="utf-8")
    monkeypatch.setattr(sup, "DEPOSIT_GLOBS", (bad,))
    with pytest.raises(ValueError):
        sup.deposit_files(tmp_path)


def test_make_deposit_keeps_hidden_and_handwritten(tmp_path):
    dest = tmp_path / "dep"
    kept = {"README.md": "mine", "LICENSE": "lic", ".github/workflows/ci.yml": "ci",
            "docs/STEP_BY_STEP.md": "steps", "CITATION.cff": "cff", ".git/HEAD": "ref", ".gitattributes": "* -text"}
    for rel, txt in kept.items():
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        (dest / rel).write_text(txt, encoding="utf-8")
    sup.make_deposit(dest)
    for rel, txt in kept.items():
        assert (dest / rel).read_text(encoding="utf-8") == txt, rel


def test_mirror_deposit_copies_and_prunes_but_keeps_git(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    (src / "sub").mkdir(parents=True)
    (src / "a.csv").write_text("a", encoding="utf-8")
    (src / "sub" / "b.py").write_text("b", encoding="utf-8")
    (dest / ".git").mkdir(parents=True)
    (dest / ".git" / "HEAD").write_text("ref", encoding="utf-8")
    (dest / ".zenodo.json").write_text("{}", encoding="utf-8")  # marca de repositorio exigida pelo --mirror
    (dest / "old.csv").write_text("old", encoding="utf-8")
    copied = sup.mirror_deposit(src, dest)
    assert {p.as_posix() for p in copied} == {"a.csv", "sub/b.py"}
    assert (dest / "a.csv").read_text(encoding="utf-8") == "a" and (dest / "sub" / "b.py").exists()
    assert (dest / ".git" / "HEAD").read_text(encoding="utf-8") == "ref"
    assert not (dest / "old.csv").exists()


def test_mirror_deposit_carries_dotfiles(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "dest"
    (src / ".github" / "workflows").mkdir(parents=True)
    (src / ".github" / "workflows" / "ci.yml").write_text("ci", encoding="utf-8")
    (src / ".gitattributes").write_text("* -text", encoding="utf-8")
    sup.mirror_deposit(src, dest)
    assert (dest / ".github" / "workflows" / "ci.yml").exists() and (dest / ".gitattributes").exists()


# ---- revisao final: --mirror nao pode apagar uma pasta que nao e o repositorio ----
def test_mirror_refuses_nonempty_dest_without_repo_markers(tmp_path):
    src, dest = tmp_path / "src", tmp_path / "proj"
    src.mkdir(); (src / "a.csv").write_text("a", encoding="utf-8")
    dest.mkdir(); (dest / "manuscrito.docx").write_text("precioso", encoding="utf-8")
    with pytest.raises(ValueError, match="mirror"):
        sup.mirror_deposit(src, dest)
    assert (dest / "manuscrito.docx").exists()


def test_mirror_refuses_nested_paths(tmp_path):
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    with pytest.raises(ValueError, match="mirror"):
        sup.mirror_deposit(src, src / "sub")
    with pytest.raises(ValueError, match="mirror"):
        sup.mirror_deposit(src / "sub", src)


def test_mirror_accepts_empty_or_marked_repo(tmp_path):
    src = tmp_path / "src"
    src.mkdir(); (src / "a.csv").write_text("a", encoding="utf-8")
    sup.mirror_deposit(src, tmp_path / "novo")          # inexistente
    marked = tmp_path / "repo"
    (marked / ".git").mkdir(parents=True); (marked / ".zenodo.json").write_text("{}", encoding="utf-8")
    sup.mirror_deposit(src, marked)
    assert (marked / "a.csv").exists()


def test_deposit_deny_includes_manuscripts(tmp_path, monkeypatch):
    for bad in ("Chemistry_Methods/saida/m.docx", "Chemistry_Methods/manuscrito/01.md"):
        (tmp_path / bad).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / bad).write_text("x", encoding="utf-8")
        monkeypatch.setattr(sup, "DEPOSIT_GLOBS", (bad,))
        with pytest.raises(ValueError):
            sup.deposit_files(tmp_path)
