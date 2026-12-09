import uuid
from pathlib import Path

from fastapi import HTTPException, status
from fastapi.responses import FileResponse

from app.core.config import settings

TAMANHO_MAXIMO = 5 * 1024 * 1024
ASSINATURAS = {
    b"\xff\xd8\xff": "jpg",
    b"\x89PNG\r\n\x1a\n": "png",
}


class ImagemInvalida(Exception):
    """Arquivo que não é JPEG, PNG ou WebP, ou maior que 5 MB."""


class ComprovanteInvalido(Exception):
    """Comprovante que não é imagem (JPEG, PNG, WebP) nem PDF, ou maior que 5 MB."""


def pasta(nome: str) -> Path:
    """Pasta de arquivos públicos de um tipo (ex.: produtos), dentro de PPLANEJADOS_ARQUIVOS_DIR."""
    return Path(settings.arquivos_dir) / nome


def extensao_da_imagem(conteudo: bytes) -> str:
    """Descobre o formato pelos primeiros bytes, sem confiar no nome ou no tipo enviado."""
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "webp"
    for assinatura, extensao in ASSINATURAS.items():
        if conteudo.startswith(assinatura):
            return extensao
    raise ImagemInvalida


def salvar_imagem(conteudo: bytes, tipo: str) -> str:
    """Grava a imagem com nome aleatório e devolve o nome do arquivo."""
    if not conteudo or len(conteudo) > TAMANHO_MAXIMO:
        raise ImagemInvalida
    nome = f"{uuid.uuid4().hex}.{extensao_da_imagem(conteudo)}"
    destino = pasta(tipo)
    destino.mkdir(parents=True, exist_ok=True)
    (destino / nome).write_bytes(conteudo)
    return nome


def remover(nome: str | None, tipo: str) -> None:
    """Apaga um arquivo antigo, se ainda existir."""
    if nome:
        (pasta(tipo) / Path(nome).name).unlink(missing_ok=True)


def salvar_comprovante(conteudo: bytes, tipo: str) -> str:
    """Grava comprovante (imagem ou PDF, conferido pelos primeiros bytes) com nome aleatório."""
    if not conteudo or len(conteudo) > TAMANHO_MAXIMO:
        raise ComprovanteInvalido
    if conteudo.startswith(b"%PDF-"):
        extensao = "pdf"
    else:
        try:
            extensao = extensao_da_imagem(conteudo)
        except ImagemInvalida:
            raise ComprovanteInvalido from None
    nome = f"{uuid.uuid4().hex}.{extensao}"
    destino = pasta(tipo)
    destino.mkdir(parents=True, exist_ok=True)
    (destino / nome).write_bytes(conteudo)
    return nome


TIPOS_DE_IMAGEM = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def resposta_imagem(caminho: Path, publica: bool = False) -> FileResponse:
    """Devolve a imagem com o tipo certo e cache privado (ou público, para o site)."""
    if not caminho.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Foto não encontrada.")
    cache = "public, max-age=86400" if publica else "private, max-age=3600"
    return FileResponse(
        caminho,
        media_type=TIPOS_DE_IMAGEM.get(caminho.suffix.lstrip("."), "application/octet-stream"),
        headers={"Cache-Control": cache, "X-Content-Type-Options": "nosniff"},
    )
