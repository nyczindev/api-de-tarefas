"""Acesso ao banco de dados SQLite (módulo sqlite3 da biblioteca padrão).

As funções aqui cuidam só do banco: criar a tabela e fazer o CRUD.
Quem valida os dados e responde HTTP é o main.py (FastAPI).
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

# Dá para trocar o arquivo do banco pela variável de ambiente TAREFAS_DB
# (os testes usam isso para apontar para um banco temporário).
CAMINHO_PADRAO = "tarefas.db"


def caminho_do_banco() -> str:
    return os.environ.get("TAREFAS_DB", CAMINHO_PADRAO)


@contextmanager
def conectar():
    """Abre a conexão, faz commit/rollback e FECHA no fim do ``with``.

    Usar a conexão direto no ``with`` (``with sqlite3.connect(...)``)
    só faz commit/rollback: o context manager dela não fecha a
    conexão. Aqui o fechamento é explícito, mesmo se der erro.
    """
    conexao = sqlite3.connect(caminho_do_banco())
    conexao.row_factory = sqlite3.Row  # permite acessar colunas pelo nome
    try:
        yield conexao
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    finally:
        conexao.close()


def criar_tabela() -> None:
    """Cria a tabela de tarefas se ela ainda não existir."""
    with conectar() as conexao:
        conexao.execute(
            """
            CREATE TABLE IF NOT EXISTS tarefas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                descricao TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pendente',
                prioridade TEXT NOT NULL DEFAULT 'media',
                criada_em TEXT NOT NULL
            )
            """
        )


def _linha_para_dict(linha: sqlite3.Row) -> dict:
    return dict(linha)


def criar_tarefa(titulo: str, descricao: str, status: str, prioridade: str) -> dict:
    criar_tabela()
    criada_em = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with conectar() as conexao:
        cursor = conexao.execute(
            "INSERT INTO tarefas (titulo, descricao, status, prioridade, criada_em) "
            "VALUES (?, ?, ?, ?, ?)",
            (titulo, descricao, status, prioridade, criada_em),
        )
        novo_id = cursor.lastrowid
    return buscar_tarefa(novo_id)


def listar_tarefas(
    status: str | None = None,
    prioridade: str | None = None,
    busca: str | None = None,
    ordenar: str = "criacao",
    limite: int = 100,
    deslocamento: int = 0,
) -> list[dict]:
    """Lista tarefas com filtro de status, busca no título/descrição e paginação."""
    criar_tabela()
    condicoes: list[str] = []
    parametros: list = []
    if status:
        condicoes.append("status = ?")
        parametros.append(status)
    if prioridade:
        condicoes.append("prioridade = ?")
        parametros.append(prioridade)
    if busca:
        # %, _ e \ são curingas do LIKE: escapar para a busca ser texto
        # literal (buscar "%" só acha quem tem % no título/descrição).
        escapado = (
            busca.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        condicoes.append(
            "(titulo LIKE ? ESCAPE '\\' OR descricao LIKE ? ESCAPE '\\')"
        )
        termo = f"%{escapado}%"
        parametros.extend([termo, termo])
    onde = f"WHERE {' AND '.join(condicoes)}" if condicoes else ""
    # Lista fechada de ordenações (nunca texto vindo do cliente no SQL):
    # prioridade coloca alta > media > baixa, desempate pela criação.
    ordenacoes = {
        "criacao": "id",
        "recentes": "id DESC",
        "prioridade": (
            "CASE prioridade WHEN 'alta' THEN 0 WHEN 'media' THEN 1 "
            "ELSE 2 END, id"
        ),
    }
    ordem = ordenacoes.get(ordenar, "id")
    with conectar() as conexao:
        linhas = conexao.execute(
            f"SELECT * FROM tarefas {onde} ORDER BY {ordem} LIMIT ? OFFSET ?",
            (*parametros, limite, deslocamento),
        ).fetchall()
    return [_linha_para_dict(linha) for linha in linhas]


def resumo() -> dict:
    """Conta TODAS as tarefas por status e prioridade, direto no SQL.

    Usa COUNT(*) + GROUP BY em vez de listar itens e contar em Python,
    então o total continua certo mesmo com mais de 500 tarefas.
    """
    criar_tabela()
    with conectar() as conexao:
        total = conexao.execute("SELECT COUNT(*) FROM tarefas").fetchone()[0]
        por_status = {
            linha["status"]: linha["quantidade"]
            for linha in conexao.execute(
                "SELECT status, COUNT(*) AS quantidade "
                "FROM tarefas GROUP BY status"
            )
        }
        por_prioridade = {
            linha["prioridade"]: linha["quantidade"]
            for linha in conexao.execute(
                "SELECT prioridade, COUNT(*) AS quantidade "
                "FROM tarefas GROUP BY prioridade"
            )
        }
    return {"total": total, "por_status": por_status, "por_prioridade": por_prioridade}


def buscar_tarefa(tarefa_id: int) -> dict | None:
    criar_tabela()
    with conectar() as conexao:
        linha = conexao.execute(
            "SELECT * FROM tarefas WHERE id = ?", (tarefa_id,)
        ).fetchone()
    return _linha_para_dict(linha) if linha else None


def atualizar_tarefa(
    tarefa_id: int, titulo: str, descricao: str, status: str, prioridade: str
) -> dict | None:
    criar_tabela()
    with conectar() as conexao:
        cursor = conexao.execute(
            "UPDATE tarefas SET titulo = ?, descricao = ?, status = ?, prioridade = ? "
            "WHERE id = ?",
            (titulo, descricao, status, prioridade, tarefa_id),
        )
        if cursor.rowcount == 0:
            return None
    return buscar_tarefa(tarefa_id)


def excluir_tarefa(tarefa_id: int) -> bool:
    """Retorna True se excluiu algo, False se o id não existia."""
    criar_tabela()
    with conectar() as conexao:
        cursor = conexao.execute("DELETE FROM tarefas WHERE id = ?", (tarefa_id,))
        return cursor.rowcount > 0
