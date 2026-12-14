# Critérios de triagem por título/resumo (PRISMA 2020)

Base: `docs/superpowers/specs/2026-11-06-escopo-revisao.md`. Este documento é o único guia dos agentes de triagem; não acrescente critérios próprios.

## Tarefa
Para cada registro dos lotes `busca/2026-11-06/triagem/lote_NN.md`, decida **INCLUIR**, **EXCLUIR** (com código) ou **DUVIDA** usando apenas título, resumo, tipos de publicação e flags. Preencha `lote_NN_decisoes.csv` (separador `;`, colunas `id;decisao;motivo;doenca;omica;matriz;plataforma;observacao`). Valores de `decisao`: `INCLUIR`, `EXCLUIR`, `DUVIDA`. `motivo`: código `E1`–`E5` (obrigatório em EXCLUIR; em DUVIDA, descreva a incerteza em `observacao`). Preencha `doenca`, `omica` (metabolomica/lipidomica/proteomica), `matriz` (plasma, LCR, cérebro post-mortem…) e `plataforma` (LC-MS, GC-MS, CE-MS, MALDI/MSI…) quando identificáveis, inclusive nas exclusões.

As flags do lote (`E4?`, `E1?`, `sem_resumo`) são apenas alertas automáticos: **verifique-as, não as obedeça cegamente**. `E1?` = MeSH contém Animals sem Humans; `E4?` = tipo de publicação sugere revisão/editorial/carta/erratum/conferência.

## INCLUIR (todos os itens)
1. **Estudo original** (não revisão, editorial, carta, protocolo, erratum).
2. **Humano**: biofluido (plasma, soro, LCR, urina, saliva…) ou tecido post-mortem/biópsia humano. Modelos animais ou celulares (inclusive neurônios derivados de iPSC humana) isolados = E1.
3. **Ômica por cromatografia e/ou espectrometria de massas**: metabolômica, lipidômica ou proteômica (LC-MS, GC-MS, CE-MS, MALDI/MSI, MS direta, MRM/PRM alvo-dirigido por MS).
4. **Doença-alvo** — pelo menos uma:
   - demência frontotemporal (bvFTD, FTD genética GRN/C9orf72/MAPT, FTLD);
   - afasia progressiva primária (nfvPPA, svPPA, lvPPA);
   - degeneração corticobasal / síndrome corticobasal (CBD/CBS);
   - paralisia supranuclear progressiva (PSP);
   - doença de Huntington (DH);
   - demência vascular / comprometimento cognitivo vascular (VaD/VCI);
   - demência relacionada ao álcool (ARD), Wernicke-Korsakoff;
   **ou** estudos de DA/CCL que **comparem** com pelo menos uma das doenças acima;
   **ou** estudos que **apliquem aprendizado de máquina a dados ômicos por MS** em demência (qualquer tipo, inclusive DA/CCL apenas).
5. **Ano 2015–2026.**

## EXCLUIR (códigos)
| Código | Motivo |
|---|---|
| E1 | Apenas modelo animal e/ou celular (inclui iPSC humana, organoides) |
| E2 | Sem MS/cromatografia: apenas imunoensaio (ELISA, Simoa, Olink, SomaScan, Luminex…), NMR-only, transcriptômica, genômica, imagem |
| E3 | Doença fora do escopo: PD, ALS, esclerose múltipla etc. sem alvo demência; DA/CCL apenas, sem comparador-alvo e sem foco em ML |
| E4 | Não original: revisão (sistemática ou narrativa), meta-análise, editorial, comentário, carta, erratum/correção, protocolo; trabalho de conferência apenas quando **sem texto completo** |
| E5 | Idioma que não seja inglês (título/resumo indicando outro idioma) |

**Convenção para revisões (ruling R13):** a especificação admite revisões só como contexto. Revisão **sobre o tema** (ômicas por MS/demências-alvo/ML) → `decisao=EXCLUIR`, `motivo=E4`, `observacao=contexto`. Revisão fora do tema → apenas `EXCLUIR`, `E4`.

Precedência quando vários códigos se aplicam: registre o **primeiro** na ordem E1, E4, E5, E2, E3 em `motivo` e os demais em `observacao`. Pré-prints originais (ex.: bioRxiv) são tratados como estudos originais; marque em `observacao`.

