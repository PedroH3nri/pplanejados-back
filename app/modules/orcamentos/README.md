# Módulo orcamentos

**Para que serve:** orçamento de móveis planejados aberto para um endereço do cliente (fluxo: cadastrar cliente → adicionar endereço → abrir orçamento → definir cômodos → móveis do montador → proposta).

**Milestone:** App interno, fase 3 (orçamentos com o montador). Já cobre o rascunho por cômodos e os móveis do montador em cada cômodo; proposta, versões do orçamento e envio vêm na sequência.

## Entidades

- `orcamento`: código `ORC-AAAA-NNN` (sequência do ano), cliente, endereço, vendedor e situação (rascunho, enviado, aprovado, recusado, cancelado).
- `comodo_orcamento`: tipo (lista fixa, igual ao protótipo), identificação, o que o cliente pediu, combinação e um material por parte (caixa, portas, puxador, tampo). Vazio = "cliente ainda não escolheu".
- `medida_comodo`: onde, largura, altura e profundidade, sempre em milímetros (cm é só exibição).
- `montador_retrato` (do módulo montador): cada versão congelada de um móvel, agora ligada ao cômodo (`comodo_id`) e com `removido_em` quando o item sai do rascunho.
- `foto_comodo`: arquivo fora do banco, nome aleatório, em `PPLANEJADOS_ARQUIVOS_DIR/orcamentos`.

## Rotas

- `GET /orcamentos` (busca por cliente ou código, situação, vendedor, cliente; 10 por página)
- `GET /orcamentos/opcoes`: tipos de cômodo e materiais de cada parte (dos cadastros do montador)
- `POST /orcamentos` (`cliente_id`, `endereco_id`), `GET /orcamentos/{id}`
- `POST /orcamentos/{id}/comodos`, `PATCH|DELETE /orcamentos/{id}/comodos/{comodo_id}`
- `POST /orcamentos/{id}/comodos/{comodo_id}/fotos`, `GET|DELETE /orcamentos/{id}/fotos/{foto_id}`

- `GET /orcamentos/{id}/moveis`: última versão de cada item
- `POST /orcamentos/{id}/comodos/{comodo_id}/moveis`: salva o móvel do montador (sem `item` = item novo; com `item` = versão seguinte)
- `GET /orcamentos/{id}/moveis/{item}/versoes`, `DELETE /orcamentos/{id}/moveis/{item}`
- `POST|GET /orcamentos/{id}/moveis/{item}/fotos-obra`: fotos da obra tiradas pela AR (em qualquer situação)
- `GET /orcamentos/{id}/versoes/{retrato_id}/projeto` (reabrir no montador), `POST .../recalcular` (preço com os valores de hoje, nada muda)

## Regras

- O endereço precisa ser ativo e do próprio cliente.
- Só o rascunho muda; depois de enviado, a mudança vira nova versão (409).
- Material só entra se existir nos cadastros; medida entre 1 e 100.000 mm; até 30 medidas e 20 fotos por cômodo.
- Foto só JPEG, PNG ou WebP até 5 MB, conferida pelos primeiros bytes.
- Vendedor vê só os próprios orçamentos; gerente vê todos (`ver_orcamentos`); criar e editar pede `salvar_orcamento`.
- Preço do móvel é sempre calculado no back. Quem não tem `editar_custos` não manda estoque nem parâmetros de custo (valem os da empresa); a margem mínima é sempre 25% e a indicação só entra na proposta.
- Custo e margem só saem para quem tem `ver_custos` (vendas vê o preço e o aviso de margem abaixo da mínima).
- Remover o cômodo tira os móveis dele do rascunho.
- Toda criação, alteração e remoção fica na auditoria.

## Dependências

`clientes` (cliente e endereço), `montador` (texturas, puxadores e pedras para os materiais), `auditoria`, `shared/arquivos`.
