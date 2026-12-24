from collections.abc import Sequence

from core.calculos import (
    Numero,
    _to_float,
    calcular_aderencia_meta,
    calcular_balanco_calorico,
)

# =========================================================
# CONSTANTES CONFIGURÁVEIS (confira com Regra de Negocio.md)
# =========================================================

# RN12 - Limiares de atividade
NEAT_FATOR_BAIXO = 0.10
CARDIO_PCT_MINIMO_GET = 5.0
MINUTOS_CARDIO_SEMANA_MINIMO = 150.0
SESSOES_MUSCULACAO_SEMANA_MINIMO = 3

# RN12 - Limiares de dieta e macros
ADERENCIA_MINIMA_PCT = 85.0
ADERENCIA_MAXIMA_PCT = 110.0
PROTEINA_MINIMA_G_KG = 1.6

# RN12 - Limiares opcionais de composição corporal (% gordura)
BF_ALTO_M = 25.0
BF_ALTO_F = 32.0

_ORDEM_SEVERIDADE = {"critico": 0, "atencao": 1, "leve": 2}


# =========================================================
# RN11 - DISTRIBUIÇÃO DO GET
# =========================================================

def calcular_distribuicao_get(
    tmb: Numero,
    neat_fator: Numero,
    gasto_musculacao_dia: Numero = 0,
    gasto_cardio_dia: Numero = 0,
    fator_calibracao_get: Numero = 1.0,
    margem_faixa_pct: Numero = 7.5,
) -> dict:
    """
    RN11: Decompõe o GET total em valores absolutos (kcal) e percentuais (%).
    Retorna também a lista 'componentes' pronta para alimentar gráficos no Flet.
    O fator de calibração empírica (RN13) ajusta o total e os componentes proporcionalmente.
    """
    tmb_val = _to_float(tmb)
    fator = _to_float(neat_fator)
    musc = _to_float(gasto_musculacao_dia)
    cardio = _to_float(gasto_cardio_dia)
    calib = _to_float(fator_calibracao_get)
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
    total_sem_calibracao = subtotal_sem_eta * 1.10
    total = total_sem_calibracao * calib

    get = {
        "tmb": round(tmb_val, 2),
        "neat_extra": round(neat_extra, 2),
        "basal_com_neat": round(tmb_val + neat_extra, 2),
        "gasto_musculacao": round(musc, 2),
        "gasto_cardio": round(cardio, 2),
        "treino_diario": round(treino_diario, 2),
        "subtotal_sem_eta": round(subtotal_sem_eta, 2),
        "eta": round(eta, 2),
        "get_total_sem_calibracao": round(total_sem_calibracao, 2),
        "get_total": round(total, 2),
        "fator_calibracao": round(calib, 3),
        "get_estimado_min": round(total * (1.0 - margem), 2),
        "get_estimado_max": round(total * (1.0 + margem), 2),
    }

    def _pct(valor: float) -> float:
        base = total_sem_calibracao if total_sem_calibracao > 0 else 1.0
        return round((valor / base) * 100.0, 2)

    # Os componentes exibidos já incluem o fator de calibração (RN13) para que
    # a soma TMB + NEAT + Musculação + Cardio + ETA seja igual ao GET total.
    tmb_ajustado = tmb_val * calib
    neat_ajustado = neat_extra * calib
    musc_ajustado = musc * calib
    cardio_ajustado = cardio * calib
    eta_ajustado = eta * calib

    tmb_pct = _pct(tmb_val)
    neat_pct = _pct(neat_extra)
    musc_pct = _pct(musc)
    cardio_pct = _pct(cardio)
    treino_pct = _pct(treino_diario)
    eta_pct = _pct(eta)

    return {
        **get,
        "tmb_pos_calibracao": round(tmb_ajustado, 2),
        "tmb_pct": tmb_pct,
        "neat_pct": neat_pct,
        "musculacao_pct": musc_pct,
        "cardio_pct": cardio_pct,
        "treino_total_pct": treino_pct,
        "eta_pct": eta_pct,
        "componentes": [
            {"chave": "tmb", "nome": "TMB (Basal)", "kcal": round(tmb_ajustado, 2), "percentual": tmb_pct},
            {"chave": "neat", "nome": "NEAT", "kcal": round(neat_ajustado, 2), "percentual": neat_pct},
            {"chave": "musculacao", "nome": "Musculação", "kcal": round(musc_ajustado, 2), "percentual": musc_pct},
            {"chave": "cardio", "nome": "Cardio", "kcal": round(cardio_ajustado, 2), "percentual": cardio_pct},
            {"chave": "eta", "nome": "ETA (10%)", "kcal": round(eta_ajustado, 2), "percentual": eta_pct},
        ],
    }


