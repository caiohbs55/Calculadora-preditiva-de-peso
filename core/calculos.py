from collections.abc import Sequence
from datetime import date
from decimal import Decimal

Numero = float | int | Decimal


def _to_float(valor: Numero) -> float:
    """Converte Decimal/int do PostgreSQL para float com segurança."""
    if isinstance(valor, bool):
        raise ValueError("Valor numérico inválido (booleano recebido).")
    return float(valor)


def _validar_intensidade(intensidade: Numero) -> float:
    """Garante que a intensidade esteja na escala numérica de 1 a 10."""
    val = _to_float(intensidade)
    if not (1.0 <= val <= 10.0) or not val.is_integer():
        raise ValueError(
            f"Intensidade deve ser um número inteiro entre 1 e 10 "
            f"(recebido: {intensidade})."
        )
    return val


def interpolar_escala(valor_min: Numero, valor_max: Numero, intensidade: Numero) -> float:
    """Interpola linearmente entre mínimo (intensidade 1) e máximo (intensidade 10)."""
    v_min = _to_float(valor_min)
    v_max = _to_float(valor_max)
    i = _validar_intensidade(intensidade)
    return v_min + (v_max - v_min) * ((i - 1.0) / 9.0)


# =========================================================
# 1. IDADE E COMPOSIÇÃO CORPORAL
# =========================================================

def calcular_idade(data_nascimento: date, data_ref: date | None = None) -> int:
    """Calcula a idade completa em anos."""
    hoje = data_ref or date.today()
    idade = hoje.year - data_nascimento.year
    if (hoje.month, hoje.day) < (data_nascimento.month, data_nascimento.day):
        idade -= 1
    return idade


_METODOS_COMPOSICAO_BAIXA_CONFIABILIDADE = {
    "bioimpedancia",
    "bioimpedância",
    "bia",
    "outro",
}


def calcular_imc(peso_kg: Numero, altura_cm: Numero) -> float:
    """Calcula o Índice de Massa Corporal (kg/m²)."""
    peso = _to_float(peso_kg)
    altura_m = _to_float(altura_cm) / 100.0
    if peso <= 0 or altura_m <= 0:
        raise ValueError("Peso e altura devem ser maiores que zero.")
    return round(peso / (altura_m ** 2), 2)


def validar_perfil_clinico(
    idade: int,
    gestante_lactante: bool = False,
    peso_alvo_kg: Numero | None = None,
    altura_cm: Numero | None = None,
    objetivo_emagrecimento: bool = False,
) -> list[str]:
    """
    Valida restrições clínicas da Seção 2.1 / RN09:
    - Idade mínima de 18 anos.
    - Bloqueio de déficit automático para gestantes/lactantes.
    - Bloqueio de peso-alvo com IMC < 18,5 kg/m².
    Retorna lista de violações (vazia se válido).
    """
    erros: list[str] = []
    if idade < 18:
        erros.append("Idade mínima para metas automáticas é de 18 anos (menores exigem acompanhamento especializado).")
    if gestante_lactante and objetivo_emagrecimento:
        erros.append("Metas automáticas de déficit calórico são contraindicadas durante gestação ou lactação.")
    if peso_alvo_kg is not None and altura_cm is not None:
        imc_alvo = calcular_imc(peso_alvo_kg, altura_cm)
        if imc_alvo < 18.5:
            erros.append(f"Peso-alvo resulta em IMC de {imc_alvo:.1f} kg/m², abaixo do mínimo saudável (18,5 kg/m²).")
    return erros


def calcular_composicao_corporal(
    peso_kg: Numero,
    percentual_gordura: Numero | None = None,
) -> dict[str, float | None]:
    """Calcula massa gorda e massa magra a partir do peso e % de gordura (2% a 70%)."""
    peso = _to_float(peso_kg)
    if peso <= 0:
        raise ValueError("O peso deve ser maior que zero.")

    if percentual_gordura is None:
        return {"massa_gorda_kg": None, "massa_magra_kg": None}

    bf = _to_float(percentual_gordura)
    if not (2.0 <= bf <= 70.0):
        raise ValueError("Percentual de gordura deve estar entre 2% e 70%.")

    massa_gorda = round(peso * (bf / 100.0), 2)
    massa_magra = round(peso - massa_gorda, 2)
    return {"massa_gorda_kg": massa_gorda, "massa_magra_kg": massa_magra}


