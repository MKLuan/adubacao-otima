"""Núcleo matemático: otimização da dose de adubo com SymPy.

Modelo
------
Produtividade (curva de resposta quadrática):   Y(x) = a + b·x + c·x²     (c < 0)
Lucro bruto por hectare:                         L(x) = (Py − ch)·Y(x) − Px·x

x   = dose de adubo (kg/ha)            Py = preço do produto (R$/kg)
Px  = preço do adubo (R$/kg)           ch = custo de colheita por kg de produto (R$/kg, opcional)

Método (cálculo de uma variável, em um domínio fechado [dose_min, dose_max])
---------------------------------------------------------------------------
1. L'(x) = 0 fornece o ponto crítico.
2. L''(x) = 2·c·(Py − ch) decide se é máximo (L'' < 0) ou mínimo (L'' > 0).
3. Compara-se L no ponto crítico com L nas extremidades do domínio (fronteira),
   pois o máximo de uma função contínua em [m, M] pode estar na fronteira.
4. Confere-se o resultado com uma busca numérica em grade (NumPy).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Optional

import numpy as np
import sympy as sp

from .erros import ErroDeNegocio


class ErroDeModelo(ErroDeNegocio):
    """Parâmetros ou dados que não permitem montar/otimizar o modelo."""


# ----------------------------------------------------------------------------
# Expressões simbólicas gerais (derivadas uma única vez, na importação)
# ----------------------------------------------------------------------------
x, a, b, c, Py, Px, Ch = sp.symbols("x a b c P_y P_x c_h", real=True)

Y_EXPR = a + b * x + c * x**2
L_EXPR = (Py - Ch) * Y_EXPR - Px * x

#: Dose ótima em forma fechada: raiz de L'(x) = 0
X_ESTRELA_EXPR = sp.simplify(sp.solve(sp.Eq(sp.diff(L_EXPR, x), 0), x)[0])
#: Sensibilidades (derivadas parciais da dose ótima em relação aos preços)
DX_DPX = sp.diff(X_ESTRELA_EXPR, Px)
DX_DPY = sp.diff(X_ESTRELA_EXPR, Py)
DX_DCH = sp.diff(X_ESTRELA_EXPR, Ch)


@dataclass(frozen=True)
class Modelo:
    """Coeficientes da curva de resposta Y(x) = a + b·x + c·x²."""

    a: float
    b: float
    c: float
    origem: str = ""


#: Equação publicada: Rodrigues & Teixeira (2007), Embrapa, Comunicado Técnico 191.
ARTIGO = Modelo(230.67, 3.798, -0.004, "Equação publicada (Rodrigues & Teixeira, 2007)")
DOSE_MAX_ARTIGO = 500.0


# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------
def _br(valor: float, casas: int = 2) -> str:
    """Formata número no padrão brasileiro (1.234,56)."""
    s = f"{valor:,.{casas}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def _validar_entradas(
    modelo: Modelo,
    preco_produto: float,
    preco_insumo: float,
    custo_colheita: float,
    dose_min: float,
    dose_max: float,
) -> None:
    numeros = {
        "a": modelo.a, "b": modelo.b, "c": modelo.c,
        "preço do produto": preco_produto, "preço do adubo": preco_insumo,
        "custo de colheita": custo_colheita, "dose mínima": dose_min, "dose máxima": dose_max,
    }
    for nome, v in numeros.items():
        if v is None or not math.isfinite(v):
            raise ErroDeModelo(f"O valor de '{nome}' deve ser um número finito.")
    if preco_produto <= 0:
        raise ErroDeModelo("O preço do produto deve ser maior que zero.")
    if preco_insumo < 0:
        raise ErroDeModelo("O preço do adubo não pode ser negativo.")
    if custo_colheita < 0:
        raise ErroDeModelo("O custo de colheita não pode ser negativo.")
    if custo_colheita >= preco_produto:
        raise ErroDeModelo(
            "O custo de colheita por kg deve ser menor que o preço do produto; "
            "caso contrário a margem por kg é nula ou negativa e produzir não compensa."
        )
    if not (dose_max > dose_min >= 0):
        raise ErroDeModelo("O domínio deve satisfazer 0 ≤ dose mínima < dose máxima.")


# ----------------------------------------------------------------------------
# Ajuste da curva a partir de dados
# ----------------------------------------------------------------------------
def ajustar_quadratica(doses: Iterable[float], produtividades: Iterable[float]):
    """Ajusta Y(x) = a + b·x + c·x² por mínimos quadrados.

    Retorna (Modelo, métricas). Exige pelo menos 3 doses distintas.
    """
    d = np.asarray(list(doses), dtype=float)
    y = np.asarray(list(produtividades), dtype=float)
    if d.size == 0 or d.size != y.size:
        raise ErroDeModelo("Dados de ensaio vazios ou com tamanhos diferentes.")
    if not (np.all(np.isfinite(d)) and np.all(np.isfinite(y))):
        raise ErroDeModelo("Os dados do ensaio contêm valores não numéricos.")
    distintas = int(np.unique(d).size)
    if distintas < 3:
        raise ErroDeModelo(
            f"Para ajustar a curva quadrática são necessárias ao menos 3 doses diferentes "
            f"(há apenas {distintas}). Adicione doses na seção 'Dados do ensaio'."
        )
    c2, b1, a0 = np.polyfit(d, y, 2)
    yhat = a0 + b1 * d + c2 * d**2
    ss_res = float(np.sum((y - yhat) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else 1.0
    n = int(d.size)
    gl = n - 3
    aviso = None
    if gl <= 0:
        aviso = (
            "Ajuste exato: há tantos pontos quanto parâmetros (3), então não há graus de "
            "liberdade residuais. R² = 1 não valida a forma quadrática; o resultado só é "
            "confiável dentro da faixa testada."
        )
    metricas = {
        "n_pontos": n,
        "doses_distintas": distintas,
        "gl_residuais": gl,
        "r2": r2,
        "rmse": math.sqrt(ss_res / n),
        "dose_min": float(d.min()),
        "dose_max": float(d.max()),
        "aviso": aviso,
    }
    modelo = Modelo(float(a0), float(b1), float(c2), "Ajustada aos dados do ensaio (mínimos quadrados)")
    return modelo, metricas


# ----------------------------------------------------------------------------
# Análise de uma função em [dmin, dmax] (1ª e 2ª derivadas + fronteira)
# ----------------------------------------------------------------------------
def _analisar(expr: sp.Expr, dmin: float, dmax: float) -> dict:
    f = sp.lambdify(x, expr, "math")
    d1 = sp.diff(expr, x)
    d2 = float(sp.diff(expr, x, 2))
    inclinacao = float(sp.diff(d1, x))
    intercepto = float(d1.subs(x, 0))

    critico: Optional[float] = None
    if abs(inclinacao) > 1e-15:
        critico = float(sp.solve(sp.Eq(d1, 0), x)[0])

    candidatos = [
        {"x": dmin, "valor": float(f(dmin)), "origem": "fronteira inferior"},
        {"x": dmax, "valor": float(f(dmax)), "origem": "fronteira superior"},
    ]
    interior = critico is not None and dmin < critico < dmax
    if interior:
        candidatos.append({"x": critico, "valor": float(f(critico)), "origem": "ponto crítico"})

    # Em empate, prefere a menor dose (menos adubo).
    melhor = max(candidatos, key=lambda cd: (round(cd["valor"], 9), -cd["x"]))

    if critico is None:
        tipo = None
    elif d2 < -1e-12:
        tipo = "máximo"
    elif d2 > 1e-12:
        tipo = "mínimo"
    else:
        tipo = "inconclusivo"

    return {
        "f": f,
        "d1_inclinacao": inclinacao,
        "d1_intercepto": intercepto,
        "d2": d2,
        "critico": critico,
        "critico_no_dominio": interior,
        "tipo_critico": tipo,
        "candidatos": candidatos,
        "melhor": melhor,
    }


def _melhor_dose_numerica(m: Modelo, margem: float, px: float, dmin: float, dmax: float):
    """Versão numérica e rápida (forma fechada) usada nos cenários de sensibilidade."""
    cands = [dmin, dmax]
    if m.c != 0:
        xc = (px / margem - m.b) / (2 * m.c)
        if dmin < xc < dmax:
            cands.append(xc)
    lucro = lambda d: margem * (m.a + m.b * d + m.c * d * d) - px * d  # noqa: E731
    melhor = max(cands, key=lambda d: (round(lucro(d), 9), -d))
    return melhor, lucro(melhor)


def _sinal(v: float, casas: int = 5) -> str:
    return f"{'+' if v >= 0 else '−'} {_br(abs(v), casas)}"


# ----------------------------------------------------------------------------
# Função principal
# ----------------------------------------------------------------------------
def otimizar(
    modelo: Modelo,
    preco_produto: float,
    preco_insumo: float,
    custo_colheita: float = 0.0,
    dose_min: float = 0.0,
    dose_max: float = DOSE_MAX_ARTIGO,
    pontos_curva: int = 101,
) -> dict:
    """Calcula a dose econômica ótima e produz toda a justificativa matemática."""
    _validar_entradas(modelo, preco_produto, preco_insumo, custo_colheita, dose_min, dose_max)
    margem = preco_produto - custo_colheita

    subs = {a: modelo.a, b: modelo.b, c: modelo.c, Py: preco_produto, Px: preco_insumo, Ch: custo_colheita}
    y_num = sp.expand(Y_EXPR.subs(subs))
    l_num = sp.expand(L_EXPR.subs(subs))

    an_l = _analisar(l_num, dose_min, dose_max)   # ótimo econômico
    an_y = _analisar(y_num, dose_min, dose_max)   # ótimo técnico (máxima produção)
    f_y, f_l = an_y["f"], an_l["f"]

    x_otimo = an_l["melhor"]["x"]
    y_otimo = float(f_y(x_otimo))
    l_otimo = float(f_l(x_otimo))
    x_tec = an_y["melhor"]["x"]
    y_tec = float(f_y(x_tec))
    l_tec = float(f_l(x_tec))
    ganho = l_otimo - l_tec
    economia_adubo = x_tec - x_otimo

    # Conferência numérica independente (busca em grade)
    n_grade = 200_001
    grade = np.linspace(dose_min, dose_max, n_grade)
    l_grade = margem * (modelo.a + modelo.b * grade + modelo.c * grade**2) - preco_insumo * grade
    i = int(np.argmax(l_grade))
    passo = (dose_max - dose_min) / (n_grade - 1)
    verificacao = {
        "metodo": f"busca em grade com NumPy ({n_grade} pontos)",
        "dose_numerica": float(grade[i]),
        "lucro_numerico": float(l_grade[i]),
        "diferenca_dose": abs(float(grade[i]) - x_otimo),
        "concorda": bool(abs(float(grade[i]) - x_otimo) <= 2 * passo + 1e-9 or abs(float(l_grade[i]) - l_otimo) <= 1e-6),
    }

    # Sensibilidade (derivadas parciais da dose ótima), válidas se o ótimo é interior
    interior = an_l["critico_no_dominio"] and an_l["tipo_critico"] == "máximo" and abs(x_otimo - an_l["critico"]) < 1e-9
    sens = {"valido": bool(interior), "dx_dPx": None, "dx_dPy": None, "dx_dCh": None}
    if interior and modelo.c != 0:
        sens["dx_dPx"] = float(DX_DPX.subs(subs))
        sens["dx_dPy"] = float(DX_DPY.subs(subs))
        sens["dx_dCh"] = float(DX_DCH.subs(subs))
    elif not interior:
        sens["dx_dPx"] = sens["dx_dPy"] = sens["dx_dCh"] = 0.0  # ótimo na fronteira: não se move localmente

    # Cenários: variação do preço do adubo
    base_px = preco_insumo if preco_insumo > 0 else 1.0
    px_vals = sorted({round(base_px * m_, 4) for m_ in (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)} | {round(preco_insumo, 4)})
    cenarios = []
    for pxv in px_vals:
        dx, lx = _melhor_dose_numerica(modelo, margem, pxv, dose_min, dose_max)
        cenarios.append({"preco_insumo": pxv, "razao_precos": pxv / margem, "dose_otima": dx, "lucro_otimo": lx})

    # Curva para os gráficos
    xs = np.linspace(dose_min, dose_max, int(pontos_curva))
    curva = {
        "dose": [float(v) for v in xs],
        "produtividade": [float(modelo.a + modelo.b * v + modelo.c * v * v) for v in xs],
        "lucro": [float(margem * (modelo.a + modelo.b * v + modelo.c * v * v) - preco_insumo * v) for v in xs],
    }

    # Recomendação em linguagem simples
    tol = 1e-9
    if x_otimo <= dose_min + tol:
        if dose_min == 0:
            recomendacao = "nao_adubar"
            texto = (
                "Não adube: com estes preços, o adubo adicional custa mais do que rende em "
                f"produto. Lucro bruto esperado sem adubo: R$ {_br(l_otimo)}/ha."
            )
        else:
            recomendacao = "dose_minima"
            texto = f"Use a menor dose testada ({_br(dose_min, 1)} kg/ha). Lucro bruto esperado: R$ {_br(l_otimo)}/ha."
    elif x_otimo >= dose_max - tol:
        recomendacao = "dose_maxima"
        texto = (
            f"Aplique a maior dose testada ({_br(dose_max, 1)} kg/ha). Com estes preços, o lucro ainda "
            f"cresce até o limite dos dados. Lucro bruto esperado: R$ {_br(l_otimo)}/ha."
        )
    else:
        recomendacao = "adubar"
        texto = (
            f"Aplique {_br(x_otimo, 1)} kg/ha de adubo. Produtividade esperada: {_br(y_otimo, 0)} kg/ha e "
            f"lucro bruto de R$ {_br(l_otimo)}/ha."
        )
        if ganho > 0.005 and economia_adubo > 0.05:
            texto += (
                f" Isso rende R$ {_br(ganho)}/ha a mais que a dose de máxima produção "
                f"({_br(x_tec, 1)} kg/ha), usando {_br(economia_adubo, 1)} kg/ha a menos de adubo."
            )

    # "Como a solução foi escolhida"
    pol = f"L'(x) = {_br(an_l['d1_inclinacao'], 5)}·x {_sinal(an_l['d1_intercepto'])}"
    passos = [
        {
            "titulo": "Modelo de resposta da cultura",
            "linhas": [
                "Y(x) = a + b·x + c·x²   (produtividade em kg/ha para a dose x em kg/ha)",
                f"a = {_br(modelo.a, 3)},  b = {_br(modelo.b, 4)},  c = {_br(modelo.c, 5)}   ({modelo.origem})",
                f"Domínio: {_br(dose_min, 1)} ≤ x ≤ {_br(dose_max, 1)} kg/ha (faixa efetivamente testada; não se extrapola).",
            ],
        },
        {
            "titulo": "Função objetivo: lucro bruto por hectare",
            "linhas": [
                "L(x) = (Py − ch)·Y(x) − Px·x",
                f"Py = {_br(preco_produto)},  Px = {_br(preco_insumo)},  ch = {_br(custo_colheita)}  →  margem m = Py − ch = {_br(margem)} R$/kg",
            ],
        },
        {
            "titulo": "Primeira derivada",
            "linhas": ["L'(x) = m·(b + 2c·x) − Px", pol],
        },
    ]
    if an_l["critico"] is not None:
        dentro = "DENTRO" if an_l["critico_no_dominio"] else "FORA"
        passos.append({
            "titulo": "Ponto crítico: L'(x) = 0",
            "linhas": [
                f"x_c = (Px/m − b) / (2c) = {_br(an_l['critico'], 3)} kg/ha",
                f"x_c está {dentro} do domínio [{_br(dose_min, 1)}; {_br(dose_max, 1)}].",
            ],
        })
    else:
        passos.append({
            "titulo": "Ponto crítico: L'(x) = 0",
            "linhas": ["L'(x) é constante (c = 0): não há ponto crítico; o máximo está numa extremidade do domínio."],
        })
    if an_l["tipo_critico"] == "máximo":
        conclusao2 = "L'' < 0 em todo o domínio: L é côncava, logo o ponto crítico é MÁXIMO (global no domínio)."
    elif an_l["tipo_critico"] == "mínimo":
        conclusao2 = "L'' > 0: L é convexa, o ponto crítico é MÍNIMO; o máximo só pode estar na fronteira."
    elif an_l["tipo_critico"] == "inconclusivo":
        conclusao2 = "L'' = 0: o teste é inconclusivo; compara-se a fronteira."
    else:
        conclusao2 = "Sem ponto crítico: compara-se a fronteira."
    passos.append({
        "titulo": "Segunda derivada (concavidade)",
        "linhas": [f"L''(x) = 2·c·m = {_br(an_l['d2'], 5)}", conclusao2],
    })
    passos.append({
        "titulo": "Análise de fronteira (extremidades do domínio)",
        "linhas": [f"L({_br(cd['x'], 1)}) = R$ {_br(cd['valor'])}   ← {cd['origem']}" for cd in an_l["candidatos"]]
        + [f"Maior valor: x = {_br(x_otimo, 1)} kg/ha, com L = R$ {_br(l_otimo)}/ha."],
    })
    passos.append({
        "titulo": "Comparação com a dose de máxima produção",
        "linhas": [
            "Y'(x) = 0 (ótimo técnico):  x_t = −b / (2c)",
            f"x_t = {_br(x_tec, 1)} kg/ha, Y(x_t) = {_br(y_tec, 1)} kg/ha, L(x_t) = R$ {_br(l_tec)}/ha",
            f"Lucro na dose ótima − lucro na dose técnica = R$ {_br(ganho)}/ha, com {_br(economia_adubo, 1)} kg/ha a menos de adubo.",
        ],
    })
    passos.append({
        "titulo": "Conferência numérica",
        "linhas": [
            f"{verificacao['metodo']}: x = {_br(verificacao['dose_numerica'], 2)} kg/ha, L = R$ {_br(verificacao['lucro_numerico'])}.",
            "Concorda com a solução simbólica (SymPy)." if verificacao["concorda"] else "ATENÇÃO: diferença entre a solução simbólica e a numérica.",
        ],
    })

    return {
        "entrada": {
            "preco_produto": preco_produto,
            "preco_insumo": preco_insumo,
            "custo_colheita": custo_colheita,
            "margem": margem,
            "razao_precos": preco_insumo / margem,
            "razao_limite": modelo.b if modelo.c < 0 else None,
        },
        "modelo": {"a": modelo.a, "b": modelo.b, "c": modelo.c, "origem": modelo.origem},
        "dominio": [dose_min, dose_max],
        "recomendacao": recomendacao,
        "recomendacao_texto": texto,
        "otimo": {"dose": x_otimo, "produtividade": y_otimo, "lucro": l_otimo},
        "tecnico": {"dose": x_tec, "produtividade": y_tec, "lucro": l_tec},
        "ganho_vs_tecnico": ganho,
        "economia_adubo": economia_adubo,
        "segunda_derivada": an_l["d2"],
        "tipo_ponto_critico": an_l["tipo_critico"],
        "ponto_critico": an_l["critico"],
        "fronteira": an_l["candidatos"],
        "sensibilidade": sens,
        "cenarios": cenarios,
        "verificacao_numerica": verificacao,
        "passos": passos,
        "curva": curva,
    }


# ----------------------------------------------------------------------------
# Modelo concorrente (Mitscherlich) para checar a robustez da recomendação
# ----------------------------------------------------------------------------
def comparar_mitscherlich(
    doses: Iterable[float],
    produtividades: Iterable[float],
    preco_produto: float,
    preco_insumo: float,
    custo_colheita: float = 0.0,
) -> dict:
    """Ajusta Y(x) = y0 + A·(1 − e^(−k·(x − d0))) por exatamente 3 doses igualmente espaçadas.

    É uma curva com patamar (sem queda), alternativa à parábola. Serve para mostrar
    quanto a dose ótima depende da forma escolhida para o modelo.
    """
    por_dose: dict[float, list[float]] = {}
    for d_, y_ in zip(doses, produtividades):
        por_dose.setdefault(float(d_), []).append(float(y_))
    pares = sorted((d_, sum(v) / len(v)) for d_, v in por_dose.items())
    if len(pares) != 3:
        return {"aplicavel": False, "motivo": f"Requer exatamente 3 doses distintas (há {len(pares)})."}
    (d0, y0), (d1, y1), (d2, y2) = pares
    h = d1 - d0
    if abs((d2 - d1) - h) > 1e-6 * max(1.0, abs(d2)):
        return {"aplicavel": False, "motivo": "As 3 doses precisam ser igualmente espaçadas."}
    if not (y1 > y0 and 0 < (y2 - y1) < (y1 - y0)):
        return {"aplicavel": False, "motivo": "Os dados precisam ser crescentes com ganhos decrescentes."}
    margem = preco_produto - custo_colheita
    if margem <= 0:
        return {"aplicavel": False, "motivo": "Margem por kg não positiva."}
    k = -math.log((y2 - y1) / (y1 - y0)) / h
    amp = (y1 - y0) / (1 - math.exp(-k * h))
    if preco_insumo <= 0:
        xm = d2
    elif margem * amp * k > preco_insumo:
        xm = d0 + math.log(margem * amp * k / preco_insumo) / k
    else:
        xm = d0
    xm = min(max(xm, d0), d2)
    ym = y0 + amp * (1 - math.exp(-k * (xm - d0)))
    return {
        "aplicavel": True,
        "dose_otima": xm,
        "produtividade": ym,
        "lucro": margem * ym - preco_insumo * xm,
        "parametros": {"y0": y0, "A": amp, "k": k},
    }
