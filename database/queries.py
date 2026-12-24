from datetime import date
from database.connection import executar_consulta, executar_comando, get_cursor


# =========================================================
# 1. TABELAS DE REFERÊNCIA (COEFICIENTES FIXOS)
# =========================================================

def listar_niveis_neat() -> list[dict]:
    """Retorna todos os níveis de NEAT ordenados pelo fator aditivo."""
    query = "SELECT id, nivel, descricao, multiplicador FROM ref_neat ORDER BY multiplicador;"
    return executar_consulta(query)


def listar_modalidades_cardio() -> list[dict]:
    """Retorna todas as modalidades de cardio com seus METs mínimo e máximo."""
    query = "SELECT id, modalidade, met_min, met_max, observacao FROM ref_cardio_met ORDER BY modalidade;"
    return executar_consulta(query)


def listar_categorias_musculacao() -> list[dict]:
    """Retorna os grupos treinados de musculação e seus METs mínimo e máximo."""
    query = """
        SELECT id, categoria, met_base_min, met_base_max
        FROM ref_musculacao
        ORDER BY id;
    """
    return executar_consulta(query)


def listar_referencia_idade_metabolica(sexo: str) -> list[dict]:
    """Retorna a tabela de TMB média por idade para o sexo informado ('M' ou 'F')."""
    query = """
        SELECT idade, tmb_media_kcal
        FROM ref_idade_metabolica
        WHERE sexo = %s
        ORDER BY idade;
    """
    return executar_consulta(query, (sexo,))


# =========================================================
# 2. USUÁRIOS
# =========================================================

