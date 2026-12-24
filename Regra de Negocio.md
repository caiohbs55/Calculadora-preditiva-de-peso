# Regras de Negócio Implementadas

Este documento descreve o comportamento efetivamente implementado em `core/` e `core/servico.py`. Os valores são estimativas energéticas e não substituem orientação clínica.

## 1. Perfil e composição corporal

- `calcular_idade()` calcula idade completa a partir da data de nascimento.
- `validar_perfil_clinico()` rejeita idade inferior a 18 anos, bloqueia déficit automático para gestante/lactante e impede peso-alvo com IMC abaixo de 18,5.
- `calcular_composicao_corporal()` calcula massa gorda e massa magra a partir do percentual de gordura.
- `calcular_tmb()` usa:
  - Katch-McArdle quando há massa magra ou percentual de gordura e o método não é `Bioimpedância`, `BIA` ou `Outro`;
  - Mifflin-St Jeor como fallback para sexo masculino ou feminino.
- O método de composição ausente é tratado como confiável e permite Katch-McArdle.

## 2. NEAT e GET

O NEAT é calculado por fator sobre a TMB:

- Passos abaixo de 5.000: `0,10`.
- 5.000 a 7.499: `0,12`.
- 7.500 a 9.999: `0,14`.
- 10.000 ou mais: `0,16`.

Quando há passos informados, os minutos de caminhada registrados no cardio são descontados usando aproximadamente 100 passos por minuto.

O GET usa:

```text
GET = (TMB + TMB × fator_NEAT + gasto_musculação_dia
       + gasto_cardio_dia) × 1,10 × fator_calibracao
```

O código também retorna uma faixa estimada com margem padrão de 7,5%. O fator de calibração é armazenado por usuário.

## 3. Musculação

- A intensidade deve ser inteiro entre 1 e 10.
- O gasto é interpolado entre `met_base_min` e `met_base_max` do grupo.
- O gasto líquido desconta 1 MET de repouso:

```text
kcal = ((MET_interpolado - 1) × 3,5 × peso / 200) × minutos
```

- O banco permite apenas um registro de musculação por usuário e dia da semana.
- A média semanal é calculada pela soma dos registros dividida por 7.

## 4. Cardio

Há duas formas de entrada:

1. Duração + intensidade:
   - O MET é interpolado entre `met_min` e `met_max` da modalidade.
   - O gasto líquido desconta 1 MET.
2. Calorias diretas:
   - Usa o valor informado.
   - Se `inclui_repouso=True`, desconta o gasto de 1 MET pela duração e peso, com piso zero.

O banco permite múltiplos registros de cardio no mesmo dia.

## 5. Dieta e balanço

- Macros são convertidos com fatores 4 kcal/g para proteína, 4 kcal/g para carboidrato e 9 kcal/g para gordura.
- `calcular_soma_calorias_refeicoes()` soma calorias e macros da lista do dia.
- `calcular_aderencia_meta()` retorna percentual, calorias restantes/excedidas e status.
- `calcular_balanco_calorico()` compara consumo com GET:
  - saldo negativo: Déficit;
  - saldo positivo: Superávit;
  - saldo zero: Manutenção.

## 6. Planejamento de meta

O cálculo usa 7.700 kcal por kg como constante de aproximação. O ajuste diário estático é:

```text
ajuste = (peso_alvo - peso_inicial) × 7700 / dias
```

Quando altura, idade, sexo e fator NEAT são informados, `planejar_meta_com_semaforo()` usa a simulação dinâmica:

- TMB diária por Mifflin-St Jeor ou Katch-McArdle com massa magra dinâmica;
- atualização de massa magra pela regra de Forbes;
- adaptação metabólica de até 30%;
- NEAT proporcional à TMB ajustada;
- treino proporcional ao peso;
- ETA de 10%;
- busca binária do consumo-alvo que atinge o peso-alvo no prazo.

O código retorna peso projetado, dias previstos, data prevista, curva e peso de equilíbrio quando a meta não é atingível.

## 7. Semáforo de saúde

`avaliar_semaforo_saude()` usa precedência: Risco → Alerta → Saudável.

### Perda de peso

- Risco:
  - taxa semanal acima de 1,5%;
  - déficit acima de 1.000 kcal/dia;
  - consumo abaixo de 1.200 kcal (mulher) ou 1.500 kcal (homem).
- Alerta:
  - taxa acima de 1,0% e até 1,5%;
  - consumo abaixo da TMB, respeitado o piso de segurança.
- Saudável:
  - taxa até 1,0%;
  - consumo igual ou acima da TMB.

### Ganho de peso

- Risco:
  - taxa semanal acima de 1,0%;
  - superávit acima de 1.000 kcal/dia.
- Alerta:
  - taxa acima de 0,5% e até 1,0%;
  - superávit entre 500 e 1.000 kcal/dia.
- Saudável:
  - taxa até 0,5%;
  - superávit até 500 kcal/dia.

Para perda, uma data segura é sugerida com base em 1% do peso atual por semana.

## 8. Simulação

`simular_cenario_usuario()`:

- lê todos os treinos registrados do usuário;
- aceita musculação extra e cardio extra;
- aceita ajuste calórico da dieta;
- calcula o GET simulado;
- gera curva de peso diária;
- não modifica os registros salvos.

O simulador usa o mesmo motor dinâmico de `previsao.py`, com adaptação metabólica e equilíbrio energético.

## 9. Dashboard e diagnóstico

`calcular_distribuicao_get()` divide o GET em TMB, NEAT, musculação, cardio e ETA. O fator de calibração é aplicado aos componentes.

`diagnosticar_pontos_fracos()` identifica:

- NEAT baixo;
- ausência ou baixa frequência de musculação;
- intensidade baixa;
- baixo volume/participação de cardio;
- consumo abaixo da TMB;
- aderência diária ou média de 7 dias;
- ingestão proteica;
- status da meta;
- idade metabólica;
- percentual de gordura.

Os alertas são classificados como crítico, atenção ou leve e ordenados por severidade.

## 10. Limites do sistema

- Não há validação clínica médica completa.
- A idade metabólica é ilustrativa.
- Os modelos são aproximações e não garantem resultado corporal exato.
- O banco exige PostgreSQL e não contém mecanismo offline.
- A interface exige seleção de usuário para operações dependentes de banco.
