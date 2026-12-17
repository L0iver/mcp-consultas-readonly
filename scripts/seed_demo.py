from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from consultas.seed import criar_banco_demo  # noqa: E402


def main() -> None:
    destino = RAIZ / "data" / "demo.sqlite"
    caminho = criar_banco_demo(destino)
    print(f"Banco de demonstração criado em: {caminho}")


if __name__ == "__main__":
    main()
