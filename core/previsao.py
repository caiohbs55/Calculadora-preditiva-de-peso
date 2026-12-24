import math
from collections.abc import Sequence
from datetime import date, timedelta

from core.calculos import (
    Numero,
    _to_float,
    calcular_balanco_calorico,
    calcular_gasto_cardio,
    calcular_gasto_sessao_musculacao_met,
    calcular_get,
    calcular_media_diaria_treinos_semana,
    calcular_tmb,
    interpolar_escala,
    validar_perfil_clinico,
)

# =========================================================
# CONSTANTES CONFIGURÁVEIS (confira com Regra de Negocio.md)
# =========================================================

KCAL_POR_KG_PESO = 7700.0
FORBES_C = 10.4

# RN08 - Adaptação metabólica durante a simulação.
# A TMB (e, por consequência, o NEAT calculado sobre ela) sofre uma redução
# progressiva conforme o peso perdido, simulando a termogênese adaptativa que
# freia a perda de peso. O teto é 30% da TMB, atingido com 15% de peso perdido.
ADAPTACAO_METABOLICA_MAX = 0.30
ADAPTACAO_METABOLICA_POR_FRACAO_PERDIDA = 2.0

# RN04 - Faixa aceita para o multiplicador de NEAT (referência no banco: 0.08 a 0.16)
NEAT_FATOR_MIN = 0.05
NEAT_FATOR_MAX = 0.50

# RN09 - Limites percentuais e calóricos do MD
PERDA_SAUDAVEL_MIN_PCT_SEM = 0.5
PERDA_SAUDAVEL_MAX_PCT_SEM = 1.0
PERDA_ALERTA_MAX_PCT_SEM = 1.5
DEFICIT_SAUDAVEL_MIN_KCAL_DIA = 300.0
DEFICIT_SAUDAVEL_MAX_KCAL_DIA = 750.0
DEFICIT_RISCO_KCAL_DIA = 1000.0

GANHO_SAUDAVEL_MAX_PCT_SEM = 0.5
GANHO_ALERTA_MAX_PCT_SEM = 1.0
SUPERAVIT_SAUDAVEL_MIN_KCAL_DIA = 200.0
SUPERAVIT_SAUDAVEL_MAX_KCAL_DIA = 500.0
SUPERAVIT_RISCO_KCAL_DIA = 1000.0

# RN09 - Pisos diários de segurança calórica (kcal/dia)
PISO_CALORICO_M = 1500.0
PISO_CALORICO_F = 1200.0

_MAPA_COR_SEMAFORO = {
    "Saudavel": "verde",
    "Alerta": "amarelo",
    "Risco": "vermelho",
}


def _calcular_tmb_dinamica(
    peso_kg: float,
    altura_cm: float,
    idade: int,
    sexo: str,
    mlg_kg: float | None = None,
    usar_katch_mcardle: bool = False,
) -> float:
    """Calcula a TMB do dia t na simulação (Katch-McArdle com MLG dinâmica ou Mifflin-St Jeor)."""
    if usar_katch_mcardle and mlg_kg is not None:
        return 370.0 + (21.6 * mlg_kg)
    sexo_norm = sexo.strip().upper()
    if sexo_norm == "M":
        return (10.0 * peso_kg) + (6.25 * altura_cm) - (5.0 * idade) + 5.0
    return (10.0 * peso_kg) + (6.25 * altura_cm) - (5.0 * idade) - 161.0


