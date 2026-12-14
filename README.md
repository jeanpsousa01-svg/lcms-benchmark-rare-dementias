# Data and code for: Benchmarking Liquid Chromatography–Mass Spectrometry Workflows for Biofluid Proteomics, Metabolomics and Lipidomics in Rare Dementias

<!-- [PENDENTE AUTOR: autores, afiliações, citação do artigo e DOI do Zenodo] -->
<!-- [PENDENTE AUTOR: confirmar licenças (padrão proposto: dados CC BY 4.0, código MIT)] -->
<!-- [PENDENTE AUTOR: confirmar a inclusão da planilha de extração da revisão-mãe (dados/extracao.csv)] -->

**Status:** private until the article is submitted; then public, with each release archived in Zenodo.

This repository holds the derived data, rules and code of a reported-practice benchmark of 88 analytical workflows (metabolomics, lipidomics and proteomics, mostly LC-MS) from 66 studies of plasma, serum or cerebrospinal fluid (CSF) in rare dementias and related conditions. Each workflow is scored on six figures of merit (coverage, identification confidence, quantitative rigor, precision and drift control, sample economy, transferability). The scores describe what the studies reported, not how their instruments performed.

Citation: [author list], "Benchmarking Liquid Chromatography–Mass Spectrometry Workflows for Biofluid Proteomics, Metabolomics and Lipidomics in Rare Dementias," *Chemistry–Methods* (year), DOI pending. Data: Zenodo, DOI pending.

## Statuses used throughout

- **NR**, not reported: absent from both the article and its supplementary material.
- **FI**, source unavailable (*fonte indisponível*): the article or a supplementary file could not be obtained or read. FI is never counted as NR and is never scored.
- **NA**, not applicable: only for the two proteomic fields in non-proteomic studies and for fasting when the matrix is CSF only.

Nothing was imputed.

## Contents

The repository repeats the folder layout of the project in which the work was done, so the scripts run from the repository root without changes. `docs/STEP_BY_STEP.md` follows the work in order, from the database search to the figures, and says for each stage who did it (script, AI agent under a written protocol, or author) and whether it is re-run by the automatic checks.

| Path | Content |
|---|---|
| `Table_S1.xlsx` | Table S1 of the article: one row per workflow with study identification, type, the six scores, reporting completeness and the 13 re-extracted fields with the location of every value. Sheet "README" describes each column. |
| `Chemistry_Methods/dados/tipos_workflow.csv` | The 88 workflows: study, omics layer, stage, type and the rule that assigned it |
| `Chemistry_Methods/dados/overrides_tipos.csv` | Three types assigned manually, with the quoted evidence |
| `Chemistry_Methods/dados/reextracao.csv` | Targeted re-extraction, long format (`id;doi;campo;status;valor;local;nota`): 66 studies × 13 fields, with the location of every value |
| `Chemistry_Methods/dados/si_inventario.csv` | Inventory of the supplementary files of each study |
| `Chemistry_Methods/dados/escores.csv` | Scores per workflow (six metrics and reporting completeness) |
| `Chemistry_Methods/dados/overrides_cobertura.csv` | Coverage values set by evidence, with location and a short quoted passage |
| `Chemistry_Methods/dados/overrides_correcao.csv` | Batch or drift corrections set by evidence for a layer, with location and a short quoted passage |
| `Chemistry_Methods/dados/transferibilidade_contraste.csv` | Transferability by study group (core vs other, inclusion route, presence of a model) |
| `Chemistry_Methods/dados/agregado.csv`, `sensibilidade.csv`, `completude_tipo.csv` | Medians and interquartile ranges by workflow type; sensitivity to the 37 core studies; reporting completeness by type |
| `Chemistry_Methods/dados/dupla_pontuacao_cega.csv`, `dupla_pontuacao.xlsx` | Blind second-rater scores (18 workflows) and the reconciled sheet. The blind spreadsheet was overwritten during reconciliation; `dupla_pontuacao_cega.csv` was reconstructed from the working record of the filled sheet before reconciliation and reproduces the originally computed kappa values to four decimals [PENDENTE AUTOR: confirmar os 108 valores cegos]. Six cells of the reconciled sheet were aligned with the rules of the third Gate 2 addendum (recorded in `Chemistry_Methods/dados/log_decisoes.csv`) with the author's approval; the sheet agrees with the current scores in all 108 cells. |
| `Chemistry_Methods/dados/concordancia.csv`, `concordancia_consenso.csv` | Agreement statistics: blind round (the reliability measure) and after consensus |
| `Chemistry_Methods/dados/log_decisoes.csv` | Decision log: every manual decision and rule correction, with date, reason and studies affected |
| `Chemistry_Methods/dados/dois_novos.csv` | Literature added for the discussion, with the database query that found each DOI |
| `Chemistry_Methods/docs/regras_pontuacao.md`, `protocolo_reextracao.md` | Scoring rules and re-extraction protocol (Portuguese; English versions in Supporting Information S3 of the article) |
| `Chemistry_Methods/scripts/` | Python code: workflow typing, re-extraction validation, scoring, agreement, aggregation, figures, supplementary tables, manuscript checker and build |
| `Chemistry_Methods/tests/` | Test suite (pytest) |
| `Chemistry_Methods/figuras/` | Figures and graphical abstract as published, drawn by code |
| `Chemistry_Methods/si/` | Sources of the Supporting Information (tables are generated from the CSV files at build time) |
| `dados/extracao.csv` | Extraction sheet of the parent systematic review (221 rows, of which 118 are eligible primary studies), from which the 66 biofluid studies are read |
| `dados/extracao_lotes/`, `extracao_template.csv`, `dicionario.md`, `extracao_harmonizacao_log.csv` | Extraction batches of the parent review, the template and data dictionary they followed, and every harmonization applied when they were merged (the table of corrections, `extracao_correcoes.csv`, is not distributed because its evidence column quotes the articles) |
| `protocolo/estrategia_busca.json`, `busca/2026-11-06/strings.txt`, `contagens.json`, `S1_nota.md`, `recontagem.md` | Search strategy (term blocks and queries), exact strings sent to PubMed and Scopus, hit counts and deduplication, filters, and the recount of the PRISMA numbers |
| `protocolo/criterios_triagem.md`, `busca/2026-11-06/registros.csv`, `triagem/lote_NN_decisoes.csv`, `triagem/harmonizacao_log.csv`, `revisao_humana.csv`, `texto_completo.csv`, `outros_metodos.csv`, `prisma.json` | Screening: criteria, one row per record with its decision and reason (bibliographic metadata only, no abstracts), the decisions of each batch, their harmonization, the audit sample, the records sent to full-text assessment, records from other sources, and the PRISMA counts |
| `busca/2026-11-06/extracao/lote_NN.txt` | Study ids of each extraction batch |
| `scripts/search_databases.py`, `fetch_abstracts.py`, `merge_screening.py`, `fetch_fulltext.py`, `merge_extraction.py` | Code of the search, screening and extraction of the parent review (see below: not re-run by the automatic checks) |
| `scripts/refs.py`, `check_manuscript.py` | Shared helpers used by the code above (DOI handling, Crossref lookup) |
| `docs/STEP_BY_STEP.md` | The whole pipeline in order |
| `Chemistry_Methods/reference_chemmethods.docx` | Style template of the manuscript build |
| `requirements.txt`, `.github/workflows/ci.yml`, `CITATION.cff`, `.zenodo.json` | Environment, automatic checks, citation and archive metadata |

