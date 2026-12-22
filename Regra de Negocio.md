# Especificação de Regras de Negócio: Sistema de Gestão Energética, Dieta e Previsão Corporal (Windows Desktop)

## 1. Visão Geral do Produto

* **Objetivo:** Fornecer um aplicativo desktop para Windows capaz de calcular o Gasto Energético Diário Total (GET), registrar o consumo calórico via dieta, estimar a idade metabólica, projetar metas de peso com validação de saúde e atuar como um dashboard analítico que identifica gargalos e oportunidades de melhoria na rotina do usuário.
* **Plataforma:** Aplicativo desktop para **Windows (10/11)** desenvolvido em **Python + Flet** com banco de dados **PostgreSQL**.

## 2. Dados de Entrada (Inputs do Sistema)

### 2.1. Avaliação Física e Perfil
* **Dados Básicos:** Sexo biológico, Idade cronológica (anos), Altura ($\text{cm}$), Peso atual ($\text{kg}$).
* **Composição Corporal (Opcional, mas prioritário):** Percentual de gordura ($\%\text{GC}$) ou Massa Livre de Gordura ($\text{MLG}$ em $\text{kg}$).
* **Rotina Diária (NEAT):** Nível de atividade fora do treino (Sedentário/Escritório, Levemente Ativo, Moderadamente Ativo, Muito Ativo).

### 2.2. Registro de Treinos
* **Musculação:** Dias da semana, lista de exercícios (classificados como *Composto/Multiarticular* ou *Isolador*), número de séries, repetições, carga ($\text{kg}$), tempo total da sessão (minutos) e **intensidade numérica ($I$) de $1$ a $10$** (escala RPE/PSE, onde $1$ é esforço mínimo e $10$ é esforço máximo até a falha).
* **Cardio:** Dias da semana, modalidade (Caminhada, Caminhada Inclinada, Corrida, Bicicleta, Escada, Elíptico, Natação), duração (minutos) e **intensidade numérica ($I$) de $1$ a $10$**.

### 2.3. Registro de Dieta (Consumo Alimentar)
* **Refeições Diárias:** Data, tipo de refeição (Café da manhã, Almoço, Lanche, Jantar, Ceia), descrição do alimento/prato, quantidade/porção e calorias ($\text{kcal}$).
* **Macronutrientes (Opcional):** Proteínas ($\text{g}$), Carboidratos ($\text{g}$) e Gorduras ($\text{g}$). Caso o usuário informe apenas os macros, o sistema calcula as calorias automaticamente.

### 2.4. Planejamento de Meta
* Peso alvo ($\text{kg}$).
* Data alvo ($\text{DD/MM/AAAA}$).

## 3. Regras de Negócio: Motor de Cálculo Energético

### RN01 — Cálculo da Taxa Metabólica Basal (TMB)
O sistema verifica se o usuário inseriu dados de composição corporal:

1. **Se houver $\%\text{GC}$ ou $\text{MLG}$ (Prioritário — Fórmula de Katch-McArdle):**
   * Caso informe apenas $\%\text{GC}$:

$$
\text{MLG} = \text{Peso} \times \left(1 - \frac{\%\text{GC}}{100}\right)
$$

   * Calcular TMB:

$$
\text{TMB} = 370 + (21,6 \times \text{MLG})
$$

2. **Se NÃO houver composição corporal (Fallback — Fórmula de Mifflin-St Jeor):**
   * **Masculino:** $\text{TMB} = (10 \times \text{Peso}) + (6,25 \times \text{Altura}) - (5 \times \text{Idade}) + 5$
   * **Feminino:** $\text{TMB} = (10 \times \text{Peso}) + (6,25 \times \text{Altura}) - (5 \times \text{Idade}) - 161$

### RN02 — Cálculo do Gasto na Musculação ($G_{\text{musc}}$) com Intensidade $1$ a $10$
Cada categoria possui um $\text{MET}_{\text{min}}$ (intensidade $1$) e um $\text{MET}_{\text{max}}$ (intensidade $10$). A intensidade numérica $I \in [1, 10]$ é convertida por interpolação linear:

* **Conversão de Intensidade para MET:**

$$
\text{MET}_{\text{musc}} = \text{MET}_{\text{min}} + \left(\frac{I - 1}{9}\right) \times (\text{MET}_{\text{max}} - \text{MET}_{\text{min}})
$$

| Categoria | $\text{MET}_{\text{min}}$ ($I = 1$) | $\text{MET}_{\text{max}}$ ($I = 10$) |
| :--- | :---: | :---: |
| **Multiarticular** | $3,5$ | $6,5$ |
| **Isolador** | $2,8$ | $5,0$ |

* **Fórmula Base:**

$$
G_{\mathrm{musc-base}} = \text{MET}_{\text{musc}} \times \text{Peso} \times \left(\frac{\text{Tempo em minutos}}{60}\right)
$$

* **Registro de Volume (Tonelagem):**

$$
\text{Volume} = \sum (\text{Séries} \times \text{Repetições} \times \text{Carga})
$$
  * O volume de carga é salvo para acompanhar progressão e refinar a estimativa de séries compostas ($8\text{ a }20\text{ kcal/série}$) versus isoladoras ($4\text{ a }10\text{ kcal/série}$).

