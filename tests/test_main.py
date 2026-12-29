"""Testes da API usando o TestClient do FastAPI.

Rodar a partir da raiz do projeto:
    python -m pytest -v
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture()
def cliente(tmp_path, monkeypatch):
    """Cliente de teste com banco SQLite temporário e isolado por teste."""
    banco = tmp_path / "tarefas-teste.db"
    monkeypatch.setenv("TAREFAS_DB", str(banco))
    # Importa depois de definir a variável de ambiente
    from main import app

    with TestClient(app) as cliente_teste:
        yield cliente_teste


def test_health_check(cliente):
    resposta = cliente.get("/health")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


def test_criar_e_buscar_tarefa(cliente):
    resposta = cliente.post(
        "/tarefas",
        json={"titulo": "Estudar FastAPI", "prioridade": "alta"},
    )
    assert resposta.status_code == 201
    criada = resposta.json()
    assert criada["titulo"] == "Estudar FastAPI"
    assert criada["status"] == "pendente"  # valor padrão
    assert criada["id"] >= 1

    busca = cliente.get(f"/tarefas/{criada['id']}")
    assert busca.status_code == 200
    assert busca.json()["titulo"] == "Estudar FastAPI"


def test_titulo_vazio_e_rejeitado(cliente):
    resposta = cliente.post("/tarefas", json={"titulo": ""})
    assert resposta.status_code == 422  # erro de validação do Pydantic


def test_titulo_so_com_espacos_e_rejeitado(cliente):
    # "   " passa no min_length=1, mas não é um título de verdade.
    assert cliente.post("/tarefas", json={"titulo": "   "}).status_code == 422
    criada = cliente.post("/tarefas", json={"titulo": "Válida"}).json()
    resposta = cliente.patch(f"/tarefas/{criada['id']}", json={"titulo": "  "})
    assert resposta.status_code == 422
    # A tarefa original continua intacta depois da tentativa inválida.
    assert cliente.get(f"/tarefas/{criada['id']}").json()["titulo"] == "Válida"


def test_titulo_com_espacos_nas_bordas_e_normalizado(cliente):
    resposta = cliente.post("/tarefas", json={"titulo": "  Estudar FastAPI  "})
    assert resposta.status_code == 201
    assert resposta.json()["titulo"] == "Estudar FastAPI"


def test_status_invalido_e_rejeitado(cliente):
    resposta = cliente.post(
        "/tarefas", json={"titulo": "Teste", "status": "quase-la"}
    )
    assert resposta.status_code == 422


def test_listar_e_filtrar_por_status(cliente):
    cliente.post("/tarefas", json={"titulo": "Tarefa A"})
    cliente.post(
        "/tarefas", json={"titulo": "Tarefa B", "status": "concluida"}
    )

    todas = cliente.get("/tarefas")
    assert todas.status_code == 200
    assert len(todas.json()) == 2

    concluidas = cliente.get("/tarefas", params={"status": "concluida"})
    assert len(concluidas.json()) == 1
    assert concluidas.json()[0]["titulo"] == "Tarefa B"


def test_atualizar_tarefa(cliente):
    criada = cliente.post("/tarefas", json={"titulo": "Antes"}).json()
    resposta = cliente.put(
        f"/tarefas/{criada['id']}",
        json={"titulo": "Depois", "status": "em_andamento"},
    )
    assert resposta.status_code == 200
    assert resposta.json()["titulo"] == "Depois"
    assert resposta.json()["status"] == "em_andamento"


def test_excluir_tarefa(cliente):
    criada = cliente.post("/tarefas", json={"titulo": "Apagar depois"}).json()
    resposta = cliente.delete(f"/tarefas/{criada['id']}")
    assert resposta.status_code == 204
    assert cliente.get(f"/tarefas/{criada['id']}").status_code == 404


def test_tarefa_inexistente_retorna_404(cliente):
    assert cliente.get("/tarefas/99999").status_code == 404
    assert cliente.delete("/tarefas/99999").status_code == 404


def test_atualizar_parcialmente_com_patch(cliente):
    criada = cliente.post(
        "/tarefas", json={"titulo": "Original", "descricao": "manter", "prioridade": "alta"}
    ).json()
    resposta = cliente.patch(
        f"/tarefas/{criada['id']}", json={"status": "concluida"}
    )
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["status"] == "concluida"
    assert corpo["titulo"] == "Original"  # campo não enviado continua igual
    assert corpo["descricao"] == "manter"
    assert corpo["prioridade"] == "alta"


def test_patch_tarefa_inexistente_retorna_404(cliente):
    assert cliente.patch("/tarefas/99999", json={"status": "concluida"}).status_code == 404


def test_buscar_tarefas_por_texto(cliente):
    cliente.post("/tarefas", json={"titulo": "Estudar FastAPI"})
    cliente.post("/tarefas", json={"titulo": "Comprar café", "descricao": "para estudar"})
    cliente.post("/tarefas", json={"titulo": "Treinar"})
    resposta = cliente.get("/tarefas", params={"busca": "estudar"})
    titulos = [item["titulo"] for item in resposta.json()]
    assert titulos == ["Estudar FastAPI", "Comprar café"]


def test_paginacao_da_listagem(cliente):
    for numero in range(5):
        cliente.post("/tarefas", json={"titulo": f"Tarefa {numero}"})
    primeira = cliente.get("/tarefas", params={"limite": 2}).json()
    segunda = cliente.get("/tarefas", params={"limite": 2, "deslocamento": 2}).json()
    assert [item["titulo"] for item in primeira] == ["Tarefa 0", "Tarefa 1"]
    assert [item["titulo"] for item in segunda] == ["Tarefa 2", "Tarefa 3"]
    assert cliente.get("/tarefas", params={"limite": 0}).status_code == 422


def test_resumo_conta_por_status_e_prioridade(cliente):
    cliente.post("/tarefas", json={"titulo": "A", "prioridade": "alta"})
    cliente.post("/tarefas", json={"titulo": "B", "status": "concluida"})
    resposta = cliente.get("/tarefas/resumo")
    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["total"] == 2
    assert dados["por_status"]["pendente"] == 1
    assert dados["por_status"]["concluida"] == 1
    assert dados["por_prioridade"]["alta"] == 1


def test_filtro_por_prioridade(cliente):
    cliente.post("/tarefas", json={"titulo": "Urgente", "prioridade": "alta"})
    cliente.post("/tarefas", json={"titulo": "Calma", "prioridade": "baixa"})
    dados = cliente.get("/tarefas", params={"prioridade": "alta"}).json()
    assert [t["titulo"] for t in dados] == ["Urgente"]


def test_patch_com_null_e_rejeitado_e_nao_altera(cliente):
    # Omitir o campo mantém o valor; enviar null é erro (422).
    # Antes: {"titulo": null} gravava o texto "None" e
    # {"status": null} derrubava a rota com 500.
    criada = cliente.post(
        "/tarefas",
        json={
            "titulo": "Original",
            "descricao": "manter",
            "status": "em_andamento",
            "prioridade": "alta",
        },
    ).json()
    for campo in ("titulo", "descricao", "status", "prioridade"):
        resposta = cliente.patch(f"/tarefas/{criada['id']}", json={campo: None})
        assert resposta.status_code == 422, campo
    # Depois das 4 tentativas inválidas, a tarefa continua intacta.
    assert cliente.get(f"/tarefas/{criada['id']}").json() == criada


def test_resumo_conta_mais_de_500_tarefas(cliente):
    # Insere direto no banco para passar de 500 sem 501 requisições.
    # Antes o resumo listava no máximo 500 e contava em Python,
    # então respondia total=500 com 603 tarefas gravadas.
    import database

    linhas = [
        (f"Tarefa {numero}", "", "pendente", "media", "2026-12-22T00:00:00+00:00")
        for numero in range(400)
    ] + [
        (f"Feita {numero}", "", "concluida", "alta", "2026-12-22T00:00:00+00:00")
        for numero in range(101)
    ]
    with database.conectar() as conexao:
        conexao.executemany(
            "INSERT INTO tarefas (titulo, descricao, status, prioridade, criada_em) "
            "VALUES (?, ?, ?, ?, ?)",
            linhas,
        )
    dados = cliente.get("/tarefas/resumo").json()
    assert dados["total"] == 501
    assert dados["por_status"]["pendente"] == 400
    assert dados["por_status"]["concluida"] == 101
    assert dados["por_status"]["em_andamento"] == 0
    assert dados["por_prioridade"]["media"] == 400
    assert dados["por_prioridade"]["alta"] == 101


def test_busca_trata_curingas_do_like_como_texto(cliente):
    # %, _ e \ são curingas do LIKE: na busca eles são texto literal.
    cliente.post("/tarefas", json={"titulo": "100% pronto"})
    cliente.post("/tarefas", json={"titulo": "1000 coisas"})
    cliente.post("/tarefas", json={"titulo": "arquivo_final"})
    cliente.post("/tarefas", json={"titulo": "arquivoXfinal"})
    cliente.post("/tarefas", json={"titulo": "pasta\\arquivo"})

    def titulos(termo):
        resposta = cliente.get("/tarefas", params={"busca": termo})
        return [item["titulo"] for item in resposta.json()]

    assert titulos("%") == ["100% pronto"]
    assert titulos("_") == ["arquivo_final"]
    assert titulos("\\") == ["pasta\\arquivo"]


def test_put_tarefa_inexistente_retorna_404(cliente):
    resposta = cliente.put(
        "/tarefas/99999", json={"titulo": "Não existe", "status": "concluida"}
    )
    assert resposta.status_code == 404


def test_paginacao_fora_dos_limites_e_rejeitada(cliente):
    # limite vai de 1 a 500 e deslocamento não pode ser negativo.
    assert cliente.get("/tarefas", params={"limite": 501}).status_code == 422
    assert cliente.get("/tarefas", params={"deslocamento": -1}).status_code == 422
    # As bordas válidas continuam funcionando.
    assert cliente.get("/tarefas", params={"limite": 500}).status_code == 200
    assert cliente.get("/tarefas", params={"deslocamento": 0}).status_code == 200


def test_titulo_no_limite_de_120_caracteres(cliente):
    assert cliente.post("/tarefas", json={"titulo": "a" * 120}).status_code == 201
    assert cliente.post("/tarefas", json={"titulo": "a" * 121}).status_code == 422


def test_campo_desconhecido_e_rejeitado(cliente):
    # extra="forbid": typo no nome do campo vira 422 em vez de ser
    # ignorado em silêncio com a tarefa criada sem aquele dado.
    resposta = cliente.post(
        "/tarefas", json={"titulo": "Teste", "prioridadee": "alta"}
    )
    assert resposta.status_code == 422
    criada = cliente.post("/tarefas", json={"titulo": "Teste"}).json()
    assert (
        cliente.put(
            f"/tarefas/{criada['id']}",
            json={"titulo": "Teste", "cor": "azul"},
        ).status_code
        == 422
    )
    assert (
        cliente.patch(f"/tarefas/{criada['id']}", json={"cor": "azul"}).status_code
        == 422
    )
    # E a tarefa continua intacta depois das tentativas inválidas.
    assert cliente.get(f"/tarefas/{criada['id']}").json() == criada


def test_conexao_do_banco_e_fechada_ao_sair_do_with(cliente):
    # O context manager da conexão sqlite3 só faz commit/rollback e
    # NÃO fecha; database.conectar() fecha de verdade no fim do with.
    import sqlite3

    import database

    with database.conectar() as conexao:
        conexao.execute("SELECT 1")
    with pytest.raises(sqlite3.ProgrammingError):
        conexao.execute("SELECT 1")


def test_listar_ordenando_por_prioridade_e_recentes(cliente):
    cliente.post("/tarefas", json={"titulo": "Calma", "prioridade": "baixa"})
    cliente.post("/tarefas", json={"titulo": "Urgente", "prioridade": "alta"})
    cliente.post("/tarefas", json={"titulo": "Normal", "prioridade": "media"})
    cliente.post("/tarefas", json={"titulo": "Outra urgente", "prioridade": "alta"})

    por_prioridade = cliente.get("/tarefas", params={"ordenar": "prioridade"}).json()
    assert [t["titulo"] for t in por_prioridade] == [
        "Urgente",
        "Outra urgente",
        "Normal",
        "Calma",
    ]
    recentes = cliente.get("/tarefas", params={"ordenar": "recentes"}).json()
    assert [t["titulo"] for t in recentes] == [
        "Outra urgente",
        "Normal",
        "Urgente",
        "Calma",
    ]
    # Padrão continua sendo a ordem de criação; valor inválido é 422.
    padrao = cliente.get("/tarefas").json()
    assert [t["titulo"] for t in padrao][0] == "Calma"
    assert cliente.get("/tarefas", params={"ordenar": "alfabetica"}).status_code == 422
