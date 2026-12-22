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
    listar_usuarios,
    salvar_avaliacao,
)
from ui.common import (
    AppState,
    card,
    number_field,
    option,
    parse_date,
    safe_float,
    safe_int,
    show_message,
)


def build_avaliacao(page: ft.Page, state: AppState) -> ft.Control:
    usuario = ft.Dropdown(label="Usuário", options=[], expand=True)
    nome = ft.TextField(label="Nome", expand=True)
    sexo = ft.Dropdown(
        label="Sexo",
        options=[option("M", "Masculino"), option("F", "Feminino")],
        value="M",
        width=180,
    )
    nascimento = ft.TextField(label="Data de nascimento (AAAA-MM-DD)", width=240)
    altura = number_field("Altura", suffix="cm")
    altura.width = 160
    neat = ft.Dropdown(label="Nível de NEAT", options=[], width=260)

    peso = number_field("Peso atual", suffix="kg")
    peso.width = 160
    percentual_gordura = number_field("% de gordura", suffix="%")
    percentual_gordura.width = 160
    massa_magra = number_field("Massa livre de gordura", suffix="kg")
    massa_magra.width = 200
    data_avaliacao = ft.TextField(
        label="Data da avaliação (AAAA-MM-DD)",
        value=date.today().isoformat(),
        width=240,
    )
    observacoes = ft.TextField(label="Observações", multiline=True, min_lines=2)
    resultado = ft.Text("Preencha os dados e clique em Calcular e salvar.")

    def carregar_usuarios(atualizar_ui: bool = True) -> None:
        try:
            usuarios = listar_usuarios()
            usuario.options = [
                option(str(item["id"]), item["nome"]) for item in usuarios
            ]
            if state.usuario_id is not None:
                usuario.value = str(state.usuario_id)
            if atualizar_ui:
                page.update()
        except Exception as exc:
            show_message(page, f"Não foi possível carregar usuários: {exc}", error=True)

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

    def usuario_selecionado(_: ft.ControlEvent) -> None:
        try:
            if not usuario.value:
                return
            user_id = int(usuario.value)
            nome_usuario = next(
                (item.text for item in usuario.options if item.key == usuario.value),
                usuario.value,
            )
            state.selecionar_usuario(user_id, nome_usuario)

            dados_usuario = buscar_usuario(user_id)
            if dados_usuario and dados_usuario.get("altura_cm") is not None:
                altura.value = str(dados_usuario["altura_cm"])

            avaliacao_usuario = buscar_ultima_avaliacao(user_id)
            if avaliacao_usuario is not None:
                state.peso_kg = float(avaliacao_usuario["peso_kg"])
                peso.value = str(avaliacao_usuario["peso_kg"])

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

            carregar_usuarios(atualizar_ui=True)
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
            )
            resultado.value = (
                f"TMB: {tmb:.2f} kcal ({formula}) | "
                f"Idade metabólica: {idade_metabolica if idade_metabolica is not None else '-'} anos"
            )
            page.update()
            show_message(page, "Avaliação salva.")
        except Exception as exc:
            show_message(page, str(exc), error=True)

    usuario.on_change = usuario_selecionado
    carregar_usuarios(atualizar_ui=False)
    carregar_neat(atualizar_ui=False)

    return ft.Column(
        [
            ft.Text("Avaliação Física", size=28, weight=ft.FontWeight.BOLD),
            card(
                "Usuário",
                ft.Column(
                    [
                        ft.Row([usuario]),
                        ft.Row([nome, sexo], spacing=10),
                        ft.Row([nascimento, altura, neat], wrap=True, spacing=10),
                        ft.Button("Criar usuário", on_click=criar),
                    ],
                    spacing=10,
                ),
            ),
            card(
                "Nova avaliação",
                ft.Column(
                    [
                        ft.Row(
                            [peso, percentual_gordura, massa_magra, data_avaliacao],
                            wrap=True,
                            spacing=10,
                        ),
                        observacoes,
                        ft.Button(
                            "Calcular e salvar",
                            on_click=calcular_salvar,
                        ),
                        resultado,
                    ],
                    spacing=10,
                ),
            ),
        ],
        spacing=16,
        scroll=ft.ScrollMode.ADAPTIVE,
    )