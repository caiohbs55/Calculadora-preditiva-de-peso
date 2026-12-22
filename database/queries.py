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
    """Retorna as categorias de musculação (Multiarticular / Isolador) e coeficientes."""
    query = """
        SELECT id, categoria, met_base_min, met_base_max, kcal_por_serie_min, kcal_por_serie_max
        FROM ref_musculacao_coef
        ORDER BY id;
    """
    return executar_consulta(query)


def listar_exercicios_musculacao(regiao: str | None = None) -> list[dict]:
    """Lista os exercícios de referência por região e classificação."""
    if regiao is None:
        query = """
            SELECT e.id, e.nome, e.regiao, e.observacao,
                   c.categoria, c.met_base_min, c.met_base_max
            FROM ref_exercicios_musculacao e
            JOIN ref_musculacao_coef c ON c.id = e.categoria_id
            ORDER BY e.regiao, e.nome;
        """
        return executar_consulta(query)

    query = """
        SELECT e.id, e.nome, e.regiao, e.observacao,
               c.categoria, c.met_base_min, c.met_base_max
        FROM ref_exercicios_musculacao e
        JOIN ref_musculacao_coef c ON c.id = e.categoria_id
        WHERE e.regiao = %s
        ORDER BY e.nome;
    """
    return executar_consulta(query, (regiao,))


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

def criar_usuario(nome: str, sexo: str, data_nascimento: date, altura_cm: float, neat_id: int = 1) -> int:
    """Cadastra um novo usuário e retorna o ID criado."""
    query = """
        INSERT INTO usuarios (nome, sexo, data_nascimento, altura_cm, neat_id)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id;
    """
    return executar_comando(query, (nome, sexo, data_nascimento, altura_cm, neat_id), retornar_id=True)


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
    query = "SELECT id, nome, sexo, data_nascimento, altura_cm, neat_id FROM usuarios ORDER BY nome;"
    return executar_consulta(query)


def atualizar_neat_usuario(usuario_id: int, neat_id: int) -> int:
    """Atualiza o nível de NEAT de um usuário."""
    query = "UPDATE usuarios SET neat_id = %s WHERE id = %s;"
    return executar_comando(query, (neat_id, usuario_id))


# =========================================================
# 3. AVALIAÇÕES FÍSICAS (COMPOSIÇÃO CORPORAL)
# =========================================================

