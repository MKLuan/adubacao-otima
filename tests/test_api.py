"""Testes da API (FastAPI + SQLite), cada teste com um banco isolado."""
import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(tmp_path / "teste.db"))


def otimizar(client, **kw):
    corpo = {"preco_produto": 1.33, "preco_insumo": 1.0, "custo_colheita": 0, "modelo": "artigo", "salvar": True}
    corpo.update(kw)
    return client.post("/api/otimizar", json=corpo)


def test_saude(client):
    r = client.get("/api/saude")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_pagina_inicial_e_estaticos(client):
    assert "Adubo Ótimo" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200


def test_otimizar_caso_do_artigo(client):
    r = otimizar(client)
    assert r.status_code == 200
    j = r.json()
    assert j["otimo"]["dose"] == pytest.approx(380.8, abs=0.1)
    assert j["tipo_ponto_critico"] == "máximo"
    assert j["verificacao_numerica"]["concorda"] is True
    assert len(j["passos"]) >= 7
    assert j["id_cenario"] == 1


def test_salvar_false_nao_grava_historico(client):
    otimizar(client, salvar=False)
    assert client.get("/api/historico").json()["cenarios"] == []
    otimizar(client)
    h = client.get("/api/historico").json()["cenarios"]
    assert len(h) == 1 and h[0]["dose_otima"] == pytest.approx(380.8, abs=0.1)


@pytest.mark.parametrize(
    "corpo",
    [{"preco_produto": -1, "preco_insumo": 1}, {"preco_produto": 1.33}, {"preco_produto": "abc", "preco_insumo": 1},
     {"preco_produto": 1.33, "preco_insumo": 1, "modelo": "xyz"}],
)
def test_validacao_de_entrada_retorna_422_em_portugues(client, corpo):
    r = client.post("/api/otimizar", json=corpo)
    assert r.status_code == 422
    j = r.json()
    assert j["erro"] and j["campos"]
    assert all("mensagem" in c for c in j["campos"])


def test_custo_de_colheita_maior_que_preco_vira_422(client):
    r = otimizar(client, custo_colheita=2.0)
    assert r.status_code == 422
    assert "custo de colheita" in r.json()["erro"].lower()


def test_nao_adubar(client):
    j = otimizar(client, preco_insumo=10).json()
    assert j["recomendacao"] == "nao_adubar" and j["otimo"]["dose"] == 0


def test_modelo_ajustado_com_dados_padrao(client):
    j = otimizar(client, modelo="ajustado").json()
    assert j["otimo"]["dose"] == pytest.approx(380.8, abs=1.5)
    assert j["ajuste"]["gl_residuais"] == 0 and j["ajuste"]["aviso"]


def test_modelo_ajustado_sem_doses_suficientes_retorna_422(client):
    linhas = client.get("/api/dados").json()["linhas"]
    for ln in linhas[:-1]:
        client.delete(f"/api/dados/{ln['id']}")
    r = otimizar(client, modelo="ajustado")
    assert r.status_code == 422 and "3 doses" in r.json()["erro"]


def test_dados_crud(client):
    assert client.get("/api/dados").json()["n"] == 3
    novo = client.post("/api/dados", json={"dose": 125, "produtividade": 620})
    assert novo.status_code == 201
    assert client.get("/api/dados").json()["n"] == 4
    assert client.delete(f"/api/dados/{novo.json()['id']}").status_code == 200
    assert client.delete("/api/dados/9999").status_code == 404
    assert client.post("/api/dados", json={"dose": -5, "produtividade": 10}).status_code == 422


def test_importar_csv_ponto_e_virgula_com_decimal_virgula(client):
    csv = "dose;produtividade\n0;230,5\n100;700,25\n200;950\n300;1050\n"
    r = client.post("/api/dados/importar", files={"arquivo": ("x.csv", csv.encode(), "text/csv")}, data={"modo": "substituir"})
    assert r.status_code == 200 and r.json()["importadas"] == 4
    linhas = client.get("/api/dados").json()["linhas"]
    assert [l_["dose"] for l_ in linhas] == [0, 100, 200, 300]
    assert linhas[0]["produtividade"] == 230.5


def test_importar_csv_acrescentar(client):
    r = client.post("/api/dados/importar", files={"arquivo": ("x.csv", b"125,620\n", "text/csv")}, data={"modo": "acrescentar"})
    assert r.status_code == 200
    assert client.get("/api/dados").json()["n"] == 4


@pytest.mark.parametrize(
    "conteudo, trecho",
    [(b"dose,prod\n0,230\nabc,10\n", "Linha 3"), (b"", "não contém"), (b"0,230\n-5,10\n", "negativ"), (b"10\n", "2 colunas")],
)
def test_importar_csv_invalido_nao_altera_dados(client, conteudo, trecho):
    r = client.post("/api/dados/importar", files={"arquivo": ("x.csv", conteudo, "text/csv")}, data={"modo": "substituir"})
    assert r.status_code == 422 and trecho in r.json()["erro"]
    assert client.get("/api/dados").json()["n"] == 3


def test_importar_modo_invalido(client):
    r = client.post("/api/dados/importar", files={"arquivo": ("x.csv", b"0,1\n", "text/csv")}, data={"modo": "apagar"})
    assert r.status_code == 422


def test_exportar_e_restaurar(client):
    csv = client.get("/api/dados/exportar")
    assert csv.status_code == 200 and csv.text.startswith("dose_kg_ha,produtividade_kg_ha")
    client.post("/api/dados", json={"dose": 100, "produtividade": 500})
    assert client.post("/api/dados/restaurar").json()["restauradas"] == 3
    assert client.get("/api/dados").json()["n"] == 3


def test_historico_exportar_e_limpar(client):
    otimizar(client)
    assert "dose_otima" in client.get("/api/historico/exportar").text
    client.delete("/api/historico")
    assert client.get("/api/historico").json()["cenarios"] == []


def test_validacao_endpoint(client):
    j = client.get("/api/validacao").json()
    assert j["reproducao_ok"] is True
    assert j["ajuste"]["gl_residuais"] == 0
    assert j["mitscherlich"][0]["aplicavel"] is True
    assert j["limitacoes"]
