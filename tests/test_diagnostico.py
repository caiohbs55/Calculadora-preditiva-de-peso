import unittest

from core.diagnostico import (
    calcular_distribuicao_get,
    diagnosticar_pontos_fracos,
)


class TestDiagnostico(unittest.TestCase):
    def test_distribuicao_get(self) -> None:
        dist = calcular_distribuicao_get(
            tmb=1800,
            neat_fator=0.20,
            gasto_musculacao_dia=250,
            gasto_cardio_dia=90,
        )
        self.assertAlmostEqual(dist["get_total"], 2750.0, places=2)

    def test_distribuicao_get_calibrada_soma_componentes(self) -> None:
        dist = calcular_distribuicao_get(
            tmb=1800,
            neat_fator=0.20,
            gasto_musculacao_dia=250,
            gasto_cardio_dia=90,
            fator_calibracao_get=1.10,
        )
        self.assertAlmostEqual(dist["get_total"], 3025.0, places=2)
        soma = sum(item["kcal"] for item in dist["componentes"])
        self.assertAlmostEqual(soma, dist["get_total"], places=2)
        self.assertAlmostEqual(dist["tmb_pos_calibracao"], 1980.0, places=2)

    def test_baixa_intensidade_musculacao(self) -> None:
        dist = calcular_distribuicao_get(1800, 0.20, 250, 90)
        diagnostico = diagnosticar_pontos_fracos(
            dist,
            intensidade_media_musculacao=4,
        )
        categorias = [item["categoria"] for item in diagnostico["pontos_fracos"]]
        self.assertIn("Musculação", categorias)

    def test_excesso_media_7_dias(self) -> None:
        dist = calcular_distribuicao_get(1800, 0.20, 250, 90)
        diagnostico = diagnosticar_pontos_fracos(
            dist,
            meta_calorica_diaria=2200,
            consumos_diarios=[2500] * 7,
        )
        mensagens = [
            item["mensagem"] for item in diagnostico["pontos_fracos"]
            if item["categoria"] == "Aderência"
        ]
        self.assertTrue(any("Média de 7 dias" in mensagem for mensagem in mensagens))


if __name__ == "__main__":
    unittest.main()
