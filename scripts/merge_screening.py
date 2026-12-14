"""Merge + harmonize the title/abstract screening lots (Task 4C, ruling R15) and build PRISMA artefacts.

Usage:
    python scripts/merge_screening.py busca/2026-11-06 ["Artigos Revisão Qualificação/inventario_artigos.csv"] [--offline]

Reads   <dir>/triagem/lote_NN_decisoes.csv, <dir>/registros.csv, <dir>/abstracts.jsonl, <dir>/contagens.json
Writes  <dir>/registros.csv (screening columns), <dir>/triagem/harmonizacao_log.csv, <dir>/prisma.json,
        <dir>/revisao_humana.csv, <dir>/texto_completo.csv
PMCIDs come from the NCBI idconv API (cached in <dir>/_cache/idconv.json; --offline uses the cache only).
"""
import csv, difflib, glob, json, random, re, sys, time, urllib.parse, urllib.request
from collections import Counter
from pathlib import Path

MULTI_FIELDS = ("doenca", "omica", "matriz", "plataforma")
UA = {"User-Agent": "Mozilla/5.0 (compatible; systematic-review-env)"}
IDCONV = "https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/"

# ---- H2: INCLUIR records whose MS/platform was only inferred (ids from the per-lot notes + text scan) ----
H2_NOTE_IDS = {
    "R0151", "R0196", "R0197",                                   # lot 02
    "R0223", "R0239", "R0267", "R0270", "R0288",                 # lot 03
    "R0319", "R0335", "R0380", "R0391", "R0398",                 # lot 04
    "R0415", "R0453",                                            # lot 05
    "R0518",                                                     # lot 06
}
INFER_RE = re.compile(r"infer|conferir|implicit|implied|presumiv|provavel|assumido|sugerem|"
                      r"plataforma (?:humana )?nao (?:citada|informada)", re.I)
NO_PLATFORM = {"", "nao informado", "nao informada", "não informado"}
MS_RE = re.compile(
    r"mass[- ]spectromet|\bMS/MS\b|\b(?:U?H?PLC|LC|GC|CE|FIA|DI)[-\s]*(?:ESI[-\s]*)?(?:Q?TOF[-\s]*)?(?:HR)?MS\b|"
    r"\bUPLC|\bUHPLC|\bHPLC|orbitrap|\bTOF\b|MALDI|\bTMT\b|\bDIA\b|SWATH|chromatograph|\bMRM\b|\bPRM\b", re.I)

# ---- H3: E2 decided from cohort identity (assay not stated in abstract) ----
H3_NOTE_IDS = {"R0008", "R0025", "R0084", "R0056"}
H3_TRIGGER_RE = re.compile(r"UK Biobank|ADNI|biobank", re.I)   # cohort-identity cues
NON_MS_ASSAY_RE = re.compile(
    r"olink|proximity extension|somascan|somalogic|aptamer|\bnmr\b|nuclear magnetic|immunoassay|elisa|simoa|"
    r"luminex|antibod|multi-?plex|\barray\b|meso ?scale|nightingale|nulisa|affinity", re.I)

# ---- H4: chemometrics are not ML ----
CHEMO_RE = re.compile(r"PLS-?DA|OPLS|DIABLO|chemometr|fuzzy c-means", re.I)
TRUE_ML_RE = re.compile(r"random forest|\bRF\b|lasso|elastic net|\bSVM\b|support vector|xgboost|gradient boost|"
                        r"neural|deep learning|\bCNN\b|machine learning|aprendizado de maquina|conformal|"
                        r"logistic|regressao logistica|decision tree|arvore de decisao|ensemble|boruta", re.I)
TARGET_DISEASES = {"FTD", "PSP", "HD", "VaD", "VCI", "ARD", "ARBD", "DLB", "LBD", "CBD", "CSVD", "outra"}

