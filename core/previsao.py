import math
from datetime import date, timedelta

from core.calculos import (
    Numero,
    _to_float,
    calcular_balanco_calorico,
    calcular_get,
    calcular_media_diaria_treinos_semana,
    interpolar_escala,
)

# =========================================================
# CONSTANTES CONFIGURÁVEIS (confira com Regra de Negocio.md)
# =========================================================

KCAL_POR_KG_PESO = 7700.0

# RN09 - Limites percentuais e calóricos do MD
PERDA_SAUDAVEL_MIN_PCT_SEM = 0.5
PERDA_SAUDAVEL_MAX_PCT_SEM = 1.0
PERDA_ALERTA_MAX_PCT_SEM = 1.5
DEFICIT_SAUDAVEL_MIN_KCAL_DIA = 300.0
DEFICIT_SAUDAVEL_MAX_KCAL_DIA = 750.0
DEFICIT_RISCO_KCAL_DIA = 1000.0
SUPERAVIT_SAUDAVEL_MIN_KCAL_DIA = 200.0
SUPERAVIT_SAUDAVEL_MAX_KCAL_DIA = 500.0

# RN09 - Pisos diários de segurança calórica (kcal/dia)
PISO_CALORICO_M = 1500.0
PISO_CALORICO_F = 1200.0

_MAPA_COR_SEMAFORO = {
    "Saudavel": "verde",
    "Alerta": "amarelo",
    "Risco": "vermelho",
}


def _calcular_data_alvo_segura(
    peso_atual_kg: float,
    peso_alvo_kg: float,
    data_inicio: date,
) -> date | None:
    """Sugere uma data segura para perda usando 1% do peso por semana."""
    if peso_alvo_kg >= peso_atual_kg:
        return None

    peso_a_perder = peso_atual_kg - peso_alvo_kg
    semanas = math.ceil(peso_a_perder / (peso_atual_kg * PERDA_SAUDAVEL_MAX_PCT_SEM / 100.0))
    return data_inicio + timedelta(days=semanas * 7)


# =========================================================
# RN08 - PROJEÇÃO DE META E PREVISÃO REALISTA
# =========================================================

def _calcular_previsao_realista(
    diferenca_kg: float,
    saldo_diario_real: float,
    data_referencia: date,
) -> dict[str, int | date | bool | str | None]:
    """Calcula prazo e data realista com base no saldo diário real."""
    if diferenca_kg == 0.0:
        return {
            "atinge_meta": True,
            "dias_previsao_realista": 0,
            "data_previsao_realista": data_referencia,
            "mensagem_previsao": "Peso atual já está igual ao peso-alvo.",
        }

    # Saldo precisa apontar na mesma direção da meta (ambos negativos ou ambos positivos)
    if diferenca_kg * saldo_diario_real <= 0.0:
        direcao = "déficit" if diferenca_kg < 0 else "superávit"
        return {
            "atinge_meta": False,
            "dias_previsao_realista": None,
            "data_previsao_realista": None,
            "mensagem_previsao": f"Com o consumo atual não há {direcao} para atingir a meta.",
        }

    kcal_total_necessario = abs(diferenca_kg) * KCAL_POR_KG_PESO
    dias = math.ceil(kcal_total_necessario / abs(saldo_diario_real))
    data_prevista = data_referencia + timedelta(days=dias)
    return {
        "atinge_meta": True,
        "dias_previsao_realista": dias,
        "data_previsao_realista": data_prevista,
        "mensagem_previsao": f"Previsão realista de atingir a meta em {dias} dias ({data_prevista.isoformat()}).",
    }


