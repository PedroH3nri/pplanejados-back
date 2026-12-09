# Módulo portfolio

**Para que serve:** a galeria do site. Cada projeto nasce de uma montagem entregue e usa as fotos dela.

**Milestone:** App interno, fase 7 (Montagens, avaliações e portfólio).

## Entidades

- `projeto_portfolio`: montagem de origem, título, ambiente (Cozinhas, Dormitórios, Salas, Gourmet, Closets, Banheiros, Escritórios, Lavanderias, Outros), estilo (Natural & acolhedor, Urbano & marcante, Leve & essencial), descrição, fotos escolhidas em ordem (a primeira é a capa) e data de publicação (vazia = rascunho).

## Rotas

- `GET /portfolio` (12 por página), `GET /portfolio/montagens/{id}/fotos/{foto_id}`: `ver_site` (gerente, marceneiro e vendas).
- `GET /portfolio/opcoes`, `POST /portfolio`, `PUT /portfolio/{id}`, `POST /portfolio/{id}/publicar`, `POST /portfolio/{id}/tirar`: `gerir_site` (gerente e vendas).
- `GET /publico/portfolio?ambiente=`, `GET /publico/portfolio/{id}`, `GET /publico/portfolio/{id}/fotos/{foto_id}`: site público, só leitura.

## Regras

- Projeto só de montagem entregue, com fotos dela, sem repetir (até 20).
- Publicar exige pelo menos uma foto; projeto publicado não fica sem foto ao editar.
- Foto removida da montagem some do projeto e do site.
- O site não recebe cliente, endereço nem a montagem.
- Toda mudança fica na auditoria.

## Dependências

`montagens`, `auditoria`, `usuarios`.
