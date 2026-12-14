# Recontagem apos a onda de dados (DW)

Gerado a partir de `dados/extracao.csv`, `busca/2026-11-06/prisma.json` e dos arquivos antigos (antes da onda DW). Coluna `onde o manuscrito cita o valor antigo`: linhas de `manuscrito/*.md` com o valor antigo e a palavra-chave (busca textual; pode haver falsos positivos e ocorrencias por extenso, ex.: "Seventeen"). Uma tarefa posterior atualiza o texto; o manuscrito NAO foi editado nesta tarefa.

| metrica | antigo | novo | onde o manuscrito cita o valor antigo |
|---|---|---|---|
| Studies included (total incl. other methods) | 111 | 118 | 02_search.md:13, 03_matrices.md:9, 03_matrices.md:11, 03_matrices.md:44, 04_proteomics.md:3, 05_metabolomics.md:3, 06_lipidomics.md:7, 07_data_analysis.md:3, 07_data_analysis.md:9, 07_data_analysis.md:13, 07_data_analysis.md:54, 08_discussion.md:3, 08_discussion.md:33 |
| Studies included, unique cohorts | 111 | 115 | 02_search.md:13, 03_matrices.md:9, 03_matrices.md:11, 03_matrices.md:44, 04_proteomics.md:3, 05_metabolomics.md:3, 06_lipidomics.md:7, 07_data_analysis.md:3, 07_data_analysis.md:9, 07_data_analysis.md:13, 07_data_analysis.md:54, 08_discussion.md:3, 08_discussion.md:33 |
| Studies from database search / other methods | 111 / 0 | 111 / 7 | nao localizado por regex (conferir por texto) |
| Target-disease studies (>=1 target group) | 84 | 90 | 05_metabolomics.md:37 |
| AD/MCI/other-only (ML clause) studies | 27 | 28 | 03_matrices.md:26, 04_proteomics.md:3, 06_lipidomics.md:88, 06_lipidomics.md:119, 07_data_analysis.md:17, 07_data_analysis.md:38, 07_data_analysis.md:54, 08_discussion.md:39 |
| FTD principal studies | 25 | 28 | 05_metabolomics.md:3, 06_lipidomics.md:110, 08_discussion.md:15, 08_discussion.md:31 |
| FTD comparator studies | 11 | 12 | 03_matrices.md:22, 04_proteomics.md:13, 04_proteomics.md:31, 04_proteomics.md:34, 07_data_analysis.md:13, 07_data_analysis.md:17, 07_data_analysis.md:38 |
| PSP principal studies | 21 | 23 | 08_discussion.md:15 |
| PSP comparator studies | 3 | 3 (inalterado) | - |
| HD principal studies | 16 | 17 | 03_matrices.md:26, 03_matrices.md:30, 05_metabolomics.md:19, 05_metabolomics.md:37, 05_metabolomics.md:38, 06_lipidomics.md:9, 06_lipidomics.md:108, 07_data_analysis.md:17, 08_discussion.md:23 |
| HD comparator studies | 1 | 1 (inalterado) | - |
| VaD principal studies | 13 | 13 (inalterado) | - |
| VaD comparator studies | 4 | 5 | 03_matrices.md:26, 03_matrices.md:34, 04_proteomics.md:23, 05_metabolomics.md:11, 05_metabolomics.md:21, 05_metabolomics.md:44, 05_metabolomics.md:53, 06_lipidomics.md:104, 07_data_analysis.md:17, 07_data_analysis.md:58, 08_discussion.md:19 |
| CBD/CBS principal studies | 6 | 8 | 03_matrices.md:9, 03_matrices.md:30, 04_proteomics.md:3, 04_proteomics.md:15, 05_metabolomics.md:3, 08_discussion.md:15, 08_discussion.md:39 |
| CBD/CBS comparator studies | 1 | 1 (inalterado) | - |
| PPA principal studies | 1 | 2 | 03_matrices.md:9, 03_matrices.md:30, 04_proteomics.md:3, 04_proteomics.md:21, 04_proteomics.md:43, 05_metabolomics.md:3, 05_metabolomics.md:15, 05_metabolomics.md:23, 05_metabolomics.md:32, 06_lipidomics.md:17, 06_lipidomics.md:76, 08_discussion.md:17, 08_discussion.md:31 |
| PPA comparator studies | 0 | 0 (inalterado) | - |
| AD principal studies | 34 | 36 | 04_proteomics.md:35, 05_metabolomics.md:42, 06_lipidomics.md:74, 08_discussion.md:7, 08_discussion.md:9 |
| AD comparator studies | 18 | 19 | 03_matrices.md:40, 04_proteomics.md:17, 05_metabolomics.md:7, 05_metabolomics.md:11, 06_lipidomics.md:7, 06_lipidomics.md:66, 06_lipidomics.md:74, 06_lipidomics.md:82, 06_lipidomics.md:88, 06_lipidomics.md:92, 06_lipidomics.md:102, 06_lipidomics.md:104, 06_lipidomics.md:106, 06_lipidomics.md:120, 06_lipidomics.md:122, 08_discussion.md:7, 08_discussion.md:15, 08_discussion.md:27 |
| MCI principal studies | 33 | 34 | 07_data_analysis.md:21, 07_data_analysis.md:37 |
| MCI comparator studies | 1 | 1 (inalterado) | - |
| outra principal studies | 7 | 7 (inalterado) | - |
| outra comparator studies | 25 | 27 | nao localizado por regex (conferir por texto) |
| n cases summed, FTD (per unique cohort) | 532 | 635 | nao localizado por regex (conferir por texto) |
| n cases summed, PSP (per unique cohort) | 419 | 474 | nao localizado por regex (conferir por texto) |
| n cases summed, HD (per unique cohort) | 366 | 396 | nao localizado por regex (conferir por texto) |
| n cases summed, VaD (per unique cohort) | 1106 | 1117 | nao localizado por regex (conferir por texto) |
| n cases summed, CBD/CBS (per unique cohort) | 57 | 90 | nao localizado por regex (conferir por texto) |
| n cases summed, PPA (per unique cohort) | 15 | 41 | 04_proteomics.md:3, 04_proteomics.md:43, 05_metabolomics.md:15, 07_data_analysis.md:21, 08_discussion.md:15 |
| n cases summed, AD (per unique cohort) | 2782 | 2733 | nao localizado por regex (conferir por texto) |
| n cases summed, MCI (per unique cohort) | 2770 | 2322 | nao localizado por regex (conferir por texto) |
| proteomica studies | 58 | 59 | 04_proteomics.md:3, 04_proteomics.md:7, 04_proteomics.md:25, 08_discussion.md:15 |
| metabolomica studies | 43 | 47 | 05_metabolomics.md:3, 05_metabolomics.md:27, 05_metabolomics.md:53, 07_data_analysis.md:48, 08_discussion.md:27 |
| lipidomica studies | 23 | 25 | 03_matrices.md:40, 06_lipidomics.md:17 |
| metabolomics+lipidomics studies | 53 | 59 | nao localizado por regex (conferir por texto) |
| metabolomics AND lipidomics | 13 | 13 (inalterado) | - |
| Supervised-ML studies | 39 | 41 | 04_proteomics.md:35, 07_data_analysis.md:17, 07_data_analysis.md:25, 07_data_analysis.md:54, 08_discussion.md:9 |
| ML studies with validation CV | 23 | 25 | 04_proteomics.md:39, 06_lipidomics.md:74, 08_discussion.md:23 |
| ML studies with validation holdout | 17 | 18 | 02_search.md:17, 04_proteomics.md:23, 06_lipidomics.md:64, 06_lipidomics.md:104, 06_lipidomics.md:120, 07_data_analysis.md:7, 07_data_analysis.md:47, 07_data_analysis.md:54, 08_discussion.md:9 |
| ML studies with validation externa | 10 | 10 (inalterado) | - |
| matriz = LCR | 23 | 25 | nao localizado por regex (conferir por texto) |
| matriz = plasma | 26 | 28 | nao localizado por regex (conferir por texto) |
| matriz = soro | 16 | 19 | nao localizado por regex (conferir por texto) |
| matriz = tecido cerebral | 36 | 38 | nao localizado por regex (conferir por texto) |
| matriz = urina | 8 | 8 (inalterado) | - |
| separacao = RP | 83 | 86 | nao localizado por regex (conferir por texto) |
| separacao = HILIC | 11 | 11 (inalterado) | - |
| separacao = GC | 3 | 4 | nao localizado por regex (conferir por texto) |
| separacao = CE | 3 | 3 (inalterado) | - |
| separacao = nenhuma | 7 | 8 | nao localizado por regex (conferir por texto) |
| analisador = QqQ | 28 | 30 | nao localizado por regex (conferir por texto) |
| analisador = QTOF | 17 | 19 | nao localizado por regex (conferir por texto) |
| analisador = Orbitrap | 49 | 50 | nao localizado por regex (conferir por texto) |
| aquisicao = DDA | 39 | 40 | nao localizado por regex (conferir por texto) |
| aquisicao = DIA | 14 | 16 | nao localizado por regex (conferir por texto) |
| aquisicao = MRM | 21 | 23 | nao localizado por regex (conferir por texto) |
| aquisicao = PRM | 9 | 9 (inalterado) | - |
| abordagem = alvo | 31 | 34 | nao localizado por regex (conferir por texto) |
| abordagem = nao-alvo | 61 | 64 | nao localizado por regex (conferir por texto) |
| abordagem = semi | 19 | 20 | nao localizado por regex (conferir por texto) |
| Studies published 2015-2019 | 17 | 20 | 05_metabolomics.md:9, 08_discussion.md:7, 08_discussion.md:9 |
| Studies published 2020-2022 | 34 | 36 | 08_discussion.md:7, 08_discussion.md:9 |
| Studies published 2023-2026 | 60 | 62 | 08_discussion.md:7, 08_discussion.md:9 |
| QUADOMICS mean / median | 55.2% / 54% | 54.9% / 54% | nao localizado por regex (conferir por texto) |
| Reports assessed, databases arm | 167 | 167 (inalterado) | - |
| PRISMA other methods: identified / duplicates / screened | - | 27 / 1 / 26 | nao localizado por regex (conferir por texto) |
| PRISMA other methods: assessed / excluded / included | - | 26 / 19 / 7 | nao localizado por regex (conferir por texto) |
| PRISMA total studies included | 111 | 118 | 02_search.md:13, 03_matrices.md:11, 04_proteomics.md:3, 05_metabolomics.md:3, 06_lipidomics.md:7, 07_data_analysis.md:3, 08_discussion.md:3 |
| Fig 4 / graphical abstract: ML studies (named supervised) | 39 | 41 | 04_proteomics.md:35 |
| Graphical abstract: external validation share of ML studies | 26% | 24% | 07_data_analysis.md:19, 07_data_analysis.md:58, 08_discussion.md:33 |
| Fig 5 strings not categorised (unmapped + non-specific) of total | 25 of 430 | 25 of 458 | nao localizado por regex (conferir por texto) |
| [03:9] matrix tecido cerebral (studies) | 36 | 38 | 03_matrices.md:9 |
| [03:9] matrix plasma (studies) | 26 | 28 | 03_matrices.md:9 |
| [03:9] matrix LCR (studies) | 23 | 25 | 03_matrices.md:9 |
| [03:9] matrix soro (studies) | 16 | 19 | 03_matrices.md:9 |
| [03:9] matrix urina (studies) | 8 | 8 (inalterado) | - |
| [03:9] matrix saliva (studies) | 1 | 1 (inalterado) | - |
| [03:9] matrix outra (studies) | 6 | 6 (inalterado) | - |
| [03:9] studies with >1 matrix / not stated | 6 / 1 | 8 / 1 | 03_matrices.md:9 |
| [03:9] target-principal studies | 71 | 76 | 03_matrices.md:9, 04_proteomics.md:3 (43 = proteomics subset, see below) |
| [03:9] target-principal studies in Brain tissue | 33 | 35 | 03_matrices.md:9 |
| [03:9] target-principal studies in Plasma/serum/blood | 22 | 25 | 03_matrices.md:9 |
| [03:9] target-principal studies in CSF | 13 | 14 | 03_matrices.md:9 |
| [03:9] target-principal studies in Other | 5 | 5 (inalterado) | - |
| [03:9] CBD/CBS principal studies (brain only claim) | 6 | 8 | 03_matrices.md:9, 03_matrices.md:30 |
| [03:22] CSF studies / proteomic CSF | 23 / 17 | 25 / 17 | 03_matrices.md:22 |
| [03:22] CSF target-principal (FTD/HD/PSP split) | 13 (FTD 6, HD 4, PSP 3) | 14 (FTD 6, HD 4, PSP 4) | 03_matrices.md:22 |
| [03:26] blood studies (plasma+serum) / by omics (met, lip) | 41 / met 27, lip 17 | 45 / met 30, lip 18 | 03_matrices.md:26 |
| [03:26] blood target-principal (VaD/HD/FTD/PSP) | 22 (VaD 7, HD 6, FTD 5, PSP 4) | 25 (VaD 7, HD 6, FTD 7, PSP 6) | 03_matrices.md:26 |
| [03:26] blood studies with internal standards | 30 | 32 | 03_matrices.md:26 |
| [04:3] proteomics studies / target-principal | 58 / 43 | 59 / 44 | 04_proteomics.md:3 |
| [04:3] proteomics target-principal by disease | FTD 20, PSP 15, HD 7, CBD/CBS 6, VaD 5, PPA 1 | FTD 21, PSP 15, HD 7, CBD/CBS 6, VaD 5, PPA 1 | 04_proteomics.md:3 |
| [04:3] proteomics target-principal: brain / CSF | 27 / 10 | 28 / 10 | 04_proteomics.md:3 |
| [05:3] metabolomics studies / with lipidomics | 43 / 13 | 47 / 13 | 05_metabolomics.md:3 |
| [05:3] metabolomics target-principal | 19 | 23 | 05_metabolomics.md:3 |
| [05:3] metabolomics target-principal by disease (HD/VaD/PSP/FTD) | HD 7, VaD 6, PSP 5, FTD 1, PPA 0, CBD/CBS 0 | HD 8, VaD 6, PSP 7, FTD 3, PPA 1, CBD/CBS 2 | 05_metabolomics.md:3 |
| [05:3] metabolomics with AD/MCI principal | 25 | 25 (inalterado) | - |
| [07:17] named supervised-ML studies | 39 | 41 | 07_data_analysis.md:17, 07_data_analysis.md:19, 08_discussion.md:9 |
| [07:17] declared ML without algorithm | 2 | 2 (inalterado) | - |
| [07:17] ML studies with target-principal group (by disease) | 8 (VaD 3, HD 3, PSP 2, FTD 1) | 9 (VaD 3, HD 3, PSP 3, FTD 2) | 07_data_analysis.md:17 |
| [07:17] ML studies with target disease as comparator | 4 | 4 (inalterado) | - |
| [07:17] ML studies AD/MCI only | 27 | 28 | 07_data_analysis.md:17 |
| [07:17] algorithm: RF | 16 | 16 (inalterado) | - |
| [07:17] algorithm: SVM | 13 | 14 | 07_data_analysis.md:17 |
| [07:17] algorithm: LASSO | 11 | 12 | 07_data_analysis.md:17 |
| [07:17] algorithm: logistic/ridge regression | 10 | 10 (inalterado) | - |
| [07:17] algorithm: XGBoost/GB | 4 | 4 (inalterado) | - |
| [07:17] algorithm: elastic net | 3 | 3 (inalterado) | - |
| [07:17] algorithm: decision trees | 1 | 1 (inalterado) | - |
| [07:17] algorithm: NN/DL | 2 | 2 (inalterado) | - |
| [07:17] algorithm: k-NN | 2 | 2 (inalterado) | - |
| [07:17] algorithm: naive Bayes | 2 | 2 (inalterado) | - |
| [07:17] ML studies comparing >=2 algorithm families (tokens >=2) | 16 | 16 (inalterado) | - |
| [07:19] highest validation tier = externa (of named-ML studies) | 10 of 39 | 10 of 41 | 07_data_analysis.md:19 |
| [07:19] highest validation tier = holdout (of named-ML studies) | 14 of 39 | 14 of 41 | 07_data_analysis.md:19 |
| [07:19] highest validation tier = CV (of named-ML studies) | 14 of 39 | 16 of 41 | 07_data_analysis.md:19 |
| [07:19] highest validation tier = nenhuma (of named-ML studies) | 1 of 39 | 1 of 41 | 07_data_analysis.md:19 |
| [07:19] external share of ML studies | 26% | 24% | 07_data_analysis.md:19, 08_discussion.md:33 |
| [07:19/08:33] external tier where the MS model itself was re-tested (18% old claim: 7 of 39) | MANUAL: 'three of the ten' did not test the MS model | MANUAL: re-check the new external studies (O-rows: none external; R0188 unchanged; R0033/R0142 validacao edits do not change the tier) | 07_data_analysis.md:19, 08_discussion.md:33, 08_discussion.md:9 |
| [07:21] AUC tiers (approximate parse of desempenho) | 52 studies; descoberta median 0.900 (51% >=0.90; 47 values, 26 studies); CV median 0.860 (40% >=0.90; 35 values, 18 studies); holdout median 0.862 (30% >=0.90; 20 values, 12 studies); externa median 0.933 (70% >=0.90; 10 values, 7 studies) | 53 studies; descoberta median 0.893 (50% >=0.90; 48 values, 27 studies); CV median 0.873 (41% >=0.90; 34 values, 17 studies); holdout median 0.848 (27% >=0.90; 22 values, 13 studies); externa median 0.933 (70% >=0.90; 10 values, 7 studies) | 07_data_analysis.md:21 |
| [07:21] '33 studies reporting AUC' and tier medians as printed (0.96 / 0.84 / 0.86 / 0.935) | 33 studies; apparent 0.96 (8 st.), CV 0.84 (15), hold-out 0.86 (14), external 0.935 (3) | MANUAL recompute with the 07 script: the row above is only an approximate parse; known data-wave edits: O007 adds apparent AUC 0.886 (+1 AUC study), R0142 0.70 moves CV -> holdout, R0188 now lists 0.866 CV / 0.493 transfer / 0.856 holdout (0.857 dropped), R0033 AUC is discovery (not external), O001 Murley reports accuracy only | 07_data_analysis.md:21, 07_data_analysis.md:19 |
| [02:13] Section 2 PRISMA text: studies included | 111 studies (167 assessed, 56 excluded, 111 included) | 118 studies = 111 database + 7 other methods (databases arm unchanged: 167 assessed, 56 excluded) | 02_search.md:13, 02_search.md:11, 02_search.md:5 |
| [02:13] Section 2 must add the other-methods arm (R36) | - | 27 library files (1 duplicate PDF) -> 26 reports sought/assessed (0 not retrieved), 19 excluded, 7 included (Murley 2020, Griffiths 2019, Patassini 2019, Miedema 2022, Kaleta 2024, Hou 2025, Anand 2017) | 02_search.md:13 |
| [02:13] Extra exclusion reasons Section 2 must state | - | other-methods exclusions: E2 8, E3 5, E4 1 (thesis), year outside 2015-2026 4, targeted panel <10 analytes 1 (Forgacsova 2018); Dong 2021 (PDD) excluded as E3 (RF only cross-validates single-metabolite ROC, R26) | 02_search.md:13, 02_search.md:9 |
| [08:9] named-ML studies / studies, by period | 2015-2019 5 of 17 (29%); 2020-2022 10 of 34 (29%); 2023-2026 24 of 60 (40%) | 2015-2019 6 of 20 (30%); 2020-2022 11 of 36 (31%); 2023-2026 24 of 62 (39%) | 08_discussion.md:9 |
| [08:9] ML studies with external tier, by period | 2015-2019 2; 2020-2022 1; 2023-2026 7 | 2015-2019 2; 2020-2022 1; 2023-2026 7 (inalterado) | - |
| [08:9] median largest case group, by period | 2015-2019 22; 2020-2022 30.5; 2023-2026 40 | 2015-2019 21.5; 2020-2022 30.5; 2023-2026 40.0 | 08_discussion.md:9, 08_discussion.md:33 |
| [08:9] median QUADOMICS, by period | 2015-2019 62; 2020-2022 54.0; 2023-2026 54.0 | 2015-2019 62.0; 2020-2022 54.0; 2023-2026 54.0 | 08_discussion.md:9 |
| [08:33] studies pairing CSF and blood | 3 | 4 | 08_discussion.md:33 |
| [08:33] 'of 111 studies' wording | 111 | 118 | 08_discussion.md:33 |

