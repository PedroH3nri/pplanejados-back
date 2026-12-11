"""Etapa do conceito: a linguagem do cômodo que o arranjo e cada móvel seguem.

Um projeto assinado é calmo no todo e rico no foco. Esta etapa decide, antes de qualquer móvel,
os materiais por papel, as linhas de altura, o módulo, o ponto focal e as assinaturas.
"""

from app.modules.montador.dtos.geracao_ia import ConceitoIa

TOKENS_CONCEITO = 8000
ESFORCO_CONCEITO = "medium"

INSTRUCOES_CONCEITO = """

Antes de qualquer móvel, defina o CONCEITO do cômodo, como o arquiteto que assina o projeto: uma
linguagem só, que todos os móveis vão seguir. Ainda não escolha móveis nem paredes.

- ideia: uma frase com a ideia do projeto. Ex.: "Madeira clara calma em volta e um painel ripado
  escuro que concentra o LED e o metalon".
- material_base, material_destaque, material_apoio: os papéis dos materiais do estilo (frente,
  interno, contraste, metalon, vidro, palhinha, pedra). No máximo três. O base cobre a maior
  parte; o destaque aparece só no ponto focal e nas assinaturas; o de apoio (metal ou vidro) é
  pontual. Use só o que o estilo e o nível de orçamento permitem.
- linha_base_mm: onde os móveis começam (0 com rodapé no chão, 100 a 150 com rodapé recuado,
  150 a 300 suspenso).
- linha_meio_mm: a linha que costura o cômodo: topo do rack, dos criados-mudos, dos tampos e da
  escrivaninha, base dos nichos (em geral 450 a 1.100).
- linha_topo_mm: onde todos os móveis altos terminam (pé-direito menos 0 a 150).
- modulo_mm: largura base das colunas (450 a 600 em armários, até 900 em estantes). As colunas
  usam o módulo, a metade ou o dobro.
- ponto_focal: o item do pedido que vira o centro do cômodo (quarto: cabeceira ou painel da TV;
  sala: painel ou estante; cozinha: bloco de vidro, adega ou ilha). Um só.
- assinaturas: 2 ou 3 detalhes concretos, com medida ou regra, que se repetem em pelo menos dois
  móveis. Ex.: led "rasgo de LED quente de 40 mm sob as prateleiras do foco e acima dos
  criados"; ripado "ripa de 40 com vão de 20, no foco e na cabeceira"; metalon "quadro de tubo
  de 20 mm emoldurando os nichos". No nível econômico, nada de vidro, LED, metalon ou palhinha:
  use contraste, nicho_escuro e shaker.
- evitar: até 4 coisas que quebrariam o conceito. Ex.: "vidro fora do bloco de exibição",
  "portas lisas iguais de ponta a ponta".

Calmo no todo, rico no foco: poucos materiais, linhas que se alinham, ritmo de módulos e o
destaque concentrado num lugar, repetido com discrição nos outros."""

REGRAS_DO_CONCEITO_NO_ARRANJO = """

Conceito do projeto (vem na mensagem): siga-o. Marque papel "focal" em exatamente um móvel, o
do ponto_focal; os outros são "apoio". Móveis altos terminam na linha_topo_mm; rack, criados,
balcões e escrivaninha têm o topo na linha_meio_mm; móveis começam na linha_base_mm (suspensos:
altura_do_chao_mm nela). Larguras com o módulo (módulo, metade ou múltiplos) quando couber. A
intencao de cada móvel diz qual assinatura ele leva."""

REGRAS_DO_CONCEITO_NO_MOVEL = """

Conceito do projeto (vem na mensagem): siga-o.
- Materiais por papel: o destaque (cor=contraste, ripado, vidro, metalon, palhinha) fica no foco
  e nas assinaturas; o resto é o material base.
- Linhas: alinhe as alturas às linhas do conceito, contando que o y começa na base do móvel
  (linha do chão = altura_do_chao_mm + y).
- Colunas com o módulo do conceito (módulo, metade ou dobro).
- Assinaturas com as medidas do conceito, iguais em todos os móveis que as levam.
- Móvel "focal": concentra o destaque, tem mais elementos e o ponto de personalidade.
- Móvel "apoio": calmo, no material base, repete uma assinatura com discrição e nunca compete
  com o focal."""


def texto_do_conceito(conceito: ConceitoIa | None) -> str:
    """Bloco do conceito para a mensagem do arranjo e dos móveis (vazio sem conceito)."""
    if conceito is None:
        return ""
    return f"Conceito do projeto: {conceito.model_dump_json()}"
