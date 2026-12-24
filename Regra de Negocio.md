# Especificação de Regras de Negócio: Sistema de Gestão Energética, Dieta e Previsão Corporal (Windows Desktop)

## 1. Visão Geral do Produto

* **Objetivo:** Fornecer um aplicativo desktop para Windows capaz de calcular o Gasto Energético Diário Total (GET), registrar o consumo calórico via dieta, estimar a idade metabólica, projetar metas de peso com validação de saúde e atuar como um dashboard analítico que identifica gargalos e oportunidades de melhoria na rotina do usuário.
* **Plataforma:** Aplicativo desktop para **Windows (10/11)** desenvolvido em **Python + Flet** com banco de dados **PostgreSQL**.

## 2. Dados de Entrada (Inputs do Sistema)

### 2.1. Avaliação Física e Perfil
* **Carregamento e Atualização de Usuário:** Sempre que um usuário já cadastrado for selecionado, o sistema **preenche automaticamente todas as caixas de entrada** com os dados salvos desse usuário (perfil, composição corporal, nível de atividade e meta). Caso o usuário altere qualquer campo, ele pode **atualizar** os dados salvos diretamente.
* **Dados Básicos e Restrições Clínicas:** Sexo biológico, Idade cronológica (anos — **mínimo de 18 anos**; menores exigem acompanhamento especializado), Altura ($\text{cm}$), Peso atual ($\text{kg}$) e **indicador de gestação ou lactação** (que bloqueia/contraindica metas automáticas de déficit calórico).
* **Composição Corporal (Opcional):** Percentual de gordura ($\%\text{GC}$) ou Massa Livre de Gordura ($\text{MLG}$ em $\text{kg}$), acompanhado do **método de medição** (DEXA, dobras cutâneas, bioimpedância ou outro).
* **Rotina Diária (NEAT):** Média de **passos diários** (preferencial, cuidando para não duplicar caminhadas já registradas no módulo de cardio) ou nível de atividade fora do treino (Sedentário/Escritório, Levemente Ativo, Moderadamente Ativo, Muito Ativo).
* **Histórico de Pesagens:** Registro contínuo de peso ao longo do tempo para cálculo da **média móvel** (filtrando variações hídricas) e calibração empírica do GET (RN13).

### 2.2. Registro de Treinos
* **Musculação:** Informa o **dia da semana** em que foi feito (Segunda-feira a Domingo), o **grupo muscular treinado** (ex.: Inferiores/Pernas, Corpo Inteiro/Full Body, Superiores, Costas/Bíceps, Peito/Tríceps, Ombros/Braços, Abdômen/Core), a **duração (minutos)** e a **intensidade numérica ($I$) de $1$ a $10$** (escala RPE/PSE, onde $1$ é esforço mínimo e $10$ é esforço máximo até a falha). Para musculação, é salvo apenas **um registro por dia da semana** (um novo registro no mesmo dia substitui/atualiza o anterior).
* **Cardio:** Dia da semana, modalidade (Caminhada, Caminhada Inclinada, Corrida, Bicicleta, Escada, Elíptico, Natação), **duração (minutos)** e **intensidade numérica ($I$) de $1$ a $10$**, **dados objetivos** (velocidade, inclinação ou potência em watts, quando disponíveis, pelas equações do ACSM) **ou calorias diretas ($\text{kcal}$)** (ex.: valor informado pelo painel da esteira ou relógio). Diferente da musculação, **é permitido registrar mais de um cardio por dia da semana** (múltiplas sessões no mesmo dia são acumuladas no gasto semanal).

### 2.3. Registro de Dieta (Consumo Alimentar)
* **Refeições Diárias:** Data, tipo de refeição (Café da manhã, Almoço, Lanche, Jantar, Ceia), descrição do alimento/prato, quantidade/porção e calorias ($\text{kcal}$).
* **Macronutrientes (Opcional):** Proteínas ($\text{g}$), Carboidratos ($\text{g}$) e Gorduras ($\text{g}$). Caso o usuário informe apenas os macros, o sistema calcula as calorias automaticamente.

### 2.4. Planejamento de Meta
* Peso alvo ($\text{kg}$) — validado para impedir metas abaixo do peso saudável ($\text{IMC}_{\text{alvo}} < 18,5\text{ kg/m}^2$).
* Data alvo ($\text{DD/MM/AAAA}$) — deve ser estritamente futura ($\text{Data Alvo} > \text{Data Atual}$, ou seja, $D > 0$).

