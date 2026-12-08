"""Modelo 3D para a AR (GLB e USDZ em escala 1:1) e as fotos da obra."""

import io
import json
import struct
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.banco import Base
from app.modules.montador.dtos.orcamento import PedidoFotoObra, PedidoRetrato
from app.modules.montador.dtos.projeto import Projeto
from app.modules.montador.services import obra, orcamento
from app.modules.montador.services.exemplos import exemplos
from app.modules.montador.services.exportacao import glb, malhas, usdz

CAIXA = {"id": "e1", "tipo": "caixa", "x": 500, "L": 800, "A": 700, "P": 350, "e": 18, "N": 1,
         "n": 2, "cfgPortas": [{"dob": 2, "folha": "vidro"}, {"dob": 2}]}  # fmt: skip
GELADEIRA = {"id": "e2", "tipo": "aparelho", "ap": "geladeira", "x": 1400, "L": 700, "A": 1800,
             "P": 700}  # fmt: skip
FOTO = "data:image/jpeg;base64,/9j/4AAQSkZJRg=="


def ler_glb(dados: bytes) -> tuple[dict, bytes]:
    """Separa o JSON e o binário do GLB, conferindo o cabeçalho."""
    magia, versao, total = struct.unpack_from("<4sII", dados)
    assert (magia, versao, total) == (b"glTF", 2, len(dados))
    n_json, tipo = struct.unpack_from("<I4s", dados, 12)
    assert tipo == b"JSON" and n_json % 4 == 0
    gltf = json.loads(dados[20 : 20 + n_json])
    n_bin, tipo_bin = struct.unpack_from("<I4s", dados, 20 + n_json)
    assert tipo_bin == b"BIN\0" and n_bin == gltf["buffers"][0]["byteLength"]
    return gltf, dados[28 + n_json :]


def test_glb_em_metros_no_chao_e_centrado():
    """Caixa de 800 × 700 × 350 mm vira 0,8 × 0,7 × 0,35 m, de y = 0 para cima."""
    ms = malhas(Projeto.model_validate({"nome": "t", "elementos": [CAIXA, GELADEIRA]}))
    gltf, binario = ler_glb(glb(ms))
    pos = [a for a in gltf["accessors"] if a["type"] == "VEC3" and "min" in a]
    xs = [v for a in pos for v in (a["min"][0], a["max"][0])]
    ys = [v for a in pos for v in (a["min"][1], a["max"][1])]
    assert min(xs) == pytest.approx(-0.4) and max(xs) == pytest.approx(0.4)
    assert min(ys) == pytest.approx(0) and max(ys) == pytest.approx(0.7)
    assert any(m.get("alphaMode") == "BLEND" for m in gltf["materials"])
    for vista in gltf["bufferViews"]:
        assert vista["byteOffset"] % 4 == 0
        assert vista["byteOffset"] + vista["byteLength"] <= len(binario)


def test_aparelho_e_pecas_ocultas_ficam_fora():
    """Na obra só aparece o que a marcenaria entrega; peça oculta também sai."""
    so_aparelho = Projeto.model_validate({"nome": "t", "elementos": [GELADEIRA]})
    assert malhas(so_aparelho) == []
    com = malhas(Projeto.model_validate({"nome": "t", "elementos": [CAIXA]}))
    sem = malhas(
        Projeto.model_validate({"nome": "t", "elementos": [CAIXA], "ocultas": {"e1/fundo-1": True}})
    )
    assert sum(len(m.caixas) for m in sem) == sum(len(m.caixas) for m in com) - 1


def test_usdz_zip_sem_compressao_e_alinhado():
    """USDZ: primeiro arquivo .usda, guardado sem compressão e com os dados em múltiplo de 64."""
    dados = usdz(malhas(exemplos()["referencia"]))
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        (info,) = z.infolist()
        assert info.filename == "movel.usda" and info.compress_type == zipfile.ZIP_STORED
        texto = z.read(info).decode()
    inicio = 30 + len(info.filename) + len(info.extra)
    assert inicio % 64 == 0
    assert dados[inicio : inicio + 9] == b"#usda 1.0"
    assert "metersPerUnit = 1" in texto and 'upAxis = "Y"' in texto
    assert texto.count("def Mesh") == texto.count("def Material")


@pytest.fixture
def sessao():
    """Banco SQLite em memória com as tabelas do montador."""
    motor = create_engine("sqlite://")
    Base.metadata.create_all(motor)
    with Session(motor) as s:
        yield s


def test_modelo_ar_do_retrato_e_foto_da_obra(sessao):
    """O retrato salvo gera GLB e USDZ; a foto da obra fica no item do orçamento."""
    pd = PedidoRetrato.model_validate(
        {
            "orcamento": "ORC-2026-061",
            "nome": "Aéreo",
            "projeto": {"nome": "A", "elementos": [CAIXA]},
        }
    )
    r = orcamento.salvar_no_orcamento(sessao, "vendas", "ana", pd)
    tipo, dados = obra.modelo_ar(sessao, "marceneiro", r.id, "glb")
    assert tipo == "model/gltf-binary" and dados[:4] == b"glTF"
    assert obra.modelo_ar(sessao, "vendas", r.id, "usdz")[0] == "model/vnd.usdz+zip"
    with pytest.raises(ValueError):
        obra.modelo_ar(sessao, "vendas", r.id, "obj")
    foto = PedidoFotoObra(orcamento="ORC-2026-061", item=1, foto=FOTO, legenda="Parede da pia")
    obra.salvar_foto_obra(sessao, "vendas", "ana", foto)
    assert [f.legenda for f in obra.fotos_obra(sessao, "gerente", "ORC-2026-061", 1)] == [
        "Parede da pia"
    ]
    with pytest.raises(orcamento.RetratoNaoEncontradoError):
        obra.salvar_foto_obra(sessao, "vendas", "ana", foto.model_copy(update={"item": 9}))
    with pytest.raises(obra.SemPermissaoError):
        obra.modelo_ar(sessao, "cliente", r.id, "glb")


CASOS = json.loads((Path(__file__).parent / "casos" / "exportacao.json").read_text())


@pytest.mark.parametrize("caso", CASOS, ids=[c["nome"] for c in CASOS])
def test_malhas_iguais_ao_caso_compartilhado(caso):
    """As mesmas malhas no back e no front (o front confere o mesmo arquivo)."""
    p = (
        exemplos()[caso["exemplo"]]
        if "exemplo" in caso
        else Projeto.model_validate(caso["projeto"])
    )
    saida = [
        {"nome": m.nome, "cor": [round(v, 6) for v in m.cor],
         "caixas": [[round(v, 6) for v in c] for c in m.caixas]}
        for m in malhas(p)
    ]  # fmt: skip
    assert saida == caso["saida"]


def test_aereo_fica_na_altura_do_projeto():
    """Elemento suspenso mantém a distância do chão no modelo da AR."""
    projeto = Projeto.model_validate(
        {
            "nome": "Aéreo",
            "elementos": [
                {
                    "id": "e1",
                    "tipo": "caixa",
                    "L": 800,
                    "A": 700,
                    "P": 350,
                    "e": 18,
                    "N": 1,
                    "n": 0,
                    "y": 1500,
                }
            ],
        }
    )
    ys = [c[1] for m in malhas(projeto) for c in m.caixas]
    assert min(ys) == pytest.approx(1.5)
