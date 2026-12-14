"""Merge + harmonize the 12 extraction batches (Task 5C, ruling R21) and build summary artefacts.

Usage:
    python scripts/merge_extraction.py [busca/2026-11-06]

Reads   dados/extracao_lotes/lote_NN.csv, dados/extracao_template.csv, <dir>/registros.csv,
        <dir>/texto_completo.csv, <dir>/fulltext/*.txt, <dir>/prisma.json
Writes  dados/extracao.csv, dados/extracao_harmonizacao_log.csv, dados/pendentes_texto_completo.csv,
        dados/resumo_evidencias.md, <dir>/prisma.json (texto_completo stage + contexto count)

Rules are applied deterministically; every change goes to the log (id;campo;antes;depois;regra).
"""
import csv, glob, json, re, statistics, sys, unicodedata
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = {"FTD", "PPA", "CBD/CBS", "PSP", "HD", "VaD", "ARD"}
CONTROL = ["id", "elegivel_texto_completo", "motivo_exclusao_tc", "fonte_extracao"]
KEEP_NAO = set(CONTROL) | {"doi", "pmid", "ano", "primeiro_autor"}

# ---------------------------------------------------------------------------------------------
# R21 constants. Provenance: ids and case decisions come from the per-batch notes in
# .superpowers/sdd/2026-11-06-revisao-trac-omicas-demencias-raras/task-5b-batch-reports.md and the
# controller ruling R21 (a)-(h) in progress.md; the regex rules below generalise them.
# ---------------------------------------------------------------------------------------------
# (c) chromatography without MS: accepted only for multi-analyte profiling (>=10 analytes)
NO_MS_CHROMATOGRAPHY_IDS = {"R0727", "R0772"}   # batch-02 / batch-08 notes
MIN_ANALYTES = 10
ANALYTES_RE = re.compile(r"(?:restricted [^.]{0,80}?to )?the (\d+) known metabolites", re.I)
# (d) unsupervised methods are not ML; conformal prediction over PLS-DA is not ML
UNSUPERVISED_RE = re.compile(r"BIONIC|MONET|\bSNF\b|similarity network|k-means|cluster", re.I)
UNSUPERVISED_NAMED_RE = re.compile(r"BIONIC|MONET|\bSNF\b|similarity network fusion", re.I)  # also tested on estatistica
UNSUPERVISED_IDS = {"R0206"}                    # batch-10 note (BIONIC); R0343 (batch 01) already E3
CONFORMAL_IDS = {"R0007"}                       # batch-05 note
# (e) MS data must include a target disease or ML
MS_TARGET_CHECK_IDS = ["R0757", "R0768", "R0588"]   # batch-08 / batch-06 / batch-11 notes
# (f) vocabulary
PICK_IDS = {"R0164"}                            # Pick's disease coded 'outra' in batch 12 -> FTD
MIXED_AD_VAD_IDS = {"R0622"}                    # mixed-type AD+VaD coded 'outra' in batch 03 -> VaD
DISEASE_MAP = {"pick": "FTD", "pid": "FTD", "msa": "outra", "pd": "outra", "als": "outra", "sci": "outra",
               "dlb": "outra", "lbd": "outra", "mnd": "outra"}

VOCAB = {
    "doenca": {"AD", "MCI", "FTD", "PPA", "CBD/CBS", "PSP", "HD", "VaD", "ARD", "outra"},
    "matriz": {"plasma", "soro", "LCR", "tecido cerebral", "urina", "saliva", "sangue total", "outra", "nao informado"},
    "omica": {"proteomica", "metabolomica", "lipidomica", "nao informado"},
    "abordagem": {"alvo", "nao-alvo", "semi", "nao informado"},
    "separacao": {"RP", "HILIC", "GC", "CE", "nenhuma", "outra", "nao informado"},
    # NA = detection without mass spectrometer (R0772, LC with electrochemical detection)
    "ionizacao": {"ESI+", "ESI-", "APCI", "EI", "MALDI", "outra", "nao informado", "NA"},
    "analisador": {"QqQ", "QTOF", "Orbitrap", "TIMS", "MALDI-TOF", "outro", "nao informado", "NA"},
    "aquisicao": {"DDA", "DIA", "MRM", "PRM", "full-scan", "nao informado", "NA"},
    "padroes_internos": {"sim (marcados isotopicamente)", "sim (outros)", "nao", "nao informado"},
    "qc": {"pool", "brancos", "correcao_lote", "nenhum", "nao informado"},
    "nivel_identificacao_MSI": {"1", "2", "3", "4", "NA", "nao informado"},
    "papel_doenca": {"principal", "comparador"},
    "modelo_ML": {"LASSO", "elastic net", "RF", "SVM", "XGBoost/GB", "NN/DL", "outro supervisionado", "nenhum",
                  "nao supervisionado", "nao informado"},
    "validacao": {"CV", "holdout", "externa", "nenhuma", "NA", "nao informado"},
    "elegivel_texto_completo": {"SIM", "NAO", "PENDENTE"},
    "fonte_extracao": {"PMC", "biblioteca", "resumo"},
    "motivo_exclusao_tc": {"", "E1", "E2", "E3", "E4", "E5", "sem MS confirmado", "dados nao separados por doenca",
                           "duplicata de coorte"},
}
PAIR_FIELDS = {"separacao", "ionizacao", "analisador", "aquisicao"}
PAREN_FIELDS = {"modelo_ML", "validacao"}
# out-of-vocabulary values found in the batches -> mapping (field, value) -> new value
VOCAB_MAP = {}   # (field, value) -> new value; empty after fix round 1 (NA is now a valid value for non-MS detection)
EMPTY_FILL_FIELDS = ("modelo_ML", "validacao", "desempenho")   # R0239, R0335 left blank in batches: never infer

QUADOMICS_N = 17
# R28: country names normalised (applied to every token of pais_coorte)
COUNTRY_MAP = {"EUA": "Estados Unidos", "Holanda": "Países Baixos", "Paises Baixos": "Países Baixos"}
MOJIBAKE_MARKERS = ("\ufffd", "\u00c3", "\u00c2")   # U+FFFD and the leading bytes of UTF-8 text decoded as cp1252/latin-1


