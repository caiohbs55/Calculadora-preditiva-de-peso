from __future__ import annotations

import base64
from datetime import date

import flet as ft

from core.servico import (
    calcular_metricas_usuario,
    calcular_treinos_registrados,
    simular_cenario_usuario,
)
from database.queries import (
    buscar_meta_ativa,
    listar_categorias_musculacao,
    listar_modalidades_cardio,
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
    safe_int,
    scroll_page,
    secondary_button,
    show_message,
    styled_table,
    table_wrap,
)


def _paleta_grafico(tema_escuro: bool) -> dict[str, str]:
    if tema_escuro:
        return {
            "texto": "#E2F3EC",
            "fraco": "#9AB5AA",
            "grade": "#243B32",
            "linha": "#34D399",
            "area": "#34D399",
            "meta": "#FBBF24",
        }
    return {
        "texto": "#1B2E27",
        "fraco": "#5C756B",
        "grade": "#E2EEE8",
        "linha": "#059669",
        "area": "#059669",
        "meta": "#D97706",
    }


def _gerar_svg_curva_base64(
    curva: list[dict],
    peso_alvo_kg: float | None = None,
    tema_escuro: bool = False,
) -> str:
    """Gera um gráfico SVG simples da curva de peso e retorna em base64 para o Flet."""
    largura, altura = 960, 280
    margem_esq, margem_dir, margem_topo, margem_base = 64, 24, 28, 42
    paleta = _paleta_grafico(tema_escuro)
    if not curva:
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}" '
            f'width="{largura}" height="{altura}" preserveAspectRatio="xMidYMid meet">'
            f'<text x="{largura / 2}" y="{altura / 2}" text-anchor="middle" '
            f'font-family="Segoe UI, Arial" font-size="16" fill="{paleta["fraco"]}">'
            f'Execute uma simulação para visualizar a projeção do peso.'
            f'</text></svg>'
        )
        return base64.b64encode(svg.encode("utf-8")).decode("ascii")

    # Amostra pontos para manter o SVG leve.
    passo = max(1, len(curva) // 120)
    pontos = curva[::passo]
    if pontos[-1] is not curva[-1]:
        pontos.append(curva[-1])

    pesos = [float(item["peso_kg"]) for item in pontos]
    valores_referencia = list(pesos)
    if peso_alvo_kg is not None:
        valores_referencia.append(float(peso_alvo_kg))
    p_min = min(valores_referencia)
    p_max = max(valores_referencia)
    if abs(p_max - p_min) < 0.01:
        p_min -= 0.5
        p_max += 0.5
    margem = (p_max - p_min) * 0.08
    p_min -= margem
    p_max += margem

    area_l = largura - margem_esq - margem_dir
    area_a = altura - margem_topo - margem_base

    def x(idx: int) -> float:
        if len(pontos) == 1:
            return margem_esq + area_l / 2.0
        return margem_esq + (area_l * idx / (len(pontos) - 1))

    def y(peso: float) -> float:
        return margem_topo + area_a * (1.0 - (peso - p_min) / (p_max - p_min))

    coords = " ".join(
        f"{x(i):.2f},{y(float(item['peso_kg'])):.2f}"
        for i, item in enumerate(pontos)
    )

    extras_svg = []
    # Grade horizontal e rótulos de peso
    for fracao in (0.0, 0.25, 0.5, 0.75, 1.0):
        peso_linha = p_max - fracao * (p_max - p_min)
        yl = margem_topo + area_a * fracao
        extras_svg.append(
            f'<line x1="{margem_esq}" y1="{yl:.1f}" x2="{largura - margem_dir}" '
            f'y2="{yl:.1f}" stroke="{paleta["grade"]}" stroke-width="1"/>'
            f'<text x="{margem_esq - 8}" y="{yl + 4:.1f}" text-anchor="end" '
            f'font-family="Segoe UI, Arial" font-size="11" fill="{paleta["fraco"]}">'
            f'{peso_linha:.1f}</text>'
        )

    # Linha da meta
    if peso_alvo_kg is not None:
        y_alvo = y(float(peso_alvo_kg))
        extras_svg.append(
            f'<line x1="{margem_esq}" y1="{y_alvo:.1f}" x2="{largura - margem_dir}" '
            f'y2="{y_alvo:.1f}" stroke="{paleta["meta"]}" stroke-dasharray="6,4" stroke-width="1.5"/>'
            f'<text x="{largura - margem_dir}" y="{max(margem_topo + 12, y_alvo - 6):.1f}" '
            f'text-anchor="end" font-family="Segoe UI, Arial" font-size="11" '
            f'fill="{paleta["meta"]}">Meta {float(peso_alvo_kg):.1f} kg</text>'
        )

    base_y = margem_topo + area_a
    coords_area = (
        f"{x(0):.2f},{base_y:.2f} {coords} "
        f"{x(len(pontos) - 1):.2f},{base_y:.2f}"
    )

    data_ini = formatar_data(pontos[0].get("data"))
    data_fim = formatar_data(pontos[-1].get("data"))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}" '
        f'width="{largura}" height="{altura}" preserveAspectRatio="xMidYMid meet">'
        f'{"".join(extras_svg)}'
        f'<polygon points="{coords_area}" fill="{paleta["area"]}" opacity="0.12"/>'
        f'<polyline points="{coords}" fill="none" stroke="{paleta["linha"]}" stroke-width="2.5" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
        f'<text x="{margem_esq}" y="{altura - 14}" font-family="Segoe UI, Arial" font-size="11" '
        f'fill="{paleta["fraco"]}">{data_ini}</text>'
        f'<text x="{largura - margem_dir}" y="{altura - 14}" text-anchor="end" '
        f'font-family="Segoe UI, Arial" font-size="11" fill="{paleta["fraco"]}">{data_fim}</text>'
        f'<text x="{margem_esq}" y="17" font-family="Segoe UI, Arial" font-size="12" '
        f'fill="{paleta["texto"]}">Evolução projetada do peso (kg)</text>'
        f'</svg>'
    )
    return base64.b64encode(svg.encode("utf-8")).decode("ascii")


