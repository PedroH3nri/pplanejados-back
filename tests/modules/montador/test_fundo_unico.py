"""Fundo único da caixa: inteiro se cabe no HDF, senão emendado atrás de uma divisória."""

from app.modules.montador.dtos.projeto import Caixa
from app.modules.montador.services.geometria import faixas_do_fundo, pecas_giradas


def fundos(**o):
    """Fundos de uma caixa de corpo único com as medidas dadas."""
    base = {"id": "e1", "tipo": "caixa", "L": 1800, "A": 2200, "P": 600, "e": 18, "N": 0, "n": 0}
    return [p for p in pecas_giradas(Caixa.model_validate(base | o)) if p.g == "fundo"]


def test_fundo_que_cabe_na_chapa_fica_inteiro():
    """Guarda-roupa de 1800 × 2200: o fundo de 1780 × 2180 cabe em pé numa chapa só."""
    assert faixas_do_fundo(10, 1790, 2180, [900]) == [(10, 1790)]
    assert len(fundos()) == 1


def test_fundo_largo_emenda_no_meio_da_divisoria():
    """Com 2400 de largura e 3 colunas, a emenda cai atrás da divisória, e não no meio de um vão."""
    f = fundos(L=2400, D=2)
    assert len(f) == 2
    divisorias = [
        p
        for p in pecas_giradas(
            Caixa.model_validate(
                {
                    "id": "e1",
                    "tipo": "caixa",
                    "L": 2400,
                    "A": 2200,
                    "P": 600,
                    "e": 18,
                    "N": 0,
                    "n": 0,
                    "D": 2,
                }
            )
        )
        if p.g == "divisoria"
    ]
    meios = {round((d.x0 + d.x1) / 2, 2) for d in divisorias}
    assert round(f[0].x1, 2) in meios
    assert f[0].x1 == f[1].x0
    assert all(p.x1 - p.x0 <= 1820 for p in f)


def test_sem_divisoria_emenda_no_limite_da_chapa():
    """Sem divisória que sirva, a emenda fica no limite da chapa."""
    assert faixas_do_fundo(0, 4000, 1000, []) == [(0, 2730), (2730, 4000)]