def calcular_meta_peso(
    peso_inicial_kg: Numero,
    peso_alvo_kg: Numero,
    data_alvo: date,
    get_diario: Numero,
    data_inicio: date | None = None,
    consumo_diario_real: Numero | None = None,
    ajuste_calorico_diario: Numero = 0,
) -> dict:
    """
    RN08: Calcula diferença de peso, dias restantes, ajuste calórico diário,
    consumo-alvo e previsão realista (quando consumo_diario_real é informado).
    Os nomes principais batem com as colunas da tabela metas_peso.
    """
    p_ini = _to_float(peso_inicial_kg)
    p_alvo = _to_float(peso_alvo_kg)
    get_val = _to_float(get_diario)
    dt_ini = data_inicio or date.today()

    if p_ini <= 0 or p_alvo <= 0:
        raise ValueError("Os pesos inicial e alvo devem ser maiores que zero.")
    if get_val <= 0:
        raise ValueError("O GET diário deve ser maior que zero.")
    if data_alvo <= dt_ini:
        raise ValueError("A data-alvo deve ser posterior à data de início.")
    ajuste_simulacao = _to_float(ajuste_calorico_diario)

    diferenca_kg = round(p_alvo - p_ini, 2)
    dias_restantes = (data_alvo - dt_ini).days
    semanas_restantes = dias_restantes / 7.0

    kcal_total_meta = diferenca_kg * KCAL_POR_KG_PESO
    ajuste_diario = kcal_total_meta / dias_restantes
    consumo_alvo = get_val + ajuste_diario
    ritmo_semanal = diferenca_kg / semanas_restantes

    if diferenca_kg < 0:
        objetivo = "Perda de peso"
    elif diferenca_kg > 0:
        objetivo = "Ganho de peso"
    else:
        objetivo = "Manutenção"

    resultado = {
        "objetivo": objetivo,
        "peso_inicial_kg": round(p_ini, 2),
        "peso_alvo_kg": round(p_alvo, 2),
        "diferenca_kg": diferenca_kg,
        "data_inicio": dt_ini,
        "data_alvo": data_alvo,
        "dias_restantes": dias_restantes,
        "semanas_restantes": round(semanas_restantes, 2),
        "ritmo_semanal_kg": round(ritmo_semanal, 2),
        "deficit_superavit_diario": round(ajuste_diario, 2),
        "get_diario": round(get_val, 2),
        "consumo_alvo_diario": round(consumo_alvo, 2),
        "saldo_diario_real": None,
        "peso_projetado_na_data": None,
        "atinge_meta": None,
        "dias_previsao_realista": None,
        "data_previsao_realista": None,
        "mensagem_previsao": None,
    }

    if consumo_diario_real is not None:
        consumo_ajustado = _to_float(consumo_diario_real) + ajuste_simulacao
        balanco = calcular_balanco_calorico(consumo_ajustado, get_val)
        saldo_real = balanco["saldo_kcal"]
        peso_projetado = p_ini + (saldo_real * dias_restantes) / KCAL_POR_KG_PESO
        previsao = _calcular_previsao_realista(diferenca_kg, saldo_real, dt_ini)
        resultado.update(
            {
                "saldo_diario_real": saldo_real,
                "peso_projetado_na_data": round(peso_projetado, 2),
                **previsao,
            }
        )

    return resultado


# =========================================================
# RN09 - TAXA SEMANAL E SEMÁFORO DE SAÚDE
# =========================================================

