# Dicionário de extração de dados

Base: `docs/superpowers/specs/2026-11-06-escopo-revisao.md`, `protocolo/criterios_triagem.md`, Task 5 (colunas vinculantes). Planilha final: `dados/extracao.csv`; lotes: `dados/extracao_lotes/lote_NN.csv`; modelo vazio: `dados/extracao_template.csv`.

## Convenções gerais
- CSV com `;` como **único** separador de colunas, UTF-8 (BOM aceito), uma linha por **estudo** (id `Rxxxx`). Dentro de um campo, **valores múltiplos são separados por `,`** (ex.: `AD,MCI`). Nunca use `;`, quebra de linha ou aspas duplas dentro de campos.
- Campos de texto livre: ≤ 300 caracteres, em português, frases curtas (termos técnicos e siglas em inglês são aceitos).
- Informação **não relatada** no texto: `nao informado`. Informação **não aplicável**: `NA`. Nunca inventar nem inferir além do texto fornecido; se só o resumo está disponível (`fonte_extracao=resumo`), marque como `nao informado` tudo que o resumo não traz.
- Se o n (ou outro dado numérico) não for encontrado no texto fornecido, escreva `nao informado`; **nunca inferir**.
- **Campos de texto livre** (`achados_principais`, `vias`, `limitacoes`, `interpretacao_biologica`, `preparo_amostra`, `comparadores`, `n_features`, `estatistica` e observações) **nunca são divididos por `,`**: a vírgula nesses campos é apenas pontuação. A vírgula é separador de valores somente nos campos de vocabulário controlado.
- **Vários tipos de ômica/plataforma no mesmo estudo**: em `separacao`, `ionizacao`, `analisador` e `aquisicao` use pares `omica:valor` separados por `,` (ex.: `lipidomica:RP, proteomica:nenhuma`); com uma única ômica, escreva só o valor.
- Vocabulário controlado em minúsculas/maiúsculas exatamente como abaixo (compatível com `registros.csv`).
- Fonte do texto: `busca/2026-11-06/fulltext/Rxxxx.txt` (cabeçalho com `fonte_texto`; ≤ ~4.500 palavras: Methods > Results > tabelas > Abstract > início da Discussion).

## Colunas de controle (acrescentadas)
| Coluna | Definição | Valores |
|---|---|---|
| `id` | Identificador do registro em `registros.csv` | `Rxxxx` |
| `elegivel_texto_completo` | Estudo atende aos critérios de inclusão após leitura do texto disponível | `SIM`, `NAO`, `PENDENTE` (só resumo disponível, R21a: relatório não recuperado; linha mantida com dados do resumo, fora da síntese até o autor fornecer o texto completo) |
| `motivo_exclusao_tc` | Obrigatório se `elegivel_texto_completo=NAO`; vazio se `SIM` | `E1`–`E5` (códigos de `protocolo/criterios_triagem.md`), `sem MS confirmado`, `dados nao separados por doenca`, `duplicata de coorte` |
| `fonte_extracao` | Origem do texto usado | `PMC`, `biblioteca`, `resumo` (igual a `fonte_texto` do cabeçalho do .txt) |

Significado dos motivos: E1 apenas animal/celular; E2 sem MS/cromatografia (imunoensaio, Olink, SomaScan, NMR-only, transcriptômica); E3 doença fora do escopo (inclui DA/CCL apenas, sem comparador-alvo e sem ML ômico); E4 não original; E5 idioma não inglês; `sem MS confirmado` = o texto disponível não permite confirmar que MS foi usada; `dados nao separados por doenca` = coorte mista cujos resultados da doença-alvo não são reportados separadamente; `duplicata de coorte` = mesma coorte/amostra já extraída em outro registro (indicar o id em `limitacoes`). Para estudos NAO, preencha apenas `id`, as três colunas de controle, `doi`, `pmid`, `ano`, `primeiro_autor` e deixe o resto vazio.