# =========================================================
# 2. TMB, IDADE METABÓLICA, NEAT E GET
# =========================================================

def _metodo_composicao_confiavel(metodo_composicao: str | None) -> bool:
    """Retorna True se o método de medição de %GC for confiável para Katch-McArdle."""
    if not metodo_composicao:
        return True
    return metodo_composicao.strip().lower() not in _METODOS_COMPOSICAO_BAIXA_CONFIABILIDADE


def calcular_tmb(
    peso_kg: Numero,
    altura_cm: Numero,
    idade: int,
    sexo: str,
    percentual_gordura: Numero | None = None,
    massa_magra_kg: Numero | None = None,
    metodo_composicao: str | None = None,
) -> tuple[float, str]:
    """
    RN01: Calcula a Taxa Metabólica Basal (kcal/dia):
    - Com MLG ou %GC obtidos por método confiável (ex.: DEXA, Dobras Cutâneas): Katch-McArdle.
    - Sem composição corporal ou com método de baixa confiabilidade (ex.: Bioimpedância): Mifflin-St Jeor.
    Retorna (tmb_calculada, nome_formula).
    """
    peso = _to_float(peso_kg)
    altura = _to_float(altura_cm)
    sexo_norm = sexo.strip().upper()

    if peso <= 0:
        raise ValueError("O peso deve ser maior que zero.")
    if altura <= 0:
        raise ValueError("A altura deve ser maior que zero.")
    if idade < 0:
        raise ValueError("A idade não pode ser negativa.")
    if sexo_norm not in ("M", "F"):
        raise ValueError("Sexo deve ser 'M' ou 'F'.")

    if _metodo_composicao_confiavel(metodo_composicao):
        if massa_magra_kg is not None:
            mlg = _to_float(massa_magra_kg)
            if mlg <= 0:
                raise ValueError("A massa magra deve ser maior que zero.")
            if mlg > peso:
                raise ValueError("A massa magra não pode ser maior que o peso.")
            tmb = 370.0 + (21.6 * mlg)
            return round(tmb, 2), "Katch-McArdle"

        if percentual_gordura is not None:
            comp = calcular_composicao_corporal(peso, percentual_gordura)
            tmb = 370.0 + (21.6 * comp["massa_magra_kg"])
            return round(tmb, 2), "Katch-McArdle"

    if sexo_norm == "M":
        tmb = (10.0 * peso) + (6.25 * altura) - (5.0 * idade) + 5.0
    else:
        tmb = (10.0 * peso) + (6.25 * altura) - (5.0 * idade) - 161.0
    return round(tmb, 2), "Mifflin-St Jeor"


def calcular_neat_fator_por_passos(
    passos_diarios: int,
    minutos_caminhada_cardio_dia: Numero = 0,
) -> float:
    """
    RN04: Mapeia a média de passos diários para o fator de NEAT (0.10 a 0.16),
    descontando passos equivalentes (~100 passos/min) de caminhadas já registradas no cardio.
    """
    if isinstance(passos_diarios, bool) or passos_diarios < 0:
        raise ValueError("Passos diários deve ser um inteiro não negativo.")
    min_cam = _to_float(minutos_caminhada_cardio_dia)
    if min_cam < 0:
        raise ValueError("Minutos de caminhada no cardio não podem ser negativos.")

    passos_liquidos = max(0.0, float(passos_diarios) - (min_cam * 100.0))
    if passos_liquidos < 5000:
        return 0.10
    if passos_liquidos < 7500:
        return 0.12
    if passos_liquidos < 10000:
        return 0.14
    return 0.16


