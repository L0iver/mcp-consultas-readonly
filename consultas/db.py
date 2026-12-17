from __future__ import annotations

import sqlite3
from pathlib import Path


def conectar_readonly(db_path: str | Path) -> sqlite3.Connection:
    """Abre o SQLite em modo somente leitura, sem criar arquivo se não existir."""
    caminho = Path(db_path).resolve()
    if not caminho.exists():
        raise FileNotFoundError(f"Banco não encontrado: {caminho}")
    uri = f"{caminho.as_uri()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn
