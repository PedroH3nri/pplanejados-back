"""Formato compacto da montagem: a IA escreve tipo, caixa e opções; o sistema expande e valida."""

from typing import Any

from pydantic import TypeAdapter, ValidationError

from app.modules.montador.dtos.geracao_ia import (
    ComposicaoCompactaIa,
    ComposicaoIa,
    ElementoCompactoIa,
    ElementoIa,
)

_ELEMENTO = TypeAdapter(ElementoIa)
_SIM = {"sim", "true", "verdadeiro"}
_NAO = {"nao", "não", "false", "falso"}
_TUBOS = (20, 25, 30, 40)
_CAIXA = ("tipo", "x", "y", "z", "L", "A", "P", "comprimento")


def expandir(compacta: ComposicaoCompactaIa) -> tuple[ComposicaoIa, list[str]]:
    """Valida cada elemento compacto no tipo completo; devolve a composição e os descartados."""
    elementos, descartados = [], []
    for el in compacta.elementos:
        try:
            elementos.append(_ELEMENTO.validate_python(_campos(el)))
        except (ValidationError, ValueError) as erro:
            descartados.append(f"{_rotulo(el)} descartado: {_motivo(erro)}")
    return ComposicaoIa(elementos=elementos, observacao=compacta.observacao), descartados


def compactar(composicao: ComposicaoIa) -> ComposicaoCompactaIa:
    """Escreve a composição completa no formato compacto (para mostrar a tentativa anterior)."""
    elementos = [
        ElementoCompactoIa(
            tipo=el.tipo,
            x=el.x,
            y=el.y,
            z=el.z,
            L=el.L,
            A=el.A,
            P=el.P,
            opcoes="; ".join(f"{k}={_texto(v)}" for k, v in _opcoes_de(el).items()),
        )  # fmt: skip
        for el in composicao.elementos
    ]
    return ComposicaoCompactaIa(elementos=elementos, observacao=composicao.observacao)


def ler_opcoes(texto: str) -> dict[str, Any]:
    """Lê 'chave=valor; chave' em dicionário: sim/não viram bool, números viram int."""
    opcoes: dict[str, Any] = {}
    for parte in texto.replace(",", ";").split(";"):
        chave, _, valor = parte.partition("=")
        chave, valor = chave.strip().lower(), valor.strip().lower()
        if not chave:
            continue
        opcoes[chave] = _valor(valor) if valor else True
    return opcoes


def _valor(texto: str) -> Any:
    """Converte o valor escrito pela IA em bool, int ou texto."""
    if texto in _SIM:
        return True
    if texto in _NAO:
        return False
    return int(texto) if texto.lstrip("-").isdigit() else texto


def _campos(el: ElementoCompactoIa) -> dict[str, Any]:
    """Campos do elemento completo: as opções mais a caixa, que sempre vale sobre as opções."""
    caixa: dict[str, Any] = {"tipo": el.tipo, "x": el.x, "y": el.y, "z": el.z}
    opcoes = ler_opcoes(el.opcoes)
    if el.tipo == "barra":
        caixa |= _barra(el, opcoes)
    elif el.tipo == "porta":
        caixa |= {"L": el.L, "A": el.A}
    else:
        caixa |= {"L": el.L, "A": el.A, "P": el.P}
    return {**opcoes, **caixa}


def _barra(el: ElementoCompactoIa, opcoes: dict[str, Any]) -> dict[str, Any]:
    """Orientação e comprimento da barra pelo maior lado da caixa; tubo pelo menor, se servir."""
    medidas = {"horizontal": el.L, "vertical": el.A, "profundidade": el.P}
    orient = opcoes.get("orient") or max(medidas, key=medidas.get)
    menor = min(medidas.values())
    tubo = opcoes.get("tubo") or (menor if menor in _TUBOS else 30)
    return {"orient": orient, "comprimento": medidas.get(orient, el.L), "tubo": tubo}


def _opcoes_de(el: Any) -> dict[str, Any]:
    """Campos do elemento completo que fogem do padrão, sem a caixa."""
    dados = el.model_dump(exclude_defaults=True)
    if el.tipo == "barra" and el.tubo != 30:
        dados["tubo"] = el.tubo
    return {
        k: v
        for k, v in dados.items()
        if k not in _CAIXA and not (k == "orient" and el.tipo == "barra")
    }


def _texto(valor: Any) -> str:
    """Valor da opção como a IA escreve."""
    if isinstance(valor, bool):
        return "sim" if valor else "nao"
    return str(valor)


def _rotulo(el: ElementoCompactoIa) -> str:
    """Nome curto do elemento para o aviso: tipo e posição."""
    return f"{el.tipo.capitalize()} em x={el.x}, y={el.y}"


def _motivo(erro: Exception) -> str:
    """Primeiro erro de validação em uma linha, com a opção que falhou."""
    if not isinstance(erro, ValidationError):
        return str(erro)[:160]
    primeiro = erro.errors()[0]
    campo = ".".join(str(p) for p in primeiro["loc"][1:]) or "opções"
    if primeiro["type"] == "extra_forbidden":
        return f"a opção '{campo}' não existe para esse tipo."
    return f"{campo}: {primeiro['msg']}"[:160]
