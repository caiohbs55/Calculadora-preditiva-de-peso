# Roteiro de Validação

Este roteiro acompanha os testes automatizados e os testes manuais necessários para validar o aplicativo.

## 1. Preparação

1. Criar e ativar o ambiente virtual.
2. Instalar `requirements.txt`.
3. Criar `calorias_db`.
4. Configurar `.env`.
5. Executar `python database\init_db.py`.
6. Executar:

```powershell
python -m unittest discover -s tests -v
```

## 2. Testes automatizados

### Cálculos

| Caso | Entrada/resposta esperada |
| --- | --- |
| TMB Katch-McArdle | Peso 80 kg, gordura 20% → 1.752,4 kcal; fórmula `Katch-McArdle` |
| TMB Mifflin | Homem, 80 kg, 175 cm, 30 anos → 1.748,75 kcal |
| Massa magra direta | Massa magra 64 kg → 1.752,4 kcal |
| Musculação | 80 kg, 60 min, MET 3,5–6,5, intensidade 8 → 406 kcal |
| Cardio | 80 kg, 30 min, MET 4–10, intensidade 7 → 294 kcal |
| Cardio direto com repouso | 336 kcal, 80 kg, 30 min → 294 kcal |
| Macros | 40 g proteína, 60 g carboidrato, 15 g gordura → 535 kcal |
| Balanço | Consumo 2.190 vs GET 2.200 → Déficit |
| Intensidade inválida | 7,5 deve gerar `ValueError` |

### Previsão

| Caso | Resultado esperado |
| --- | --- |
| Meta saudável | 80 → 76 kg em 56 dias, GET 2.500, TMB 1.750 → `Saudavel` |
| Meta de risco | 80 → 70 kg em 30 dias → `Risco` e data segura |
| Simulação de treino extra | `delta_get_diario > 0` e impacto de dieta positivo |
| Curva dinâmica | 3.650 pontos, perda desacelera e saldo final próximo de zero |
| Consumo-alvo dinâmico | Resultado dinâmico menor que o estático |
| Adaptação metabólica | Peso final maior que 70 kg e menor que 80 kg |

### Diagnóstico

| Caso | Resultado esperado |
| --- | --- |
| Distribuição | GET 2.750 kcal com TMB 1.800, NEAT 0,20, musculação 250 e cardio 90 |
| Calibração | Fator 1,10 produz GET 3.025 e soma dos componentes igual ao total |
| Baixa intensidade | Intensidade 4 gera alerta de musculação |
| Excesso de 7 dias | Média de 2.500 kcal por 7 dias gera alerta de aderência |

### Schema

- NEAT aceita multiplicadores de 0,05 a 0,50.
- MET de caminhada e corrida estão presentes.
- Musculação possui chave única por usuário/dia.
- Cardio permite calorias diretas ou duração/intensidade.
- Seeds usam `ON CONFLICT DO UPDATE`.

## 3. Validação manual da interface

### Avaliação

- Criar um usuário novo e confirmar que ele aparece no seletor do cabeçalho.
- Selecionar o usuário e verificar o preenchimento automático.
- Salvar peso, altura, sexo, data de nascimento e composição.
- Testar idade menor que 18 anos e gestante/lactante.
- Testar peso-alvo com IMC abaixo de 18,5.

### Treinos

- Salvar musculação em um dia.
- Salvar novamente no mesmo dia e confirmar atualização, sem duplicação.
- Salvar dois cardios no mesmo dia.
- Testar cardio por duração/intensidade.
- Testar cardio por calorias diretas.
- Testar intensidade 0, 11, 7,5 e texto; o sistema deve rejeitar.
- Testar duração ou peso menor/igual a zero.

### Dieta

- Salvar uma refeição por calorias diretas.
- Salvar uma refeição por macros e confirmar 4/4/9.
- Confirmar soma diária e remoção de refeição.
- Verificar os tipos: Café da manhã, Almoço, Lanche, Jantar e Ceia.

### Dashboard

- Confirmar os componentes TMB, NEAT, musculação, cardio e ETA.
- Confirmar o GET e a faixa estimada.
- Confirmar consumo do dia, balanço e média de 7 dias.
- Confirmar alertas de baixa intensidade, baixo cardio, consumo abaixo da TMB e aderência.

### Simulador

- Confirmar que todos os treinos registrados são incluídos.
- Adicionar musculação e cardio extras.
- Alterar o consumo da dieta.
- Confirmar que o GET simulado aumenta com treino extra.
- Confirmar que a curva é diária e recalcula TMB/NEAT/treino.
- Confirmar que os registros do banco não são alterados.
- Testar meta inatingível e verificar peso de equilíbrio.

## 4. Validação do banco

Executar duas vezes:

```powershell
python database\init_db.py
```

Confirmar que a segunda execução não duplica os seeds:

- `ref_neat`: 4 registros;
- `ref_cardio_met`: 7 registros;
- `ref_musculacao`: 4 registros;
- `ref_idade_metabolica`: 12 registros.

Confirmar também:

- Exclusão de usuário remove avaliações, dieta, treinos e metas;
- Exclusão de nível NEAT deixa `neat_id` nulo;
- `treinos_musculacao` não permite duplicar usuário/dia;
- `treinos_cardio` permite múltiplos registros por dia;
- Datas e dias da semana são validados pelo schema.

## 5. Critérios de aceite

- Todos os testes automatizados passam.
- A aplicação abre com PostgreSQL configurado.
- Não há erro ao alternar entre as cinco abas.
- Os cálculos exibidos são coerentes com os testes.
- O simulador não altera dados persistidos.
- Não há credenciais reais no repositório.