def fix_text(value):
    """Repair encoding damage: UTF-8-as-cp1252/latin-1 mojibake and Unicode composition (NFC)."""
    if not isinstance(value, str) or not value:
        return value
    if any(m in value for m in MOJIBAKE_MARKERS[1:]):
        for enc in ("cp1252", "latin-1"):
            try:
                value = value.encode(enc).decode("utf-8")
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
    return unicodedata.normalize("NFC", value)


def _fold(value):
    v = unicodedata.normalize("NFKD", fix_text(value)).replace("\ufffd", "")
    return "".join(ch for ch in v if not unicodedata.combining(ch)).strip().lower()


_COUNTRY_FOLD = {_fold(k): v for k, v in COUNTRY_MAP.items()}
_COUNTRY_FOLD["pases baixos"] = "Países Baixos"       # accented letter lost to U+FFFD


def norm_country(token):
    """Normalise one pais_coorte token (encoding repair + COUNTRY_MAP on accent-insensitive key)."""
    t = fix_text(token).strip()
    return _COUNTRY_FOLD.get(_fold(t), t)
# R33/R40: studies that share one participant cohort (aggregates count the cohort once); label -> ids.
# Evidence: urine cohort = identical n (57 AD/43 MCI/62 CN) from China-Japan Friendship Hospital, Apr-Nov 2022
# (R0340/R0384; R0136 re-uses the same 57/43/62 groups and cites Wang 2023 for the LC-MS method); ADNI primary
# analyses = R0042 (ADNI1 + ADNI-GO/2 serum) and R0285 (905 ADNI patients). R0685 uses ADNI only as the blood
# replication of a brain study (not the same label).
SHARED_COHORTS = {
    "urina-CJFH-2022": ["R0340", "R0384", "R0136"],
    "ADNI": ["R0042", "R0285"],
}
SHARED_COHORT_OF = {i: lab for lab, ids in SHARED_COHORTS.items() for i in ids}
SHARED_COHORT_NOTES = {"R0685": "usa ADNI apenas como replicacao sanguinea (n=767); coorte primaria cerebral independente, nao recebe o rotulo ADNI"}
OTHER_METHODS_CSV = "outros_metodos.csv"   # <busca dir>/outros_metodos.csv: doi;titulo;ano;decisao;motivo (R36)

# R23/R24: n_casos keys = disease vocabulary + "-pre" for presymptomatic/premanifest carriers (never pooled into cases)
PRE_KEYS = {"FTD-pre", "HD-pre"}
ML_DECLARED = "nao informado (ML declarado)"
N_CASOS_KEYS = VOCAB["doenca"] | PRE_KEYS
CORRECTIONS_PATH = ROOT / "dados" / "extracao_correcoes.csv"   # id;campo;valor;regra;evidencia (R23-R26 fix round)

# R25: papel_doenca defaults (target disease present -> target groups 'principal', AD/MCI/outra 'comparador';
# AD/MCI-only rows -> AD/MCI 'principal', outra 'comparador') and per-study overrides decided from titles/abstracts.
PAPEL_OVERRIDES = {
    "R0007": "outra:principal,AD:comparador,MCI:comparador,FTD:comparador",           # iNPH is the target
    "R0040": "AD:principal,outra:comparador,FTD:comparador,PSP:comparador,VaD:comparador",
    "R0100": "AD:principal,MCI:principal,FTD:comparador,outra:comparador",
    "R0125": "AD:principal,MCI:principal,VaD:comparador,outra:comparador",
    "R0178": "outra:principal,AD:comparador,FTD:comparador",                            # ALS peptidomics
    "R0199": "AD:principal,MCI:principal,FTD:comparador,outra:comparador",
    "R0334": "AD:principal,MCI:principal,HD:comparador,FTD:comparador,outra:comparador",
    "R0427": "AD:principal,MCI:principal,FTD:comparador,VaD:comparador",
    "R0431": "AD:principal,MCI:principal,VaD:comparador,FTD:comparador",
    "R0540": "outra:principal,FTD:comparador",                                          # ALS C9ORF72 fibroblasts
    "R0550": "outra:principal,FTD:comparador,PSP:comparador,CBD/CBS:comparador",      # CTE
    "R0642": "AD:principal,MCI:principal,FTD:comparador",
    "R0655": "outra:principal,PSP:comparador,AD:comparador",                          # PD polyamines
    "R0669": "FTD:principal,outra:principal",
    "R0691": "FTD:principal,outra:principal",
    "R0684": "AD:principal,FTD:principal",
    "R0244": "AD:principal,VaD:principal",
    "R0622": "AD:principal,VaD(mista):principal",
    "R0267": "AD:principal,PSP:principal",
    "R0319": "AD:principal,PSP:principal",
    "R0014": "VaD(PSCI):principal",
    "R0033": "VaD(CSVD-CI):principal,AD:comparador,outra:comparador",
    "O002": "AD:principal,VaD:comparador,FTD:comparador,outra:comparador",   # Griffiths: AD is the focus (R42)
    "R0414": "VaD(VCI):principal",
    "R0449": "VaD(SVD):principal",
    "R0510": "VaD(mista):principal",
    "R0429": "PPA(svPPA):principal",                 # semantic dementia counted once as PPA (R28)
}


# ======================= helpers =======================
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f, delimiter=";")
        return rd.fieldnames, list(rd)


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header, delimiter=";", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def split_top(value, sep=","):
    """Split on `sep` ignoring separators inside (...) or [...]."""
    out, depth, cur = [], 0, []
    for ch in value:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return [x for x in out if x]


def base_token(tok, field):
    """Reduce a multi-value token to its vocabulary term (strip omica: prefix and parenthetical detail)."""
    t = tok.strip()
    if field in PAIR_FIELDS and ":" in t:
        t = t.split(":", 1)[1].strip()
    if field == "modelo_ML" and t.startswith("nao supervisionado"):
        return "nao supervisionado"
    if field == "modelo_ML" and t.startswith("nao informado"):
        return "nao informado"          # e.g. 'nao informado (ML declarado)' (R26)
    if field in PAREN_FIELDS:
        t = re.sub(r"\s*\(.*$", "", t).strip()
        if field == "validacao":
            t = re.match(r"(CV|holdout|externa|nenhuma|NA|nao informado)\b", t).group(1) if re.match(
                r"(CV|holdout|externa|nenhuma|NA|nao informado)\b", t) else t
    return t


def is_admci_only(doenca):
    return not (set(split_top(doenca)) & TARGETS)