# ---- human-review borderline EXCLUIR (per-lot screener notes) ----
BORDERLINE_NOTE_IDS = {
    "R0089", "R0006", "R0013", "R0036", "R0001", "R0032", "R0077",                    # lot 01
    "R0155", "R0174", "R0139", "R0123", "R0177", "R0195",                              # lot 02
    "R0208", "R0273", "R0211", "R0274", "R0255", "R0258", "R0297",                    # lot 03
    "R0341", "R0346", "R0347", "R0396", "R0364", "R0305", "R0376", "R0395",           # lot 04
    "R0330", "R0332", "R0316", "R0357",
    "R0402", "R0406", "R0409", "R0410", "R0456", "R0458", "R0437", "R0474",           # lot 05
    "R0515", "R0532", "R0554", "R0577",                                                # lot 06
    "R0605", "R0629", "R0624", "R0675",                                                # lot 07
    "R0702", "R0715", "R0744", "R0756", "R0741", "R0704",                              # lot 08
    "R0732", "R0759", "R0760", "R0761", "R0748", "R0771",
}
BORDERLINE_OBS_RE = re.compile(r"borderline|duvid|incerto|verificar|conferir", re.I)


# ======================= pure functions =======================
def normalize_multi(v):
    """H1: ';' -> ',' inside multi-value fields, trimming spaces around each item."""
    if not v:
        return ""
    return ",".join(p.strip() for p in re.split(r"[;,]", v) if p.strip())


def _norm_platform(p):
    return (p or "").strip().lower()


def is_inferred(row):
    return (_norm_platform(row["plataforma"]) in NO_PLATFORM
            or "nao informada" in _norm_platform(row["plataforma"])
            or bool(INFER_RE.search(row["observacao"] or ""))
            or row["id"] in H2_NOTE_IDS)


def abstract_states_ms(abstract):
    return bool(MS_RE.search(abstract or ""))


def _set(row, **kw):
    new = dict(row)
    new.update(kw)
    return new


def apply_h2(row, abstract):
    """INCLUIR with inferred MS/platform -> DUVIDA unless the abstract explicitly states MS/chromatography."""
    if row["decisao"] != "INCLUIR" or not is_inferred(row) or abstract_states_ms(abstract):
        return row, False
    obs = row["observacao"] or ""
    return _set(row, decisao="DUVIDA", motivo="",
                observacao="plataforma não informada" + (": " + obs if obs else "")), True


def assay_stated(abstract):
    return bool(NON_MS_ASSAY_RE.search(abstract or ""))


def apply_h3(row, abstract):
    """EXCLUIR E2 decided from cohort identity, assay not stated in abstract -> DUVIDA."""
    if row["decisao"] != "EXCLUIR" or row["motivo"] != "E2" or assay_stated(abstract):
        return row, False
    trig = H3_TRIGGER_RE.search((row["plataforma"] or "") + " " + (row["observacao"] or ""))
    modal = row["omica"] and any(o in row["omica"] for o in ("proteomica", "metabolomica", "lipidomica"))
    if not (row["id"] in H3_NOTE_IDS or (trig and modal)):
        return row, False
    obs = row["observacao"] or ""
    return _set(row, decisao="DUVIDA", motivo="",
                observacao="E2 inferido da identidade da coorte; ensaio não declarado no resumo" +
                           (": " + obs if obs else "")), True


def apply_h4(row, abstract):
    """INCLUIR relying only on PLS-DA/OPLS-DA/DIABLO and without a non-AD/MCI target disease -> DUVIDA."""
    if row["decisao"] != "INCLUIR":
        return row, False
    text = (row["observacao"] or "") + " " + (abstract or "")
    if not CHEMO_RE.search(text) or TRUE_ML_RE.search(text):
        return row, False
    if set(row["doenca"].split(",")) & TARGET_DISEASES:
        return row, False
    obs = row["observacao"] or ""
    return _set(row, decisao="DUVIDA", motivo="",
                observacao="ML apenas quimiometria (PLS-DA/OPLS-DA) sem doença-alvo" + (": " + obs if obs else "")), True


def _norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def _norm_doi(d):
    d = (d or "").strip().lower()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", d)


def _is_preprint(r):
    s = " ".join([r.get("tipo", ""), r.get("revista", ""), _norm_doi(r.get("doi", ""))]).lower()
    return "preprint" in s or "biorxiv" in s or "medrxiv" in s or _norm_doi(r.get("doi", "")).startswith("10.1101/")


