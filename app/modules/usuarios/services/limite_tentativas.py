from datetime import UTC, datetime, timedelta
from threading import Lock

from app.core.config import settings

MAXIMO_DE_CHAVES = 10_000


class LimiteTentativas:
    """Bloqueia login por e-mail e IP depois de muitas tentativas erradas."""

    def __init__(self) -> None:
        """Cria o contador vazio."""
        self._falhas: dict[str, list[datetime]] = {}
        self._trava = Lock()

    def bloqueado(self, chave: str) -> bool:
        """Diz se a chave atingiu o limite dentro da janela."""
        with self._trava:
            return len(self._recentes(chave)) >= settings.login_max_tentativas

    def restantes(self, chave: str) -> int:
        """Quantas tentativas erradas ainda cabem antes de travar."""
        with self._trava:
            return max(0, settings.login_max_tentativas - len(self._recentes(chave)))

    def segundos_para_liberar(self, chave: str) -> int:
        """Segundos até a falha mais antiga sair da janela e o login destravar."""
        with self._trava:
            recentes = self._recentes(chave)
        if not recentes:
            return 0
        janela = timedelta(minutes=settings.login_bloqueio_minutos)
        return max(1, int((min(recentes) + janela - datetime.now(UTC)).total_seconds()) + 1)

    def registrar_falha(self, chave: str) -> None:
        """Conta uma tentativa errada."""
        with self._trava:
            self._falhas[chave] = [*self._recentes(chave), datetime.now(UTC)]
            if len(self._falhas) > MAXIMO_DE_CHAVES:
                self._descartar_antigas()

    def limpar(self, chave: str) -> None:
        """Zera as falhas depois de um login certo."""
        with self._trava:
            self._falhas.pop(chave, None)

    def _descartar_antigas(self) -> None:
        """Tira as chaves vencidas e, se ainda passar do máximo, as de falha mais antiga."""
        for chave in list(self._falhas):
            if not self._recentes(chave):
                del self._falhas[chave]
        excesso = len(self._falhas) - MAXIMO_DE_CHAVES
        if excesso > 0:
            antigas = sorted(self._falhas, key=lambda c: self._falhas[c][-1])[:excesso]
            for chave in antigas:
                del self._falhas[chave]

    def _recentes(self, chave: str) -> list[datetime]:
        """Devolve as falhas ainda dentro da janela de bloqueio."""
        limite = datetime.now(UTC) - timedelta(minutes=settings.login_bloqueio_minutos)
        return [t for t in self._falhas.get(chave, []) if t > limite]


limite_login = LimiteTentativas()
