# Negociações (funil)

Oportunidades de venda no quadro de 6 etapas: Possível cliente, Medição, Projeto 3D, Proposta enviada, Ganho e Perdido.

**Fase:** 1 (Clientes e negociação)

## Entidades

- `Negociacao`: cliente, vendedor, etapa, ambientes, valor estimado, código e mensagem do configurador (`CFG-XXXX`), motivo da perda e `etapa_maxima` (posição mais avançada que já alcançou, de 0 Possível cliente a 4 Ganho; Perdido não muda). É a base do funil de conversão do painel.
- `Interacao`: histórico da negociação (WhatsApp, ligação, visita, e-mail, mudança de etapa e registros do sistema) com o próximo retorno combinado.

## Rotas (ação `negociar`: gerente e vendas)

- `GET /negociacoes` (busca, filtro por vendedor e `vista`: `andamento`, `ganhas` ou `perdidas`; sem vista, abertas e encerradas dos últimos 30 dias; cada card traz `etapa_desde`), `GET /negociacoes/{id}`
- `POST /negociacoes`: novo possível cliente, com cliente existente ou novo
- `POST /negociacoes/configurador/ler` e `POST /negociacoes/configurador`: lê a mensagem colada do WhatsApp e cria cliente e negociação
- `PATCH /negociacoes/{id}`, `POST /negociacoes/{id}/etapa`, `POST /negociacoes/{id}/interacoes`

## Regras de negócio

- Vendedor só vê as próprias negociações; gerente vê todas e filtra por vendedor.
- Ganho só a partir de Proposta enviada, e venda fechada não volta no funil. Na fase 3, Ganho passa a abrir "Fechar venda".
- Perdido exige motivo (preço, outra empresa, prazo, desistiu, sem resposta); reabrir limpa o motivo.
- O mesmo código CFG não vira duas negociações; o pedido reaproveita o cliente com o mesmo telefone.
- Ganhas e perdidas ficam no quadro por 30 dias. Etiqueta do card: retorno atrasado ou para hoje (dia de Brasília).
- O site não manda nada ao sistema: a equipe cola a mensagem que o cliente enviou no WhatsApp.