## Colunas de extração (ordem do template)
| Coluna | Definição | Valores permitidos |
|---|---|---|
| `doi` | DOI do estudo (de `registros.csv`) | texto, sem `https://doi.org/` |
| `pmid` | PMID | número ou vazio |
| `ano` | Ano de publicação | AAAA |
| `primeiro_autor` | Sobrenome + inicial | ex.: `Murley A.` |
| `doenca` | Doenças/grupos clínicos estudados (casos e comparadores clínicos) | multi: `AD`, `MCI`, `FTD` (inclui bvFTD, FTLD, FTD genética), `PPA` (nfv/sv/lvPPA), `CBD/CBS`, `PSP`, `HD`, `VaD` (VaD/VCI), `ARD` (alcoólica, Wernicke-Korsakoff), `outra` |
| `comparadores` | Grupos de comparação e como definidos | texto livre curto (ex.: `controles cognitivamente normais; AD`) |
| `n_casos` | N de casos **da coorte de descoberta**: **todos** os grupos de doença (alvo e AD/MCI) como `chave=N`, usando as chaves de `doenca` | ex.: `FTD=40,AD=35`; com várias matrizes e n diferente por matriz: `LCR:FTD=20,plasma:FTD=35`; `nao informado` se ausente |
| `n_controles` | N de controles saudáveis/não demenciados da coorte de descoberta (coortes de validação vão em `validacao`) | inteiro, ou `chave=N` se houver subgrupos; `nao informado` se ausente |
| `pais_coorte` | País(es) de recrutamento da coorte | nomes em português, multi por `,` |
| `matriz` | Material analisado | multi: `plasma`, `soro`, `LCR`, `tecido cerebral`, `urina`, `saliva`, `sangue total`, `outra`, `nao informado` |
| `omica` | Ômica por MS | multi: `proteomica`, `metabolomica`, `lipidomica`, `nao informado` |
| `abordagem` | Estratégia analítica | `alvo`, `nao-alvo`, `semi` (híbrida: ex. não-alvo + validação alvo) |
| `preparo_amostra` | Preparo resumido | texto livre (ex.: `precipitacao com MeOH`, `digestao triptica + TMT`, `derivatizacao MSTFA`) |
| `separacao` | Separação antes do MS | multi: `RP`, `HILIC`, `GC`, `CE`, `nenhuma` (infusão direta/MALDI/MSI), `outra`, `nao informado` |
| `ionizacao` | Fonte de ionização | multi: `ESI+`, `ESI-`, `APCI`, `EI`, `MALDI`, `outra`, `nao informado` |
| `analisador` | Analisador de massa | multi: `QqQ`, `QTOF`, `Orbitrap`, `TIMS`, `MALDI-TOF`, `outro`, `nao informado` |
| `aquisicao` | Modo de aquisição | multi: `DDA`, `DIA`, `MRM`, `PRM`, `full-scan`, `nao informado` |
| `padroes_internos` | Uso de padrões internos | `sim (marcados isotopicamente)`, `sim (outros)`, `nao`, `nao informado` |
| `qc` | Controle de qualidade analítico | multi: `pool`, `brancos`, `correcao_lote`, `nenhum`, `nao informado` |
| `nivel_identificacao_MSI` | Nível de confiança de identificação (Sumner et al. 2007, MSI; DOI 10.1007/s11306-007-0082-2): 1 = identificado (≥2 propriedades ortogonais vs. padrão autêntico, mesmo laboratório/método); 2 = putativamente anotado (similaridade com biblioteca espectral, sem padrão); 3 = classe putativamente caracterizada; 4 = desconhecido (feature não identificada). Para proteômica por busca em banco com FDR, registre `NA` | multi: `1`, `2`, `3`, `4`, `NA`, `nao informado` (maior nível reportado primeiro; ex.: `1,2`) |
| `n_features` | Nº de features/analitos/proteínas medidos (e entre parênteses, se reportado, nº diferencial) | texto curto (ex.: `1200 (45 dif.)`) |
| `achados_principais` | Principais achados da(s) doença(s)-alvo | texto livre curto; incluir direção (↑/↓ → escrever `aumento`/`reducao`) |
| `vias` | Vias/classes biológicas enriquecidas | texto livre, multi por `,` |
| `estatistica` | Métodos estatísticos univariados/multivariados, **inclusive PLS-DA/OPLS-DA/PCA (quimiometria)** | texto livre (ex.: `t-test FDR, PLS-DA, ANOVA`) |
| `modelo_ML` | Modelo de aprendizado de máquina (ver definição abaixo) | multi: `LASSO`, `elastic net`, `RF`, `SVM`, `XGBoost/GB`, `NN/DL`, `outro supervisionado (especificar entre parênteses)`, `nenhum` |
| `validacao` | Validação do modelo/biomarcador; coortes de validação entram aqui com seu n | multi: `CV` (validação cruzada/bootstrap; ex.: `CV 10-fold`), `holdout` (partição interna; ex.: `holdout (n=60)`), `externa` (coorte independente; ex.: `externa (n=120)`), `nenhuma`, `NA` (sem modelo) |
| `desempenho` | Desempenho: **no máximo 3 entradas**, do nível de validação mais alto para o mais baixo (externa > holdout > CV > descoberta); formato `AUC=0.91 [FTD vs CTL; externa]`; acrescentar Se/Sp quando reportadas (`Se=0.85 Sp=0.80`); entradas separadas por `,` | ex.: `AUC=0.91 [FTD vs CTL; externa], AUC=0.84 [FTD vs AD; CV]`; `NA` se sem modelo |
| `interpretacao_biologica` | Interpretação biológica dos autores | texto livre curto |
| `limitacoes` | Limitações declaradas ou evidentes (amostra pequena, sem validação externa, coorte mista…) | texto livre curto |
| `QUADOMICS_itens` | **17 valores** na ordem fixa `1, 2, 3, 4.1, 4.2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16`, separados por `,`; cada valor `sim`, `nao`, `incerto` ou `NA` | ex.: `nao,NA,sim,sim,nao,...` (17 valores) |
| `QUADOMICS_aplicaveis` | Nº de itens cujo valor **não** é `NA` (0–17) | inteiro |
| `QUADOMICS_score` | Qualidade global no resumo de Parker et al.: **100 × (nº de `sim`) / `QUADOMICS_aplicaveis`**, arredondado para inteiro (itens `nao` e `incerto` contam como aplicáveis e não pontuam) | inteiro 0–100 (%) |

