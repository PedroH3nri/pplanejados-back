# Módulo compras

**Para que serve:** pedidos de compra aos fornecedores, para controlar o que está a caminho, e as sugestões de compra separadas por fornecedor.

**Milestone:** App interno, fase 5 (Inventário).

## Entidades

- `pedido_compra`: código `PC-AAAA-NNN`, fornecedor, data do pedido, entrega prevista, frete, observações, encerramento com motivo.
- `pedido_compra_item`: produto, quantidade, custo previsto (opcional).

## Rotas

- `GET /compras/pedidos?fornecedor_id=&situacao=&busca=` (10 por página), `GET /compras/pedidos/{id}`, `GET /compras/resumo`, `GET /compras/sugestoes`, `GET /compras/fornecedores`: `ver_inventario`.
- `POST /compras/pedidos`, `POST /compras/pedidos/{id}/entrega` (nova data com motivo), `POST /compras/pedidos/{id}/encerramento`: `editar_inventario` (gerente e marceneiro).

## Regras

- O custo real vem da nota quando a mercadoria chega; a nota pode apontar o pedido (mesmo fornecedor, pedido aberto).
- Situação calculada: `recebido` (tudo chegou, ou encerrado com algo recebido), `cancelado` (encerrado sem nada recebido), `atrasado` (passou da entrega prevista), `parcial`, `aguardando`.
- O mesmo produto não aparece duas vezes no pedido; entrega prevista não vem antes do pedido.
- Sugestão de compra: produtos com livre (saldo − reservado) abaixo do mínimo. Sugerido = 2 × mínimo − livre − o que já está a caminho, arredondado para cima (metro com uma casa). Agrupado pelo fornecedor de costume (o da última nota, ou o primeiro vinculado), com total estimado pelo custo médio e quanto falta para o pedido mínimo.
- `GET /compras/fornecedores`: comprado no ano (notas não estornadas), última nota e pedidos em aberto de cada fornecedor.
- Toda criação, remarcação e encerramento fica na auditoria.

## Dependências

`fornecedores`, `catalogo`, `estoque` (notas), `auditoria`, `usuarios`.