def simular_trajetoria_peso(
    peso_inicial_kg: Numero,
    consumo_diario: Numero,
    altura_cm: Numero,
    idade: int,
    sexo: str,
    neat_fator: Numero,
    gasto_treino_dep_peso_dia: Numero = 0,
    gasto_treino_fixo_dia: Numero = 0,
    massa_magra_inicial_kg: Numero | None = None,
    usar_katch_mcardle: bool = False,
    fator_calibracao_get: Numero = 1.0,
    dias: int | None = None,
    peso_alvo_kg: Numero | None = None,
    data_inicio: date | None = None,
    max_dias: int = 3650,
    registrar_curva: bool = True,
) -> dict:
    """
    RN08 / RN10: Simula dia a dia a evolução do peso com recálculo contínuo de:
    - TMB_t (Mifflin-St Jeor com P_t, ou Katch-McArdle com MLG_t pela regra de Forbes)
    - Adaptação metabólica: TMB_t é reduzida progressivamente conforme o peso perdido
    - NEAT_t = TMB_ajustada_t * neat_fator
    - G_treino_t = G_treino_dep_peso_0 * (P_t / P_0) + G_treino_fixo
    - GET_t = (TMB_ajustada_t + NEAT_t + G_treino_t) * 1.10 * fator_calibracao_get
    Produz decaimento exponencial até equilíbrio energético (platô), sem piso
    artificial de peso.
    """
    p0 = _to_float(peso_inicial_kg)
    consumo = _to_float(consumo_diario)
    altura = _to_float(altura_cm)
    fator = _to_float(neat_fator)
    treino_dep_0 = _to_float(gasto_treino_dep_peso_dia)
    treino_fixo = _to_float(gasto_treino_fixo_dia)
    calib = _to_float(fator_calibracao_get)
    dt_ini = data_inicio or date.today()

    if p0 <= 0 or altura <= 0 or calib <= 0:
        raise ValueError("Peso, altura e fator de calibração devem ser maiores que zero.")
    if not (NEAT_FATOR_MIN <= fator <= NEAT_FATOR_MAX):
        raise ValueError(
            f"O fator de NEAT deve estar entre {NEAT_FATOR_MIN:.2f} e {NEAT_FATOR_MAX:.2f}."
        )

    p_t = p0
    mlg_t = _to_float(massa_magra_inicial_kg) if massa_magra_inicial_kg is not None else None
    p_alvo = _to_float(peso_alvo_kg) if peso_alvo_kg is not None else None
    limite_dias = dias if dias is not None else max_dias
    if limite_dias <= 0:
        raise ValueError("A quantidade de dias da simulação deve ser maior que zero.")
    if p_alvo is not None and p_alvo <= 0:
        raise ValueError("O peso-alvo deve ser maior que zero.")

    curva: list[dict] = []
    if p_alvo is not None and abs(p_t - p_alvo) <= 1e-6:
        return {
            "peso_final_kg": round(p_t, 4),
            "atinge_meta": True,
            "dias_para_meta": 0,
            "data_prevista": dt_ini,
            "peso_equilibrio_kg": round(p_t, 2),
            "curva": curva,
        }

    atinge_meta = p_alvo is None
    dias_para_meta = None
    peso_equilibrio: float | None = None

    for t in range(limite_dias):
        tmb_t = _calcular_tmb_dinamica(p_t, altura, idade, sexo, mlg_t, usar_katch_mcardle)

        # Coeficiente de adaptação metabólica: quanto mais peso foi perdido,
        # maior a redução adaptativa da TMB (e do NEAT, que é proporcional a ela).
        fracao_perdida = max(0.0, (p0 - p_t) / p0)
        adaptacao = min(
            ADAPTACAO_METABOLICA_MAX,
            fracao_perdida * ADAPTACAO_METABOLICA_POR_FRACAO_PERDIDA,
        )
        tmb_ajustada = tmb_t * (1.0 - adaptacao)

        neat_t = tmb_ajustada * fator
        treino_t = treino_dep_0 * (p_t / p0) + treino_fixo
        get_t = (tmb_ajustada + neat_t + treino_t) * 1.10 * calib
        saldo_t = consumo - get_t
        delta_p_t = saldo_t / KCAL_POR_KG_PESO

        if registrar_curva:
            curva.append(
                {
                    "dia": t,
                    "data": dt_ini + timedelta(days=t),
                    "peso_kg": round(p_t, 2),
                    "tmb": round(tmb_ajustada, 2),
                    "adaptacao_metabolica_pct": round(adaptacao * 100.0, 2),
                    "get_diario": round(get_t, 2),
                    "saldo_kcal": round(saldo_t, 2),
                    "mlg_kg": round(mlg_t, 2) if mlg_t is not None else None,
                }
            )

        # Sem piso artificial de peso: o equilíbrio surge da própria dinâmica
        # energética (TMB + adaptação metabólica + NEAT + treino).
        p_prox = p_t + delta_p_t
        if p_prox < 0.0:
            p_prox = 0.0

        # Regra de Forbes para atualização da massa magra quando Katch-McArdle está ativo
        if usar_katch_mcardle and mlg_t is not None:
            mg_t = max(0.0, p_t - mlg_t)
            fracao_mlg = FORBES_C / (FORBES_C + mg_t)
            mlg_t = max(1.0, min(p_prox, mlg_t + (p_prox - p_t) * fracao_mlg))

        # Checagem de atingimento de meta quando simulando em modo até meta
        if dias is None and p_alvo is not None:
            if (p0 > p_alvo and p_prox <= p_alvo) or (p0 < p_alvo and p_prox >= p_alvo):
                atinge_meta = True
                dias_para_meta = t + 1
                p_t = p_prox
                break
            # Saldo aponta na direção oposta ou estagnou em equilíbrio antes da meta
            if t == 0 and (p_alvo - p0) * saldo_t <= 0.0:
                atinge_meta = False
                peso_equilibrio = round(p_t, 2)
                break
            if abs(p_prox - p_t) < 1e-4:
                atinge_meta = False
                peso_equilibrio = round(p_prox, 2)
                p_t = p_prox
                break

        p_t = p_prox

    if dias is None and p_alvo is not None and not atinge_meta and peso_equilibrio is None:
        peso_equilibrio = round(p_t, 2)

    data_prevista = (dt_ini + timedelta(days=dias_para_meta)) if dias_para_meta is not None else None
    return {
        "peso_final_kg": round(p_t, 4),
        "atinge_meta": atinge_meta,
        "dias_para_meta": dias_para_meta,
        "data_prevista": data_prevista,
        "peso_equilibrio_kg": peso_equilibrio,
        "curva": curva,
    }


