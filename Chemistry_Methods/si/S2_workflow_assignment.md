# S2 Workflow Assignment

<!-- Regras: scripts/cm_workflows.py; manuais: dados/overrides_tipos.csv; decisões: dados/log_decisoes.csv (T2, T5). -->

## S2.1 Unit and Rules

The unit of the benchmark is the analytical workflow: one omics layer of one study, or one stage when a study combined discovery with targeted verification. A script read the separation, ionization, analyzer, acquisition, sample preparation and approach fields of the parent extraction sheet, layer by layer, and assigned one of nine types with the ordered rules of Table S3. A value that could not be attributed to a layer stopped the script with the study and field named. Workflows are identified by the study identifier, the initial of the layer (M, L or P) and a running number.

**Table S3.** Ordered rules for assigning workflow types. For metabolomics and lipidomics the rules are tried in the order listed; proteomics uses R1 only.

| Rule | Layer | Condition | Type |
|-------|------------|------------------------------------------------------------|-------------|
| R11 | Metabolomics, lipidomics | The layer is recorded with separate untargeted and targeted sub-approaches: two workflows, untargeted as discovery and targeted as verification, each typed by the rules below | Two workflows |
| R2/R10 | Metabolomics, lipidomics | A commercial kit is named in sample preparation or analyzer (Biocrates AbsoluteIDQ p150/p180, MxP, Lipidyzer, HM Meta, HM Lipid or Q-numbered kit codes) | K-KIT |
| R9 | Metabolomics, lipidomics | A non-LC separation (GC, CE or none) and RP or HILIC LC in the same layer: one orthogonal workflow plus one LC workflow typed by R4 or R5 | O-ORT plus LC type |
| R3 | Metabolomics, lipidomics | GC or CE separation; electron ionization; no separation (direct infusion); or chemical derivatization in sample preparation | O-ORT |
| R4 | Metabolomics | Targeted design; untargeted or semi-targeted design | M-TGT; M-UNT |
| R5 | Lipidomics | Targeted (class-targeted) design; untargeted or semi-targeted design | L-CLS; L-UNT |
| R1 | Proteomics | DDA or DIA together with PRM or MRM: discovery workflow (P-DIA if DIA, otherwise P-DDA) plus verification workflow (P-TGT); PRM or MRM only; DIA only; DDA, or isobaric tags without a stated mode | Two workflows; P-TGT; P-DIA; P-DDA |
| R6 | Any | No rule applies: the workflow stays untyped and the script reports it | None remained |

## S2.2 Manual Assignments and Logged Decisions

Three workflows were typed manually, each with a quoted passage as evidence (Table S4). One proteomic workflow first stayed untyped because the main text did not state the acquisition mode; the mode was then found in a supplementary file. Targeted proteomic workflows without isotope-labeled peptides (four studies, and one more whose standard type could not be read) were kept as P-TGT: the missing standard lowers the quantitative-rigor score, not the type. All decisions, with date, reason and the studies affected, are in the decision log deposited with the data (Data Availability; the log is kept in Portuguese, the working language of the project).

**Table S4.** Workflow types assigned manually, with the supporting passage.

| Workflow | Type | Evidence |
|----------|-------|----------------------------------------------------------------------------------|
| R0527-P1 | P-DDA | Methods: an Orbitrap Fusion Tribrid instrument with "a synchronous precursor selection MS3 method", a data-dependent acquisition; DDA is not named in the text, so the type is inferred from the method |
| R0125-L1 | L-UNT | Methods: "Only samples for GC-MS analysis were subjected to derivatization"; lipids were measured on the untargeted LC-MS lipid platform (Q Exactive), so derivatization and GC apply only to the metabolomic layer |
| R0718-P1 | P-DDA | Supplementary File 1, NanoLC-MS/MS analysis: the Q Exactive was "operating in data-dependent acquisition mode" (GeLC-MS/MS with spectral counting) |

## S2.3 Workflows

The 66 studies yielded 88 workflows (Table S5). The DOI identifies each study; full study data are in Table S1.

**Table S5.** The 88 workflows of the benchmark. RD main group: yes when a rare (target) dementia is a main study group (Section S1.4). Rule: rule of Table S3 that assigned the type, or manual (Table S4).

{{table:workflows}}
