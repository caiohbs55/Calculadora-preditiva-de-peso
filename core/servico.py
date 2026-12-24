"""
Camada de serviço do motor energético baseada no PostgreSQL.

As fórmulas puras continuam em core/calculos.py, core/previsao.py e
core/diagnostico.py. Este módulo carrega o usuário, avaliação física, treinos
por dia da semana, dieta e meta diretamente do banco e aplica as regras
RN01–RN13 sobre esses dados.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from core.calculos import (
    Numero,
    _to_float,
    calcular_balanco_calorico,
    calcular_gasto_cardio,
    calcular_gasto_cardio_direto,
    calcular_gasto_sessao_musculacao_met,
    calcular_idade,
    calcular_neat_fator_por_passos,
    calcular_tmb,
)
from core.diagnostico import (
    calcular_distribuicao_get,
    diagnosticar_pontos_fracos,
)
from core.previsao import (
    planejar_meta_com_semaforo,
    simular_trajetoria_peso,
)
from database.queries import (
    buscar_meta_ativa,
    buscar_ultima_avaliacao,
    buscar_usuario,
    deletar_treino_cardio,
    deletar_treino_musculacao,
    listar_categorias_musculacao,
    listar_consumos_diarios,
    listar_modalidades_cardio,
    listar_treinos_cardio,
    listar_treinos_musculacao,
    resumo_dieta_dia,
    salvar_meta_peso,
    salvar_treino_cardio,
    salvar_treino_musculacao,
)

DIAS_SEMANA = (
    "Segunda",
    "Terça",
    "Quarta",
    "Quinta",
    "Sexta",
    "Sábado",
    "Domingo",
)


# =========================================================
# HELPERS INTERNOS
# =========================================================

def _como_data(valor: date | datetime | str) -> date:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor))


def _validar_dia_semana(dia_semana: str) -> str:
    dia = str(dia_semana).strip()
    if dia not in DIAS_SEMANA:
        raise ValueError(
            "Dia da semana inválido. Use: " + ", ".join(DIAS_SEMANA) + "."
        )
    return dia


def _obter_usuario_e_avaliacao(usuario_id: int) -> tuple[dict, dict]:
    usuario = buscar_usuario(usuario_id)
    if usuario is None:
        raise ValueError("Usuário não encontrado.")
    avaliacao = buscar_ultima_avaliacao(usuario_id)
    if avaliacao is None:
        raise ValueError(
            "Cadastre uma avaliação física antes de usar o motor de cálculo."
        )
    return usuario, avaliacao


def _perfil_fisico(
    usuario: dict,
    avaliacao: dict,
    data_ref: date | None = None,
) -> dict:
    peso = _to_float(avaliacao["peso_kg"])
    altura = _to_float(usuario["altura_cm"])
    data_nasc = _como_data(usuario["data_nascimento"])
    idade = calcular_idade(data_nasc, data_ref)

    percentual_gordura = (
        _to_float(avaliacao["percentual_gordura"])
        if avaliacao.get("percentual_gordura") is not None
        else None
    )
    massa_magra = (
        _to_float(avaliacao["massa_magra_kg"])
        if avaliacao.get("massa_magra_kg") is not None
        else None
    )

    tmb, formula = calcular_tmb(
        peso,
        altura,
        idade,
        usuario["sexo"],
        percentual_gordura=percentual_gordura,
        massa_magra_kg=massa_magra,
        metodo_composicao=avaliacao.get("metodo_composicao"),
    )
    usar_katch = formula == "Katch-McArdle"
    if usar_katch and massa_magra is None and percentual_gordura is not None:
        massa_magra = round(peso * (1.0 - percentual_gordura / 100.0), 2)

    return {
        "peso_kg": peso,
        "altura_cm": altura,
        "idade": idade,
        "sexo": str(usuario["sexo"]).upper(),
        "percentual_gordura": percentual_gordura,
        "massa_magra_kg": massa_magra,
        "tmb": tmb,
        "formula_tmb": formula,
        "usar_katch_mcardle": usar_katch,
        "data_nascimento": data_nasc,
    }


def _montar_contexto(
    usuario_id: int,
    treinos: dict,
    data_ref: date | None = None,
) -> dict:
    usuario, avaliacao = _obter_usuario_e_avaliacao(usuario_id)
    perfil = _perfil_fisico(usuario, avaliacao, data_ref)

    passos = usuario.get("passos_diarios_medio")
    if passos is not None:
        minutos_caminhada_dia = treinos["minutos_caminhada_cardio_semana"] / 7.0
        neat_fator = calcular_neat_fator_por_passos(int(passos), minutos_caminhada_dia)
        neat_origem = "passos_diarios"
    else:
        neat_fator = (
            _to_float(usuario["neat_fator"])
            if usuario.get("neat_fator") is not None
            else 0.10
        )
        neat_origem = "nivel_atividade"

    fator_calibracao = (
        _to_float(usuario["fator_calibracao_get"])
        if usuario.get("fator_calibracao_get") is not None
        else 1.0
    )

    return {
        "usuario_id": usuario_id,
        "usuario": usuario,
        "avaliacao": avaliacao,
        **perfil,
        "neat_fator": neat_fator,
        "neat_origem": neat_origem,
        "neat_nivel": usuario.get("neat_nivel"),
        "fator_calibracao_get": fator_calibracao,
        "gestante_lactante": bool(usuario.get("gestante_lactante")),
        "treinos": treinos,
    }


# =========================================================
# TREINOS REGISTRADOS (SEMANA)
# =========================================================

def calcular_treinos_registrados(
    usuario_id: int,
    peso_kg: Numero | None = None,
) -> dict:
    """
    RN02/RN03/RN04: lê todos os treinos salvos do usuário (musculação: 1 por
    dia da semana; cardio: vários por dia) e calcula o gasto líquido semanal,
    a média diária (÷ 7) e os totais por dia da semana usando o peso atual.
    """
    usuario, avaliacao = _obter_usuario_e_avaliacao(usuario_id)
    peso = _to_float(peso_kg) if peso_kg is not None else _to_float(avaliacao["peso_kg"])

    categorias = {
        int(item["id"]): item for item in listar_categorias_musculacao()
    }
    modalidades = {
        int(item["id"]): item for item in listar_modalidades_cardio()
    }

    linhas_musc = listar_treinos_musculacao(usuario_id, limite=7)
    linhas_cardio = listar_treinos_cardio(usuario_id, limite=200)

    por_dia_musc = {dia: 0.0 for dia in DIAS_SEMANA}
    por_dia_cardio = {dia: 0.0 for dia in DIAS_SEMANA}
    detalhes_musc: list[dict] = []
    detalhes_cardio: list[dict] = []
    minutos_caminhada = 0.0
    minutos_cardio_semana = 0.0

    for linha in linhas_musc:
        categoria_id = int(linha["musculacao_id"])
        ref = categorias.get(categoria_id)
        if ref is None:
            raise ValueError(f"Grupo de musculação {categoria_id} não encontrado.")
        gasto = calcular_gasto_sessao_musculacao_met(
            peso_kg=peso,
            duracao_min=linha["duracao_min"],
            met_base_min=ref["met_base_min"],
            met_base_max=ref["met_base_max"],
            intensidade=linha["intensidade"],
        )
        dia = _validar_dia_semana(linha["dia_semana"])
        kcal = float(gasto["calorias_gastas"])
        por_dia_musc[dia] += kcal
        detalhes_musc.append(
            {
                **linha,
                "dia_semana": dia,
                "categoria": ref["categoria"],
                "met_calculado": gasto["met_calculado"],
                "calorias_calculadas": round(kcal, 2),
            }
        )

    for linha in linhas_cardio:
        modalidade_id = int(linha["cardio_met_id"])
        ref = modalidades.get(modalidade_id)
        if ref is None:
            raise ValueError(f"Modalidade de cardio {modalidade_id} não encontrada.")

        if bool(linha.get("calorias_informadas")):
            gasto = calcular_gasto_cardio_direto(linha["calorias_gastas"])
            met = None
        else:
            duracao = linha.get("duracao_min")
            intensidade = linha.get("intensidade")
            if duracao is None or intensidade is None:
                raise ValueError(
                    "Sessão de cardio sem duração/intensidade e sem calorias diretas."
                )
            gasto = calcular_gasto_cardio(
                peso_kg=peso,
                duracao_min=duracao,
                met_min=ref["met_min"],
                met_max=ref["met_max"],
                intensidade=intensidade,
            )
            met = gasto["met_calculado"]

        dia = _validar_dia_semana(linha["dia_semana"])
        kcal = float(gasto["calorias_gastas"])
        por_dia_cardio[dia] += kcal

        duracao_min = linha.get("duracao_min")
        if duracao_min is not None:
            minutos_cardio_semana += float(duracao_min)
            if "caminhada" in str(ref["modalidade"]).lower():
                minutos_caminhada += float(duracao_min)

        detalhes_cardio.append(
            {
                **linha,
                "dia_semana": dia,
                "modalidade": ref["modalidade"],
                "met_calculado": met,
                "calorias_calculadas": round(kcal, 2),
            }
        )

    total_musc_semana = sum(por_dia_musc.values())
    total_cardio_semana = sum(por_dia_cardio.values())
    intensidades = [float(item["intensidade"]) for item in detalhes_musc]

    return {
        "peso_referencia_kg": round(peso, 2),
        "detalhes_musculacao": detalhes_musc,
        "detalhes_cardio": detalhes_cardio,
        "por_dia_musculacao": {k: round(v, 2) for k, v in por_dia_musc.items()},
        "por_dia_cardio": {k: round(v, 2) for k, v in por_dia_cardio.items()},
        "gasto_musculacao_semana": round(total_musc_semana, 2),
        "gasto_cardio_semana": round(total_cardio_semana, 2),
        "gasto_musculacao_dia": round(total_musc_semana / 7.0, 2),
        "gasto_cardio_dia": round(total_cardio_semana / 7.0, 2),
        "gasto_treino_semana": round(total_musc_semana + total_cardio_semana, 2),
        "gasto_treino_dia": round((total_musc_semana + total_cardio_semana) / 7.0, 2),
        "sessoes_musculacao_semana": len(detalhes_musc),
        "sessoes_cardio_semana": len(detalhes_cardio),
        "intensidade_media_musculacao": (
            round(sum(intensidades) / len(intensidades), 2) if intensidades else None
        ),
        "minutos_cardio_semana": round(minutos_cardio_semana, 2),
        "minutos_caminhada_cardio_semana": round(minutos_caminhada, 2),
    }


# =========================================================
# CONTEXTO E MÉTRICAS DO USUÁRIO
# =========================================================

def obter_contexto_usuario(
    usuario_id: int,
    data_ref: date | None = None,
) -> dict:
    """Retorna perfil físico, TMB, NEAT, calibração e treinos lidos do banco."""
    treinos = calcular_treinos_registrados(usuario_id)
    return _montar_contexto(usuario_id, treinos, data_ref)


def calcular_metricas_usuario(
    usuario_id: int,
    peso_kg: Numero | None = None,
    consumo_dietetico: Numero | None = None,
    ajuste_calorico_diario: Numero = 0,
    data_ref: date | None = None,
) -> dict:
    """
    Calcula o GET diário/semanal do usuário com todos os treinos já registrados
    no banco, o NEAT, o ETA de 10% e a calibração empírica (RN04/RN13), além do
    balanço energético real contra o consumo de dieta (RN06/RN07).
    """
    hoje = data_ref or date.today()
    treinos = calcular_treinos_registrados(usuario_id, peso_kg=peso_kg)
    contexto = _montar_contexto(usuario_id, treinos, hoje)

    distribuicao = calcular_distribuicao_get(
        tmb=contexto["tmb"],
        neat_fator=contexto["neat_fator"],
        gasto_musculacao_dia=treinos["gasto_musculacao_dia"],
        gasto_cardio_dia=treinos["gasto_cardio_dia"],
        fator_calibracao_get=contexto["fator_calibracao_get"],
    )

    if consumo_dietetico is None:
        resumo = resumo_dieta_dia(usuario_id, hoje)
        consumo = _to_float(resumo["total_calorias"])
    else:
        consumo = _to_float(consumo_dietetico)

    consumo_efetivo = consumo + _to_float(ajuste_calorico_diario)
    balanco = calcular_balanco_calorico(consumo_efetivo, distribuicao["get_total"])

    return {
        **contexto,
        "distribuicao": distribuicao,
        "get_diario": distribuicao["get_total"],
        "get_semanal": round(distribuicao["get_total"] * 7.0, 2),
        "get_estimado_min": distribuicao["get_estimado_min"],
        "get_estimado_max": distribuicao["get_estimado_max"],
        "consumo_dieta_diario": round(consumo, 2),
        "ajuste_calorico_diario": round(_to_float(ajuste_calorico_diario), 2),
        "consumo_efetivo_diario": round(consumo_efetivo, 2),
        "balanco": balanco,
    }


# =========================================================
# PLANEJAMENTO DE META E PAINEL (DASHBOARD)
# =========================================================

def planejar_meta_usuario(
    usuario_id: int,
    peso_alvo_kg: Numero,
    data_alvo: date,
    consumo_diario_real: Numero | None = None,
    ajuste_calorico_diario: Numero = 0,
    data_inicio: date | None = None,
    data_ref: date | None = None,
    salvar: bool = False,
) -> dict:
    """
    RN08/RN09: planeja a meta usando o perfil e todos os treinos registrados no
    banco, com recálculo dinâmico de TMB/MLG/NEAT/treino. Opcionalmente persiste
    a meta em metas_peso.
    """
    hoje = data_ref or date.today()
    inicio = data_inicio or hoje
    contexto = obter_contexto_usuario(usuario_id, data_ref=hoje)
    treinos = contexto["treinos"]

    if consumo_diario_real is None:
        consumo = _to_float(resumo_dieta_dia(usuario_id, hoje)["total_calorias"])
    else:
        consumo = _to_float(consumo_diario_real)

    get_diario = calcular_metricas_usuario(
        usuario_id,
        consumo_dietetico=consumo,
        data_ref=hoje,
    )["get_diario"]

    plano = planejar_meta_com_semaforo(
        peso_inicial_kg=contexto["peso_kg"],
        peso_alvo_kg=peso_alvo_kg,
        data_alvo=_como_data(data_alvo),
        get_diario=get_diario,
        data_inicio=inicio,
        consumo_diario_real=consumo,
        ajuste_calorico_diario=ajuste_calorico_diario,
        tmb=contexto["tmb"],
        sexo=contexto["sexo"],
        altura_cm=contexto["altura_cm"],
        idade=contexto["idade"],
        neat_fator=contexto["neat_fator"],
        gasto_treino_dep_peso_dia=treinos["gasto_musculacao_dia"] + treinos["gasto_cardio_dia"],
        gasto_treino_fixo_dia=0,
        massa_magra_inicial_kg=contexto["massa_magra_kg"],
        usar_katch_mcardle=contexto["usar_katch_mcardle"],
        fator_calibracao_get=contexto["fator_calibracao_get"],
        gestante_lactante=contexto["gestante_lactante"],
    )

    if salvar:
        plano["meta_id"] = salvar_meta_peso(
            usuario_id=usuario_id,
            peso_inicial_kg=contexto["peso_kg"],
            peso_alvo_kg=_to_float(peso_alvo_kg),
            data_alvo=_como_data(data_alvo),
            ritmo_semanal_kg=plano["ritmo_semanal_kg"],
            deficit_superavit_diario=plano["deficit_superavit_diario"],
            status_saude=plano["status_saude"],
            data_inicio=inicio,
            ritmo_semanal_pct=plano["ritmo_semanal_pct"],
            consumo_alvo_kcal=plano["consumo_alvo_diario"],
        )
    return plano


def obter_painel_usuario(
    usuario_id: int,
    data_ref: date | None = None,
) -> dict:
    """Monta todos os dados do dashboard a partir do banco."""
    hoje = data_ref or date.today()
    metricas = calcular_metricas_usuario(usuario_id, data_ref=hoje)

    dieta = resumo_dieta_dia(usuario_id, hoje)
    consumos = listar_consumos_diarios(usuario_id, 7)
    consumos_diarios = [float(item["total_calorias"]) for item in consumos]
    consumo_medio_7d = (
        round(sum(consumos_diarios) / len(consumos_diarios), 2)
        if consumos_diarios
        else 0.0
    )

    meta_ativa = buscar_meta_ativa(usuario_id)
    plano_meta = None
    if meta_ativa is not None:
        try:
            plano_meta = planejar_meta_usuario(
                usuario_id=usuario_id,
                peso_alvo_kg=meta_ativa["peso_alvo_kg"],
                data_alvo=_como_data(meta_ativa["data_alvo"]),
                consumo_diario_real=metricas["consumo_dieta_diario"],
                data_ref=hoje,
            )
        except Exception as exc:  # meta antiga pode ter dados inválidos
            plano_meta = {**meta_ativa, "erro_recalculo": str(exc)}

    meta_calorica = (
        plano_meta.get("consumo_alvo_diario") if plano_meta is not None else None
    )
    status_meta = (
        plano_meta.get("status_saude") if plano_meta is not None else None
    )
    ritmo_meta = (
        plano_meta.get("ritmo_semanal_kg") if plano_meta is not None else None
    )

    diagnostico = diagnosticar_pontos_fracos(
        distribuicao_get=metricas["distribuicao"],
        neat_fator=metricas["neat_fator"],
        calorias_consumidas=metricas["consumo_dieta_diario"],
        meta_calorica_diaria=meta_calorica,
        peso_kg=metricas["peso_kg"],
        proteinas_g=_to_float(dieta["total_proteinas"]),
        percentual_gordura=metricas["percentual_gordura"],
        sexo=metricas["sexo"],
        idade_cronologica=metricas["idade"],
        idade_metabolica=metricas["avaliacao"].get("idade_metabolica"),
        sessoes_musculacao_semana=metricas["treinos"]["sessoes_musculacao_semana"],
        intensidade_media_musculacao=metricas["treinos"]["intensidade_media_musculacao"],
        minutos_cardio_semana=metricas["treinos"]["minutos_cardio_semana"],
        consumos_diarios=consumos_diarios,
        status_saude_meta=status_meta,
        ritmo_semanal_kg=ritmo_meta,
    )

    return {
        **metricas,
        "dieta_dia": dieta,
        "consumos_7d": consumos,
        "consumos_diarios_7d": consumos_diarios,
        "consumo_medio_7d": consumo_medio_7d,
        "meta_ativa": meta_ativa,
        "plano_meta": plano_meta,
        "diagnostico": diagnostico,
    }


# =========================================================
# OPERAÇÕES DE TREINO (CÁLCULO + PERSISTÊNCIA)
# =========================================================

def salvar_treino_musculacao_usuario(
    usuario_id: int,
    dia_semana: str,
    musculacao_id: int,
    duracao_min: int,
    intensidade: int,
    observacoes: str = "",
    peso_kg: Numero | None = None,
) -> dict:
    """RN02: calcula e salva a sessão de musculação do dia da semana (1 por dia)."""
    dia = _validar_dia_semana(dia_semana)
    if duracao_min <= 0:
        raise ValueError("A duração deve ser maior que zero.")
    if not (1 <= intensidade <= 10):
        raise ValueError("A intensidade deve ser um inteiro entre 1 e 10.")

    categorias = {int(item["id"]): item for item in listar_categorias_musculacao()}
    ref = categorias.get(int(musculacao_id))
    if ref is None:
        raise ValueError("Grupo de musculação não encontrado.")

    if peso_kg is None:
        _, avaliacao = _obter_usuario_e_avaliacao(usuario_id)
        peso = _to_float(avaliacao["peso_kg"])
    else:
        peso = _to_float(peso_kg)

    gasto = calcular_gasto_sessao_musculacao_met(
        peso_kg=peso,
        duracao_min=duracao_min,
        met_base_min=ref["met_base_min"],
        met_base_max=ref["met_base_max"],
        intensidade=intensidade,
    )
    treino_id = salvar_treino_musculacao(
        usuario_id=usuario_id,
        dia_semana=dia,
        musculacao_id=int(musculacao_id),
        duracao_min=int(duracao_min),
        intensidade=int(intensidade),
        calorias_gastas=gasto["calorias_gastas"],
        observacoes=observacoes or "",
    )
    return {
        "id": treino_id,
        "dia_semana": dia,
        "calorias_gastas": gasto["calorias_gastas"],
        "met_calculado": gasto["met_calculado"],
    }


def salvar_treino_cardio_usuario(
    usuario_id: int,
    dia_semana: str,
    cardio_met_id: int,
    duracao_min: int | None = None,
    intensidade: int | None = None,
    calorias_diretas: Numero | None = None,
    observacoes: str = "",
    peso_kg: Numero | None = None,
    inclui_repouso: bool = False,
) -> dict:
    """
    RN03: salva um cardio no dia da semana. Aceita:
    - duração + intensidade 1–10 (calcula MET e kcal), ou
    - calorias diretas (painel/relógio).
    Permite múltiplos cardios no mesmo dia.
    """
    dia = _validar_dia_semana(dia_semana)
    modalidades = {int(item["id"]): item for item in listar_modalidades_cardio()}
    ref = modalidades.get(int(cardio_met_id))
    if ref is None:
        raise ValueError("Modalidade de cardio não encontrada.")

    if peso_kg is None:
        _, avaliacao = _obter_usuario_e_avaliacao(usuario_id)
        peso = _to_float(avaliacao["peso_kg"])
    else:
        peso = _to_float(peso_kg)

    calorias_informadas = calorias_diretas is not None
    if calorias_informadas:
        gasto = calcular_gasto_cardio_direto(
            calorias_informadas_kcal=calorias_diretas,
            peso_kg=peso if inclui_repouso else None,
            duracao_min=duracao_min if inclui_repouso else None,
            inclui_repouso=inclui_repouso,
        )
        met_calculado = None
    else:
        if duracao_min is None or intensidade is None:
            raise ValueError(
                "Informe duração e intensidade, ou informe as calorias diretas."
            )
        if duracao_min <= 0:
            raise ValueError("A duração deve ser maior que zero.")
        if not (1 <= intensidade <= 10):
            raise ValueError("A intensidade deve ser um inteiro entre 1 e 10.")
        gasto = calcular_gasto_cardio(
            peso_kg=peso,
            duracao_min=duracao_min,
            met_min=ref["met_min"],
            met_max=ref["met_max"],
            intensidade=intensidade,
        )
        met_calculado = gasto["met_calculado"]

    treino_id = salvar_treino_cardio(
        usuario_id=usuario_id,
        cardio_met_id=int(cardio_met_id),
        dia_semana=dia,
        duracao_min=int(duracao_min) if duracao_min is not None else None,
        intensidade=int(intensidade) if intensidade is not None else None,
        met_calculado=met_calculado,
        calorias_gastas=gasto["calorias_gastas"],
        observacoes=observacoes or "",
        calorias_informadas=calorias_informadas,
    )
    return {
        "id": treino_id,
        "dia_semana": dia,
        "calorias_gastas": gasto["calorias_gastas"],
        "met_calculado": met_calculado,
    }


def remover_treino_musculacao_usuario(usuario_id: int, dia_semana: str) -> int:
    return deletar_treino_musculacao(usuario_id, _validar_dia_semana(dia_semana))


def remover_treino_cardio_usuario(treino_id: int) -> int:
    return deletar_treino_cardio(treino_id)


# =========================================================
# RN10 — SIMULADOR DE CENÁRIOS ("E SE?")
# =========================================================

def _calcular_musculacao_extra(
    peso_kg: Numero,
    extras: Sequence[dict],
) -> tuple[float, list[dict]]:
    if not extras:
        return 0.0, []
    categorias = {int(item["id"]): item for item in listar_categorias_musculacao()}
    total_semana = 0.0
    detalhes: list[dict] = []

    for idx, item in enumerate(extras):
        categoria_id = item.get("musculacao_id", item.get("categoria_id"))
        if categoria_id is None:
            raise ValueError(f"Musculação extra #{idx + 1}: informe o grupo muscular.")
        ref = categorias.get(int(categoria_id))
        if ref is None:
            raise ValueError(f"Musculação extra #{idx + 1}: grupo não encontrado.")
        duracao = item.get("duracao_min")
        intensidade = item.get("intensidade")
        if duracao is None or intensidade is None:
            raise ValueError(
                f"Musculação extra #{idx + 1}: informe duração e intensidade."
            )
        dias = item.get("dias_por_semana", 1)
        if isinstance(dias, bool) or not isinstance(dias, int) or not (1 <= dias <= 7):
            raise ValueError(
                f"Musculação extra #{idx + 1}: dias por semana deve ser inteiro de 1 a 7."
            )
        gasto = calcular_gasto_sessao_musculacao_met(
            peso_kg=peso_kg,
            duracao_min=duracao,
            met_base_min=ref["met_base_min"],
            met_base_max=ref["met_base_max"],
            intensidade=intensidade,
        )
        total = round(float(gasto["calorias_gastas"]) * dias, 2)
        total_semana += total
        detalhes.append(
            {
                "musculacao_id": int(categoria_id),
                "categoria": ref["categoria"],
                "duracao_min": _to_float(duracao),
                "intensidade": _to_float(intensidade),
                "dias_por_semana": dias,
                "calorias_por_sessao": gasto["calorias_gastas"],
                "calorias_semana": total,
                "met_calculado": gasto["met_calculado"],
            }
        )
    return round(total_semana, 2), detalhes


def _calcular_cardio_extra(
    peso_kg: Numero,
    extras: Sequence[dict],
) -> tuple[float, list[dict]]:
    if not extras:
        return 0.0, []
    modalidades = {int(item["id"]): item for item in listar_modalidades_cardio()}
    total_semana = 0.0
    detalhes: list[dict] = []

    for idx, item in enumerate(extras):
        modalidade_id = item.get("cardio_met_id", item.get("modalidade_id"))
        if modalidade_id is None:
            raise ValueError(f"Cardio extra #{idx + 1}: informe a modalidade.")
        ref = modalidades.get(int(modalidade_id))
        if ref is None:
            raise ValueError(f"Cardio extra #{idx + 1}: modalidade não encontrada.")
        dias = item.get("dias_por_semana", 1)
        if isinstance(dias, bool) or not isinstance(dias, int) or not (1 <= dias <= 7):
            raise ValueError(
                f"Cardio extra #{idx + 1}: dias por semana deve ser inteiro de 1 a 7."
            )

        calorias_diretas = item.get("calorias_diretas")
        if calorias_diretas is not None:
            gasto = calcular_gasto_cardio_direto(calorias_diretas)
            met = None
        else:
            duracao = item.get("duracao_min")
            intensidade = item.get("intensidade")
            if duracao is None or intensidade is None:
                raise ValueError(
                    f"Cardio extra #{idx + 1}: informe duração e intensidade "
                    "(ou calorias diretas)."
                )
            gasto = calcular_gasto_cardio(
                peso_kg=peso_kg,
                duracao_min=duracao,
                met_min=ref["met_min"],
                met_max=ref["met_max"],
                intensidade=intensidade,
            )
            met = gasto["met_calculado"]

        total = round(float(gasto["calorias_gastas"]) * dias, 2)
        total_semana += total
        detalhes.append(
            {
                "cardio_met_id": int(modalidade_id),
                "modalidade": ref["modalidade"],
                "duracao_min": (
                    _to_float(item["duracao_min"])
                    if item.get("duracao_min") is not None
                    else None
                ),
                "intensidade": (
                    _to_float(item["intensidade"])
                    if item.get("intensidade") is not None
                    else None
                ),
                "dias_por_semana": dias,
                "calorias_por_sessao": gasto["calorias_gastas"],
                "calorias_semana": total,
                "met_calculado": met,
            }
        )
    return round(total_semana, 2), detalhes


def simular_cenario_usuario(
    usuario_id: int,
    peso_alvo_kg: Numero | None = None,
    data_alvo: date | None = None,
    consumo_diario_atual: Numero | None = None,
    ajuste_calorico_diario: Numero = 0,
    musc_extras: Sequence[dict] | None = None,
    cardio_extras: Sequence[dict] | None = None,
    data_inicio: date | None = None,
    data_ref: date | None = None,
    dias_grafico: int = 180,
) -> dict:
    """
    RN10: simula um cenário sem alterar dados salvos no banco.

    - Parte de todos os treinos já registrados no banco (musculação e cardio).
    - Permite adicionar sessões extras de musculação (uma por item/dia) e
      cardios extras (modalidade + duração + intensidade + dias por semana).
    - Permite simular uma variação calórica diária na dieta (+/- kcal).
    - Projeta a curva de peso com recálculo diário de TMB/MLG/NEAT/treino,
      gerando uma curva logarítmica/assintótica (decaimento exponencial até o
      equilíbrio) quando a dieta não muda.
    """
    hoje = data_ref or date.today()
    inicio = data_inicio or hoje

    metricas = calcular_metricas_usuario(
        usuario_id,
        consumo_dietetico=consumo_diario_atual,
        data_ref=hoje,
    )
    consumo_base = metricas["consumo_dieta_diario"]
    ajuste = _to_float(ajuste_calorico_diario)

    if peso_alvo_kg is None or data_alvo is None:
        meta_ativa = buscar_meta_ativa(usuario_id)
        if meta_ativa is None:
            raise ValueError(
                "Informe peso-alvo e data-alvo (não há meta ativa cadastrada)."
            )
        if peso_alvo_kg is None:
            peso_alvo_kg = meta_ativa["peso_alvo_kg"]
        if data_alvo is None:
            data_alvo = _como_data(meta_ativa["data_alvo"])

    peso_alvo = _to_float(peso_alvo_kg)
    data_alvo_data = _como_data(data_alvo)
    if data_alvo_data <= inicio:
        raise ValueError("A data-alvo deve ser posterior à data de início da simulação.")

    treinos = metricas["treinos"]
    peso = metricas["peso_kg"]

    extra_musc_semana, detalhes_musc_extra = _calcular_musculacao_extra(
        peso, musc_extras or []
    )
    extra_cardio_semana, detalhes_cardio_extra = _calcular_cardio_extra(
        peso, cardio_extras or []
    )

    sim_musc_semana = treinos["gasto_musculacao_semana"] + extra_musc_semana
    sim_cardio_semana = treinos["gasto_cardio_semana"] + extra_cardio_semana
    sim_musc_dia = sim_musc_semana / 7.0
    sim_cardio_dia = sim_cardio_semana / 7.0

    dist_base = metricas["distribuicao"]
    dist_sim = calcular_distribuicao_get(
        tmb=metricas["tmb"],
        neat_fator=metricas["neat_fator"],
        gasto_musculacao_dia=sim_musc_dia,
        gasto_cardio_dia=sim_cardio_dia,
        fator_calibracao_get=metricas["fator_calibracao_get"],
    )
    get_base = metricas["get_diario"]
    get_sim = dist_sim["get_total"]
    delta_get = round(get_sim - get_base, 2)
    extra_treino_semana = round(extra_musc_semana + extra_cardio_semana, 2)
    delta_get_semana = round(delta_get * 7.0, 2)

    params_comuns = {
        "peso_inicial_kg": peso,
        "peso_alvo_kg": peso_alvo,
        "data_alvo": data_alvo_data,
        "data_inicio": inicio,
        "consumo_diario_real": consumo_base,
        "altura_cm": metricas["altura_cm"],
        "idade": metricas["idade"],
        "sexo": metricas["sexo"],
        "neat_fator": metricas["neat_fator"],
        "massa_magra_inicial_kg": metricas["massa_magra_kg"],
        "usar_katch_mcardle": metricas["usar_katch_mcardle"],
        "fator_calibracao_get": metricas["fator_calibracao_get"],
        "gestante_lactante": metricas["gestante_lactante"],
    }

    plano_base = planejar_meta_com_semaforo(
        **params_comuns,
        get_diario=get_base,
        ajuste_calorico_diario=0,
        tmb=metricas["tmb"],
        gasto_treino_dep_peso_dia=treinos["gasto_musculacao_dia"] + treinos["gasto_cardio_dia"],
        gasto_treino_fixo_dia=0,
    )
    plano_simulado = planejar_meta_com_semaforo(
        **params_comuns,
        get_diario=get_sim,
        ajuste_calorico_diario=ajuste,
        tmb=metricas["tmb"],
        gasto_treino_dep_peso_dia=sim_musc_dia + sim_cardio_dia,
        gasto_treino_fixo_dia=0,
    )

    # Curva longa para o gráfico (mesmo depois da data-alvo) e equilíbrio energético
    dias_para_alvo = max((data_alvo_data - inicio).days, 1)
    dias_curva = min(3650, max(int(dias_grafico), dias_para_alvo + 30))
    simulacao_curva = simular_trajetoria_peso(
        peso_inicial_kg=peso,
        consumo_diario=consumo_base + ajuste,
        altura_cm=metricas["altura_cm"],
        idade=metricas["idade"],
        sexo=metricas["sexo"],
        neat_fator=metricas["neat_fator"],
        gasto_treino_dep_peso_dia=sim_musc_dia + sim_cardio_dia,
        gasto_treino_fixo_dia=0,
        massa_magra_inicial_kg=metricas["massa_magra_kg"],
        usar_katch_mcardle=metricas["usar_katch_mcardle"],
        fator_calibracao_get=metricas["fator_calibracao_get"],
        dias=dias_curva,
        data_inicio=inicio,
        registrar_curva=True,
    )
    simulacao_equilibrio = simular_trajetoria_peso(
        peso_inicial_kg=peso,
        consumo_diario=consumo_base + ajuste,
        altura_cm=metricas["altura_cm"],
        idade=metricas["idade"],
        sexo=metricas["sexo"],
        neat_fator=metricas["neat_fator"],
        gasto_treino_dep_peso_dia=sim_musc_dia + sim_cardio_dia,
        gasto_treino_fixo_dia=0,
        massa_magra_inicial_kg=metricas["massa_magra_kg"],
        usar_katch_mcardle=metricas["usar_katch_mcardle"],
        fator_calibracao_get=metricas["fator_calibracao_get"],
        dias=3650,
        data_inicio=inicio,
        registrar_curva=False,
    )

    dias_antes = plano_base.get("dias_previsao_realista")
    dias_depois = plano_simulado.get("dias_previsao_realista")
    dias_economizados = (
        dias_antes - dias_depois
        if dias_antes is not None and dias_depois is not None
        else None
    )
    consumo_alvo_antes = plano_base["consumo_alvo_diario"]
    consumo_alvo_depois = plano_simulado["consumo_alvo_diario"]

    alerta_meta = None
    if not plano_simulado.get("atinge_meta"):
        equil = plano_simulado.get("peso_equilibrio_kg")
        alerta_meta = (
            "Meta inatingível com esse consumo/rotina"
            + (f": o peso tende ao equilíbrio em {equil:.2f} kg." if equil is not None else ".")
        )

    return {
        "usuario_id": usuario_id,
        "data_inicio": inicio,
        "data_alvo": data_alvo_data,
        "peso_atual_kg": peso,
        "peso_alvo_kg": peso_alvo,
        "tmb": metricas["tmb"],
        "neat_fator": metricas["neat_fator"],
        "get_atual": get_base,
        "get_simulado": get_sim,
        "delta_get_diario": delta_get,
        "delta_get_semanal": delta_get_semana,
        "gasto_treino_base_semana": treinos["gasto_treino_semana"],
        "gasto_treino_simulado_semana": round(sim_musc_semana + sim_cardio_semana, 2),
        "gasto_treino_base_dia": treinos["gasto_treino_dia"],
        "gasto_treino_simulado_dia": round(sim_musc_dia + sim_cardio_dia, 2),
        "gasto_extra_treino_semana": extra_treino_semana,
        "musculacao_extra": detalhes_musc_extra,
        "cardio_extra": detalhes_cardio_extra,
        "distribuicao_base": dist_base,
        "distribuicao_simulada": dist_sim,
        "consumo_base_diario": round(consumo_base, 2),
        "ajuste_calorico_diario": round(ajuste, 2),
        "consumo_simulado_diario": round(consumo_base + ajuste, 2),
        "balanco_base": calcular_balanco_calorico(consumo_base, get_base),
        "balanco_simulado": calcular_balanco_calorico(
            consumo_base + ajuste, get_sim
        ),
        "plano_base": plano_base,
        "plano_simulado": plano_simulado,
        "impacto_prazo": {
            "dias_antes": dias_antes,
            "data_antes": plano_base.get("data_previsao_realista"),
            "dias_depois": dias_depois,
            "data_depois": plano_simulado.get("data_previsao_realista"),
            "dias_economizados": dias_economizados,
            "peso_projetado_antes": plano_base.get("peso_projetado_na_data"),
            "peso_projetado_depois": plano_simulado.get("peso_projetado_na_data"),
        },
        "impacto_dieta": {
            "consumo_alvo_antes": consumo_alvo_antes,
            "consumo_alvo_depois": consumo_alvo_depois,
            "diferenca_kcal_dia": round(consumo_alvo_depois - consumo_alvo_antes, 2),
            "consumo_atual_base": round(consumo_base, 2),
            "consumo_simulado": round(consumo_base + ajuste, 2),
            "ajuste_calorico_diario": round(ajuste, 2),
        },
        "curva_peso": simulacao_curva["curva"],
        "peso_final_curva_kg": simulacao_curva["peso_final_kg"],
        "peso_equilibrio_kg": round(simulacao_equilibrio["peso_final_kg"], 2),
        "atinge_meta": bool(plano_simulado.get("atinge_meta")),
        "mensagem_meta": plano_simulado.get("mensagem_previsao"),
        "alerta_meta": alerta_meta,
        "curva_logaritmica": True,
    }