def calcular_consumo_alvo_dinamico(
    peso_inicial_kg: Numero,
    peso_alvo_kg: Numero,
    dias_restantes: int,
    altura_cm: Numero,
    idade: int,
    sexo: str,
    neat_fator: Numero,
    gasto_treino_dep_peso_dia: Numero = 0,
    gasto_treino_fixo_dia: Numero = 0,
    massa_magra_inicial_kg: Numero | None = None,
    usar_katch_mcardle: bool = False,
    fator_calibracao_get: Numero = 1.0,
) -> float:
    """
    RN08 (item 4): Encontra por busca binária o Consumo Alvo diário constante C_alvo
    que faz P_D atingir peso_alvo_kg ao final de dias_restantes considerando a redução
    progressiva de TMB, NEAT e treino ao longo do trajeto.
    """
    if dias_restantes <= 0:
        raise ValueError("Dias restantes deve ser maior que zero.")

    p_alvo = _to_float(peso_alvo_kg)
    baixo = 100.0
    alto = 12000.0

    for _ in range(50):
        meio = (baixo + alto) / 2.0
        sim = simular_trajetoria_peso(
            peso_inicial_kg=peso_inicial_kg,
            consumo_diario=meio,
            altura_cm=altura_cm,
            idade=idade,
            sexo=sexo,
            neat_fator=neat_fator,
            gasto_treino_dep_peso_dia=gasto_treino_dep_peso_dia,
            gasto_treino_fixo_dia=gasto_treino_fixo_dia,
            massa_magra_inicial_kg=massa_magra_inicial_kg,
            usar_katch_mcardle=usar_katch_mcardle,
            fator_calibracao_get=fator_calibracao_get,
            dias=dias_restantes,
            registrar_curva=False,
        )
        p_final = sim["peso_final_kg"]
        if abs(p_final - p_alvo) <= 0.005:
            return round(meio, 2)
        if p_final < p_alvo:
            baixo = meio
        else:
            alto = meio

    return round((baixo + alto) / 2.0, 2)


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
    altura_cm: Numero | None = None,
    idade: int | None = None,
    sexo: str | None = None,
    neat_fator: Numero | None = None,
    gasto_treino_dep_peso_dia: Numero = 0,
    gasto_treino_fixo_dia: Numero = 0,
    massa_magra_inicial_kg: Numero | None = None,
    usar_katch_mcardle: bool = False,
    fator_calibracao_get: Numero = 1.0,
) -> dict:
    """
    RN08: Calcula diferença de peso, dias restantes, ajuste calórico diário,
    consumo-alvo e previsão realista.
    Quando altura_cm, idade, sexo e neat_fator são informados, utiliza o cálculo
    dinâmico com recálculo de TMB/MLG (Forbes)/NEAT/treino e busca binária.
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
    ritmo_semanal = diferenca_kg / semanas_restantes
    ritmo_semanal_pct = (abs(ritmo_semanal) / p_ini) * 100.0

    modo_dinamico = (
        altura_cm is not None
        and idade is not None
        and sexo is not None
        and neat_fator is not None
    )

    if modo_dinamico:
        consumo_alvo = calcular_consumo_alvo_dinamico(
            peso_inicial_kg=p_ini,
            peso_alvo_kg=p_alvo,
            dias_restantes=dias_restantes,
            altura_cm=altura_cm,
            idade=idade,
            sexo=sexo,
            neat_fator=neat_fator,
            gasto_treino_dep_peso_dia=gasto_treino_dep_peso_dia,
            gasto_treino_fixo_dia=gasto_treino_fixo_dia,
            massa_magra_inicial_kg=massa_magra_inicial_kg,
            usar_katch_mcardle=usar_katch_mcardle,
            fator_calibracao_get=fator_calibracao_get,
        )
    else:
        consumo_alvo = get_val + ajuste_diario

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
        "ritmo_semanal_pct": round(ritmo_semanal_pct, 2),
        "deficit_superavit_diario": round(ajuste_diario, 2),
        "get_diario": round(get_val, 2),
        "consumo_alvo_diario": round(consumo_alvo, 2),
        "saldo_diario_real": None,
        "peso_projetado_na_data": None,
        "atinge_meta": None,
        "dias_previsao_realista": None,
        "data_previsao_realista": None,
        "peso_equilibrio_kg": None,
        "curva_peso": None,
        "mensagem_previsao": None,
    }

    if consumo_diario_real is not None:
        consumo_ajustado = _to_float(consumo_diario_real) + ajuste_simulacao
        balanco = calcular_balanco_calorico(consumo_ajustado, get_val)
        saldo_real = balanco["saldo_kcal"]

        if modo_dinamico:
            sim_prazo = simular_trajetoria_peso(
                peso_inicial_kg=p_ini,
                consumo_diario=consumo_ajustado,
                altura_cm=altura_cm,
                idade=idade,
                sexo=sexo,
                neat_fator=neat_fator,
                gasto_treino_dep_peso_dia=gasto_treino_dep_peso_dia,
                gasto_treino_fixo_dia=gasto_treino_fixo_dia,
                massa_magra_inicial_kg=massa_magra_inicial_kg,
                usar_katch_mcardle=usar_katch_mcardle,
                fator_calibracao_get=fator_calibracao_get,
                dias=dias_restantes,
                data_inicio=dt_ini,
            )
            sim_meta = simular_trajetoria_peso(
                peso_inicial_kg=p_ini,
                consumo_diario=consumo_ajustado,
                altura_cm=altura_cm,
                idade=idade,
                sexo=sexo,
                neat_fator=neat_fator,
                gasto_treino_dep_peso_dia=gasto_treino_dep_peso_dia,
                gasto_treino_fixo_dia=gasto_treino_fixo_dia,
                massa_magra_inicial_kg=massa_magra_inicial_kg,
                usar_katch_mcardle=usar_katch_mcardle,
                fator_calibracao_get=fator_calibracao_get,
                peso_alvo_kg=p_alvo,
                data_inicio=dt_ini,
                registrar_curva=False,
            )
            if sim_meta["atinge_meta"]:
                msg = (
                    f"Previsão dinâmica de atingir a meta em {sim_meta['dias_para_meta']} dias "
                    f"({sim_meta['data_prevista'].isoformat()})."
                )
            else:
                msg = (
                    f"Meta inatingível com esse consumo: o peso tende ao equilíbrio em "
                    f"{sim_meta['peso_equilibrio_kg']:.2f} kg."
                )
            resultado.update(
                {
                    "saldo_diario_real": saldo_real,
                    "peso_projetado_na_data": round(sim_prazo["peso_final_kg"], 2),
                    "atinge_meta": sim_meta["atinge_meta"],
                    "dias_previsao_realista": sim_meta["dias_para_meta"],
                    "data_previsao_realista": sim_meta["data_prevista"],
                    "peso_equilibrio_kg": sim_meta["peso_equilibrio_kg"],
                    "curva_peso": sim_prazo["curva"],
                    "mensagem_previsao": msg,
                }
            )
        else:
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
    RN09: Classifica a taxa percentual semanal e a segurança calórica com
    precedência estrita: 1º Risco (Vermelho) -> 2º Alerta (Amarelo) -> 3º Saudavel (Verde).
    """
    ritmo = _to_float(ritmo_semanal_kg)
    peso = _to_float(peso_atual_kg)
    if peso <= 0:
        raise ValueError("O peso atual deve ser maior que zero.")

    taxa_abs = abs(ritmo)
    pct_peso_semana = (taxa_abs / peso) * 100.0
    ajuste = _to_float(ajuste_calorico_diario) if ajuste_calorico_diario is not None else None
    consumo = _to_float(consumo_alvo_diario) if consumo_alvo_diario is not None else None
    tmb_val = _to_float(tmb) if tmb is not None else None

    piso: float | None = None
    if sexo is not None:
        sexo_norm = sexo.strip().upper()
        if sexo_norm not in ("M", "F"):
            raise ValueError("Sexo deve ser 'M' ou 'F'.")
        piso = PISO_CALORICO_M if sexo_norm == "M" else PISO_CALORICO_F

    motivos_risco: list[str] = []
    motivos_alerta: list[str] = []
    motivos_saudavel: list[str] = []

    if ritmo < 0:
        deficit = abs(ajuste) if ajuste is not None and ajuste < 0 else None
        if pct_peso_semana > PERDA_ALERTA_MAX_PCT_SEM:
            motivos_risco.append("Perda semanal acima de 1,5% do peso corporal.")
        if deficit is not None and deficit > DEFICIT_RISCO_KCAL_DIA:
            motivos_risco.append("Déficit diário médio superior a 1.000 kcal/dia.")
        if consumo is not None:
            if consumo <= 0:
                motivos_risco.append("Consumo-alvo calculado é menor ou igual a zero kcal/dia.")
            elif piso is not None and consumo < piso:
                motivos_risco.append(
                    f"Consumo-alvo ({consumo:.0f} kcal) está abaixo do piso mínimo ({piso:.0f} kcal)."
                )

        if PERDA_SAUDAVEL_MAX_PCT_SEM < pct_peso_semana <= PERDA_ALERTA_MAX_PCT_SEM:
            motivos_alerta.append("Perda semanal entre 1,0% e 1,5% do peso corporal.")
        if consumo is not None and tmb_val is not None and consumo < tmb_val:
            motivos_alerta.append(
                f"Consumo-alvo ({consumo:.0f} kcal) está abaixo da TMB ({tmb_val:.0f} kcal)."
            )

        if not motivos_risco and not motivos_alerta:
            if pct_peso_semana < PERDA_SAUDAVEL_MIN_PCT_SEM:
                motivos_saudavel.append("Perda abaixo de 0,5%/semana; mantida como Saudável por baixo risco.")
            else:
                motivos_saudavel.append("Ritmo semanal e meta calórica dentro da faixa saudável.")

    elif ritmo > 0:
        superavit = ajuste if ajuste is not None and ajuste > 0 else None
        if pct_peso_semana > GANHO_ALERTA_MAX_PCT_SEM:
            motivos_risco.append("Ganho semanal acima de 1,0% do peso corporal.")
        if superavit is not None and superavit > SUPERAVIT_RISCO_KCAL_DIA:
            motivos_risco.append("Superávit diário médio superior a 1.000 kcal/dia.")

        if GANHO_SAUDAVEL_MAX_PCT_SEM < pct_peso_semana <= GANHO_ALERTA_MAX_PCT_SEM:
            motivos_alerta.append("Ganho semanal entre 0,5% e 1,0% do peso corporal.")
        if superavit is not None and SUPERAVIT_SAUDAVEL_MAX_KCAL_DIA < superavit <= SUPERAVIT_RISCO_KCAL_DIA:
            motivos_alerta.append("Superávit entre 500 e 1.000 kcal/dia.")

        if not motivos_risco and not motivos_alerta:
            motivos_saudavel.append("Ganho de peso e superávit dentro da faixa saudável.")

    else:
        motivos_saudavel.append("Meta de manutenção de peso.")

    # Precedência estrita: Vermelho -> Amarelo -> Verde
    if motivos_risco:
        status = "Risco"
        motivos = motivos_risco + motivos_alerta
    elif motivos_alerta:
        status = "Alerta"
        motivos = motivos_alerta
    else:
        status = "Saudavel"
        motivos = motivos_saudavel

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
    altura_cm: Numero | None = None,
    idade: int | None = None,
    neat_fator: Numero | None = None,
    gasto_treino_dep_peso_dia: Numero = 0,
    gasto_treino_fixo_dia: Numero = 0,
    massa_magra_inicial_kg: Numero | None = None,
    usar_katch_mcardle: bool = False,
    fator_calibracao_get: Numero = 1.0,
    gestante_lactante: bool = False,
) -> dict:
    """Combina RN08, RN09 e validações clínicas e devolve o payload pronto para salvar_meta_peso()."""
    if idade is not None or gestante_lactante or (altura_cm is not None):
        erros = validar_perfil_clinico(
            idade=idade if idade is not None else 18,
            gestante_lactante=gestante_lactante,
            peso_alvo_kg=peso_alvo_kg if altura_cm is not None else None,
            altura_cm=altura_cm,
            objetivo_emagrecimento=_to_float(peso_alvo_kg) < _to_float(peso_inicial_kg),
        )
        if erros:
            raise ValueError(" ".join(erros))

    meta = calcular_meta_peso(
        peso_inicial_kg=peso_inicial_kg,
        peso_alvo_kg=peso_alvo_kg,
        data_alvo=data_alvo,
        get_diario=get_diario,
        data_inicio=data_inicio,
        consumo_diario_real=consumo_diario_real,
        ajuste_calorico_diario=ajuste_calorico_diario,
        altura_cm=altura_cm,
        idade=idade,
        sexo=sexo,
        neat_fator=neat_fator,
        gasto_treino_dep_peso_dia=gasto_treino_dep_peso_dia,
        gasto_treino_fixo_dia=gasto_treino_fixo_dia,
        massa_magra_inicial_kg=massa_magra_inicial_kg,
        usar_katch_mcardle=usar_katch_mcardle,
        fator_calibracao_get=fator_calibracao_get,
    )
    ajuste_ref_semaforo = meta["consumo_alvo_diario"] - _to_float(get_diario)
    semaforo = avaliar_semaforo_saude(
        ritmo_semanal_kg=meta["ritmo_semanal_kg"],
        peso_atual_kg=peso_inicial_kg,
        consumo_alvo_diario=meta["consumo_alvo_diario"],
        tmb=tmb,
        sexo=sexo,
        ajuste_calorico_diario=ajuste_ref_semaforo,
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