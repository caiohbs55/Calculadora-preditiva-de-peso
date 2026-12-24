-- =========================================================
-- 1. TABELAS DE REFERÊNCIA
-- =========================================================

CREATE TABLE IF NOT EXISTS ref_neat (
    id SERIAL PRIMARY KEY,
    nivel VARCHAR(50) NOT NULL UNIQUE,
    descricao TEXT,
    multiplicador NUMERIC(4,2) NOT NULL CHECK (multiplicador >= 0.05 AND multiplicador <= 0.50)
);

-- Atualiza a faixa de NEAT em bancos já existentes (valores reduzidos para a nova modelagem)
ALTER TABLE ref_neat
    DROP CONSTRAINT IF EXISTS ref_neat_multiplicador_check;

ALTER TABLE ref_neat
    ADD CONSTRAINT ref_neat_multiplicador_check
    CHECK (multiplicador >= 0.05 AND multiplicador <= 0.50);

CREATE TABLE IF NOT EXISTS ref_cardio_met (
    id SERIAL PRIMARY KEY,
    modalidade VARCHAR(60) NOT NULL UNIQUE,
    met_min NUMERIC(4,2) NOT NULL CHECK (met_min > 0),       -- Intensidade 1
    met_max NUMERIC(4,2) NOT NULL CHECK (met_max >= met_min), -- Intensidade 10
    observacao TEXT
);

CREATE TABLE IF NOT EXISTS ref_musculacao (
    id SERIAL PRIMARY KEY,
    categoria VARCHAR(50) NOT NULL UNIQUE, -- Grupo treinado (Inferiores, Superiores, Full Body, etc.)
    met_base_min NUMERIC(4,2) NOT NULL CHECK (met_base_min > 0),
    met_base_max NUMERIC(4,2) NOT NULL CHECK (met_base_max >= met_base_min)
);

CREATE TABLE IF NOT EXISTS ref_idade_metabolica (
    id SERIAL PRIMARY KEY,
    sexo CHAR(1) NOT NULL CHECK (sexo IN ('M', 'F')),
    idade INT NOT NULL CHECK (idade BETWEEN 15 AND 90),
    tmb_media_kcal NUMERIC(7,2) NOT NULL,
    UNIQUE (sexo, idade)
);

-- =========================================================
-- 2. USUÁRIO, COMPOSIÇÃO CORPORAL E DIETA
-- =========================================================

CREATE TABLE IF NOT EXISTS usuarios (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(120) NOT NULL,
    sexo CHAR(1) NOT NULL CHECK (sexo IN ('M', 'F')),
    data_nascimento DATE NOT NULL,
    altura_cm NUMERIC(5,2) NOT NULL CHECK (altura_cm BETWEEN 100 AND 250),
    neat_id INT REFERENCES ref_neat(id) ON DELETE SET NULL,
    passos_diarios_medio INT CHECK (passos_diarios_medio >= 0),
    gestante_lactante BOOLEAN NOT NULL DEFAULT FALSE,
    fator_calibracao_get NUMERIC(5,3) NOT NULL DEFAULT 1.000 CHECK (fator_calibracao_get > 0),
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS avaliacoes_fisicas (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    data_avaliacao DATE NOT NULL DEFAULT CURRENT_DATE,
    peso_kg NUMERIC(5,2) NOT NULL CHECK (peso_kg BETWEEN 30 AND 300),
    percentual_gordura NUMERIC(5,2) CHECK (percentual_gordura BETWEEN 2 AND 70),
    metodo_composicao VARCHAR(30), -- 'DEXA', 'Dobras Cutâneas', 'Bioimpedância', 'Outro'
    massa_magra_kg NUMERIC(5,2) CHECK (massa_magra_kg >= 0),
    massa_gorda_kg NUMERIC(5,2) CHECK (massa_gorda_kg >= 0),
    tmb_calculada NUMERIC(7,2),
    formula_utilizada VARCHAR(30), -- 'Katch-McArdle' ou 'Mifflin-St Jeor'
    idade_metabolica INT,
    observacoes TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        massa_magra_kg IS NULL
        OR massa_gorda_kg IS NULL
        OR (massa_magra_kg + massa_gorda_kg) <= peso_kg
    )
);

