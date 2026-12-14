# Regras de pontuação (benchmark workflow × métrica)

Implementação: `Chemistry_Methods/scripts/cm_scoring.py`. O escore mede **prática relatada**, não desempenho. Pontos marcados com **★** são decisões do construtor, a aprovar no Gate 1.

## Convenções gerais
- Escore = inteiro, `NR` (ausente no artigo e no SI) ou `FI` (fonte indisponível). `FI` num campo de reextração propaga **só quando o resultado depende dele (R20)**: ex. M-TGT com MSI 1 → 3 mesmo com `curva_calibracao` FI; MSI 2 com curva FI → FI; `cv_qc_pct` FI só importa com pool + correção; `min_peptideos` FI só importa com FDR ≤ 0,01; FDR > 0,01 → 1. Caso contrário o campo FI → `FI` (nunca NR, nunca número). `NA` em campo de reextração = não se aplica; nunca conta como NR.
- Campos do `extracao.csv` que aceitam pares `camada:valor` (`qc`, `nivel_identificacao_MSI`, `validacao`, `padroes_internos`, `separacao`, `ionizacao`, `aquisicao`) são lidos pela camada do workflow (`cm_workflows.field_for_layer`).
- Valor fora do vocabulário → `UnknownValue` com id do estudo e campo; o script para. Nada vira 0 ou NR em silêncio.
- `score_all` falha (ValueError) se houver workflow `SEM_TIPO` ou estudo sem linha na reextração/biofluido. Mescla `n_features` do biofluido por `id`.
- Itens do estudo e da reextração nunca são imputados.

## cobertura (1–3)
| Item | Regra |
|---|---|
| Âncora | primeiro inteiro de `n_features` (separador de milhar `.`/`,` removido); tercis **dentro da camada** |
| Fonte | `extracao.csv: n_features` |
| Pontos | ≤ p33 → 1; ≤ p67 → 2; > p67 → 3 **★ (escala 1–3)** |
| NR | sem número no texto, ou texto que começa por `nao informado` (o número entre parênteses descreve features diferenciais ou um painel, não as medidas) |
| ★ Verificação | workflows com `etapa == verificacao` → `NR` (o `n_features` descreve a descoberta); os cortes dos tercis usam só os workflows da camada que têm número |
| Override por evidência | `dados/overrides_cobertura.csv` (wf_id, valor sustentado, local e citação), usado quando o primeiro número de `n_features` é ambíguo ou é uma contagem diferencial; registra o valor que a fonte sustenta (a contagem medida, que pode confirmar o primeiro número, ou NR quando a fonte não dá o total medido) |
| **Escopo (adendo 3, fail-closed)** | `n_features` é do estudo. Se o mesmo número cobriria ≥ 2 workflows não-verificação (camadas ou plataformas diferentes) ou se o texto separa contagens por etapa/camada (`descoberta:`, `MRM:`, `nao-alvo … alvo`, metabólitos e lipídios), cada workflow precisa de um override com a contagem da sua camada/etapa; sem contagem específica na fonte, o override é NR. Sem override, `score_all` falha (ValueError) |

## identificacao (0–3)
| Tipo de workflow | Âncora / fonte | Pontos |
|---|---|---|
| M-UNT, L-UNT, O-ORT | `nivel_identificacao_MSI` (camada) | MSI 1 → 3; 2 → 2; 3 ou 4 → 1; `nao informado` → NR |
| idem | multivalorado (`1,2,3`) | **★ vale o melhor (menor) nível presente** |
| idem | MSI `NA` | **★ `UnknownValue` (fail-closed)**; O-ORT segue a regra não-alvo |
| M-TGT, K-KIT, L-CLS | padrão autêntico declarado = `curva_calibracao` (reextração) com valor não negativo, **ou** MSI contém 1 | **★ 3 com padrão; 2 sem**; `curva_calibracao = FI` → FI só se MSI não contém 1 |
| P-TGT | `tipo_padrao` (reextração) | SIL → 3; **★ sem SIL → 2**; FI → FI |
| P-DDA, P-DIA | `fdr`, `min_peptideos` | fdr ≤ 0,01 e min_peptideos ≥ 2 → 2; FDR relatado fora disso (inclui min_peptideos NR) → 1; fdr NR → NR; máximo 2 em descoberta **★** |

