import os
from contextlib import contextmanager
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Carrega as variáveis do arquivo .env
load_dotenv()


def get_connection():
    """Abre e retorna uma nova conexão com o PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "calorias_db"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
    )


@contextmanager
def get_cursor(commit: bool = False):
    """
    Gerenciador de contexto para executar queries com segurança.
    - commit=False: ideal para SELECT.
    - commit=True: ideal para INSERT, UPDATE e DELETE.
    """
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        yield cursor
        if commit:
            conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def executar_consulta(query: str, params: tuple = None) -> list[dict]:
    """Executa um SELECT e retorna uma lista de dicionários."""
    with get_cursor(commit=False) as cur:
        cur.execute(query, params)
        return [dict(row) for row in cur.fetchall()]


def executar_comando(query: str, params: tuple = None, retornar_id: bool = False):
    """
    Executa INSERT, UPDATE ou DELETE.
    Se retornar_id=True, use 'RETURNING id' no final da query SQL.
    """
    with get_cursor(commit=True) as cur:
        cur.execute(query, params)
        if retornar_id:
            resultado = cur.fetchone()
            return resultado["id"] if resultado else None
        return cur.rowcount


def testar_conexao() -> bool:
    """Testa a conexão e verifica se as tabelas de referência foram carregadas."""
    try:
        resultado = executar_consulta("SELECT COUNT(*) AS total FROM ref_cardio_met;")
        total_cardios = resultado[0]["total"]
        print(f"Conexão bem-sucedida! Modalidades de cardio cadastradas: {total_cardios}")
        return True
    except Exception as e:
        print(f"Erro ao conectar no banco de dados: {e}")
        return False


if __name__ == "__main__":
    testar_conexao()