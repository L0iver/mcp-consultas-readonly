from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE empresas (
    id INTEGER PRIMARY KEY,
    cnpj TEXT NOT NULL UNIQUE,
    razao_social TEXT NOT NULL,
    regime TEXT NOT NULL,
    status TEXT NOT NULL,
    cidade TEXT NOT NULL
);

CREATE TABLE titulos (
    id INTEGER PRIMARY KEY,
    empresa_id INTEGER NOT NULL REFERENCES empresas(id),
    numero TEXT NOT NULL,
    descricao TEXT NOT NULL,
    vencimento TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE alertas (
    id INTEGER PRIMARY KEY,
    empresa_id INTEGER NOT NULL REFERENCES empresas(id),
    tipo TEXT NOT NULL,
    severidade TEXT NOT NULL,
    mensagem TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

-- Tabela propositalmente fora da whitelist para testar os guardrails.
CREATE TABLE config_interna (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
"""

EMPRESAS = [
    (1, "00000000000100", "Empresa Alfa Ltda", "Puro", "ATIVA", "Uberlândia"),
    (2, "11111111000111", "Comércio Beta ME", "Híbrido", "ATIVA", "Uberlândia"),
    (3, "22222222000122", "Serviços Gama EIRELI", "A definir", "SUSPENSA", "Uberaba"),
    (4, "33333333000133", "Indústria Delta S/A", "Puro", "ATIVA", "Uberlândia"),
]

TITULOS = [
    (1, 1, "T-0001", "Honorários 11/2026", "2026-12-10", 150000, "VENCIDO"),
    (2, 1, "T-0002", "Honorários 12/2026", "2026-12-25", 150000, "EM ABERTO"),
    (3, 1, "T-0003", "Honorários 10/2026", "2026-11-10", 150000, "PAGO"),
    (4, 2, "T-0004", "Serviço de implantação", "2026-12-05", 320000, "VENCIDO"),
    (5, 2, "T-0005", "Mensalidade 12/2026", "2027-01-05", 98000, "EM ABERTO"),
    (6, 3, "T-0006", "Consultoria avulsa", "2026-12-15", 50000, "EM ABERTO"),
    (7, 4, "T-0007", "Contrato anual", "2026-12-01", 1200000, "VENCIDO"),
    (8, 4, "T-0008", "Contrato anual 2027", "2027-01-15", 1200000, "EM ABERTO"),
]

ALERTAS = [
    (1, 1, "TITULO_VENCIDO", "ALTA", "Título T-0001 vencido em 10/12/2026.", "2026-12-11T09:00:00+00:00"),
    (2, 2, "TITULO_VENCIDO", "ALTA", "Título T-0004 vencido em 05/12/2026.", "2026-12-06T09:00:00+00:00"),
    (3, 4, "CONTRATO_A_VENCER", "MEDIA", "Contrato anual vence em 01/12/2026.", "2026-11-25T09:00:00+00:00"),
    (4, 3, "CADASTRO_INCOMPLETO", "INFO", "Regime tributário a definir.", "2026-12-01T09:00:00+00:00"),
    (5, 1, "DOCUMENTO_PENDENTE", "BAIXA", "Termo de cancelamento pendente de conferência.", "2026-12-12T09:00:00+00:00"),
]


def criar_banco_demo(db_path: str | Path) -> Path:
    """Recria o SQLite de demonstração com dados 100% fictícios."""
    caminho = Path(db_path)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if caminho.exists():
        caminho.unlink()
    conn = sqlite3.connect(str(caminho))
    try:
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO empresas VALUES (?, ?, ?, ?, ?, ?)", EMPRESAS)
        conn.executemany("INSERT INTO titulos VALUES (?, ?, ?, ?, ?, ?, ?)", TITULOS)
        conn.executemany("INSERT INTO alertas VALUES (?, ?, ?, ?, ?, ?)", ALERTAS)
        conn.execute(
            "INSERT INTO config_interna (chave, valor) VALUES (?, ?)",
            ("segredo_ficticio", "nao-deve-ser-exposto"),
        )
        conn.commit()
    finally:
        conn.close()
    return caminho
