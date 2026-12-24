# Banco de Dados PostgreSQL

Este documento descreve o modelo implementado por `database/schema.sql`.

## 1. Arquivos

| Arquivo | Responsabilidade |
| --- | --- |
| `CREATE DATABASE calorias_db;.sql` | Cria o banco `calorias_db` |
| `schema.sql` | Tabelas, restrições, índices e seeds |
| `connection.py` | Conexão via variáveis do `.env` |
| `queries.py` | Operações CRUD e consultas |
| `init_db.py` | Aplica `schema.sql` de forma idempotente |
| `database.drawio.png` | Diagrama visual |

## 2. Conexão

O arquivo `.env` deve conter:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=calorias_db
DB_USER=postgres
DB_PASSWORD=sua_senha
```

Os padrões do código são `localhost`, `5432`, `calorias_db`, `postgres` e senha vazia.

`get_cursor(commit=False)` é usado para consultas. `commit=True` é usado para escrita e executa rollback em caso de erro.

## 3. Modelo

```text
ref_neat ─────── usuarios
ref_musculacao ─ treinos_musculacao
ref_cardio_met ─ treinos_cardio

usuarios ─────── avaliacoes_fisicas
usuarios ─────── dieta_refeicoes
usuarios ─────── treinos_musculacao
usuarios ─────── treinos_cardio
usuarios ─────── metas_peso
```

`ref_idade_metabolica` é consultada pelo Python por sexo e idade, sem chave estrangeira.

## 4. Tabelas de referência

### `ref_neat`

- `id`, `nivel`, `descricao`, `multiplicador`.
- `nivel` é único.
- Multiplicador entre 0,05 e 0,50.
- Seeds: Sedentário 0,10; Levemente Ativo 0,12; Moderadamente Ativo 0,14; Muito Ativo 0,16.

### `ref_cardio_met`

- `id`, `modalidade`, `met_min`, `met_max`, `observacao`.
- Modalidade única.
- `met_max >= met_min`.
- Sete modalidades: Caminhada, Caminhada Inclinada, Bicicleta Ergométrica, Elíptico, Simulador de Escada, Corrida e Natação.

### `ref_musculacao`

- `id`, `categoria`, `met_base_min`, `met_base_max`.
- Quatro categorias: Inferiores/Pernas, Corpo Inteiro, Superiores/Costas/Peito e Ombros/Braços/Abdômen.

### `ref_idade_metabolica`

- `id`, `sexo`, `idade`, `tmb_media_kcal`.
- Sexo apenas `M` ou `F`.
- Idade entre 15 e 90.
- Chave única (`sexo`, `idade`).
- Doze âncoras: idades 20, 30, 40, 50, 60 e 70 para cada sexo.

## 5. Tabelas operacionais

### `usuarios`

- Nome, sexo, data de nascimento e altura.
- `neat_id` opcional, com `ON DELETE SET NULL`.
- Passos médios, gestante/lactante e fator de calibração do GET.
- Altura entre 100 e 250 cm.

### `avaliacoes_fisicas`

- Peso, percentual de gordura, método de composição, massa magra/gorda.
- TMB calculada, fórmula usada, idade metabólica e observações.
- Peso entre 30 e 300 kg.
- Gordura entre 2% e 70%.
- Massa magra/gorda não negativas.
- Soma das massas não pode exceder o peso.
- Exclusão do usuário remove a avaliação (`ON DELETE CASCADE`).

### `dieta_refeicoes`

- Data, tipo de refeição, descrição e calorias.
- Proteína, carboidrato e gordura em gramas.
- Tipos: Café da manhã, Almoço, Lanche, Jantar e Ceia.
- Calorias e macros não negativos.

### `treinos_musculacao`

- Usuário, dia da semana, grupo, duração e intensidade.
- Um registro por usuário/dia (`UNIQUE`).
- Intensidade entre 1 e 10.
- Duração positiva.
- Armazena calorias calculadas.

### `treinos_cardio`

- Usuário, modalidade, dia da semana, duração, intensidade e MET.
- Permite múltiplos registros no mesmo dia.
- Pode usar calorias diretas ou duração/intensidade.
- `calorias_informadas = TRUE` ou duração/intensidade presentes.

### `metas_peso`

- Peso inicial, peso alvo, datas, ritmo, déficit/superávit e consumo-alvo.
- Status: `Saudavel`, `Alerta` ou `Risco`.
- Campo `ativa`.
- A data-alvo deve ser posterior à data de início.

## 6. Restrições importantes

- Todos os registros operacionais usam `usuario_id` com `ON DELETE CASCADE`.
- Os dias aceitos são Segunda, Terça, Quarta, Quinta, Sexta, Sábado e Domingo.
- Musculação: chave única (`usuario_id`, `dia_semana`).
- Cardio: múltiplos registros por dia.
- `schema.sql` contém migrações pontuais para bases antigas, como normalização de tipo de refeição e restrição de cardio.

## 7. Índices

- `avaliacoes_fisicas(usuario_id, data_avaliacao DESC)`
- `dieta_refeicoes(usuario_id, data_registro DESC)`
- `treinos_musculacao(usuario_id, dia_semana)`
- `treinos_cardio(usuario_id, dia_semana)`
- `metas_peso(usuario_id, ativa)`

## 8. Operações em `queries.py`

- Referências: NEAT, cardio, musculação e idade metabólica.
- Usuários: criar, atualizar, buscar e listar.
- Avaliações: salvar, buscar última e listar.
- Dieta: salvar, listar por data, resumir, listar consumos e deletar.
- Musculação: salvar com upsert, listar e deletar.
- Cardio: salvar, listar e deletar.
- Gastos: somar treino semanal.
- Metas: salvar e buscar meta ativa.

## 9. Inicialização

```powershell
python database\init_db.py
```

O script:

1. localiza `schema.sql`;
2. abre conexão usando `connection.py`;
3. executa todo o SQL;
4. fecha a conexão;
5. informa sucesso.

`CREATE TABLE IF NOT EXISTS`, `ALTER`, `UPDATE` e `ON CONFLICT DO UPDATE` tornam a aplicação idempotente.

## 10. Compatibilidade

O schema atual não contém tabelas antigas de exercícios individuais. A musculação é registrada por grupo/dia e o cardio por modalidade/dia. A interface usa `core/servico.py`, que converte os registros em gastos semanais e métricas.