def normalize_desempenho(value):
    """R21(g): separators inside [...] (';' ',' ' - ') become ' / '."""
    out, depth_b, depth_p, i = [], 0, 0, 0
    while i < len(value):
        ch = value[i]
        if ch == "[":
            depth_b += 1
        elif ch == "]":
            depth_b = max(0, depth_b - 1)
        elif ch == "(":
            depth_p += 1
        elif ch == ")":
            depth_p = max(0, depth_p - 1)
        if depth_b and depth_p == 0 and ch in ";," and not (ch == "," and value[i - 1:i].isdigit()
                                                            and value[i + 1:i + 2].isdigit()):
            while out and out[-1] == " ":
                out.pop()
            out.append(" / ")
            i += 1
            while i < len(value) and value[i] == " ":
                i += 1
            continue
        if depth_b and depth_p == 0 and value.startswith(" - ", i):
            out.append(" / ")
            i += 3
            continue
        out.append(ch)
        i += 1
    return re.sub(r"( / ){2,}", " / ", "".join(out))


def count_analytes(text):
    m = ANALYTES_RE.search(text)
    return int(m.group(1)) if m else None


def chromatography_without_ms_eligible(n_analytes):
    """R21(c): chromatography without MS only for multi-analyte profiling (>=10 analytes)."""
    return n_analytes is not None and n_analytes >= MIN_ANALYTES


def validate_quadomics(itens, aplicaveis, score):
    """Return (problems, expected_aplicaveis, expected_score). Score = round-half-up(100*sim/aplicaveis)."""
    vals = [v.strip() for v in itens.split(",")] if itens else []
    problems = []
    if len(vals) != QUADOMICS_N:
        problems.append(f"{len(vals)} valores (esperado {QUADOMICS_N})")
    bad = sorted({v for v in vals if v not in ("sim", "nao", "incerto", "NA")})
    if bad:
        problems.append(f"valores invalidos {bad}")
    n_app = sum(1 for v in vals if v != "NA")
    n_sim = sum(1 for v in vals if v == "sim")
    exp = int(100 * n_sim / n_app + 0.5) if n_app else 0
    if str(n_app) != str(aplicaveis).strip():
        problems.append(f"aplicaveis {aplicaveis!r} != {n_app}")
    if str(exp) != str(score).strip():
        problems.append(f"score {score!r} != {exp}")
    return problems, n_app, exp