## DUVIDA
Use quando título/resumo **não bastam** para decidir (vai para texto completo). Exemplos: plataforma não mencionada (MS vs imunoensaio), doença-alvo possivelmente parte de coorte mista, comparador não explícito, ausência de resumo com título ambíguo. **Na dúvida entre INCLUIR e EXCLUIR por falta de informação, escolha DUVIDA**; não use DUVIDA para evitar julgar quando a informação está presente. Não exclua por E3 quando o resumo nomear uma doença-alvo como grupo de estudo, comparador ou coorte: use DUVIDA. Menção a doença-alvo apenas em introdução/contexto **não** gera DUVIDA.

**E6:** registro sem resumo cujo título não basta para decidir → `DUVIDA` (cite E6 em `observacao`); não é código de exclusão.

**Flag `E4?` falsa:** o tipo Meta-Analysis (ou similar) pode aparecer em resumo que descreve dados originais (ex.: R0354, que analisa cérebro de camundongo por MS e acrescenta meta-análise); leia o resumo antes de decidir.

## Exemplos trabalhados (registros reais de `abstracts.jsonl`; exemplos 1-6 e 7-9)
1. **INCLUIR — R0173** (2025, Alzheimers Dement): "Plasma lipidome dysregulation in frontotemporal dementia…". Plasma humano, lipidômica por LC-MS/MS, portadores GRN/C9orf72/MAPT. `doenca=FTD genética; omica=lipidomica; matriz=plasma; plataforma=LC-MS/MS`.
2. **INCLUIR — R0101** (2026, Ann Clin Transl Neurol): "Discovery and Targeted Proteomic Studies Reveal Striatal Markers Validated for Huntington's Disease". LCR humano, proteômica descoberta por MS + ensaio MS dirigido. `doenca=DH; omica=proteomica; matriz=LCR; plataforma=MS (descoberta+alvo)`.
3. **EXCLUIR E1 — R0135** (2025, Structure): estrutura do proteoma em cérebro de modelo de rato de DA (MeSH Animals e Humans simultâneos, portanto **sem** flag `E1?`; E1 apesar de não haver flag). Somente modelo de rato (TgF344-AD).
4. **EXCLUIR E2 — R0031** (2026, Brain Commun): "Plasma proteomics reveals molecular overlap between physical activity and dementia risk". Proteômica de plasma com SomaScan 7k (aptâmeros), sem MS.
5. **EXCLUIR E4 — R0626** (2019, Front Neurosci): "Proteomics Approaches for Biomarker and Drug Target Discovery in ALS and FTD". Revisão (flag `E4?`, tipo Review), apesar do tema ser alvo; revisão sobre o tema, logo `observacao=contexto` (ruling R13).
6. **DUVIDA — R0694** (2017, Metabolomics): "Targeted metabolomics reveals altered oxylipin profiles in plasma of mild cognitive impairment patients". Sem resumo (`sem_resumo`); metabolômica alvo-dirigida de plasma em CCL, mas plataforma (provavelmente LC-MS) e comparador (doença-alvo ou DA) não verificáveis → texto completo.

7. **EXCLUIR E3 — R0590** (2020, Ann Clin Transl Neurol): "High-resolution metabolomic profiling of Alzheimer's disease in plasma". LC-MS, plasma humano, AD/MCI vs controles; sem comparador-alvo e sem ML. `doenca=DA/CCL`.
8. **INCLUIR — R0561** (2020, Metabolites): "Targeted Metabolic Profiling of Urine Highlights a Potential Biomarker Panel for the Diagnosis of Alzheimer's…". Urina humana, NMR **e** MS, LASSO/SVM sobre os metabólitos em MCI/DA: ML aplicado a ômica por MS em demência, mesmo sem doença-alvo rara.
9. **EXCLUIR E3 — R0216** (2025, Metabolites): metabolômica/lipidômica por LC-MS de sangue total em parkinsonismo induzido por manganês. Sem demência-alvo nem ML ômico.

## Conduta
- Não busque informação fora do lote; não consulte texto completo.
- Um registro por linha no CSV de decisões, mesma ordem e ids do lote; não altere ids.
- `observacao`: ≤ 200 caracteres, sem `;` nem quebra de linha.
