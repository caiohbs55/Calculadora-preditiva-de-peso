from datetime import date

import flet as ft

from core.calculos import (
    calcular_gasto_cardio,
    calcular_gasto_exercicio_musculacao,
    calcular_gasto_sessao_musculacao_met,
)
from database.queries import (
    listar_categorias_musculacao,
    listar_exercicios_musculacao,
    listar_modalidades_cardio,
    salvar_treino_cardio,
    salvar_treino_musculacao,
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


def build_treinos(page: ft.Page, state: AppState) -> ft.Control:
    categorias: list[dict] = []
    exercicios_ref: list[dict] = []
    modalidades: list[dict] = []
    exercicios_sessao: list[dict] = []

    data_musc = ft.TextField(label="Data (AAAA-MM-DD)", value=date.today().isoformat())
    nome_treino = ft.TextField(label="Nome do treino")
    duracao_musc = number_field("Duração", suffix="min")
    intensidade_musc = ft.Slider(
        min=1,
        max=10,
        divisions=9,
        value=5,
        label="{value}",
    )
    categoria = ft.Dropdown(label="Categoria", options=[], expand=True)
    exercicio = ft.Dropdown(label="Exercício", options=[], expand=True)
    series = number_field("Séries")
    repeticoes = number_field("Repetições")
    carga = number_field("Carga", suffix="kg")
    exercicio_intensidade = ft.Slider(
        min=1,
        max=10,
        divisions=9,
        value=5,
        label="{value}",
    )
    lista_exercicios = ft.Column([])
    resultado_musc = ft.Text("Adicione exercícios à sessão.")

    data_cardio = ft.TextField(label="Data (AAAA-MM-DD)", value=date.today().isoformat())
    modalidade = ft.Dropdown(label="Modalidade", options=[], expand=True)
    duracao_cardio = number_field("Duração", suffix="min")
    intensidade_cardio = ft.Slider(
        min=1,
        max=10,
        divisions=9,
        value=5,
        label="{value}",
    )
    resultado_cardio = ft.Text("Selecione uma modalidade.")

    def carregar_referencias() -> None:
        try:
            categorias.extend(listar_categorias_musculacao())
            categoria.options = [
                option(str(item["id"]), item["categoria"]) for item in categorias
            ]
            if categorias:
                categoria.value = str(categorias[0]["id"])

            exercicios_ref.extend(listar_exercicios_musculacao())
            exercicio.options = [
                option(str(item["id"]), f"{item['nome']} ({item['regiao']})")
                for item in exercicios_ref
            ]
            if exercicios_ref:
                exercicio.value = str(exercicios_ref[0]["id"])

            modalidades.extend(listar_modalidades_cardio())
            modalidade.options = [
                option(str(item["id"]), item["modalidade"]) for item in modalidades
            ]
            if modalidades:
                modalidade.value = str(modalidades[0]["id"])
            page.update()
        except Exception as exc:
            show_message(page, f"Não foi possível carregar referências: {exc}", error=True)

    def categoria_alterada(_: ft.ControlEvent) -> None:
        if not categoria.value:
            return
        categoria_id = int(categoria.value)
        filtrados = [
            item for item in exercicios_ref if item["categoria"] == next(
                (c["categoria"] for c in categorias if c["id"] == categoria_id),
                "",
            )
        ]
        exercicio.options = [
            option(str(item["id"]), f"{item['nome']} ({item['regiao']})")
            for item in filtrados
        ]
        exercicio.value = str(filtrados[0]["id"]) if filtrados else None
        page.update()

    def atualizar_lista_exercicios() -> None:
        lista_exercicios.controls = [
            ft.Text(
                f"{item['nome_exercicio']} | {item['series']}x{item['repeticoes']} "
                f"@ {item['carga_kg']} kg | {item['calorias_estimadas']} kcal"
            )
            for item in exercicios_sessao
        ]
        page.update()

    def adicionar_exercicio() -> None:
        try:
            if not categoria.value or not exercicio.value:
                raise ValueError("Selecione categoria e exercício.")
            categoria_id = int(categoria.value)
            exercicio_id = int(exercicio.value)
            cat = next(item for item in categorias if item["id"] == categoria_id)
            ref = next(item for item in exercicios_ref if item["id"] == exercicio_id)
            series_val = safe_int(series.value, "Séries")
            reps_val = safe_int(repeticoes.value, "Repetições")
            carga_val = safe_float(carga.value, "Carga")
            intensidade_val = safe_int(exercicio_intensidade.value, "Intensidade")
            kcal = calcular_gasto_exercicio_musculacao(
                series_val,
                cat["kcal_por_serie_min"],
                cat["kcal_por_serie_max"],
                intensidade_val,
            )
            exercicios_sessao.append(
                {
                    "exercicio_id": exercicio_id,
                    "categoria_id": categoria_id,
                    "nome_exercicio": ref["nome"],
                    "series": series_val,
                    "repeticoes": reps_val,
                    "carga_kg": carga_val,
                    "intensidade": intensidade_val,
                    "calorias_estimadas": kcal,
                }
            )
            atualizar_lista_exercicios()
            resultado_musc.value = f"Exercícios adicionados: {len(exercicios_sessao)}"
            page.update()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def salvar_musculacao() -> None:
        try:
            usuario_id = require_usuario(state)
            if not exercicios_sessao:
                raise ValueError("Adicione pelo menos um exercício.")
            cat = next(item for item in categorias if item["id"] == int(categoria.value))
            gasto = calcular_gasto_sessao_musculacao_met(
                peso_kg=safe_float(state.peso_kg or 80, "Peso"),
                duracao_min=safe_int(duracao_musc.value, "Duração"),
                met_base_min=cat["met_base_min"],
                met_base_max=cat["met_base_max"],
                intensidade=safe_int(intensidade_musc.value, "Intensidade"),
            )
            salvar_treino_musculacao(
                usuario_id=usuario_id,
                nome_treino=nome_treino.value.strip(),
                duracao_min=safe_int(duracao_musc.value, "Duração"),
                intensidade=safe_int(intensidade_musc.value, "Intensidade"),
                calorias_gastas=gasto["calorias_gastas"],
                exercicios=exercicios_sessao,
                data_treino=parse_date(data_musc.value, "Data"),
            )
            show_message(page, "Treino de musculação salvo.")
            exercicios_sessao.clear()
            atualizar_lista_exercicios()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def salvar_cardio() -> None:
        try:
            usuario_id = require_usuario(state)
            if not modalidade.value:
                raise ValueError("Selecione uma modalidade.")
            item = next(m for m in modalidades if m["id"] == int(modalidade.value))
            gasto = calcular_gasto_cardio(
                peso_kg=safe_float(state.peso_kg or 80, "Peso"),
                duracao_min=safe_int(duracao_cardio.value, "Duração"),
                met_min=item["met_min"],
                met_max=item["met_max"],
                intensidade=safe_int(intensidade_cardio.value, "Intensidade"),
            )
            salvar_treino_cardio(
                usuario_id=usuario_id,
                cardio_met_id=item["id"],
                duracao_min=safe_int(duracao_cardio.value, "Duração"),
                intensidade=safe_int(intensidade_cardio.value, "Intensidade"),
                met_calculado=gasto["met_calculado"],
                calorias_gastas=gasto["calorias_gastas"],
                data_treino=parse_date(data_cardio.value, "Data"),
            )
            resultado_cardio.value = (
                f"MET: {gasto['met_calculado']:.2f} | "
                f"Gasto: {gasto['calorias_gastas']:.2f} kcal"
            )
            show_message(page, "Treino de cardio salvo.")
        except Exception as exc:
            show_message(page, str(exc), error=True)

    categoria.on_change = categoria_alterada
    carregar_referencias()

    return ft.Column(
        [
            ft.Text("Treinos", size=28, weight=ft.FontWeight.BOLD),
            card(
                "Musculação",
                ft.Column(
                    [
                        ft.Row([data_musc, nome_treino, duracao_musc], wrap=True),
                        ft.Text("Intensidade da sessão"),
                        intensidade_musc,
                        ft.Row([categoria, exercicio], wrap=True),
                        ft.Row([series, repeticoes, carga], wrap=True),
                        ft.Text("Intensidade do exercício"),
                        exercicio_intensidade,
                        ft.Button(
                            "Adicionar exercício",
                            on_click=lambda _: adicionar_exercicio(),
                        ),
                        lista_exercicios,
                        resultado_musc,
                        ft.Button(
                            "Salvar sessão",
                            on_click=lambda _: salvar_musculacao(),
                        ),
                    ],
                    spacing=10,
                ),
            ),
            card(
                "Cardio",
                ft.Column(
                    [
                        ft.Row([data_cardio, modalidade, duracao_cardio], wrap=True),
                        ft.Text("Intensidade"),
                        intensidade_cardio,
                        ft.Button(
                            "Salvar cardio",
                            on_click=lambda _: salvar_cardio(),
                        ),
                        resultado_cardio,
                    ],
                    spacing=10,
                ),
            ),
        ],
        spacing=16,
        scroll=ft.ScrollMode.ADAPTIVE,
    )
