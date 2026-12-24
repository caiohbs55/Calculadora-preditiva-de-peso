from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable

import flet as ft

# =========================================================
# PALETA / TEMA (verde esmeralda — dia e noite)
# =========================================================

GREEN_DAY = "#059669"
GREEN_NIGHT = "#34D399"


@dataclass
class AppState:
    usuario_id: int | None = None
    usuario_nome: str | None = None
    peso_kg: float | None = None
    on_usuario_alterado: Callable[[], None] | None = None

    def selecionar_usuario(
        self,
        usuario_id: int | None,
        nome: str | None = None,
        peso_kg: float | None = None,
    ) -> None:
        self.usuario_id = usuario_id
        self.usuario_nome = nome
        if peso_kg is not None:
            self.peso_kg = peso_kg
        if self.on_usuario_alterado:
            self.on_usuario_alterado()


def build_theme(dark: bool = False) -> ft.Theme:
    """Tema claro (branco/verde) e tema noturno (verde escuro)."""
    if dark:
        scheme = ft.ColorScheme(
            primary=GREEN_NIGHT,
            on_primary="#052E1B",
            primary_container="#064E3B",
            on_primary_container="#D1FAE5",
            secondary="#10B981",
            on_secondary="#022C22",
            secondary_container="#064E3B",
            on_secondary_container="#D1FAE5",
            surface="#0B1411",
            on_surface="#ECFDF5",
            on_surface_variant="#A7BDB3",
            outline="#4B6359",
            outline_variant="#243B32",
            surface_container_lowest="#111E19",
            surface_container_low="#15251F",
            surface_container="#192B24",
            surface_container_high="#1E332B",
            surface_container_highest="#243C32",
            error="#F87171",
            on_error="#450A0A",
        )
    else:
        scheme = ft.ColorScheme(
            primary=GREEN_DAY,
            on_primary="#FFFFFF",
            primary_container="#D1FAE5",
            on_primary_container="#064E3B",
            secondary="#10B981",
            on_secondary="#FFFFFF",
            secondary_container="#DCFCE7",
            on_secondary_container="#14532D",
            surface="#F5FBF7",
            on_surface="#0F1F19",
            on_surface_variant="#4B655B",
            outline="#8AA79B",
            outline_variant="#D6E6DE",
            surface_container_lowest="#FFFFFF",
            surface_container_low="#F0F8F4",
            surface_container="#E6F3EC",
            surface_container_high="#DCEEE5",
            surface_container_highest="#D2E9DD",
            error="#DC2626",
            on_error="#FFFFFF",
        )
    return ft.Theme(color_scheme=scheme)


# =========================================================
# VALIDAÇÃO / DATAS
# =========================================================

def safe_float(value: str | float | int | None, field_name: str = "valor") -> float:
    try:
        numero = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} deve ser numérico.") from exc
    if numero != numero:
        raise ValueError(f"{field_name} é inválido.")
    return numero


def safe_int(value: str | int | None, field_name: str = "valor") -> int:
    numero = safe_float(value, field_name)
    if not numero.is_integer():
        raise ValueError(f"{field_name} deve ser um número inteiro.")
    return int(numero)


def formatar_data_input(valor: str | None) -> str:
    """Máscara DD/MM/AAAA: mantém só dígitos e insere as barras automaticamente."""
    digitos = "".join(ch for ch in (valor or "") if ch.isdigit())[:8]
    partes = []
    if digitos:
        partes.append(digitos[:2])
    if len(digitos) > 2:
        partes.append(digitos[2:4])
    if len(digitos) > 4:
        partes.append(digitos[4:8])
    return "/".join(partes)


def _mascara_data(e: ft.ControlEvent) -> None:
    campo = e.control
    formatado = formatar_data_input(campo.value)
    if formatado != campo.value:
        campo.value = formatado
        campo.update()


def formatar_data(valor) -> str:
    """Converte date/datetime/string ISO para o formato de exibição DD/MM/AAAA."""
    if valor is None:
        return ""
    if hasattr(valor, "strftime"):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor).strip()
    if not texto:
        return ""
    for fmt, corte in (
        ("%Y-%m-%d", 10),
        ("%d/%m/%Y", 10),
        ("%d-%m-%Y", 10),
        ("%Y-%m-%d", len(texto)),
    ):
        try:
            return datetime.strptime(texto[:corte], fmt).strftime("%d/%m/%Y")
        except ValueError:
            continue
    return texto


def parse_date(value: str, field_name: str = "data") -> date:
    """Aceita DD/MM/AAAA (formato da interface), DDMMAAAA e ISO AAAA-MM-DD."""
    texto = (value or "").strip()
    if not texto:
        raise ValueError(f"Informe {field_name}.")
    formatos = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y")
    for fmt in formatos:
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    somente_digitos = "".join(ch for ch in texto if ch.isdigit())
    if len(somente_digitos) == 8:
        try:
            return datetime.strptime(somente_digitos, "%d%m%Y").date()
        except ValueError:
            pass
    raise ValueError(f"{field_name} deve usar o formato DD/MM/AAAA.")


