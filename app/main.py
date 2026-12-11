from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.modules.agenda.controllers.agenda_controller import router as agenda
from app.modules.auditoria.controllers.auditoria_controller import router as auditoria
from app.modules.avaliacoes.controllers.avaliacao_controller import router as avaliacoes
from app.modules.avaliacoes.controllers.publico_controller import router as publico_avaliacoes
from app.modules.catalogo.controllers.catalogo_controller import router as catalogo
from app.modules.clientes.controllers.cliente_controller import router as clientes
from app.modules.compras.controllers.compras_controller import router as compras
from app.modules.empresa.controllers.empresa_controller import router as empresa
from app.modules.empresa.controllers.ia_controller import router as configuracao_ia
from app.modules.equipe.controllers.equipe_controller import router as equipe
from app.modules.estoque.controllers.estoque_controller import router as estoque
from app.modules.fornecedores.controllers.fornecedor_controller import router as fornecedores
from app.modules.montador.controllers.ambientes_controller import estilos as estilos_montador
from app.modules.montador.controllers.ambientes_controller import router as ambientes_salvos
from app.modules.montador.controllers.biblioteca_controller import router as moveis_salvos
from app.modules.montador.controllers.cadastros_controller import router as cadastros_montador
from app.modules.montador.controllers.caderno_ia_controller import router as caderno_ia
from app.modules.montador.controllers.geracao_ia_controller import router as geracao_ia
from app.modules.montador.controllers.modelos_controller import router as modelos_montador
from app.modules.montagens.controllers.montagem_controller import router as montagens
from app.modules.negociacoes.controllers.negociacao_controller import router as negociacoes
from app.modules.orcamentos.controllers.movel_controller import router as moveis
from app.modules.orcamentos.controllers.orcamento_controller import router as orcamentos
from app.modules.orcamentos.controllers.proposta_controller import router as propostas
from app.modules.painel.controllers.painel_controller import router as painel
from app.modules.portfolio.controllers.portfolio_controller import router as portfolio
from app.modules.portfolio.controllers.publico_controller import router as publico_portfolio
from app.modules.producao.controllers.producao_controller import router as producao
from app.modules.relatorios.controllers.relatorio_controller import router as relatorios
from app.modules.usuarios.controllers.auth_controller import router as auth
from app.modules.usuarios.controllers.perfil_controller import router as perfil
from app.modules.usuarios.controllers.usuario_controller import router as usuarios
from app.modules.vendas.controllers.forma_controller import router as formas
from app.modules.vendas.controllers.venda_controller import router as vendas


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
        expose_headers=["Retry-After", "X-Tentativas-Restantes"],
    )

    @app.get("/health", tags=["infra"])
    def health() -> dict[str, str]:
        """Informa se a API está no ar."""
        return {"status": "ok"}

    rotas = (auth, perfil, usuarios, equipe, auditoria, clientes, negociacoes)
    rotas += (orcamentos, moveis, propostas, formas, vendas)
    rotas += (empresa, catalogo, fornecedores, estoque, compras, producao, moveis_salvos)
    rotas += (cadastros_montador, montagens, avaliacoes, portfolio, painel, agenda, relatorios)
    rotas += (estilos_montador, geracao_ia, ambientes_salvos, configuracao_ia, modelos_montador)
    rotas += (caderno_ia, publico_portfolio, publico_avaliacoes)
    for router in rotas:
        app.include_router(router)
    return app


app = create_app()
