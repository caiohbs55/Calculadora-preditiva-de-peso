# Calculadora Preditiva de Calorias (Windows Desktop)

Aplicativo desktop para Windows desenvolvido em **Python** com **Flet** e **PostgreSQL**, focado em cálculo de gasto energético diário (GET), controle de dieta, estimativa de idade metabólica, previsão de peso com semáforo de saúde e simulação de treinos com intensidade numérica ($1$ a $10$).

---

## 1. Requisitos do Projeto

### Requisitos Funcionais (RF)
* **RF01 — Avaliação Física:** Cadastrar e atualizar peso, altura, idade, sexo, $\%\text{GC}$ ou massa livre de gordura (opcional) e nível de NEAT.
* **RF02 — Registro de Treinos:** Cadastrar sessões de musculação (exercícios, séries, repetições, carga, tempo e intensidade de $1$ a $10$) e cardio (modalidade, tempo e intensidade de $1$ a $10$).
* **RF03 — Registro de Dieta:** Cadastrar refeições diárias por calorias diretas ou por macronutrientes (proteínas, carboidratos e gorduras).
* **RF04 — Motor Energético:** Calcular TMB, GET, Idade Metabólica e Saldo Calórico Real ($C_{\text{dieta}} - \text{GET}$).
* **RF05 — Previsão e Saúde:** Projetar a dieta alvo para atingir um peso em uma data específica e classificar a meta em Verde, Amarelo ou Vermelho (sugerindo nova data segura quando houver risco).
* **RF06 — Simulador ("E se?"):** Simular a adição de dias de treino e a variação de intensidade ($1$ a $10$) sem sobrescrever os dados salvos.
* **RF07 — Dashboard Analítico:** Exibir gráficos de distribuição do gasto energético, progresso da dieta e diagnóstico automático de pontos fracos.

### Requisitos Não Funcionais (RNF)
* **RNF01:** Rodar nativamente no Windows 10/11 com possibilidade de empacotamento em executável (`.exe`).
* **RNF02:** Persistir todo o histórico em banco de dados relacional **PostgreSQL**.
* **RNF03:** Proteger credenciais do banco de dados em arquivo `.env` local (nunca expostas no código-fonte).

---

## 2. Estrutura de Pastas

```text
calculadora preditiva de calorias/
├── .env                                    # Credenciais do PostgreSQL (uso local)
├── README.md                               # Documentação geral e guia de instalação
├── Regra de Negocio.md                     # Fórmulas e regras do sistema
├── Roteiro de validação.md                 # Casos de teste (QA)
├── main.py                                 # Ponto de entrada do app Flet
├── database/
│   ├── schema.sql                          # Estrutura e dados iniciais do PostgreSQL
│   ├── connection.py                       # Conexão com o PostgreSQL
│   └── queries.py                          # Operações de banco
├── core/
│   ├── calculos.py                         # TMB, GET, Musculação, Cardio, Dieta e Idade Metabólica
│   ├── previsao.py                         # Projeção de peso, semáforo de saúde e simulador
│   └── diagnostico.py                      # Regras de pontos fracos e recomendações
├── ui/                                     # Interface desktop Flet
│   ├── dashboard.py                        # Gráficos, resumo do GET, dieta e alertas
│   ├── avaliacao.py                        # Formulário de avaliação física
│   ├── treinos.py                          # Cadastro de musculação e cardio (intensidade 1-10)
│   ├── dieta.py                            # Cadastro de refeições e macros diários
│   └── simulador.py                        # Metas de peso e sliders de simulação
├── tests/                                  # Testes automatizados
│   ├── test_calculos.py
│   ├── test_previsao.py
│   ├── test_diagnostico.py
│   └── test_schema.py
└── requirements.txt                        # Dependências Python
```

> **Status atual:** O motor de cálculo, previsão, diagnóstico, acesso ao PostgreSQL e interface Flet estão implementados. Execute os testes com `python -m unittest discover -s tests -v`.

---

## 3. Tudo que é Necessário para Funcionar no Seu Notebook