def calcular_idade_metabolica(
    tmb_usuario: Numero,
    tabela_referencia: list[dict],
    idade_cronologica: int,
) -> int | None:
    """
    Estima a idade metabólica pela idade da âncora mais próxima da TMB
    retornada por listar_referencia_idade_metabolica(sexo).
    Aplica os limites da regra: mínimo de 18 e máximo de (idade_cronologica + 20).
    """
    if idade_cronologica < 0:
        raise ValueError("A idade cronológica não pode ser negativa.")
    if not tabela_referencia:
        return None

    tmb = _to_float(tmb_usuario)
    pontos = sorted(tabela_referencia, key=lambda r: int(r["idade"]))

    ponto_mais_proximo = min(
        pontos,
        key=lambda ponto: (
            abs(tmb - _to_float(ponto["tmb_media_kcal"])),
            int(ponto["idade"]),
        ),
    )
    idade_est = int(ponto_mais_proximo["idade"])

    limite_min = 18
    limite_max = int(idade_cronologica) + 20
    return max(limite_min, min(round(idade_est), limite_max))


def calcular_get(
    tmb: Numero,
    neat_fator: Numero,
    gasto_musculacao_dia: Numero = 0,
    gasto_cardio_dia: Numero = 0,
    fator_calibracao: Numero = 1.0,
    margem_faixa_pct: Numero = 7.5,
) -> dict[str, float]:
    """
    RN04: Calcula o Gasto Energético Total diário conforme a Regra de Negócio:
    GET = (TMB + NEAT + TreinoDiario) * 1.10 * fator_calibracao
    Onde NEAT = TMB * neat_fator. Também retorna a faixa estimada (±margem_faixa_pct%).
    """
    tmb_val = _to_float(tmb)
    fator = _to_float(neat_fator)
    musc = _to_float(gasto_musculacao_dia)
    cardio = _to_float(gasto_cardio_dia)
    calib = _to_float(fator_calibracao)
    margem = _to_float(margem_faixa_pct) / 100.0

    if tmb_val <= 0:
        raise ValueError("A TMB deve ser maior que zero.")
    if not (0.05 <= fator <= 0.50):
        raise ValueError("O fator de NEAT deve estar entre 0.05 e 0.50.")
    if musc < 0 or cardio < 0:
        raise ValueError("Os gastos de treino não podem ser negativos.")
    if calib <= 0:
        raise ValueError("O fator de calibração deve ser maior que zero.")

    neat_extra = tmb_val * fator
    treino_diario = musc + cardio
    subtotal_sem_eta = tmb_val + neat_extra + treino_diario
    eta = subtotal_sem_eta * 0.10
    get_total = subtotal_sem_eta * 1.10 * calib

    return {
        "tmb": round(tmb_val, 2),
        "neat_extra": round(neat_extra, 2),
        "basal_com_neat": round(tmb_val + neat_extra, 2),
        "gasto_musculacao": round(musc, 2),
        "gasto_cardio": round(cardio, 2),
        "treino_diario": round(treino_diario, 2),
        "subtotal_sem_eta": round(subtotal_sem_eta, 2),
        "eta": round(eta, 2),
        "fator_calibracao": round(calib, 3),
        "get_total": round(get_total, 2),
        "get_estimado_min": round(get_total * (1.0 - margem), 2),
        "get_estimado_max": round(get_total * (1.0 + margem), 2),
    }


# =========================================================
# 3. CARDIO (RN03), MUSCULAÇÃO (RN02) E MÉDIA SEMANAL (RN04)
# =========================================================

