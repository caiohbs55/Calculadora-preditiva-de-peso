# Roteiro de Testes de Validação (QA)

Este documento define os cenários de teste para validar as fórmulas matemáticas, a escala numérica de intensidade ($1$ a $10$), o módulo de dieta, o semáforo de saúde e o tratamento de erros antes de gerar o executável.

---

## 1. Testes do Motor Energético (`core/calculos.py`)

### CT01 — TMB com Composição Corporal (Katch-McArdle)
* **Objetivo:** Validar prioridade da fórmula de Katch-McArdle quando $\%\text{GC}$ é informado.
* **Entrada:** Peso = $80\text{ kg}$, $\%\text{GC} = 20\%$.
* **Cálculo Esperado:**
  * $\text{MLG} = 80 \times (1 - 0,20) = 64\text{ kg}$
  * $\text{TMB} = 370 + (21,6 \times 64) = 1.752,4\text{ kcal}$
* **Critério de Aprovação:** Retorno igual a $1.752,4\text{ kcal}$ ($\pm 1\text{ kcal}$).

### CT02 — TMB sem Composição Corporal (Mifflin-St Jeor)
* **Objetivo:** Validar o fallback quando $\%\text{GC}$ está vazio.
* **Entrada:** Masculino, Peso = $80\text{ kg}$, Altura = $175\text{ cm}$, Idade = $30\text{ anos}$, $\%\text{GC} = \text{Vazio}$.
* **Cálculo Esperado:** $\text{TMB} = (10 \times 80) + (6,25 \times 175) - (5 \times 30) + 5 = 1.748,75\text{ kcal}$.
* **Critério de Aprovação:** Retorno igual a $1.748,75\text{ kcal}$.

### CT03 — Gasto na Musculação com Intensidade Numérica ($1$ a $10$)
* **Objetivo:** Validar a interpolação de intensidade por categoria de musculação.
* **Entrada:** Categoria = Multiarticular, Peso = $80\text{ kg}$, Tempo = $60\text{ min}$, Intensidade $I = 8$.
* **Cálculo Esperado:**
  * $\text{MET}_{\text{musc}} = 3,5 + \left(\frac{8 - 1}{9}\right) \times (6,5 - 3,5) = 5,8333\text{ METs}$
  * $G_{\text{musc}} = 5,8333 \times 80 \times (60 / 60) = 466,67\text{ kcal}$
* **Critério de Aprovação:** Retorno igual a $466,67\text{ kcal}$.
* **Caso adicional:** Categoria Isolador (`MET_min = 2,8`, `MET_max = 5,0`) deve retornar aproximadamente $360,89\text{ kcal}$ na mesma entrada.

### CT04 — Gasto no Cardio com Intensidade Numérica ($1$ a $10$)
* **Objetivo:** Validar a interpolação linear de MET por modalidade.
* **Entrada:** Peso = $80\text{ kg}$, Modalidade = Bicicleta ($\text{MET}_{\text{min}} = 4,0$, $\text{MET}_{\text{max}} = 10,0$), Tempo = $30\text{ min}$, Intensidade $I = 7$.
* **Cálculo Esperado:**
  * $\text{MET}_{\text{cardio}} = 4,0 + \left(\frac{7 - 1}{9}\right) \times (10,0 - 4,0) = 4,0 + 4,0 = 8,0\text{ METs}$
  * $G_{\text{cardio}} = \frac{8,0 \times 3,5 \times 80}{200} \times 30 = 336\text{ kcal}$
* **Critério de Aprovação:** Retorno igual a $336\text{ kcal}$.

---

## 2. Testes de Dieta e Balanço Real (`core/calculos.py`)

### CT05 — Soma de Refeições e Cálculo via Macronutrientes
* **Objetivo:** Validar a soma diária de calorias e o cálculo automático por macros.
* **Entrada:**
  * Refeição 1 (direta): $450\text{ kcal}$
  * Refeição 2 (por macros): $40\text{ g}$ Proteína, $60\text{ g}$ Carboidrato, $15\text{ g}$ Gordura.
* **Cálculo Esperado:**
  * Refeição 2 = $(40 \times 4) + (60 \times 4) + (15 \times 9) = 535\text{ kcal}$
  * $C_{\text{dieta}} = 450 + 535 = 985\text{ kcal}$
* **Critério de Aprovação:** Total diário exibido = $985\text{ kcal}$.

### CT06 — Balanço Energético Real
* **Objetivo:** Validar o saldo diário em relação ao GET.
* **Entrada:** $\text{GET} = 2.500\text{ kcal}$, $C_{\text{dieta}} = 2.000\text{ kcal}$.
* **Cálculo Esperado:** $\text{Saldo}_{\text{real}} = -500\text{ kcal}$ (**Déficit Calórico**).
* **Critério de Aprovação:** Exibe $-500\text{ kcal}$ e status de Déficit.

---

## 3. Testes de Previsão, Semáforo e Simulador (`core/previsao.py`)

### CT07 — Meta Saudável (Semáforo Verde)
* **Entrada:** Peso Atual = $80\text{ kg}$, Peso Alvo = $76\text{ kg}$, Prazo = $56\text{ dias}$, $\text{GET} = 2.500\text{ kcal}$, $\text{TMB} = 1.750\text{ kcal}$.
* **Cálculo Esperado:** $\Delta C_{\text{dia}} = -550\text{ kcal/dia}$; $\text{Consumo Alvo} = 1.950\text{ kcal}$ ($\ge \text{TMB}$).
* **Critério de Aprovação:** Semáforo retorna **VERDE (Saudável)**.

### CT08 — Meta de Risco (Semáforo Vermelho + Sugestão de Data)
* **Entrada:** Peso Atual = $80\text{ kg}$, Peso Alvo = $70\text{ kg}$, Prazo = $30\text{ dias}$, $\text{GET} = 2.400\text{ kcal}$, Masculino.
* **Cálculo Esperado:** Déficit $> 1.000\text{ kcal/dia}$ e Consumo Alvo negativo.
* **Critério de Aprovação:** Semáforo retorna **VERMELHO (Risco)** e fornece `data_alvo_segura` baseada em perda máxima de $1\%$ do peso por semana.

### CT09 — Simulador de Intensidade e +1 Dia de Treino
* **Objetivo:** Validar que a simulação recalcula o prazo sem alterar o PostgreSQL.
* **Entrada:** Alterar slider de intensidade de $5$ para $8$ e adicionar $+1$ dia de treino.
* **Critério de Aprovação:** Gasto semanal aumenta, prazo diminui e dados salvos no banco permanecem inalterados.

---

## 4. Testes de Limite e Entradas Inválidas (Edge Cases)

### CT10 — Validação de Limites na Interface
* **Intensidade fora do intervalo:** Inserir $I = 0$, $I = 11$, $I = 7{,}5$ ou texto $\rightarrow$ Sistema deve bloquear e exigir valor inteiro entre $1$ e $10$.
* **Peso ou Tempo $\le 0$:** Deve exibir alerta amigável e impedir o salvamento.
* **Data Alvo $\le$ Data Atual:** Deve impedir divisão por zero ($D \le 0$) e solicitar data futura.
* **Diagnóstico de Baixa Intensidade:** Registrar treinos com intensidade média $\le 4$ $\rightarrow$ Dashboard deve disparar o alerta de "Baixa intensidade no treino".