def avaliar_semaforo_saude(
    ritmo_semanal_kg: Numero,
    peso_atual_kg: Numero,
    consumo_alvo_diario: Numero | None = None,
    tmb: Numero | None = None,
    sexo: str | None = None,
    ajuste_calorico_diario: Numero | None = None,
) -> dict:
    """
    RN09: Classifica a taxa semanal de alteração e a segurança calórica.
    status_saude retorna exatamente 'Saudavel', 'Alerta' ou 'Risco'
    para respeitar a constraint CHECK da tabela metas_peso no PostgreSQL.
    """
    ritmo = _to_float(ritmo_semanal_kg)
    peso = _to_float(peso_atual_kg)
    if peso <= 0:
        raise ValueError("O peso atual deve ser maior que zero.")

    taxa_abs = abs(ritmo)
    pct_peso_semana = (taxa_abs / peso) * 100.0
    status = "Saudavel"
    motivos: list[str] = []

    def _elevar_status(novo: str, motivo: str) -> None:
        nonlocal status
        ordem = {"Saudavel": 0, "Alerta": 1, "Risco": 2}
        if ordem[novo] > ordem[status]:
            status = novo
        motivos.append(motivo)

    ajuste = _to_float(ajuste_calorico_diario) if ajuste_calorico_diario is not None else None
    deficit = abs(ajuste) if ajuste is not None and ajuste < 0 else None
    faixa_deficit_saudavel = (
        deficit is not None
        and DEFICIT_SAUDAVEL_MIN_KCAL_DIA <= deficit <= DEFICIT_SAUDAVEL_MAX_KCAL_DIA
    )
    faixa_perda_saudavel = (
        PERDA_SAUDAVEL_MIN_PCT_SEM <= pct_peso_semana <= PERDA_SAUDAVEL_MAX_PCT_SEM
    )

    # 1. Avaliação do ritmo semanal conforme a RN09
    if ritmo < 0:
        if (
            pct_peso_semana > PERDA_ALERTA_MAX_PCT_SEM
            or (deficit is not None and deficit > DEFICIT_RISCO_KCAL_DIA)
        ):
            _elevar_status(
                "Risco",
                "Perda acima de 1,5%/semana ou déficit superior a 1.000 kcal/dia.",
            )
        elif (
            pct_peso_semana > PERDA_SAUDAVEL_MAX_PCT_SEM
            and not faixa_deficit_saudavel
        ):
            _elevar_status(
                "Alerta",
                "Perda acima de 1,0%/semana.",
            )
    elif ritmo > 0:
        superavit = ajuste if ajuste is not None and ajuste > 0 else None
        if superavit is not None and superavit > SUPERAVIT_SAUDAVEL_MAX_KCAL_DIA:
            _elevar_status(
                "Alerta",
                "Superávit acima de 500 kcal/dia.",
            )

    # 2. Avaliação opcional de segurança do consumo-alvo
    if consumo_alvo_diario is not None:
        consumo = _to_float(consumo_alvo_diario)
        if consumo <= 0:
            _elevar_status("Risco", "Consumo-alvo calculado é menor ou igual a zero kcal/dia.")
        else:
            if sexo is not None:
                sexo_norm = sexo.strip().upper()
                if sexo_norm not in ("M", "F"):
                    raise ValueError("Sexo deve ser 'M' ou 'F'.")
                piso = PISO_CALORICO_M if sexo_norm == "M" else PISO_CALORICO_F
                if consumo < piso:
                    _elevar_status(
                        "Risco",
                        f"Consumo-alvo ({consumo:.0f} kcal) está abaixo do piso mínimo ({piso:.0f} kcal).",
                    )
            if tmb is not None and consumo < _to_float(tmb):
                _elevar_status(
                    "Alerta",
                    f"Consumo-alvo ({consumo:.0f} kcal) está abaixo da TMB ({_to_float(tmb):.0f} kcal).",
                )

    if ritmo < 0:
        if status == "Saudavel" and not (faixa_perda_saudavel or faixa_deficit_saudavel):
            motivos.append("Perda abaixo da faixa mínima do MD; mantida como Saudável por baixo risco.")

    if not motivos:
        motivos.append("Ritmo semanal e meta calórica dentro da faixa saudável.")

    return {
        "ritmo_semanal_kg": round(ritmo, 2),
        "taxa_semanal_abs_kg": round(taxa_abs, 2),
        "percentual_peso_semana": round(pct_peso_semana, 2),
        "status_saude": status,
        "cor_semaforo": _MAPA_COR_SEMAFORO[status],
        "motivos": motivos,
    }


