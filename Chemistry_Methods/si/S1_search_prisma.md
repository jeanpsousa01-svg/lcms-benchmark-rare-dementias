# S1 Literature Search and Study Selection

<!-- Contagens de busca/2026-11-06/prisma.json, contagens.json, S1_nota.md e strings.txt. prisma.json tem status "provisional — awaiting human verification": conferir antes da submissão (ver docs/checagem_final.md). -->

## S1.1 Databases and Search Strings

PubMed and Scopus were searched on 6 November 2026 with four query blocks: rare dementias (Q1), non-proteinopathic dementias (Q2), mild cognitive impairment compared with Alzheimer's disease (Q3) and machine learning applied to omics in dementia (Q4). Each block combined a disease term set with an omics term set and, for Q1–Q3, a mass spectrometry or chromatography term set; Q4 replaced the platform terms with machine-learning terms. The publication window was 2015–2026; in PubMed it was applied through the publication-date filter of the database API, not inside the strings. Language (English) and document type (articles and reviews) were filtered only in Scopus; in PubMed, animal-only records were excluded in the string, and language was checked at screening (no record was excluded for language). Table S2 gives the strings exactly as run. The sums of hits per query were 417 in PubMed and 825 in Scopus; after records retrieved by more than one query were merged, 371 PubMed and 734 Scopus records remained (1,105 in total).

**Table S2.** Search strings and hits per query block and database (6 November 2026). Hits are counted per query, before records found by more than one query were merged.

{{table:search_strings}}

## S1.2 Eligibility Criteria

A record was included when it met all of the following: (1) original research (not a review, editorial, letter, protocol or erratum); (2) human biofluid (plasma, serum, CSF, urine, saliva or other) or human post-mortem or biopsy tissue, not animal or cell models only; (3) metabolomics, lipidomics or proteomics by chromatography and/or mass spectrometry (LC-MS, GC-MS, CE-MS, MALDI or mass spectrometry imaging, direct MS, or MS-based targeted assays); (4) at least one target disease (frontotemporal dementia, primary progressive aphasia, corticobasal degeneration or syndrome, progressive supranuclear palsy, Huntington's disease, vascular dementia or vascular cognitive impairment, alcohol-related dementia or Wernicke–Korsakoff syndrome), or a study of Alzheimer's disease or mild cognitive impairment that compared patients with at least one target disease, or a study that applied machine learning to MS-based omics data in any dementia (for a study without a target disease, the model had to be validated by cross-validation, a hold-out set or an external cohort); and (5) publication in 2015–2026.

Exclusion codes, applied in the order E1, E4, E5, E2, E3 when several held, were: E1, animal or cell models only (including human induced pluripotent stem cell models and organoids); E2, no mass spectrometry or chromatography (immunoassay, aptamer or NMR only, transcriptomics, genomics or imaging); E3, disease outside the scope; E4, not original research; E5, language other than English. Records whose title and abstract did not allow a decision went to full-text assessment.

## S1.3 Selection

Of the 1,105 records, 342 duplicates were removed (333 found in both databases and 9 preprints or duplicate titles of a published version), leaving 763 records for title and abstract screening. Of these, 549 were excluded (E1, 198; E2, 66; E3, 183; E4, 102). Of the 214 reports sought in full text, 47 could not be retrieved, and 56 of the 167 assessed were excluded (animal or cell models only, 1; no MS-based method, 23; disease outside the scope, 24; not original research, 2; results not separated by disease, 2; MS use not confirmed, 4), leaving 111 studies. The authors' library added 27 primary-study records (one duplicate file removed); 19 of the 26 assessed were excluded and 7 were included, for 118 studies in the parent review (Figure S1).

![](FigS1_prisma.png){width=16cm}

**Figure S1.** PRISMA 2020 flow diagram of the parent review [@10.1136/bmj.n71]. Records from PubMed and Scopus (left) and from the authors' library (right) were screened with the same criteria.

## S1.4 Benchmark Base

The benchmark uses the eligible studies whose matrix included plasma, serum or CSF: 66 of the 118. The remaining 52 studies used tissue, urine, saliva or other matrices only. A study was counted as having a rare dementia as a main study group when one of the target diseases above (or a presymptomatic carrier group of frontotemporal dementia or Huntington's disease) was recorded as a main group rather than as a comparator; 37 of the 66 met this rule. Of the other 29, 11 include a target disease as comparator and 18 include none and entered only through the machine-learning criterion, so every one of them reported a validated model; comparisons of transferability between the 37 and the 29 are therefore partly set by eligibility (main text, Section 3.6). Every type-level aggregate is repeated on these 37 studies (Table S10).