# =========================================================
# RN12 - DIAGNÓSTICO DE PONTOS FRACOS
# =========================================================

def diagnosticar_pontos_fracos(
    distribuicao_get: dict,
    neat_fator: Numero | None = None,
    calorias_consumidas: Numero | None = None,
    meta_calorica_diaria: Numero | None = None,
    peso_kg: Numero | None = None,
    proteinas_g: Numero | None = None,
    percentual_gordura: Numero | None = None,
    sexo: str | None = None,
    idade_cronologica: int | None = None,
    idade_metabolica: int | None = None,
    sessoes_musculacao_semana: int | None = None,
    intensidade_media_musculacao: Numero | None = None,
    minutos_cardio_semana: Numero | None = None,
    consumos_diarios: Sequence[Numero] | None = None,
    status_saude_meta: str | None = None,
    ritmo_semanal_kg: Numero | None = None,
) -> dict:
    """
    RN12: Identifica gargalos de gasto energético, treinos, dieta e meta,
    devolvendo pontos fracos priorizados por severidade e pontos fortes.
    """
    pontos_fracos: list[dict[str, str]] = []
    pontos_fortes: list[str] = []

    def _adicionar_alerta(categoria: str, severidade: str, mensagem: str, recomendacao: str) -> None:
        pontos_fracos.append(
            {
                "categoria": categoria,
                "severidade": severidade,
                "mensagem": mensagem,
                "recomendacao": recomendacao,
            }
        )

    # 1. NEAT (atividade cotidiana)
    if neat_fator is not None:
        neat_val = _to_float(neat_fator)
        if neat_val <= NEAT_FATOR_BAIXO:
            _adicionar_alerta(
                "NEAT",
                "atencao",
                f"Rotina diária classificada como sedentária (fator NEAT {neat_val:.2f}).",
                "Aumentar passos diários e pequenas caminhadas eleva o GET sem aumentar fadiga de treino.",
            )
        else:
            pontos_fortes.append(f"Nível de atividade cotidiana acima do sedentário (NEAT {neat_val:.2f}).")

    # 2. Musculação
    gasto_musc = _to_float(distribuicao_get.get("gasto_musculacao", 0))
    if gasto_musc == 0:
        _adicionar_alerta(
            "Musculação",
            "atencao",
            "Nenhum gasto de musculação registrado no cálculo diário.",
            "Incluir sessões de força ajuda a preservar massa magra e sustentar a TMB.",
        )
    elif sessoes_musculacao_semana is not None and sessoes_musculacao_semana < SESSOES_MUSCULACAO_SEMANA_MINIMO:
        _adicionar_alerta(
            "Musculação",
            "leve",
            f"Frequência baixa de musculação ({sessoes_musculacao_semana} sessões/semana).",
            f"Tente buscar ao menos {SESSOES_MUSCULACAO_SEMANA_MINIMO} treinos semanais.",
        )
    else:
        pontos_fortes.append("Treinamento de força presente na rotina.")

    if intensidade_media_musculacao is not None:
        intensidade = _to_float(intensidade_media_musculacao)
        if intensidade <= 4.0:
            _adicionar_alerta(
                "Musculação",
                "atencao",
                f"Intensidade média da musculação ({intensidade:.1f}/10) está em ou abaixo de 4.",
                "Eleve a intensidade gradualmente para 7/10 ou 8/10, mantendo técnica e recuperação.",
            )
        else:
            pontos_fortes.append(f"Intensidade média da musculação adequada ({intensidade:.1f}/10).")

    # 3. Cardio
    cardio_pct = _to_float(distribuicao_get.get("cardio_pct", 0))
    gasto_cardio = _to_float(distribuicao_get.get("gasto_cardio", 0))
    if gasto_cardio == 0 or cardio_pct < CARDIO_PCT_MINIMO_GET:
        _adicionar_alerta(
            "Cardio",
            "atencao",
            f"Participação de cardio baixa ({cardio_pct:.1f}% do GET).",
            "Adicionar sessões moderadas de cardio amplia o gasto energético e melhora o condicionamento.",
        )
    elif minutos_cardio_semana is not None and _to_float(minutos_cardio_semana) < MINUTOS_CARDIO_SEMANA_MINIMO:
        min_sem = _to_float(minutos_cardio_semana)
        _adicionar_alerta(
            "Cardio",
            "leve",
            f"Volume semanal de cardio ({min_sem:.0f} min) abaixo da referência ({MINUTOS_CARDIO_SEMANA_MINIMO:.0f} min).",
            "Distribua mais 20 a 30 minutos por sessão ao longo da semana.",
        )
    else:
        pontos_fortes.append(f"Boa contribuição de cardio ({cardio_pct:.1f}% do GET).")

    # 4. Dieta vs TMB, Balanço e Aderência (reaproveita core/calculos.py)
    tmb_val = _to_float(distribuicao_get.get("tmb", 0))
    get_total = _to_float(distribuicao_get.get("get_total", 0))

    if calorias_consumidas is not None:
        consumo = _to_float(calorias_consumidas)
        if tmb_val > 0 and consumo < tmb_val:
            _adicionar_alerta(
                "Dieta",
                "critico",
                f"Consumo diário ({consumo:.0f} kcal) está abaixo da TMB ({tmb_val:.0f} kcal).",
                "Evite restrições severas prolongadas; reavalie o prazo da meta ou aumente a ingestão.",
            )

        if get_total > 0:
            _ = calcular_balanco_calorico(consumo, get_total)

        if meta_calorica_diaria is not None:
            aderencia = calcular_aderencia_meta(consumo, meta_calorica_diaria)
            pct = float(aderencia["percentual_aderencia"])
            if pct < ADERENCIA_MINIMA_PCT:
                _adicionar_alerta(
                    "Aderência",
                    "atencao",
                    f"Consumo em {pct:.1f}% da meta diária ({aderencia['calorias_restantes']:.0f} kcal restantes).",
                    "Verifique se o registro de refeições está completo ou se o déficit está agressivo demais.",
                )
            elif pct > ADERENCIA_MAXIMA_PCT:
                _adicionar_alerta(
                    "Aderência",
                    "atencao",
                    f"Consumo em {pct:.1f}% da meta diária ({aderencia['calorias_excedidas']:.0f} kcal excedidas).",
                    "Revise as refeições de maior densidade calórica ou simule compensação no treino.",
                )
            else:
                pontos_fortes.append(f"Ótima aderência à meta calórica ({pct:.1f}%).")

    if consumos_diarios is not None and meta_calorica_diaria is not None:
        ultimos_7 = [_to_float(v) for v in consumos_diarios[-7:]]
        if ultimos_7:
            media_7_dias = sum(ultimos_7) / len(ultimos_7)
            pct_media_7 = (media_7_dias / _to_float(meta_calorica_diaria)) * 100.0
            if pct_media_7 > ADERENCIA_MAXIMA_PCT:
                _adicionar_alerta(
                    "Aderência",
                    "atencao",
                    f"Média de 7 dias em {pct_media_7:.1f}% da meta "
                    f"({media_7_dias:.0f} kcal/dia).",
                    "Revise porções e refeições de maior densidade calórica.",
                )

    if consumos_diarios is not None and tmb_val > 0:
        dias_baixo_tmb = sum(1 for consumo in consumos_diarios if _to_float(consumo) < tmb_val)
        if dias_baixo_tmb > 3:
            _adicionar_alerta(
                "Dieta",
                "critico",
                f"Consumo abaixo da TMB em {dias_baixo_tmb} dias.",
                "Aumente a ingestão ou revise o prazo da meta para evitar restrição prolongada.",
            )

    # 5. Ingestão proteica (opcional)
    if proteinas_g is not None and peso_kg is not None:
        peso = _to_float(peso_kg)
        prot = _to_float(proteinas_g)
        if peso > 0:
            g_kg = prot / peso
            if g_kg < PROTEINA_MINIMA_G_KG:
                _adicionar_alerta(
                    "Proteínas",
                    "atencao",
                    f"Ingestão proteica em {g_kg:.2f} g/kg (abaixo de {PROTEINA_MINIMA_G_KG:.1f} g/kg).",
                    f"Considere mirar próximo de {peso * PROTEINA_MINIMA_G_KG:.0f} g/dia para preservar massa magra.",
                )
            else:
                pontos_fortes.append(f"Ingestão proteica adequada ({g_kg:.2f} g/kg).")

    # 6. Saúde da meta / ritmo semanal
    if status_saude_meta == "Risco":
        ritmo_txt = f" ({abs(_to_float(ritmo_semanal_kg)):.2f} kg/semana)" if ritmo_semanal_kg is not None else ""
        _adicionar_alerta(
            "Meta",
            "critico",
            f"Meta classificada como Risco no semáforo de saúde{ritmo_txt}.",
            "Estenda a data-alvo ou ajuste o peso desejado para voltar à faixa saudável.",
        )
    elif status_saude_meta == "Alerta":
        ritmo_txt = f" ({abs(_to_float(ritmo_semanal_kg)):.2f} kg/semana)" if ritmo_semanal_kg is not None else ""
        _adicionar_alerta(
            "Meta",
            "atencao",
            f"Meta classificada como Alerta no semáforo de saúde{ritmo_txt}.",
            "Monitore fadiga, sono e perda de força; um prazo um pouco maior traz mais segurança.",
        )
    elif status_saude_meta == "Saudavel":
        pontos_fortes.append("Meta de peso dentro da faixa saudável.")

    # 7. Idade metabólica
    if idade_cronologica is not None and idade_metabolica is not None:
        if idade_metabolica > idade_cronologica:
            diff = idade_metabolica - idade_cronologica
            _adicionar_alerta(
                "Metabolismo",
                "leve",
                f"Idade metabólica estimada {diff} ano(s) acima da cronológica.",
                "Priorize ganho/preservação de massa magra e constância no NEAT e treino.",
            )
        else:
            pontos_fortes.append("Idade metabólica igual ou inferior à cronológica.")

    # 8. Composição corporal (% de gordura)
    if percentual_gordura is not None and sexo is not None:
        bf = _to_float(percentual_gordura)
        sexo_norm = sexo.strip().upper()
        limite_bf = BF_ALTO_M if sexo_norm == "M" else BF_ALTO_F if sexo_norm == "F" else None
        if limite_bf is not None and bf > limite_bf:
            _adicionar_alerta(
                "Composição Corporal",
                "leve",
                f"Percentual de gordura ({bf:.1f}%) acima do limiar de atenção ({limite_bf:.0f}%).",
                "Mantenha déficit calórico moderado combinado com musculação e proteína adequada.",
            )

    pontos_fracos.sort(key=lambda item: _ORDEM_SEVERIDADE[item["severidade"]])
    qtd_criticos = sum(1 for p in pontos_fracos if p["severidade"] == "critico")
    qtd_atencao = sum(1 for p in pontos_fracos if p["severidade"] == "atencao")

    if not pontos_fracos:
        resumo = "Nenhum ponto fraco identificado com os dados fornecidos."
    elif qtd_criticos > 0:
        resumo = f"{len(pontos_fracos)} ponto(s) de atenção encontrado(s), sendo {qtd_criticos} crítico(s)."
    else:
        resumo = f"{len(pontos_fracos)} ponto(s) de melhoria identificado(s), sem alertas críticos."

    return {
        "resumo": resumo,
        "quantidade_criticos": qtd_criticos,
        "quantidade_atencao": qtd_atencao,
        "pontos_fracos": pontos_fracos,
        "pontos_fortes": pontos_fortes,
    }