def date_field(
    label: str,
    value=None,
    width: int | None = 200,
    on_change: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.TextField:
    """Campo de data com máscara automática DD/MM/AAAA."""
    if value is None or value == "":
        texto = ""
    else:
        texto = formatar_data(value)

    def _ao_mudar(e: ft.ControlEvent) -> None:
        _mascara_data(e)
        if on_change is not None:
            on_change(e)

    campo = ft.TextField(
        label=label,
        value=texto,
        keyboard_type=ft.KeyboardType.NUMBER,
        on_change=_ao_mudar,
        border_radius=12,
    )
    if width is not None:
        campo.width = width
    return campo


# =========================================================
# COMPONENTES VISUAIS
# =========================================================

def show_message(page: ft.Page, message: str, error: bool = False) -> None:
    snack_bar = ft.SnackBar(
        content=ft.Text(message, color=ft.Colors.WHITE),
        bgcolor=ft.Colors.ERROR if error else GREEN_DAY,
        open=True,
    )
    page.show_dialog(snack_bar)


def page_header(title: str, subtitle: str = "") -> ft.Control:
    controles = [
        ft.Text(
            title,
            size=30,
            weight=ft.FontWeight.BOLD,
            color=ft.Colors.ON_SURFACE,
        )
    ]
    if subtitle:
        controles.append(
            ft.Text(
                subtitle,
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        )
    return ft.Column(controles, spacing=2, tight=True)


def card(title: str, content: ft.Control) -> ft.Container:
    """Cartão com superfície do tema, borda discreta e sem largura fixa."""
    return ft.Container(
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(
                            width=4,
                            height=20,
                            bgcolor=ft.Colors.PRIMARY,
                            border_radius=2,
                        ),
                        ft.Text(
                            title,
                            size=17,
                            weight=ft.FontWeight.BOLD,
                            color=ft.Colors.ON_SURFACE,
                        ),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                content,
            ],
            spacing=14,
        ),
        padding=20,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOWEST,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        border_radius=18,
        shadow=ft.BoxShadow(
            blur_radius=16,
            spread_radius=0,
            color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
            offset=ft.Offset(0, 4),
        ),
    )


def number_field(
    label: str,
    value: str = "",
    suffix: str | None = None,
    width: int | None = None,
) -> ft.TextField:
    campo = ft.TextField(
        label=label,
        value=value,
        suffix=suffix,
        keyboard_type=ft.KeyboardType.NUMBER,
        border_radius=12,
    )
    if width is not None:
        campo.width = width
    return campo


def option(key: str, text: str | None = None) -> ft.DropdownOption:
    return ft.DropdownOption(key=key, text=text or key)


def primary_button(text: str, on_click, icon: str | None = None) -> ft.FilledButton:
    return ft.FilledButton(
        content=ft.Text(text, weight=ft.FontWeight.W_600),
        icon=icon,
        on_click=on_click,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
    )


def secondary_button(text: str, on_click, icon: str | None = None) -> ft.OutlinedButton:
    return ft.OutlinedButton(
        content=ft.Text(text, weight=ft.FontWeight.W_600),
        icon=icon,
        on_click=on_click,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
    )


def styled_table(columns: list[str], rows: list[ft.DataRow] | None = None) -> ft.DataTable:
    return ft.DataTable(
        columns=[
            ft.DataColumn(
                ft.Text(
                    nome,
                    size=12,
                    weight=ft.FontWeight.W_600,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )
            for nome in columns
        ],
        rows=rows or [],
        bgcolor=ft.Colors.TRANSPARENT,
        heading_row_color=ft.Colors.SURFACE_CONTAINER_LOW,
        heading_row_height=42,
        data_row_min_height=44,
        data_row_max_height=52,
        horizontal_margin=12,
        column_spacing=22,
        divider_thickness=0.5,
        border_radius=12,
    )


def table_wrap(tabela: ft.DataTable) -> ft.Row:
    """Evita o retângulo cinza gigante: sem expand, só rolagem horizontal se precisar."""
    return ft.Row(
        [tabela],
        scroll=ft.ScrollMode.AUTO,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


def scroll_page(controls: list[ft.Control], spacing: int = 18) -> ft.Column:
    """Página com rolagem vertical e faixa de respiro à direita.

    A faixa de 18 px mantém a barra de rolagem no canto da área de conteúdo,
    sem cobrir os cantos dos cartões/campos.
    """
    return ft.Column(
        [
            ft.Container(
                content=ft.Column(
                    controls,
                    spacing=spacing,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
                padding=ft.Padding.only(right=18),
            )
        ],
        spacing=0,
        scroll=ft.ScrollMode.ADAPTIVE,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        expand=True,
    )


def require_usuario(state: AppState) -> int:
    if state.usuario_id is None:
        raise ValueError("Selecione ou crie um usuário na tela Avaliação.")
    return state.usuario_id
