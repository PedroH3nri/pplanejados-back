"""Cifra de segredos guardados no banco (AES-256-GCM) com a chave mestra do Docker secret."""

import base64
import binascii
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings

TAMANHO_NONCE = 12


class CifraIndisponivel(Exception):
    """Sem chave mestra válida no servidor, ou o texto cifrado não abre com ela."""


def chave_mestra() -> bytes | None:
    """Chave mestra de 32 bytes (base64) pelo ambiente ou pelo arquivo do secret."""
    texto = None
    if settings.cifra_chave is not None:
        texto = settings.cifra_chave.get_secret_value()
    elif settings.cifra_chave_arquivo and Path(settings.cifra_chave_arquivo).is_file():
        texto = Path(settings.cifra_chave_arquivo).read_text(encoding="utf-8")
    if not texto or not texto.strip():
        return None
    try:
        chave = base64.urlsafe_b64decode(texto.strip())
    except (binascii.Error, ValueError):
        return None
    return chave if len(chave) == 32 else None


def cifrar(texto: str, contexto: str) -> str:
    """Cifra o texto amarrado ao contexto (nonce aleatório + cifra, em base64)."""
    chave = chave_mestra()
    if chave is None:
        raise CifraIndisponivel("A chave mestra de cifra não está configurada no servidor.")
    nonce = os.urandom(TAMANHO_NONCE)
    cifrado = AESGCM(chave).encrypt(nonce, texto.encode("utf-8"), contexto.encode("utf-8"))
    return base64.urlsafe_b64encode(nonce + cifrado).decode("ascii")


def decifrar(guardado: str, contexto: str) -> str:
    """Abre o texto cifrado; falha se a chave mestra mudou ou o dado foi adulterado."""
    chave = chave_mestra()
    if chave is None:
        raise CifraIndisponivel("A chave mestra de cifra não está configurada no servidor.")
    try:
        bruto = base64.urlsafe_b64decode(guardado.encode("ascii"))
        nonce, cifrado = bruto[:TAMANHO_NONCE], bruto[TAMANHO_NONCE:]
        return AESGCM(chave).decrypt(nonce, cifrado, contexto.encode("utf-8")).decode("utf-8")
    except (InvalidTag, binascii.Error, ValueError) as erro:
        raise CifraIndisponivel("O segredo guardado não abre com a chave mestra atual.") from erro
