# Step by step: how the benchmark was built

This file follows the work in the order it was done, from the database search to the figures. For each stage it gives
the inputs, the command, the outputs, who did it (a script, an AI agent working under a written protocol, or the
author) and where the decisions are recorded. "Verified in CI" says whether the GitHub Actions workflow of this
repository re-runs the stage on every push.

Paths are relative to the repository root. Column names, vocabulary values, rules and logs are in Portuguese; the
glossary is in `README.md`. Counts quoted here are the ones in the deposited files and in the article (Section 2).

AI agents (large language models, Claude by Anthropic, run in Claude Code) did much of the work; Section 2.7 of the
article describes each use and each human verification. In short: the author approved the scoring rules (Gate 1),
scored an 18-workflow sample blind, re-read the sources behind every disagreement, and approved the scores (Gate 2)
and three later rule corrections (addenda 1-3). No human verified the screening or the parent extraction.

---

## 1. Search (parent review)

- **What:** PubMed (E-utilities) and Scopus (Elsevier API) searched on 6 November 2026 with four query blocks.
- **Inputs:** `protocolo/estrategia_busca.json` (term blocks and queries).
- **Command:** `python scripts/search_databases.py protocolo/estrategia_busca.json <library inventory CSV> busca`
  with the environment variable `ELSEVIER_API_KEY` set. The key is never stored in the repository.
- **Outputs:** `busca/2026-11-06/strings.txt` (exact strings sent), `contagens.json` (hits per query and database,
  deduplication), `registros.csv` (one row per unique record), `S1_nota.md` (date, language and document-type filters).
- **Who:** script.
- **Verified in CI:** no. It needs network access, an Elsevier API key and the authors' library inventory (not
  distributed). A re-run today would return different records, because both databases change.

## 2. Title and abstract screening (parent review)

- **What:** records screened against the written criteria in batches.
- **Inputs:** `busca/2026-11-06/registros.csv`, `protocolo/criterios_triagem.md`.
- **Commands:** `python scripts/fetch_abstracts.py busca/2026-11-06` fetched abstracts (PubMed, then Crossref) and
  built the screening batches; AI agents filled `busca/2026-11-06/triagem/lote_NN_decisoes.csv`;
  `python scripts/merge_screening.py busca/2026-11-06 <library inventory CSV>` merged and harmonized the batches.
- **Outputs:** screening columns of `registros.csv` (decision, exclusion reason, disease, omics, matrix, platform),
  `triagem/harmonizacao_log.csv` (every harmonization change), `prisma.json`, `revisao_humana.csv` (audit sample;
  its human-decision column is empty), `texto_completo.csv` (records sent to full-text assessment).
- **Who:** scripts and AI agents. **No human verified the screening**, so the PRISMA counts have not been
  independently verified.
- **Not distributed:** the downloaded abstracts (`abstracts.jsonl`) and the screening packets that contain them
  (`triagem/lote_NN.md`) are third-party text.
- **Verified in CI:** no (needs the abstracts and network access).

## 3. Full text and extraction (parent review)

- **What:** full texts retrieved and the eligible studies extracted into one sheet (118 primary studies).
- **Commands:** `python scripts/fetch_fulltext.py busca/2026-11-06` (capped excerpts from PubMed Central and the
  library PDFs); AI agents filled the batches in `dados/extracao_lotes/` following `dados/extracao_template.csv` and
  `dados/dicionario.md`; `python scripts/merge_extraction.py busca/2026-11-06` merged and harmonized them.
- **Outputs:** `dados/extracao.csv` (the parent extraction sheet), `dados/extracao_harmonizacao_log.csv`
  (the corrections table it applied, `extracao_correcoes.csv`, is not distributed: its evidence column quotes the
  articles), the full-text stage of `prisma.json`; `busca/2026-11-06/extracao/lote_NN.txt`
  list the study ids of each batch.
- **Who:** scripts and AI agents. No human verified the extraction.
- **Not distributed:** full texts and PDFs (`fulltext/`, the library).
- **Verified in CI:** no.

## 4. Selection of the 66 biofluid studies

- **What:** the 66 eligible studies of plasma, serum or cerebrospinal fluid are read from `dados/extracao.csv`;
  37 have a rare dementia as a main study group (the "core").
- **Code:** `Chemistry_Methods/scripts/cm_data.py` (`load_biofluid`).
- **Who:** script. **Verified in CI:** yes, through the test suite.

## 5. Targeted re-extraction

- **What:** the full text and every obtainable supplementary file of the 66 studies re-read for 13 fields; each
  value stored with its location; statuses NR (not reported), FI (source unavailable), NA (not applicable).
