# Módulo agenda

**Para que serve:** a agenda da equipe. Visitas (medição, visita, projeto, montagem, entrega, outro) ficam salvas no sistema, que é a fonte da verdade, com responsável, endereço, duração, lembrete, situação e o relato do que foi feito. A agenda também mostra os próximos passos das montagens, por dia.

**Milestone:** App interno, fase 8 (Painel, relatórios, agenda e ajustes).

## Entidades

- `Visita`: cliente, endereço (opcional, do mesmo cliente), responsável, tipo, início (com fuso, guardado em UTC), duração (15 a 720 min), lembrete (30, 60 ou 90 min, ou sem), situação (`agendada`, `confirmada`, `feita`, `faltou`, `cancelada`), relato, quem e quando encerrou.
- `Orcamento.visita_id`: orçamento aberto naquela visita (opcional).

## Rotas

| Rota | Ação | O que faz |
|---|---|---|
| `GET /agenda?de&ate` | `ver_agenda` | pessoas ativas, visitas e montagens do período (até 42 dias). |
| `POST /agenda/visitas` | `agendar` | marca visita. |
| `GET /agenda/visitas/{id}` | `ver_agenda` | detalhe: endereço, relato, link do WhatsApp, orçamentos ligados. |
| `PATCH /agenda/visitas/{id}` | `agendar` | remarca (horário, duração, responsável, lembrete). |
| `POST /agenda/visitas/{id}/confirmar` · `/feita` · `/faltou` · `/cancelar` | `agendar` | muda a situação; `feita` exige relato. |
| `DELETE /agenda/visitas/{id}/orcamentos/{orc}` | `agendar` | "Não é desta visita": desliga o orçamento. |

## Regras

- Gerente vê e marca para qualquer um. Vendedor marca só para si; visita dos outros aparece só como "ocupado", sem cliente nem endereço, e o detalhe dá 404. Marceneiro vê a agenda, não marca.
- Cliente só de quem pode ver o cliente (mesma regra da carteira).
- Não marca em dia passado nem em cima de outra visita aberta do mesmo responsável (409).
- Remarcar uma visita com falta, ou mudar o horário, volta para `agendada`. Feita ou cancelada não muda mais.
- Feita grava o relato também no histórico da negociação aberta mais recente do cliente (interação "visita").
- Orçamento novo do cliente se liga sozinho à visita de hoje que já começou ou começa em até 1 h (prefere o mesmo endereço, depois a mais próxima do horário). Pode vir com `visita_id` escolhido, que precisa ser do mesmo cliente.
- Auditoria registra criar, remarcar e mudanças de situação, sem o relato. Nada de dados do cliente em log.

## Pendências

- Cópia no Google Agenda de cada funcionário (OAuth por pessoa): precisa das credenciais do Google da empresa.
- Aviso do lembrete (sino e celular) e "+ Fotos" na visita.

## Dependências

`clientes`, `usuarios`, `negociacoes` (histórico), `orcamentos` (ligação), `montagens` (passos na agenda), `auditoria`.
