import enum
import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.banco import Base
from app.modules.usuarios.models import Perfil, Usuario
from app.shared.entidade import Entidade
from app.shared.enums import enum_texto


class Funcao(enum.StrEnum):
    """O que a pessoa faz na empresa (não é o perfil de acesso ao sistema)."""

    MONTADOR = "montador"
    AJUDANTE = "ajudante"
    MARCENEIRO = "marceneiro"
    VENDEDOR = "vendedor"
    GERENTE = "gerente"
    ADMINISTRATIVO = "administrativo"


DE_MONTAGEM = frozenset({Funcao.MONTADOR, Funcao.AJUDANTE})
PERFIL_DA_FUNCAO = {
    Funcao.VENDEDOR: Perfil.VENDAS,
    Funcao.MARCENEIRO: Perfil.MARCENEIRO,
    Funcao.GERENTE: Perfil.GERENTE,
}


class Equipe(Entidade, Base):
    """Grupo que vai junto às montagens; cada pessoa fica em uma equipe."""

    __tablename__ = "equipe"

    nome: Mapped[str] = mapped_column(String(40), unique=True)
    lider_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("funcionario.id", use_alter=True, name="fk_equipe_lider_id_funcionario")
    )

    lider: Mapped["Funcionario | None"] = relationship(
        foreign_keys=[lider_id], lazy="joined", post_update=True
    )
    membros: Mapped[list["Funcionario"]] = relationship(
        back_populates="equipe",
        foreign_keys="Funcionario.equipe_id",
        order_by="Funcionario.nome",
        lazy="selectin",
    )


class Funcionario(Entidade, Base):
    """Pessoa da empresa, do escritório ou da obra; só quem usa o sistema tem usuário."""

    __tablename__ = "funcionario"

    nome: Mapped[str] = mapped_column(String(120))
    funcao: Mapped[Funcao] = mapped_column(enum_texto(Funcao, 20))
    telefone: Mapped[str | None] = mapped_column(String(11))
    equipe_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("equipe.id"), index=True)
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("usuario.id"), unique=True)

    equipe: Mapped[Equipe | None] = relationship(
        back_populates="membros", foreign_keys=[equipe_id], lazy="joined"
    )
    usuario: Mapped[Usuario | None] = relationship(lazy="joined")

    @property
    def nome_atual(self) -> str:
        """Nome em uso: quem tem acesso pode trocá-lo em Meu perfil."""
        return self.usuario.nome if self.usuario else self.nome

    @property
    def telefone_atual(self) -> str | None:
        """Telefone em uso: quem tem acesso pode trocá-lo em Meu perfil."""
        return self.usuario.telefone if self.usuario else self.telefone

    @property
    def de_montagem(self) -> bool:
        """Trabalha nas montagens (pode estar numa equipe)."""
        return self.funcao in DE_MONTAGEM
