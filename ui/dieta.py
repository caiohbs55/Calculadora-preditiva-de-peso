from datetime import date

import flet as ft

from core.calculos import (
    calcular_calorias_macros,
    calcular_soma_calorias_refeicoes,
)
from database.queries import (
    listar_refeicoes_por_data,
    salvar_refeicao,
)
from ui.common import (
    AppState,
    card,
    date_field,
    formatar_data,
    number_field,
    option,
    page_header,
    parse_date,
    primary_button,
    require_usuario,
    safe_float,
    scroll_page,
    show_message,
    styled_table,
    table_wrap,
)


def build_dieta(page: ft.Page, state: AppState) -> ft.Control:
    data = date_field("Data", value=date.today(), width=190)
    tipo = ft.Dropdown(
        label="Tipo de refeição",
        options=[
            option("Café da manhã"),
            option("Almoço"),
            option("Lanche"),
            option("Jantar"),
            option("Ceia"),
        ],
        value="Café da manhã",
        width=200,
    )
    descricao = ft.TextField(label="Descrição", border_radius=12)
    calorias = number_field("Calorias diretas", suffix="kcal", width=160)
    proteinas = number_field("Proteínas", suffix="g", width=150)
    carboidratos = number_field("Carboidratos", suffix="g", width=150)
    gorduras = number_field("Gorduras", suffix="g", width=150)
    resultado = ft.Text(
        "Nenhuma refeição carregada.",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    data_resumo = ft.Text(
        formatar_data(date.today()),
        size=12,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    tabela = styled_table(["Refeição", "Descrição", "Kcal"], [])

    def atualizar_resumo(
        mostrar_erro: bool = True,
        atualizar_ui: bool = True,
    ) -> None:
        try:
            usuario_id = require_usuario(state)
            data_registro = parse_date(data.value, "Data")
            refeicoes = listar_refeicoes_por_data(usuario_id, data_registro)
            totais = calcular_soma_calorias_refeicoes(refeicoes)
            tabela.rows = [
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(str(item["tipo_refeicao"]))),
                        ft.DataCell(ft.Text(str(item["descricao"] or "-"))),
                        ft.DataCell(ft.Text(f"{float(item['calorias_kcal']):.2f}")),
                    ]
                )
                for item in refeicoes
            ]
            data_resumo.value = formatar_data(data_registro)
            resultado.value = (
                f"Total: {totais['total_calorias']:.2f} kcal | "
                f"Proteínas: {totais['total_proteinas']:.2f} g | "
                f"Carboidratos: {totais['total_carboidratos']:.2f} g | "
                f"Gorduras: {totais['total_gorduras']:.2f} g"
            )
            if atualizar_ui:
                page.update()
        except Exception as exc:
            if mostrar_erro:
                show_message(page, str(exc), error=True)

    def salvar() -> None:
        try:
            usuario_id = require_usuario(state)
            prot = safe_float(proteinas.value or 0, "Proteínas")
            carb = safe_float(carboidratos.value or 0, "Carboidratos")
            gord = safe_float(gorduras.value or 0, "Gorduras")
            kcal_direta = safe_float(calorias.value, "Calorias") if calorias.value else None

            if kcal_direta is None:
                macros = calcular_calorias_macros(prot, carb, gord)
                kcal_direta = macros["calorias_estimadas"]
            if kcal_direta <= 0:
                raise ValueError("Informe calorias diretas ou macronutrientes.")

            salvar_refeicao(
                usuario_id=usuario_id,
                tipo_refeicao=tipo.value,
                descricao=descricao.value.strip(),
                calorias_kcal=kcal_direta,
                proteinas_g=prot,
                carboidratos_g=carb,
                gorduras_g=gord,
                data_registro=parse_date(data.value, "Data"),
            )
            show_message(page, "Refeição salva.")
            atualizar_resumo()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    if state.usuario_id is not None:
        atualizar_resumo(mostrar_erro=False, atualizar_ui=False)

    return scroll_page(
        [
            page_header(
                "Dieta",
                "Registre as refeições do dia por calorias diretas ou por macronutrientes.",
            ),
            card(
                "Nova refeição",
                ft.Column(
                    [
                        ft.Row([data, tipo], wrap=True, spacing=10, run_spacing=10),
                        descricao,
                        ft.Row(
                            [calorias, proteinas, carboidratos, gorduras],
                            wrap=True,
                            spacing=10,
                            run_spacing=10,
                        ),
                        ft.Text(
                            "Se as calorias diretas forem vazias, o sistema calcula por 4/4/9.",
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        ft.Row(
                            [
                                primary_button(
                                    "Salvar refeição",
                                    salvar,
                                    ft.Icons.RESTAURANT_MENU,
                                )
                            ],
                            wrap=True,
                        ),
                    ],
                    spacing=12,
                ),
            ),
            card(
                "Resumo diário",
                ft.Column(
                    [
                        ft.Row(
                            [
                                primary_button(
                                    "Atualizar resumo",
                                    atualizar_resumo,
                                    ft.Icons.REFRESH,
                                ),
                                data_resumo,
                            ],
                            wrap=True,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        resultado,
                        table_wrap(tabela),
                    ],
                    spacing=12,
                ),
            ),
        ],
    )
