# Backend (Python · FastAPI)

Cada módulo de negócio vive em `app/modules/<modulo>/` e segue **MDSC**:

| Pasta | Papel |
|---|---|
| `models/` | Entidades do banco (SQLAlchemy). |
| `dtos/` | Contratos de entrada e saída (Pydantic). Nunca exponha um model direto. |
| `services/` | Regras de negócio. Não conhece HTTP. |
| `controllers/` | Rotas HTTP. Valida o DTO, chama o service, devolve o DTO. |

Regras: toda função tem docstring de uma linha dizendo o que faz (o `ruff` com regras `D` barra no CI).
Testes espelham os módulos em `tests/modules/<modulo>/`.

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
```
