# Módulo montagens

**Para que serve:** acompanhar a montagem na casa do cliente, da entrega dos móveis até a vistoria. Abre sozinha quando a ordem de produção chega a "Pronto para entrega". Daqui sai o pedido de avaliação e as fotos que o portfólio do site usa.

**Milestone:** App interno, fase 7 (Montagens, avaliações e portfólio).

## Entidades

- `montagem`: código MT-AAAA-NNN, ordem de produção (uma montagem por ordem), venda, passo 0 a 4 (Entrega, Montagem, Ajustes, Vistoria, Entregue), equipe, próximo compromisso (dia e observação), data de conclusão de cada passo e da entrega.
- `foto_montagem`: foto da montagem (até 40), guardada com nome aleatório em `montagens/`.

## Rotas

- `GET /montagens?entregues=` (10 por página), `GET /montagens/{id}`, `GET /montagens/{id}/fotos/{foto_id}`: `ver_montagens` (gerente, marceneiro e vendas; o vendedor só vê as das suas vendas).
- `POST /montagens/{id}/avancar`, `PUT /montagens/{id}/agenda`, `POST /montagens/{id}/fotos`, `DELETE /montagens/{id}/fotos/{foto_id}`: `editar_montagens` (gerente e marceneiro).
- `POST /montagens/{id}/avaliacao`: `pedir_avaliacao` (gerente e vendas). Gera o link (módulo `avaliacoes`) e devolve a conversa do WhatsApp já com a mensagem.

## Regras

- A montagem nasce quando a ordem conclui a etapa Embalagem; a migração abre as das ordens que já estavam prontas.
- Concluir um passo guarda a data, limpa o próximo compromisso e, no último, marca a montagem como entregue.
- Pendência = tampo de pedra da ordem que a marmoraria ainda não instalou.
- Próximo compromisso com data passada marca a montagem como atrasada.
- Equipe vem de `equipe` (só equipes ativas). O cartão mostra o primeiro nome de cada pessoa.
- Foto é conferida pelos primeiros bytes (JPEG, PNG, WebP, até 5 MB). Remover só desativa e a tira dos projetos do portfólio.
- Avaliação só para montagem entregue.
- Toda mudança fica na auditoria.

## Dependências

`producao` (ordem, marmoraria), `vendas`, `orcamentos` (bairro do endereço), `equipe`, `avaliacoes`, `clientes`, `auditoria`, `usuarios`.