## Definição de ML (rulings R15/H4)
Conta como **modelo_ML** apenas aprendizado supervisionado ajustado para classificar/predizer/selecionar variáveis: LASSO, elastic net (regressão penalizada), random forest (`RF`), SVM, gradient boosting/XGBoost (`XGBoost/GB`), redes neurais/deep learning (`NN/DL`) e outros supervisionados (k-NN, árvores, naive Bayes, regressão logística regularizada…; especifique). **PLS-DA, OPLS-DA, PCA, HCA e regressão logística simples sem regularização NÃO são ML**: são quimiometria/estatística clássica e vão em `estatistica` (e `modelo_ML=nenhum`). Mapas de correlação, enriquecimento e testes univariados também vão em `estatistica`. `validacao` descreve a validação do modelo ML (ou, na falta, do biomarcador).

## QUADOMICS
Ferramenta de qualidade para estudos de acurácia diagnóstica baseados em ômicas: Lumbreras B, Porta M, Márquez S, Pollán M, Parker LA, Hernández-Aguado I. *QUADOMICS: an adaptation of the QUADAS for the evaluation of the methodological quality of studies on the diagnostic accuracy of '-omics'-based technologies.* Clin Biochem 2008;41(16-17):1316-25. **DOI: 10.1016/j.clinbiochem.2008.06.018** (PMID 18652812; verificado via PubMed; o periódico é *Clinical Biochemistry*). A operacionalização abaixo segue **exatamente Parker LA et al. 2010, PLoS One 5(7):e11419, DOI 10.1371/journal.pone.0011419 (PMC2896422)** (ruling R18); a redação dos itens vem da Tabela 1 desse artigo e as regras de pontuação, dos seus Resultados e Discussão (lidos via PubMed/PMC).