### RN03 — Cálculo do Gasto no Cardio ($G_{\text{cardio}}$) com Intensidade $1$ a $10$
Cada modalidade possui um $\mathrm{MET}_{\mathrm{min}}$ (intensidade $1$) e um $\mathrm{MET}_{\mathrm{max}}$ (intensidade $10$). O valor exato é obtido por interpolação linear:

$$
\text{MET}_{\text{cardio}} = \text{MET}_{\text{min}} + \left(\frac{I - 1}{9}\right) \times (\text{MET}_{\text{max}} - \text{MET}_{\text{min}})
$$

$$
G_{\text{cardio}} = \frac{\text{MET}_{\text{cardio}} \times 3,5 \times \text{Peso}}{200} \times \text{Tempo em minutos}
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

### RN05 — Estimativa de Idade Metabólica
* Comparar a $\text{TMB}$ calculada do usuário com uma tabela interna de TMB média populacional por sexo e idade. O seed atual contém âncoras entre $20$ e $70$ anos, em intervalos de $10$ anos.
* A idade cuja média populacional mais se aproxima da $\text{TMB}$ do usuário é exibida como **Idade Metabólica** (limitada entre $18$ anos e $\text{Idade Cronológica} + 20$ anos).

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
Usando a constante de $7.700\text{ kcal/kg}$:

1. **Diferença de Peso ($\Delta P$):** $\Delta P = \text{Peso Alvo} - \text{Peso Atual}$
2. **Dias Restantes ($D$):** $D = \text{Data Alvo} - \text{Data Atual}$
3. **Balanço Calórico Diário Necessário ($\Delta C_{\text{dia}}$):**

$$
\Delta C_{\text{dia}} = \frac{\Delta P \times 7.700}{D}
$$

4. **Meta de Consumo Diário (Dieta Alvo):**

$$
\mathrm{Consumo\ Alvo} = \mathrm{GET} + \Delta C_{\mathrm{dia}}
$$

5. **Previsão Realista:** Usa um consumo diário fixo durante a simulação e permite aplicar um ajuste diário configurável (`+` ou `−` kcal) ao saldo real.

### RN09 — Semáforo de Saúde (Validação de Segurança)
Avalia a taxa semanal de alteração de peso ($\text{Taxa}_{\text{sem}} = \frac{|\Delta P|}{D / 7}$) e o piso calórico:

* **Emagrecimento ($\Delta P < 0$):**
  * **Saudável (Verde):** Perda de $0,5\%$ a $1,0\%$ do peso/semana (ou déficit entre $300$ e $750\text{ kcal/dia}$) **E** $\text{Consumo Alvo} \ge \text{TMB}$.
    * Perdas abaixo de $0,5\%$ por semana são mantidas como Saudável por baixo risco.
  * **Agressivo / Alerta (Amarelo):** Perda entre $1,0\%$ e $1,5\%$ do peso/semana **OU** Consumo Alvo abaixo da TMB (porém $\ge 1.200\text{ kcal}$ mulheres / $\ge 1.500\text{ kcal}$ homens).
  * **Não Saudável / Risco (Vermelho):** Perda $> 1,5\%$ do peso/semana **OU** déficit $> 1.000\text{ kcal/dia}$ **OU** Consumo Alvo $< 1.200\text{ kcal}$ (mulheres) / $< 1.500\text{ kcal}$ (homens). O sistema sugere automaticamente uma **Nova Data Alvo Saudável**.
* **Ganho de Peso ($\Delta P > 0$):**
  * **Saudável (Verde):** Superávit de $200$ a $500\text{ kcal/dia}$.
  * **Alerta (Amarelo):** Superávit $> 500\text{ kcal/dia}$.
  * Valores abaixo de $200\text{ kcal/dia}$ são mantidos como Saudável por baixo risco.

## 6. Regras de Negócio: Simulador de Impacto ("E se?")

### RN10 — Simulação de Dias de Treino e Intensidade ($1$ a $10$)
* Permite simular em tempo real (sem alterar o banco de dados):
  * Adição de $+1, +2$ ou $+3$ dias de treino na semana.
  * Alteração da intensidade numérica por meio de um controle deslizante (*slider*) de $1$ a $10$.
* **Saídas em tempo real:**
  1. Ganho extra de gasto semanal ($\text{kcal/semana}$).
  2. **Impacto no prazo:** Quantos dias a menos para atingir o Peso Alvo mantendo a mesma dieta.
  3. **Impacto na dieta:** Quantas calorias a mais o usuário pode consumir por dia mantendo a mesma Data Alvo.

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
| $\text{Idade Metabólica} > \text{Idade Cronológica}$ | **Metabolismo abaixo da média** | "Priorize progressão de carga na musculação para elevar sua massa magra e TMB." |
| $C_{\text{dieta}} > \text{Consumo Alvo} + 10\%$ (média 7 dias) | **Excesso calórico na dieta** | "Sua média de consumo está $X\text{ kcal}$ acima da meta. Ajuste as porções ou aumente o gasto." |
| $C_{\text{dieta}} < \text{TMB}$ por mais de 3 dias | **Restrição calórica excessiva** | "Você está comendo abaixo da sua TMB, o que aumenta o risco de fadiga e perda muscular." |
| $\text{Semáforo de Saúde} = \text{Vermelho}$ | **Prazo irrealista / Risco** | "O prazo exige déficit extremo. Recomendamos estender a data alvo para [Data Sugerida]." |