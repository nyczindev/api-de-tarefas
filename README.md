<p align="center"><img src="docs/banner.png" alt="API de Tarefas" width="100%"></p>

<p align="center"><a href="https://github.com/nyczindev/api-de-tarefas/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/nyczindev/api-de-tarefas/actions/workflows/tests.yml/badge.svg?branch=main"></a> <a href="https://github.com/nyczindev/api-de-tarefas/releases"><img alt="Release" src="https://img.shields.io/github/v/release/nyczindev/api-de-tarefas?label=release&color=0f766e"></a> <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a> <a href="#tecnologias"><img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-SQLite-14b8a6.svg"></a></p>

<p align="center"><strong><a href="https://github.com/nyczindev/api-de-tarefas/releases/latest">⬇ Baixar a release</a></strong> · documentação interativa em <code>/docs</code> ao rodar</p>

API REST de tarefas (to-do list) feita com **FastAPI** e **SQLite**:
criar, listar, buscar, atualizar e excluir tarefas, com validação de
dados e filtro por status. Projeto de estudos de back-end.

## Por que eu fiz

Depois de praticar Python no terminal e JavaScript no navegador, quis
entender como funciona o "outro lado": uma API que recebe requisições,
valida os dados e guarda tudo num banco. FastAPI foi a escolha porque é
direto ao ponto e gera a documentação sozinho — dá para testar tudo pelo
navegador em `/docs`.

## Funcionalidades

- ➕ `POST /tarefas` — cria uma tarefa (título, descrição, status, prioridade)
- 🎯 Filtro por prioridade na listagem (`?prioridade=alta`)
- 📋 `GET /tarefas` — lista com filtro `?status=pendente`, busca `?busca=texto`, ordenação `?ordenar=prioridade` (ou `recentes`; padrão é a ordem de criação) e paginação `?limite=20&deslocamento=0`
- 🔎 `GET /tarefas/{id}` — busca uma tarefa pelo id
- ✏️ `PUT /tarefas/{id}` — atualiza uma tarefa (todos os campos)
- 🩹 `PATCH /tarefas/{id}` — atualiza só os campos enviados
- 📊 `GET /tarefas/resumo` — total de tarefas por status e prioridade
- 🗑️ `DELETE /tarefas/{id}` — exclui uma tarefa
- ❤️ `GET /health` — health check (a API está no ar?)
- ✅ Validação com Pydantic: título obrigatório (1–120 caracteres, só
  espaços é rejeitado com `422` e espaços nas bordas são removidos),
  status e prioridade só aceitam valores conhecidos e campo
  desconhecido no JSON também é `422` (typo não passa em silêncio)
- 💾 Persistência em SQLite usando o `sqlite3` da biblioteca padrão
- 📖 Documentação interativa automática em `/docs`

## Tecnologias

- **Python 3.10+**
- **FastAPI** + **Pydantic** (validação e documentação)
- **Uvicorn** (servidor ASGI)
- **SQLite** via `sqlite3` (sem ORM, SQL direto para aprender a base)
- **pytest** + `TestClient` nos testes

## Como rodar

```bash
# 1. Clone o repositório
git clone https://github.com/nyczindev/api-de-tarefas.git
cd api-de-tarefas

# 2. (Recomendado) crie um ambiente virtual
python -m venv .venv
# Windows:  .venv\Scripts\activate
# Linux/Mac: source .venv/bin/activate

# 3. Instale as dependências (só as da API)
pip install -r requirements.txt
# Para rodar os testes, instale também as de desenvolvimento:
# pip install -r requirements-dev.txt

# 4. Suba a API
uvicorn main:app --reload
```

Com a API rodando, abra **http://127.0.0.1:8000/docs** no navegador para
ver e testar todos os endpoints. O banco `tarefas.db` é criado
automaticamente na primeira execução.

## Exemplos de requisições (curl)

Criar uma tarefa:

```bash
curl -X POST http://127.0.0.1:8000/tarefas \
  -H "Content-Type: application/json" \
  -d '{"titulo": "Estudar FastAPI", "descricao": "Terminar o CRUD", "prioridade": "alta"}'
```

Resposta (`201 Created`):

```json
{
  "titulo": "Estudar FastAPI",
  "descricao": "Terminar o CRUD",
  "status": "pendente",
  "prioridade": "alta",
  "id": 1,
  "criada_em": "2026-12-20T19:40:00+00:00"
}
```

Listar só as pendentes:

```bash
curl "http://127.0.0.1:8000/tarefas?status=pendente"
```

