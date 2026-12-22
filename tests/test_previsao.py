from datetime import date
import unittest

from core.previsao import (
    planejar_meta_com_semaforo,
    simular_impacto_treino,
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


if __name__ == "__main__":
    unittest.main()
