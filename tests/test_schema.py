from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestSchema(unittest.TestCase):
    def test_neat_aditivo_e_mets_cardio(self) -> None:
        schema = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("multiplicador >= 0.20 AND multiplicador <= 0.50", schema)
        self.assertIn("('Caminhada', 2.50, 5.50", schema)
        self.assertIn("('Corrida', 6.00, 12.50", schema)

    def test_catalogo_exercicios(self) -> None:
        schema = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE IF NOT EXISTS ref_exercicios_musculacao", schema)
        self.assertIn("'Supino Reto'", schema)


if __name__ == "__main__":
    unittest.main()
