"""Modelo 3D do móvel para a AR na obra: GLB (Android e navegador) e USDZ (iPhone), escala 1:1.

Cada peça sai como caixa em metros, com Y para cima, o chão do projeto em y = 0 (o aéreo fica
na altura dele) e o móvel centrado em x e z.
Peças com a mesma cor viram uma malha só. Eletrodomésticos e objetos de contexto ficam de fora:
na obra, o que aparece é o que a marcenaria entrega. Sem dependência nova: glTF e USDZ
são escritos aqui.
"""

import io
import json
import struct
import zipfile
from dataclasses import dataclass

from app.modules.montador.dtos.catalogo import ModeloPuxador, Textura
from app.modules.montador.dtos.projeto import Painel, Projeto
from app.modules.montador.services.catalogo import TEXTURAS_PADRAO
from app.modules.montador.services.geometria import PECAS_DA_MAQUINA, Peca, pecas_no_ambiente

COR_PADRAO = "#cfcfcc"
COR_METAL = "#a7a9ad"
COR_PEDRA = "#e9e6df"
COR_VIDRO = "#cfe3ea"
METAL = {
    "dobradica",
    "tubo-cabide",
    "suporte-cabide",
    "puxador",
    "trilho",
    "trilho-correr",
    "perfil-porta",
    "pistao",
}
FORA = {"recorte", "queimador", "led"}
FACES = (  # normal e os 4 cantos (0 = mínimo, 1 = máximo em x, y, z)
    ((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
    ((-1, 0, 0), ((0, 0, 1), (0, 1, 1), (0, 1, 0), (0, 0, 0))),
    ((0, 1, 0), ((0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0))),
    ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
    ((0, 0, -1), ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0))),
)


@dataclass
class Malha:
    """Caixas de uma mesma cor (rgba de 0 a 1), em metros."""

    nome: str
    cor: tuple[float, float, float, float]
    caixas: list[tuple[float, float, float, float, float, float]]


def _rgba(hexa: str, opacidade: float = 1.0) -> tuple[float, float, float, float]:
    """Cor #rrggbb em rgba de 0 a 1 (em sRGB, como o glTF pede para a cor base)."""
    return (*(int(hexa[i : i + 2], 16) / 255 for i in (1, 3, 5)), opacidade)


def malhas(
    projeto: Projeto,
    puxadores: dict[str, ModeloPuxador] | None = None,
    texturas: tuple[Textura, ...] = TEXTURAS_PADRAO,
) -> list[Malha]:
    """Peças visíveis do móvel agrupadas por cor, centradas em x e z e com o chão em y = 0."""
    base = {t.id: t.base for t in texturas}
    por_cor: dict[tuple[str, float], list[Peca]] = {}
    for el in projeto.elementos:
        if el.tipo == "aparelho":
            continue
        pedra = isinstance(el, Painel) and el.mat == "pedra"
        for p in pecas_no_ambiente(el, puxadores):
            chave = f"{el.id}/{p.id}"
            if p.g in FORA or p.g in PECAS_DA_MAQUINA or projeto.ocultas.get(chave):
                continue
            por_cor.setdefault(_cor(p, pedra, projeto.ov.get(chave), base), []).append(p)
    todas = [p for ps in por_cor.values() for p in ps]
    if not todas:
        return []
    cx = (min(p.x0 for p in todas) + max(p.x1 for p in todas)) / 2
    cz = (min(p.z0 for p in todas) + max(p.z1 for p in todas)) / 2
    y0 = min(0, *(p.y0 for p in todas))
    saida = []
    for i, ((hexa, op), ps) in enumerate(sorted(por_cor.items())):
        caixas = [
            ((p.x0 - cx) / 1000, (p.y0 - y0) / 1000, (p.z0 - cz) / 1000,
             (p.x1 - cx) / 1000, (p.y1 - y0) / 1000, (p.z1 - cz) / 1000)
            for p in ps
        ]  # fmt: skip
        saida.append(Malha(nome=f"material_{i + 1}", cor=_rgba(hexa, op), caixas=caixas))
    return saida


def _cor(p: Peca, pedra: bool, ov, base: dict[str, str]) -> tuple[str, float]:
    """Cor e opacidade da peça: vidro translúcido, ferragem em metal, pedra, textura ou padrão."""
    if p.folha in ("vidro", "espelho") or p.miolo == "vidro" or p.g == "vidro-met":
        return COR_VIDRO, 0.35
    if p.g in METAL:
        return COR_METAL, 1.0
    if pedra:
        return COR_PEDRA, 1.0
    return base.get(ov.tex if ov else "", COR_PADRAO), 1.0


def _geometria(caixas) -> tuple[list[float], list[float], list[int]]:
    """Posições, normais e índices (2 triângulos por face) das caixas."""
    pos: list[float] = []
    nor: list[float] = []
    idx: list[int] = []
    for c in caixas:
        for normal, cantos in FACES:
            n = len(pos) // 3
            for cx_, cy_, cz_ in cantos:
                pos += [c[3] if cx_ else c[0], c[4] if cy_ else c[1], c[5] if cz_ else c[2]]
                nor += normal
            idx += [n, n + 1, n + 2, n, n + 2, n + 3]
    return pos, nor, idx


