from datetime import date

import flet as ft

from core.calculos import (
    calcular_composicao_corporal,
    calcular_idade,
    calcular_idade_metabolica,
    calcular_tmb,
)
from database.queries import (
    buscar_ultima_avaliacao,
    buscar_usuario,
    criar_usuario,
    listar_niveis_neat,
    listar_referencia_idade_metabolica,
    salvar_avaliacao,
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
    safe_float,
    safe_int,
    scroll_page,
    show_message,
)


def build_avaliacao(page: ft.Page, state: AppState) -> ft.Control:
    nome = ft.TextField(label="Nome", width=300, border_radius=12)
    sexo = ft.Dropdown(
        label="Sexo",
        options=[option("M", "Masculino"), option("F", "Feminino")],
        value="M",
        width=170,
    )
    nascimento = date_field("Data de nascimento", width=210)
    altura = number_field("Altura", suffix="cm", width=150)
    neat = ft.Dropdown(label="Nível de NEAT", options=[], width=270)

    peso = number_field("Peso atual", suffix="kg", width=150)
    percentual_gordura = number_field("% de gordura", suffix="%", width=150)
    massa_magra = number_field("Massa livre de gordura", suffix="kg", width=200)
    metodo = ft.Dropdown(
        label="Método de composição",
        options=[
            option("DEXA"),
            option("Dobras Cutâneas"),
            option("Bioimpedância"),
            option("Outro"),
        ],
        value="DEXA",
        width=230,
    )
    data_avaliacao = date_field("Data da avaliação", value=date.today(), width=210)
    observacoes = ft.TextField(
        label="Observações",
        multiline=True,
        min_lines=2,
        border_radius=12,
    )
    resultado = ft.Text(
        "Selecione um usuário no cabeçalho ou crie um novo abaixo.",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    def carregar_neat(atualizar_ui: bool = True) -> None:
        try:
            niveis = listar_niveis_neat()
            neat.options = [
                option(str(item["id"]), item["nivel"]) for item in niveis
            ]
            if niveis and neat.value is None:
                neat.value = str(niveis[0]["id"])
            if atualizar_ui:
                page.update()
        except Exception as exc:
            show_message(page, f"Não foi possível carregar NEAT: {exc}", error=True)

    def carregar_dados_usuario_selecionado(atualizar_ui: bool = True) -> None:
        try:
            if state.usuario_id is None:
                return

            dados_usuario = buscar_usuario(state.usuario_id)
            if dados_usuario is None:
                return
            nome.value = dados_usuario.get("nome") or ""
            sexo.value = dados_usuario.get("sexo") or "M"
            nascimento.value = formatar_data(dados_usuario.get("data_nascimento"))
            if dados_usuario.get("altura_cm") is not None:
                altura.value = str(dados_usuario["altura_cm"])
            if dados_usuario.get("neat_id") is not None:
                neat.value = str(dados_usuario["neat_id"])

            avaliacao_usuario = buscar_ultima_avaliacao(state.usuario_id)
            if avaliacao_usuario is not None:
                state.peso_kg = float(avaliacao_usuario["peso_kg"])
                peso.value = str(avaliacao_usuario["peso_kg"])
                percentual_gordura.value = (
                    str(avaliacao_usuario["percentual_gordura"])
                    if avaliacao_usuario.get("percentual_gordura") is not None
                    else ""
                )
                massa_magra.value = (
                    str(avaliacao_usuario["massa_magra_kg"])
                    if avaliacao_usuario.get("massa_magra_kg") is not None
                    else ""
                )
                metodo_db = avaliacao_usuario.get("metodo_composicao")
                metodo.value = (
                    metodo_db
                    if metodo_db in ("DEXA", "Dobras Cutâneas", "Bioimpedância", "Outro")
                    else "DEXA"
                )
                data_avaliacao.value = formatar_data(
                    avaliacao_usuario.get("data_avaliacao")
                )
                observacoes.value = avaliacao_usuario.get("observacoes") or ""
                resultado.value = (
                    f"Última avaliação: {float(avaliacao_usuario['peso_kg']):.2f} kg | "
                    f"TMB: {float(avaliacao_usuario.get('tmb_calculada') or 0):.2f} kcal "
                    f"({avaliacao_usuario.get('formula_utilizada') or '-'})"
                )
            else:
                peso.value = ""
                percentual_gordura.value = ""
                massa_magra.value = ""
                metodo.value = "DEXA"
                data_avaliacao.value = formatar_data(date.today())
                observacoes.value = ""
                resultado.value = (
                    f"Usuário {dados_usuario.get('nome') or ''} selecionado. "
                    "Preencha e salve a primeira avaliação."
                )

            if atualizar_ui:
                page.update()
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def criar(_: ft.ControlEvent) -> None:
        try:
            nome_limpo = (nome.value or "").strip()
            if not nome_limpo:
                raise ValueError("Informe o nome do usuário.")

            usuario_id = criar_usuario(
                nome=nome_limpo,
                sexo=sexo.value,
                data_nascimento=parse_date(nascimento.value, "Data de nascimento"),
                altura_cm=safe_float(altura.value, "Altura"),
                neat_id=safe_int(neat.value, "NEAT"),
            )
            state.selecionar_usuario(usuario_id, nome_limpo)

            nome.value = ""
            nascimento.value = ""
            peso.value = ""
            percentual_gordura.value = ""
            massa_magra.value = ""
            observacoes.value = ""
            resultado.value = (
                f"Usuário {nome_limpo} criado e selecionado no cabeçalho. "
                "Preencha os dados da avaliação física."
            )
            page.update()
            show_message(page, "Usuário criado.")
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def calcular_salvar(_: ft.ControlEvent) -> None:
        try:
            if state.usuario_id is None:
                raise ValueError("Selecione ou crie um usuário.")
            dados_usuario = buscar_usuario(state.usuario_id)
            if dados_usuario is None:
                raise ValueError("Usuário não encontrado.")

            peso_val = safe_float(peso.value, "Peso")

            altura_texto = (altura.value or "").strip()
            if altura_texto:
                altura_val = safe_float(altura_texto, "Altura")
            elif dados_usuario.get("altura_cm") is not None:
                altura_val = float(dados_usuario["altura_cm"])
            else:
                raise ValueError("Altura não informada.")

            bf_texto = (percentual_gordura.value or "").strip()
            mlg_texto = (massa_magra.value or "").strip()
            bf = safe_float(bf_texto, "% de gordura") if bf_texto else None
            mlg = safe_float(mlg_texto, "Massa livre de gordura") if mlg_texto else None

            data_nasc = dados_usuario["data_nascimento"]
            if isinstance(data_nasc, str):
                data_nasc = date.fromisoformat(data_nasc)
            idade = calcular_idade(data_nasc)

            comp = calcular_composicao_corporal(peso_val, bf)
            mlg_calculada = mlg if mlg is not None else comp["massa_magra_kg"]
            tmb, formula = calcular_tmb(
                peso_val,
                altura_val,
                idade,
                dados_usuario["sexo"],
                percentual_gordura=bf,
                massa_magra_kg=mlg,
                metodo_composicao=metodo.value,
            )
            tabela = listar_referencia_idade_metabolica(dados_usuario["sexo"])
            idade_metabolica = calcular_idade_metabolica(tmb, tabela, idade)
            state.peso_kg = peso_val

            salvar_avaliacao(
                usuario_id=state.usuario_id,
                peso_kg=peso_val,
                percentual_gordura=bf,
                massa_magra_kg=mlg_calculada,
                massa_gorda_kg=comp["massa_gorda_kg"],
                tmb_calculada=tmb,
                formula_utilizada=formula,
                idade_metabolica=idade_metabolica,
                data_avaliacao=parse_date(data_avaliacao.value, "Data da avaliação"),
                observacoes=observacoes.value or "",
                metodo_composicao=metodo.value,
            )
            resultado.value = (
                f"TMB: {tmb:.2f} kcal ({formula}) | "
                f"Idade metabólica: {idade_metabolica if idade_metabolica is not None else '-'} anos"
            )
            page.update()
            show_message(page, "Avaliação salva.")
        except Exception as exc:
            show_message(page, str(exc), error=True)

    carregar_neat(atualizar_ui=False)
    carregar_dados_usuario_selecionado(atualizar_ui=False)

    return scroll_page(
        [
            page_header(
                "Avaliação Física",
                "Selecione o usuário no cabeçalho ou cadastre um novo abaixo.",
            ),
            card(
                "Novo usuário",
                ft.Column(
                    [
                        ft.Row([nome, sexo], spacing=10, wrap=True),
                        ft.Row([nascimento, altura, neat], wrap=True, spacing=10),
                        ft.Row(
                            [primary_button("Criar usuário", criar, ft.Icons.PERSON_ADD_ALT_1)],
                            wrap=True,
                        ),
                    ],
                    spacing=12,
                ),
            ),
            card(
                "Avaliação física",
                ft.Column(
                    [
                        ft.Row(
                            [peso, percentual_gordura, massa_magra, metodo, data_avaliacao],
                            wrap=True,
                            spacing=10,
                            run_spacing=10,
                        ),
                        observacoes,
                        ft.Row(
                            [
                                primary_button(
                                    "Calcular e salvar",
                                    calcular_salvar,
                                    ft.Icons.SAVE_OUTLINED,
                                )
                            ],
                            wrap=True,
                        ),
                        resultado,
                    ],
                    spacing=12,
                ),
            ),
        ],
    )
