# Usuários e acesso

Login, sessão por aparelho, Meu perfil e o que cada perfil pode fazer. Base copiada do decor e adaptada.

**Fase:** 0 (Fundação); primeiro acesso e avisos do login na fase 2

## Entidades

- `Usuario`: nome, e-mail único, perfil (`gerente`, `marceneiro`, `vendas`), ativo, hash da senha (Argon2), `deve_trocar_senha`, versão de token, telefone e foto.
- `SessaoUsuario`: um aparelho com a conta aberta. Guarda só o resumo do navegador ("Chrome no Windows"), nunca o User-Agent inteiro nem o IP.

## Rotas

- `POST /auth/login`, `/auth/refresh`, `/auth/logout`, `GET /auth/me` (traz `acoes`, a lista do que o perfil pode fazer), `POST /auth/senha`
- `GET/PATCH /perfil`, `GET/PUT/DELETE /perfil/foto`, `GET /perfil/aparelhos`, `DELETE /perfil/aparelhos/{id}`, `POST /perfil/aparelhos/sair-dos-outros`, `GET /perfil/historico`
- `GET /usuarios`, `POST /usuarios/{id}/senha` (só gerente). Criar login, trocar perfil e desativar ficam em `equipe`.

## Regras de negócio

- Permissão é por ação, numa matriz única em `app/shared/permissoes.py`; a rota pede `exigir(Acao.X)`, nunca um perfil solto.
- Login bloqueado por 15 min depois de 5 erros por e-mail e IP. Senha errada e usuário inexistente gastam o mesmo tempo e têm a mesma resposta. O 401 traz `X-Tentativas-Restantes` e o 429 traz `Retry-After` (segundos), para a tela de login avisar.
- Senha com 10 a 128 caracteres, letras e números.
- Senha criada pelo gerente (Equipe ou redefinir) marca `deve_trocar_senha`; a tela de login pede uma senha própria antes de entrar. Trocar a própria senha desmarca. O primeiro gerente, criado pelo terminal, já escolhe a sua.
- Token de acesso de 15 min; refresh de 7 dias em cookie httpOnly, `SameSite=Strict`, ligado ao aparelho (`sid`).
- Logout tira só o aparelho atual. Trocar a própria senha tira os outros aparelhos.
- O gerente redefinir a senha, trocar o perfil ou desativar a pessoa derruba todos os aparelhos dela.
- O sistema nunca fica sem gerente ativo.
- Primeiro gerente pelo terminal: `python -m app.cli criar-gerente --email ... --nome ...`.

## Depende de

`core/security`, `auditoria`, `shared/arquivos`, `shared/permissoes`.
