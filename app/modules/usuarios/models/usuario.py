import enum

from sqlalchemy import Enum, String, false
from sqlalchemy.orm import Mapped, mapped_column

from app.core.banco import Base
from app.shared.entidade import Entidade


class Perfil(enum.StrEnum):
    """Perfis de acesso do sistema interno."""

    GERENTE = "gerente"
    MARCENEIRO = "marceneiro"
    VENDAS = "vendas"


class Usuario(Entidade, Base):
    """Pessoa da empresa que entra no sistema."""

    __tablename__ = "usuario"

    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(255))
    perfil: Mapped[Perfil] = mapped_column(
        Enum(Perfil, native_enum=False, length=20, values_callable=lambda e: [p.value for p in e])
    )
    deve_trocar_senha: Mapped[bool] = mapped_column(default=False, server_default=false())
    versao_token: Mapped[int] = mapped_column(default=0, server_default="0")
    telefone: Mapped[str | None] = mapped_column(String(11))
    foto: Mapped[str | None] = mapped_column(String(80))

    @property
    def tem_foto(self) -> bool:
        """Diz se o usuário tem foto de perfil (o arquivo só sai por rota autenticada)."""
        return bool(self.foto)