def glb(ms: list[Malha]) -> bytes:
    """Arquivo GLB (glTF 2.0 binário) com uma malha por cor."""
    binario = bytearray()
    gltf: dict = {
        "asset": {"version": "2.0", "generator": "PPlanejados montador"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(ms)))}],
        "nodes": [],
        "meshes": [],
        "materials": [],
        "accessors": [],
        "bufferViews": [],
    }

    def vista(dados: bytes, alvo: int) -> int:
        """Acrescenta os bytes ao buffer (alinhados em 4) e devolve o índice da bufferView."""
        binario.extend(b"\0" * (-len(binario) % 4))
        gltf["bufferViews"].append(
            {"buffer": 0, "byteOffset": len(binario), "byteLength": len(dados), "target": alvo}
        )
        binario.extend(dados)
        return len(gltf["bufferViews"]) - 1

    for i, m in enumerate(ms):
        pos, nor, idx = _geometria(m.caixas)
        n = len(pos) // 3
        xs, ys, zs = pos[0::3], pos[1::3], pos[2::3]
        acc = len(gltf["accessors"])
        gltf["accessors"] += [
            {"bufferView": vista(struct.pack(f"<{len(pos)}f", *pos), 34962), "componentType": 5126,
             "count": n, "type": "VEC3", "min": [min(xs), min(ys), min(zs)],
             "max": [max(xs), max(ys), max(zs)]},
            {"bufferView": vista(struct.pack(f"<{len(nor)}f", *nor), 34962), "componentType": 5126,
             "count": n, "type": "VEC3"},
            {"bufferView": vista(struct.pack(f"<{len(idx)}I", *idx), 34963), "componentType": 5125,
             "count": len(idx), "type": "SCALAR"},
        ]  # fmt: skip
        material = {
            "name": m.nome,
            "pbrMetallicRoughness": {
                "baseColorFactor": list(m.cor),
                "metallicFactor": 0.6 if m.cor[:3] == _rgba(COR_METAL)[:3] else 0.0,
                "roughnessFactor": 0.7,
            },
            "doubleSided": True,
        }
        if m.cor[3] < 1:
            material["alphaMode"] = "BLEND"
        gltf["materials"].append(material)
        gltf["meshes"].append(
            {"primitives": [{"attributes": {"POSITION": acc, "NORMAL": acc + 1},
                             "indices": acc + 2, "material": i}]}
        )  # fmt: skip
        gltf["nodes"].append({"mesh": i, "name": m.nome})
    binario.extend(b"\0" * (-len(binario) % 4))
    gltf["buffers"] = [{"byteLength": len(binario)}]
    texto = json.dumps(gltf, separators=(",", ":")).encode()
    texto += b" " * (-len(texto) % 4)
    total = 12 + 8 + len(texto) + 8 + len(binario)
    return b"".join(
        [
            struct.pack("<4sII", b"glTF", 2, total),
            struct.pack("<I4s", len(texto), b"JSON"),
            texto,
            struct.pack("<I4s", len(binario), b"BIN\0"),
            bytes(binario),
        ]
    )


def _trios(valores: list[float], casas: int) -> str:
    """Lista USD de vetores (x, y, z) com as casas decimais pedidas."""
    return ", ".join(
        f"({valores[i]:.{casas}f}, {valores[i + 1]:.{casas}f}, {valores[i + 2]:.{casas}f})"
        for i in range(0, len(valores), 3)
    )


def _usda_malha(m: Malha) -> list[str]:
    """Linhas USD da malha e do material de uma cor."""
    pos, nor, idx = _geometria(m.caixas)
    r, g, b, a = m.cor
    mat = f"/Movel/{m.nome}_mat"
    return [
        f'    def Mesh "{m.nome}" (',
        '        prepend apiSchemas = ["MaterialBindingAPI"]',
        "    )",
        "    {",
        f"        int[] faceVertexCounts = [{', '.join(['3'] * (len(idx) // 3))}]",
        f"        int[] faceVertexIndices = [{', '.join(map(str, idx))}]",
        f"        point3f[] points = [{_trios(pos, 4)}]",
        f'        normal3f[] normals = [{_trios(nor, 0)}] (interpolation = "vertex")',
        '        uniform token subdivisionScheme = "none"',
        f"        rel material:binding = <{mat}>",
        "    }",
        f'    def Material "{m.nome}_mat"',
        "    {",
        f"        token outputs:surface.connect = <{mat}/Superficie.outputs:surface>",
        '        def Shader "Superficie"',
        "        {",
        '            uniform token info:id = "UsdPreviewSurface"',
        f"            color3f inputs:diffuseColor = ({r:.4f}, {g:.4f}, {b:.4f})",
        f"            float inputs:opacity = {a:.2f}",
        "            float inputs:roughness = 0.7",
        "            token outputs:surface",
        "        }",
        "    }",
    ]


def usda(ms: list[Malha]) -> str:
    """Cena USD em texto (metros, Y para cima) com uma malha e um material por cor."""
    cabeca = ["#usda 1.0", "(", '    defaultPrim = "Movel"', "    metersPerUnit = 1",
              '    upAxis = "Y"', ")", "", 'def Xform "Movel"', "{"]  # fmt: skip
    return "\n".join([*cabeca, *(linha for m in ms for linha in _usda_malha(m)), "}", ""])


def usdz(ms: list[Malha]) -> bytes:
    """Arquivo USDZ: zip sem compressão com a cena, dados alinhados em 64 bytes (regra do USDZ)."""
    nome = "movel.usda"
    dados = usda(ms).encode()
    falta = -(30 + len(nome)) % 64
    if falta < 4:
        falta += 64
    info = zipfile.ZipInfo(nome, date_time=(2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED
    info.extra = struct.pack("<HH", 0x1986, falta - 4) + b"\0" * (falta - 4)
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w") as z:
        z.writestr(info, dados)
    return saida.getvalue()