def salvar_avaliacao(
    usuario_id: int,
    peso_kg: float,
    percentual_gordura: float | None,
    massa_magra_kg: float | None,
    massa_gorda_kg: float | None,
    tmb_calculada: float,
    formula_utilizada: str,
    idade_metabolica: int | None,
    data_avaliacao: date | None = None,
    observacoes: str = "",
) -> int:
    """Registra uma nova avaliação física e retorna o ID."""
    query = """
        INSERT INTO avaliacoes_fisicas (
            usuario_id, data_avaliacao, peso_kg, percentual_gordura,
            massa_magra_kg, massa_gorda_kg, tmb_calculada,
            formula_utilizada, idade_metabolica, observacoes
        )
        VALUES (%s, COALESCE(%s, CURRENT_DATE), %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    params = (
        usuario_id, data_avaliacao, peso_kg, percentual_gordura,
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
    descricao: str,
    calorias_kcal: float,
    proteinas_g: float = 0,
    carboidratos_g: float = 0,
    gorduras_g: float = 0,
    data_registro: date | None = None,
) -> int:
    """Salva uma refeição no diário alimentar e retorna o ID."""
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


def deletar_refeicao(refeicao_id: int) -> int:
    """Remove uma refeição pelo ID."""
    query = "DELETE FROM dieta_refeicoes WHERE id = %s;"
    return executar_comando(query, (refeicao_id,))


# =========================================================
# 5. TREINOS DE MUSCULAÇÃO E EXERCÍCIOS
# =========================================================

def salvar_treino_musculacao(
    usuario_id: int,
    nome_treino: str,
    duracao_min: int,
    intensidade: int,
    calorias_gastas: float,
    exercicios: list[dict],
    data_treino: date | None = None,
    observacoes: str = "",
) -> int:
    """
    Salva a sessão de musculação e sua lista de exercícios na mesma transação.
    Cada item em 'exercicios' deve conter:
    categoria_id, nome_exercicio, series, repeticoes, carga_kg, intensidade,
    calorias_estimadas; exercicio_id é opcional.
    """
    with get_cursor(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO treinos_musculacao (
                usuario_id, data_treino, nome_treino, duracao_min,
                intensidade, calorias_gastas, observacoes
            )
            VALUES (%s, COALESCE(%s, CURRENT_DATE), %s, %s, %s, %s, %s)
            RETURNING id;
            """,
            (usuario_id, data_treino, nome_treino, duracao_min, intensidade, calorias_gastas, observacoes),
        )
        treino_id = cur.fetchone()["id"]

        for ex in exercicios:
            cur.execute(
                """
                INSERT INTO treino_exercicios (
                    treino_id, exercicio_id, categoria_id, nome_exercicio,
                    series, repeticoes, carga_kg, intensidade, calorias_estimadas
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    treino_id,
                    ex.get("exercicio_id"),
                    ex["categoria_id"],
                    ex["nome_exercicio"],
                    ex["series"],
                    ex["repeticoes"],
                    ex["carga_kg"],
                    ex["intensidade"],
                    ex.get("calorias_estimadas", 0),
                ),
            )
        return treino_id


def listar_treinos_musculacao(usuario_id: int, limite: int = 30) -> list[dict]:
    """Lista o histórico de sessões de musculação do usuário."""
    query = """
        SELECT * FROM treinos_musculacao
        WHERE usuario_id = %s
        ORDER BY data_treino DESC, id DESC
        LIMIT %s;
    """
    return executar_consulta(query, (usuario_id, limite))


def listar_exercicios_treino(treino_id: int) -> list[dict]:
    """Retorna os exercícios de uma sessão específica com nome da categoria e tonelagem."""
    query = """
        SELECT e.*, c.categoria, r.nome AS exercicio_referencia, r.regiao
        FROM treino_exercicios e
        JOIN ref_musculacao_coef c ON e.categoria_id = c.id
        LEFT JOIN ref_exercicios_musculacao r ON e.exercicio_id = r.id
        WHERE e.treino_id = %s
        ORDER BY e.id ASC;
    """
    return executar_consulta(query, (treino_id,))


# =========================================================
# 6. TREINOS DE CARDIO
# =========================================================

def salvar_treino_cardio(
    usuario_id: int,
    cardio_met_id: int,
    duracao_min: int,
    intensidade: int,
    met_calculado: float,
    calorias_gastas: float,
    data_treino: date | None = None,
    observacoes: str = "",
) -> int:
    """Registra uma sessão de cardio e retorna o ID."""
    query = """
        INSERT INTO treinos_cardio (
            usuario_id, cardio_met_id, data_treino, duracao_min,
            intensidade, met_calculado, calorias_gastas, observacoes
        )
        VALUES (%s, %s, COALESCE(%s, CURRENT_DATE), %s, %s, %s, %s, %s)
        RETURNING id;
    """
    params = (
        usuario_id, cardio_met_id, data_treino, duracao_min,
        intensidade, met_calculado, calorias_gastas, observacoes,
    )
    return executar_comando(query, params, retornar_id=True)


def listar_treinos_cardio(usuario_id: int, limite: int = 30) -> list[dict]:
    """Lista o histórico de cardios já trazendo o nome da modalidade."""
    query = """
        SELECT tc.*, r.modalidade
        FROM treinos_cardio tc
        JOIN ref_cardio_met r ON tc.cardio_met_id = r.id
        WHERE tc.usuario_id = %s
        ORDER BY tc.data_treino DESC, tc.id DESC
        LIMIT %s;
    """
    return executar_consulta(query, (usuario_id, limite))


def listar_gastos_treino_semana(
    usuario_id: int,
    data_inicio: date,
    data_fim: date,
) -> dict:
    """Soma musculação e cardio no intervalo semanal informado."""
    query = """
        SELECT
            COALESCE((
                SELECT SUM(calorias_gastas)
                FROM treinos_musculacao
                WHERE usuario_id = %s
                  AND data_treino BETWEEN %s AND %s
            ), 0) AS gasto_musculacao_semana,
            COALESCE((
                SELECT SUM(calorias_gastas)
                FROM treinos_cardio
                WHERE usuario_id = %s
                  AND data_treino BETWEEN %s AND %s
            ), 0) AS gasto_cardio_semana;
    """
    return executar_consulta(
        query,
        (usuario_id, data_inicio, data_fim, usuario_id, data_inicio, data_fim),
    )[0]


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
                data_alvo, ritmo_semanal_kg, deficit_superavit_diario, status_saude, ativa
            )
            VALUES (%s, %s, %s, COALESCE(%s, CURRENT_DATE), %s, %s, %s, %s, TRUE)
            RETURNING id;
            """,
            (
                usuario_id, peso_inicial_kg, peso_alvo_kg, data_inicio,
                data_alvo, ritmo_semanal_kg, deficit_superavit_diario, status_saude,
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