def find_duplicates(recs, threshold=0.9):
    """H5: {removed_id: kept_id}. Same DOI or normalized-title difflib ratio >= threshold; keep peer-reviewed
    (else the first). Erratum/correction records are never treated as duplicates."""
    items = [r for r in recs if "erratum" not in (r.get("tipo", "")).lower()]
    nt = {r["id"]: _norm_title(r["titulo"]) for r in items}
    out = {}
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            da, db = _norm_doi(a.get("doi")), _norm_doi(b.get("doi"))
            same = bool(da) and da == db
            if not same:
                x, y = nt[a["id"]], nt[b["id"]]
                if not x or not y:
                    continue
                sm = difflib.SequenceMatcher(None, x, y)
                if sm.real_quick_ratio() < threshold or sm.quick_ratio() < threshold or sm.ratio() < threshold:
                    continue
            pa, pb = _is_preprint(a), _is_preprint(b)
            if not same and not (pa or pb):
                continue  # two peer-reviewed papers with different DOIs and near-identical titles (e.g. AD vs PD review)
            keep, drop = (b, a) if (pa and not pb) else (a, b)
            if drop["id"] not in out and keep["id"] not in out:
                out[drop["id"]] = keep["id"]
    return out


# ======================= I/O =======================
def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rd = csv.reader(f, delimiter=";")
        header = next(rd)
        return header, [dict(zip(header, r)) for r in rd]


def load_lots(d):
    rows = {}
    for f in sorted(glob.glob(str(Path(d) / "triagem" / "lote_*_decisoes.csv"))):
        _, rs = read_csv(f)
        for r in rs:
            rows[r["id"]] = {k: (r.get(k) or "").strip() for k in
                             ("id", "decisao", "motivo", "doenca", "omica", "matriz", "plataforma", "observacao")}
    return rows


def harmonize(rows, recs, abstracts):
    """Apply H1, H5, H3, H2, H4 in this order. Returns (rows, log, dups)."""
    log = []

    def upd(i, field, new, rule):
        old = rows[i][field]
        if old != new:
            log.append((i, field, old, new, rule))
            rows[i][field] = new

    for i, r in rows.items():                                     # H1
        for f in MULTI_FIELDS:
            upd(i, f, normalize_multi(r[f]), "H1")
    dups = find_duplicates(recs)                                  # H5
    for drop, keep in sorted(dups.items()):
        upd(drop, "decisao", "EXCLUIR", "H5")
        upd(drop, "motivo", "DUP", "H5")
        upd(drop, "observacao", f"duplicata de {keep}", "H5")
    for fn, rule in ((apply_h3, "H3"), (apply_h2, "H2"), (apply_h4, "H4")):
        for i in sorted(rows):
            if i in dups:
                continue
            new, ch = fn(rows[i], abstracts[i]["abstract"])
            if ch:
                for f in ("decisao", "motivo", "observacao"):
                    upd(i, f, new[f], rule)
    return rows, log, dups


# ======================= PMC / library =======================
def fetch_pmcids(ids, cache_path, offline=False):
    """Map each DOI/PMID to a PMCID via NCBI idconv (batches <=200, cached)."""
    cache = json.loads(Path(cache_path).read_text(encoding="utf-8")) if Path(cache_path).exists() else {}
    todo = [] if offline else sorted({i for i in ids if i and i not in cache})
    # idconv rejects requests that mix id types: separate DOI batches from PMID batches
    batches = []
    for group in ([i for i in todo if i.startswith("10.")], [i for i in todo if not i.startswith("10.")]):
        batches += [group[k:k + 200] for k in range(0, len(group), 200)]
    for batch in batches:
        url = IDCONV + "?" + urllib.parse.urlencode({"ids": ",".join(batch), "format": "json"})
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as resp:
                data = json.load(resp)
        except Exception as e:  # network failure: leave uncached
            print("idconv failed:", e, file=sys.stderr)
            continue
        found = {}
        for rec in data.get("records", []):
            if rec.get("pmcid"):
                found[(rec.get("requested-id") or "").lower()] = rec["pmcid"]
        for i in batch:
            cache[i] = found.get(i.lower(), "")
        time.sleep(0.5)
    Path(cache_path).parent.mkdir(exist_ok=True)
    Path(cache_path).write_text(json.dumps(cache, indent=1), encoding="utf-8")
    return cache


def library_dois(inv_path):
    if not inv_path or not Path(inv_path).exists():
        return set()
    _, rs = read_csv(inv_path)
    return {_norm_doi(r["doi"]) for r in rs if r.get("doi")}


