# Equipe (funcionários e equipes de montagem)

Todo mundo da empresa, do escritório, da marcenaria e das montagens, e as equipes que vão juntas montar. Só quem usa o sistema tem login (módulo `usuarios`).

**Fase:** 0 (Fundação)

## Entidades

- `Funcionario`: nome, função (`montador`, `ajudante`, `marceneiro`, `vendedor`, `gerente`, `administrativo`), telefone, equipe e, se usa o sistema, o `Usuario` ligado.
- `Equipe`: nome único, pessoas (cada pessoa em uma equipe) e líder.

## Rotas

- `GET /equipe/funcionarios`, `GET /equipe/funcionarios/{id}`, `GET /equipe/funcionarios/{id}/historico`: gerente
- `POST /equipe/funcionarios`, `PATCH /equipe/funcionarios/{id}`: gerente
- `GET /equipe/pessoas`, `GET/POST /equipe/equipes`, `PATCH /equipe/equipes/{id}`: gerente e marceneiro

## Regras de negócio

- Acesso ao sistema é opcional. Dar acesso cria o login com e-mail, perfil e senha inicial, que a pessoa troca em Meu perfil.
- `acesso: null` no PATCH tira o login. Trocar e-mail ou perfil derruba os aparelhos.
- Desativar o funcionário tira da equipe e bloqueia o login na hora.
- Só montador e ajudante ficam numa equipe de montagem.
- O sistema nunca fica sem gerente ativo.
- A auditoria guarda o que mudou; do telefone, só que mudou.

## Depende de

`usuarios`, `auditoria`. Quem usa: `montagens` (fase 6).
