"""Run the systematic search on PubMed (E-utilities) and Scopus (Elsevier API), merge and deduplicate.

Usage:
    set ELSEVIER_API_KEY=...   (same key used by the Scopus MCP; never commit it)
    python scripts/search_databases.py protocolo/estrategia_busca.json "Artigos Revisão Qualificação/inventario_artigos.csv" busca

Outputs in busca/<YYYY-MM-DD>/:
    strings.txt          exact strings sent to each database (report in the Methods / Supplementary)
    contagens.json       hits per query per database + dedup numbers (PRISMA "identification")
    registros.csv        merged records for screening (title/abstract), one row per unique DOI/PMID
"""
import os, sys, json, csv, time, datetime, pathlib, requests

UA = {'User-Agent': 'systematic-review-env/0.1 (academic script)'}
EU = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
SC = 'https://api.elsevier.com/content/search/scopus'
MAX_PER_QUERY = 2000


def term_pm(t):
    return f'{t}[tiab]' if '*' in t and ' ' not in t else f'"{t}"[tiab]'


def term_sc(t):
    return t if ('*' in t and ' ' not in t) else f'"{t}"'


def block(cfg, names, fmt, joiner):
    names = names if isinstance(names, list) else [names]
    terms = [fmt(t) for n in names for t in cfg['blocos'][n]]
    return '(' + joiner.join(terms) + ')'


def build(cfg, parts, db):
    if db == 'pubmed':
        q = ' AND '.join(block(cfg, p, term_pm, ' OR ') for p in parts)
        if cfg['filtros'].get('pubmed_excluir_somente_animais'):
            q += ' NOT (animals[mh] NOT humans[mh])'
        return q
    q = 'TITLE-ABS-KEY(' + ' AND '.join(block(cfg, p, term_sc, ' OR ') for p in parts) + ')'
    f = cfg['filtros']
    if f.get('scopus_doctypes'):
        q += ' AND (' + ' OR '.join(f'DOCTYPE({d})' for d in f['scopus_doctypes']) + ')'
    if f.get('scopus_idioma'):
        q += f" AND LANGUAGE({f['scopus_idioma']})"
    return q + f" AND PUBYEAR > {cfg['periodo']['de'] - 1} AND PUBYEAR < {cfg['periodo']['ate'] + 1}"


def pubmed(q, y0, y1):
    p = {'db': 'pubmed', 'term': q, 'retmode': 'json', 'retmax': MAX_PER_QUERY,
         'datetype': 'pdat', 'mindate': y0, 'maxdate': y1, 'usehistory': 'y'}
    r = requests.post(EU + 'esearch.fcgi', data=p, headers=UA, timeout=60).json()['esearchresult']
    total, ids = int(r['count']), r['idlist']
    recs = []
    for i in range(0, len(ids), 200):
        time.sleep(0.4)
        s = requests.post(EU + 'esummary.fcgi', data={'db': 'pubmed', 'id': ','.join(ids[i:i + 200]), 'retmode': 'json'},
                          headers=UA, timeout=60).json()['result']
        for pid in ids[i:i + 200]:
            d = s.get(pid, {})
            doi = next((a['value'] for a in d.get('articleids', []) if a.get('idtype') == 'doi'), '')
            recs.append({'pmid': pid, 'doi': doi.lower(), 'titulo': d.get('title', ''),
                         'primeiro_autor': (d.get('authors') or [{}])[0].get('name', ''),
                         'revista': d.get('source', ''), 'ano': (d.get('pubdate') or '')[:4],
                         'tipo': '; '.join(d.get('pubtype', []))})
    return total, recs


