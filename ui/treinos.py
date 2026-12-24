from __future__ import annotations

import flet as ft

from core.servico import (
    DIAS_SEMANA,
    calcular_treinos_registrados,
    remover_treino_cardio_usuario,
    remover_treino_musculacao_usuario,
    salvar_treino_cardio_usuario,
    salvar_treino_musculacao_usuario,
)
from database.queries import (
    listar_categorias_musculacao,
    listar_modalidades_cardio,
)
from ui.common import (
    AppState,
    card,
    number_field,
    option,
    page_header,
    primary_button,
    require_usuario,
    safe_float,
    safe_int,
    scroll_page,
    secondary_button,
    show_message,
    styled_table,
    table_wrap,
)


def build_treinos(page: ft.Page, state: AppState) -> ft.Control:
    categorias: list[dict] = []
    modalidades: list[dict] = []

    dia_musc = ft.Dropdown(
        label="Dia da semana",
        options=[option(d) for d in DIAS_SEMANA],
        value="Segunda",
        width=170,
    )
    grupo_musc = ft.Dropdown(label="Grupo muscular", options=[], width=260)
    duracao_musc = number_field("Duração", suffix="min", width=150)
    intensidade_musc = ft.Slider(
        min=1,
        max=10,
        divisions=9,
        value=7,
        label="{value}",
        width=460,
    )
    obs_musc = ft.TextField(label="Observações", border_radius=12)
    resultado_musc = ft.Text(
        "Escolha o dia, o grupo e salve (um treino por dia).",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    tabela_musc = styled_table(
        ["Dia", "Grupo", "Min", "Int.", "Kcal", ""],
        [],
    )

    dia_cardio = ft.Dropdown(
        label="Dia da semana",
        options=[option(d) for d in DIAS_SEMANA],
        value="Segunda",
        width=170,
    )
    modalidade = ft.Dropdown(label="Modalidade", options=[], width=260)
    diretas_check = ft.Checkbox(
        label="Informar calorias diretas (painel/relógio)",
        value=False,
    )
    duracao_cardio = number_field("Duração", suffix="min", width=150)
    intensidade_cardio = ft.Slider(
        min=1,
        max=10,
        divisions=9,
        value=7,
        label="{value}",
        width=460,
    )
    calorias_cardio = number_field("Calorias diretas", suffix="kcal", width=190)
    calorias_cardio.disabled = True
    obs_cardio = ft.TextField(label="Observações", border_radius=12)
    resultado_cardio = ft.Text(
        "Selecione a modalidade e salve (vários cardios por dia).",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    resumo_semana = ft.Text(
        "Carregue a agenda semanal para ver o gasto dos treinos.",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    tabela_cardio = styled_table(
        ["Dia", "Modalidade", "Min", "Int.", "Kcal", ""],
        [],
    )

    def carregar_referencias() -> None:
        try:
            categorias.extend(listar_categorias_musculacao())
            grupo_musc.options = [
                option(str(item["id"]), item["categoria"]) for item in categorias
            ]
            if categorias:
                grupo_musc.value = str(categorias[0]["id"])

            modalidades.extend(listar_modalidades_cardio())
            modalidade.options = [
                option(str(item["id"]), item["modalidade"]) for item in modalidades
            ]
            if modalidades:
                modalidade.value = str(modalidades[0]["id"])
            page.update()
        except Exception as exc:
            show_message(page, f"Não foi possível carregar referências: {exc}", error=True)

    def atualizar_agenda(
        mostrar_erro: bool = True,
        atualizar_ui: bool = True,
    ) -> None:
        try:
            usuario_id = require_usuario(state)
            treinos = calcular_treinos_registrados(usuario_id)

            linhas_musc = []
            for item in treinos["detalhes_musculacao"]:
                dia = item["dia_semana"]
                linhas_musc.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(ft.Text(str(dia))),
                            ft.DataCell(ft.Text(str(item["categoria"]))),
                            ft.DataCell(ft.Text(str(item["duracao_min"]))),
                            ft.DataCell(ft.Text(str(item["intensidade"]))),
                            ft.DataCell(ft.Text(f"{item['calorias_calculadas']:.2f}")),
                            ft.DataCell(
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE,
                                    icon_color=ft.Colors.ERROR,
                                    tooltip="Remover treino do dia",
                                    on_click=lambda _, d=dia: remover_musculacao(d),
                                )
                            ),
                        ]
                    )
                )
            tabela_musc.rows = linhas_musc

            linhas_cardio = []
            for item in treinos["detalhes_cardio"]:
                duracao = item.get("duracao_min")
                intensidade = item.get("intensidade")
                linhas_cardio.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(ft.Text(str(item["dia_semana"]))),
                            ft.DataCell(ft.Text(str(item["modalidade"]))),
                            ft.DataCell(ft.Text(str(duracao) if duracao is not None else "-")),
                            ft.DataCell(
                                ft.Text(str(intensidade) if intensidade is not None else "direto")
                            ),
                            ft.DataCell(ft.Text(f"{item['calorias_calculadas']:.2f}")),
                            ft.DataCell(
                                ft.IconButton(
                                    icon=ft.Icons.DELETE_OUTLINE,
                                    icon_color=ft.Colors.ERROR,
                                    tooltip="Remover cardio",
                                    on_click=lambda _, tid=item["id"]: remover_cardio(tid),
                                )
                            ),
                        ]
                    )
                )
            tabela_cardio.rows = linhas_cardio

            resumo_semana.value = (
                f"Semana registrada — Musculação: {treinos['gasto_musculacao_semana']:.2f} kcal "
                f"({treinos['gasto_musculacao_dia']:.2f} kcal/dia) | "
                f"Cardio: {treinos['gasto_cardio_semana']:.2f} kcal "
                f"({treinos['gasto_cardio_dia']:.2f} kcal/dia) | "
                f"Média diária total: {treinos['gasto_treino_dia']:.2f} kcal/dia"
            )
            if atualizar_ui:
                page.update()
        except Exception as exc:
            if mostrar_erro:
                show_message(page, str(exc), error=True)

    def remover_musculacao(dia: str) -> None:
        try:
            usuario_id = require_usuario(state)
            remover_treino_musculacao_usuario(usuario_id, dia)
            show_message(page, f"Treino de musculação de {dia} removido.")
            atualizar_agenda()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def remover_cardio(treino_id: int) -> None:
        try:
            remover_treino_cardio_usuario(int(treino_id))
            show_message(page, "Cardio removido.")
            atualizar_agenda()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def alterar_modo_cardio(_: ft.ControlEvent | None = None) -> None:
        diretas = bool(diretas_check.value)
        calorias_cardio.disabled = not diretas
        duracao_cardio.disabled = diretas
        intensidade_cardio.disabled = diretas
        page.update()

    diretas_check.on_change = alterar_modo_cardio

    def salvar_musculacao() -> None:
        try:
            usuario_id = require_usuario(state)
            if not grupo_musc.value:
                raise ValueError("Selecione o grupo muscular.")
            duracao = safe_int(duracao_musc.value, "Duração")
            intensidade = safe_int(intensidade_musc.value, "Intensidade")
            resultado = salvar_treino_musculacao_usuario(
                usuario_id=usuario_id,
                dia_semana=dia_musc.value,
                musculacao_id=int(grupo_musc.value),
                duracao_min=duracao,
                intensidade=intensidade,
                observacoes=(obs_musc.value or "").strip(),
            )
            resultado_musc.value = (
                f"Salvo em {resultado['dia_semana']}: {resultado['calorias_gastas']:.2f} kcal "
                f"(MET {resultado['met_calculado']:.2f})."
            )
            obs_musc.value = ""
            show_message(page, "Treino de musculação salvo.")
            atualizar_agenda()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def salvar_cardio() -> None:
        try:
            usuario_id = require_usuario(state)
            if not modalidade.value:
                raise ValueError("Selecione a modalidade.")
            if bool(diretas_check.value):
                calorias = safe_float(calorias_cardio.value, "Calorias diretas")
                duracao = (
                    safe_int(duracao_cardio.value, "Duração")
                    if (duracao_cardio.value or "").strip()
                    else None
                )
                resultado = salvar_treino_cardio_usuario(
                    usuario_id=usuario_id,
                    dia_semana=dia_cardio.value,
                    cardio_met_id=int(modalidade.value),
                    duracao_min=duracao,
                    calorias_diretas=calorias,
                    observacoes=(obs_cardio.value or "").strip(),
                )
                detalhe = f"{resultado['calorias_gastas']:.2f} kcal (informadas)"
            else:
                duracao = safe_int(duracao_cardio.value, "Duração")
                intensidade = safe_int(intensidade_cardio.value, "Intensidade")
                resultado = salvar_treino_cardio_usuario(
                    usuario_id=usuario_id,
                    dia_semana=dia_cardio.value,
                    cardio_met_id=int(modalidade.value),
                    duracao_min=duracao,
                    intensidade=intensidade,
                    observacoes=(obs_cardio.value or "").strip(),
                )
                detalhe = (
                    f"MET {resultado['met_calculado']:.2f} | "
                    f"{resultado['calorias_gastas']:.2f} kcal"
                )
            resultado_cardio.value = f"Salvo em {resultado['dia_semana']}: {detalhe}."
            obs_cardio.value = ""
            show_message(page, "Cardio salvo.")
            atualizar_agenda()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    carregar_referencias()
    if state.usuario_id is not None:
        atualizar_agenda(mostrar_erro=False, atualizar_ui=False)

    return scroll_page(
        [
            page_header(
                "Treinos",
                "Musculação: um registro por dia da semana. Cardio: várias sessões por dia.",
            ),
            ft.Row(
                [
                    secondary_button(
                        "Atualizar agenda semanal",
                        atualizar_agenda,
                        ft.Icons.REFRESH,
                    ),
                    resumo_semana,
                ],
                wrap=True,
                spacing=12,
                run_spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            card(
                "Musculação (um registro por dia da semana)",
                ft.Column(
                    [
                        ft.Row([dia_musc, grupo_musc, duracao_musc], wrap=True, spacing=10, run_spacing=10),
                        ft.Text(
                            "Intensidade da sessão (1 a 10)",
                            size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        intensidade_musc,
                        obs_musc,
                        ft.Row(
                            [
                                primary_button(
                                    "Salvar musculação",
                                    salvar_musculacao,
                                    ft.Icons.FITNESS_CENTER,
                                )
                            ],
                            wrap=True,
                        ),
                        resultado_musc,
                        table_wrap(tabela_musc),
                    ],
                    spacing=12,
                ),
            ),
            card(
                "Cardio (vários registros por dia da semana)",
                ft.Column(
                    [
                        ft.Row([dia_cardio, modalidade], wrap=True, spacing=10, run_spacing=10),
                        diretas_check,
                        ft.Row([duracao_cardio, calorias_cardio], wrap=True, spacing=10, run_spacing=10),
                        ft.Text(
                            "Intensidade (1 a 10) — usada quando não há calorias diretas",
                            size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        intensidade_cardio,
                        obs_cardio,
                        ft.Row(
                            [
                                primary_button(
                                    "Salvar cardio",
                                    salvar_cardio,
                                    ft.Icons.DIRECTIONS_RUN,
                                )
                            ],
                            wrap=True,
                        ),
                        resultado_cardio,
                        table_wrap(tabela_cardio),
                    ],
                    spacing=12,
                ),
            ),
        ],
    )