def build_simulador(page: ft.Page, state: AppState) -> ft.Control:
    resumo_atual = ft.Text(
        "Selecione um usuário no cabeçalho para preencher os dados automaticamente.",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    snapshot: dict[str, str] = {}
    botao_atualizar = secondary_button(
        "Atualizar dados",
        lambda _: carregar_dados(),
        ft.Icons.REFRESH,
    )
    botao_atualizar.visible = False

    def _campos_atuais() -> dict[str, str]:
        return {
            "peso_alvo": (peso_alvo.value or "").strip(),
            "data_alvo": (data_alvo.value or "").strip(),
            "consumo": (consumo_atual.value or "").strip(),
            "ajuste": (ajuste.value or "").strip(),
        }

    def verificar_alteracoes(_: ft.ControlEvent | None = None) -> None:
        if not snapshot:
            return
        mudou = _campos_atuais() != snapshot
        if botao_atualizar.visible != mudou:
            botao_atualizar.visible = mudou
            page.update()

    peso_alvo = number_field("Peso alvo", suffix="kg", width=160)
    peso_alvo.on_change = verificar_alteracoes
    data_alvo = date_field("Data alvo", width=200, on_change=verificar_alteracoes)
    consumo_atual = number_field("Consumo diário base", suffix="kcal", width=220)
    consumo_atual.on_change = verificar_alteracoes
    ajuste = number_field("Variação na dieta (+/-)", value="0", suffix="kcal", width=220)
    ajuste.on_change = verificar_alteracoes

    base_treinos = ft.Column([], spacing=6)
    repetir_treino = ft.Dropdown(label="Treino registrado para repetir", options=[], width=420)
    base_por_id: dict[str, dict] = {}

    musc_extras: list[dict] = []
    cardio_extras: list[dict] = []

    categoria = ft.Dropdown(label="Grupo muscular", options=[], width=230)
    duracao_musc = number_field("Duração", value="60", suffix="min", width=150)
    intensidade_musc = ft.Slider(
        min=1, max=10, divisions=9, value=7, label="{value}", width=460
    )
    dias_musc = ft.Dropdown(
        label="Dias/semana (extra)",
        options=[option(str(i)) for i in range(1, 8)],
        value="1",
        width=170,
    )
    lista_musc = ft.Column([], spacing=6)

    modalidade = ft.Dropdown(label="Modalidade", options=[], width=230)
    duracao_cardio = number_field("Duração", value="30", suffix="min", width=150)
    intensidade_cardio = ft.Slider(
        min=1, max=10, divisions=9, value=7, label="{value}", width=460
    )
    dias_cardio = ft.Dropdown(
        label="Dias/semana (extra)",
        options=[option(str(i)) for i in range(1, 8)],
        value="3",
        width=170,
    )
    lista_cardio = ft.Column([], spacing=6)

    resultado = ft.Text(
        "Preencha os dados e execute a simulação.",
        size=13,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )

    def _tema_escuro() -> bool:
        return page.theme_mode == ft.ThemeMode.DARK

    grafico = ft.Image(
        src=_gerar_svg_curva_base64([], tema_escuro=_tema_escuro()),
        width=700,
        height=240,
        fit=ft.BoxFit.CONTAIN,
    )
    tabela_dist = styled_table(["Componente", "Kcal/dia", "% do GET"], [])
    card_dist = card("Distribuição do GET simulado", table_wrap(tabela_dist))
    card_dist.visible = False

    categorias: dict[int, dict] = {}
    modalidades: dict[int, dict] = {}

    def carregar_referencias() -> None:
        try:
            for item in listar_categorias_musculacao():
                item_id = int(item["id"])
                categorias[item_id] = item
            for item in listar_modalidades_cardio():
                item_id = int(item["id"])
                modalidades[item_id] = item
            categoria.options = [
                option(str(item["id"]), item["categoria"])
                for item in categorias.values()
            ]
            modalidade.options = [
                option(str(item["id"]), item["modalidade"])
                for item in modalidades.values()
            ]
            if categorias:
                categoria.value = str(next(iter(categorias)))
            if modalidades:
                modalidade.value = str(next(iter(modalidades)))
        except Exception as exc:
            show_message(page, f"Não foi possível carregar referências: {exc}", error=True)

    def _renderizar_extras() -> None:
        linhas_musc = []
        for idx, item in enumerate(musc_extras):
            linhas_musc.append(
                ft.Row(
                    [
                        ft.Text(
                            f"{idx + 1}. {item['categoria']} — {item['duracao_min']} min — "
                            f"I={item['intensidade']} — {item['dias_por_semana']} dia(s)/semana",
                            size=13,
                            expand=True,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_color=ft.Colors.ERROR,
                            tooltip="Remover musculação extra",
                            on_click=lambda _, i=idx: remover_musc_extra(i),
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        lista_musc.controls = linhas_musc or [
            ft.Text(
                "Nenhuma musculação extra adicionada.",
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        ]

        linhas_cardio = []
        for idx, item in enumerate(cardio_extras):
            linhas_cardio.append(
                ft.Row(
                    [
                        ft.Text(
                            f"{idx + 1}. {item['modalidade']} — {item['duracao_min']} min — "
                            f"I={item['intensidade']} — {item['dias_por_semana']} dia(s)/semana",
                            size=13,
                            expand=True,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_color=ft.Colors.ERROR,
                            tooltip="Remover cardio extra",
                            on_click=lambda _, i=idx: remover_cardio_extra(i),
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                )
            )
        lista_cardio.controls = linhas_cardio or [
            ft.Text(
                "Nenhum cardio extra adicionado.",
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        ]
        page.update()

    def remover_musc_extra(indice: int) -> None:
        if 0 <= indice < len(musc_extras):
            musc_extras.pop(indice)
            _renderizar_extras()

    def remover_cardio_extra(indice: int) -> None:
        if 0 <= indice < len(cardio_extras):
            cardio_extras.pop(indice)
            _renderizar_extras()

    def adicionar_musc_extra(item: dict) -> None:
        musc_extras.append(item)
        _renderizar_extras()
        show_message(page, f"Musculação extra adicionada: {item['categoria']}.")

    def adicionar_cardio_extra(item: dict) -> None:
        cardio_extras.append(item)
        _renderizar_extras()
        show_message(page, f"Cardio extra adicionado: {item['modalidade']}.")

    def carregar_dados(
        avisar: bool = True,
        silencioso: bool = False,
        atualizar_ui: bool = True,
    ) -> None:
        try:
            usuario_id = require_usuario(state)
            metricas = calcular_metricas_usuario(usuario_id, data_ref=date.today())
            treinos = calcular_treinos_registrados(usuario_id)

            resumo_atual.value = (
                f"Peso atual: {metricas['peso_kg']:.2f} kg | "
                f"TMB: {metricas['tmb']:.2f} kcal ({metricas['formula_tmb']}) | "
                f"NEAT: {metricas['neat_fator']:.2f} ({metricas['neat_origem']}) | "
                f"GET base: {metricas['get_diario']:.2f} kcal/dia | "
                f"Consumo de hoje: {metricas['consumo_dieta_diario']:.2f} kcal"
            )
            consumo_atual.value = str(metricas["consumo_dieta_diario"])
            ajuste.value = "0"

            meta = buscar_meta_ativa(usuario_id)
            if meta is not None:
                peso_alvo.value = str(meta["peso_alvo_kg"])
                data_alvo.value = formatar_data(meta["data_alvo"])
            else:
                peso_alvo.value = ""
                data_alvo.value = ""

            linhas_base = [
                ft.Text(
                    f"Musculação: {treinos['sessoes_musculacao_semana']} sessão(ões), "
                    f"{treinos['gasto_musculacao_semana']:.2f} kcal/semana "
                    f"({treinos['gasto_musculacao_dia']:.2f} kcal/dia).",
                    size=13,
                ),
                ft.Text(
                    f"Cardio: {treinos['sessoes_cardio_semana']} sessão(ões), "
                    f"{treinos['gasto_cardio_semana']:.2f} kcal/semana "
                    f"({treinos['gasto_cardio_dia']:.2f} kcal/dia).",
                    size=13,
                ),
                ft.Text(
                    f"Total de treinos registrados: {treinos['gasto_treino_semana']:.2f} kcal/semana "
                    f"({treinos['gasto_treino_dia']:.2f} kcal/dia).",
                    size=13,
                    weight=ft.FontWeight.W_600,
                ),
            ]
            for item in treinos["detalhes_musculacao"]:
                linhas_base.append(
                    ft.Text(
                        f"• {item['dia_semana']} — {item['categoria']} — "
                        f"{item['duracao_min']} min — I={item['intensidade']} — "
                        f"{item['calorias_calculadas']:.2f} kcal",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                )
            for item in treinos["detalhes_cardio"]:
                linhas_base.append(
                    ft.Text(
                        f"• {item['dia_semana']} — {item['modalidade']} — "
                        f"{item.get('duracao_min') or '-'} min — I={item.get('intensidade') or '-'} — "
                        f"{item['calorias_calculadas']:.2f} kcal",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                )
            base_treinos.controls = linhas_base

            base_por_id.clear()
            opcoes_repeticao = []
            for item in treinos["detalhes_musculacao"]:
                chave = str(item["id"])
                base_por_id[chave] = item
                opcoes_repeticao.append(
                    option(
                        chave,
                        f"{item['dia_semana']} — {item['categoria']} "
                        f"({item['duracao_min']} min, I={item['intensidade']})",
                    )
                )
            repetir_treino.options = opcoes_repeticao
            repetir_treino.value = opcoes_repeticao[0].key if opcoes_repeticao else None

            snapshot.clear()
            snapshot.update(_campos_atuais())
            botao_atualizar.visible = False
            card_dist.visible = False
            resultado.value = (
                "Dados do usuário carregados automaticamente. "
                "Ajuste o que quiser e execute a simulação."
            )
            grafico.src = _gerar_svg_curva_base64(
                [], peso_alvo_kg=None, tema_escuro=_tema_escuro()
            )

            if atualizar_ui:
                page.update()
            if avisar:
                show_message(page, "Dados do usuário atualizados.")
        except Exception as exc:
            if silencioso:
                resumo_atual.value = str(exc)
                if atualizar_ui:
                    page.update()
            else:
                show_message(page, str(exc), error=True)

    def adicionar_musculacao() -> None:
        try:
            if not categoria.value:
                raise ValueError("Selecione o grupo muscular.")
            duracao = safe_int(duracao_musc.value, "Duração")
            if duracao <= 0:
                raise ValueError("A duração deve ser maior que zero.")
            intensidade = safe_int(intensidade_musc.value, "Intensidade")
            dias = safe_int(dias_musc.value, "Dias por semana")
            if not (1 <= dias <= 7):
                raise ValueError("Dias por semana deve ser entre 1 e 7.")
            ref = categorias[int(categoria.value)]
            adicionar_musc_extra(
                {
                    "musculacao_id": int(categoria.value),
                    "categoria": ref["categoria"],
                    "duracao_min": duracao,
                    "intensidade": intensidade,
                    "dias_por_semana": dias,
                }
            )
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def repetir_treino_registrado() -> None:
        try:
            if not repetir_treino.value or repetir_treino.value not in base_por_id:
                raise ValueError("Selecione um treino registrado para repetir.")
            base = base_por_id[repetir_treino.value]
            adicionar_musc_extra(
                {
                    "musculacao_id": int(base["musculacao_id"]),
                    "categoria": base["categoria"],
                    "duracao_min": int(base["duracao_min"]),
                    "intensidade": int(base["intensidade"]),
                    "dias_por_semana": 1,
                }
            )
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def adicionar_cardio() -> None:
        try:
            if not modalidade.value:
                raise ValueError("Selecione a modalidade.")
            duracao = safe_int(duracao_cardio.value, "Duração")
            if duracao <= 0:
                raise ValueError("A duração deve ser maior que zero.")
            intensidade = safe_int(intensidade_cardio.value, "Intensidade")
            dias = safe_int(dias_cardio.value, "Dias por semana")
            if not (1 <= dias <= 7):
                raise ValueError("Dias por semana deve ser entre 1 e 7.")
            ref = modalidades[int(modalidade.value)]
            adicionar_cardio_extra(
                {
                    "cardio_met_id": int(modalidade.value),
                    "modalidade": ref["modalidade"],
                    "duracao_min": duracao,
                    "intensidade": intensidade,
                    "dias_por_semana": dias,
                }
            )
        except Exception as exc:
            show_message(page, str(exc), error=True)

    def executar() -> None:
        try:
            usuario_id = require_usuario(state)
            peso_alvo_txt = (peso_alvo.value or "").strip()
            data_alvo_txt = (data_alvo.value or "").strip()
            if bool(peso_alvo_txt) != bool(data_alvo_txt):
                raise ValueError(
                    "Informe peso alvo e data alvo juntos, ou deixe ambos vazios "
                    "para usar a meta ativa."
                )
            peso_alvo_val = (
                safe_float(peso_alvo_txt, "Peso alvo") if peso_alvo_txt else None
            )
            data_alvo_val = (
                parse_date(data_alvo_txt, "Data alvo") if data_alvo_txt else None
            )
            consumo_txt = (consumo_atual.value or "").strip()
            consumo_val = (
                safe_float(consumo_txt, "Consumo diário") if consumo_txt else None
            )
            ajuste_val = safe_float(ajuste.value or 0, "Variação na dieta")

            simulacao = simular_cenario_usuario(
                usuario_id=usuario_id,
                peso_alvo_kg=peso_alvo_val,
                data_alvo=data_alvo_val,
                consumo_diario_atual=consumo_val,
                ajuste_calorico_diario=ajuste_val,
                musc_extras=musc_extras,
                cardio_extras=cardio_extras,
            )
            prazo = simulacao["impacto_prazo"]
            dieta = simulacao["impacto_dieta"]
            dist_sim = simulacao["distribuicao_simulada"]

            linhas = [
                f"GET atual: {simulacao['get_atual']:.2f} kcal/dia → "
                f"GET simulado: {simulacao['get_simulado']:.2f} kcal/dia "
                f"(Δ {simulacao['delta_get_diario']:+.2f} kcal/dia | "
                f"{simulacao['delta_get_semanal']:+.2f} kcal/semana)",
                f"Treino registrado base: {simulacao['gasto_treino_base_semana']:.2f} kcal/semana | "
                f"Treino simulado: {simulacao['gasto_treino_simulado_semana']:.2f} kcal/semana | "
                f"Extras: {simulacao['gasto_extra_treino_semana']:.2f} kcal/semana",
                f"Peso atual: {simulacao['peso_atual_kg']:.2f} kg | "
                f"Peso alvo: {simulacao['peso_alvo_kg']:.2f} kg | "
                f"Data alvo: {formatar_data(simulacao['data_alvo'])}",
                f"Impacto no prazo: {prazo.get('dias_antes')} dia(s) antes → "
                f"{prazo.get('dias_depois')} dia(s) depois "
                f"(economia de {prazo.get('dias_economizados')} dia(s)); "
                f"peso projetado na data: "
                f"{prazo.get('peso_projetado_antes')} kg → "
                f"{prazo.get('peso_projetado_depois')} kg",
                f"Impacto na dieta: consumo alvo {dieta['consumo_alvo_antes']:.2f} → "
                f"{dieta['consumo_alvo_depois']:.2f} kcal/dia "
                f"(diferença {dieta['diferenca_kcal_dia']:+.2f} kcal/dia); "
                f"consumo base {dieta['consumo_atual_base']:.2f} kcal/dia; "
                f"ajuste simulado {dieta['ajuste_calorico_diario']:+.2f} kcal/dia "
                f"→ consumo final {dieta['consumo_simulado']:.2f} kcal/dia",
                f"Meta: {'atingível' if simulacao['atinge_meta'] else 'NÃO atingível'} | "
                f"{simulacao.get('mensagem_meta') or '-'}",
            ]
            if simulacao.get("alerta_meta"):
                linhas.append(f"ALERTA: {simulacao['alerta_meta']}")
            linhas.append(
                f"Peso de equilíbrio estimado: {simulacao['peso_equilibrio_kg']:.2f} kg"
            )
            resultado.value = "\n".join(linhas)

            itens_dist = list(dist_sim["componentes"])
            tabela_dist.rows = [
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(str(item["nome"]))),
                        ft.DataCell(ft.Text(f"{float(item['kcal']):.2f}")),
                        ft.DataCell(ft.Text(f"{float(item['percentual']):.2f}%")),
                    ]
                )
                for item in itens_dist
            ] + [
                ft.DataRow(
                    cells=[
                        ft.DataCell(
                            ft.Text("GET total", weight=ft.FontWeight.BOLD)
                        ),
                        ft.DataCell(
                            ft.Text(
                                f"{float(dist_sim['get_total']):.2f}",
                                weight=ft.FontWeight.BOLD,
                            )
                        ),
                        ft.DataCell(
                            ft.Text("100.00%", weight=ft.FontWeight.BOLD)
                        ),
                    ]
                )
            ]
            card_dist.visible = True
            grafico.src = _gerar_svg_curva_base64(
                simulacao["curva_peso"],
                peso_alvo_kg=simulacao["peso_alvo_kg"],
                tema_escuro=_tema_escuro(),
            )
            page.update()
            show_message(page, "Simulação concluída.")
        except Exception as exc:
            show_message(page, str(exc), error=True)

    carregar_referencias()
    _renderizar_extras()
    if state.usuario_id is not None:
        carregar_dados(avisar=False, silencioso=True, atualizar_ui=False)

    return scroll_page(
        [
            page_header(
                "Simulador",
                "Simule treinos extras e variações na dieta sem alterar os dados salvos.",
            ),
            ft.Row([botao_atualizar], wrap=True),
            resumo_atual,
            card(
                "Dados da simulação",
                ft.Column(
                    [
                        ft.Row([peso_alvo, data_alvo], wrap=True, spacing=10, run_spacing=10),
                        ft.Row([consumo_atual, ajuste], wrap=True, spacing=10, run_spacing=10),
                        ft.Text(
                            "Use a variação na dieta (+/- kcal/dia) para simular um novo "
                            "consumo mantendo os treinos registrados no banco.",
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    spacing=12,
                ),
            ),
            card(
                "Treinos já registrados no banco (sempre incluídos)",
                ft.Column(
                    [
                        base_treinos,
                        ft.Row([repetir_treino], wrap=True),
                        ft.Row(
                            [
                                secondary_button(
                                    "Adicionar repetição do treino selecionado (+1 dia)",
                                    repetir_treino_registrado,
                                    ft.Icons.ADD,
                                )
                            ],
                            wrap=True,
                        ),
                    ],
                    spacing=12,
                ),
            ),
            card(
                "Adicionar musculação extra (um por um)",
                ft.Column(
                    [
                        ft.Row([categoria, duracao_musc, dias_musc], wrap=True, spacing=10, run_spacing=10),
                        ft.Text(
                            "Intensidade (1 a 10)",
                            size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        intensidade_musc,
                        ft.Row(
                            [
                                primary_button(
                                    "Adicionar musculação extra",
                                    adicionar_musculacao,
                                    ft.Icons.FITNESS_CENTER,
                                )
                            ],
                            wrap=True,
                        ),
                        lista_musc,
                    ],
                    spacing=12,
                ),
            ),
            card(
                "Adicionar cardio extra (um por um)",
                ft.Column(
                    [
                        ft.Row([modalidade, duracao_cardio, dias_cardio], wrap=True, spacing=10, run_spacing=10),
                        ft.Text(
                            "Intensidade (1 a 10)",
                            size=13,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        intensidade_cardio,
                        ft.Row(
                            [
                                primary_button(
                                    "Adicionar cardio extra",
                                    adicionar_cardio,
                                    ft.Icons.DIRECTIONS_RUN,
                                )
                            ],
                            wrap=True,
                        ),
                        lista_cardio,
                    ],
                    spacing=12,
                ),
            ),
            ft.Row(
                [
                    primary_button(
                        "Executar simulação",
                        executar,
                        ft.Icons.PLAY_ARROW_ROUNDED,
                    )
                ],
                wrap=True,
            ),
            card("Resultado da simulação", resultado),
            card_dist,
            card("Gráfico de evolução do peso", grafico),
        ],
    )
