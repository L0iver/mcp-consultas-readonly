import pytest

from consultas.seguranca import (
    ConsultaBloqueada,
    executar_consulta_segura,
    validar_select,
)


def test_validar_select_aceita_consultas_validas():
    assert validar_select("SELECT * FROM empresas;") == "SELECT * FROM empresas"
    assert validar_select("  select id from titulos  ") == "select id from titulos"
    assert validar_select(
        "WITH a AS (SELECT id FROM empresas) SELECT * FROM a"
    ).lower().startswith("with")


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "   ",
        "DELETE FROM empresas",
        "UPDATE empresas SET status = 'X'",
        "DROP TABLE empresas",
        "INSERT INTO empresas (id) VALUES (9)",
        "SELECT * FROM sqlite_master",
        "SELECT * FROM pragma_table_info('empresas')",
        "PRAGMA table_info(empresas)",
        "SELECT * FROM empresas; DROP TABLE empresas",
        "SELECT * FROM empresas -- comentario",
        "SELECT * FROM /* comentario */ empresas",
        "ATTACH DATABASE 'x.db' AS x",
    ],
)
def test_validar_select_bloqueia(sql):
    with pytest.raises(ConsultaBloqueada):
        validar_select(sql)


def test_consulta_valida_retorna_colunas_e_linhas(conn):
    resultado = executar_consulta_segura(
        conn, "SELECT id, razao_social FROM empresas ORDER BY id"
    )
    assert resultado["colunas"] == ["id", "razao_social"]
    assert resultado["quantidade"] == 4
    assert resultado["truncado"] is False
    assert resultado["linhas"][0]["razao_social"] == "Empresa Alfa Ltda"


def test_limite_e_truncado(conn):
    resultado = executar_consulta_segura(
        conn, "SELECT id FROM empresas ORDER BY id", limite=2
    )
    assert resultado["quantidade"] == 2
    assert resultado["truncado"] is True
    assert [r["id"] for r in resultado["linhas"]] == [1, 2]


def test_parametros_evitam_injecao(conn):
    resultado = executar_consulta_segura(
        conn,
        "SELECT razao_social FROM empresas WHERE id = ?",
        parametros=[1],
    )
    assert resultado["linhas"] == [{"razao_social": "Empresa Alfa Ltda"}]

    # string de injeção como parâmetro é tratada como valor, não como SQL
    injecao = executar_consulta_segura(
        conn,
        "SELECT razao_social FROM empresas WHERE id = ?",
        parametros=["1 OR 1=1"],
    )
    assert injecao["linhas"] == []


def test_authorizer_bloqueia_tabela_fora_da_whitelist(conn):
    with pytest.raises(ConsultaBloqueada):
        executar_consulta_segura(conn, "SELECT * FROM config_interna")


def test_authorizer_bloqueia_funcao_de_leitura_de_arquivo(conn):
    with pytest.raises(ConsultaBloqueada):
        executar_consulta_segura(conn, "SELECT readfile('qualquer.txt')")


def test_funcoes_permitidas_e_cte_funcionam(conn):
    resultado = executar_consulta_segura(
        conn,
        "WITH nomes AS (SELECT lower(razao_social) AS nome FROM empresas) "
        "SELECT nome FROM nomes ORDER BY nome LIMIT 1",
    )
    assert resultado["linhas"][0]["nome"] == "comércio beta me"


def test_conexao_e_somente_leitura(db_path):
    import sqlite3

    from consultas.db import conectar_readonly

    conexao = conectar_readonly(db_path)
    try:
        with pytest.raises(sqlite3.OperationalError):
            conexao.execute("INSERT INTO config_interna VALUES ('x', 'y')")
    finally:
        conexao.close()


def test_limite_invalido(conn):
    with pytest.raises(ValueError):
        executar_consulta_segura(conn, "SELECT * FROM empresas", limite=0)
    with pytest.raises(ValueError):
        executar_consulta_segura(conn, "SELECT * FROM empresas", limite=9999)
