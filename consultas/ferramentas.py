from __future__ import annotations

import sqlite3
from typing import Any

from .seguranca import (
    TABELAS_PERMITIDAS,
    executar_consulta_segura,
)

SEVERIDADES_VALIDAS = frozenset({"ALTA", "MEDIA", "BAIXA", "INFO"})


def _validar_limite(limite: int, maximo: int = 200) -> int:
    if not isinstance(limite, int) or limite < 1 or limite > maximo:
        raise ValueError(f"limite deve ser um inteiro entre 1 e {maximo}")
    return limite


def normalizar_documento(documento: str) -> str:
    digitos = "".join(ch for ch in (documento or "") if ch.isdigit())
    if len(digitos) != 14:
        raise ValueError("Informe um CNPJ com 14 dígitos (dados fictícios na demo)")
    return digitos


def listar_tabelas_permitidas() -> dict[str, Any]:
    return {
        "tabelas": sorted(TABELAS_PERMITIDAS),
        "observacao": (
            "Somente SELECT nessas tabelas é permitido. Tabelas internas e "
            "configurações não são expostas."
        ),
    }


def listar_empresas(
    conn: sqlite3.Connection,
    regime: str | None = None,
    status: str | None = None,
    limite: int = 50,
) -> list[dict[str, Any]]:
    limite = _validar_limite(limite)
    sql = (
        "SELECT id, cnpj, razao_social, regime, status, cidade "
        "FROM empresas WHERE 1 = 1"
    )
    params: list[Any] = []
    if regime:
        sql += " AND regime = ?"
        params.append(regime)
    if status:
        sql += " AND status = ?"
        params.append(status.upper())
    sql += " ORDER BY id LIMIT ?"
    params.append(limite)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def resumo_empresa(conn: sqlite3.Connection, cnpj: str) -> dict[str, Any]:
    documento = normalizar_documento(cnpj)
    empresa = conn.execute(
        "SELECT id, cnpj, razao_social, regime, status, cidade "
        "FROM empresas WHERE cnpj = ?",
        (documento,),
    ).fetchone()
    if empresa is None:
        return {"encontrada": False, "cnpj": documento}

    por_status: dict[str, dict[str, int]] = {}
    for row in conn.execute(
        """
        SELECT status, COUNT(*) AS quantidade,
               COALESCE(SUM(valor_centavos), 0) AS total_centavos
        FROM titulos WHERE empresa_id = ?
        GROUP BY status ORDER BY status
        """,
        (empresa["id"],),
    ).fetchall():
        por_status[row["status"]] = {
            "quantidade": row["quantidade"],
            "total_centavos": row["total_centavos"],
        }

    abertos = conn.execute(
        """
        SELECT COUNT(*) AS quantidade,
               COALESCE(SUM(valor_centavos), 0) AS total_centavos,
               COALESCE(SUM(CASE
                   WHEN status = 'VENCIDO'
                        OR (status = 'EM ABERTO' AND vencimento < date('now'))
                   THEN valor_centavos ELSE 0 END), 0) AS vencido_centavos
        FROM titulos
        WHERE empresa_id = ? AND status != 'PAGO'
        """,
        (empresa["id"],),
    ).fetchone()

    alertas = conn.execute(
        "SELECT COUNT(*) FROM alertas WHERE empresa_id = ?", (empresa["id"],)
    ).fetchone()[0]

    return {
        "encontrada": True,
        "empresa": dict(empresa),
        "titulos_por_status": por_status,
        "em_aberto": {
            "quantidade": abertos["quantidade"],
            "total_centavos": abertos["total_centavos"],
            "vencido_centavos": abertos["vencido_centavos"],
        },
        "alertas": alertas,
    }


def titulos_em_aberto(
    conn: sqlite3.Connection,
    cnpj: str | None = None,
    vencidos_apenas: bool = False,
    limite: int = 20,
) -> list[dict[str, Any]]:
    limite = _validar_limite(limite)
    sql = """
        SELECT t.id, e.cnpj, e.razao_social, t.numero, t.descricao,
               t.vencimento, t.valor_centavos, t.status
        FROM titulos t JOIN empresas e ON e.id = t.empresa_id
        WHERE t.status != 'PAGO'
    """
    params: list[Any] = []
    if cnpj:
        sql += " AND e.cnpj = ?"
        params.append(normalizar_documento(cnpj))
    if vencidos_apenas:
        sql += " AND (t.status = 'VENCIDO' OR (t.status = 'EM ABERTO' AND t.vencimento < date('now')))"
    sql += " ORDER BY t.vencimento, t.id LIMIT ?"
    params.append(limite)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def alertas_por_severidade(
    conn: sqlite3.Connection,
    severidade: str | None = None,
    limite: int = 20,
) -> list[dict[str, Any]]:
    limite = _validar_limite(limite)
    sql = """
        SELECT a.id, e.cnpj, e.razao_social, a.tipo, a.severidade,
               a.mensagem, a.criado_em
        FROM alertas a JOIN empresas e ON e.id = a.empresa_id
        WHERE 1 = 1
    """
    params: list[Any] = []
    if severidade:
        nivel = severidade.upper()
        if nivel not in SEVERIDADES_VALIDAS:
            raise ValueError(
                f"Severidade inválida. Use uma de: {', '.join(sorted(SEVERIDADES_VALIDAS))}"
            )
        sql += " AND a.severidade = ?"
        params.append(nivel)
    sql += " ORDER BY CASE a.severidade WHEN 'ALTA' THEN 1 WHEN 'MEDIA' THEN 2 WHEN 'BAIXA' THEN 3 ELSE 4 END, a.id LIMIT ?"
    params.append(limite)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def consultar_sql_readonly(
    conn: sqlite3.Connection,
    sql: str,
    parametros: list[Any] | None = None,
    limite: int = 50,
) -> dict[str, Any]:
    """Executa um SELECT arbitrário (validado) nas tabelas permitidas."""
    return executar_consulta_segura(conn, sql, parametros=parametros, limite=limite)