# =========================================================
# TESTE RÁPIDO NO TERMINAL (python -m core.diagnostico)
# =========================================================
if __name__ == "__main__":
    dist = calcular_distribuicao_get(
        tmb=1800,
        neat_fator=0.20,
        gasto_musculacao_dia=250,
        gasto_cardio_dia=90,
    )
    print("RN11 Distribuição do GET:")
    for comp in dist["componentes"]:
        print(f"  - {comp['nome']}: {comp['kcal']:.2f} kcal ({comp['percentual']:.2f}%)")

    diag = diagnosticar_pontos_fracos(
        distribuicao_get=dist,
        neat_fator=0.20,
        calorias_consumidas=1750,
        meta_calorica_diaria=2200,
        peso_kg=85,
        proteinas_g=110,
        percentual_gordura=26.5,
        sexo="M",
        idade_cronologica=30,
        idade_metabolica=34,
        sessoes_musculacao_semana=2,
        intensidade_media_musculacao=3.5,
        minutos_cardio_semana=80,
        consumos_diarios=[1750, 1800, 1700, 1600, 1800],
        status_saude_meta="Alerta",
        ritmo_semanal_kg=-0.85,
    )
    print("\nRN12 Diagnóstico:", diag["resumo"])
    for p in diag["pontos_fracos"]:
        print(f"  [{p['severidade'].upper()}] {p['categoria']}: {p['mensagem']}")
    print("  Pontos fortes:", diag["pontos_fortes"])