Nota: "soma composicional de lipídios → 1" e "sem base para anotar → 0" não têm campo de origem no vocabulário atual; **0 não é emitido** por esta métrica. ★ Vocabulário MSI aceito: `1,2,3,4,NA,nao informado`.

## rigor_quant (0–3)
| Âncora | Fonte | Pontos |
|---|---|---|
| SIL + curva de calibração | `tipo_padrao` e `curva_calibracao` (reextração; SIL = SIL/isótopo/13C/15N/deutério/deuterado, `heavy`/pesado, prefixo de deutério `d3-`/`d5-`, ou `labelled`/`labeled` isolado, sem "un"; uma menção negada — no/not/without/non + termo isotópico, ex. "no stable-isotope-labeled", "nonisotopic" — nunca é SIL) | 3 |
| SIL sem curva (razão) | idem | 2 |
| padrão não isotópico | `tipo_padrao` com valor | 1 |
| `nenhum` / `nao`, ou nenhuma oração afirma padrão | `tipo_padrao` (orações separadas por `;`; não contam orações negadas — "no spiked-in standard reported", "sem padrão" — nem as que só descrevem canal de referência TMT/pool de referência ou peptídeos de tempo de retenção iRT/CiRT) | 0 |
| `tipo_padrao` NR → recorre a `padroes_internos` (camada) | `extracao.csv` | `sim (marcados isotopicamente)` → 2; `sim (outros)` → 1 **★**; `nao` → 0 **★**; `nao informado` → NR |
| FI | `tipo_padrao` (sempre) ou `curva_calibracao` (quando SIL) | FI |

★ "Curva presente" = `curva_calibracao` com valor que não começa por nao/nenhum/none (o protocolo permite texto livre: externa, matriz, padrão interno).

## precisao_qc (0–3)
| Âncora | Fonte | Pontos |
|---|---|---|
| pool + correção de lote/deriva + `cv_qc_pct` relatado | tipo de QC: `tipo_qc` (reextração) se tiver valor, senão `qc` do estudo **★**; correção: ver abaixo; CV: `cv_qc_pct` | 3 |
| pool sem correção ou sem CV | idem | 2 |
| só brancos/padrões/outro QC (ou correção sem pool **★**) | idem | 1 |
| `nenhum` explícito | idem | 0 |
| `nao informado`, ou `tipo_qc` que só diz que nenhum QC foi descrito ("no QC sample type described") | idem | NR |
| FI | `tipo_qc` ou `cv_qc_pct` | FI |

**Correção de lote/deriva (adendo 3).** Vale a **união** de (a) token de correção do `qc` do estudo, lido pela camada, e (b) termo ancorado no `tipo_qc` ou na `nota` do `tipo_qc` da reextração. O `tipo_qc` define o tipo de amostra de QC e quase nunca menciona a correção; por isso ele não descarta o token do estudo. Um override por evidência em `dados/overrides_correcao.csv` (wf_id, `sim`/`nao`, motivo, local, citação) decide sozinho, quando a fonte contradiz o token do estudo ou o token vale só para outra camada.

Tokens de correção do `qc` do estudo **★**: `correcao_lote`, `deriva`, `drift`, `QC-RLSC`, `LOESS`. `qc` do estudo só admite `pool, correcao_lote, brancos, nenhum, nao informado` e os tokens de correção; outro token → `UnknownValue` (checado sempre, também quando `tipo_qc` tem valor).

