# Módulo producao

**Para que serve:** a Fábrica. Leva a venda para a marcenaria própria como ordem de produção (OP), reserva as chapas e os retalhos do estoque, acompanha as etapas até "Pronto para entrega", dá baixa no corte e guarda as sobras como retalho. Os tampos de pedra viram pedidos para a marmoraria parceira.

**Milestone:** App interno, fase 6 (Fábrica).

## Entidades

- `ordem_producao`: código OP-AAAA-NNNN, venda (uma OP por venda), etapa 0 a 6 (Separar material, Corte, Fita de borda, Usinagem, Pré-montagem, Embalagem, Pronto para entrega), horas e peças estimadas, entrega prevista (hoje + prazo do orçamento no envio), móveis, chapas a comprar e o pedido de cálculo de cada móvel guardado no envio (o plano não muda depois), data de conclusão.
- `reserva_ordem`: chapa (produto) ou retalho reservado pela ordem, quantidade e quando foi baixado.
- `pedido_marmoraria`: código MAR-AAAA-NNN, ordem, título (móvel · tampo), quantidade, pedido do tampo (medidas, borda, rodabanca, recortes, notas) e etapa 0 a 4 (Projeto enviado, Gabarito na obra, Em produção, Instalação, Instalado).

## Rotas

- `GET /producao/ordens?prontas=` (10 por página), `GET /producao/ordens/{id}`, `GET /producao/ordens/{id}/plano`, `GET /producao/resumo`, `GET /producao/marmoraria?instalados=` (10 por página): `ver_producao` (gerente, marceneiro e vendas; o vendedor só vê as ordens das suas vendas).
- `GET /producao/liberadas`, `POST /producao/ordens?venda_id=`, `POST /producao/ordens/{id}/avancar`, `POST /producao/marmoraria/{id}/avancar`: `editar_producao` (gerente e marceneiro).

## Regras

- Só vai para a marcenaria a venda com a entrada paga (ao menos uma parcela recebida), uma única vez, e com móveis do montador no orçamento.
- No envio, cada móvel é recalculado com o estoque livre de agora (chapas e retalhos), descontando o que os móveis anteriores da mesma ordem já reservaram. Chapa do estoque soma no `reservado` do produto (linha travada); retalho passa a `reservado`. O que falta vai para "chapas a comprar".
- Ao concluir a etapa Corte: baixa (`movimento_estoque` tipo `baixa`, referência = OP) de cada chapa reservada, reservado volta a zero, retalhos usados viram `usado` e as sobras de 300 × 200 mm ou mais viram retalhos livres R-NNNN.
- O plano (`/plano`) traz por móvel peças, plano de corte, ferragens, etapas, etiquetas e plano de montagem, sem custo nem preço.
- Ao chegar em "Pronto para entrega", abre a montagem (módulo `montagens`).
- Horas na fila = horas da ordem proporcionais às etapas que faltam.
- Toda criação e avanço fica na auditoria.

## Dependências

`vendas`, `orcamentos` (móveis salvos no orçamento), `montador` (cálculo, etiquetas, montagem, pedido de pedra), `estoque`, `catalogo`, `clientes` (quem vê todas as carteiras), `montagens`, `auditoria`, `usuarios`.
