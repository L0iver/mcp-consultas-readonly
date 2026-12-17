from __future__ import annotations

import os
from contextlib import closing
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from consultas import ferramentas
from consultas.db import conectar_readonly

BASE_DIR = Path(__file__).resolve().parent
DB_PADRAO = BASE_DIR / "data" / "demo.sqlite"

mcp = FastMCP("consultas-readonly-demo")


def _db_path() -> Path:
    return Path(os.getenv("DEMO_DB_PATH", str(DB_PADRAO)))


def _conectar():
    caminho = _db_path()
    if not caminho.exists():
        raise FileNotFoundError(
            "Banco de demonstração não encontrado. Rode: python scripts/seed_demo.py"
        )
    return conectar_readonly(caminho)


@mcp.tool()
def listar_tabelas_permitidas() -> dict[str, Any]:
    """Lista as tabelas que podem ser consultadas e a política de acesso."""
    return ferramentas.listar_tabelas_permitidas()


@mcp.tool()
def listar_empresas(
    regime: str | None = None,
    status: str | None = None,
    limite: int = 50,
) -> list[dict[str, Any]]:
    """Lista empresas fictícias, opcionalmente filtrando por regime e status."""
    with closing(_conectar()) as conn:
        return ferramentas.listar_empresas(
            conn, regime=regime, status=status, limite=limite
        )


@mcp.tool()
def resumo_empresa(cnpj: str) -> dict[str, Any]:
    """Retorna empresa, títulos por status, totais em aberto/vencidos e nº de alertas."""
    with closing(_conectar()) as conn:
        return ferramentas.resumo_empresa(conn, cnpj)


@mcp.tool()
def titulos_em_aberto(
    cnpj: str | None = None,
    vencidos_apenas: bool = False,
    limite: int = 20,
) -> list[dict[str, Any]]:
    """Lista títulos não pagos, filtrando por CNPJ e/ou apenas vencidos."""
    with closing(_conectar()) as conn:
        return ferramentas.titulos_em_aberto(
            conn, cnpj=cnpj, vencidos_apenas=vencidos_apenas, limite=limite
        )


@mcp.tool()
def alertas_por_severidade(
    severidade: str | None = None,
    limite: int = 20,
) -> list[dict[str, Any]]:
    """Lista alertas ordenados por severidade (ALTA, MEDIA, BAIXA, INFO)."""
    with closing(_conectar()) as conn:
        return ferramentas.alertas_por_severidade(
            conn, severidade=severidade, limite=limite
        )


@mcp.tool()
def consultar_sql_readonly(
    sql: str,
    parametros: list[str | int | float] | None = None,
    limite: int = 50,
) -> dict[str, Any]:
    """
    Executa um SELECT validado nas tabelas permitidas.

    Apenas SELECT/WITH, sem escrita, comentários, múltiplas instruções ou tabelas
    internas. O SQLite abre em modo somente leitura e aplica um authorizer por tabela.
    """
    with closing(_conectar()) as conn:
        return ferramentas.consultar_sql_readonly(
            conn, sql, parametros=parametros, limite=limite
        )


if __name__ == "__main__":
    mcp.run()
