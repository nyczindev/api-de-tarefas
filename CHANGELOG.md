# Changelog — api-de-tarefas

Formato baseado em Keep a Changelog. Versões publicadas no GitHub Releases.

## [Unreleased]
- Ordenação da listagem: `GET /tarefas?ordenar=prioridade` (alta primeiro) ou `?ordenar=recentes`; padrão continua a ordem de criação. 25 testes.

### Planejado (não lançado)
- Autenticação simples por token (estudo)

## [1.2.1] - 2026-12-25
- `CHANGELOG.md` padronizado com o histórico real das releases e resumo do README completo.

## [1.2.0] - 2026-12-23
- Docker: `Dockerfile` (`python:3.12-slim`, porta 8000) e `.dockerignore`.
- CI validando o build da imagem e testes em matriz Python 3.10/3.12.

## [1.1.2] - 2026-12-22
- Campo desconhecido no corpo rejeitado com 422; conexão SQLite fechada ao fim de cada uso.
- `requirements-dev.txt` separado; 24 testes.

## [1.1.1] - 2026-12-22
- Título só com espaços e PATCH com `null` rejeitados com 422.
- Resumo conta todas as tarefas; busca escapa curingas do LIKE. 19 testes.

## [1.1.0] - 2026-12-21
- Filtro por prioridade na listagem (`?prioridade=alta`). 14 testes.

## [1.0.0] - 2026-12-21
- Primeira release pública com ZIP.
