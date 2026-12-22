from dataclasses import dataclass
from datetime import date
from typing import Callable

import flet as ft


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


def parse_date(value: str, field_name: str = "data") -> date:
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValueError(f"{field_name} deve usar o formato AAAA-MM-DD.") from exc


def show_message(page: ft.Page, message: str, error: bool = False) -> None:
    snack_bar = ft.SnackBar(
        content=ft.Text(message),
        bgcolor=ft.Colors.RED_700 if error else ft.Colors.GREEN_700,
        open=True,
    )
    page.show_dialog(snack_bar)


def card(title: str, content: ft.Control) -> ft.Container:
    return ft.Container(
        content=ft.Column(
            [
                ft.Text(title, size=18, weight=ft.FontWeight.BOLD),
                content,
            ],
            spacing=12,
        ),
        padding=16,
        border=ft.Border.all(1, ft.Colors.BLUE_GREY_200),
        border_radius=10,
        width=1000,
        max_width=1100,
    )


def number_field(label: str, value: str = "", suffix: str | None = None) -> ft.TextField:
    return ft.TextField(
        label=label,
        value=value,
        suffix=suffix,
        keyboard_type=ft.KeyboardType.NUMBER,
    )


def option(key: str, text: str | None = None) -> ft.DropdownOption:
    return ft.DropdownOption(key=key, text=text or key)


def require_usuario(state: AppState) -> int:
    if state.usuario_id is None:
        raise ValueError("Selecione ou crie um usuário na tela Avaliação.")
    return state.usuario_id
