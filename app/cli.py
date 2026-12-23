"""Comandos de manutenção (python -m app.cli): criar-gerente."""

import argparse
import getpass
import os
import sys

from pydantic import ValidationError

import app.modules.registro_modelos  # noqa: F401
from app.core.banco import SessionLocal
from app.modules.equipe.dtos.equipe_dtos import AcessoEntrada, FuncionarioCriar
from app.modules.equipe.models import Funcao
from app.modules.equipe.services import funcionario_service
from app.modules.usuarios.models import Perfil


def criar_gerente(email: str, nome: str) -> int:
    """Cria o primeiro gerente lendo a senha do terminal ou de PPLANEJADOS_GERENTE_SENHA."""
    senha = os.environ.get("PPLANEJADOS_GERENTE_SENHA") or getpass.getpass(
        "Senha (mín. 10 caracteres): "
    )
    try:
        acesso = AcessoEntrada(email=email, perfil=Perfil.GERENTE, senha_inicial=senha)
        dados = FuncionarioCriar(nome=nome, funcao=Funcao.GERENTE, acesso=acesso)
    except ValidationError as erro:
        print(f"Dados inválidos: {erro.errors()[0]['msg']}", file=sys.stderr)
        return 1
    with SessionLocal() as sessao:
        try:
            funcionario_service.criar(sessao, dados, None, None)
        except funcionario_service.EmailEmUso:
            print("Já existe usuário com este e-mail.", file=sys.stderr)
            return 1
    print(f"Gerente {email} criado.")
    return 0


def main() -> int:
    """Lê os argumentos e executa o comando pedido."""
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    comandos = parser.add_subparsers(dest="comando", required=True)
    gerente = comandos.add_parser("criar-gerente", help="cria o primeiro usuário gerente")
    gerente.add_argument("--email", required=True)
    gerente.add_argument("--nome", required=True)
    args = parser.parse_args()
    return criar_gerente(args.email, args.nome)


if __name__ == "__main__":
    sys.exit(main())
