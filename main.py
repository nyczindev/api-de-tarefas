"""API REST de tarefas com FastAPI + SQLite.

Rodar localmente:
    uvicorn main:app --reload

Depois abra http://127.0.0.1:8000/docs para testar pelo navegador
(documentação automática gerada pelo FastAPI).
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from enum import Enum

from fastapi import FastAPI, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

import database


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Roda uma vez quando a API sobe: garante que a tabela existe.
    database.criar_tabela()
    yield


app = FastAPI(
    title="API de Tarefas",
    description="CRUD de tarefas com FastAPI e SQLite. Projeto de estudos.",
    version="1.1.0",
    lifespan=lifespan,
)


class StatusTarefa(str, Enum):
    pendente = "pendente"
    em_andamento = "em_andamento"
    concluida = "concluida"


class Prioridade(str, Enum):
    baixa = "baixa"
    media = "media"
    alta = "alta"


class Ordenacao(str, Enum):
    criacao = "criacao"
    prioridade = "prioridade"
    recentes = "recentes"


class TarefaEntrada(BaseModel):
    """Dados que o cliente envia ao criar/atualizar uma tarefa."""

    # Campo desconhecido é erro (422), não silêncio: um cliente que
    # envia "prioridadee" (typo) precisa saber que nada foi gravado
    # daquele campo, em vez de receber 201 achando que funcionou.
    model_config = ConfigDict(extra="forbid")

    titulo: str = Field(min_length=1, max_length=120, examples=["Estudar FastAPI"])
    descricao: str = Field(default="", max_length=500)
    status: StatusTarefa = StatusTarefa.pendente
    prioridade: Prioridade = Prioridade.media

    @field_validator("titulo")
    @classmethod
    def titulo_nao_pode_ser_so_espacos(cls, valor: str) -> str:
        # "   " tem tamanho >= 1, mas viraria título vazio depois do strip.
        limpo = valor.strip()
        if not limpo:
            raise ValueError("O título não pode ser só espaços.")
        return limpo


class TarefaAtualizacaoParcial(BaseModel):
    """Campos opcionais para atualizar só parte da tarefa (PATCH).

    Omitir um campo significa "manter o valor atual". Enviar o campo
    com ``null`` é erro de validação (422): sem isso, ``{"titulo": null}``
    gravava o texto "None" e ``{"status": null}`` derrubava a rota (500).
    Campo desconhecido também é 422 (``extra="forbid"``), igual ao POST.
    """

    model_config = ConfigDict(extra="forbid")

    titulo: str | None = Field(default=None, min_length=1, max_length=120)
    descricao: str | None = Field(default=None, max_length=500)
    status: StatusTarefa | None = None
    prioridade: Prioridade | None = None

    @field_validator("titulo", "descricao", "status", "prioridade", mode="before")
    @classmethod
    def null_explicito_e_rejeitado(cls, valor):
        # O validador não roda para campo omitido (default), só para
        # valor enviado: aqui, None só pode ser null explícito no JSON.
        if valor is None:
            raise ValueError(
                "Campo não pode ser null; omita o campo para manter o valor atual."
            )
        return valor

    @field_validator("titulo")
    @classmethod
    def titulo_nao_pode_ser_so_espacos(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        limpo = valor.strip()
        if not limpo:
            raise ValueError("O título não pode ser só espaços.")
        return limpo


class TarefaSaida(TarefaEntrada):
    """Dados que a API devolve (inclui id e data de criação)."""

    id: int
    criada_em: str


@app.get("/health", tags=["sistema"])
def health_check() -> dict:
    """Verifica se a API está no ar."""
    return {"status": "ok"}


@app.post(
    "/tarefas",
    response_model=TarefaSaida,
    status_code=status.HTTP_201_CREATED,
    tags=["tarefas"],
)
def criar_tarefa(dados: TarefaEntrada) -> dict:
    return database.criar_tarefa(
        titulo=dados.titulo.strip(),
        descricao=dados.descricao.strip(),
        status=dados.status.value,
        prioridade=dados.prioridade.value,
    )


@app.get("/tarefas", response_model=list[TarefaSaida], tags=["tarefas"])
def listar_tarefas(
    status_filtro: StatusTarefa | None = Query(
        default=None,
        alias="status",
        description="Filtra por status: pendente, em_andamento ou concluida",
    ),
    prioridade_filtro: Prioridade | None = Query(
        default=None,
        alias="prioridade",
        description="Filtra por prioridade: baixa, media ou alta",
    ),
    busca: str | None = Query(
        default=None, description="Busca texto no título ou na descrição"
    ),
    ordenar: Ordenacao = Query(
        default=Ordenacao.criacao,
        description="Ordem: criacao (padrão), prioridade (alta primeiro) ou recentes",
    ),
    limite: int = Query(default=100, ge=1, le=500, description="Máximo de itens"),
    deslocamento: int = Query(default=0, ge=0, description="Itens a pular (paginação)"),
) -> list[dict]:
    return database.listar_tarefas(
        status=status_filtro.value if status_filtro else None,
        prioridade=prioridade_filtro.value if prioridade_filtro else None,
        busca=busca.strip() if busca and busca.strip() else None,
        ordenar=ordenar.value,
        limite=limite,
        deslocamento=deslocamento,
    )


@app.get("/tarefas/resumo", tags=["tarefas"])
def resumo_tarefas() -> dict:
    """Conta tarefas por status e prioridade (visão rápida da lista).

    A contagem é feita no banco (COUNT/GROUP BY), sem limite de itens:
    listar até 500 e contar em Python mentia acima de 500 tarefas.
    """
    contagem = database.resumo()
    # Garante todas as chaves mesmo quando um status/prioridade tem 0.
    por_status = {item.value: 0 for item in StatusTarefa}
    por_status.update(contagem["por_status"])
    por_prioridade = {item.value: 0 for item in Prioridade}
    por_prioridade.update(contagem["por_prioridade"])
    return {
        "total": contagem["total"],
        "por_status": por_status,
        "por_prioridade": por_prioridade,
    }


@app.get("/tarefas/{tarefa_id}", response_model=TarefaSaida, tags=["tarefas"])
def buscar_tarefa(tarefa_id: int) -> dict:
    tarefa = database.buscar_tarefa(tarefa_id)
    if tarefa is None:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")
    return tarefa


@app.put("/tarefas/{tarefa_id}", response_model=TarefaSaida, tags=["tarefas"])
def atualizar_tarefa(tarefa_id: int, dados: TarefaEntrada) -> dict:
    tarefa = database.atualizar_tarefa(
        tarefa_id=tarefa_id,
        titulo=dados.titulo.strip(),
        descricao=dados.descricao.strip(),
        status=dados.status.value,
        prioridade=dados.prioridade.value,
    )
    if tarefa is None:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")
    return tarefa


@app.delete(
    "/tarefas/{tarefa_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["tarefas"],
)
def excluir_tarefa(tarefa_id: int) -> Response:
    if not database.excluir_tarefa(tarefa_id):
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.patch("/tarefas/{tarefa_id}", response_model=TarefaSaida, tags=["tarefas"])
def atualizar_tarefa_parcialmente(
    tarefa_id: int, dados: TarefaAtualizacaoParcial
) -> dict:
    """Atualiza só os campos enviados, mantendo os demais como estão."""
    atual = database.buscar_tarefa(tarefa_id)
    if atual is None:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada.")
    alteracoes = dados.model_dump(exclude_unset=True)
    if not alteracoes:
        return atual
    mesclado = {**atual, **alteracoes}
    tarefa = database.atualizar_tarefa(
        tarefa_id=tarefa_id,
        titulo=str(mesclado["titulo"]).strip(),
        descricao=str(mesclado["descricao"]).strip(),
        status=mesclado["status"].value
        if isinstance(mesclado["status"], StatusTarefa)
        else mesclado["status"],
        prioridade=mesclado["prioridade"].value
        if isinstance(mesclado["prioridade"], Prioridade)
        else mesclado["prioridade"],
    )
    return tarefa
