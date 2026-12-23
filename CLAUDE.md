# pplanejados-back: regras do projeto

## Projeto

SaaS interno para uma empresa de móveis planejados: orçamentos, negociações, pedidos, clientes e obras em aberto,
mais um site estático público com portfólio, serviços em 3D e avaliações de clientes. São quatro repositórios:

| Repositório | Conteúdo |
|---|---|
| `pplanejados-back` | API Python (FastAPI), estrutura MDSC por módulo |
| `pplanejados-front-app` | Sistema interno em Vue 3 (uso dos funcionários) |
| `pplanejados-front-site` | Site estático público: portfólio, serviços em 3D e avaliações |
| `pplanejados-infra` | Docker Compose, Nginx, CI/CD e documentação de infraestrutura |

Estas regras valem para qualquer pessoa ou agente que escreva código aqui. Na dúvida, pergunte antes.

## Regra 1: branches e entrega

| Branch | Ambiente | Entra como |
|---|---|---|
| `pre-develop` | Desenvolvimento | Todo código nasce aqui: branch de feature a partir de `pre-develop` e PR de volta para ela. |
| `develop` | Staging | Só via PR `pre-develop -> develop`, com CI e testes verdes. |
| `main` | Produção | Só via PR `develop -> main`, depois de validado em staging **e** de auditoria de segurança e de código. |

- Nunca commitar direto em `develop` ou `main`, nunca usar `--force` nelas.
- Nomes: `feat/<modulo>-<descricao>`, `fix/<modulo>-<descricao>`. Urgência em produção: `hotfix/<descricao>` a partir de `main`, que depois volta para `develop` e `pre-develop`.
- O job `Fluxo de branches` do CI barra PR que pule etapa.
- Auditoria antes de `main`: rodar `/security-review` e `/code-review` no diff `main...develop`, resolver os achados e marcar o checklist do PR.

## Regra 2: organização por módulo

Tudo é organizado **pelo nome do módulo de negócio** (`clientes`, `orcamentos`, `negociacoes`, `vendas`, `montagens`, `avaliacoes`, `portfolio`...), com as subpastas dentro dele. Módulo novo é pasta nova com a mesma estrutura, no back e nos fronts com o mesmo nome.

### Estrutura MDSC deste repositório

```
app/
├── core/                 configuração, banco, segurança
├── shared/               código usado por mais de um módulo
└── modules/<modulo>/
    ├── models/           entidades do banco (SQLAlchemy)
    ├── dtos/             contratos de entrada e saída (Pydantic); nunca devolver model direto
    ├── services/         regras de negócio; não conhece HTTP
    └── controllers/      rotas: valida DTO, chama service, devolve DTO
tests/modules/<modulo>/   testes espelhando o módulo
```

- A dependência só desce: controller, service, model. Service nunca importa controller.
- **Toda função tem uma docstring de uma linha** dizendo o que faz. O `ruff` (regras `D`) barra no CI.
- Código limpo: funções curtas, nomes de domínio em português claro, sem código morto, sem comentário que repete o código.

### Comandos

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run bandit -r app -c pyproject.toml -ll
```

## Regra 3: infraestrutura

VPS na DigitalOcean (tamanho a confirmar), Docker, Nginx como proxy reverso (único serviço exposto) e PostgreSQL em rede interna.
Segredos só em variáveis de ambiente ou Docker secrets; `.env` nunca vai para o git (só `.env.example`). Detalhes em `pplanejados-infra`.

## Regra 4: UI e UX

Visual limpo e elegante, seletor de tema claro/escuro, cores e animações em inputs e botões, principalmente no hover. Detalhes em `pplanejados-front-app`.

## Regra 5: protótipo antes de tela

**Nenhuma tela é implementada sem protótipo aprovado.** Para feature com interface:

1. Plano de implementação da feature (`superpowers:brainstorming`, depois `superpowers:writing-plans`).
2. Protótipo das telas apresentado ao Pedro.
3. Aprovação explícita do Pedro.
4. Só então a implementação. O link do protótipo aprovado vai no PR.

## Regra 6: segurança

Toda mudança, de front, back ou infra, é verificada contra vazamento de dados, exploits, bypass e backdoor.

- **No código:** toda entrada validada; SQL só por ORM ou parâmetros; toda rota autenticada e com checagem de permissão; dados pessoais de clientes (nome, telefone, endereço, CPF/CNPJ) fora de logs; sem `eval`, código ofuscado ou chamada de rede sem explicação; nenhuma dependência nova sem justificativa.
- **No CI (`.github/workflows/security.yml`):** gitleaks (segredos), semgrep (SAST), trivy (vulnerabilidades e misconfig) e o auditor de dependências do repositório. Falha bloqueia o merge.
- **Dependabot (`.github/dependabot.yml`):** PRs semanais contra `pre-develop`.
- GitHub Actions sempre fixadas por SHA de commit, com a versão em comentário.
- Antes de `main`: `/security-review` obrigatório.

## Skills

| Skill | Para que | Quando usar |
|---|---|---|
| superpowers | Metodologia: brainstorming, plano, TDD, revisão | Toda feature nova. |
| impeccable | Vocabulário e revisão de design, detector de "cara de IA" | Toda tela no `pplanejados-front-app`, depois do protótipo aprovado. |
| graphify | Grafo de conhecimento do código | Antes de mexer em módulo que você não conhece. |

Instalação e cuidados: `docs/skills.md` em `pplanejados-infra`.
## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
