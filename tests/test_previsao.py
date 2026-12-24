from datetime import date
import unittest

from core.previsao import (
    planejar_meta_com_semaforo,
    simular_impacto_treino,
    simular_trajetoria_peso,
)


class TestPrevisao(unittest.TestCase):
    def test_meta_saudavel(self) -> None:
        plano = planejar_meta_com_semaforo(
            peso_inicial_kg=80,
            peso_alvo_kg=76,
            data_alvo=date(2027, 2, 16),
            get_diario=2500,
            data_inicio=date(2026, 12, 22),
            tmb=1750,
            sexo="M",
        )
        self.assertEqual(plano["status_saude"], "Saudavel")
        self.assertAlmostEqual(plano["consumo_alvo_diario"], 1950.0, places=2)

    def test_meta_risco_com_data_segura(self) -> None:
        plano = planejar_meta_com_semaforo(
            peso_inicial_kg=80,
            peso_alvo_kg=70,
            data_alvo=date(2027, 1, 21),
            get_diario=2400,
            data_inicio=date(2026, 12, 22),
            tmb=1750,
            sexo="M",
        )
        self.assertEqual(plano["status_saude"], "Risco")
        self.assertIsNotNone(plano["data_alvo_segura"])

    def test_simulador_mais_um_dia(self) -> None:
        simulacao = simular_impacto_treino(
            tmb=1800,
            neat_fator=0.20,
            peso_atual_kg=85,
            peso_alvo_kg=77,
            data_alvo=date(2027, 4, 21),
            consumo_diario_atual=2500,
            gasto_musculacao_dia_atual=250,
            gasto_cardio_dia_atual=150,
            dias_treino_extra=1,
            intensidade=8,
            kcal_sessao_extra_cardio=420,
            kcal_sessao_extra_cardio_max=620,
            data_inicio=date(2026, 12, 22),
        )
        self.assertGreater(simulacao["delta_get_diario"], 0)
        self.assertGreater(simulacao["impacto_dieta"]["diferenca_kcal_dia"], 0)

    def test_curva_decaimento_exponencial_ate_equilibrio(self) -> None:
        sim = simular_trajetoria_peso(
            peso_inicial_kg=85,
            consumo_diario=2200,
            altura_cm=180,
            idade=30,
            sexo="M",
            neat_fator=0.20,
            data_inicio=date(2026, 1, 1),
            dias=3650,
            registrar_curva=True,
        )
        curva = sim["curva"]
        self.assertEqual(len(curva), 3650)
        self.assertLess(curva[-1]["peso_kg"], curva[0]["peso_kg"])
        # A perda desacelera conforme TMB/NEAT caem com o peso.
        perda_inicio = curva[0]["peso_kg"] - curva[30]["peso_kg"]
        perda_fim = curva[-31]["peso_kg"] - curva[-1]["peso_kg"]
        self.assertGreater(perda_inicio, perda_fim)
        # Próximo do equilíbrio energético no final da simulação.
        self.assertAlmostEqual(curva[-1]["saldo_kcal"], 0.0, delta=5.0)

    def test_consumo_alvo_dinamico_considera_reducao_do_basal(self) -> None:
        plano_dinamico = planejar_meta_com_semaforo(
            peso_inicial_kg=85,
            peso_alvo_kg=77,
            data_alvo=date(2027, 4, 21),
            get_diario=2643.17,
            data_inicio=date(2026, 12, 22),
            tmb=1752.4,
            sexo="M",
            altura_cm=180,
            idade=30,
            neat_fator=0.20,
            massa_magra_inicial_kg=64,
            usar_katch_mcardle=True,
            gasto_treino_dep_peso_dia=300,
        )
        plano_estatico = planejar_meta_com_semaforo(
            peso_inicial_kg=85,
            peso_alvo_kg=77,
            data_alvo=date(2027, 4, 21),
            get_diario=2643.17,
            data_inicio=date(2026, 12, 22),
            tmb=1752.4,
            sexo="M",
        )
        self.assertAlmostEqual(plano_estatico["consumo_alvo_diario"], 2129.84, places=2)
        self.assertAlmostEqual(plano_dinamico["consumo_alvo_diario"], 1818.47, places=2)
        self.assertLess(
            plano_dinamico["consumo_alvo_diario"],
            plano_estatico["consumo_alvo_diario"],
        )

    def test_adaptacao_metabolica_gera_equilibrio_realista(self) -> None:
        sim = simular_trajetoria_peso(
            peso_inicial_kg=93,
            consumo_diario=1800,
            altura_cm=183,
            idade=21,
            sexo="M",
            neat_fator=0.14,
            gasto_treino_dep_peso_dia=281.65,
            data_inicio=date(2026, 12, 24),
            dias=3650,
            registrar_curva=False,
        )
        # O platô surge do equilíbrio energético com adaptação metabólica,
        # sem o antigo piso artificial de 20 kg.
        self.assertGreater(sim["peso_final_kg"], 70.0)
        self.assertLess(sim["peso_final_kg"], 80.0)


if __name__ == "__main__":
    unittest.main()