## 3. Regras de Negócio: Motor de Cálculo Energético

### RN01 — Cálculo da Taxa Metabólica Basal (TMB)
O sistema verifica se o usuário inseriu dados de composição corporal confiáveis:

1. **Se houver $\%\text{GC}$ ou $\text{MLG}$ por método confiável (ex.: DEXA ou dobras cutâneas — Fórmula de Katch-McArdle):**
   * Caso informe apenas $\%\text{GC}$:

$$
\text{MLG} = \text{Peso} \times \left(1 - \frac{\%\text{GC}}{100}\right)
$$

   * Calcular TMB:

$$
\text{TMB} = 370 + (21,6 \times \text{MLG})
$$

2. **Se NÃO houver composição corporal ou se o método tiver baixa confiabilidade (ex.: bioimpedância simples) (Fallback — Fórmula de Mifflin-St Jeor):**
   * **Masculino:** $\text{TMB} = (10 \times \text{Peso}) + (6,25 \times \text{Altura}) - (5 \times \text{Idade}) + 5$
   * **Feminino:** $\text{TMB} = (10 \times \text{Peso}) + (6,25 \times \text{Altura}) - (5 \times \text{Idade}) - 161$

### RN02 — Cálculo do Gasto Líquido na Musculação ($G_{\text{musc}}$) por Grupo Treinado e Intensidade $1$ a $10$
A musculação usa o gasto **líquido** acima do repouso (subtraindo $1\text{ MET}$, pois o basal já é somado na $\text{TMB}$). Os valores de MET seguem o **Compêndio de Atividades Físicas 2024** ($3,5$ para treino resistido moderado de 8–15 repetições, $5,0$ para compostos pesados como agachamento/terra e $6,0$ para esforço vigoroso):

$$
\text{MET}_{\text{musc}} = \text{MET}_{\text{min}} + \left(\frac{I - 1}{9}\right) \times (\text{MET}_{\text{max}} - \text{MET}_{\text{min}})
$$

$$
G_{\text{musc}} = \frac{(\text{MET}_{\text{musc}} - 1) \times 3,5 \times \text{Peso}}{200} \times \text{Tempo em minutos}
$$

| Grupo Treinado | $\text{MET}_{\text{min}}$ ($I = 1$) | $\text{MET}_{\text{max}}$ ($I = 10$) |
| :--- | :---: | :---: |
| **Inferiores / Pernas (compostos pesados)** | $3,5$ | $6,0$ |
| **Corpo Inteiro (Full Body)** | $3,5$ | $6,0$ |
| **Superiores / Costas / Peito** | $3,0$ | $5,5$ |
| **Ombros / Braços / Abdômen** | $2,8$ | $5,0$ |

### RN03 — Cálculo do Gasto Líquido no Cardio ($G_{\text{cardio}}$)
Cada modalidade possui um $\mathrm{MET}_{\mathrm{min}}$ (intensidade $1$) e um $\mathrm{MET}_{\mathrm{max}}$ (intensidade $10$). O sistema aceita três formas de entrada, em ordem de prioridade:
1. **Calorias Diretas ($\text{kcal}$):** Caso o usuário informe as calorias diretamente (ex.: painel da esteira ou relógio), o sistema registra o valor informado como gasto da sessão.
2. **Dados Objetivos (ACSM):** Quando velocidade, inclinação ou watts forem informados, utiliza-se a equação do ACSM descontando $1\text{ MET}$ de repouso.
3. **Intensidade $I \in [1, 10]$:** Interpolação linear entre $\text{MET}_{\text{min}}$ e $\text{MET}_{\text{max}}$, descontando $1\text{ MET}$ referente ao repouso já contabilizado na $\text{TMB}$:

$$
\text{MET}_{\text{cardio}} = \text{MET}_{\text{min}} + \left(\frac{I - 1}{9}\right) \times (\text{MET}_{\text{max}} - \text{MET}_{\text{min}})
$$

$$
G_{\text{cardio}} = \frac{(\text{MET}_{\text{cardio}} - 1) \times 3,5 \times \text{Peso}}{200} \times \text{Tempo em minutos}
$$

