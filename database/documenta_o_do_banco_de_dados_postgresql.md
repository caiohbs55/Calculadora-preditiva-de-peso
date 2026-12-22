# Documentação do Banco de Dados — Calculadora Preditiva de Calorias

Este documento descreve a arquitetura, o Modelo Entidade-Relacionamento (MER), o mapeamento relacional, o dicionário de dados e as regras de integridade do banco de dados **PostgreSQL** (`calorias_db`).

---

## 1. Arquitetura Geral

O banco de dados é dividido em dois grandes grupos lógicos:

1. **Tabelas de Referência (`ref_*`):** Armazenam os coeficientes fixos definidos nas Regras de Negócio (NEAT, METs de cardio, categorias de musculação e âncoras de idade metabólica). São populadas automaticamente na criação do banco (*seed*) e alimentam os menus da interface e os cálculos do motor em Python.
2. **Tabelas Operacionais (Dados do Usuário):** Armazenam o perfil do usuário e todo o histórico diário de avaliações físicas, refeições da dieta, treinos (musculação e cardio) e metas de peso.

---

## 2. Modelo Entidade-Relacionamento (MER)

![Diagrama MER - Calculadora Preditiva de Calorias](database.drawio.png)



---

## 3. Mapeamento Relacional

Abaixo está o mapeamento lógico das entidades e relacionamentos para o modelo relacional.
**Legenda:** **PK** = Chave Primária (`<u>sublinhado</u>`), **FK** = Chave Estrangeira (*itálico*), **UK** = Chave Única.

### 3.1. Tabelas de Referência (`ref_*`)

* **ref_neat** (<u>id</u>, nivel *(UK)*, descricao, multiplicador)
  * `multiplicador` armazenado como fator aditivo NEAT (`0,20` a `0,50`)
* **ref_cardio_met** (<u>id</u>, modalidade *(UK)*, met_min, met_max, observacao)
* **ref_musculacao_coef** (<u>id</u>, categoria *(UK)*, met_base_min, met_base_max, kcal_por_serie_min, kcal_por_serie_max)
* **ref_exercicios_musculacao** (<u>id</u>, nome *(UK)*, regiao, *categoria_id*, observacao)
  * *categoria_id* referencia **ref_musculacao_coef** (id)
* **ref_idade_metabolica** (<u>id</u>, sexo *(UK)*, idade *(UK)*, tmb_media_kcal)

### 3.2. Tabelas Operacionais (Dados do Usuário)

* **usuarios** (<u>id</u>, nome, sexo, data_nascimento, altura_cm, *neat_id*, criado_em)
  * *neat_id* referencia **ref_neat** (id)

* **avaliacoes_fisicas** (<u>id</u>, *usuario_id*, data_avaliacao, peso_kg, percentual_gordura, massa_magra_kg, massa_gorda_kg, tmb_calculada, formula_utilizada, idade_metabolica, observacoes, criado_em)
  * *usuario_id* referencia **usuarios** (id) `ON DELETE CASCADE`

* **dieta_refeicoes** (<u>id</u>, *usuario_id*, data_registro, tipo_refeicao, descricao, calorias_kcal, proteinas_g, carboidratos_g, gorduras_g, criado_em)
  * *usuario_id* referencia **usuarios** (id) `ON DELETE CASCADE`

* **treinos_musculacao** (<u>id</u>, *usuario_id*, data_treino, nome_treino, duracao_min, intensidade, calorias_gastas, observacoes, criado_em)
  * *usuario_id* referencia **usuarios** (id) `ON DELETE CASCADE`

* **treino_exercicios** (<u>id</u>, *treino_id*, *exercicio_id*, *categoria_id*, nome_exercicio, series, repeticoes, carga_kg, intensidade, tonelagem_kg, calorias_estimadas)
  * *treino_id* referencia **treinos_musculacao** (id) `ON DELETE CASCADE`
  * *exercicio_id* referencia **ref_exercicios_musculacao** (id)
  * *categoria_id* referencia **ref_musculacao_coef** (id)

