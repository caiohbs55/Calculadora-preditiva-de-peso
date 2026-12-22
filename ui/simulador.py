from datetime import date, timedelta

import flet as ft

from core.calculos import calcular_media_diaria_treinos_semana
from core.previsao import simular_impacto_treino
from database.queries import (
    buscar_meta_ativa,
    buscar_ultima_avaliacao,
    buscar_usuario,
    listar_gastos_treino_semana,
    resumo_dieta_dia,
)
from ui.common import (
    AppState,
    card,
    number_field,
    option,
    parse_date,
    require_usuario,
    safe_float,
    safe_int,
    show_message,
)


def build_simulador(page: ft.Page, state: AppState) -> ft.Control:
    peso_atual = number_field("Peso atual", suffix="kg")
    peso_alvo = number_field("Peso alvo", suffix="kg")
    data_alvo = ft.TextField(label="Data-alvo (AAAA-MM-DD)")
    consumo_atual = number_field("Consumo diário atual", suffix="kcal")
    gasto_musc = number_field("Gasto diário atual - musculação", suffix="kcal")
    gasto_cardio = number_field("Gasto diário atual - cardio", suffix="kcal")
    musc_min = number_field("Kcal/sessão musculação - intensidade 1", suffix="kcal")
    musc_max = number_field("Kcal/sessão musculação - intensidade 10", suffix="kcal")
    cardio_min = number_field("Kcal/sessão cardio - intensidade 1", suffix="kcal")
    cardio_max = number_field("Kcal/sessão cardio - intensidade 10", suffix="kcal")
    ajuste = number_field("Ajuste diário da simulação", suffix="kcal")
    dias_extra = ft.Dropdown(
        label="Dias de treino extra",
        options=[option("1"), option("2"), option("3")],
        value="1",
    )
    intensidade = ft.Slider(
        min=1,
        max=10,
        divisions=9,
        value=5,
        label="{value}",
    )
    resultado = ft.Text("Preencha os dados e execute a simulação.")

    def carregar_dados() -> None:
        try:
            usuario_id = require_usuario(state)
            usuario = buscar_usuario(usuario_id)
            avaliacao = buscar_ultima_avaliacao(usuario_id)
            if usuario is None or avaliacao is None:
                raise ValueError("Cadastre uma avaliação física antes da simulação.")

            peso_atual.value = str(avaliacao["peso_kg"])
            consumo = resumo_dieta_dia(usuario_id, date.today())
            consumo_atual.value = str(consumo["total_calorias"])
            semana = date.today() - timedelta(days=date.today().weekday())
            gastos = listar_gastos_treino_semana(usuario_id, semana, date.today())
            gasto_musc.value = str(
                calcular_media_diaria_treinos_semana(
                    float(gastos["gasto_musculacao_semana"])
                )
            )
            gasto_cardio.value = str(
                calcular_media_diaria_treinos_semana(
                    float(gastos["gasto_cardio_semana"])
                )
            )

            meta = buscar_meta_ativa(usuario_id)
            if meta is not None:
                peso_alvo.value = str(meta["peso_alvo_kg"])
                data_alvo.value = meta["data_alvo"].isoformat()
            page.update()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def executar() -> None:
        try:
            usuario_id = require_usuario(state)
            usuario = buscar_usuario(usuario_id)
            avaliacao = buscar_ultima_avaliacao(usuario_id)
            if usuario is None or avaliacao is None:
                raise ValueError("Cadastre uma avaliação física antes da simulação.")

            simulacao = simular_impacto_treino(
                tmb=float(avaliacao["tmb_calculada"]),
                neat_fator=float(usuario["neat_fator"]),
                peso_atual_kg=safe_float(peso_atual.value, "Peso atual"),
                peso_alvo_kg=safe_float(peso_alvo.value, "Peso alvo"),
                data_alvo=parse_date(data_alvo.value, "Data-alvo"),
                consumo_diario_atual=safe_float(consumo_atual.value, "Consumo diário"),
                gasto_musculacao_dia_atual=safe_float(gasto_musc.value, "Gasto musculação"),
                gasto_cardio_dia_atual=safe_float(gasto_cardio.value, "Gasto cardio"),
                dias_treino_extra=safe_int(dias_extra.value, "Dias extras"),
                intensidade=safe_int(intensidade.value, "Intensidade"),
                kcal_sessao_extra_musculacao=safe_float(
                    musc_min.value or 0, "Kcal musculação mínima"
                ),
                kcal_sessao_extra_musculacao_max=(
                    safe_float(musc_max.value, "Kcal musculação máxima")
                    if musc_max.value
                    else None
                ),
                kcal_sessao_extra_cardio=safe_float(
                    cardio_min.value or 0, "Kcal cardio mínima"
                ),
                kcal_sessao_extra_cardio_max=(
                    safe_float(cardio_max.value, "Kcal cardio máxima")
                    if cardio_max.value
                    else None
                ),
                ajuste_calorico_diario=safe_float(ajuste.value or 0, "Ajuste diário"),
                data_inicio=date.today(),
            )
            prazo = simulacao["impacto_prazo"]
            dieta = simulacao["impacto_dieta"]
            resultado.value = (
                f"GET atual: {simulacao['get_atual']:.2f} kcal | "
                f"GET simulado: {simulacao['get_simulado']:.2f} kcal\n"
                f"Dias economizados: {prazo['dias_economizados'] or '-'} | "
                f"Kcal/dia adicionais: {dieta['diferenca_kcal_dia']:.2f}"
            )
            show_message(page, "Simulação concluída.")
        except Exception as exc:
            show_message(page, str(exc), error=True)

    return ft.Column(
        [
            ft.Text("Simulador", size=28, weight=ft.FontWeight.BOLD),
            ft.Button("Carregar dados atuais", on_click=lambda _: carregar_dados()),
            card(
                "Dados da meta",
                ft.Column(
                    [
                        ft.Row([peso_atual, peso_alvo, data_alvo], wrap=True),
                        ft.Row([consumo_atual, gasto_musc, gasto_cardio], wrap=True),
                    ],
                    spacing=10,
                ),
            ),
            card(
                "Treino extra",
                ft.Column(
                    [
                        dias_extra,
                        ft.Text("Intensidade"),
                        intensidade,
                        ft.Row([musc_min, musc_max], wrap=True),
                        ft.Row([cardio_min, cardio_max], wrap=True),
                        ajuste,
                        ft.Button("Executar simulação", on_click=lambda _: executar()),
                        resultado,
                    ],
                    spacing=10,
                ),
            ),
        ],
        spacing=16,
        scroll=ft.ScrollMode.ADAPTIVE,
    )