# ======================= R21 rules =======================
class Harmonizer:
    def __init__(self, rows, fulltext_dir=None):
        self.rows = rows                       # OrderedDict id -> dict
        self.log = []
        self.checks = []                       # human-readable evidence lines
        self.fulltext_dir = Path(fulltext_dir) if fulltext_dir else None

    def set(self, i, field, new, rule):
        old = self.rows[i].get(field, "")
        if old != new:
            self.rows[i][field] = new
            self.log.append((i, field, old, new, rule))

    def to_nao(self, i, motivo, rule):
        r = self.rows[i]
        cleared = [f for f in r if f not in KEEP_NAO and r[f] != ""]
        self.set(i, "elegivel_texto_completo", "NAO", rule)
        self.set(i, "motivo_exclusao_tc", motivo, rule)
        for f in cleared:
            self.set(i, f, "", rule)

    def full_text_sim(self, i):
        r = self.rows[i]
        return r["elegivel_texto_completo"] == "SIM" and r["fonte_extracao"] != "resumo"

    # (f) vocabulary
    def rule_f(self):
        for i, r in self.rows.items():
            if r["elegivel_texto_completo"] != "SIM" or not r["doenca"]:
                continue
            toks = split_top(r["doenca"])
            new = []
            for t in toks:
                t2 = DISEASE_MAP.get(t.lower(), t)
                if t2 not in new:
                    new.append(t2)
            if i in PICK_IDS and re.search(r"pick|PiD", r["comparadores"], re.I):
                new = [("FTD" if t == "outra" else t) for t in new]
                new = list(OrderedDict.fromkeys(new))
                self.set(i, "n_casos", re.sub(r"\boutra=", "FTD=", r["n_casos"]), "R21f")
            if i in MIXED_AD_VAD_IDS and "VaD" in new:
                new = [t for t in new if t != "outra"]
                m = re.search(r"VaD=(\d+).*outra=(\d+)", r["n_casos"])
                if m:
                    ad = re.search(r"AD=(\d+)", r["n_casos"])
                    self.set(i, "n_casos", f"AD={ad.group(1)},VaD={int(m.group(1)) + int(m.group(2))}" if ad
                             else f"VaD={int(m.group(1)) + int(m.group(2))}", "R21f")
                self.set(i, "limitacoes", r["limitacoes"].rstrip(". ") + ". VaD inclui demencia mista AD+VaD (codificada como VaD, R21f)",
                         "R21f")
            self.set(i, "doenca", ",".join(new), "R21f")

    # (c)
    def rule_c(self):
        for i in sorted(NO_MS_CHROMATOGRAPHY_IDS):
            r = self.rows[i]
            if r["elegivel_texto_completo"] == "NAO":
                self.checks.append(f"R21(c) {i}: ja NAO ({r['motivo_exclusao_tc']}) - mantido")
                continue
            n = None
            p = self.fulltext_dir / f"{i}.txt" if self.fulltext_dir else None
            if p and p.exists():
                n = count_analytes(p.read_text(encoding="utf-8", errors="replace"))
            if chromatography_without_ms_eligible(n):
                self.checks.append(f"R21(c) {i}: cromatografia sem MS, {n} analitos (>= {MIN_ANALYTES}) - mantido SIM")
                # no MS analyser: out-of-vocabulary 'NA' handled by VOCAB_MAP
            else:
                self.to_nao(i, "E2", "R21c")
                self.checks.append(f"R21(c) {i}: cromatografia sem MS, analitos={n} - NAO E2")

    # (d)
    def rule_d(self):
        for i, r in self.rows.items():
            if r["elegivel_texto_completo"] != "SIM" or r["fonte_extracao"] == "resumo":
                continue
            ml = r["modelo_ML"]
            if i in CONFORMAL_IDS or re.search(r"conformal", ml, re.I):
                self.set(i, "modelo_ML", "nenhum", "R21d")
                if "conformal" not in r["estatistica"].lower():
                    self.set(i, "estatistica", r["estatistica"].rstrip(", ") + ", conformal prediction", "R21d")
                continue
            blob = ml + " " + r["estatistica"]
            m = UNSUPERVISED_RE.search(ml) or UNSUPERVISED_NAMED_RE.search(blob)
            if i in UNSUPERVISED_IDS or m:
                method = "BIONIC (embedding de rede por deep learning)" if "BIONIC" in blob                     else (m.group(0) if m else "nao especificado")
                self.set(i, "modelo_ML", f"nao supervisionado: {method}", "R21d")
                if is_admci_only(r["doenca"]):
                    self.to_nao(i, "E3", "R21d")

    # (e)
    def rule_e(self):
        for i in MS_TARGET_CHECK_IDS:
            r = self.rows[i]
            if r["elegivel_texto_completo"] == "NAO":
                self.checks.append(f"R21(e) {i}: ja NAO ({r['motivo_exclusao_tc']}) - consistente")
            elif r["elegivel_texto_completo"] == "SIM" and r["fonte_extracao"] != "resumo" \
                    and r["modelo_ML"] in ("nenhum", "nao informado", ""):
                self.to_nao(i, "E3", "R21e")
                self.checks.append(f"R21(e) {i}: MS so AD vs controles, sem ML; doencas-alvo so por immunoblot - NAO E3")

    # (g)
    def rule_g(self):
        for i, r in self.rows.items():
            if r["desempenho"]:
                self.set(i, "desempenho", normalize_desempenho(r["desempenho"]), "R21g")

    # vocabulary mapping (out-of-vocabulary values)
    def rule_vocab_map(self):
        for i, r in self.rows.items():
            for (f, v), new in VOCAB_MAP.items():
                if r["elegivel_texto_completo"] != "NAO" and r[f] == v:
                    self.set(i, f, new, "vocab")
            if r["elegivel_texto_completo"] != "NAO" and r["doenca"]:
                for f in EMPTY_FILL_FIELDS:
                    if r[f] == "":
                        self.set(i, f, "nao informado", "vocab")

    # (a) must run last
    def rule_a(self):
        for i, r in self.rows.items():
            if r["fonte_extracao"] == "resumo":
                self.set(i, "elegivel_texto_completo", "PENDENTE", "R21a")
                self.set(i, "motivo_exclusao_tc", "", "R21a")

    # QUADOMICS fix-ups (score/aplicaveis recomputed from the 17 items)
    def rule_quadomics(self):
        for i, r in self.rows.items():
            if r["elegivel_texto_completo"] in ("SIM", "PENDENTE") and r["QUADOMICS_itens"]:
                probs, n_app, exp = validate_quadomics(r["QUADOMICS_itens"], r["QUADOMICS_aplicaveis"], r["QUADOMICS_score"])
                if len(r["QUADOMICS_itens"].split(",")) == QUADOMICS_N and not [p for p in probs if "valores" in p]:
                    self.set(i, "QUADOMICS_aplicaveis", str(n_app), "quadomics")
                    self.set(i, "QUADOMICS_score", str(exp), "quadomics")

    # corrections table (R23-R26 fix round): dados/extracao_correcoes.csv, applied and logged; no-op rows are audits
    def rule_corrections(self, corrections):
        for c in corrections:
            i = c["id"]
            if i not in self.rows:
                raise KeyError(f"correction for unknown id {i}")
            if self.rows[i]["elegivel_texto_completo"] == "NAO":
                self.checks.append(f"correcao ignorada ({i}, {c['campo']}): linha NAO")
                continue
            self.set(i, c["campo"], c["valor"], c["regra"])

    # R26: validacao NA when no model, 'nenhuma' when a model exists without validation
    @staticmethod
    def has_model(ml):
        return ml not in ("", "nenhum", "nao informado") and not ml.startswith("nao supervisionado") \
            and not ml.startswith("nao informado")

    def rule_r26_validacao(self):
        for i, r in self.rows.items():
            if r["elegivel_texto_completo"] == "NAO" or not r["doenca"]:
                continue
            if r["modelo_ML"] == "nenhum" and r["validacao"] == "nenhuma":
                self.set(i, "validacao", "NA", "R26")
            elif self.has_model(r["modelo_ML"]) and r["validacao"] == "NA":
                self.set(i, "validacao", "nenhuma", "R26")

    def rule_r26_admci(self):
        """AD/MCI-only inclusion via the ML clause requires validation (CV/holdout/external)."""
        for i, r in self.rows.items():
            if r["elegivel_texto_completo"] != "SIM" or r["fonte_extracao"] == "resumo" or not is_admci_only(r["doenca"]):
                continue
            toks = [base_token(t, "validacao") for t in split_top(r["validacao"])]
            if not any(t in ("CV", "holdout", "externa") for t in toks):
                if toks and toks[0] in ("nenhuma", "NA"):
                    self.to_nao(i, "E3", "R26")
                else:
                    self.checks.append(f"R26 {i}: AD/MCI-only com validacao {r['validacao']!r} - revisar")

    # R28: country normalisation
    def rule_countries(self):
        for i, r in self.rows.items():
            if r["pais_coorte"]:
                toks = [norm_country(t) for t in split_top(r["pais_coorte"])]
                self.set(i, "pais_coorte", ",".join(OrderedDict.fromkeys(toks)), "R28")

    # R33/R40: shared participant cohorts (aggregates count each cohort once)
    def rule_coorte(self):
        for i, r in self.rows.items():
            lab = SHARED_COHORT_OF.get(i, "")
            if r["elegivel_texto_completo"] == "NAO":
                lab = ""
            self.set(i, "coorte_compartilhada", lab, "R33")

    # encoding repair of every text field
    def rule_encoding(self):
        for i, r in self.rows.items():
            for f, v in list(r.items()):
                nv = fix_text(v)
                if nv != v:
                    self.set(i, f, nv, "encoding")

    # R25: papel_doenca
    def rule_papel(self):
        for i, r in self.rows.items():
            if r["elegivel_texto_completo"] == "NAO" or not r["doenca"]:
                continue
            self.set(i, "papel_doenca", papel_default(r["doenca"], i), "R25")

    def run(self):
        self.rule_encoding()
        self.rule_f()
        self.rule_c()
        self.rule_d()
        self.rule_e()
        self.rule_g()
        self.rule_vocab_map()
        corr = read_csv(CORRECTIONS_PATH)[1] if CORRECTIONS_PATH.exists() else []
        self.rule_corrections(corr)
        self.rule_countries()
        self.rule_r26_validacao()
        self.rule_r26_admci()
        self.rule_papel()
        self.rule_coorte()
        self.rule_quadomics()
        self.rule_a()
        return self.rows