CREATE TABLE IF NOT EXISTS dieta_refeicoes (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    data_registro DATE NOT NULL DEFAULT CURRENT_DATE,
    tipo_refeicao VARCHAR(40) NOT NULL CHECK (tipo_refeicao IN ('Café da manhã', 'Almoço', 'Lanche', 'Jantar', 'Ceia')),
    descricao VARCHAR(200),
    calorias_kcal NUMERIC(7,2) NOT NULL CHECK (calorias_kcal >= 0),
    proteinas_g NUMERIC(6,2) DEFAULT 0 CHECK (proteinas_g >= 0),
    carboidratos_g NUMERIC(6,2) DEFAULT 0 CHECK (carboidratos_g >= 0),
    gorduras_g NUMERIC(6,2) DEFAULT 0 CHECK (gorduras_g >= 0),
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Normaliza bases antigas e garante a lista completa de tipos de refeição (inclui Ceia)
ALTER TABLE dieta_refeicoes
    DROP CONSTRAINT IF EXISTS dieta_refeicoes_tipo_refeicao_check;

UPDATE dieta_refeicoes
SET tipo_refeicao = 'Café da manhã'
WHERE tipo_refeicao = 'Café da Manhã';

ALTER TABLE dieta_refeicoes
    ADD CONSTRAINT dieta_refeicoes_tipo_refeicao_check
    CHECK (tipo_refeicao IN ('Café da manhã', 'Almoço', 'Lanche', 'Jantar', 'Ceia'));

-- =========================================================
-- 3. TREINOS (MUSCULAÇÃO E CARDIO)
-- =========================================================

-- Sessão de musculação (máximo 1 registro por dia da semana por usuário)
CREATE TABLE IF NOT EXISTS treinos_musculacao (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    dia_semana VARCHAR(15) NOT NULL CHECK (dia_semana IN ('Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo')),
    musculacao_id INT NOT NULL REFERENCES ref_musculacao(id),
    duracao_min INT NOT NULL CHECK (duracao_min > 0),
    intensidade INT NOT NULL CHECK (intensidade BETWEEN 1 AND 10),
    calorias_gastas NUMERIC(7,2) DEFAULT 0 CHECK (calorias_gastas >= 0),
    observacoes TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (usuario_id, dia_semana)
);

-- Sessão de cardio (permite múltiplos registros no mesmo dia da semana)
CREATE TABLE IF NOT EXISTS treinos_cardio (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    cardio_met_id INT NOT NULL REFERENCES ref_cardio_met(id),
    dia_semana VARCHAR(15) NOT NULL CHECK (dia_semana IN ('Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo')),
    duracao_min INT CHECK (duracao_min > 0),
    intensidade INT CHECK (intensidade BETWEEN 1 AND 10),
    met_calculado NUMERIC(4,2),
    calorias_informadas BOOLEAN NOT NULL DEFAULT FALSE,
    calorias_gastas NUMERIC(7,2) DEFAULT 0 CHECK (calorias_gastas >= 0),
    observacoes TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (
        calorias_informadas = TRUE
        OR (duracao_min IS NOT NULL AND intensidade IS NOT NULL)
    )
);

-- Garante a regra também em bancos criados antes desta restrição existir
ALTER TABLE treinos_cardio
    DROP CONSTRAINT IF EXISTS treinos_cardio_check;

ALTER TABLE treinos_cardio
    ADD CONSTRAINT treinos_cardio_check
    CHECK (
        calorias_informadas = TRUE
        OR (duracao_min IS NOT NULL AND intensidade IS NOT NULL)
    );

-- =========================================================
-- 4. METAS DE PESO E PREVISÕES
-- =========================================================

CREATE TABLE IF NOT EXISTS metas_peso (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    peso_inicial_kg NUMERIC(5,2) NOT NULL CHECK (peso_inicial_kg BETWEEN 30 AND 300),
    peso_alvo_kg NUMERIC(5,2) NOT NULL CHECK (peso_alvo_kg BETWEEN 30 AND 300),
    data_inicio DATE NOT NULL DEFAULT CURRENT_DATE,
    data_alvo DATE NOT NULL CHECK (data_alvo > data_inicio),
    ritmo_semanal_kg NUMERIC(4,2),
    ritmo_semanal_pct NUMERIC(5,2),
    deficit_superavit_diario NUMERIC(7,2),
    consumo_alvo_kcal NUMERIC(7,2),
    status_saude VARCHAR(20) CHECK (status_saude IN ('Saudavel', 'Alerta', 'Risco')),
    ativa BOOLEAN DEFAULT TRUE,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================================================
-- 5. ÍNDICES PARA PERFORMANCE DO DASHBOARD
-- =========================================================

CREATE INDEX IF NOT EXISTS idx_avaliacoes_usuario_data ON avaliacoes_fisicas(usuario_id, data_avaliacao DESC);
CREATE INDEX IF NOT EXISTS idx_dieta_usuario_data ON dieta_refeicoes(usuario_id, data_registro DESC);
CREATE INDEX IF NOT EXISTS idx_musculacao_usuario_dia ON treinos_musculacao(usuario_id, dia_semana);
CREATE INDEX IF NOT EXISTS idx_cardio_usuario_dia ON treinos_cardio(usuario_id, dia_semana);
CREATE INDEX IF NOT EXISTS idx_metas_usuario_ativa ON metas_peso(usuario_id, ativa);

-- =========================================================
-- 6. INSERTS DE DADOS DE REFERÊNCIA (SEED)
-- =========================================================

INSERT INTO ref_neat (nivel, descricao, multiplicador) VALUES
    ('Sedentário', 'Trabalho de escritório / pouca movimentação fora do treino', 0.10),
    ('Levemente Ativo', 'Caminhadas leves ou atividades domésticas ocasionais', 0.12),
    ('Moderadamente Ativo', 'Rotina em pé ou movimentação frequente ao longo do dia', 0.14),
    ('Muito Ativo', 'Trabalho físico intenso ou alto volume diário de passos', 0.16)
ON CONFLICT (nivel) DO UPDATE SET
    descricao = EXCLUDED.descricao,
    multiplicador = EXCLUDED.multiplicador;

INSERT INTO ref_cardio_met (modalidade, met_min, met_max, observacao) VALUES
    ('Caminhada', 2.50, 5.50, 'Caminhada leve a rápida em terreno plano'),
    ('Caminhada Inclinada', 5.00, 8.50, 'Caminhada em esteira com inclinação'),
    ('Bicicleta Ergométrica', 4.00, 10.00, 'Esforço leve a vigoroso em bicicleta'),
    ('Elíptico (Transport)', 3.50, 8.00, 'Treino aeróbico contínuo no elíptico'),
    ('Simulador de Escada', 6.00, 10.50, 'Subida contínua em simulador de escada'),
    ('Corrida', 6.00, 12.50, 'Trote leve a corrida intensa'),
    ('Natação', 4.50, 10.00, 'Nado recreativo a ritmo vigoroso')
ON CONFLICT (modalidade) DO UPDATE SET
    met_min = EXCLUDED.met_min,
    met_max = EXCLUDED.met_max,
    observacao = EXCLUDED.observacao;

INSERT INTO ref_musculacao (categoria, met_base_min, met_base_max) VALUES
    ('Inferiores / Pernas', 3.50, 6.00),
    ('Corpo Inteiro (Full Body)', 3.50, 6.00),
    ('Superiores / Costas / Peito', 3.00, 5.50),
    ('Ombros / Braços / Abdômen', 2.80, 5.00)
ON CONFLICT (categoria) DO UPDATE SET
    met_base_min = EXCLUDED.met_base_min,
    met_base_max = EXCLUDED.met_base_max;

INSERT INTO ref_idade_metabolica (sexo, idade, tmb_media_kcal) VALUES
    ('M', 20, 1780.00),
    ('M', 30, 1720.00),
    ('M', 40, 1660.00),
    ('M', 50, 1590.00),
    ('M', 60, 1510.00),
    ('M', 70, 1430.00),
    ('F', 20, 1420.00),
    ('F', 30, 1370.00),
    ('F', 40, 1320.00),
    ('F', 50, 1260.00),
    ('F', 60, 1200.00),
    ('F', 70, 1140.00)
ON CONFLICT (sexo, idade) DO UPDATE SET
    tmb_media_kcal = EXCLUDED.tmb_media_kcal;