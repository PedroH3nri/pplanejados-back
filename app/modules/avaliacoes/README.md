# Módulo avaliacoes

**Para que serve:** pedir a avaliação ao cliente depois da montagem, receber a resposta por um link privado, aprovar o que vai para o site e entregar ao site só o que o cliente autorizou.

**Milestone:** App interno, fase 7 (Montagens, avaliações e portfólio).

## Entidades

- `avaliacao`: uma por montagem. Situação (`aguardando`, `aprovar`, `publicada`, `arquivada`), hash SHA-256 do token do link, envio, validade (30 dias), quantas vezes foi enviado, nota (1 a 5), texto, autorização para publicar, nome público (primeiro nome e inicial do sobrenome, ou o nome da empresa), bairro, quando respondeu, quem moderou e quando.

## Rotas

- `GET /avaliacoes?situacao=` (10 por página), `GET /avaliacoes/resumo`, `GET /avaliacoes/{id}/foto`: `ver_site` (gerente, marceneiro e vendas).
- `POST /avaliacoes/{id}/aprovar`, `POST /avaliacoes/{id}/arquivar`: `gerir_site` (gerente e vendas).
- `GET /avaliacoes/link/{token}`, `POST /avaliacoes/link/{token}`: sem login; o token de uso único é a chave.
- `GET /publico/avaliacoes`, `GET /publico/avaliacoes/{id}/foto`: site público, só leitura (no domínio do site, `/api/publico/`).

## Regras

- O link é gerado em `POST /montagens/{id}/avaliacao`: 32 bytes aleatórios; o banco guarda só o hash. Pedir de novo troca o token (o antigo deixa de valer) e renova os 30 dias. Depois da resposta não dá para pedir de novo.
- O link vale uma vez: a resposta apaga o hash e a avaliação vai para "Para aprovar".
- Só publica com a autorização do cliente. Arquivar tira do site.
- O site recebe nome público, bairro, nota, texto, ambientes e se há foto (a primeira foto da montagem). Nada de telefone, documento ou endereço.
- A resposta do cliente vai para a auditoria sem o token e sem o texto.

## Dependências

`montagens`, `clientes`, `auditoria`, `usuarios`. Configuração `PPLANEJADOS_APP_URL` monta o link.