**Posições e pontuação.** São 17 posições (os itens 4.1 e 4.2 são pontuados **separadamente**). Cada posição recebe `sim`, `nao`, `incerto` ou `NA`. O resumo de qualidade é o de Parker: percentual de critérios **aplicados** com resposta positiva, `QUADOMICS_score = 100 × sim / QUADOMICS_aplicaveis` (inteiro). Parker não propõe ponto de corte; o score é descritivo, não um limiar de aceitação. Com `fonte_extracao=resumo`, itens não verificáveis = `incerto`.

**Regras de aplicabilidade (uma regra por item, sem alternativas).**
- Itens 2 e 14 = `NA`, **a menos que** o estudo seja de **fase IV** (série prospectiva/consecutiva de indivíduos que reflete o cenário clínico de uso). Estudos caso-controle de descoberta (fases I–III) recebem `NA` nesses itens.
- Itens 9 e 13: `NA` quando não há padrão de referência independente do teste-índice, isto é, o teste-índice foi realizado após o diagnóstico e o diagnóstico (que também definiu a seleção) é o próprio padrão. Parker aplicou esses itens considerando como e quando o diagnóstico inicial foi feito.

| # | Item (Parker 2010, Tabela 1) | Como pontuar |
|---|---|---|
| 1 | Os critérios de seleção foram claramente descritos? | **Critério de Parker:** `sim` somente se houver diagrama de fluxo descrevendo o recrutamento/seleção dos participantes (nenhum dos 45 estudos de Parker pontuou `sim` por ausência de fluxograma); sem fluxograma = `nao` |
| 2 | O espectro de pacientes foi representativo daqueles que receberão o teste na prática? | `NA` exceto fase IV (ver acima); em fase IV, `sim` se a população reflete o uso clínico, `nao` se selecionada (ex.: apenas pacientes cirúrgicos) |
| 3 | O tipo de amostra foi totalmente descrito? | `sim` se matriz/tipo de amostra (tubo, anticoagulante, região de tecido) está descrito |
| 4.1 | Procedimentos e momento da coleta em relação a fatores clínicos: **fatores clínicos e fisiopatológicos** | `sim` se há **alguma informação clínica adicional além de sexo e idade** (ex.: estágio/gravidade, MMSE/CDR, comorbidades, medicação); só sexo e idade em tabela descritiva = `nao` |
| 4.2 | Procedimentos e momento da coleta: **procedimentos diagnósticos e de tratamento** | `sim` se descreve procedimentos diagnósticos/terapêuticos a que o paciente foi submetido antes da coleta (ex.: tratamento em uso, jejum) |
| 5 | Manuseio e procedimentos pré-analíticos relatados em detalhe suficiente e semelhantes para toda a amostra (e, se houve diferenças, seu efeito avaliado)? | `sim` se armazenamento, tempo até processamento, congelamento/descongelamento descritos e uniformes |
| 6 | O intervalo entre o padrão de referência e o teste-índice é curto o bastante para que a condição-alvo não tenha mudado? | `sim` se o diagnóstico foi confirmado na coleta **e** o estágio ou o tempo desde o diagnóstico é informado; `incerto` se o tempo desde o diagnóstico não é mencionado; `nao` se informado mas longo demais |
| 7 | O padrão de referência provavelmente classifica corretamente a condição-alvo? | `sim` para critérios consensuais estabelecidos (ex.: Rascovsky, Armstrong, Höglinger, NINDS-AIREN, genética, neuropatologia); `nao` se diagnóstico clínico vago; `incerto` se não dito |
| 8 | Toda a amostra, ou uma seleção aleatória, recebeu verificação por padrão de referência? | `sim` se todos os participantes foram classificados pelo critério diagnóstico |
| 9 | Os pacientes receberam o mesmo padrão de referência independentemente do resultado do teste-índice? | `NA` sem padrão independente (ver acima); caso contrário `sim`/`nao` |
| 10 | A execução do teste-índice foi descrita em detalhe suficiente para replicação? | `sim` se preparo, separação, instrumento, aquisição e processamento estão descritos |
| 11 | A execução do padrão de referência foi descrita em detalhe suficiente para replicação? | `sim` se os critérios diagnósticos que originaram a seleção estão descritos em detalhe (inclusive como se afastou a doença nos controles) |
| 12 | Os resultados do teste-índice foram interpretados sem conhecimento dos resultados do padrão de referência? | `sim` se análise cega ao diagnóstico (analistas/lotes cegos) é declarada; `nao` se não mencionada |
| 13 | Os resultados do padrão de referência foram interpretados sem conhecimento dos do teste-índice? | `NA` sem padrão independente (ver acima); caso contrário `sim`/`nao` |
| 14 | Os mesmos dados clínicos estavam disponíveis na interpretação como estariam na prática? | `NA` exceto fase IV (ver acima) |
| 15 | Resultados não interpretáveis/intermediários foram relatados? | `sim` se todos os participantes que entraram contribuem para os resultados e perdas/exclusões são relatadas; `incerto` quando não é possível saber se todos contribuíram (ex.: desempenho sem n por padrão) |
| 16 | É provável que o sobreajuste (overfitting) tenha sido evitado? | **`sim` somente com conjunto de validação independente** (coorte/amostras independentes); validação cruzada isolada = `nao`; `incerto` se não está claro se a validação usou as mesmas amostras do modelo. Não exigir correção de múltiplos testes |