def calcular_gasto_cardio_direto(
    calorias_informadas_kcal: Numero,
    peso_kg: Numero | None = None,
    duracao_min: Numero | None = None,
    inclui_repouso: bool = False,
) -> dict[str, float | None]:
    """
    RN03 (Opção 1): Registra cardio por calorias diretas (painel da esteira/relógio).
    Se inclui_repouso=True e peso_kg + duracao_min forem informados, desconta 1 MET basal
    (3.5 * peso_kg / 200 * duracao_min), com piso de 0 kcal.
    """
    kcal = _to_float(calorias_informadas_kcal)
    if kcal < 0:
        raise ValueError("As calorias informadas não podem ser negativas.")

    if inclui_repouso and peso_kg is not None and duracao_min is not None:
        peso = _to_float(peso_kg)
        tempo = _to_float(duracao_min)
        if peso <= 0 or tempo <= 0:
            raise ValueError("Peso e duração devem ser maiores que zero.")
        repouso_sessao = (1.0 * 3.5 * peso / 200.0) * tempo
        kcal = max(0.0, kcal - repouso_sessao)

    return {
        "met_calculado": None,
        "calorias_gastas": round(kcal, 2),
    }


def calcular_gasto_cardio(
    peso_kg: Numero,
    duracao_min: Numero,
    met_min: Numero,
    met_max: Numero,
    intensidade: Numero,
) -> dict[str, float]:
    """
    RN03 (Opção 2): Calcula MET interpolado (escala 1–10) e gasto líquido no cardio
    descontando 1 MET referente ao repouso já contabilizado na TMB:
    kcal = max(0, ((MET - 1) * 3.5 * peso_kg / 200) * duracao_min).
    """
    peso = _to_float(peso_kg)
    tempo = _to_float(duracao_min)
    if peso <= 0 or tempo <= 0:
        raise ValueError("Peso e duração devem ser maiores que zero.")

    met_calc = interpolar_escala(met_min, met_max, intensidade)
    kcal = max(0.0, ((met_calc - 1.0) * 3.5 * peso / 200.0) * tempo)
    return {
        "met_calculado": round(met_calc, 2),
        "calorias_gastas": round(kcal, 2),
    }


def calcular_gasto_exercicio_musculacao(
    series: int,
    kcal_por_serie_min: Numero,
    kcal_por_serie_max: Numero,
    intensidade: Numero,
) -> float:
    """[Legado] Estima calorias por séries e intensidade; mantido para compatibilidade da UI antiga."""
    if series <= 0:
        raise ValueError("O número de séries deve ser maior que zero.")
    kcal_serie = interpolar_escala(kcal_por_serie_min, kcal_por_serie_max, intensidade)
    return round(series * kcal_serie, 2)


def calcular_gasto_sessao_musculacao_met(
    peso_kg: Numero,
    duracao_min: Numero,
    met_base_min: Numero,
    met_base_max: Numero,
    intensidade: Numero,
) -> dict[str, float]:
    """
    RN02: Estima o gasto líquido da sessão de musculação via MET interpolado (escala 1–10),
    descontando 1 MET referente ao repouso já contabilizado na TMB:
    G_musc = max(0, ((MET - 1) * 3.5 * peso_kg / 200) * duracao_min).
    """
    peso = _to_float(peso_kg)
    tempo = _to_float(duracao_min)
    if peso <= 0 or tempo <= 0:
        raise ValueError("Peso e duração devem ser maiores que zero.")

    met_calc = interpolar_escala(met_base_min, met_base_max, intensidade)
    kcal = max(0.0, ((met_calc - 1.0) * 3.5 * peso / 200.0) * tempo)
    return {
        "met_calculado": round(met_calc, 2),
        "calorias_gastas": round(kcal, 2),
    }


def calcular_tonelagem_exercicio(
    series: int,
    repeticoes: int,
    carga_kg: Numero,
) -> float:
    """RN02: Calcula a tonelagem (volume) de um exercício: series * repeticoes * carga_kg."""
    carga = _to_float(carga_kg)
    if series <= 0 or repeticoes <= 0:
        raise ValueError("Séries e repetições devem ser maiores que zero.")
    if carga < 0:
        raise ValueError("A carga não pode ser negativa.")
    return round(series * repeticoes * carga, 2)


