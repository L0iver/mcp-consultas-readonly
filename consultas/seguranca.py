from __future__ import annotations

import logging
import re
import sqlite3
from typing import Any

TABELAS_PERMITIDAS = frozenset({"empresas", "titulos", "alertas"})
FUNCOES_BLOQUEADAS = frozenset(
    {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"}
)

_PALAVRAS_BLOQUEADAS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|"
    r"vacuum|reindex|analyze|trigger|savepoint|release|begin|commit|rollback|"
    r"grant|revoke)\b",
    re.IGNORECASE,
)
_TABELAS_SISTEMA = re.compile(
    r"\bsqlite_[a-z_]*\b|\bpragma_[a-z_]*\b", re.IGNORECASE
)
_INICIO_PERMITIDO = re.compile(r"^(select|with)\b", re.IGNORECASE)

logger = logging.getLogger("mcp.auditoria")


class ConsultaBloqueada(ValueError):
    """Consulta rejeitada pela política de segurança."""


def validar_select(sql: str) -> str:
    """Valida a consulta antes de chegar ao SQLite (defesa em profundidade)."""
    if not isinstance(sql, str) or not sql.strip():
        raise ConsultaBloqueada("SQL vazio")
    if len(sql) > 4000:
        raise ConsultaBloqueada("SQL muito longo (máximo 4000 caracteres)")

    limpo = sql.strip()
    if limpo.endswith(";"):
        limpo = limpo[:-1].rstrip()
    if ";" in limpo:
        raise ConsultaBloqueada("Apenas uma instrução por consulta é permitida")
    if "--" in limpo or "/*" in limpo:
        raise ConsultaBloqueada("Comentários SQL não são permitidos")
    if _TABELAS_SISTEMA.search(limpo):
        raise ConsultaBloqueada("Tabelas/PRAGMAs internos do SQLite não são acessíveis")
    if _PALAVRAS_BLOQUEADAS.search(limpo):
        raise ConsultaBloqueada("Comandos de escrita/administração não são permitidos")
    if not _INICIO_PERMITIDO.match(limpo):
        raise ConsultaBloqueada("A consulta deve começar com SELECT ou WITH")
    return limpo


def _autorizador(action, arg1, arg2, dbname, source):
    """Autorizador do SQLite: segunda camada, aplicada pelo próprio engine."""
    if action == sqlite3.SQLITE_READ:
        tabela = (arg1 or "").lower()
        return sqlite3.SQLITE_OK if tabela in TABELAS_PERMITIDAS else sqlite3.SQLITE_DENY
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        funcao = (arg2 or "").lower()
        return sqlite3.SQLITE_DENY if funcao in FUNCOES_BLOQUEADAS else sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def executar_consulta_segura(
    conn: sqlite3.Connection,
    sql: str,
    parametros: list[Any] | tuple[Any, ...] | dict[str, Any] | None = None,
    limite: int = 100,
) -> dict[str, Any]:
    """
    Executa um SELECT validado em conexão somente leitura.

    Camadas de proteção:
    1. validação textual (`validar_select`): só SELECT/WITH, sem escrita, sem comentários,
       sem múltiplas instruções e sem tabelas internas;
    2. authorizer do SQLite: só permite leitura das tabelas da whitelist;
    3. conexão aberta com `mode=ro` + `PRAGMA query_only = ON`;
    4. limite de linhas aplicado no fetch.
    """
    if not isinstance(limite, int) or limite < 1 or limite > 500:
        raise ValueError("limite deve ser um inteiro entre 1 e 500")

    if parametros is None:
        params: tuple[Any, ...] | dict[str, Any] = ()
    elif isinstance(parametros, dict):
        params = parametros
    elif isinstance(parametros, (list, tuple)):
        params = tuple(parametros)
    else:
        raise ConsultaBloqueada("Parâmetros devem ser uma lista, tupla ou dicionário")

    limpo = validar_select(sql)
    conn.set_authorizer(_autorizador)
    try:
        cursor = conn.execute(limpo, params)
        colunas = [descricao[0] for descricao in (cursor.description or [])]
        linhas = cursor.fetchmany(limite + 1)
    except sqlite3.DatabaseError as exc:
        logger.warning("Consulta bloqueada ou inválida: %s | SQL=%s", exc, limpo[:200])
        raise ConsultaBloqueada(f"Consulta bloqueada ou inválida: {exc}") from exc
    finally:
        conn.set_authorizer(None)

    truncado = len(linhas) > limite
    linhas = linhas[:limite]
    return {
        "colunas": colunas,
        "linhas": [dict(linha) for linha in linhas],
        "quantidade": len(linhas),
        "limite": limite,
        "truncado": truncado,
    }