| Modalidade | $\text{MET}_{\text{min}}$ ($I = 1$) | $\text{MET}_{\text{max}}$ ($I = 10$) |
| :--- | :---: | :---: |
| **Caminhada** | $2,5$ | $5,5$ |
| **Caminhada Inclinada** | $5,0$ | $8,5$ |
| **Bicicleta Ergométrica** | $4,0$ | $10,0$ |
| **Elíptico (Transport)** | $3,5$ | $8,0$ |
| **Simulador de Escada** | $6,0$ | $10,5$ |
| **Corrida** | $6,0$ | $12,5$ |
| **Natação** | $4,5$ | $10,0$ |

### RN04 — Gasto Energético Diário Total (GET)
O sistema utiliza o **Método Somatório**:

1. **NEAT (Atividades não-exercício):**
   * Sedentário: $0,20 \times \text{TMB}$
   * Levemente ativo: $0,30 \times \text{TMB}$
   * Moderadamente ativo: $0,40 \times \text{TMB}$
   * Muito ativo: $0,50 \times \text{TMB}$
2. **Média Diária de Treinos:**

$$
G_{\mathrm{treino-dia}} = \frac{\sum (G_{\text{musc}} + G_{\text{cardio}})\text{ na semana}}{7}
$$

3. **ETA (Efeito Térmico dos Alimentos):** $10\%$ sobre a soma anterior.
4. **Fórmula Final do GET:**

$$
\text{GET} = (\text{TMB} + \text{NEAT} + G_{\mathrm{treino-dia}}) \times 1,10
$$

   * **Exibição na Interface:** Como o cálculo teórico possui margem de variação individual, o $\text{GET}$ é exibido na interface como uma **estimativa ou faixa** (ex.: $\pm 5\%$ a $10\%$), e não como número exato absoluto.

### RN05 — Estimativa de Idade Metabólica *(Opcional / Apenas Curiosidade)*
* Comparar a $\text{TMB}$ calculada do usuário com uma tabela interna de TMB média populacional por sexo e idade (âncoras entre $20$ e $70$ anos, em intervalos de $10$ anos, limitada entre $18$ anos e $\text{Idade Cronológica} + 20$ anos).
* **Nota:** Exibida **exclusivamente como curiosidade ilustrativa**, sem gerar recomendações diagnósticas, pois indivíduos com maior massa corporal total possuem TMB absoluta mais elevada e aparentam ser metabolicamente "mais jovens".

## 4. Regras de Negócio: Dieta e Balanço Energético Real

### RN06 — Cálculo de Consumo Diário ($C_{\text{dieta}}$)
* **Soma das Refeições:**

$$
C_{\text{dieta}} = \sum \text{Calorias das Refeições do Dia}
$$

* **Cálculo via Macronutrientes (quando calorias diretas não forem informadas):**

$$
\text{Kcal}_{\text{alimento}} = (\text{Proteínas} \times 4) + (\text{Carboidratos} \times 4) + (\text{Gorduras} \times 9)
$$

### RN07 — Balanço Energético Real e Aderência à Meta
* **Saldo Calórico Real:**

$$
\text{Saldo}_{\text{real}} = C_{\text{dieta}} - \text{GET}
$$

  * $\text{Saldo}_{\text{real}} < 0$: **Déficit Calórico**.
  * $\text{Saldo}_{\text{real}} > 0$: **Superávit Calórico**.
* **Aderência à Dieta:** Compara $C_{\text{dieta}}$ com o $\text{Consumo Alvo}$ (RN08), exibindo o percentual atingido e quantas calorias restam ou excederam no dia.

## 5. Regras de Negócio: Previsão de Peso e Validação de Saúde

### RN08 — Cálculo de Meta e Consumo Alvo
Usando a constante de $7.700\text{ kcal/kg}$ como aproximação inicial (observando que a densidade energética por kg varia conforme a proporção de massa magra perdida — podendo evoluir para o modelo dinâmico de Hall, que incorpora termogênese adaptativa e custo da atividade física):

1. **Diferença de Peso ($\Delta P$):** $\Delta P = \text{Peso Alvo} - \text{Peso Atual}$
2. **Dias Restantes ($D$):** $D = \text{Data Alvo} - \text{Data Atual}$ (exigindo $D > 0$)
3. **Balanço Calórico Diário Médio Necessário ($\Delta C_{\text{dia}}$):**

$$
\Delta C_{\text{dia}} = \frac{\Delta P \times 7.700}{D}
$$

