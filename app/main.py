from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings


def create_app() -> FastAPI:
    """Cria a aplicação FastAPI e registra middlewares e rotas dos módulos."""
    app = FastAPI(
        title="PPlanejados API", docs_url=None if settings.env == "production" else "/docs"
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/health", tags=["infra"])
    def health() -> dict[str, str]:
        """Informa se a API está no ar."""
        return {"status": "ok"}

    return app


app = create_app()
