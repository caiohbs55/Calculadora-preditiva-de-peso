from datetime import date

import flet as ft

from core.servico import obter_painel_usuario
from ui.common import (
    AppState,
    card,
    formatar_data,
    page_header,
    primary_button,
    require_usuario,
    scroll_page,
    show_message,
    styled_table,
    table_wrap,
)


def _fmt(valor, casas: int = 2, sufixo: str = "") -> str:
    if valor is None:
        return "-"
    try:
        return f"{float(valor):.{casas}f}{sufixo}"
    except (TypeError, ValueError):
        return str(valor)


def build_dashboard(page: ft.Page, state: AppState) -> ft.Control:
    status = ft.Text(
        "",
        size=14,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    metricas = ft.Row(wrap=True, spacing=12, run_spacing=12)
    resumo_treinos = ft.Text("-", size=13, color=ft.Colors.ON_SURFACE_VARIANT)
    resumo_meta = ft.Text("-", size=13, color=ft.Colors.ON_SURFACE_VARIANT)
    componentes = styled_table(["Componente", "Kcal", "%"], [])
    alertas = ft.Column([], spacing=8)
    pontos_fortes = ft.Column([], spacing=6)
    progresso_dieta = ft.ProgressBar(
        value=0,
        color=ft.Colors.PRIMARY,
        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGH,
        height=10,
        border_radius=6,
    )
    aderencia_texto = ft.Text("-", size=13, color=ft.Colors.ON_SURFACE_VARIANT)

    def _cartao(titulo: str, valor: str, destaque: bool = False) -> ft.Container:
        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        titulo,
                        size=12,
                        weight=ft.FontWeight.W_600,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    ft.Text(
                        valor,
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.PRIMARY if destaque else ft.Colors.ON_SURFACE,
                    ),
                ],
                spacing=6,
                tight=True,
            ),
            padding=16,
            width=220,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=14,
        )

    secao_dados = ft.Column(
        [
            status,
            metricas,
            card(
                "Progresso da dieta vs meta",
                ft.Column([progresso_dieta, aderencia_texto], spacing=10),
            ),
            card("Distribuição do GET", table_wrap(componentes)),
            card("Treinos registrados na semana", resumo_treinos),
            card("Meta de peso", resumo_meta),
            card("Pontos fracos", alertas),
            card("Pontos fortes", pontos_fortes),
        ],
        spacing=18,
    )

    # Enquanto não há dados, exibe apenas uma linha discreta (sem caixa/cartão).
    corpo = ft.Column([], spacing=18)

    def _mostrar_vazio() -> None:
        corpo.controls = [
            ft.Text(
                "Nenhum dado para exibir ainda. Selecione um usuário no cabeçalho "
                "para carregar o painel.",
                size=14,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        ]

    def atualizar(atualizar_ui: bool = True) -> None:
        try:
            usuario_id = require_usuario(state)
            painel = obter_painel_usuario(usuario_id, data_ref=date.today())

            dist = painel["distribuicao"]
            balanco = painel["balanco"]
            plano = painel.get("plano_meta")
            meta = painel.get("meta_ativa")
            treinos = painel["treinos"]

            status.value = (
                f"Usuário: {painel['usuario']['nome']} | "
                f"GET: {dist['get_total']:.2f} kcal "
                f"(faixa {dist['get_estimado_min']:.0f}–{dist['get_estimado_max']:.0f}) | "
                f"Saldo: {balanco['saldo_kcal']:.2f} kcal ({balanco['status']})"
            )

            meta_calorica = (
                plano.get("consumo_alvo_diario")
                if isinstance(plano, dict)
                else None
            )
            aderencia_txt = "-"
            progresso_dieta.value = 0
            if meta_calorica is not None and float(meta_calorica) > 0:
                pct = (float(painel["consumo_dieta_diario"]) / float(meta_calorica)) * 100.0
                aderencia_txt = f"{pct:.1f}%"
                progresso_dieta.value = max(0.0, min(pct / 100.0, 1.5))
            aderencia_texto.value = f"Aderência à meta: {aderencia_txt}"

            metricas.controls = [
                _cartao(
                    "TMB",
                    f"{painel['tmb']:.2f} kcal ({painel['formula_tmb']})",
                ),
                _cartao(
                    "NEAT",
                    f"{painel['neat_fator']:.2f}× TMB ({painel['neat_origem']})",
                ),
                _cartao("Consumo hoje", f"{painel['consumo_dieta_diario']:.2f} kcal"),
                _cartao(
                    "Meta diária",
                    f"{_fmt(meta_calorica)} kcal" if meta_calorica is not None else "Sem meta",
                ),
                _cartao("Aderência à meta", aderencia_txt, destaque=True),
                _cartao("Peso atual", f"{painel['peso_kg']:.2f} kg"),
            ]

            resumo_treinos.value = (
                f"Treinos registrados na semana — Musculação: "
                f"{treinos['sessoes_musculacao_semana']} sessão(ões), "
                f"{treinos['gasto_musculacao_semana']:.2f} kcal "
                f"({treinos['gasto_musculacao_dia']:.2f} kcal/dia) | "
                f"Cardio: {treinos['sessoes_cardio_semana']} sessão(ões), "
                f"{treinos['gasto_cardio_semana']:.2f} kcal "
                f"({treinos['gasto_cardio_dia']:.2f} kcal/dia) | "
                f"Total médio: {treinos['gasto_treino_dia']:.2f} kcal/dia."
            )

            if isinstance(plano, dict) and not plano.get("erro_recalculo"):
                texto_meta = (
                    f"Meta ativa: {float(meta['peso_alvo_kg']):.2f} kg até "
                    f"{formatar_data(meta['data_alvo'])} | "
                    f"Ritmo: {plano.get('ritmo_semanal_kg', 0):.2f} kg/semana | "
                    f"Semáforo: {plano.get('status_saude', '-')} | "
                    f"Consumo alvo: {plano.get('consumo_alvo_diario', '-')} kcal/dia"
                )
                if plano.get("mensagem_previsao"):
                    texto_meta += f" | {plano['mensagem_previsao']}"
                if plano.get("data_alvo_segura"):
                    texto_meta += (
                        f" | Data segura sugerida: "
                        f"{formatar_data(plano['data_alvo_segura'])}"
                    )
                resumo_meta.value = texto_meta
            elif isinstance(plano, dict) and plano.get("erro_recalculo"):
                resumo_meta.value = f"Meta ativa com erro de recálculo: {plano['erro_recalculo']}"
            elif meta is not None:
                resumo_meta.value = (
                    f"Meta ativa: {float(meta['peso_alvo_kg']):.2f} kg até "
                    f"{formatar_data(meta['data_alvo'])}"
                )
            else:
                resumo_meta.value = "Nenhuma meta ativa cadastrada."

            componentes.rows = [
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(item["nome"])),
                        ft.DataCell(ft.Text(f"{item['kcal']:.2f}")),
                        ft.DataCell(ft.Text(f"{item['percentual']:.2f}%")),
                    ]
                )
                for item in dist["componentes"]
            ]

            diagnostico = painel["diagnostico"]
            alertas.controls = [
                ft.Container(
                    content=ft.Text(
                        f"[{item['severidade'].upper()}] {item['categoria']}: "
                        f"{item['mensagem']} — {item['recomendacao']}",
                        size=13,
                    ),
                    padding=12,
                    bgcolor=ft.Colors.ERROR_CONTAINER,
                    border_radius=10,
                )
                for item in diagnostico["pontos_fracos"]
            ] or [
                ft.Text(
                    "Nenhum ponto fraco identificado.",
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            ]

            pontos_fortes.controls = [
                ft.Text(f"• {item}", size=13) for item in diagnostico["pontos_fortes"]
            ] or [
                ft.Text(
                    "Sem pontos fortes registrados para os dados atuais.",
                    size=13,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            ]

            corpo.controls = [secao_dados]
            if atualizar_ui:
                page.update()
        except Exception as exc:
            corpo.controls = [
                ft.Text(
                    str(exc),
                    size=14,
                    color=ft.Colors.ERROR,
                )
            ]
            if atualizar_ui:
                show_message(page, str(exc), error=True)
                page.update()

    _mostrar_vazio()
    if state.usuario_id is not None:
        atualizar(atualizar_ui=False)

    cabecalho = ft.Row(
        [
            page_header(
                "Dashboard",
                "Visão geral do gasto energético, treinos, dieta e meta ativa.",
            ),
            primary_button(
                "Atualizar dashboard",
                lambda _: atualizar(),
                ft.Icons.REFRESH,
            ),
        ],
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=16,
    )

    return scroll_page([cabecalho, corpo])