4. **Meta de Consumo Diário (Dieta Alvo com Redução do Basal):**
   * Como a $\text{TMB}$, o $\text{NEAT}$ e o gasto dos treinos ($G_{\text{treino-dia}}$) variam conforme o peso muda ao longo dos $D$ dias, a **Meta de Consumo Diário ($\text{Consumo Alvo}$)** considera a redução (ou aumento) progressiva do gasto energético total durante o trajeto até o $\text{Peso Alvo}$:
   * O $\text{Consumo Alvo}$ é o valor diário constante $C_{\text{alvo}}$ que, aplicado na simulação dinâmica com recálculo diário da $\text{TMB}_t$, $\text{NEAT}_t$ e $G_{\text{treino-dia}, t}$ durante $D$ dias, faz com que o peso projetado no dia $D$ atinja o $\text{Peso Alvo}$ ($P_D = \text{Peso Alvo}$):
     * **Cálculo exato (Busca Binária / Iterativo):** Resolve numericamente $C_{\text{alvo}}$ na curva dinâmica (item 5) até que $|P_D - \text{Peso Alvo}| \le 0{,}01\text{ kg}$ (partindo da estimativa média $\text{GET}_{\text{média}} + \Delta C_{\text{dia}}$, onde $\text{GET}_{\text{média}} = \frac{\text{GET}(\text{Peso Atual}) + \text{GET}(\text{Peso Alvo})}{2}$).
     * **Efeito prático:** No emagrecimento, como a perda de peso reduz a $\text{TMB}$ e o gasto do exercício, o $\text{Consumo Alvo}$ ajustado é menor do que seria no cálculo estático ($\text{GET}_{\text{inicial}} + \Delta C_{\text{dia}}$), evitando que a desaceleração metabólica impeça o usuário de atingir a meta na $\text{Data Alvo}$.

5. **Previsão Realista (Curva Dinâmica com Recálculo do Basal, MLG e Treinos):**
   * Parte do consumo diário base ($C_{\text{dieta}}$) e permite aplicar uma **variação de calorias na dieta** configurável (`+` ou `−` kcal/dia).
   * A cada dia $t$ da simulação, o sistema recalcula **TMB**, **NEAT** e **gasto nos treinos** com base no peso atualizado $P_t$:
     * **Atualização da Composição Corporal (Regra de Forbes — quando usar Katch-McArdle):**
       $$\text{MG}_t = P_t - \text{MLG}_t, \qquad \Delta\text{MLG}_t = \Delta P_t \times \frac{10,4}{10,4 + \text{MG}_t}$$
       $$\text{MLG}_{t+1} = \text{MLG}_t + \Delta\text{MLG}_t$$
       *(Sem essa atualização, a $\text{MLG}$ ficaria fixa e a $\text{TMB}$ de Katch-McArdle não se alteraria com a perda de peso.)*
     * **Recálculo Diário:**
       * $\text{TMB}_t = f(P_t, \text{MLG}_t)$ (via Katch-McArdle com $\text{MLG}_t$ dinâmica ou Mifflin-St Jeor com $P_t$)
       * $G_{\text{treino-dia}, t} = G_{\text{treino-dia}}(P_t) = G_{\text{treino-dia}}(P_0) \times \frac{P_t}{P_0}$ *(o gasto de musculação e cardio depende diretamente do peso $P_t$)*
       * $\text{GET}_t = (\text{TMB}_t + \text{NEAT}_t + G_{\text{treino-dia}, t}) \times 1{,}10$
       * $\text{Saldo}_t = (C_{\text{dieta}} + \Delta C_{\text{ajuste}}) - \text{GET}_t$
       * $\Delta P_t = \frac{\text{Saldo}_t}{7.700}, \qquad P_{t+1} = P_t + \Delta P_t$
   * **Comportamento Exponencial (Decaimento até o Equilíbrio):** Como a redução de peso diminui a $\text{TMB}$, o $\text{NEAT}$ e o $G_{\text{treino-dia}}$, ao simular **sem alteração no consumo de calorias da dieta**, o déficit diário encolhe progressivamente em **decaimento exponencial** até atingir um novo equilíbrio energético (platô), gerando uma curva assintótica (e não linear).

### RN09 — Semáforo de Saúde (Validação de Segurança e Precedência)
Calcula a taxa percentual semanal de alteração de peso:

$$
\text{Taxa}_{\text{sem}\ (\%)} = \frac{|\Delta P| / (D / 7)}{\text{Peso Atual}} \times 100
$$