def calcular_tonelagem_treino(exercicios: Sequence[dict]) -> float:
    """
    RN02: Soma a tonelagem total de uma lista de exercícios.
    Cada dicionário deve conter as chaves: 'series', 'repeticoes' e 'carga_kg'.
    """
    total = 0.0
    for ex in exercicios:
        total += calcular_tonelagem_exercicio(
            ex["series"],
            ex["repeticoes"],
            ex["carga_kg"],
        )
    return round(total, 2)


def calcular_media_diaria_treinos_semana(
    gastos_semana: Numero | Sequence[Numero],
) -> float:
    """
    RN04: Calcula a média diária dos treinos da semana (somatório semanal / 7).
    Aceita tanto o total semanal já somado quanto uma lista/sequência de gastos da semana.
    """
    if isinstance(gastos_semana, (int, float, Decimal)) and not isinstance(gastos_semana, bool):
        soma = _to_float(gastos_semana)
        if soma < 0:
            raise ValueError("O total semanal de treinos não pode ser negativo.")
    else:
        valores = [_to_float(v) for v in gastos_semana]
        if any(v < 0 for v in valores):
            raise ValueError("Os gastos de treino não podem ser negativos.")
        soma = sum(valores)

    return round(soma / 7.0, 2)


# =========================================================
# 4. DIETA (RN06), ADERÊNCIA (RN07) E BALANÇO CALÓRICO
# =========================================================

def calcular_calorias_macros(
    proteinas_g: Numero,
    carboidratos_g: Numero,
    gorduras_g: Numero,
) -> dict[str, float]:
    """Converte gramas de macros em calorias estimadas (4/4/9) e percentuais."""
    p = max(0.0, _to_float(proteinas_g))
    c = max(0.0, _to_float(carboidratos_g))
    g = max(0.0, _to_float(gorduras_g))

    kcal_p = p * 4.0
    kcal_c = c * 4.0
    kcal_g = g * 9.0
    total = kcal_p + kcal_c + kcal_g

    if total == 0:
        return {
            "calorias_estimadas": 0.0,
            "pct_proteinas": 0.0,
            "pct_carboidratos": 0.0,
            "pct_gorduras": 0.0,
        }

    return {
        "calorias_estimadas": round(total, 2),
        "pct_proteinas": round((kcal_p / total) * 100.0, 1),
        "pct_carboidratos": round((kcal_c / total) * 100.0, 1),
        "pct_gorduras": round((kcal_g / total) * 100.0, 1),
    }


def calcular_soma_calorias_refeicoes(refeicoes: Sequence[dict]) -> dict[str, float]:
    """
    RN06: Soma as calorias e macronutrientes das refeições do dia.
    Compatível com a lista de dicionários retornada por listar_refeicoes_por_data().
    """
    total_kcal = 0.0
    total_prot = 0.0
    total_carb = 0.0
    total_gord = 0.0

    for ref in refeicoes:
        kcal = _to_float(ref["calorias_kcal"])
        prot = _to_float(ref.get("proteinas_g") or 0)
        carb = _to_float(ref.get("carboidratos_g") or 0)
        gord = _to_float(ref.get("gorduras_g") or 0)

        if kcal < 0 or prot < 0 or carb < 0 or gord < 0:
            raise ValueError("Calorias e macronutrientes não podem ser negativos.")

        total_kcal += kcal
        total_prot += prot
        total_carb += carb
        total_gord += gord

    return {
        "total_calorias": round(total_kcal, 2),
        "total_proteinas": round(total_prot, 2),
        "total_carboidratos": round(total_carb, 2),
        "total_gorduras": round(total_gord, 2),
    }


