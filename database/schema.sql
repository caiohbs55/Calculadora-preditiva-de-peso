-- =========================================================
-- 1. TABELAS DE REFERÊNCIA
-- =========================================================

CREATE TABLE IF NOT EXISTS ref_neat (
    id SERIAL PRIMARY KEY,
    nivel VARCHAR(50) NOT NULL UNIQUE,
    descricao TEXT,
    multiplicador NUMERIC(4,2) NOT NULL CHECK (multiplicador >= 0.20 AND multiplicador <= 0.50)
);

CREATE TABLE IF NOT EXISTS ref_cardio_met (
    id SERIAL PRIMARY KEY,
    modalidade VARCHAR(60) NOT NULL UNIQUE,
    met_min NUMERIC(4,2) NOT NULL CHECK (met_min > 0),       -- Intensidade 1
    met_max NUMERIC(4,2) NOT NULL CHECK (met_max >= met_min), -- Intensidade 10
    observacao TEXT
);

CREATE TABLE IF NOT EXISTS ref_musculacao (
    id SERIAL PRIMARY KEY,
    categoria VARCHAR(50) NOT NULL UNIQUE, -- Multiarticular, Isolador
    met_base_min NUMERIC(4,2) NOT NULL CHECK (met_base_min > 0),
    met_base_max NUMERIC(4,2) NOT NULL CHECK (met_base_max >= met_base_min),
    kcal_por_serie_min NUMERIC(5,2) NOT NULL CHECK (kcal_por_serie_min > 0),
    kcal_por_serie_max NUMERIC(5,2) NOT NULL CHECK (kcal_por_serie_max >= kcal_por_serie_min)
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
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS avaliacoes_fisicas (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    data_avaliacao DATE NOT NULL DEFAULT CURRENT_DATE,
    peso_kg NUMERIC(5,2) NOT NULL CHECK (peso_kg BETWEEN 30 AND 300),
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
    tipo_refeicao VARCHAR(40) NOT NULL CHECK (tipo_refeicao IN ('Café da Manhã', 'Almoço', 'Jantar', 'Lanche')),
    descricao VARCHAR(200),
    calorias_kcal NUMERIC(7,2) NOT NULL CHECK (calorias_kcal >= 0),
    proteinas_g NUMERIC(6,2) DEFAULT 0 CHECK (proteinas_g >= 0),
    carboidratos_g NUMERIC(6,2) DEFAULT 0 CHECK (carboidratos_g >= 0),
    gorduras_g NUMERIC(6,2) DEFAULT 0 CHECK (gorduras_g >= 0),
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- =========================================================
-- 3. TREINOS (MUSCULAÇÃO E CARDIO)
-- =========================================================

-- Sessão de musculação
CREATE TABLE IF NOT EXISTS treinos_musculacao (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    dia_semana VARCHAR(15) NOT NULL CHECK (dia_semana IN ('Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo')),
    musculacao_id INT NOT NULL REFERENCES ref_musculacao(id),
    duracao_min INT NOT NULL CHECK (duracao_min > 0),
    intensidade INT NOT NULL CHECK (intensidade BETWEEN 1 AND 10),
    calorias_gastas NUMERIC(7,2) DEFAULT 0 CHECK (calorias_gastas >= 0),
    observacoes TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Sessão de cardio
CREATE TABLE IF NOT EXISTS treinos_cardio (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    cardio_met_id INT NOT NULL REFERENCES ref_cardio_met(id),
    dia_semana VARCHAR(15) NOT NULL CHECK (dia_semana IN ('Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo')),
    duracao_min INT NOT NULL CHECK (duracao_min > 0),
    intensidade INT NOT NULL CHECK (intensidade BETWEEN 1 AND 10),
    met_calculado NUMERIC(4,2),
    calorias_gastas NUMERIC(7,2) DEFAULT 0 CHECK (calorias_gastas >= 0),
    observacoes TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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
    deficit_superavit_diario NUMERIC(7,2),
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