def planejar_meta_com_semaforo(
    peso_inicial_kg: Numero,
    peso_alvo_kg: Numero,
    data_alvo: date,
    get_diario: Numero,
    data_inicio: date | None = None,
    consumo_diario_real: Numero | None = None,
    ajuste_calorico_diario: Numero = 0,
    tmb: Numero | None = None,
    sexo: str | None = None,
) -> dict:
    """Combina RN08 e RN09 e devolve o payload pronto para queries.salvar_meta_peso()."""
    meta = calcular_meta_peso(
        peso_inicial_kg=peso_inicial_kg,
        peso_alvo_kg=peso_alvo_kg,
        data_alvo=data_alvo,
        get_diario=get_diario,
        data_inicio=data_inicio,
        consumo_diario_real=consumo_diario_real,
        ajuste_calorico_diario=ajuste_calorico_diario,
    )
    semaforo = avaliar_semaforo_saude(
        ritmo_semanal_kg=meta["ritmo_semanal_kg"],
        peso_atual_kg=peso_inicial_kg,
        consumo_alvo_diario=meta["consumo_alvo_diario"],
        tmb=tmb,
        sexo=sexo,
        ajuste_calorico_diario=meta["deficit_superavit_diario"],
    )
    data_alvo_segura = None
    if semaforo["status_saude"] == "Risco":
        data_alvo_segura = _calcular_data_alvo_segura(
            peso_atual_kg=_to_float(peso_inicial_kg),
            peso_alvo_kg=_to_float(peso_alvo_kg),
            data_inicio=meta["data_inicio"],
        )
    return {
        **meta,
        "status_saude": semaforo["status_saude"],
        "cor_semaforo": semaforo["cor_semaforo"],
        "percentual_peso_semana": semaforo["percentual_peso_semana"],
        "motivos_semaforo": semaforo["motivos"],
        "data_alvo_segura": data_alvo_segura,
    }


# =========================================================
# RN10 - SIMULADOR (IMPACTO NO PRAZO E IMPACTO NA DIETA)
# =========================================================