### 3.1. Softwares Instalados no Windows
1. **Python 3.10+:** Baixar em `python.org` (marcar a opção **"Add python.exe to PATH"** na instalação).
2. **PostgreSQL:** Instalado e com o serviço rodando em `localhost` na porta padrão `5432`.
3. **VS Code:** Editor principal do projeto.

### 3.2. Extensões no VS Code (`Ctrl + Shift + X`)
* **Python** *(Microsoft)* — execução e ambiente virtual do projeto.
* **PostgreSQL** *(Microsoft)* — conexão com o servidor, criação do banco e execução dos scripts SQL.

### 3.3. Configuração do Banco com a Extensão PostgreSQL

1. No VS Code, pressione `Ctrl + Shift + P` e execute **`PostgreSQL: Add New Connection`**.
2. Informe:
   * **Host:** `localhost`
   * **Port:** `5432`
   * **Database:** `postgres`
   * **User:** `postgres`
   * **Password:** a senha definida na instalação do PostgreSQL
3. Salve a conexão e confirme que o servidor aparece no painel da extensão PostgreSQL.
4. Abra o arquivo `database/CREATE DATABASE calorias_db;.sql`, selecione a conexão `postgres` e execute o conteúdo. Esse comando cria o banco `calorias_db`.
5. Crie uma nova conexão para o banco `calorias_db` (ou selecione-o no painel, caso já tenha aparecido).
6. Abra `database/schema.sql`, selecione a conexão `calorias_db` e execute o arquivo completo para criar as tabelas e carregar os dados iniciais.

> Se o banco `calorias_db` já existir, pule o passo 4 e execute somente o `schema.sql`.

### 3.4. Configuração do Ambiente Virtual (PowerShell no VS Code)
Abra a pasta do projeto no VS Code, abra o terminal (`Ctrl + '`) e execute:

```powershell
# 1. Liberar execução de scripts no PowerShell (fazer apenas uma vez no notebook)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# 2. Criar o ambiente virtual (se ainda não existir)
python -m venv venv

# 3. Ativar o ambiente virtual (deve aparecer (venv) no início da linha)
.\venv\Scripts\activate
```

### 3.5. Instalação das Bibliotecas Python
Com o `(venv)` ativo, instale todas as dependências de uma vez:

```powershell
pip install -r requirements.txt
```

### 3.6. Configuração do Arquivo `.env`
Crie um arquivo chamado `.env` na raiz do projeto com os dados do seu PostgreSQL:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=calorias_db
DB_USER=postgres
DB_PASSWORD=sua_senha_aqui
```

### 3.7. Como Rodar o Aplicativo no Dia a Dia
Sempre que abrir o projeto para desenvolver:

```powershell
.\venv\Scripts\activate
flet run -d main.py
```
*(O parâmetro `-d` ativa o recarregamento automático: ao salvar qualquer arquivo, a janela do app atualiza sozinha).*

### 3.8. Como Gerar o Executável `.exe` (Final do Projeto)
Quando o aplicativo estiver pronto e validado:

```powershell
flet pack main.py --name "CalculadoraCalorias"
```

---

## 4. Fluxo de Trabalho (Ordem de Desenvolvimento)

1. **Etapa 1 — Banco de Dados (`database/`):** Banco `calorias_db`, scripts SQL, conexão e consultas PostgreSQL.
2. **Etapa 2 — Regras de Negócio (`core/`):** Cálculos, previsão, dieta e diagnóstico alinhados ao `Regra de Negocio.md`.
3. **Etapa 3 — Navegação (`main.py`):** Janela Flet com menu lateral e 5 abas: Dashboard, Avaliação Física, Treinos & Cardio, Dieta e Simulador.
4. **Etapa 4 — Telas de Cadastro (`ui/avaliacao.py`, `ui/treinos.py`, `ui/dieta.py`):** Formulários com intensidade `1–10` e persistência no PostgreSQL.
5. **Etapa 5 — Dashboard e Simulador (`ui/dashboard.py`, `ui/simulador.py`):** Gráficos, diagnóstico e simulação sem alterar o banco.
6. **Etapa 6 — Validação e Empacotamento:** Testes automatizados e comando `flet pack` para gerar o `.exe`.