def papel_default(doenca, i=""):
    """R25: 'FTD:principal,AD:comparador'. Overrides in PAPEL_OVERRIDES (VaD subtype in parentheses)."""
    if i in PAPEL_OVERRIDES:
        return PAPEL_OVERRIDES[i]
    toks = split_top(doenca)
    admci = is_admci_only(doenca)
    out = []
    for t in toks:
        main = (t in ("AD", "MCI")) if admci else (t in TARGETS)
        out.append(f"{t}:{'principal' if main else 'comparador'}")
    return ",".join(out)


def papel_problems(r):
    """papel_doenca must cover exactly the groups in `doenca` with a valid role."""
    keys, bad = [], []
    for t in split_top(r["papel_doenca"]):
        m = re.match(r"^([^:(]+)(?:\([^)]*\))?:(principal|comparador)$", t)
        if not m:
            bad.append(t)
        else:
            keys.append(m.group(1))
    if bad or sorted(keys) != sorted(split_top(r["doenca"])):
        return [f"papel_doenca {r['papel_doenca']!r} vs doenca {r['doenca']!r}"]
    return []


def n_casos_problems(value):
    """R23/R24: every `key=` in n_casos must be a disease key or FTD-pre/HD-pre; values start with a digit or 'nao informado'."""
    probs = []
    if value.startswith("nao informado") and "=" not in value:
        return probs
    for item in split_top(value):
        item_np = item
        if "=" not in item_np:
            probs.append(f"item sem chave: {item!r}")
            continue
        if len(re.findall(r"=", re.sub(r"\([^)]*\)", "", item_np))) != 1:
            probs.append(f"mais de um '=' no item: {item!r}")
        head = re.sub(r"\([^)]*\)", "", item_np).split("=", 1)
        if len(head) < 2:
            probs.append(f"item sem chave fora de parenteses: {item!r}")
            continue
        key = head[0].split(":")[-1].strip()
        if key not in N_CASOS_KEYS:
            probs.append(f"chave fora do vocabulario: {key!r}")
        if not re.match(r"\s*(\d|nao informado)", head[1]):
            probs.append(f"valor invalido: {item!r}")
        for inner in re.findall(r"\(([^)]*)\)", item_np):
            if re.search(r"[A-Za-z]=", inner):
                probs.append(f"chave dentro de parenteses: {item!r}")
    return probs


def vocab_problems(rows):
    """Return list of (id, field, value) outside the controlled vocabularies (non-NAO rows only)."""
    out = []
    for i, r in rows.items():
        for f in ("elegivel_texto_completo", "fonte_extracao", "motivo_exclusao_tc"):
            if r[f] not in VOCAB[f]:
                out.append((i, f, r[f]))
        if r["elegivel_texto_completo"] == "NAO" or not r["doenca"]:
            continue   # NAO rows (and abstract-only rows that were NAO) carry no extraction data
        for f, voc in VOCAB.items():
            if f in ("elegivel_texto_completo", "fonte_extracao", "motivo_exclusao_tc", "papel_doenca"):
                continue
            v = r[f]
            if v == "":
                out.append((i, f, "(vazio)"))
                continue
            for tok in split_top(v):
                if base_token(tok, f) not in voc:
                    out.append((i, f, tok))
        for p in n_casos_problems(r["n_casos"]):
            out.append((i, "n_casos", p))
        for p in papel_problems(r):
            out.append((i, "papel_doenca", p))
    return out


def quadomics_problems(rows):
    out = []
    for i, r in rows.items():
        if r["elegivel_texto_completo"] in ("SIM", "PENDENTE"):
            if r["QUADOMICS_itens"] or r["elegivel_texto_completo"] == "SIM":
                probs, _, _ = validate_quadomics(r["QUADOMICS_itens"], r["QUADOMICS_aplicaveis"], r["QUADOMICS_score"])
                out += [(i, p) for p in probs]
    return out


# ======================= summary =======================
def md_table(counter, header, total=None):
    lines = [f"| {header} | n |", "|---|---|"]
    for k, v in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {k} | {v} |")
    return "\n".join(lines)


def omica_tokens(r):
    return [t for t in split_top(r["omica"]) if t]


def n_by_key(n_casos):
    """Max n per key across matrices/prefixes (first integer after '='); 'nao informado' ignored."""
    out = {}
    for item in split_top(n_casos):
        if "=" not in item:
            continue
        parts = re.sub(r"\([^)]*\)", "", item).split("=", 1)
        if len(parts) < 2:
            continue
        key, val = parts
        m = re.match(r"\s*(\d+)", val)
        if m:
            k = key.split(":")[-1].strip()
            out[k] = max(out.get(k, 0), int(m.group(1)))
    return out


def disease_table(fts):
    """R25/R33: studies per disease as principal | comparador | total, unique cohorts, and summed n (cases only;
    carriers separate). n soma counts each participant cohort once (coorte_compartilhada, R33)."""
    prin, comp = Counter(), Counter()
    coh_n = {}                       # (cohort, key) -> max n over the studies of the cohort
    coh_dis = {}                     # disease -> set of cohort ids
    for r in fts:
        cohort = r.get("coorte_compartilhada") or r["id"]
        base = {}
        for t in split_top(r["papel_doenca"]):
            m = re.match(r"^([^:(]+)(?:\([^)]*\))?:(principal|comparador)$", t)
            base[m.group(1)] = m.group(2)
        for k, role in base.items():
            (prin if role == "principal" else comp)[k] += 1
            coh_dis.setdefault(k, set()).add(cohort)
        for k, n in n_by_key(r["n_casos"]).items():
            coh_n[(cohort, k)] = max(coh_n.get((cohort, k), 0), n)
    nsum = Counter()
    for (cohort, k), n in coh_n.items():
        nsum[k] += n
    keys = sorted((set(prin) | set(comp) | set(nsum)) - PRE_KEYS, key=lambda k: (-(prin[k] + comp[k]), k))
    L = ["## Estudos por doenca (principal | comparador | total estudos | coortes unicas; n = soma dos casos por coorte unica)", "",
         "| doenca | principal | comparador | total estudos | coortes unicas | n soma |", "|---|---|---|---|---|---|"]
    for k in keys:
        L.append(f"| {k} | {prin[k]} | {comp[k]} | {prin[k] + comp[k]} | {len(coh_dis.get(k, ()))} | "
                 f"{nsum[k] if nsum[k] else '-'} |")
    only_pre = sorted(r["id"] for r in fts if "HD-pre" in n_by_key(r["n_casos"]) and "HD" not in n_by_key(r["n_casos"]))
    if only_pre:
        L += ["", "Nota HD: " + ", ".join(only_pre) + " contribui(em) apenas com portadores pre-manifestos (HD-pre), sem casos manifestos; "
              "contam em 'HD' (estudos) mas nao no n soma de casos."]
    pre = Counter()
    for (cohort, k), n in coh_n.items():
        if k in PRE_KEYS:
            pre[k] += n
    L += ["", "Portadores presintomaticos/pre-manifestos (n soma, separado dos casos): " +
          ", ".join(f"{k} {pre[k]}" for k in sorted(PRE_KEYS) if pre[k]) + "."]
    L += ["", "Nota: n soma = maior n por chave em cada estudo (varias matrizes nao duplicam), primeiro inteiro apos '='; "
          "estudos da mesma coorte (coorte_compartilhada) contam uma vez (maior n da coorte); aproximado quando o texto traz "
          "subgrupos. Portadores ('-pre') nunca sao somados aos casos.", ""]
    return L


