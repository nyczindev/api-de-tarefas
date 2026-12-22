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
