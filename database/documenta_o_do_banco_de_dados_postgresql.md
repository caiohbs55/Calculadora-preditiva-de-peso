# Documentação do Banco de Dados — Calculadora Preditiva de Calorias

Este documento descreve o banco PostgreSQL definido pelos arquivos da pasta `database/`.

## 1. Arquivos utilizados

| Arquivo | Função |
| :--- | :--- |
| `CREATE DATABASE calorias_db;.sql` | Cria o banco `calorias_db`. |
| `schema.sql` | Cria as tabelas, restrições e índices do banco. |
| `connection.py` | Abre conexões PostgreSQL usando variáveis de ambiente. |
| `queries.py` | Executa consultas e operações CRUD. |
| `database.drawio.png` | Diagrama visual do banco. |

O `schema.sql` atual não contém comandos `INSERT` para carregar dados iniciais. As tabelas de referência precisam ser preenchidas antes de usar os menus do aplicativo.

---

## 2. Banco e conexão

O banco esperado é `calorias_db`, na porta padrão `5432`.

O `connection.py` lê estas variáveis do arquivo `.env`:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=calorias_db
DB_USER=postgres
DB_PASSWORD=sua_senha
```

Os padrões usados pelo código são:

- Host: `localhost`
- Porta: `5432`
- Banco: `calorias_db`
- Usuário: `postgres`
- Senha: vazia, caso não seja informada

`get_cursor(commit=False)` é usado para consultas; `commit=True` é usado para inserir, atualizar ou remover dados. Em caso de erro, a transação é revertida.

---

## 3. Modelo lógico e relacional

### 3.1. Modelo lógico

O banco possui quatro tabelas de referência e cinco tabelas operacionais.

```text
ref_neat 1 ─── N usuarios
ref_musculacao 1 ─── N treinos_musculacao
ref_cardio_met 1 ─── N treinos_cardio
ref_idade_metabolica ── consulta lógica por sexo e idade

