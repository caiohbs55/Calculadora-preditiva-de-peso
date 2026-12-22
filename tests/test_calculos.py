import unittest

from core.calculos import (
    calcular_balanco_calorico,
    calcular_calorias_macros,
    calcular_gasto_cardio,
    calcular_gasto_sessao_musculacao_met,
    calcular_tmb,
)


class TestCalculos(unittest.TestCase):
    def test_tmb_katch_mc_aradle(self) -> None:
        tmb, formula = calcular_tmb(80, 178, 30, "M", percentual_gordura=20)
        self.assertEqual(formula, "Katch-McArdle")
        self.assertAlmostEqual(tmb, 1752.4, places=2)

    def test_tmb_mifflin_st_jeor(self) -> None:
        tmb, formula = calcular_tmb(80, 175, 30, "M")
        self.assertEqual(formula, "Mifflin-St Jeor")
        self.assertAlmostEqual(tmb, 1748.75, places=2)

    def test_tmb_mlg_direta(self) -> None:
        tmb, formula = calcular_tmb(80, 178, 30, "M", massa_magra_kg=64)
        self.assertEqual(formula, "Katch-McArdle")
        self.assertAlmostEqual(tmb, 1752.4, places=2)

    def test_musculacao_multiarticular(self) -> None:
        gasto = calcular_gasto_sessao_musculacao_met(
            80, 60, 3.5, 6.5, intensidade=8
        )
        self.assertAlmostEqual(gasto["calorias_gastas"], 466.67, places=2)

    def test_cardio(self) -> None:
        gasto = calcular_gasto_cardio(
            80, 30, 4.0, 10.0, intensidade=7
        )
        self.assertAlmostEqual(gasto["calorias_gastas"], 336.0, places=2)

    def test_macros(self) -> None:
        resultado = calcular_calorias_macros(40, 60, 15)
        self.assertAlmostEqual(resultado["calorias_estimadas"], 535.0, places=2)

    def test_balanco_sem_margem(self) -> None:
        self.assertEqual(calcular_balanco_calorico(2190, 2200)["status"], "Déficit")
        self.assertEqual(calcular_balanco_calorico(2210, 2200)["status"], "Superávit")

    def test_intensidade_decimal_rejeitada(self) -> None:
        with self.assertRaises(ValueError):
            calcular_gasto_cardio(80, 30, 4.0, 10.0, intensidade=7.5)


if __name__ == "__main__":
    unittest.main()
