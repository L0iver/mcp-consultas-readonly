import pytest

from consultas.db import conectar_readonly
from consultas.seed import criar_banco_demo


@pytest.fixture()
def db_path(tmp_path):
    return criar_banco_demo(tmp_path / "demo.sqlite")


@pytest.fixture()
def conn(db_path):
    conexao = conectar_readonly(db_path)
    try:
        yield conexao
    finally:
        conexao.close()