def simular_impacto_treino(
    tmb: Numero,
    neat_fator: Numero,
    peso_atual_kg: Numero,
    peso_alvo_kg: Numero,
    data_alvo: date,
    consumo_diario_atual: Numero,
    gasto_musculacao_dia_atual: Numero = 0,
    gasto_cardio_dia_atual: Numero = 0,
    dias_treino_extra: int = 1,
    intensidade: Numero = 5,
    kcal_sessao_extra_musculacao: Numero = 0,
    kcal_sessao_extra_musculacao_max: Numero | None = None,
    kcal_sessao_extra_cardio: Numero = 0,
    kcal_sessao_extra_cardio_max: Numero | None = None,
    ajuste_calorico_diario: Numero = 0,
    data_inicio: date | None = None,
) -> dict:
    """
    RN10: Simula adicionar (ou alterar) treinos semanais usando a regra de GET e RN04.
    Calcula:
    - Impacto no prazo (mantendo consumo_diario_atual).
    - Impacto na dieta (mantendo data_alvo).
    """
    if (
        isinstance(dias_treino_extra, bool)
        or not isinstance(dias_treino_extra, int)
        or not 1 <= dias_treino_extra <= 3
    ):
        raise ValueError("A simulação permite adicionar apenas 1, 2 ou 3 dias de treino.")

    k_musc_min = _to_float(kcal_sessao_extra_musculacao)
    k_musc_max = _to_float(kcal_sessao_extra_musculacao_max) if kcal_sessao_extra_musculacao_max is not None else k_musc_min
    k_cardio_min = _to_float(kcal_sessao_extra_cardio)
    k_cardio_max = _to_float(kcal_sessao_extra_cardio_max) if kcal_sessao_extra_cardio_max is not None else k_cardio_min

    if k_musc_min < 0 or k_musc_max < k_musc_min:
        raise ValueError("As calorias mínimas/máximas da musculação são inválidas.")
    if k_cardio_min < 0 or k_cardio_max < k_cardio_min:
        raise ValueError("As calorias mínimas/máximas do cardio são inválidas.")

    k_musc = interpolar_escala(k_musc_min, k_musc_max, intensidade)
    k_cardio = interpolar_escala(k_cardio_min, k_cardio_max, intensidade)

    # Média diária extra (RN04: somatório semanal / 7)
    delta_musc_dia = calcular_media_diaria_treinos_semana(k_musc * dias_treino_extra)
    delta_cardio_dia = calcular_media_diaria_treinos_semana(k_cardio * dias_treino_extra)

    musc_atual = _to_float(gasto_musculacao_dia_atual)
    cardio_atual = _to_float(gasto_cardio_dia_atual)
    musc_simulado = musc_atual + delta_musc_dia
    cardio_simulado = cardio_atual + delta_cardio_dia

    if musc_simulado < 0 or cardio_simulado < 0:
        raise ValueError("O gasto diário simulado de treino não pode ficar negativo.")

    # GET atual e simulado reaproveitando core/calculos.py (inclui ETA de 10%)
    get_atual = calcular_get(tmb, neat_fator, musc_atual, cardio_atual)["get_total"]
    get_simulado = calcular_get(tmb, neat_fator, musc_simulado, cardio_simulado)["get_total"]
    delta_get = round(get_simulado - get_atual, 2)

    dt_ini = data_inicio or date.today()
    cenario_atual = calcular_meta_peso(
        peso_inicial_kg=peso_atual_kg,
        peso_alvo_kg=peso_alvo_kg,
        data_alvo=data_alvo,
        get_diario=get_atual,
        data_inicio=dt_ini,
        consumo_diario_real=consumo_diario_atual,
        ajuste_calorico_diario=ajuste_calorico_diario,
    )
    cenario_simulado = calcular_meta_peso(
        peso_inicial_kg=peso_atual_kg,
        peso_alvo_kg=peso_alvo_kg,
        data_alvo=data_alvo,
        get_diario=get_simulado,
        data_inicio=dt_ini,
        consumo_diario_real=consumo_diario_atual,
        ajuste_calorico_diario=ajuste_calorico_diario,
    )

    dias_antes = cenario_atual["dias_previsao_realista"]
    dias_depois = cenario_simulado["dias_previsao_realista"]
    dias_economizados = (
        dias_antes - dias_depois
        if dias_antes is not None and dias_depois is not None
        else None
    )

    # Impacto na dieta mantendo o mesmo prazo (data_alvo)
    consumo_alvo_antes = cenario_atual["consumo_alvo_diario"]
    consumo_alvo_depois = cenario_simulado["consumo_alvo_diario"]
    delta_consumo_diario = round(consumo_alvo_depois - consumo_alvo_antes, 2)

    return {
        "dias_treino_extra": dias_treino_extra,
        "intensidade": _to_float(intensidade),
        "delta_musculacao_diario": round(delta_musc_dia, 2),
        "delta_cardio_diario": round(delta_cardio_dia, 2),
        "get_atual": get_atual,
        "get_simulado": get_simulado,
        "delta_get_diario": delta_get,
        "impacto_prazo": {
            "dias_antes": dias_antes,
            "data_antes": cenario_atual["data_previsao_realista"],
            "dias_depois": dias_depois,
            "data_depois": cenario_simulado["data_previsao_realista"],
            "dias_economizados": dias_economizados,
            "peso_projetado_antes": cenario_atual["peso_projetado_na_data"],
            "peso_projetado_depois": cenario_simulado["peso_projetado_na_data"],
        },
        "impacto_dieta": {
            "consumo_alvo_antes": consumo_alvo_antes,
            "consumo_alvo_depois": consumo_alvo_depois,
            "diferenca_kcal_dia": delta_consumo_diario,
        },
    }


# =========================================================
# TESTE RÁPIDO NO TERMINAL (python -m core.previsao)
# =========================================================
if __name__ == "__main__":
    hoje = date(2026, 12, 22)
    alvo = date(2027, 4, 21)  # 120 dias

    get_info = calcular_get(1800, 0.20, gasto_musculacao_dia=250, gasto_cardio_dia=150)
    plano = planejar_meta_com_semaforo(
        peso_inicial_kg=85,
        peso_alvo_kg=77,
        data_alvo=alvo,
        get_diario=get_info["get_total"],
        data_inicio=hoje,
        consumo_diario_real=2500,
        tmb=1800,
        sexo="M",
    )
    print("RN08 + RN09 Plano:", plano)

    sim = simular_impacto_treino(
        tmb=1800,
        neat_fator=0.20,
        peso_atual_kg=85,
        peso_alvo_kg=77,
        data_alvo=alvo,
        consumo_diario_atual=2500,
        gasto_musculacao_dia_atual=250,
        gasto_cardio_dia_atual=150,
        dias_treino_extra=3,
        intensidade=7,
        kcal_sessao_extra_cardio=420,
        kcal_sessao_extra_cardio_max=620,
        data_inicio=hoje,
    )
    print("RN10 Simulação:", sim)