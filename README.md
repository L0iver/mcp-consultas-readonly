# MCP Consultas Read-Only — Demo

Servidor **MCP (Model Context Protocol)** que expõe consultas a um banco SQLite em **modo
somente leitura**, com whitelist de tabelas e múltiplas camadas de guardrail. Todos os dados
são fictícios.

> Projeto de portfólio. Não contém código, dados, credenciais ou regras de empregador/cliente.
> A ideia é demonstrar como conectar um assistente/agente de IA a dados internos com escopo
> controlado.

## O que o projeto demonstra

- **Servidor MCP via stdio** usando o SDK oficial (`FastMCP`), pronto para clientes como
  OpenCode, Claude Desktop ou Cursor.
- **Ferramentas de domínio** com parâmetros tipados e docstrings:
  - `listar_tabelas_permitidas`
  - `listar_empresas`
  - `resumo_empresa`
  - `titulos_em_aberto`
  - `alertas_por_severidade`
  - `consultar_sql_readonly`
- **Segurança em camadas**:
  1. validação textual: só `SELECT`/`WITH`, sem escrita, comentários, múltiplas instruções ou
     tabelas internas (`sqlite_*`, `pragma_*`);
  2. `sqlite3.set_authorizer`: o próprio engine só libera leitura das tabelas da whitelist;
  3. conexão aberta com `mode=ro` e `PRAGMA query_only=ON`;
  4. limite de linhas e parâmetros sempre *bound* (sem concatenação de SQL).
- **Base de demonstração** com 4 empresas fictícias, 8 títulos e 5 alertas.
- **Testes automatizados** de queries de negócio e tentativas de ataque (`DROP`, `PRAGMA`,
  `sqlite_master`, `config_interna`, `load_extension`, `readfile`, SQL com múltiplas instruções).

## Arquitetura

```mermaid
flowchart LR
    IA[Cliente MCP<br/>OpenCode / Cursor / Claude] <-->|stdio JSON-RPC| SRV[server.py<br/>FastMCP]
    SRV --> FER[consultas/ferramentas.py]
    FER --> SEG[consultas/seguranca.py<br/>validação + authorizer]
    SEG --> DB[(SQLite<br/>mode=ro + query_only)]
```

## Como rodar

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt

python scripts/seed_demo.py
pytest -q
```

Teste rápido das ferramentas sem cliente MCP:

```bash
python -c "from consultas.db import conectar_readonly; from consultas import ferramentas; c=conectar_readonly('data/demo.sqlite'); print(ferramentas.resumo_empresa(c, '00.000.000/0001-00'))"
```

## Configurando como MCP no OpenCode

Exemplo de configuração (ajuste o caminho absoluto do Python se usar venv):

```json
{
  "mcp": {
    "servers": {
      "consultas-readonly-demo": {
        "type": "local",
        "command": ["python", "C:\\caminho\\para\\mcp-consultas-readonly\\server.py"],
        "cwd": "C:\\caminho\\para\\mcp-consultas-readonly"
      }
    }
  }
}
```

Em clientes que usam formato `mcpServers`, use:

```json
{
  "mcpServers": {
    "consultas-readonly-demo": {
      "command": "python",
      "args": ["C:\\caminho\\para\\mcp-consultas-readonly\\server.py"]
    }
  }
}
```

O caminho do banco pode ser alterado pela variável de ambiente `DEMO_DB_PATH` (padrão:
`data/demo.sqlite`).

## Exemplos de uso das ferramentas

- `resumo_empresa(cnpj="00.000.000/0001-00")` → dados da empresa, totais por status,
  em aberto/vencido e quantidade de alertas.
- `titulos_em_aberto(vencidos_apenas=true, limite=10)` → títulos não pagos vencidos.
- `consultar_sql_readonly(sql="SELECT status, COUNT(*) AS qtd FROM titulos GROUP BY status")`
  → consulta livre validada.
- Tentativas como `SELECT * FROM config_interna` ou `DROP TABLE empresas` são rejeitadas com
  `ConsultaBloqueada`.

## Estrutura

```text
server.py                 # servidor MCP (FastMCP) e tools
consultas/
  db.py                   # conexão SQLite somente leitura
  seguranca.py            # validação textual, authorizer e execução limitada
  ferramentas.py          # consultas de negócio parametrizadas
  seed.py                 # banco fictício (inclui tabela fora da whitelist)
scripts/seed_demo.py      # cria data/demo.sqlite
tests/                    # testes de segurança e ferramentas
```

## Limites desta demo

- Os dados são inventados e os CNPJs são inválidos de propósito.
- O servidor usa transporte stdio; não há camada HTTP nem autenticação de usuário.
- A whitelist de tabelas é fixa em `consultas/seguranca.py`; em uso real seria configurável
  por ambiente/perfil.

## Licença

MIT.