def criar_usuario(
    nome: str,
    sexo: str,
    data_nascimento: date,
    altura_cm: float,
    neat_id: int | None = None,
    passos_diarios_medio: int | None = None,
    gestante_lactante: bool = False,
) -> int:
    """Cadastra um novo usuário e retorna o ID criado."""
    query = """
        INSERT INTO usuarios (
            nome, sexo, data_nascimento, altura_cm, neat_id,
            passos_diarios_medio, gestante_lactante
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    return executar_comando(
        query,
        (nome, sexo, data_nascimento, altura_cm, neat_id, passos_diarios_medio, gestante_lactante),
        retornar_id=True,
    )


def atualizar_usuario(
    usuario_id: int,
    nome: str,
    sexo: str,
    data_nascimento: date,
    altura_cm: float,
    neat_id: int | None = None,
    passos_diarios_medio: int | None = None,
    gestante_lactante: bool = False,
) -> int:
    """Atualiza os dados cadastrais de um usuário existente."""
    query = """
        UPDATE usuarios
        SET nome = %s,
            sexo = %s,
            data_nascimento = %s,
            altura_cm = %s,
            neat_id = %s,
            passos_diarios_medio = %s,
            gestante_lactante = %s
        WHERE id = %s;
    """
    return executar_comando(
        query,
        (nome, sexo, data_nascimento, altura_cm, neat_id, passos_diarios_medio, gestante_lactante, usuario_id),
    )


def buscar_usuario(usuario_id: int) -> dict | None:
    """Busca os dados do usuário já trazendo o nível e multiplicador de NEAT."""
    query = """
        SELECT u.*, n.nivel AS neat_nivel,
               n.multiplicador AS neat_fator,
               n.multiplicador AS neat_multiplicador
        FROM usuarios u
        LEFT JOIN ref_neat n ON u.neat_id = n.id
        WHERE u.id = %s;
    """
    resultado = executar_consulta(query, (usuario_id,))
    return resultado[0] if resultado else None


def listar_usuarios() -> list[dict]:
    """Lista todos os usuários cadastrados."""
    query = """
        SELECT id, nome, sexo, data_nascimento, altura_cm, neat_id,
               passos_diarios_medio, gestante_lactante, fator_calibracao_get
        FROM usuarios
        ORDER BY nome;
    """
    return executar_consulta(query)


def atualizar_neat_usuario(usuario_id: int, neat_id: int | None) -> int:
    """Atualiza o nível de NEAT de um usuário."""
    query = "UPDATE usuarios SET neat_id = %s WHERE id = %s;"
    return executar_comando(query, (neat_id, usuario_id))


def atualizar_fator_calibracao_get(usuario_id: int, fator_calibracao_get: float) -> int:
    """Atualiza o fator empírico de calibração do GET de um usuário."""
    query = "UPDATE usuarios SET fator_calibracao_get = %s WHERE id = %s;"
    return executar_comando(query, (fator_calibracao_get, usuario_id))


# =========================================================
# 3. AVALIAÇÕES FÍSICAS (COMPOSIÇÃO CORPORAL)
# =========================================================

def salvar_avaliacao(
    usuario_id: int,
    peso_kg: float,
    massa_magra_kg: float | None,
    massa_gorda_kg: float | None,
    tmb_calculada: float,
    formula_utilizada: str,
    idade_metabolica: int | None = None,
    data_avaliacao: date | None = None,
    observacoes: str = "",
    percentual_gordura: float | None = None,
    metodo_composicao: str | None = None,
) -> int:
    """Registra uma nova avaliação física e retorna o ID."""
    query = """
        INSERT INTO avaliacoes_fisicas (
            usuario_id, data_avaliacao, peso_kg,
            percentual_gordura, metodo_composicao,
            massa_magra_kg, massa_gorda_kg, tmb_calculada,
            formula_utilizada, idade_metabolica, observacoes
        )
        VALUES (%s, COALESCE(%s, CURRENT_DATE), %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    params = (
        usuario_id, data_avaliacao, peso_kg,
        percentual_gordura, metodo_composicao,
        massa_magra_kg, massa_gorda_kg, tmb_calculada,
        formula_utilizada, idade_metabolica, observacoes,
    )
    return executar_comando(query, params, retornar_id=True)


def buscar_ultima_avaliacao(usuario_id: int) -> dict | None:
    """Retorna a avaliação física mais recente do usuário."""
    query = """
        SELECT * FROM avaliacoes_fisicas
        WHERE usuario_id = %s
        ORDER BY data_avaliacao DESC, id DESC
        LIMIT 1;
    """
    resultado = executar_consulta(query, (usuario_id,))
    return resultado[0] if resultado else None


def listar_avaliacoes(usuario_id: int, limite: int = 30) -> list[dict]:
    """Retorna o histórico de avaliações físicas do usuário."""
    query = """
        SELECT * FROM avaliacoes_fisicas
        WHERE usuario_id = %s
        ORDER BY data_avaliacao DESC, id DESC
        LIMIT %s;
    """
    return executar_consulta(query, (usuario_id, limite))


# =========================================================
# 4. DIETA (REFEIÇÕES E CONSUMO DIÁRIO)
# =========================================================

def salvar_refeicao(
    usuario_id: int,
    tipo_refeicao: str,
    calorias_kcal: float,
    descricao: str | None = None,
    proteinas_g: float = 0,
    carboidratos_g: float = 0,
    gorduras_g: float = 0,
    data_registro: date | None = None,
) -> int:
    """
    Salva uma refeição no diário alimentar e retorna o ID.
    tipo_refeicao deve ser: 'Café da Manhã', 'Almoço', 'Jantar' ou 'Lanche'.
    """
    query = """
        INSERT INTO dieta_refeicoes (
            usuario_id, data_registro, tipo_refeicao, descricao,
            calorias_kcal, proteinas_g, carboidratos_g, gorduras_g
        )
        VALUES (%s, COALESCE(%s, CURRENT_DATE), %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    params = (
        usuario_id, data_registro, tipo_refeicao, descricao,
        calorias_kcal, proteinas_g, carboidratos_g, gorduras_g,
    )
    return executar_comando(query, params, retornar_id=True)


def listar_refeicoes_por_data(usuario_id: int, data_registro: date) -> list[dict]:
    """Lista todas as refeições registradas em um dia específico."""
    query = """
        SELECT * FROM dieta_refeicoes
        WHERE usuario_id = %s AND data_registro = %s
        ORDER BY criado_em ASC;
    """
    return executar_consulta(query, (usuario_id, data_registro))


def resumo_dieta_dia(usuario_id: int, data_registro: date) -> dict:
    """Retorna o total de calorias e macronutrientes consumidos em um dia."""
    query = """
        SELECT
            COALESCE(SUM(calorias_kcal), 0) AS total_calorias,
            COALESCE(SUM(proteinas_g), 0) AS total_proteinas,
            COALESCE(SUM(carboidratos_g), 0) AS total_carboidratos,
            COALESCE(SUM(gorduras_g), 0) AS total_gorduras
        FROM dieta_refeicoes
        WHERE usuario_id = %s AND data_registro = %s;
    """
    return executar_consulta(query, (usuario_id, data_registro))[0]


def listar_consumos_diarios(usuario_id: int, dias: int = 7) -> list[dict]:
    """Retorna os totais calóricos dos últimos dias, do mais antigo ao mais recente."""
    if dias <= 0:
        raise ValueError("O número de dias deve ser maior que zero.")
    query = """
        SELECT data_registro, COALESCE(SUM(calorias_kcal), 0) AS total_calorias
        FROM dieta_refeicoes
        WHERE usuario_id = %s
          AND data_registro >= CURRENT_DATE - (%s - 1)
        GROUP BY data_registro
        ORDER BY data_registro ASC;
    """
    return executar_consulta(query, (usuario_id, dias))


def deletar_refeicao(refeicao_id: int) -> int:
    """Remove uma refeição pelo ID."""
    query = "DELETE FROM dieta_refeicoes WHERE id = %s;"
    return executar_comando(query, (refeicao_id,))


# =========================================================
# 5. TREINOS DE MUSCULAÇÃO
# =========================================================

def salvar_treino_musculacao(
    usuario_id: int,
    dia_semana: str,
    musculacao_id: int,
    duracao_min: int,
    intensidade: int,
    calorias_gastas: float = 0,
    observacoes: str = "",
) -> int:
    """
    Registra ou atualiza a sessão de musculação do dia da semana (1 por dia) e retorna o ID.
    dia_semana deve ser: 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado' ou 'Domingo'.
    """
    query = """
        INSERT INTO treinos_musculacao (
            usuario_id, dia_semana, musculacao_id, duracao_min,
            intensidade, calorias_gastas, observacoes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (usuario_id, dia_semana) DO UPDATE SET
            musculacao_id = EXCLUDED.musculacao_id,
            duracao_min = EXCLUDED.duracao_min,
            intensidade = EXCLUDED.intensidade,
            calorias_gastas = EXCLUDED.calorias_gastas,
            observacoes = EXCLUDED.observacoes,
            criado_em = CURRENT_TIMESTAMP
        RETURNING id;
    """
    params = (usuario_id, dia_semana, musculacao_id, duracao_min, intensidade, calorias_gastas, observacoes)
    return executar_comando(query, params, retornar_id=True)


def listar_treinos_musculacao(usuario_id: int, limite: int = 30) -> list[dict]:
    """Lista as sessões de musculação do usuário já trazendo a categoria e os METs de referência."""
    query = """
        SELECT tm.*, rm.categoria, rm.met_base_min, rm.met_base_max
        FROM treinos_musculacao tm
        JOIN ref_musculacao rm ON tm.musculacao_id = rm.id
        WHERE tm.usuario_id = %s
        ORDER BY tm.dia_semana, tm.id DESC
        LIMIT %s;
    """
    return executar_consulta(query, (usuario_id, limite))


def deletar_treino_musculacao(usuario_id: int, dia_semana: str) -> int:
    """Remove a sessão de musculação de um dia da semana do usuário."""
    query = "DELETE FROM treinos_musculacao WHERE usuario_id = %s AND dia_semana = %s;"
    return executar_comando(query, (usuario_id, dia_semana))


# =========================================================
# 6. TREINOS DE CARDIO
# =========================================================

def salvar_treino_cardio(
    usuario_id: int,
    cardio_met_id: int,
    dia_semana: str,
    duracao_min: int | None = None,
    intensidade: int | None = None,
    met_calculado: float | None = None,
    calorias_gastas: float = 0,
    observacoes: str = "",
    calorias_informadas: bool = False,
) -> int:
    """
    Registra uma sessão de cardio (aceita múltiplos por dia da semana) e retorna o ID.
    Suporta duas formas: calorias diretas (calorias_informadas=True) ou tempo + intensidade (1-10).
    """
    query = """
        INSERT INTO treinos_cardio (
            usuario_id, cardio_met_id, dia_semana, duracao_min,
            intensidade, met_calculado, calorias_informadas, calorias_gastas, observacoes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    params = (
        usuario_id, cardio_met_id, dia_semana, duracao_min,
        intensidade, met_calculado, calorias_informadas, calorias_gastas, observacoes,
    )
    return executar_comando(query, params, retornar_id=True)


def listar_treinos_cardio(usuario_id: int, limite: int = 100) -> list[dict]:
    """Lista as sessões de cardio já trazendo a modalidade e os METs de referência."""
    query = """
        SELECT tc.*, r.modalidade, r.met_min, r.met_max
        FROM treinos_cardio tc
        JOIN ref_cardio_met r ON tc.cardio_met_id = r.id
        WHERE tc.usuario_id = %s
        ORDER BY tc.dia_semana, tc.id DESC
        LIMIT %s;
    """
    return executar_consulta(query, (usuario_id, limite))


def deletar_treino_cardio(treino_id: int) -> int:
    """Remove uma sessão de cardio pelo ID."""
    query = "DELETE FROM treinos_cardio WHERE id = %s;"
    return executar_comando(query, (treino_id,))


def listar_gastos_treino_semana(usuario_id: int) -> dict:
    """Soma o gasto calórico semanal de musculação e cardio do usuário."""
    query = """
        SELECT
            COALESCE((
                SELECT SUM(calorias_gastas)
                FROM treinos_musculacao
                WHERE usuario_id = %s
            ), 0) AS gasto_musculacao_semana,
            COALESCE((
                SELECT SUM(calorias_gastas)
                FROM treinos_cardio
                WHERE usuario_id = %s
            ), 0) AS gasto_cardio_semana;
    """
    return executar_consulta(query, (usuario_id, usuario_id))[0]


# =========================================================
# 7. METAS DE PESO
# =========================================================

def salvar_meta_peso(
    usuario_id: int,
    peso_inicial_kg: float,
    peso_alvo_kg: float,
    data_alvo: date,
    ritmo_semanal_kg: float,
    deficit_superavit_diario: float,
    status_saude: str,
    data_inicio: date | None = None,
    ritmo_semanal_pct: float | None = None,
    consumo_alvo_kcal: float | None = None,
) -> int:
    """Desativa metas anteriores do usuário e salva uma nova meta ativa."""
    with get_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE metas_peso SET ativa = FALSE WHERE usuario_id = %s AND ativa = TRUE;",
            (usuario_id,),
        )
        cur.execute(
            """
            INSERT INTO metas_peso (
                usuario_id, peso_inicial_kg, peso_alvo_kg, data_inicio,
                data_alvo, ritmo_semanal_kg, ritmo_semanal_pct,
                deficit_superavit_diario, consumo_alvo_kcal, status_saude, ativa
            )
            VALUES (%s, %s, %s, COALESCE(%s, CURRENT_DATE), %s, %s, %s, %s, %s, %s, TRUE)
            RETURNING id;
            """,
            (
                usuario_id, peso_inicial_kg, peso_alvo_kg, data_inicio,
                data_alvo, ritmo_semanal_kg, ritmo_semanal_pct,
                deficit_superavit_diario, consumo_alvo_kcal, status_saude,
            ),
        )
        return cur.fetchone()["id"]


def buscar_meta_ativa(usuario_id: int) -> dict | None:
    """Retorna a meta de peso ativa do usuário, se existir."""
    query = """
        SELECT * FROM metas_peso
        WHERE usuario_id = %s AND ativa = TRUE
        ORDER BY id DESC
        LIMIT 1;
    """
    resultado = executar_consulta(query, (usuario_id,))
    return resultado[0] if resultado else None