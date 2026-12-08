# Módulo orcamentos

**Para que serve:** orçamento de móveis planejados aberto para um endereço do cliente (fluxo: cadastrar cliente → adicionar endereço → abrir orçamento → definir cômodos → móveis do montador → proposta).

**Milestone:** App interno, fase 3 (orçamentos com o montador). Esta entrega cobre o rascunho por cômodos; itens do montador, proposta, versões e envio vêm na sequência.

## Entidades

- `orcamento`: código `ORC-AAAA-NNN` (sequência do ano), cliente, endereço, vendedor e situação (rascunho, enviado, aprovado, recusado, cancelado).
- `comodo_orcamento`: tipo (lista fixa, igual ao protótipo), identificação, o que o cliente pediu, combinação e um material por parte (caixa, portas, puxador, tampo). Vazio = "cliente ainda não escolheu".
- `medida_comodo`: onde, largura, altura e profundidade, sempre em milímetros (cm é só exibição).
- `foto_comodo`: arquivo fora do banco, nome aleatório, em `PPLANEJADOS_ARQUIVOS_DIR/orcamentos`.

## Rotas

- `GET /orcamentos` (busca por cliente ou código, situação, vendedor, cliente; 10 por página)
- `GET /orcamentos/opcoes`: tipos de cômodo e materiais de cada parte (dos cadastros do montador)
- `POST /orcamentos` (`cliente_id`, `endereco_id`), `GET /orcamentos/{id}`
- `POST /orcamentos/{id}/comodos`, `PATCH|DELETE /orcamentos/{id}/comodos/{comodo_id}`
- `POST /orcamentos/{id}/comodos/{comodo_id}/fotos`, `GET|DELETE /orcamentos/{id}/fotos/{foto_id}`

## Regras

- O endereço precisa ser ativo e do próprio cliente.
- Só o rascunho muda; depois de enviado, a mudança vira nova versão (409).
- Material só entra se existir nos cadastros; medida entre 1 e 100.000 mm; até 30 medidas e 20 fotos por cômodo.
- Foto só JPEG, PNG ou WebP até 5 MB, conferida pelos primeiros bytes.
- Vendedor vê só os próprios orçamentos; gerente vê todos (`ver_orcamentos`); criar e editar pede `salvar_orcamento`.
- Toda criação, alteração e remoção fica na auditoria.

## Dependências

`clientes` (cliente e endereço), `montador` (texturas, puxadores e pedras para os materiais), `auditoria`, `shared/arquivos`.
