import flet as ft

from ui.avaliacao import build_avaliacao
from ui.common import AppState
from ui.dashboard import build_dashboard
from ui.dieta import build_dieta
from ui.simulador import build_simulador
from ui.treinos import build_treinos


def main(page: ft.Page) -> None:
    page.title = "Calculadora Preditiva de Calorias"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.window.width = 1180
    page.window.height = 760
    page.window.min_width = 900
    page.window.min_height = 650
    page.padding = 0

    state = AppState()
    content = ft.Container(expand=True, padding=24)

    tabs = {
        0: lambda: build_dashboard(page, state),
        1: lambda: build_avaliacao(page, state),
        2: lambda: build_treinos(page, state),
        3: lambda: build_dieta(page, state),
        4: lambda: build_simulador(page, state),
    }

    def trocar_aba(_: ft.ControlEvent) -> None:
        content.content = tabs[rail.selected_index]()
        page.update()

    rail = ft.NavigationRail(
        selected_index=0,
        label_type=ft.NavigationRailLabelType.ALL,
        min_width=100,
        min_extended_width=220,
        leading=ft.Text("Calorias", weight=ft.FontWeight.BOLD),
        group_alignment=-0.9,
        on_change=trocar_aba,
        destinations=[
            ft.NavigationRailDestination(
                icon=ft.Icons.DASHBOARD_OUTLINED,
                selected_icon=ft.Icons.DASHBOARD,
                label="Dashboard",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.PERSON_OUTLINE,
                selected_icon=ft.Icons.PERSON,
                label="Avaliação",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.FITNESS_CENTER_OUTLINED,
                selected_icon=ft.Icons.FITNESS_CENTER,
                label="Treinos",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.RESTAURANT_OUTLINED,
                selected_icon=ft.Icons.RESTAURANT,
                label="Dieta",
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.CALCULATE_OUTLINED,
                selected_icon=ft.Icons.CALCULATE,
                label="Simulador",
            ),
        ],
    )

    content.content = tabs[0]()
    page.appbar = ft.AppBar(
        title=ft.Text("Calculadora Preditiva de Calorias"),
        bgcolor=ft.Colors.BLUE_GREY_900,
        color=ft.Colors.WHITE,
    )
    page.add(ft.Row([rail, content], expand=True))
    page.update()


if __name__ == "__main__":
    ft.run(main)
