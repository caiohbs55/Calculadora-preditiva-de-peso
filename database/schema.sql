--Tabela de Dados--

CREATE TABLE IF NOT EXISTS ref_neat (
    id SERIAL PRIMARY KEY,
    nivel VARCHAR(50) NOT NULL UNIQUE,
    descricao TEXT,
    multiplicador NUMERIC(4,2) NOT NULL CHECK (multiplicador >= 1.00 AND multiplicador <= 2.00)
);

CREATE TABLE IF NOT EXISTS ref_cardio_met (
    id SERIAL PRIMARY KEY,
    modalidade VARCHAR(60) NOT NULL UNIQUE,
    met_min NUMERIC(4,2) NOT NULL CHECK (met_min > 0),       -- Intensidade 1
    met_max NUMERIC(4,2) NOT NULL CHECK (met_max >= met_min), -- Intensidade 10
    observacao TEXT
);

CREATE TABLE IF NOT EXISTS ref_musculacao_coef (
    id SERIAL PRIMARY KEY,
    categoria VARCHAR(50) NOT NULL UNIQUE, -- Multiarticular, Isolador
    met_base_min NUMERIC(4,2) NOT NULL,    -- Intensidade 1
    met_base_max NUMERIC(4,2) NOT NULL,    -- Intensidade 10
    kcal_por_serie_min NUMERIC(5,2) NOT NULL,
    kcal_por_serie_max NUMERIC(5,2) NOT NULL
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
    neat_id INT REFERENCES ref_neat(id) DEFAULT 1,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS avaliacoes_fisicas (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    data_avaliacao DATE NOT NULL DEFAULT CURRENT_DATE,
    peso_kg NUMERIC(5,2) NOT NULL CHECK (peso_kg BETWEEN 30 AND 300),
    percentual_gordura NUMERIC(4,2) CHECK (percentual_gordura BETWEEN 3 AND 65),
    massa_magra_kg NUMERIC(5,2),
    massa_gorda_kg NUMERIC(5,2),
    tmb_calculada NUMERIC(7,2),
    formula_utilizada VARCHAR(30), -- 'Katch-McArdle' ou 'Mifflin-St Jeor'
    idade_metabolica INT,
    observacoes TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dieta_refeicoes (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    data_registro DATE NOT NULL DEFAULT CURRENT_DATE,
    tipo_refeicao VARCHAR(40) NOT NULL, -- Café da Manhã, Almoço, Jantar, Lanche
    descricao VARCHAR(200) NOT NULL,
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
    data_treino DATE NOT NULL DEFAULT CURRENT_DATE,
    nome_treino VARCHAR(80), -- Ex: Treino A - Peito e Tríceps
    duracao_min INT NOT NULL CHECK (duracao_min > 0),
    intensidade INT NOT NULL CHECK (intensidade BETWEEN 1 AND 10),
    calorias_gastas NUMERIC(7,2) DEFAULT 0 CHECK (calorias_gastas >= 0),
    observacoes TEXT,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Exercícios realizados dentro da sessão de musculação
CREATE TABLE IF NOT EXISTS treino_exercicios (
    id SERIAL PRIMARY KEY,
    treino_id INT NOT NULL REFERENCES treinos_musculacao(id) ON DELETE CASCADE,
    categoria_id INT NOT NULL REFERENCES ref_musculacao_coef(id),
    nome_exercicio VARCHAR(100) NOT NULL, -- Ex: Supino Reto, Agachamento Livre
    series INT NOT NULL CHECK (series > 0),
    repeticoes INT NOT NULL CHECK (repeticoes > 0),
    carga_kg NUMERIC(6,2) NOT NULL CHECK (carga_kg >= 0),
    intensidade INT NOT NULL CHECK (intensidade BETWEEN 1 AND 10),
    tonelagem_kg NUMERIC(10,2) GENERATED ALWAYS AS (series * repeticoes * carga_kg) STORED,
    calorias_estimadas NUMERIC(6,2) DEFAULT 0 CHECK (calorias_estimadas >= 0)
);

-- Sessão de cardio
CREATE TABLE IF NOT EXISTS treinos_cardio (
    id SERIAL PRIMARY KEY,
    usuario_id INT NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    cardio_met_id INT NOT NULL REFERENCES ref_cardio_met(id),
    data_treino DATE NOT NULL DEFAULT CURRENT_DATE,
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
CREATE INDEX IF NOT EXISTS idx_musculacao_usuario_data ON treinos_musculacao(usuario_id, data_treino DESC);
CREATE INDEX IF NOT EXISTS idx_cardio_usuario_data ON treinos_cardio(usuario_id, data_treino DESC);
CREATE INDEX IF NOT EXISTS idx_metas_usuario_ativa ON metas_peso(usuario_id, ativa);

-- =========================================================
-- 6. CARGA INICIAL DOS COEFICIENTES FIXOS (SEED)
-- =========================================================

INSERT INTO ref_neat (nivel, descricao, multiplicador) VALUES
('Sedentário', 'Trabalho sentado, poucos passos por dia (< 5.000 passos)', 1.20),
('Levemente Ativo', 'Rotina com deslocamentos leves (5.000 a 7.500 passos)', 1.30),
('Moderadamente Ativo', 'Boa parte do dia em pé ou caminhando (7.500 a 10.000 passos)', 1.40),
('Muito Ativo', 'Trabalho físico intenso (> 10.000 passos/dia)', 1.55)
ON CONFLICT (nivel) DO NOTHING;

INSERT INTO ref_cardio_met (modalidade, met_min, met_max, observacao) VALUES
('Caminhada', 2.50, 5.00, 'De passo lento (3 km/h) até caminhada rápida (6,5 km/h)'),
('Caminhada Inclinada', 4.50, 8.50, 'Esteira com inclinação de 5% a 15%'),
('Bicicleta Ergométrica', 3.50, 10.50, 'De giro leve até alta carga/RPM'),
('Elíptico (Transport)', 4.00, 9.00, 'Resistência leve até esforço vigoroso'),
('Escada (Simulador)', 5.50, 11.00, 'Ritmo constante leve até alta velocidade'),
('Corrida', 6.50, 14.50, 'Trote leve (7 km/h) até ritmo forte (14+ km/h)'),
('Natação', 4.50, 10.00, 'Nado recreativo até estilo livre vigoroso')
ON CONFLICT (modalidade) DO NOTHING;

INSERT INTO ref_musculacao_coef (categoria, met_base_min, met_base_max, kcal_por_serie_min, kcal_por_serie_max) VALUES
('Multiarticular', 3.50, 6.50, 8.00, 20.00),
('Isolador', 2.80, 5.00, 4.00, 10.00)
ON CONFLICT (categoria) DO NOTHING;

INSERT INTO ref_idade_metabolica (sexo, idade, tmb_media_kcal) VALUES
('M', 20, 1850), ('M', 30, 1780), ('M', 40, 1700), ('M', 50, 1610), ('M', 60, 1520), ('M', 70, 1430),
('F', 20, 1450), ('F', 30, 1390), ('F', 40, 1330), ('F', 50, 1260), ('F', 60, 1190), ('F', 70, 1120)
ON CONFLICT (sexo, idade) DO NOTHING;