- **Protocol:** `Chemistry_Methods/docs/protocolo_reextracao.md` (English version: Supporting Information S3).
- **Commands:** `python Chemistry_Methods/scripts/cm_fulltext.py` (uncapped full text and supplementary inventory;
  writes the git-ignored `fontes/` folder, not distributed); AI agents filled the sheet; `cm_reextraction.py`
  validates it.
- **Outputs:** `Chemistry_Methods/dados/reextracao.csv` (858 cells), `si_inventario.csv`.
- **Who:** AI agents under the protocol; a separate AI reviewer audited 156 cells (3.8% errors, all corrected).
  No human audited the cells one by one.
- **Verified in CI:** the validator and the sheet's format are tested; the reading itself is not reproducible
  without the sources.

## 6. Workflow types

- **What:** each study split into one workflow per omics layer or stage (88 workflows, nine types) by ordered rules.
- **Command:** `python Chemistry_Methods/scripts/cm_workflows.py` → `Chemistry_Methods/dados/tipos_workflow.csv`.
- **Manual decisions:** three types set with a quoted passage in `Chemistry_Methods/dados/overrides_tipos.csv`.
- **Who:** script, with logged manual decisions. **Verified in CI:** yes (byte-for-byte).

## 7. Scoring rules and scores

- **What:** six figures of merit scored 0-3, or NR/FI, plus reporting completeness.
- **Rules:** `Chemistry_Methods/docs/regras_pontuacao.md` (English version: Supporting Information S3).
- **Command:** `python Chemistry_Methods/scripts/cm_scoring.py` → `Chemistry_Methods/dados/escores.csv`.
- **Evidence-based values:** `overrides_cobertura.csv` and `overrides_correcao.csv`, each row with location and a
  short quoted passage.
- **Who:** script. An unexpected vocabulary value stops it with the study and field named.
- **Verified in CI:** yes (byte-for-byte).

## 8. Author checkpoints

- **Gate 1:** the author approved the scoring rules before the scores were final.
- **Gate 2:** the author approved the scores.
- **Addenda 1-3:** three rule corrections after Gate 2 (isotope-labeled standards; coverage entries; precision,
  coverage per layer and rigor after the final review), each re-approved by the author.
- **Record:** `Chemistry_Methods/dados/log_decisoes.csv` (every manual decision and rule correction, with date,
  reason and studies affected).

## 9. Double scoring and agreement

- **What:** a 20% sample stratified by omics layer (18 workflows, 108 cells) scored blind by one author;
  quadratic-weighted Cohen's kappa per metric with 2,000 percentile bootstrap resamples; disagreements reconciled
  after reading the quoted sources.
- **Files:** `Chemistry_Methods/dados/dupla_pontuacao_cega.csv` (blind round), `dupla_pontuacao.xlsx`
  (reconciled sheet).
- **Commands:** `python Chemistry_Methods/scripts/cm_agreement.py kappa` → `concordancia.csv` (the reliability
  measure); `python Chemistry_Methods/scripts/cm_agreement.py kappa --fonte consenso` → `concordancia_consenso.csv`.
- **Who:** the author (scoring and reconciliation), script (statistics). AI agents collected the quoted source
  passages for the disagreements.
- **Verified in CI:** yes (byte-for-byte).

## 10. Aggregation and sensitivity

- **Command:** `python Chemistry_Methods/scripts/cm_aggregate.py` → `agregado.csv` (median and interquartile range
  by workflow type), `sensibilidade.csv` (the 37 core studies), `completude_tipo.csv`,
  `transferibilidade_contraste.csv`.
- **Who:** script. **Verified in CI:** yes (byte-for-byte).

## 11. Figures and Supporting Information

- **Commands:** `python Chemistry_Methods/scripts/cm_figures.py` → `Chemistry_Methods/figuras/`;
  `python Chemistry_Methods/scripts/cm_supplementary.py` → `saida/Table_S1.xlsx` (the deposited copy is
  `Table_S1.xlsx` at the root). Supporting Information sources are in `Chemistry_Methods/si/`.
- **Who:** scripts; no figure was made with generative AI.
- **Verified in CI:** their code is covered by the test suite; images and spreadsheets are not compared byte for byte.

## 12. Manuscript checks and build (not reproducible here)

`cm_check.py` and `cm_build.py` check and build the manuscript. They need the manuscript sources, the Crossref
metadata cache, the library inventory and the earlier JASMS manuscript, none of which are distributed; the tests
that need one of these inputs are skipped here, with the missing input named (the other tests of these scripts
run).
