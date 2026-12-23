# Auditoria

Registro de quem fez o quê, usado no histórico das telas e em Ajustes > Auditoria.

**Fase:** 0 (Fundação)

## Entidades

- `RegistroAuditoria`: autor, ação, entidade e id, dados antes e depois, data.

## Rotas

- `GET /auditoria` (só gerente)

## Regras de negócio

- Todo módulo grava pela função `registrar`; o commit fica com quem chamou.
- Dados pessoais de clientes não vão para logs de aplicação.

## Depende de

nenhuma.
