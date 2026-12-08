from datetime import UTC, datetime, timedelta

from app.modules.usuarios.services import limite_tentativas
from app.modules.usuarios.services.limite_tentativas import LimiteTentativas


def test_contador_nao_cresce_sem_limite(monkeypatch):
    """Muitas chaves diferentes não passam do máximo guardado."""
    monkeypatch.setattr(limite_tentativas, "MAXIMO_DE_CHAVES", 50)
    limite = LimiteTentativas()
    for i in range(500):
        limite.registrar_falha(f"pessoa{i}@exemplo.com.br|10.0.0.{i % 250}")
    assert len(limite._falhas) <= 50
    assert "pessoa499@exemplo.com.br|10.0.0.249" in limite._falhas


def test_descarta_primeiro_as_chaves_vencidas(monkeypatch):
    """Chave com falha fora da janela sai antes das recentes."""
    monkeypatch.setattr(limite_tentativas, "MAXIMO_DE_CHAVES", 2)
    limite = LimiteTentativas()
    limite._falhas["velha"] = [datetime.now(UTC) - timedelta(days=1)]
    limite.registrar_falha("a")
    limite.registrar_falha("b")
    assert set(limite._falhas) == {"a", "b"}