Marcar como concluída (atualização completa com PUT):

```bash
curl -X PUT http://127.0.0.1:8000/tarefas/1 \
  -H "Content-Type: application/json" \
  -d '{"titulo": "Estudar FastAPI", "descricao": "Terminar o CRUD", "status": "concluida", "prioridade": "alta"}'
```

Excluir:

```bash
curl -X DELETE http://127.0.0.1:8000/tarefas/1
```

Status aceitos: `pendente`, `em_andamento`, `concluida`.
Prioridades aceitas: `baixa`, `media`, `alta`.
Buscar/atualizar/excluir um id que não existe retorna `404`;
enviar dados inválidos retorna `422` com a explicação do erro.

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

Os testes usam um banco SQLite temporário (variável de ambiente
`TAREFAS_DB`), então não sujam o seu `tarefas.db`. Eles cobrem o CRUD
completo (incluindo atualização parcial com `PATCH` e `PATCH` com
`null` sendo rejeitado), os filtros por status e por prioridade, a
busca por texto (com `%`/`_` tratados como texto literal, não curinga
do `LIKE`), a ordenação por prioridade/recentes, a paginação (`limite`/`deslocamento`, inclusive os limites
inválidos), o resumo por status/prioridade (inclusive com mais de 500
tarefas), as validações (título vazio/só espaços/no limite de 120
caracteres, status inválido, campo desconhecido) e os erros 404/422.

## Estrutura do projeto

```text
api-de-tarefas/
├── main.py            # rotas da API e modelos Pydantic (FastAPI)
├── database.py        # acesso ao SQLite (criar tabela + CRUD em SQL)
├── requirements.txt       # dependências da API (produção)
├── requirements-dev.txt   # dependências de teste (pytest + httpx)
├── tests/
│   └── test_main.py       # testes com TestClient + pytest
├── docs/                  # banner e imagem de compartilhamento
├── Dockerfile             # imagem Docker da API (porta 8000)
├── .dockerignore          # arquivos que ficam fora da imagem Docker
├── .gitignore             # ignora o tarefas.db e o .venv
├── .github/workflows/     # CI: roda os testes a cada push (GitHub Actions)
├── CONTRIBUTING.md        # como contribuir
├── LICENSE                # licença MIT
└── README.md
```

## Limitações

- Sem autenticação: qualquer pessoa com acesso à API pode ver e mexer nas
  tarefas. É um projeto de estudos, não um serviço pronto para produção.
- O SQLite aguenta bem um usuário/uso leve; com muitos acessos simultâneos,
  o caminho seria um banco como PostgreSQL.
- Atualizar dá para fazer de dois jeitos: `PUT` envia a tarefa inteira
  e `PATCH` muda só os campos enviados (omitir mantém o valor; enviar
  `null` é erro `422`).

## O que eu aprendi / próximos passos

- Como uma API REST organiza recursos, verbos HTTP e códigos de status
- Validar entrada com Pydantic em vez de conferir campo por campo na mão
- SQL básico na prática: `CREATE TABLE`, `INSERT`, `SELECT`, `UPDATE`, `DELETE`
- Testar API sem subir servidor, com `TestClient` e banco temporário

Próximos passos que quero explorar: autenticação simples e conectar
esta API a um front-end (juntando com o que aprendi de
HTML/CSS/JavaScript). A paginação da listagem (`limite`/`deslocamento`)
já está pronta.

## Changelog

- **v1.2.1** (25/12/2026) — `CHANGELOG.md` padronizado com o histórico real das releases e resumo completo
- **v1.2.0** (23/12/2026) — Docker (`Dockerfile` + `.dockerignore`, API na porta 8000) e CI validando o build da imagem e rodando os testes em matriz de versões do Python.

- **v1.1.2** (22/12/2026) — campo desconhecido rejeitado com 422 e dependências de teste separadas.
- **v1.1.1** (22/12/2026) — título só com espaços e PATCH com `null` rejeitados com 422, resumo contando todas as tarefas e busca escapando curingas do LIKE
- **v1.1.0** (21/12/2026) — 🎯 Filtro por prioridade na listagem (`?prioridade=alta`)
- **v1.0.0** (21/12/2026) — primeira versão pública, com release para download.


## Rodando com Docker

```bash
docker build -t api-de-tarefas .
docker run --rm -p 8000:8000 api-de-tarefas
```

Depois abra http://127.0.0.1:8000/docs. O banco SQLite fica dentro do container e é descartado ao remover o container. O build da imagem é validado no CI a cada push.
