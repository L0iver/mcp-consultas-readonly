import pytest

from consultas import ferramentas
from consultas.seguranca import ConsultaBloqueada


def test_listar_tabelas_permitidas_nao_expoe_config(conn):
    resultado = ferramentas.listar_tabelas_permitidas()
    assert resultado["tabelas"] == ["alertas", "empresas", "titulos"]
    assert "config_interna" not in resultado["tabelas"]


def test_listar_empresas_com_filtros(conn):
    empresas = ferramentas.listar_empresas(conn)
    assert len(empresas) == 4

    puras = ferramentas.listar_empresas(conn, regime="Puro")
    assert {e["razao_social"] for e in puras} == {
        "Empresa Alfa Ltda",
        "Indústria Delta S/A",
    }

    suspensas = ferramentas.listar_empresas(conn, status="suspensa")
    assert [e["razao_social"] for e in suspensas] == ["Serviços Gama EIRELI"]

    assert len(ferramentas.listar_empresas(conn, limite=1)) == 1


def test_resumo_empresa(conn):
    resumo = ferramentas.resumo_empresa(conn, "00.000.000/0001-00")
    assert resumo["encontrada"] is True
    assert resumo["empresa"]["razao_social"] == "Empresa Alfa Ltda"
    assert resumo["titulos_por_status"]["PAGO"]["quantidade"] == 1
    assert resumo["titulos_por_status"]["VENCIDO"]["quantidade"] == 1
    assert resumo["em_aberto"]["quantidade"] == 2
    assert resumo["em_aberto"]["total_centavos"] == 300000
    assert resumo["em_aberto"]["vencido_centavos"] == 150000
    assert resumo["alertas"] == 2


def test_resumo_empresa_inexistente(conn):
    resumo = ferramentas.resumo_empresa(conn, "99.999.999/0001-99")
    assert resumo == {"encontrada": False, "cnpj": "99999999000199"}


def test_resumo_empresa_cnpj_invalido(conn):
    with pytest.raises(ValueError):
        ferramentas.resumo_empresa(conn, "123")


def test_titulos_em_aberto(conn):
    titulos = ferramentas.titulos_em_aberto(conn)
    assert len(titulos) >= 5
    assert all(t["status"] != "PAGO" for t in titulos)

    da_alfa = ferramentas.titulos_em_aberto(conn, cnpj="00000000000100")
    assert {t["numero"] for t in da_alfa} == {"T-0001", "T-0002"}

    vencidos = ferramentas.titulos_em_aberto(conn, vencidos_apenas=True)
    assert "T-0001" in {t["numero"] for t in vencidos}
    assert "T-0002" not in {t["numero"] for t in vencidos}


def test_alertas_por_severidade(conn):
    todos = ferramentas.alertas_por_severidade(conn)
    assert len(todos) == 5
    assert todos[0]["severidade"] == "ALTA"

    altos = ferramentas.alertas_por_severidade(conn, severidade="alta")
    assert len(altos) == 2
    assert all(a["severidade"] == "ALTA" for a in altos)

    with pytest.raises(ValueError):
        ferramentas.alertas_por_severidade(conn, severidade="URGENTE")


def test_consultar_sql_readonly(conn):
    resultado = ferramentas.consultar_sql_readonly(
        conn,
        "SELECT cnpj, razao_social FROM empresas WHERE regime = ? ORDER BY id",
        parametros=["Puro"],
    )
    assert resultado["colunas"] == ["cnpj", "razao_social"]
    assert resultado["quantidade"] == 2


def test_consultar_sql_readonly_bloqueia_config(conn):
    with pytest.raises(ConsultaBloqueada):
        ferramentas.consultar_sql_readonly(conn, "SELECT * FROM config_interna")