* **Pré-validações de Segurança (Bloqueio / Alerta Crítico):**
  * Bloquear $\text{Data Alvo} \le \text{Data Atual}$ ($D \le 0$).
  * Bloquear $\text{Peso Alvo}$ que resulte em $\text{IMC}_{\text{alvo}} < 18,5\text{ kg/m}^2$.
  * Validar idade mínima ($< 18$ anos) e estado de **gestação ou lactação** (bloqueando metas automáticas de emagrecimento).
* **Precedência Estrita de Avaliação:** Para evitar contradições entre critérios com "OU", o semáforo avalia sempre na seguinte ordem: **1º Vermelho → 2º Amarelo → 3º Verde**.
* **Emagrecimento ($\Delta P < 0$):**
  1. **Não Saudável / Risco (Vermelho):** $\text{Taxa}_{\text{sem}\ (\%)} > 1,5\%$ **OU** déficit $> 1.000\text{ kcal/dia}$ **OU** $\text{Consumo Alvo} < 1.200\text{ kcal}$ (mulheres) / $< 1.500\text{ kcal}$ (homens). O sistema sugere automaticamente uma **Nova Data Alvo Saudável**.
  2. **Agressivo / Alerta (Amarelo):** $\text{Taxa}_{\text{sem}\ (\%)} \in (1,0\%,\ 1,5\%]$ **OU** $\text{Consumo Alvo} < \text{TMB}$ (respeitando o piso de $1.200 / 1.500\text{ kcal}$).
  3. **Saudável (Verde):** $\text{Taxa}_{\text{sem}\ (\%)} \le 1,0\%$ (ideal entre $0,5\%$ e $1,0\%$, ou déficit de $300$ a $750\text{ kcal/dia}$) **E** $\text{Consumo Alvo} \ge \text{TMB}$.
* **Ganho de Peso ($\Delta P > 0$):**
  1. **Não Saudável / Risco (Vermelho):** $\text{Taxa}_{\text{sem}\ (\%)} > 1,0\%$ **OU** superávit $> 1.000\text{ kcal/dia}$.
  2. **Alerta (Amarelo):** $\text{Taxa}_{\text{sem}\ (\%)} \in (0,5\%,\ 1,0\%]$ **OU** superávit entre $500$ e $1.000\text{ kcal/dia}$.
  3. **Saudável (Verde):** $\text{Taxa}_{\text{sem}\ (\%)} \le 0,5\%$ **E** superávit $\le 500\text{ kcal/dia}$.

## 6. Regras de Negócio: Simulador de Impacto ("E se?")

### RN10 — Simulação de Treinos, Cardio, Dieta e Projeção Dinâmica
* Permite simular cenários em tempo real (sem alterar os registros salvos no banco de dados):
  1. **Base com Todos os Treinos Registrados:** A simulação considera automaticamente **todos os treinos já registrados** na semana (musculação e cardio salvos por dia da semana) na conta de calorias, somando-os ao **basal ($\text{TMB}$)**, $\text{NEAT}$, $\text{ETA}$ e ao **consumo de alimentos ($C_{\text{dieta}}$)**.
  2. **Repetição / Adição de Treinos na Semana (Musculação):** O usuário pode simular a repetição de treinos em mais dias da semana, **fazendo a adição um por um na interface** (com grupo treinado, intensidade $I$ de $1$ a $10$ e duração).
  3. **Adição de Cardio na Simulação:** O usuário pode **adicionar sessões de cardio na simulação** (de forma incremental na interface), informando a modalidade/intensidade, o **tempo (duração em minutos)** e a **quantidade de dias na semana** em que o cardio será realizado.
  4. **Cálculo do Gasto Calórico Médio Diário na Semana:**
     * Soma o gasto líquido semanal de todos os treinos já registrados com os treinos e cardios adicionados na simulação e divide por $7$:
     $$G_{\text{treino-dia (simulado)}} = \frac{\sum G_{\text{musc (registrados + simulados)}} + \sum G_{\text{cardio (registrados + simulados)}}}{7}$$
     * Contabiliza a **TMB (basal)**, o **NEAT**, o $G_{\text{treino-dia (simulado)}}$ e o **ETA** ($10\%$) para obter o gasto calórico médio diário na semana ($\text{GET}_{\text{simulado}}$), confrontando-o com o consumo alimentar ($C_{\text{dieta}}$).
  5. **Variação de Calorias na Dieta:** Mantém a possibilidade de simular variação calórica na dieta (`+` ou `−` kcal/dia sobre o consumo de alimentos).
  6. **Gráfico de Projeção com Recálculo do Basal, MLG e Treinos:** O cálculo do gráfico da simulação atualiza $\text{TMB}_t$, $\text{MLG}_t$ (via regra de Forbes, quando aplicável), $\text{NEAT}_t$ e $G_{\text{treino-dia}, t}$ a cada variação de peso $P_t$. Assim, ao simular **sem alteração no consumo de calorias na dieta**, o gráfico resultante apresenta **decaimento exponencial até um equilíbrio (platô)**.
  7. **Tratamento de Meta Inatingível:** Caso o peso de equilíbrio energético ($P_{\text{eq}}$, onde $\text{GET}(P_{\text{eq}}) = C_{\text{dieta}}$) seja atingido antes do $\text{Peso Alvo}$ — ou caso o saldo aponte na direção oposta à meta —, o sistema exibe alerta explícito informando que **a meta não será atingida com essa dieta/rotina**, mostrando o peso de equilíbrio estimado e o ajuste calórico ou de treino necessário.