## Níveis de identificação MSI
Sumner LW et al. *Proposed minimum reporting standards for chemical analysis (CAWG, Metabolomics Standards Initiative).* Metabolomics 2007;3(3):211-221. **DOI: 10.1007/s11306-007-0082-2** (PMID 24039616, PMC3772505; verificado via PubMed). Níveis 1–4 conforme a coluna `nivel_identificacao_MSI`.

## Vocabulários controlados (resumo)
- `doenca`: AD, MCI, FTD, PPA, CBD/CBS, PSP, HD, VaD, ARD, outra.
- `matriz`: plasma, soro, LCR, tecido cerebral, urina, saliva, sangue total, outra, nao informado.
- `omica`: proteomica, metabolomica, lipidomica, nao informado.
- `abordagem`: alvo, nao-alvo, semi.
- `separacao`: RP, HILIC, GC, CE, nenhuma, outra, nao informado.
- `analisador`: QqQ, QTOF, Orbitrap, TIMS, MALDI-TOF, outro, nao informado.
- `aquisicao`: DDA, DIA, MRM, PRM, full-scan, nao informado.
- `validacao`: CV, holdout, externa, nenhuma, NA.
- `elegivel_texto_completo`: SIM, NAO. `fonte_extracao`: PMC, biblioteca, resumo.

