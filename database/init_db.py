"""Inicializa/atualiza o banco PostgreSQL com o schema e os dados de referência.

Uso:
    python database/init_db.py

O script é idempotente: pode ser executado várias vezes sem duplicar dados
(usa CREATE TABLE IF NOT EXISTS, ON CONFLICT DO UPDATE e migrações pontuais).
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ_PROJETO = Path(__file__).resolve().parents[1]
if str(RAIZ_PROJETO) not in sys.path:
    sys.path.insert(0, str(RAIZ_PROJETO))

from database.connection import get_connection


def aplicar_schema() -> None:
    schema_path = Path(__file__).with_name("schema.sql")
    sql = schema_path.read_text(encoding="utf-8")

    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql)
        print("Schema aplicado e dados de referência atualizados com sucesso.")
    finally:
        conn.close()


if __name__ == "__main__":
    aplicar_schema()