* **Saídas em tempo real:**
  1. Gasto calórico médio diário na semana ($\text{GET}_{\text{simulado}}$ como estimativa/faixa) e ganho extra de gasto semanal ($\text{kcal/semana}$).
  2. **Impacto no prazo:** Quantos dias a menos para atingir o Peso Alvo mantendo a mesma dieta (ou aviso de meta inatingível).
  3. **Impacto na dieta:** Quantas calorias a mais (ou a menos) o usuário pode consumir por dia mantendo a mesma Data Alvo.
  4. **Gráfico de evolução do peso:** Curva dinâmica dia a dia em decaimento exponencial até o equilíbrio.

## 7. Regras de Negócio: Dashboard Analítico e Diagnóstico

### RN11 — Mapa de Distribuição do Gasto e Comparativo de Dieta
* **Gráfico de Distribuição do GET:** Divide o gasto em $\text{TMB}$, $\text{NEAT}$, Musculação, Cardio e $\text{ETA}$.
* **Barra de Progresso da Dieta:** Exibe $C_{\text{dieta}}$ vs. $\text{Consumo Alvo}$ vs. $\text{GET}$.

### RN12 — Motor de Pontos Fracos e Recomendações

| Condição Detectada | Ponto Fraco Identificado | Recomendação Automática |
| :--- | :--- | :--- |
| $\text{NEAT} \le 0,20 \times \text{TMB}$ | **Sedentarismo fora do treino** | "Aumentar passos diários (meta de 8.000 passos) pode elevar seu GET em até $300\text{ kcal/dia}$." |
| $G_{\text{cardio}} < 5\%$ do $\text{GET}$ (emagrecimento) | **Baixo volume de cardio** | "Adicionar 30 min de caminhada inclinada (intensidade 7) 3x/semana aceleraria sua meta em $X$ dias." |
| Média de intensidade da musculação $\le 4$ | **Baixa intensidade no treino** | "Sua intensidade média está em $X/10$. Elevar para $7/10$ ou $8/10$ aumenta o gasto direto e preserva massa magra." |
| $C_{\text{dieta}} > \text{Consumo Alvo} + 10\%$ (média 7 dias) | **Excesso calórico na dieta** | "Sua média de consumo está $X\text{ kcal}$ acima da meta. Ajuste as porções ou aumente o gasto." |
| $C_{\text{dieta}} < \text{TMB}$ por mais de 3 dias | **Restrição calórica excessiva** | "Você está comendo abaixo da sua TMB, o que aumenta o risco de fadiga e perda muscular." |
| $\text{Semáforo de Saúde} = \text{Vermelho}$ | **Prazo irrealista / Risco** | "O prazo exige déficit extremo. Recomendamos estender a data alvo para [Data Sugerida]." |

## 8. Regras de Negócio: Calibração Empírica do GET

### RN13 — Calibração Real com Histórico de Pesagens
* Para superar as limitações das fórmulas preditivas teóricas, o sistema armazena o histórico de pesagens e calcula a **média móvel do peso** (ex.: janela de 7 dias) para filtrar oscilações hídricas.
* Após $14$ a $28$ dias de registros consistentes de dieta e pesagem, o sistema calcula o gasto real observado:

$$
\text{GET}_{\text{real}} = \text{Ingestão Média Diária} - \left(\frac{\Delta P_{\text{média móvel}} \times 7.700}{\text{Dias}}\right)
$$

* O fator de calibração individual pode então ajustar as projeções futuras de $\text{Consumo Alvo}$ e simulação.