## Acréscimos da rodada de correção 5C (rulings R21-R26)
- **`papel_doenca`** (nova coluna, logo após `doenca`; R25): uma entrada por grupo de `doenca`, no formato `FTD:principal,AD:comparador`; `principal` = doença-foco do estudo, `comparador` = grupo usado só como comparação. Subtipo de VaD entre parênteses: `VaD(SVD):principal`, `VaD(PSCI):principal`, `VaD(CSVD-CI):principal`, `VaD(mista):principal`. Padrão: com doença-alvo na linha, grupos-alvo = principal e AD/MCI/outra = comparador; linhas só AD/MCI: AD/MCI = principal, outra = comparador; exceções por estudo na tabela `PAPEL_OVERRIDES` de `scripts/merge_extraction.py`.
- **`doenca` lista só grupos com dados de MS(/cromatografia) no próprio estudo** (R24); grupos avaliados apenas por imunoensaio/imunoblot/ELISA vão para `validacao`/`limitacoes`.
- **Chaves de `n_casos`** (R23/R24): `AD, MCI, FTD, PPA, CBD/CBS, PSP, HD, VaD, ARD, outra` e, para **portadores pré-sintomáticos/pré-manifestos** de mutação, `FTD-pre=N` e `HD-pre=N` (nunca somados a `FTD`/`HD`). Prefixo de matriz/coorte opcional (`LCR:FTD=20`); valores começam com dígito ou `nao informado`; contagens de eventos (ex.: progressão) não são chaves.
- **`ionizacao`, `analisador`, `aquisicao`**: `NA` quando a detecção não usa espectrômetro de massa (ex.: cromatografia líquida com detector eletroquímico, R0772).
- **`modelo_ML`**: `nao supervisionado: <método>` (clustering, BIONIC, MONET, SNF) não é ML (R21d); `nao informado (ML declarado)` quando o texto declara ML sem especificar o algoritmo (R26; fora das contagens por modelo). GLM/regressão logística simples não são ML.
- **`validacao`** (R26/R27): registra a validação do **modelo** de ML **ou** a replicação do **biomarcador** (CV, holdout, coorte externa/independente, inclusive ELISA/PRM em outra coorte). `NA` somente quando não há nem modelo nem replicação; `nenhuma` quando existe modelo sem validação. Os resumos reportam separadamente a validação de modelos (linhas com modelo supervisionado) e a replicação de biomarcadores (linhas sem modelo). Inclusão de estudos só AD/MCI pela cláusula de ML exige validação do modelo (CV/holdout/externa); sem validação = NAO E3.
- **`pais_coorte`** (R28): nomes em português, normalizados (`Estados Unidos`, `Países Baixos`).
- **Grupos só em coorte de validação** (R28): ficam em `doenca` apenas se essa validação usou MS (per texto); caso contrário saem de `doenca` e são citados em `comparadores`. Demência semântica = `PPA(svPPA)` (uma vez, não FTD).
- **Correções**: `dados/extracao_correcoes.csv` (id;campo;valor;regra;evidencia) é aplicado de forma determinística por `scripts/merge_extraction.py` e registrado em `dados/extracao_harmonizacao_log.csv`; nunca editar `dados/extracao.csv` à mão.

## Acréscimos da onda de dados DW (rulings R33, R36, R40)
- **`coorte_compartilhada`** (nova coluna, logo após `papel_doenca`): rótulo da coorte de participantes compartilhada por mais de um estudo; vazio quando a coorte é única do estudo. Rótulos atuais: `urina-CJFH-2022` (R0340, R0384, R0136; China-Japan Friendship Hospital, 57 AD/43 MCI/62 CN) e `ADNI` (R0042, R0285; análises primárias em ADNI). R0685 usa ADNI só como replicação sanguínea de um estudo cerebral e **não** recebe o rótulo (nota em `resumo_evidencias.md`). Definida em `SHARED_COHORTS` de `scripts/merge_extraction.py`; `resumo_evidencias.md` informa estudos **e** coortes únicas, e o `n soma` conta cada coorte uma vez.
- **Braço "outros métodos" (R36)**: estudos primários da biblioteca (`Artigos Revisão Qualificação/01_Pesquisa_Clinica`) cujo DOI não consta em `registros.csv`, triados com o mesmo livro de regras (ano 2015–2026). Log de decisões: `busca/2026-11-06/outros_metodos.csv` (`doi;titulo;ano;decisao;motivo`; `motivo` = `CÓDIGO: explicação`). Elegíveis extraídos em `dados/extracao_lotes/lote_13_outros_metodos.csv` (ids `O001…`, `fonte_extracao=biblioteca`, mesmas colunas e regras dos lotes 01–12). `prisma.json` ganha os blocos `outros_metodos` e `total_estudos_incluidos`.
- **Correções R33** (`dados/extracao_correcoes.csv`, regra `R33`): cada linha traz citação do texto completo; quando o texto contradiz a correção esperada, registra-se o que o texto diz (ex.: R0142 matriz plasma+soro, R0100 duas coortes de replicação, R0173 CBS aparece na Tabela 1).
- **Codificação**: `merge_extraction.py` normaliza Unicode (NFC) e repara mojibake em todos os campos (`fix_text`); `pais_coorte` usa `norm_country` (ex.: `Países Baixos`).
