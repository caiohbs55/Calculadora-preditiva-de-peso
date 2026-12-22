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
    number_field,
    option,
    parse_date,
    require_usuario,
    safe_float,
    show_message,
)


def build_dieta(page: ft.Page, state: AppState) -> ft.Control:
    data = ft.TextField(label="Data (AAAA-MM-DD)", value=date.today().isoformat())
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
    )
    descricao = ft.TextField(label="Descrição")
    calorias = number_field("Calorias diretas", suffix="kcal")
    proteinas = number_field("Proteínas", suffix="g")
    carboidratos = number_field("Carboidratos", suffix="g")
    gorduras = number_field("Gorduras", suffix="g")
    resultado = ft.Text("Nenhuma refeição carregada.")
    tabela = ft.DataTable(
        columns=[
            ft.DataColumn(ft.Text("Refeição")),
            ft.DataColumn(ft.Text("Descrição")),
            ft.DataColumn(ft.Text("Kcal")),
        ],
        rows=[],
    )

    def atualizar_resumo() -> None:
        try:
            usuario_id = require_usuario(state)
            data_registro = parse_date(data.value, "Data")
            refeicoes = listar_refeicoes_por_data(usuario_id, data_registro)
            totais = calcular_soma_calorias_refeicoes(refeicoes)
            tabela.rows = [
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(str(item["tipo_refeicao"]))),
                        ft.DataCell(ft.Text(str(item["descricao"]))),
                        ft.DataCell(ft.Text(f"{float(item['calorias_kcal']):.2f}")),
                    ]
                )
                for item in refeicoes
            ]
            resultado.value = (
                f"Total: {totais['total_calorias']:.2f} kcal | "
                f"Proteínas: {totais['total_proteinas']:.2f} g | "
                f"Carboidratos: {totais['total_carboidratos']:.2f} g | "
                f"Gorduras: {totais['total_gorduras']:.2f} g"
            )
            page.update()
        except Exception as exc:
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

    return ft.Column(
        [
            ft.Text("Dieta", size=28, weight=ft.FontWeight.BOLD),
            card(
                "Nova refeição",
                ft.Column(
                    [
                        ft.Row([data, tipo], wrap=True),
                        descricao,
                        ft.Row([calorias, proteinas, carboidratos, gorduras], wrap=True),
                        ft.Text(
                            "Se as calorias diretas forem vazias, o sistema calcula por 4/4/9."
                        ),
                        ft.Button("Salvar refeição", on_click=lambda _: salvar()),
                    ],
                    spacing=10,
                ),
            ),
            card(
                "Resumo diário",
                ft.Column(
                    [
                        ft.Button(
                            "Atualizar resumo",
                            on_click=lambda _: atualizar_resumo(),
                        ),
                        resultado,
                        ft.Container(content=tabela, expand=True),
                    ],
                    spacing=10,
                ),
            ),
        ],
        spacing=16,
        scroll=ft.ScrollMode.ADAPTIVE,
    )