def calcular_aderencia_meta(
    calorias_consumidas: Numero,
    meta_calorica_diaria: Numero,
) -> dict[str, float | str]:
    """
    RN07: Calcula percentual de aderência à meta diária, calorias restantes ou excedidas.
    """
    consumo = _to_float(calorias_consumidas)
    meta = _to_float(meta_calorica_diaria)

    if consumo < 0:
        raise ValueError("As calorias consumidas não podem ser negativas.")
    if meta <= 0:
        raise ValueError("A meta calórica diária deve ser maior que zero.")

    aderencia_pct = (consumo / meta) * 100.0
    restantes = max(0.0, meta - consumo)
    excedidas = max(0.0, consumo - meta)

    if consumo < meta:
        status = "Abaixo da meta"
    elif consumo > meta:
        status = "Meta excedida"
    else:
        status = "Dentro da meta"

    return {
        "calorias_consumidas": round(consumo, 2),
        "meta_calorica_diaria": round(meta, 2),
        "percentual_aderencia": round(aderencia_pct, 2),
        "calorias_restantes": round(restantes, 2),
        "calorias_excedidas": round(excedidas, 2),
        "status": status,
    }


def calcular_balanco_calorico(calorias_consumidas: Numero, get_diario: Numero) -> dict[str, float | str]:
    """
    Compara consumo da dieta com GET sem margem de tolerância:
    - saldo < 0: Déficit
    - saldo > 0: Superávit
    - saldo == 0: Manutenção
    """
    consumo = _to_float(calorias_consumidas)
    gasto = _to_float(get_diario)
    saldo = round(consumo - gasto, 2)

    if saldo < 0.0:
        status = "Déficit"
    elif saldo > 0.0:
        status = "Superávit"
    else:
        status = "Manutenção"

    return {
        "calorias_consumidas": round(consumo, 2),
        "get_diario": round(gasto, 2),
        "saldo_kcal": saldo,
        "status": status,
    }


# =========================================================
# 5. CALIBRAÇÃO EMPÍRICA DO GET (RN13)
# =========================================================

def calcular_media_movel_peso(pesos: Sequence[Numero], janela: int = 7) -> list[float]:
    """RN13: Calcula a média móvel de pesagens ordenadas da mais antiga para a mais recente."""
    if janela <= 0:
        raise ValueError("A janela da média móvel deve ser maior que zero.")
    valores = [_to_float(p) for p in pesos]
    if any(v <= 0 for v in valores):
        raise ValueError("Todos os pesos devem ser maiores que zero.")
    medias: list[float] = []
    for idx in range(len(valores)):
        inicio = max(0, idx - janela + 1)
        trecho = valores[inicio : idx + 1]
        medias.append(round(sum(trecho) / len(trecho), 2))
    return medias


def calcular_get_real_calibrado(
    ingestao_media_diaria: Numero,
    pesos_ordenados: Sequence[Numero],
    dias_periodo: int,
    get_teorico_atual: Numero | None = None,
    janela_media_movel: int = 7,
) -> dict[str, float | bool | None]:
    """
    RN13: Calcula o GET real observado com base na média móvel do peso:
    GET_real = Ingestao_Media - ((DeltaP_media_movel * 7700) / dias_periodo).
    Exige ao menos 14 dias de acompanhamento e 2 registros de peso.
    """
    ingestao = _to_float(ingestao_media_diaria)
    if ingestao < 0:
        raise ValueError("A ingestão média diária não pode ser negativa.")
    if dias_periodo < 14 or len(pesos_ordenados) < 2:
        return {
            "calibrado": False,
            "get_real": None,
            "fator_calibracao": 1.0,
            "delta_peso_media_movel": None,
        }

    medias = calcular_media_movel_peso(pesos_ordenados, janela=janela_media_movel)
    delta_peso = medias[-1] - medias[0]
    get_real = max(500.0, ingestao - ((delta_peso * 7700.0) / float(dias_periodo)))

    fator = 1.0
    if get_teorico_atual is not None and _to_float(get_teorico_atual) > 0:
        fator = max(0.70, min(1.30, get_real / _to_float(get_teorico_atual)))

    return {
        "calibrado": True,
        "get_real": round(get_real, 2),
        "fator_calibracao": round(fator, 3),
        "delta_peso_media_movel": round(delta_peso, 2),
    }