def build_summary(rows):
    fts = [r for r in rows.values() if r["elegivel_texto_completo"] == "SIM" and r["fonte_extracao"] != "resumo"]
    pend = [r for r in rows.values() if r["elegivel_texto_completo"] == "PENDENTE"]
    nao = [r for r in rows.values() if r["elegivel_texto_completo"] == "NAO"]
    n_other = sum(1 for r in fts if r["id"].startswith("O"))
    cohorts = {r.get("coorte_compartilhada") or r["id"] for r in fts}
    shared = Counter(r["coorte_compartilhada"] for r in fts if r.get("coorte_compartilhada"))
    L = ["# Resumo das evidencias (gerado por scripts/merge_extraction.py)", "",
         f"Base: dados/extracao.csv. Estudos incluidos com texto completo (SIM): **{len(fts)}** "
         f"(busca em bases: {len(fts) - n_other}; outros metodos, R36: {n_other}); "
         f"**coortes unicas: {len(cohorts)}** (estudos que compartilham coorte contam uma vez); "
         f"pendentes de texto completo (somente resumo, excluidos desta sintese): {len(pend)}; "
         f"excluidos no texto completo: {len(nao)}. Status provisorio (R3).", ""]
    if shared:
        L += ["Coortes compartilhadas (coorte_compartilhada, R33): " + "; ".join(
            f"{lab} = {', '.join(sorted(r['id'] for r in fts if r.get('coorte_compartilhada') == lab))}" for lab in sorted(shared))
            + ". " + " ".join(f"{i}: {note}." for i, note in sorted(SHARED_COHORT_NOTES.items())), ""]

    L += disease_table(fts)

    focus = Counter()
    for r in fts:
        ts = set(split_top(r["doenca"])) & TARGETS
        focus["doenca-alvo (>=1 de FTD/PPA/CBD-CBS/PSP/HD/VaD/ARD)" if ts else "somente AD/MCI/outra (clausula ML)"] += 1
    L += ["## Estudos por tipo de foco", "", md_table(focus, "foco"), ""]

    cross = Counter()
    for r in fts:
        for d in split_top(r["doenca"]):
            for o in omica_tokens(r):
                cross[f"{d} x {o}"] += 1
    L += ["## Doenca x omica", "", md_table(cross, "doenca x omica"), ""]

    def count_field(f, strip=True):
        c = Counter()
        for r in fts:
            seen = set()
            for tok in split_top(r[f]):
                t = base_token(tok, f) if strip else tok
                if t not in seen:
                    seen.add(t)
                    c[t] += 1
        return c
    L += ["## Matriz", "", md_table(count_field("matriz"), "matriz"), ""]
    L += ["## Separacao", "", md_table(count_field("separacao"), "separacao"), ""]
    L += ["## Analisador", "", md_table(count_field("analisador"), "analisador"), ""]
    L += ["## Aquisicao", "", md_table(count_field("aquisicao"), "aquisicao"), ""]
    L += ["## Abordagem", "", md_table(Counter(r["abordagem"] for r in fts), "abordagem"), ""]

    yr = Counter(r["ano"] for r in fts)
    L += ["## Ano de publicacao", "", md_table(dict(yr), "ano"), ""]

    ml = Counter()
    for r in fts:       # per study (set), not per token (R25)
        for t in {base_token(t, "modelo_ML") for t in split_top(r["modelo_ML"])} - {"nao informado"}:
            ml[t] += 1
    declared = sorted(r["id"] for r in fts if r["modelo_ML"] == ML_DECLARED)   # computed from the data (R27)
    L += ["## Modelos de ML usados (estudos por modelo; um estudo pode usar varios)", "", md_table(ml, "modelo_ML"), ""]
    n_ml = sum(1 for r in fts if {base_token(t, "modelo_ML") for t in split_top(r["modelo_ML"])}
               - {"nenhum", "nao informado", "nao supervisionado"})
    L += [f"Estudos com ML supervisionado especificado: {n_ml} de {len(fts)}.", "",
          f"Nota: {len(declared)} estudo(s) declaram ML sem especificar o algoritmo (modelo_ML = '{ML_DECLARED}': "
          f"{', '.join(declared) if declared else '-'}) e ficam fora das contagens por modelo (R26). "
          "Estudos com modelo_ML 'nao informado' sem ML declarado nao entram nessa nota.", ""]
    model_rows = [r for r in fts if Harmonizer.has_model(r["modelo_ML"])]          # named supervised only (R30/R42)
    declared_rows = [r for r in fts if r["modelo_ML"] == ML_DECLARED]
    repl_rows = [r for r in fts if r not in model_rows and r not in declared_rows]
    def val_counter(rs):
        c = Counter()
        for r in rs:
            for t in {base_token(t, "validacao") for t in split_top(r["validacao"])}:
                c[t] += 1
        return c
    L += [f"## Validacao do modelo ML (apenas estudos com modelo supervisionado; n = {len(model_rows)})", "",
          md_table(val_counter(model_rows), "validacao"), "",
          f"Estudos com ML declarado sem algoritmo nomeado (n = {len(declared_rows)}; fora da tabela acima, R30): "
          + (", ".join(f"{k} {v}" for k, v in sorted(val_counter(declared_rows).items())) or "-") + ".", "",
          f"## Replicacao/validacao do biomarcador (estudos sem modelo ML; n = {len(repl_rows)}; NA = nem modelo nem replicacao)", "",
          md_table(val_counter(repl_rows), "validacao"), "",
          "`validacao` registra a validacao do modelo OU a replicacao do biomarcador (R27); as duas tabelas acima nao se somam.", ""]

    scores = [int(r["QUADOMICS_score"]) for r in fts if r["QUADOMICS_score"] != ""]
    L += ["## QUADOMICS (apenas estudos SIM com texto completo, R21h)", ""]
    if scores:
        L += [f"- n = {len(scores)}; media = {statistics.mean(scores):.1f}%; mediana = {statistics.median(scores):.1f}%; "
              f"min-max = {min(scores)}-{max(scores)}%.", ""]
        by_t = Counter()
        sums = {}
        for r in fts:
            grp = "doenca-alvo" if set(split_top(r["doenca"])) & TARGETS else "AD/MCI-only"
            sums.setdefault(grp, []).append(int(r["QUADOMICS_score"]))
        for g, v in sorted(sums.items()):
            L.append(f"- {g}: n = {len(v)}, media = {statistics.mean(v):.1f}%, mediana = {statistics.median(v):.1f}%")
        L.append("")
        # per-item % sim among applicable
        names = ["1", "2", "3", "4.1", "4.2", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16"]
        L += ["| item | sim | aplicavel | % sim |", "|---|---|---|---|"]
        for k, nm in enumerate(names):
            vals = [r["QUADOMICS_itens"].split(",")[k] for r in fts]
            app = sum(1 for v in vals if v != "NA")
            sim = sum(1 for v in vals if v == "sim")
            L.append(f"| {nm} | {sim} | {app} | {100 * sim / app:.0f}% |" if app else f"| {nm} | 0 | 0 | NA |")
        L.append("")
    return "\n".join(L) + "\n"


# ======================= prisma =======================
def update_prisma(prisma_path, rows, recs, other_rows=None, other_log=None):
    p = json.loads(Path(prisma_path).read_text(encoding="utf-8"))
    sought = p["triagem"]["relatorios_buscados_para_texto_completo"]
    assert len(rows) == sought, (len(rows), sought)
    c = Counter(r["elegivel_texto_completo"] for r in rows.values())
    not_retrieved = c["PENDENTE"]
    assessed = sought - not_retrieved
    excl = Counter(r["motivo_exclusao_tc"] for r in rows.values() if r["elegivel_texto_completo"] == "NAO")
    included = c["SIM"]
    assert assessed == sum(excl.values()) + included, (assessed, excl, included)
    assert not_retrieved + assessed == sought
    contexto = count_contexto(recs)
    p["triagem"]["contexto_revisoes_sobre_o_tema_E4"] = contexto
    # R16: headline = unique records per database; per-query sums are supplementary
    ident = p["identificacao"]
    uniq = ident["registros_unicos_por_base_apos_fusao"]
    dup = ident["duplicatas_removidas"]
    both = ident.get("registros_unicos_por_base_nota", "")
    n_both = int(re.search(r"(\d+) est", both).group(1)) if re.search(r"(\d+) est", both) else None
    ident["identificados_unicos_por_base"] = {"PubMed": uniq["pubmed"], "Scopus": uniq["scopus"],
                                              "total": uniq["pubmed"] + uniq["scopus"]}
    assert n_both is not None, "cannot read cross-database overlap from prisma.json note"
    ident["duplicatas_removidas_R16"] = {"entre_bases": n_both, "preprint_H5": dup["duplicatas_preprint_ou_titulo_H5"],
                                         "total": n_both + dup["duplicatas_preprint_ou_titulo_H5"]}
    assert ident["identificados_unicos_por_base"]["total"] - ident["duplicatas_removidas_R16"]["total"] ==         p["triagem"]["registros_triados"], "R16 arithmetic: unique - duplicates != screened"
    ident["total_identificados_suplementar_nota"] = "suplementar (soma por consulta): total_identificados e duplicatas_removidas.total"
    p["texto_completo"] = {
        "relatorios_buscados": sought,
        "nao_recuperados": not_retrieved,
        "nao_recuperados_nota": "somente resumo disponivel (fonte_extracao=resumo); pendentes de download pelo autor (dados/pendentes_texto_completo.csv), R21a",
        "avaliados_elegibilidade": assessed,
        "excluidos_texto_completo_por_motivo": dict(sorted(excl.items())),
        "excluidos_texto_completo_total": sum(excl.values()),
        "estudos_incluidos": included,
    }
    p["outros_metodos"] = other_methods_block(other_rows or {}, other_log or [],
                                              library_files_outside_search(recs) if other_log else None)
    om = p["outros_metodos"]
    p["total_estudos_incluidos"] = {"bases_de_dados": included, "outros_metodos": om.get("incluidos", 0),
                                    "total": included + om.get("incluidos", 0)}
    assert p["total_estudos_incluidos"]["total"] == included + len(other_rows or {})
    Path(prisma_path).write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    return p["texto_completo"], contexto


def library_files_outside_search(recs, inventory_path=None):
    """Number of 01_Pesquisa_Clinica files whose DOI is not in registros.csv (DOI-less files count);
    None when the inventory is not available."""
    path = Path(inventory_path) if inventory_path else ROOT / "Artigos Revisão Qualificação" / "inventario_artigos.csv"
    if not path.exists():
        return None
    inv = read_csv(path)[1]
    dois = {r["doi"].lower().strip() for r in recs if r["doi"]}
    return sum(1 for r in inv if r["pasta"] == "01_Pesquisa_Clinica" and (not r["doi"].strip() or r["doi"].lower().strip() not in dois))


def other_methods_block(other_rows, log, n_files=None):
    """R36 PRISMA 2020 records identified from other methods. log = rows of outros_metodos.csv
    (doi;titulo;ano;decisao;motivo); other_rows = harmonised extraction rows O001... (SIM)."""
    if not log:
        return {}
    n = len(log)
    identified = n if n_files is None else n_files
    assert identified >= n, (identified, n)
    dec = Counter(r["decisao"] for r in log)
    assert set(dec) <= {"INCLUIR", "EXCLUIR"}, dec
    assert all(r["motivo"].strip() for r in log), "every decision needs a motivo"
    reasons = Counter(r["motivo"].split(":")[0].strip() for r in log if r["decisao"] == "EXCLUIR")
    included = dec["INCLUIR"]
    assert included == len(other_rows), (included, len(other_rows))
    inc_dois = {r["doi"].lower() for r in log if r["decisao"] == "INCLUIR"}
    assert inc_dois == {r["doi"].lower() for r in other_rows.values()}, "included DOIs differ between outros_metodos.csv and lote_13"
    assert n == included + sum(reasons.values())
    return {
        "fonte": "biblioteca da autora (Artigos Revisao Qualificacao/01_Pesquisa_Clinica): estudos primarios cujo DOI nao consta em registros.csv",
        "identificados": identified,
        "duplicatas_removidas": identified - n,
        "duplicatas_removidas_nota": "arquivos PDF repetidos do mesmo DOI na pasta (Staal 2025)" if identified > n else "",
        "triados": n,
        "excluidos_titulo_resumo": 0,
        "excluidos_titulo_resumo_nota": "etapa unica: os PDFs ja estavam disponiveis, entao cada registro foi avaliado no texto (mesmo livro de regras, protocolo/criterios_triagem.md, ano 2015-2026)",
        "relatorios_buscados": n,
        "nao_recuperados": 0,
        "relatorios_avaliados": n,
        "excluidos_por_motivo": dict(sorted(reasons.items())),
        "excluidos_total": sum(reasons.values()),
        "incluidos": included,
        "log": OTHER_METHODS_CSV,
    }


def count_contexto(recs):
    """E4 exclusions kept as context: observacao STARTS with 'contexto' (exact-match bug fixed)."""
    return sum(1 for r in recs if r["triagem_titulo_resumo"] == "EXCLUIR" and r["motivo_exclusao"] == "E4"
               and r["observacao_triagem"].lower().startswith("contexto"))


# ======================= main =======================
def main(argv):
    bdir = ROOT / (argv[0] if argv else "busca/2026-11-06")
    header, _ = read_csv(ROOT / "dados" / "extracao_template.csv")
    batch_header = [c for c in header if c not in ("papel_doenca", "coorte_compartilhada")]   # batches predate R25/R33
    rows = OrderedDict()
    for f in sorted(glob.glob(str(ROOT / "dados" / "extracao_lotes" / "lote_*.csv"))):
        h, rs = read_csv(f)
        assert h == batch_header, f"{f}: header differs from template"
        for r in rs:
            assert r["id"] not in rows, f"duplicate id {r['id']}"
            r["papel_doenca"] = ""
            r["coorte_compartilhada"] = ""
            rows[r["id"]] = r
    other_ids = {i for i in rows if i.startswith("O")}      # R36 other-methods batch (lote_13_outros_metodos.csv)
    _, tc = read_csv(bdir / "texto_completo.csv")
    assert set(rows) - other_ids == {t["id"] for t in tc}, "batches do not cover texto_completo.csv"
    log_path = bdir / OTHER_METHODS_CSV
    other_log = read_csv(log_path)[1] if log_path.exists() else []
    assert bool(other_ids) == bool(other_log), "lote_13 and outros_metodos.csv must both exist"
    _, recs = read_csv(bdir / "registros.csv")
    before = Counter(r["elegivel_texto_completo"] for i, r in rows.items() if i not in other_ids)
    before_motivo = Counter(r["motivo_exclusao_tc"] for i, r in rows.items()
                            if i not in other_ids and r["elegivel_texto_completo"] == "NAO")

    h = Harmonizer(rows, bdir / "fulltext")
    h.run()
    rows = OrderedDict(sorted(h.rows.items()))
    vp, qp = vocab_problems(rows), quadomics_problems(rows)
    write_csv(ROOT / "dados" / "extracao.csv", header, list(rows.values()))
    write_csv(ROOT / "dados" / "extracao_harmonizacao_log.csv", ["id", "campo", "antes", "depois", "regra"],
              [dict(zip(("id", "campo", "antes", "depois", "regra"), l)) for l in h.log])

    # pending list
    rec_by = {r["id"]: r for r in recs}
    tc_by = {t["id"]: t for t in tc}
    pend = []
    for i, r in rows.items():
        if r["elegivel_texto_completo"] == "PENDENTE":
            rc = rec_by[i]
            link = rc["doi_url"] or (f"https://pubmed.ncbi.nlm.nih.gov/{rc['pmid']}/" if rc["pmid"] else "")
            motivo = "PMC sem corpo (PMCID existe, texto nao extraido)" if tc_by[i]["pmcid"] else "resumo only (sem texto completo acessivel)"
            pend.append({"id": i, "doi_url": link, "titulo": rc["titulo"], "primeiro_autor": rc["primeiro_autor"],
                         "ano": rc["ano"], "motivo": motivo})
    write_csv(ROOT / "dados" / "pendentes_texto_completo.csv",
              ["id", "doi_url", "titulo", "primeiro_autor", "ano", "motivo"], pend)

    (ROOT / "dados" / "resumo_evidencias.md").write_text(build_summary(rows), encoding="utf-8")
    db_rows = OrderedDict((i, r) for i, r in rows.items() if i not in other_ids)
    om_rows = OrderedDict((i, r) for i, r in rows.items() if i in other_ids)
    tcs, contexto = update_prisma(bdir / "prisma.json", db_rows, recs, om_rows, other_log)

    after = Counter(r["elegivel_texto_completo"] for r in db_rows.values())
    after_motivo = Counter(r["motivo_exclusao_tc"] for r in db_rows.values() if r["elegivel_texto_completo"] == "NAO")
    print(json.dumps({"before": before, "before_motivo": before_motivo, "after": after, "after_motivo": after_motivo,
                      "log_rows": len(h.log), "log_by_rule": Counter(l[4] for l in h.log),
                      "pending": len(pend), "checks": h.checks, "vocab_problems": vp[:60], "n_vocab_problems": len(vp),
                      "quadomics_problems": qp, "prisma_texto_completo": tcs, "contexto": contexto},
                     ensure_ascii=False, indent=1))
    return rows, h


if __name__ == "__main__":
    main(sys.argv[1:])