Column names, vocabulary values, the decision log and the rules are in Portuguese, the working language of the project. Main terms: *camada* = omics layer (*metabolomica*, *lipidomica*, *proteomica*); *etapa* = stage (*unica* = single, *descoberta* = discovery, *verificacao* = verification); *tipo* = workflow type; *cobertura* = coverage; *identificacao* = identification confidence; *rigor_quant* = quantitative rigor; *precisao_qc* = precision and drift control; *economia_amostra* = sample economy; *transferibilidade* = transferability; *completude* = reporting completeness (fraction of four method fields not reported); *matriz* = matrix (*soro* = serum, *LCR* = CSF); *nao informado* = not reported; *nenhum/nenhuma* = none.

## Reproducing the results

Tested with Python 3.10.11 and the versions pinned in `requirements.txt` (`pypandoc_binary` bundles pandoc 3.9, used by the Supporting Information and manuscript build). From the repository root:

    pip install -r requirements.txt
    python Chemistry_Methods/scripts/cm_workflows.py          # tipos_workflow.csv
    python Chemistry_Methods/scripts/cm_scoring.py            # escores.csv
    python Chemistry_Methods/scripts/cm_agreement.py kappa    # concordancia.csv (blind round)
    python Chemistry_Methods/scripts/cm_agreement.py kappa --fonte consenso
    python Chemistry_Methods/scripts/cm_aggregate.py          # agregado.csv, sensibilidade.csv, completude_tipo.csv
    python Chemistry_Methods/scripts/cm_figures.py            # figuras/
    python Chemistry_Methods/scripts/cm_supplementary.py      # saida/Table_S1.xlsx
    python -m pytest Chemistry_Methods/tests -q -rs

**What the automatic checks verify.** On every push, GitHub Actions (`.github/workflows/ci.yml`, Ubuntu, Python 3.10) runs the secrets audit and the test suite and then the five data scripts above, and fails if any regenerated CSV file differs from the deposited one. Figures and Table S1 are not part of this comparison; their code is covered by the test suite.

**What is included but not re-run.** The code of the search (`scripts/search_databases.py`), screening (`fetch_abstracts.py`, `merge_screening.py`), parent extraction (`fetch_fulltext.py`, `merge_extraction.py`) and full-text retrieval for the re-extraction (`Chemistry_Methods/scripts/cm_fulltext.py`) is deposited as the record of what was done. It needs network access, an Elsevier API key (environment variable `ELSEVIER_API_KEY`, never stored here), the authors' library inventory, or texts that are not distributed; a new search would also return different records, because the databases change. The screening and extraction decisions themselves were made by AI agents under the written criteria and are deposited as data.

**Not included.** The full texts, abstracts and supplementary files of the included studies (copyrighted; identified by DOI in Table S1 and `registros.csv`), the authors' PDF library and its inventory, the Crossref metadata cache, and the manuscript sources. `cm_check.py` and `cm_build.py` (manuscript checks and build) need those inputs; the tests that need them are skipped with the missing input named in the skip reason.

## Use of artificial intelligence

The workflow typing, re-extraction, scoring code and much of the text of the article were produced with large language model agents (Claude, Anthropic, run in Claude Code), under written protocols and with author checkpoints; the article (Section 2.7 and Acknowledgements) describes each use and each human verification.

## Licenses

Data (CSV, XLSX, Markdown documents and figures): Creative Commons Attribution 4.0 International (CC BY 4.0). Code (`*.py`): MIT License. See `LICENSE`.