def scopus(q, key):
    h = {'X-ELS-APIKey': key, 'Accept': 'application/json'}
    recs, start, total = [], 0, None
    while True:
        r = requests.get(SC, params={'query': q, 'count': 25, 'start': start, 'sort': '-coverDate'},
                         headers=h, timeout=60)
        r.raise_for_status()
        j = r.json()['search-results']
        total = int(j.get('opensearch:totalResults', 0))
        for e in j.get('entry', []):
            if 'error' in e:
                break
            recs.append({'pmid': e.get('pubmed-id', ''), 'doi': (e.get('prism:doi') or '').lower(),
                         'titulo': e.get('dc:title', ''), 'primeiro_autor': e.get('dc:creator', ''),
                         'revista': e.get('prism:publicationName', ''), 'ano': (e.get('prism:coverDate') or '')[:4],
                         'tipo': e.get('subtypeDescription', '')})
        start += 25
        if start >= min(total, MAX_PER_QUERY) or start >= 5000:
            return total, recs
        time.sleep(0.2)


def main(cfg_path, inventory_csv, outdir):
    cfg = json.load(open(cfg_path, encoding='utf-8'))
    key = os.environ.get('ELSEVIER_API_KEY')
    y0, y1 = cfg['periodo']['de'], cfg['periodo']['ate']
    out = pathlib.Path(outdir) / datetime.date.today().isoformat()
    out.mkdir(parents=True, exist_ok=True)
    local = set()
    if inventory_csv and pathlib.Path(inventory_csv).exists():
        with open(inventory_csv, encoding='utf-8-sig') as fh:
            local = {r['doi'].lower() for r in csv.DictReader(fh, delimiter=';') if r['doi']}
    merged, counts, strings = {}, {}, []
    for qname, parts in cfg['consultas'].items():
        counts[qname] = {}
        for db in ('pubmed', 'scopus'):
            q = build(cfg, parts, db)
            strings.append(f'## {qname} | {db}\n{q}\n')
            if db == 'scopus' and not key:
                counts[qname][db] = 'ELSEVIER_API_KEY ausente'
                continue
            total, recs = pubmed(q, y0, y1) if db == 'pubmed' else scopus(q, key)
            counts[qname][db] = {'total': total, 'baixados': len(recs)}
            for r in recs:
                k = r['doi'] or (f"pmid:{r['pmid']}" if r['pmid'] else 't:' + r['titulo'].lower().strip())
                m = merged.setdefault(k, {**r, 'bases': set(), 'consultas': set()})
                m['bases'].add(db); m['consultas'].add(qname)
                for f in ('pmid', 'doi', 'titulo', 'revista', 'ano', 'tipo', 'primeiro_autor'):
                    m[f] = m[f] or r[f]
            print(qname, db, counts[qname][db])
    rows = []
    for m in merged.values():
        rows.append({'doi': m['doi'], 'doi_url': f"https://doi.org/{m['doi']}" if m['doi'] else '', 'pmid': m['pmid'],
                     'ano': m['ano'], 'primeiro_autor': m['primeiro_autor'], 'titulo': m['titulo'], 'revista': m['revista'],
                     'tipo': m['tipo'], 'bases': '+'.join(sorted(m['bases'])), 'consultas': '+'.join(sorted(m['consultas'])),
                     'ja_na_biblioteca': 'sim' if m['doi'] and m['doi'] in local else '',
                     'triagem_titulo_resumo': '', 'motivo_exclusao': '', 'texto_completo': '', 'incluido': ''})
    rows.sort(key=lambda r: (r['ano'], r['titulo']), reverse=True)
    counts['_deduplicacao'] = {'registros_unicos': len(rows),
                               'pubmed_e_scopus': sum(r['bases'] == 'pubmed+scopus' for r in rows),
                               'ja_na_biblioteca': sum(bool(r['ja_na_biblioteca']) for r in rows)}
    (out / 'strings.txt').write_text('\n'.join(strings), encoding='utf-8')
    (out / 'contagens.json').write_text(json.dumps(counts, indent=1, ensure_ascii=False), encoding='utf-8')
    with open(out / 'registros.csv', 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter=';')
        w.writeheader(); w.writerows(rows)
    print(json.dumps(counts['_deduplicacao']))


if __name__ == '__main__':
    main(*sys.argv[1:4])