# ======================= main =======================
def write_csv(path, header, rows, eol="\n"):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator=eol)
        w.writerow(header)
        for r in rows:
            w.writerow([r.get(h, "") for h in header])


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    offline = "--offline" in argv
    d = Path(args[0])
    inv = args[1] if len(args) > 1 else "Artigos Revisão Qualificação/inventario_artigos.csv"
    header, recs = read_csv(d / "registros.csv")
    for n, r in enumerate(recs, 1):
        r["id"] = f"R{n:04d}"
    abstracts = {}
    for l in open(d / "abstracts.jsonl", encoding="utf-8"):
        a = json.loads(l)
        abstracts[a["id"]] = a
    assert all(abstracts[r["id"]]["titulo"] == r["titulo"] for r in recs), "id/row-order mismatch"
    rows = load_lots(d)
    assert set(rows) == {r["id"] for r in recs}, "lots do not cover registros"
    cnt_before = Counter(r["decisao"] for r in rows.values())
    rows, log, dups = harmonize(rows, recs, abstracts)
    write_csv(d / "triagem" / "harmonizacao_log.csv", ["id", "campo", "antes", "depois", "regra"],
              [dict(zip(("id", "campo", "antes", "depois", "regra"), l)) for l in log])

    # registros.csv (screening columns written back; original CRLF + BOM kept)
    out_header = ["id"] + [h for h in header if h != "id"] + \
                 [c for c in ("doenca", "omica", "matriz", "plataforma", "observacao_triagem") if c not in header]
    for r in recs:
        s = rows[r["id"]]
        r["triagem_titulo_resumo"] = s["decisao"]
        r["motivo_exclusao"] = s["motivo"]
        for f in MULTI_FIELDS:
            r[f] = s[f]
        r["observacao_triagem"] = s["observacao"]
    write_csv(d / "registros.csv", out_header, recs, eol="\r\n")

    # counts
    after = Counter(s["decisao"] for s in rows.values())
    by_rule = Counter(l[4] for l in log)
    decision_changes = Counter(l[4] for l in log if l[1] == "decisao")
    excl_codes = Counter(s["motivo"] for s in rows.values() if s["decisao"] == "EXCLUIR" and s["motivo"] != "DUP")
    contexto = sum(1 for s in rows.values()
                   if s["decisao"] == "EXCLUIR" and s["motivo"] == "E4" and s["observacao"].lower().startswith("contexto"))  # prefix, not exact match

    # PRISMA
    cont = json.load(open(d / "contagens.json", encoding="utf-8"))
    qs = {k: v for k, v in cont.items() if not k.startswith("_")}
    hits = {db: sum(q[db]["total"] for q in qs.values()) for db in ("pubmed", "scopus")}
    uniq = {db: sum(1 for r in recs if db in r["bases"].split("+")) for db in hits}
    identified = sum(hits.values())
    dedup_cross = identified - len(recs)
    h5 = len(dups)
    screened = identified - dedup_cross - h5
    n_excl = sum(excl_codes.values())
    sought = after["INCLUIR"] + after["DUVIDA"]
    assert len(recs) == cont["_deduplicacao"]["registros_unicos"]
    assert identified - (dedup_cross + h5) == screened == len(recs) - h5
    assert screened - n_excl == sought, (screened, n_excl, sought)
    prisma = {
        "status": "provisional — awaiting human verification (Ruling R3)",
        "identificacao": {
            "registros_por_base_soma_consultas": hits,
            "registros_por_base_soma_consultas_nota": "soma dos 'total' de cada consulta (Q1-Q4); um registro que casa em >1 consulta da mesma base conta várias vezes",
            "registros_unicos_por_base_apos_fusao": uniq,
            "registros_unicos_por_base_nota": "registros únicos presentes em cada base após a fusão; %d estão nas duas (pubmed_e_scopus)" % cont["_deduplicacao"]["pubmed_e_scopus"],
            "total_identificados": identified,
            "duplicatas_removidas": {
                "dedup_entre_bases_e_consultas": dedup_cross,
                "dedup_entre_bases_e_consultas_nota": "total de hits − registros únicos (%d): duplicatas entre consultas da mesma base e entre bases" % len(recs),
                "duplicatas_preprint_ou_titulo_H5": h5,
                "duplicatas_preprint_ou_titulo_H5_ids": dict(sorted(dups.items())),
                "total": dedup_cross + h5,
            },
            "ja_na_biblioteca_nos_registros": sum(1 for r in recs if r["ja_na_biblioteca"]),
        },
        "triagem": {
            "registros_triados": screened,
            "excluidos_titulo_resumo": n_excl,
            "excluidos_por_motivo": {k: excl_codes.get(k, 0) for k in ("E1", "E2", "E3", "E4", "E5", "E6")},
            "contexto_revisoes_sobre_o_tema_E4": contexto,
            "decisao_final_incluindo_duplicatas": {k: after[k] for k in ("INCLUIR", "DUVIDA", "EXCLUIR")},
            "relatorios_buscados_para_texto_completo": sought,
        },
        "texto_completo": {
            "nao_recuperados": None,
            "excluidos_texto_completo_por_motivo": None,
            "estudos_incluidos": None,
        },
        "revisao_humana": {"concordancia": None},
    }

    # human-review sheet
    def link(r):
        return r["doi_url"] or (f"https://pubmed.ncbi.nlm.nih.gov/{r['pmid']}/" if r["pmid"] else "")
    rec_by = {r["id"]: r for r in recs}
    duvida = [i for i in sorted(rows) if rows[i]["decisao"] == "DUVIDA"]
    border, rest = [], []
    for i in sorted(rows):
        s = rows[i]
        if s["decisao"] == "EXCLUIR" and s["motivo"] != "DUP":
            if i in BORDERLINE_NOTE_IDS or BORDERLINE_OBS_RE.search(s["observacao"]) or not abstracts[i]["abstract"]:
                border.append(i)
            else:
                rest.append(i)
    sample = sorted(random.Random(42).sample(rest, round(0.10 * len(rest))))
    review_rows = []
    for i in sorted(set(duvida) | set(border) | set(sample)):
        s, r = rows[i], rec_by[i]
        review_rows.append({"id": i, "titulo": r["titulo"], "ano": r["ano"], "doi_url": link(r),
                            "decisao_ia": s["decisao"], "motivo_ia": s["motivo"],
                            "observacao": s["observacao"], "decisao_humana": "", "concordancia": ""})
    write_csv(d / "revisao_humana.csv", ["id", "titulo", "ano", "doi_url", "decisao_ia", "motivo_ia", "observacao",
                                         "decisao_humana", "concordancia"], review_rows)
    prisma["revisao_humana"].update({
        "planilha": "revisao_humana.csv", "linhas": len(review_rows), "duvida": len(duvida),
        "excluidos_borderline_ou_sem_resumo": len(border), "universo_amostra_excluidos_restantes": len(rest),
        "amostra_10pct_seed42": len(sample)})
    (d / "prisma.json").write_text(json.dumps(prisma, ensure_ascii=False, indent=2), encoding="utf-8")

    # full-text retrieval list
    libs = library_dois(inv)
    sought_ids = [i for i in sorted(rows) if rows[i]["decisao"] in ("INCLUIR", "DUVIDA")]
    queries = []
    for i in sought_ids:
        r = rec_by[i]
        queries += [_norm_doi(r["doi"]), r["pmid"]]
    pm = fetch_pmcids([q for q in queries if q], d / "_cache" / "idconv.json", offline)
    tc = []
    for i in sought_ids:
        r = rec_by[i]
        doi = _norm_doi(r["doi"])
        pmcid = (pm.get(doi, "") if doi else "") or (pm.get(r["pmid"], "") if r["pmid"] else "")
        inlib = bool(doi) and doi in libs
        src = "biblioteca" if inlib else ("PMC" if pmcid else "pendente_autor")
        tc.append({"id": i, "doi": doi, "pmid": r["pmid"], "pmcid": pmcid,
                   "ja_na_biblioteca": "sim" if inlib else "nao", "fonte_texto": src})
    write_csv(d / "texto_completo.csv", ["id", "doi", "pmid", "pmcid", "ja_na_biblioteca", "fonte_texto"], tc)

    summary = {"before": dict(cnt_before), "after": dict(after), "log_rows": len(log), "by_rule": dict(by_rule),
               "decision_changes_by_rule": dict(decision_changes), "dups": dups,
               "excl": dict(excl_codes), "contexto": contexto, "hits": hits, "unique": uniq,
               "review": {"rows": len(review_rows), "duvida": len(duvida), "border": len(border),
                          "sample": len(sample), "rest": len(rest)},
               "fulltext": dict(Counter(t["fonte_texto"] for t in tc)), "screened": screened, "sought": sought}
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