* **treinos_cardio** (<u>id</u>, *usuario_id*, *cardio_met_id*, data_treino, duracao_min, intensidade, met_calculado, calorias_gastas, observacoes, criado_em)
  * *usuario_id* referencia **usuarios** (id) `ON DELETE CASCADE`
  * *cardio_met_id* referencia **ref_cardio_met** (id)

* **metas_peso** (<u>id</u>, *usuario_id*, peso_inicial_kg, peso_alvo_kg, data_inicio, data_alvo, ritmo_semanal_kg, deficit_superavit_diario, status_saude, ativa, criado_em)
  * *usuario_id* referencia **usuarios** (id) `ON DELETE CASCADE`

### 3.3. Resumo das Cardinalidades

| Relacionamento | Cardinalidade | Regra de Negócio |
| :--- | :---: | :--- |
| `ref_neat` → `usuarios` | **1 : N** | Cada usuário possui 1 nível de NEAT ativo; um nível pode atender vários usuários. |
| `usuarios` → `avaliacoes_fisicas` | **1 : N** | Um usuário registra múltiplas avaliações ao longo do tempo. |
| `usuarios` → `dieta_refeicoes` | **1 : N** | Um usuário registra múltiplas refeições diárias. |
| `usuarios` → `treinos_musculacao` | **1 : N** | Um usuário realiza várias sessões de musculação. |
| `treinos_musculacao` → `treino_exercicios` | **1 : N** | Cada sessão de musculação contém 1 ou mais exercícios detalhados. |
| `ref_musculacao_coef` → `treino_exercicios` | **1 : N** | Cada exercício pertence a 1 categoria fixa (*Multiarticular* ou *Isolador*). |
| `ref_musculacao_coef` → `ref_exercicios_musculacao` | **1 : N** | Cada exercício de referência pertence a 1 categoria fixa. |
| `ref_exercicios_musculacao` → `treino_exercicios` | **1 : N** | Um exercício de referência pode ser usado em vários treinos. |
| `usuarios` → `treinos_cardio` | **1 : N** | Um usuário realiza várias sessões de cardio. |
| `ref_cardio_met` → `treinos_cardio` | **1 : N** | Cada sessão de cardio referencia 1 modalidade da tabela de METs. |
| `usuarios` → `metas_peso` | **1 : N** | Um usuário pode manter histórico de metas, com uma marcada como `ativa = TRUE`. |
| `ref_idade_metabolica` ⇢ `avaliacoes_fisicas` | **Consulta Lógica** | Sem chave estrangeira física; consultada pelo Python por `sexo` e `tmb_calculada`. |

---

## 4. Integridade e Performance

* **Validações (`CHECK`):** O próprio PostgreSQL impede dados inconsistentes, como intensidade fora do intervalo $1\text{ a }10$, pesos negativos, durações zeradas ou `data_alvo` anterior à `data_inicio`.
* **Coluna Calculada:** Em `treino_exercicios`, a coluna `tonelagem_kg` é gerada automaticamente pelo banco (`series * repeticoes * carga_kg`).
* **Exclusão em Cascata (`ON DELETE CASCADE`):** Ao remover um usuário ou uma sessão de treino, todos os registros filhos vinculados são removidos automaticamente.
* **Índices Criados:**
  * `idx_avaliacoes_usuario_data`
  * `idx_dieta_usuario_data`
  * `idx_musculacao_usuario_data`
  * `idx_cardio_usuario_data`
  * `idx_metas_usuario_ativa`

---

## 5. Como Criar e Atualizar o Banco no VS Code

1. Abra a extensão **PostgreSQL da Microsoft** no VS Code e conecte-se ao PostgreSQL (`localhost:5432`).
2. Crie o banco de dados com o nome **`calorias_db`**.
3. Abra o arquivo `database/schema.sql`, selecione o banco `calorias_db` e execute o script completo.
4. O script é **idempotente** (`CREATE TABLE IF NOT EXISTS`, `ALTER ... IF NOT EXISTS` e `ON CONFLICT DO UPDATE`), podendo ser executado novamente para atualizar os coeficientes fixos.