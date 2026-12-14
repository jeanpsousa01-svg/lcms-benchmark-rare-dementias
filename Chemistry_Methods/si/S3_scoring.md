# S3 Re-Extraction Protocol, Scoring Rules and Agreement

<!-- Fontes: docs/protocolo_reextracao.md, docs/regras_pontuacao.md (aprovadas no Gate 1; correções nos adendos do Gate 2), dados/log_decisoes.csv (R31–R38), dados/*.csv. Tabelas geradas por scripts/cm_supplementary.py. -->

## S3.1 Re-Extraction Protocol

For each of the 66 studies, 13 fields of reported practice were re-extracted from the full article and every supplementary file that could be obtained (Table S6), one row per study and field, with a status, a value and the location of the value (section, table, or supplementary file and page). The reading order was Methods, tables, supplementary files and Results; a field was declared not reported only after all four had been read.

*Statuses.* A value is recorded when the article or its supplementary material reports the item, and requires a location. NR (not reported) means absent from both the article and its supplementary material. FI (source unavailable) means that the article or a supplementary file could not be obtained or read; FI is never NR and is counted apart. NA (not applicable) is allowed only for the false discovery rate and minimum peptides per protein in studies without proteomics, and for fasting when the matrix is CSF only; hemolysis or blood contamination of CSF is never NA.

*What counts as reported.* A number, category or criterion stated in the study's own text, tables or supplementary files. A reference to a previously published protocol counts only if the cited work was opened and read, and the location then points to it. No value was inferred from other studies of the same cohort, from typical practice on the platform, or from other work of the same group.

*Format and validation.* Numeric fields (CV in QC samples, volume, number of calibration levels, minimum peptides) accept a number only, with qualifiers kept in a note; the false discovery rate is a fraction in (0, 0.1]; the number of levels and of peptides are integers. A validator rejects a value without location, a status outside the four above, an NA outside the allowed cases, a missing or duplicated study–field row, and an unknown field.

*Clarifications adopted during re-extraction* (logged and re-applied to all 66 studies). (1) A field is FI only when it is not found in the main text and the supplementary file that could hold it was not obtained or is unreadable; an unobtained file never turns into NR. (2) Time to freezing counts only as an interval from collection to freezing, or as "frozen within" a stated time; a time to centrifugation or separation alone, or "immediately" without an interval, is NR. (3) A field counts only when it describes the MS layer as declared practice: immunoassay limits, CV filters on non-QC replicates and CVs of internal standards are not QC precision; a CV threshold applied to QC samples is recorded, with a note that it is a filter. (4) A calibration entry is recorded as none only when the source states that no curve was used or describes relative quantification (label-free, spectral counting, isobaric reporter ions, or ratios to an internal or isotope-labeled standard without a curve); an undescribed quantification method is NR.

*Sources.* Supplementary files of studies in PubMed Central were retrieved from Europe PMC; the fields that depend on files still pending are FI (Section 2.2 of the main text). The re-extraction was performed by AI agents under this protocol and audited by a separate AI reviewer agent on a sample of cells (main text, Section 2.7).

**Table S6.** Re-extracted fields, definitions and status counts over the 66 studies (858 cells).

{{table:reextraction_fields}}

## S3.2 Scoring Rules

The scores measure reported practice, not performance. Each score is an integer, NR or FI. A field that the parent sheet records per layer is read for the layer of the workflow. A value outside the expected vocabulary stops the script with the study and field named; nothing becomes 0 or NR silently, and nothing is imputed. FI in a re-extracted field propagates only when the score depends on it; otherwise the score is computed from the remaining items. The rules below were approved at the first author checkpoint; the corrections described in Section 2.5 of the main text are included.

*Coverage (1–3).* The anchor is the first integer of the number of features, proteins or lipids recorded in the parent sheet, ranked in tertiles within each omics layer: up to the 33rd percentile scores 1, up to the 67th percentile 2, above it 3. The cut-offs use only workflows of the layer with a count. An entry recorded as not reported is NR even when it contains a number in parentheses, because that number counts differential features or a targeted panel. Verification workflows are NR, because the count describes the discovery stage. When the first number is ambiguous or a differential count, or when a study with two or more layers or stages records one study-level count, an override that quotes the passage records the count of the layer, or NR when the source gives none (Table S7); the script stops on a multi-layer or stage-prefixed count without an override.

*Identification confidence (0–3).* Untargeted metabolomic, lipidomic and orthogonal workflows: identification level 1 scores 3, level 2 scores 2, levels 3–4 score 1, and an unreported level is NR; when several levels are reported, the best one counts. Targeted metabolomics, kits and class-targeted lipidomics: 3 when an authentic standard is declared (a calibration curve or level 1), otherwise 2. Targeted proteomics: 3 with isotope-labeled peptides, otherwise 2. Discovery proteomics (capped at 2): 2 when the false discovery rate is at most 1% and at least two peptides per protein are required, 1 when a false discovery rate is reported without meeting both criteria, NR when no false discovery rate is reported. A score of 0 is not emitted by the current vocabulary.

*Quantitative rigor (0–3).* Isotope-labeled internal standard and calibration curve, 3; isotope-labeled standard used as a ratio without a curve, 2; non-isotopic standard, 1; no standard, 0. The standard entry is read clause by clause: a negated clause, a tandem-mass-tag reference channel or retention-time peptides alone are not a standard, and an entry with no affirmed standard scores 0. An isotope-labeled standard is one described as stable-isotope labeled, carbon-13, nitrogen-15, deuterated or deuterium-prefixed, heavy, or labeled; a negated mention (for example "no stable-isotope-labeled standard" or "nonisotopic") is never isotope-labeled. A calibration curve is present when the entry does not state none. When the re-extracted standard type is NR, the parent sheet is used (isotope-labeled, 2; other standard, 1; none, 0; not reported, NR).

*Precision and drift control (0–3).* Pooled QC with batch or drift correction and a reported QC CV, 3; pooled QC without correction or without CV, 2; blanks, standards or another QC only, or correction without a pooled QC, 1; an explicit statement of no QC, 0; not reported, NR. The re-extracted QC type is used when it holds a value, otherwise the parent sheet. A correction counts when the parent sheet records one or the re-extracted QC entry or its note names one (for example SERRF, LOESS or LOWESS, QC-RLSC, ComBat, batch-effect or drift correction, a plate factor, or normalization to the pooled QC or plate); "batch" alone, "derivatized" and a negated correction ("no batch correction was applied") are not corrections. A negated pool ("no pooled QC") is not a pool; an entry stating that no QC sample type was described scores 1 when standards are reported and NR otherwise. An override with a quoted passage sets the correction when the parent entry does not hold for a layer (Table S7).

*Sample economy (0–3).* Volume per analysis of at most 20 µL scores 3, at most 100 µL 2, above 100 µL 1. One point is subtracted (minimum 0) when fewer than two applicable pre-analytical items are reported: hemolysis or blood contamination of CSF, time to freezing and tube material always apply, and fasting applies when the matrix includes plasma or serum. When the deduction would depend on unavailable items, the score is FI. NR or FI volume gives NR or FI.

*Transferability (0–3).* External cohort, 3; hold-out set, 2; cross-validation, 1; none, 0; not reported, NR. None includes studies with neither a predictive model nor a replication cohort, which account for 28 of the 30 workflows scored 0. When several validation designs are reported, the highest counts.

*Reporting completeness.* The fraction of four method fields (separation, ion source and polarity, acquisition, QC), read for the layer, left unreported. Separation, ion source and acquisition come from the parent sheet; QC comes from the re-extracted QC type first, as for precision, and a QC field whose source is unavailable leaves the denominator. It is shown beside the scores and does not enter them; it is empty only when every re-extracted cell of the study is FI.

*Targeted workflows without the decisive item.* When the decisive field of a targeted workflow is NR (standard type in targeted proteomics; calibration and identification level in targeted metabolomics, kits and class-targeted lipidomics), identification confidence is 2 (standard not declared).

**Table S7.** Values set by evidence-based override: coverage counts and batch or drift corrections. The quoted passage is from the article named by the workflow identifier (Table S5).

{{table:coverage_overrides}}

## S3.3 Double Scoring and Agreement

A 20% sample stratified by omics layer (at least three workflows per layer; random seed 20261208) gave 18 workflows. One author scored them blind to the script output, from each article and its supplementary information, in a spreadsheet that listed the rules but not the within-layer tercile cut-offs for coverage. Quadratic-weighted Cohen's kappa was computed per metric on pairs in which both the script and the author gave a numeric score, with 95% confidence intervals from 2,000 percentile bootstrap resamples; kappa is reported as undefined, with the percentage agreement, when both raters give one constant score or fewer than two numeric pairs exist. Agreement on scorability compares whether each rater gave a number or a status (NR or FI). Disagreements were then reconciled (main text, Section 2.5); only the blind round is interpreted as reliability. The blind spreadsheet was overwritten during reconciliation; the deposited blind scores (dupla_pontuacao_cega.csv) were reconstructed from the working record of the filled sheet before reconciliation and reproduce the originally computed kappa values to four decimals [PENDENTE AUTOR: confirmar os 108 valores cegos]. Table S8 gives the number of bootstrap resamples that were usable; resamples in which a rater gave a single constant score were dropped, and with 10 to 17 pairs the intervals are unstable.

**Table S8.** Agreement between the scripted scores and the blind second rater on 18 workflows (108 cells), against the corrected rules.

{{table:agreement}}

## S3.4 Aggregates

**Table S9.** Scores by workflow type: median [interquartile range] (scored/NR/FI workflows). Workflows with NR or FI do not enter the median.

{{table:aggregate}}

**Table S10.** Sensitivity of type medians to restricting the base to the 37 studies with a rare dementia as a main study group: median in all 66 studies / median in the 37 (scored workflows in the 66/in the 37). A dash marks a cell without scored workflows.

{{table:sensitivity}}

**Table S11.** Reporting completeness by workflow type: median fraction of the four method fields left unreported.

{{table:completeness}}