## Marcadores R36 no manuscrito

- `manuscrito\05_metabolomics.md:3`: ...s principal group: HD (7), VaD (6), PSP (5) and FTD (1)<!-- R36: when Murley is added, update 43→44 studies, 19→20 target-principal, the 'only FTD principal study' senten...
- `manuscrito\08_discussion.md:7`: ...d 60 in 2023–2026, 21 of them in the partial year 2026.<!-- R36: recount after data wave (Murley 2020 and library studies would add to 2020–2022) --> Proteomics kept abou...
- `manuscrito\08_discussion.md:31`: ...ix, all brain proteomics [@10.1016/j.cell.2025.12.036].<!-- R36: recount after data wave (Murley 2020 adds nfvPPA and CBS plasma metabolomics/lipidomics; PPA and CBD/CBS...
- `manuscrito\08_discussion.md:39`: ...CBS and FTD metabolomics. <!-- no-cite: own methods --><!-- R36: recount after data wave -->...

## Correcoes R33 que podem alterar texto (ver task-dw-report.md para evidencias)

- R0334 n_casos/n_controles agora `nao informado` (descoberta = 98 participantes pareados); o valor antigo 30/31 era a divisao treino+teste do random forest.
- R0142: matriz plasma,soro (ADNI plasma; ASPREE soro); AUC 0.70 = conjunto teste (holdout).
- R0288: separacao normal-phase silica + RP (nao HILIC). R0575: n por resultados (48 VaD/49 controles). R0173: PE(18:0_20:4) nos resultados; CBS aparece na Tabela 1 (5/25).
- R0414: aquisicao MSE = DIA; plasma EDTA. R0033: validacao PRM n=214; AUC 0.849-0.897 na descoberta.
- R0188: 0.866 (CV treino) e 0.493 (transferencia entre coortes); 0.857 saiu do desempenho (limite de 3 entradas).
- R0100 (Stokkel): texto indica 2 coortes de replicacao (n=112 e n=78), nao 1. R0397: FTLD-TDP 65 proteinas a FDR 0.2. R0101: 24 proteinas (resultados) vs 25 (resumo). R0502: unidades absolutas de PENK removidas.
- Fix round 1 (R42): O007 validacao CV (n-fold) only, desempenho apparent 0.886; O002 AD principal with VaD/FTD/outra comparators and Orbitrap; Dong 2021 stays excluded (reason recorded); resumo validation table now base = named supervised only (declared ML reported separately).
- Coortes compartilhadas: urina (R0340/R0384/R0136) = 1 coorte; ADNI (R0042/R0285) = 1 coorte; n soma por coorte unica.
