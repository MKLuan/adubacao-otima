"""Testes do núcleo matemático (SymPy)."""
import pytest

from app import optimizer as opt
from app.validacao import relatorio_validacao

DOSES = [0.0, 250.0, 500.0]
PRODS = [230.0, 931.0, 1133.0]


def base():
    return opt.otimizar(opt.ARTIGO, 1.33, 1.00, 0.0, 0.0, 500.0)


def test_reproduz_resultados_do_artigo():
    r = base()
    assert r["tecnico"]["dose"] == pytest.approx(474.75, abs=1e-6)
    assert r["tecnico"]["produtividade"] == pytest.approx(1132.22, abs=0.01)
    assert r["otimo"]["dose"] == pytest.approx(380.8, abs=0.1)
    assert r["otimo"]["produtividade"] == pytest.approx(1097.0, abs=0.2)


def test_segunda_derivada_confirma_maximo():
    r = base()
    assert r["segunda_derivada"] == pytest.approx(2 * -0.004 * 1.33)
    assert r["tipo_ponto_critico"] == "máximo"


def test_fronteira_e_menor_que_otimo():
    r = base()
    lucros_fronteira = [p["valor"] for p in r["fronteira"] if p["origem"].startswith("fronteira")]
    assert all(r["otimo"]["lucro"] > v for v in lucros_fronteira)


def test_lucro_na_dose_otima_supera_dose_tecnica():
    r = base()
    assert r["ganho_vs_tecnico"] > 40
    assert r["economia_adubo"] > 90


@pytest.mark.parametrize("razao", [0.3, 0.6, 0.752, 1.0, 2.0, 3.5])
def test_forma_fechada_dose_otima(razao):
    # x*(r) = 474,75 − 125·r, com r = Px/Py
    r = opt.otimizar(opt.ARTIGO, 1.0, razao, 0.0, 0.0, 500.0)
    assert r["otimo"]["dose"] == pytest.approx(474.75 - 125.0 * razao, abs=1e-6)


def test_sensibilidade_derivada_parcial():
    r = base()
    # dx*/dPx = 1 / (2·c·m) = 1 / (2·(−0,004)·1,33)
    assert r["sensibilidade"]["dx_dPx"] == pytest.approx(1 / (2 * -0.004 * 1.33))


def test_nao_adubar_quando_adubo_muito_caro():
    r = opt.otimizar(opt.ARTIGO, 1.33, 10.0, 0.0, 0.0, 500.0)  # r = 7,5 > b = 3,798
    assert r["otimo"]["dose"] == 0.0
    assert r["recomendacao"] == "nao_adubar"


def test_dose_diminui_quando_preco_do_adubo_sobe():
    doses = [c_["dose_otima"] for c_ in base()["cenarios"]]
    assert doses == sorted(doses, reverse=True)


def test_custo_de_colheita_reduz_margem_e_dose():
    sem = opt.otimizar(opt.ARTIGO, 1.33, 1.0, 0.0, 0.0, 500.0)["otimo"]["dose"]
    com = opt.otimizar(opt.ARTIGO, 1.33, 1.0, 0.30, 0.0, 500.0)["otimo"]["dose"]
    assert com < sem


@pytest.mark.parametrize(
    "py, px, ch",
    [(0.0, 1.0, 0.0), (-1.0, 1.0, 0.0), (1.33, -0.1, 0.0), (1.33, 1.0, -1.0), (1.33, 1.0, 1.33), (1.33, float("nan"), 0.0)],
)
def test_entradas_invalidas(py, px, ch):
    with pytest.raises(opt.ErroDeModelo):
        opt.otimizar(opt.ARTIGO, py, px, ch, 0.0, 500.0)


def test_dominio_invalido():
    with pytest.raises(opt.ErroDeModelo):
        opt.otimizar(opt.ARTIGO, 1.33, 1.0, 0.0, 500.0, 100.0)


def test_modelo_convexo_maximo_na_fronteira():
    m = opt.Modelo(100.0, -1.0, 0.01, "teste")  # parábola para cima: o ponto crítico é MÍNIMO
    r = opt.otimizar(m, 2.0, 0.5, 0.0, 0.0, 500.0)
    assert r["tipo_ponto_critico"] == "mínimo"
    assert r["otimo"]["dose"] == 500.0


def test_conferencia_numerica_concorda():
    assert base()["verificacao_numerica"]["concorda"] is True


def test_ajuste_com_3_pontos_aproxima_o_artigo():
    m, met = opt.ajustar_quadratica(DOSES, PRODS)
    assert m.c == pytest.approx(-0.003992, abs=1e-6)
    assert m.b == pytest.approx(3.802, abs=1e-3)
    assert met["gl_residuais"] == 0
    assert met["r2"] == pytest.approx(1.0)
    assert met["aviso"]


def test_ajuste_exige_3_doses_distintas():
    with pytest.raises(opt.ErroDeModelo, match="3 doses"):
        opt.ajustar_quadratica([0, 250, 250], [230, 931, 940])


def test_ajuste_com_mais_pontos_tem_graus_de_liberdade():
    m, met = opt.ajustar_quadratica([0, 125, 250, 375, 500], [230, 620, 931, 1080, 1133])
    assert met["gl_residuais"] == 2
    assert 0 < met["r2"] <= 1
    assert met["aviso"] is None
    assert m.c < 0


def test_mitscherlich_robustez():
    mit = opt.comparar_mitscherlich(DOSES, PRODS, 1.33, 1.0)
    assert mit["aplicavel"]
    assert mit["dose_otima"] == pytest.approx(376.6, abs=0.3)


def test_mitscherlich_nao_aplicavel():
    assert not opt.comparar_mitscherlich([0, 100, 500], [1, 2, 3], 1.33, 1.0)["aplicavel"]
    assert not opt.comparar_mitscherlich([0, 250], [1, 2], 1.33, 1.0)["aplicavel"]


def test_relatorio_de_validacao():
    v = relatorio_validacao(DOSES, PRODS)
    assert v["reproducao_ok"]
    assert v["inconsistencia_artigo"]["lucro_380_8"] > v["inconsistencia_artigo"]["lucro_308_8"]
    assert v["ajuste"]["gl_residuais"] == 0
    assert all(item["aplicavel"] for item in v["mitscherlich"])