# =========================================================
# TESTE RÁPIDO NO TERMINAL
# =========================================================
if __name__ == "__main__":
    tmb_k, form_k = calcular_tmb(80, 178, 30, "M", percentual_gordura=18, metodo_composicao="DEXA")
    tmb_m, form_m = calcular_tmb(80, 178, 30, "M", percentual_gordura=18, metodo_composicao="Bioimpedância")
    print(f"TMB ({form_k}): {tmb_k} kcal | TMB ({form_m}): {tmb_m} kcal")

    musc = calcular_gasto_sessao_musculacao_met(80, 60, Decimal("3.50"), Decimal("6.00"), intensidade=8)
    cardio = calcular_gasto_cardio(80, 30, Decimal("4.00"), Decimal("10.00"), intensidade=7)
    cardio_dir = calcular_gasto_cardio_direto(250, peso_kg=80, duracao_min=30, inclui_repouso=True)
    print(f"Musculação 60 min (int 8): {musc}")
    print(f"Cardio 30 min (int 7): {cardio} | Cardio direto c/ desconto repouso: {cardio_dir}")

    # Idade metabólica com limites [18, idade_cronologica + 20]
    ref_m = [
        {"idade": 15, "tmb_media_kcal": Decimal("1900")},
        {"idade": 20, "tmb_media_kcal": Decimal("1850")},
        {"idade": 30, "tmb_media_kcal": Decimal("1780")},
        {"idade": 40, "tmb_media_kcal": Decimal("1700")},
        {"idade": 70, "tmb_media_kcal": Decimal("1430")},
    ]
    print(f"Idade metabólica (TMB {tmb_m}, cron 30): {calcular_idade_metabolica(tmb_m, ref_m, 30)} anos")
    print(f"Idade metabólica teto (TMB 1400, cron 30): {calcular_idade_metabolica(1400, ref_m, 30)} anos")
    print(f"Idade metabólica piso (TMB 1950, cron 20): {calcular_idade_metabolica(1950, ref_m, 20)} anos")

    # GET = (TMB + NEAT_extra + TreinoDiario) * 1.10
    get = calcular_get(tmb_k, Decimal("0.30"), musc["calorias_gastas"], cardio["calorias_gastas"])
    print(f"GET detalhado: {get}")

    # RN02 e RN04
    exercicios = [
        {"series": 4, "repeticoes": 10, "carga_kg": Decimal("80.00")},
        {"series": 3, "repeticoes": 12, "carga_kg": Decimal("14.00")},
    ]
    print(f"RN02 Tonelagem treino: {calcular_tonelagem_treino(exercicios)} kg")
    print(f"RN04 Média diária semana: {calcular_media_diaria_treinos_semana([520, 480, 500, 600])} kcal/dia")

    # RN06, RN07 e Balanço sem margem de 50 kcal
    refeicoes = [
        {"calorias_kcal": Decimal("500"), "proteinas_g": 35, "carboidratos_g": 55, "gorduras_g": 15},
        {"calorias_kcal": Decimal("850"), "proteinas_g": 50, "carboidratos_g": 95, "gorduras_g": 28},
        {"calorias_kcal": Decimal("400"), "proteinas_g": 30, "carboidratos_g": 40, "gorduras_g": 12},
    ]
    resumo = calcular_soma_calorias_refeicoes(refeicoes)
    print(f"RN06 Soma refeições: {resumo}")
    print(f"RN07 Aderência (meta 2200): {calcular_aderencia_meta(resumo['total_calorias'], 2200)}")
    print(f"RN07 Excedido (2400 vs 2200): {calcular_aderencia_meta(2400, 2200)}")
    print(f"Balanço (-10): {calcular_balanco_calorico(2190, 2200)}")
    print(f"Balanço (0): {calcular_balanco_calorico(2200, 2200)}")
    print(f"Balanço (+10): {calcular_balanco_calorico(2210, 2200)}")