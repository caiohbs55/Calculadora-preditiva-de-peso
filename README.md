# Calculadora Preditiva de Calorias

Aplicativo desktop para Windows desenvolvido com Python, Flet e PostgreSQL. O sistema registra usuários, avaliações físicas, treinos, refeições e metas; calcula o gasto energético diário; monta um dashboard; e simula a evolução do peso sem alterar os dados salvos.

## Funcionalidades implementadas

- Seleção de usuário no cabeçalho e cadastro/atualização de perfil na tela **Avaliação**.
- Avaliação física com peso, percentual de gordura, massa magra/gorda, método de composição e observações.
- Musculação por dia da semana, com um registro por usuário/dia.
- Cardio por dia da semana, com múltiplos registros por dia.
- Cardio por duração/intensidade ou por calorias diretas.
- Dieta por refeição, com calorias diretas ou macronutrientes.
- Cálculo de TMB, NEAT, gasto de treino, ETA, GET e faixa estimada.
- Planejamento de meta com semáforo de saúde e projeção dinâmica.
- Simulação de treino extra e ajuste calórico sem persistência.
- Dashboard com distribuição do GET, dieta, meta e diagnóstico de pontos fracos.
- Tema claro/noturno e interface em português.

## Arquitetura

```text
main.py                 Ponto de entrada Flet e navegação
core/
  calculos.py           Fórmulas puras
  previsao.py           Trajetória, meta e semáforo
  diagnostico.py        Distribuição do GET e pontos fracos
  servico.py            Integração entre banco e regras
database/
  schema.sql            Estrutura, restrições e seeds
  connection.py         Conexão PostgreSQL via .env
  queries.py            Consultas e operações CRUD
  init_db.py            Aplicação idempotente do schema
ui/
  avaliacao.py          Cadastro do usuário e avaliação
  treinos.py            Musculação e cardio
  dieta.py              Refeições e macros
  dashboard.py          Painel analítico
  simulador.py          Cenários "e se?"
tests/                  Testes unitários com unittest
```

## Requisitos

- Windows 10/11
- Python 3.10 ou superior
- PostgreSQL 12 ou superior
- Dependências em `requirements.txt`:
  - `flet`
  - `psycopg2-binary`
  - `python-dotenv`
  - `pyinstaller`

## Instalação

### 1. Criar o ambiente virtual

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 2. Criar o banco

No PostgreSQL, execute o conteúdo de `database/CREATE DATABASE calorias_db;.sql` para criar o banco `calorias_db`. Depois, configure o `.env` na raiz:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=calorias_db
DB_USER=postgres
DB_PASSWORD=sua_senha
```

### 3. Aplicar o schema

Com o ambiente virtual ativo:

```powershell
python database\init_db.py
```

O script lê `database/schema.sql`, cria ou atualiza as tabelas e aplica os dados de referência. Pode ser executado várias vezes.

Também é possível testar a conexão:

```powershell
python database\connection.py
```

## Executar

```powershell
.\venv\Scripts\Activate.ps1
flet run -d main.py
```

O parâmetro `-d` ativa o recarregamento automático durante o desenvolvimento.

## Testes

```powershell
python -m unittest discover -s tests -v
```

Os testes cobrem cálculos, previsão, diagnóstico e coerência do schema. Alguns cenários de banco e interface exigem PostgreSQL e validação manual.

## Empacotamento

```powershell
flet pack main.py --name "CalculadoraCalorias"
```

O `.env` deve existir no ambiente de execução e não deve ser enviado ao controle de versão.

## Limitações atuais

- A aplicação depende de PostgreSQL; não usa SQLite.
- O usuário precisa estar selecionado para acessar as telas que persistem dados.
- A idade metabólica é apenas uma estimativa ilustrativa.
- A calibração empírica do GET é um fator por usuário armazenado no banco.
- O simulador não persiste cenários extras.
- A documentação de regras deve ser consultada junto com o código, pois os cálculos têm validações próprias.
