import flet as ft

from database.queries import listar_usuarios
from ui.avaliacao import build_avaliacao
from ui.common import AppState, build_theme, show_message
from ui.dashboard import build_dashboard
from ui.dieta import build_dieta
from ui.simulador import build_simulador
from ui.treinos import build_treinos


def main(page: ft.Page) -> None:
    page.title = "Calculadora Preditiva de Calorias"
    page.theme = build_theme(dark=False)
    page.dark_theme = build_theme(dark=True)
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = ft.Colors.SURFACE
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

    def alternar_tema(_: ft.ControlEvent) -> None:
        if page.theme_mode == ft.ThemeMode.DARK:
            page.theme_mode = ft.ThemeMode.LIGHT
            botao_tema.icon = ft.Icons.DARK_MODE_OUTLINED
            botao_tema.tooltip = "Ativar modo noturno"
        else:
            page.theme_mode = ft.ThemeMode.DARK
            botao_tema.icon = ft.Icons.LIGHT_MODE_OUTLINED
            botao_tema.tooltip = "Ativar modo claro"
        page.update()

    def recarregar_usuarios_header() -> None:
        """Mantém o seletor do cabeçalho sincronizado com o banco."""
        try:
            usuarios = listar_usuarios()
            seletor_usuario.options = [
                ft.DropdownOption(key=str(item["id"]), text=str(item["nome"]))
                for item in usuarios
            ]
            seletor_usuario.value = (
                str(state.usuario_id) if state.usuario_id is not None else None
            )
        except Exception:
            seletor_usuario.options = []

    def usuario_header_selecionado(_: ft.ControlEvent) -> None:
        try:
            if not seletor_usuario.value:
                return
            user_id = int(seletor_usuario.value)
            nome = next(
                (
                    item.text
                    for item in seletor_usuario.options
                    if item.key == seletor_usuario.value
                ),
                str(user_id),
            )
            state.selecionar_usuario(user_id, nome)
            content.content = tabs[rail.selected_index]()
            page.update()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    seletor_usuario = ft.Dropdown(
        label="Usuário",
        hint_text="Selecione um usuário",
        options=[],
        width=250,
        dense=True,
        on_select=usuario_header_selecionado,
    )
    state.on_usuario_alterado = recarregar_usuarios_header
    recarregar_usuarios_header()

    botao_tema = ft.IconButton(
        icon=ft.Icons.DARK_MODE_OUTLINED,
        tooltip="Ativar modo noturno",
        icon_color=ft.Colors.PRIMARY,
        on_click=alternar_tema,
    )

    marca = ft.Container(
        content=ft.Column(
            [
                ft.Container(
                    content=ft.Icon(
                        ft.Icons.LOCAL_FIRE_DEPARTMENT_ROUNDED,
                        color=ft.Colors.ON_PRIMARY,
                        size=22,
                    ),
                    width=42,
                    height=42,
                    bgcolor=ft.Colors.PRIMARY,
                    border_radius=12,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(
                    "Calorias",
                    size=12,
                    weight=ft.FontWeight.BOLD,
                    color=ft.Colors.ON_SURFACE,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
            tight=True,
        ),
        padding=ft.Padding.only(top=18, bottom=10),
    )

    rail = ft.NavigationRail(
        selected_index=0,
        label_type=ft.NavigationRailLabelType.ALL,
        min_width=100,
        min_extended_width=220,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        indicator_color=ft.Colors.PRIMARY_CONTAINER,
        leading=marca,
        group_alignment=-0.85,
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
        toolbar_height=64,
        title=ft.Row(
            [
                ft.Icon(
                    ft.Icons.MONITOR_HEART_OUTLINED,
                    color=ft.Colors.PRIMARY,
                    size=20,
                ),
                ft.Text(
                    "Calculadora Preditiva de Calorias",
                    size=17,
                    weight=ft.FontWeight.W_600,
                    color=ft.Colors.ON_SURFACE,
                ),
            ],
            spacing=8,
        ),
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        color=ft.Colors.ON_SURFACE,
        elevation=0,
        actions=[
            ft.Container(content=seletor_usuario, padding=ft.Padding.only(top=8)),
            botao_tema,
            ft.Container(width=8),
        ],
    )
    page.add(
        ft.Column(
            [
                ft.Divider(height=1, thickness=1, color=ft.Colors.OUTLINE_VARIANT),
                ft.Row([rail, content], expand=True, spacing=0),
            ],
            spacing=0,
            expand=True,
        )
    )
    page.update()


if __name__ == "__main__":
    ft.run(main)