Termos ancorados no texto livre: `SERRF`, `LOESS`/`LOWESS`, `QC-RLSC`/`QC-RSC`, `ComBat` (inclui neuroCombat), "batch correction"/"batch-effect correction", "drift correction", "corrected for … drift(s)", "plate factor", e normalização *para* pool/QC/placa ("normalization to the pooled QC", "normalized to plate QC"). **Não contam** "batch" solto ("per batch", "start/end of batches") nem "deriva" (casava "derivatized"). Também não conta a correção negada (N2, 2026-12-09): a oração que nega a correção ("no batch correction was applied", "not corrected for instrument drift", "no drift correction described", "batch correction was not necessary", "sem correção") é apagada até o fim da oração (`.`, `;` ou `,`) antes da busca dos termos; uma correção afirmada em outra oração continua valendo. Nenhum valor atual de `tipo_qc` ou da nota tem correção negada, e nenhum escore mudou.

Negação: "sem/no/not/without pooled QC" não é pool. `tipo_qc` que começa por negação vale 1 se relata padrões ou brancos ("no QC sample type described; internal-standard recovery …"), NR se só diz que nada foi descrito/relatado, e 0 nos demais casos (`nenhum`, `none`). `tipo_qc` de texto livre sem pool/correção/negação (ex. material de referência comercial, réplica) vale 1.

## economia_amostra (0–3)
| Âncora | Fonte | Pontos |
|---|---|---|
| volume ≤ 20 µL → 3; ≤ 100 µL → 2; > 100 µL → 1 | `volume_uL` (aceita `mL` → ×1000) | — |
| desconto de 1 (mínimo 0) se < 2 itens pré-analíticos relatados **★** | itens aplicáveis: `hemolise_ou_sangue_LCR`, `tempo_ate_congelamento`, `material_tubo` (sempre) e `jejum` (só se `matriz` contém plasma/soro) | — |
| NR | `volume_uL` NR | NR |
| FI | `volume_uL` FI | FI |
| `volume_uL = NA` ou sem número | — | `UnknownValue` |

Item pré-analítico `NA` não conta como relatado. **R20:** com `r` itens relatados e `f` itens `FI` entre os aplicáveis: `r ≥ 2` → sem desconto; `r + f < 2` → desconto; `r < 2 ≤ r + f` → `FI` (o desconto dependeria de dado indisponível). FI em `jejum` não conta quando a matriz é só LCR (item não aplicável).

## transferibilidade (0–3)
| Âncora | Fonte | Pontos |
|---|---|---|
| `externa…` | `validacao` (camada) | 3 |
| `holdout…` | idem | 2 |
| `CV…` | idem | 1 |
| `nenhuma` ou `NA` | idem | 0 |
| `nao informado` | idem | NR |
| multivalorado | divisão por vírgulas de nível superior (vírgulas dentro de parênteses ficam no token) | **★ vale o nível mais alto presente** |
| qualquer token fora do vocabulário (ex. `meta-analise`, `nao informado (ML declarado)`) | — | **★ `UnknownValue`** |

## completude
Fração dos quatro campos `separacao, ionizacao, aquisicao, qc` (lidos pela camada) não relatados (**★ vazio após o recorte por camada conta como ausente**). **Adendo 3 (I2):** o campo QC usa a mesma fonte e precedência de `precisao_qc` (`cm_scoring.qc_type_status`): `tipo_qc` da reextração primeiro ("no QC … described" sem padrões = não relatado), `tipo_qc` NR/NA cai para o `qc` do estudo; QC `FI` sai do denominador (fração sobre os três campos restantes). Separação, ionização e aquisição continuam vindo do `extracao.csv` (planilha da revisão-mãe), não da releitura do artigo e do SI. `None` (R19) só quando **todas as 13 células** da reextração são FI. A Fig. 2 e a Tabela S11 leem a mesma função (`cm_scoring.completeness_flags`).

## Regra ★ adicional (alvo/kit/classe)
**★** Quando o campo decisivo de um workflow alvo (`tipo_padrao` em P-TGT; `curva_calibracao` e MSI em M-TGT/K-KIT/L-CLS) está NR, a identificação vale 2 ("padrão não declarado").