usuarios 1 ─── N avaliacoes_fisicas
usuarios 1 ─── N dieta_refeicoes
usuarios 1 ─── N treinos_musculacao
usuarios 1 ─── N treinos_cardio
usuarios 1 ─── N metas_peso
```

`ref_idade_metabolica` não possui chave estrangeira para `avaliacoes_fisicas`; a consulta é feita pelo Python usando sexo e idade.

---

### 3.2. Modelo relacional

O diagrama abaixo representa as tabelas, chaves primárias, chaves estrangeiras e restrições presentes no `schema.sql`.

![Modelo Relacional — Calculadora Preditiva de Calorias](database.drawio.png)

### 3.3. Mapeamento relacional

| Relação | Chave primária | Chaves estrangeiras | Restrições relevantes |
| :--- | :--- | :--- | :--- |
| `ref_neat` | `id` | — | `nivel` único; `multiplicador` entre `0,20` e `0,50`. |
| `ref_cardio_met` | `id` | — | `modalidade` única; `met_max >= met_min`. |
| `ref_musculacao` | `id` | — | `categoria` única; limites MET e kcal válidos. |
| `ref_idade_metabolica` | `id` | — | `sexo` em `M/F`; `idade` entre `15` e `90`; (`sexo`, `idade`) único. |
| `usuarios` | `id` | `neat_id -> ref_neat(id)` | `sexo` em `M/F`; altura entre `100` e `250`; FK com `ON DELETE SET NULL`. |
| `avaliacoes_fisicas` | `id` | `usuario_id -> usuarios(id)` | Peso entre `30` e `300`; massas não negativas; soma das massas não pode exceder o peso; FK com `ON DELETE CASCADE`. |
| `dieta_refeicoes` | `id` | `usuario_id -> usuarios(id)` | Tipo restrito a quatro valores; calorias e macros não negativos; FK com `ON DELETE CASCADE`. |
| `treinos_musculacao` | `id` | `usuario_id -> usuarios(id)`; `musculacao_id -> ref_musculacao(id)` | Dia válido; duração positiva; intensidade entre `1` e `10`; FK de usuário com `ON DELETE CASCADE`. |
| `treinos_cardio` | `id` | `usuario_id -> usuarios(id)`; `cardio_met_id -> ref_cardio_met(id)` | Dia válido; duração positiva; intensidade entre `1` e `10`; FK de usuário com `ON DELETE CASCADE`. |
| `metas_peso` | `id` | `usuario_id -> usuarios(id)` | Pesos entre `30` e `300`; `data_alvo > data_inicio`; status limitado; FK com `ON DELETE CASCADE`. |

As relações entre tabelas operacionais e usuários são `1:N`:

```text
usuarios (1) ─── (N) avaliacoes_fisicas
usuarios (1) ─── (N) dieta_refeicoes
usuarios (1) ─── (N) treinos_musculacao
usuarios (1) ─── (N) treinos_cardio
usuarios (1) ─── (N) metas_peso
```

As relações das referências são:

```text
ref_neat (1) ─── (N) usuarios
ref_musculacao (1) ─── (N) treinos_musculacao
ref_cardio_met (1) ─── (N) treinos_cardio
```

---

## 4. Tabelas de referência

### 4.1. `ref_neat`

Armazena os fatores aditivos de atividade não relacionada ao exercício.

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `nivel` | `VARCHAR(50)` | Obrigatório e único. |
| `descricao` | `TEXT` | Texto opcional. |
| `multiplicador` | `NUMERIC(4,2)` | Obrigatório; entre `0,20` e `0,50`. |

### 4.2. `ref_cardio_met`

Armazena os limites de MET para intensidade `1` e `10`.

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `modalidade` | `VARCHAR(60)` | Obrigatório e único. |
| `met_min` | `NUMERIC(4,2)` | Obrigatório; maior que zero. |
| `met_max` | `NUMERIC(4,2)` | Obrigatório; maior ou igual a `met_min`. |
| `observacao` | `TEXT` | Texto opcional. |

### 4.3. `ref_musculacao`

Armazena os coeficientes de musculação por categoria.

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `categoria` | `VARCHAR(50)` | Obrigatório e único. |
| `met_base_min` | `NUMERIC(4,2)` | Obrigatório; maior que zero. |
| `met_base_max` | `NUMERIC(4,2)` | Obrigatório; maior ou igual a `met_base_min`. |
| `kcal_por_serie_min` | `NUMERIC(5,2)` | Obrigatório; maior que zero. |
| `kcal_por_serie_max` | `NUMERIC(5,2)` | Obrigatório; maior ou igual a `kcal_por_serie_min`. |

### 4.4. `ref_idade_metabolica`

Armazena referências de TMB média por sexo e idade.

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `sexo` | `CHAR(1)` | Apenas `M` ou `F`. |
| `idade` | `INT` | Entre `15` e `90`. |
| `tmb_media_kcal` | `NUMERIC(7,2)` | Obrigatório. |

Existe uma chave única composta por (`sexo`, `idade`).

---

## 5. Tabelas operacionais

### 5.1. `usuarios`

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `nome` | `VARCHAR(120)` | Obrigatório. |
| `sexo` | `CHAR(1)` | Apenas `M` ou `F`. |
| `data_nascimento` | `DATE` | Obrigatório. |
| `altura_cm` | `NUMERIC(5,2)` | Entre `100` e `250`. |
| `neat_id` | `INT` | FK para `ref_neat(id)`; pode ser nulo. |
| `criado_em` | `TIMESTAMP` | Valor padrão: horário atual. |

Ao excluir um nível NEAT, `neat_id` é alterado para `NULL` (`ON DELETE SET NULL`).

### 5.2. `avaliacoes_fisicas`

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `usuario_id` | `INT` | FK obrigatória para `usuarios(id)`. |
| `data_avaliacao` | `DATE` | Valor padrão: data atual. |
| `peso_kg` | `NUMERIC(5,2)` | Entre `30` e `300`. |
| `massa_magra_kg` | `NUMERIC(5,2)` | Pode ser nulo; não pode ser negativo. |
| `massa_gorda_kg` | `NUMERIC(5,2)` | Pode ser nulo; não pode ser negativo. |
| `tmb_calculada` | `NUMERIC(7,2)` | Pode ser nulo. |
| `formula_utilizada` | `VARCHAR(30)` | Fórmula usada pelo cálculo. |
| `idade_metabolica` | `INT` | Pode ser nulo. |
| `observacoes` | `TEXT` | Pode ser nulo. |
| `criado_em` | `TIMESTAMP` | Valor padrão: horário atual. |

Restrição adicional:

```sql
massa_magra_kg IS NULL
OR massa_gorda_kg IS NULL
OR (massa_magra_kg + massa_gorda_kg) <= peso_kg
```

Isso impede que massa magra e massa gorda juntas ultrapassem o peso informado.

### 5.3. `dieta_refeicoes`

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `usuario_id` | `INT` | FK obrigatória para `usuarios(id)`. |
| `data_registro` | `DATE` | Valor padrão: data atual. |
| `tipo_refeicao` | `VARCHAR(40)` | `Café da Manhã`, `Almoço`, `Jantar` ou `Lanche`. |
| `descricao` | `VARCHAR(200)` | Pode ser nula. |
| `calorias_kcal` | `NUMERIC(7,2)` | Obrigatório; maior ou igual a zero. |
| `proteinas_g` | `NUMERIC(6,2)` | Padrão `0`; não negativo. |
| `carboidratos_g` | `NUMERIC(6,2)` | Padrão `0`; não negativo. |
| `gorduras_g` | `NUMERIC(6,2)` | Padrão `0`; não negativo. |
| `criado_em` | `TIMESTAMP` | Valor padrão: horário atual. |

### 5.4. `treinos_musculacao`

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `usuario_id` | `INT` | FK obrigatória para `usuarios(id)`. |
| `dia_semana` | `VARCHAR(15)` | Um dos sete dias da semana. |
| `musculacao_id` | `INT` | FK obrigatória para `ref_musculacao(id)`. |
| `duracao_min` | `INT` | Maior que zero. |
| `intensidade` | `INT` | Entre `1` e `10`. |
| `calorias_gastas` | `NUMERIC(7,2)` | Padrão `0`; não negativo. |
| `observacoes` | `TEXT` | Pode ser nulo. |
| `criado_em` | `TIMESTAMP` | Valor padrão: horário atual. |

### 5.5. `treinos_cardio`

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `usuario_id` | `INT` | FK obrigatória para `usuarios(id)`. |
| `cardio_met_id` | `INT` | FK obrigatória para `ref_cardio_met(id)`. |
| `dia_semana` | `VARCHAR(15)` | Um dos sete dias da semana. |
| `duracao_min` | `INT` | Maior que zero. |
| `intensidade` | `INT` | Entre `1` e `10`. |
| `met_calculado` | `NUMERIC(4,2)` | Pode ser nulo. |
| `calorias_gastas` | `NUMERIC(7,2)` | Padrão `0`; não negativo. |
| `observacoes` | `TEXT` | Pode ser nulo. |
| `criado_em` | `TIMESTAMP` | Valor padrão: horário atual. |

### 5.6. `metas_peso`

| Coluna | Tipo | Regra |
| :--- | :--- | :--- |
| `id` | `SERIAL` | Chave primária. |
| `usuario_id` | `INT` | FK obrigatória para `usuarios(id)`. |
| `peso_inicial_kg` | `NUMERIC(5,2)` | Entre `30` e `300`. |
| `peso_alvo_kg` | `NUMERIC(5,2)` | Entre `30` e `300`. |
| `data_inicio` | `DATE` | Valor padrão: data atual. |
| `data_alvo` | `DATE` | Obrigatório; maior que `data_inicio`. |
| `ritmo_semanal_kg` | `NUMERIC(4,2)` | Pode ser nulo. |
| `deficit_superavit_diario` | `NUMERIC(7,2)` | Pode ser nulo. |
| `status_saude` | `VARCHAR(20)` | `Saudavel`, `Alerta` ou `Risco`. |
| `ativa` | `BOOLEAN` | Padrão `TRUE`. |
| `criado_em` | `TIMESTAMP` | Valor padrão: horário atual. |

---

## 6. Integridade referencial

Todas as tabelas operacionais possuem `usuario_id` com `ON DELETE CASCADE`.

- Ao excluir um usuário, suas avaliações, refeições, treinos e metas são removidos.
- Ao excluir um nível NEAT, o usuário permanece e seu `neat_id` vira `NULL`.
- `treinos_musculacao.musculacao_id` referencia `ref_musculacao`.
- `treinos_cardio.cardio_met_id` referencia `ref_cardio_met`.

O `schema.sql` não cria chaves estrangeiras para a tabela de idade metabólica.

---

## 7. Índices

| Índice | Tabela e colunas |
| :--- | :--- |
| `idx_avaliacoes_usuario_data` | `avaliacoes_fisicas(usuario_id, data_avaliacao DESC)` |
| `idx_dieta_usuario_data` | `dieta_refeicoes(usuario_id, data_registro DESC)` |
| `idx_musculacao_usuario_dia` | `treinos_musculacao(usuario_id, dia_semana)` |
| `idx_cardio_usuario_dia` | `treinos_cardio(usuario_id, dia_semana)` |
| `idx_metas_usuario_ativa` | `metas_peso(usuario_id, ativa)` |

---

## 8. Operações disponíveis em `queries.py`

| Grupo | Funções |
| :--- | :--- |
| Referências | `listar_niveis_neat`, `listar_modalidades_cardio`, `listar_categorias_musculacao`, `listar_referencia_idade_metabolica` |
| Usuários | `criar_usuario`, `buscar_usuario`, `listar_usuarios`, `atualizar_neat_usuario` |
| Avaliações | `salvar_avaliacao`, `buscar_ultima_avaliacao`, `listar_avaliacoes` |
| Dieta | `salvar_refeicao`, `listar_refeicoes_por_data`, `resumo_dieta_dia`, `listar_consumos_diarios`, `deletar_refeicao` |
| Musculação | `salvar_treino_musculacao`, `listar_treinos_musculacao` |
| Cardio | `salvar_treino_cardio`, `listar_treinos_cardio` |
| Gastos acumulados | `listar_gastos_treino_semana` — soma todos os registros do usuário; não aplica filtro de período |
| Metas | `salvar_meta_peso`, `buscar_meta_ativa` |

---

## 9. Como criar o banco

1. No VS Code, conecte-se ao PostgreSQL com a extensão **PostgreSQL da Microsoft**.
2. Execute o conteúdo de `database/CREATE DATABASE calorias_db;.sql`.
3. Selecione o banco `calorias_db`.
4. Execute todo o `database/schema.sql`.
5. Configure o `.env` na raiz do projeto.
6. Teste a conexão:

```powershell
python database\connection.py
```

O `schema.sql` atual cria somente a estrutura. Os dados das tabelas de referência devem ser inseridos separadamente.

---

## 10. Compatibilidade atual

O `schema.sql` atual usa `ref_musculacao`, enquanto a interface antiga ainda pode mencionar `ref_musculacao_coef`.

O schema atual também usa:

- `dia_semana` nas sessões de treino;
- `musculacao_id` em `treinos_musculacao`;
- `massa_magra_kg` e `massa_gorda_kg` em `avaliacoes_fisicas`;
- nenhuma tabela `treino_exercicios`.

Por isso, esta documentação descreve o estado atual do `schema.sql`, não a estrutura anterior com exercícios detalhados.

A interface atual também ainda chama funções e campos da estrutura anterior, como `listar_exercicios_musculacao`, `exercicio_id`, `data_treino`, `nome_treino` e `treino_exercicios`. Esses itens não existem no `schema.sql` atual e precisam ser alinhados antes do uso completo da interface.
