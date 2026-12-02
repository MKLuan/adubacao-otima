"""Validação do modelo: reprodução do artigo, ajuste aos dados e modelo concorrente."""
from __future__ import annotations

from typing import Sequence

from . import optimizer as opt

#: Valores publicados em Rodrigues & Teixeira (2007), Comunicado Técnico 191 (Embrapa).
PUBLICADO = {
    "dose_tecnica": 474.75,
    "producao_maxima": 1132.22,
    "dose_economica": 380.8,
    "producao_economica": 1097.0,
    "preco_produto": 1.33,
    "preco_insumo": 1.00,
}
DOSE_TABELA_2_ARTIGO = 308.8  # valor impresso na Tabela 2 (troca de dígitos de 380,8)


def _item(nome: str, publicado: float, calculado: float, tolerancia: float, unidade: str) -> dict:
    dif = calculado - publicado
    return {
        "nome": nome,
        "publicado": publicado,
        "calculado": calculado,
        "diferenca": dif,
        "unidade": unidade,
        "ok": abs(dif) <= tolerancia,
    }


def relatorio_validacao(doses: Sequence[float], produtividades: Sequence[float]) -> dict:
    # 1) Reprodução dos resultados publicados com a equação do artigo
    ref = opt.otimizar(
        opt.ARTIGO, PUBLICADO["preco_produto"], PUBLICADO["preco_insumo"], 0.0, 0.0, opt.DOSE_MAX_ARTIGO
    )
    reproducao = [
        _item("Dose de máxima produção", PUBLICADO["dose_tecnica"], ref["tecnico"]["dose"], 0.1, "kg/ha"),
        _item("Produção máxima", PUBLICADO["producao_maxima"], ref["tecnico"]["produtividade"], 0.1, "kg/ha"),
        _item("Dose econômica ótima", PUBLICADO["dose_economica"], ref["otimo"]["dose"], 0.1, "kg/ha"),
        _item("Produção na dose econômica", PUBLICADO["producao_economica"], ref["otimo"]["produtividade"], 0.5, "kg/ha"),
    ]

    # 2) Inconsistência de digitação no artigo (308,8 x 380,8)
    f_l = lambda d: ref["entrada"]["margem"] * (  # noqa: E731
        opt.ARTIGO.a + opt.ARTIGO.b * d + opt.ARTIGO.c * d * d
    ) - PUBLICADO["preco_insumo"] * d
    inconsistencia = {
        "texto": (
            "A Tabela 2 e a conclusão do artigo indicam 308,8 kg/ha como dose econômica, mas o texto e a "
            "derivação indicam 380,8 kg/ha. O cálculo confirma 380,8: em 308,8 o lucro é menor."
        ),
        "lucro_308_8": f_l(DOSE_TABELA_2_ARTIGO),
        "lucro_380_8": f_l(PUBLICADO["dose_economica"]),
    }

    # 3) Ajuste aos dados atuais do ensaio
    ajuste = None
    erro_ajuste = None
    modelo_aj = None
    try:
        modelo_aj, met = opt.ajustar_quadratica(doses, produtividades)
        ajuste = {"a": modelo_aj.a, "b": modelo_aj.b, "c": modelo_aj.c, **met}
    except opt.ErroDeModelo as e:
        erro_ajuste = str(e)

    # 4) Modelo concorrente (Mitscherlich) sobre os mesmos dados
    mitscherlich = []
    for rotulo, py, px in (("Preços do artigo (Py = 1,33; Px = 1,00)", 1.33, 1.00), ("Razão de preços = 1 (Py = 1,00; Px = 1,00)", 1.00, 1.00)):
        item = {"rotulo": rotulo, "preco_produto": py, "preco_insumo": px}
        mit = opt.comparar_mitscherlich(doses, produtividades, py, px)
        if modelo_aj is None:
            item["aplicavel"] = False
            item["motivo"] = "Sem ajuste quadrático para comparar."
        elif not mit["aplicavel"]:
            item["aplicavel"] = False
            item["motivo"] = mit["motivo"]
        else:
            quad = opt.otimizar(modelo_aj, py, px, 0.0, ajuste["dose_min"], ajuste["dose_max"])
            dq, dm = quad["otimo"]["dose"], mit["dose_otima"]
            item.update(
                aplicavel=True,
                dose_quadratica=dq,
                dose_mitscherlich=dm,
                diferenca_pct=100.0 * abs(dq - dm) / dq if dq else None,
                lucro_quadratica=quad["otimo"]["lucro"],
                lucro_mitscherlich=mit["lucro"],
            )
        mitscherlich.append(item)

    limitacoes = [
        "O ensaio original tem apenas 3 doses (0, 250 e 500 kg/ha): a parábola passa exatamente pelos 3 pontos e não há como testar estatisticamente o formato da curva.",
        "Os dados vêm de um único local (Jagarajó, Ponta de Pedras-PA), uma cultivar (BR-3 Tracuateua) e um ano; a dose ótima pode mudar com solo, chuva e manejo.",
        "O lucro considera apenas o custo do adubo (e, opcionalmente, um custo de colheita por kg). Frete, aplicação e riscos de preço não entram.",
        "A recomendação vale somente dentro da faixa testada (0 a 500 kg/ha); fora dela seria extrapolação.",
        "Os preços do artigo são de janeiro de 2006; a análise de sensibilidade existe justamente porque a razão de preços muda.",
    ]

    return {
        "reproducao": reproducao,
        "reproducao_ok": all(i["ok"] for i in reproducao),
        "inconsistencia_artigo": inconsistencia,
        "ajuste": ajuste,
        "erro_ajuste": erro_ajuste,
        "mitscherlich": mitscherlich,
        "limitacoes": limitacoes,
    }
