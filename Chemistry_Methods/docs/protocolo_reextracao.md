# Protocolo de reextração dirigida (66 estudos de biofluido)

Objetivo: preencher, para os 66 estudos da base, 13 campos de prática relatada que a extração original não cobriu. Isto mede **prática relatada**, não desempenho comparado.

Ferramentas: `scripts/cm_fulltext.py` (texto integral sem corte em `fontes/texto_integral/<id>.txt`, git-ignorado; inventário de SI em `dados/si_inventario.csv`, sem baixar nada), `scripts/cm_reextraction.py` (modelo, validador, leitura). Folha: `dados/reextracao.csv`, formato longo `id;doi;campo;status;valor;local;nota` (uma linha por estudo x campo).

## Ordem de leitura
Methods -> tabelas -> SI (arquivos listados em `si_inventario.csv`; obtidos manualmente pelo autor) -> Results. Parar quando o campo estiver resolvido; só declarar NR depois de percorrer as quatro etapas.

## Status
- `valor`: o artigo ou o SI relata o dado. Exige `valor` e `local` (seção, tabela ou "SI p. n").
- `NR`: **ausente no artigo e no SI**. `valor` vazio.
- `FI` (fonte indisponível): artigo ou SI não obtido/ilegível. `valor` vazio. FI nunca é NR e não pontua na completude; é contado à parte.
- `NA`: o campo não se aplica ao estudo. Só permitido em: `fdr` e `min_peptideos` quando a ômica do estudo não inclui proteômica; `jejum` quando a matriz é somente LCR. `hemolise_ou_sangue_LCR` nunca é NA. NA exige `valor` vazio; qualquer outro NA é erro de validação.

## O que conta como "relatado"
Um número, categoria ou critério explícito no texto, tabela ou SI do próprio estudo. Referência a "protocolo previamente publicado" sem repetir o dado não conta (registrar em `nota`; o dado só vale se a citação for aberta e lida, e então `local` aponta o trabalho citado). Valores **não são inferidos** de outros estudos da mesma coorte, de práticas típicas da plataforma ou de colegas de grupo.

## Campos e unidades
| Campo | Definição | Unidade / forma |
|---|---|---|
| `tipo_qc` | Tipo de QC analítico: pooled QC, QC comercial, réplica, branco, ... | texto curto |
| `cv_qc_pct` | CV dos QC (mediana ou limite declarado) | número, % (ex. `15`) |
| `volume_uL` | Volume de amostra usado na preparação | número, µL |
| `lod_loq` | LOD/LOQ declarados (qualquer analito) | texto curto com unidade |
| `curva_calibracao` | Existência e tipo de curva (externa, matriz, padrão interno) | texto curto |
| `n_pontos_curva` | Número de níveis da curva | número inteiro |
| `tipo_padrao` | Padrões usados (isótopo-marcado, análogo, mix comercial, nenhum) | texto curto |
| `fdr` | FDR de identificação proteômica | fração (`0.01`, nunca `1%`) |
| `min_peptideos` | Mínimo de peptídeos para aceitar a proteína | número inteiro |
| `jejum` | Jejum do doador antes da coleta | texto curto (ex. `>=8 h`) |
| `hemolise_ou_sangue_LCR` | Critério de hemólise (plasma/soro) ou de contaminação por sangue (LCR) | texto curto |
| `tempo_ate_congelamento` | Tempo entre coleta e congelamento/ -80 °C | texto curto com unidade |
| `material_tubo` | Material/tipo do tubo de coleta e/ou armazenamento (anticoagulante, polipropileno, ...) | texto curto |

Campos numéricos (`cv_qc_pct`, `volume_uL`, `n_pontos_curva`, `min_peptideos`) aceitam apenas número em `valor`; qualificadores ("ca.", faixas) vão em `nota`.

## Registro obrigatório de `local`
Todo `valor` leva `local`: seção ("Methods, 2.3"), tabela ("Table 1") ou "SI p. n" / nome do arquivo SI. Sem `local`, o validador rejeita.

## Fluxo
1. `python Chemistry_Methods/scripts/cm_fulltext.py` (regenera textos e inventário de SI).
2. Preencher `dados/reextracao.csv`.
3. Validar com `cm_reextraction.validate(df, biofluid)`; sem erros antes de usar `load_wide`.
4. Estudos da biblioteca (PDF) têm uma linha em `si_inventario.csv` com href vazio e a legenda "SI a verificar manualmente". **SI não obtido ou não conferido => FI para todo campo não encontrado no texto principal, nunca NR.** NR só vale depois de artigo e SI lidos.
5. `fdr` em (0, 0.1]; `n_pontos_curva` e `min_peptideos` inteiros; linhas (id, campo) duplicadas são erro.
