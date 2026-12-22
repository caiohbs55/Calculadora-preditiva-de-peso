from datetime import date, timedelta

import flet as ft

from core.calculos import (
    calcular_aderencia_meta,
    calcular_balanco_calorico,
    calcular_idade,
    calcular_media_diaria_treinos_semana,
)
from core.diagnostico import (
    calcular_distribuicao_get,
    diagnosticar_pontos_fracos,
)
from core.previsao import calcular_meta_peso
from database.queries import (
    buscar_meta_ativa,
    buscar_ultima_avaliacao,
    buscar_usuario,
    listar_consumos_diarios,
    listar_gastos_treino_semana,
    listar_treinos_cardio,
    listar_treinos_musculacao,
    resumo_dieta_dia,
)
from ui.common import AppState, card, require_usuario, show_message


def build_dashboard(page: ft.Page, state: AppState) -> ft.Control:
    status = ft.Text("Selecione um usuário na tela Avaliação.")
    metricas = ft.Row(wrap=True)
    componentes = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text("Componente")),
            ft.DataColumn(ft.Text("Kcal")),
            ft.DataColumn(ft.Text("%")),
        ],
        rows=[],
    )
    alertas = ft.Column([])
    pontos_fortes = ft.Column([])

    def atualizar() -> None:
        try:
            usuario_id = require_usuario(state)
            usuario = buscar_usuario(usuario_id)
            avaliacao = buscar_ultima_avaliacao(usuario_id)
            if usuario is None or avaliacao is None:
                raise ValueError("Cadastre uma avaliação física antes de gerar o dashboard.")

            hoje = date.today()
            inicio_semana = hoje - timedelta(days=hoje.weekday())
            gastos = listar_gastos_treino_semana(usuario_id, inicio_semana, hoje)
            musc_dia = calcular_media_diaria_treinos_semana(
                float(gastos["gasto_musculacao_semana"])
            )
            cardio_dia = calcular_media_diaria_treinos_semana(
                float(gastos["gasto_cardio_semana"])
            )

            dist = calcular_distribuicao_get(
                tmb=float(avaliacao["tmb_calculada"]),
                neat_fator=float(usuario["neat_fator"]),
                gasto_musculacao_dia=musc_dia,
                gasto_cardio_dia=cardio_dia,
            )
            dieta = resumo_dieta_dia(usuario_id, hoje)
            consumo = float(dieta["total_calorias"])

            meta = buscar_meta_ativa(usuario_id)
            meta_calorica = None
            status_meta = None
            ritmo_meta = None
            if meta is not None:
                plano = calcular_meta_peso(
                    peso_inicial_kg=float(meta["peso_inicial_kg"]),
                    peso_alvo_kg=float(meta["peso_alvo_kg"]),
                    data_alvo=meta["data_alvo"],
                    get_diario=dist["get_total"],
                    data_inicio=meta["data_inicio"],
                )
                meta_calorica = plano["consumo_alvo_diario"]
                status_meta = meta["status_saude"]
                ritmo_meta = float(meta["ritmo_semanal_kg"])

            treinos_musc = listar_treinos_musculacao(usuario_id)
            treinos_cardio = listar_treinos_cardio(usuario_id)
            musc_semana = [
                item for item in treinos_musc
                if inicio_semana <= item["data_treino"] <= hoje
            ]
            cardio_semana = [
                item for item in treinos_cardio
                if inicio_semana <= item["data_treino"] <= hoje
            ]
            intensidade_media = (
                sum(float(item["intensidade"]) for item in musc_semana)
                / len(musc_semana)
                if musc_semana
                else None
            )
            minutos_cardio = sum(
                float(item["duracao_min"]) for item in cardio_semana
            )

            consumos = listar_consumos_diarios(usuario_id, 7)
            consumos_diarios = [float(item["total_calorias"]) for item in consumos]
            data_nasc = usuario["data_nascimento"]
            if isinstance(data_nasc, str):
                data_nasc = date.fromisoformat(data_nasc)

            diagnostico = diagnosticar_pontos_fracos(
                distribuicao_get=dist,
                neat_fator=float(usuario["neat_fator"]),
                calorias_consumidas=consumo,
                meta_calorica_diaria=meta_calorica,
                peso_kg=float(avaliacao["peso_kg"]),
                proteinas_g=float(dieta["total_proteinas"]),
                percentual_gordura=(
                    float(avaliacao["percentual_gordura"])
                    if avaliacao["percentual_gordura"] is not None
                    else None
                ),
                sexo=usuario["sexo"],
                idade_cronologica=calcular_idade(data_nasc),
                idade_metabolica=avaliacao["idade_metabolica"],
                sessoes_musculacao_semana=len(musc_semana),
                intensidade_media_musculacao=intensidade_media,
                minutos_cardio_semana=minutos_cardio,
                consumos_diarios=consumos_diarios,
                status_saude_meta=status_meta,
                ritmo_semanal_kg=ritmo_meta,
            )

            balanco = calcular_balanco_calorico(consumo, dist["get_total"])
            aderencia = (
                calcular_aderencia_meta(consumo, meta_calorica)
                if meta_calorica is not None
                else None
            )
            status.value = (
                f"Usuário: {usuario['nome']} | "
                f"GET: {dist['get_total']:.2f} kcal | "
                f"Saldo: {balanco['saldo_kcal']:.2f} kcal ({balanco['status']})"
            )
            metricas.controls = [
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("TMB", weight=ft.FontWeight.BOLD),
                            ft.Text(f"{dist['tmb']:.2f} kcal"),
                        ]
                    ),
                    padding=12,
                    border=ft.Border.all(1, ft.Colors.BLUE_GREY_200),
                    border_radius=8,
                ),
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("Consumo hoje", weight=ft.FontWeight.BOLD),
                            ft.Text(f"{consumo:.2f} kcal"),
                        ]
                    ),
                    padding=12,
                    border=ft.Border.all(1, ft.Colors.BLUE_GREY_200),
                    border_radius=8,
                ),
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("Meta diária", weight=ft.FontWeight.BOLD),
                            ft.Text(
                                f"{meta_calorica:.2f} kcal"
                                if meta_calorica is not None
                                else "Sem meta"
                            ),
                        ]
                    ),
                    padding=12,
                    border=ft.Border.all(1, ft.Colors.BLUE_GREY_200),
                    border_radius=8,
                ),
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text("Aderência", weight=ft.FontWeight.BOLD),
                            ft.Text(
                                f"{aderencia['percentual_aderencia']:.1f}%"
                                if aderencia is not None
                                else "-"
                            ),
                        ]
                    ),
                    padding=12,
                    border=ft.Border.all(1, ft.Colors.BLUE_GREY_200),
                    border_radius=8,
                ),
            ]
            componentes.rows = [
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(item["nome"])),
                        ft.DataCell(ft.Text(f"{item['kcal']:.2f}")),
                        ft.DataCell(ft.Text(f"{item['percentual']:.2f}%")),
                    ]
                )
                for item in dist["componentes"]
            ]
            alertas.controls = [
                ft.Text(
                    f"[{item['severidade'].upper()}] {item['categoria']}: "
                    f"{item['mensagem']} — {item['recomendacao']}"
                )
                for item in diagnostico["pontos_fracos"]
            ]
            pontos_fortes.controls = [
                ft.Text(f"• {item}") for item in diagnostico["pontos_fortes"]
            ]
            page.update()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    return ft.Column(
        [
            ft.Text("Dashboard", size=28, weight=ft.FontWeight.BOLD),
            ft.Button("Atualizar dashboard", on_click=lambda _: atualizar()),
            status,
            metricas,
            card("Distribuição do GET", componentes),
            card("Pontos fracos", alertas),
            card("Pontos fortes", pontos_fortes),
        ],
        spacing=16,
        scroll=ft.ScrollMode.ADAPTIVE,
    )
