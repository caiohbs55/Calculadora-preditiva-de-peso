from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestSchema(unittest.TestCase):
    def test_neat_aditivo_e_mets_cardio(self) -> None:
        schema = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("multiplicador >= 0.05 AND multiplicador <= 0.50", schema)
        self.assertIn("('Caminhada', 2.50, 5.50", schema)
        self.assertIn("('Corrida', 6.00, 12.50", schema)

    def test_regras_do_banco_por_dia_da_semana(self) -> None:
        schema = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("UNIQUE (usuario_id, dia_semana)", schema)
        self.assertIn("dia_semana VARCHAR(15) NOT NULL CHECK (dia_semana IN", schema)
        self.assertIn("calorias_informadas BOOLEAN NOT NULL DEFAULT FALSE", schema)
        self.assertIn("CHECK (", schema)
        self.assertIn("calorias_informadas = TRUE", schema)
        self.assertIn("'Inferiores / Pernas'", schema)
        self.assertIn("'Caminhada Inclinada'", schema)

    def test_seeds_referencia_idempotentes(self) -> None:
        schema = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
        self.assertIn("ON CONFLICT (nivel) DO UPDATE SET", schema)
        self.assertIn("ON CONFLICT (modalidade) DO UPDATE SET", schema)
        self.assertIn("ON CONFLICT (categoria) DO UPDATE SET", schema)
        self.assertIn("ON CONFLICT (sexo, idade) DO UPDATE SET", schema)


if __name__ == "__main__":
    unittest.main()
