"""Reproduz, passo a passo e com SymPy, a otimização da dose de adubo.

Uso (na pasta do projeto):
    python scripts/reproduzir_sympy.py
    python scripts/reproduzir_sympy.py --py 1.33 --px 1.50 --ch 0.10

Mostra: derivação simbólica geral, forma fechada x*(Px), derivadas parciais (sensibilidade),
ótimo técnico e ótimo econômico, teste da 2ª derivada, fronteira e conferência numérica.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sympy as sp  # noqa: E402

from app import optimizer as opt  # noqa: E402
from app.validacao import relatorio_validacao  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--py", type=float, default=1.33, help="preço do feijão (R$/kg)")
    p.add_argument("--px", type=float, default=1.00, help="preço do adubo (R$/kg)")
    p.add_argument("--ch", type=float, default=0.0, help="custo de colheita (R$/kg)")
    args = p.parse_args()

    print("=" * 70)
    print("1) DERIVAÇÃO SIMBÓLICA GERAL")
    print("=" * 70)
    print("Y(x)  =", opt.Y_EXPR)
    print("L(x)  =", opt.L_EXPR)
    print("L'(x) =", sp.diff(opt.L_EXPR, opt.x))
    print("L''(x)=", sp.diff(opt.L_EXPR, opt.x, 2), "  (< 0 quando c < 0 e Py > ch  →  máximo)")
    print("x*    =", opt.X_ESTRELA_EXPR, "   (raiz de L'(x) = 0)")
    print("dx*/dPx =", sp.simplify(opt.DX_DPX))
    print("dx*/dPy =", sp.simplify(opt.DX_DPY))
    print("dx*/dch =", sp.simplify(opt.DX_DCH))

    print()
    print("=" * 70)
    print("2) CASO DO ARTIGO (Rodrigues & Teixeira, 2007)")
    print("=" * 70)
    m = opt.ARTIGO
    print(f"Y(x) = {m.a} + {m.b}·x − {abs(m.c)}·x²   (domínio 0 ≤ x ≤ {opt.DOSE_MAX_ARTIGO:.0f})")
    r = opt.otimizar(m, args.py, args.px, args.ch, 0.0, opt.DOSE_MAX_ARTIGO)
    for passo in r["passos"]:
        print()
        print(passo["titulo"])
        for linha in passo["linhas"]:
            print("   ", linha)
    print()
    print(">>>", r["recomendacao_texto"])

    print()
    print("=" * 70)
    print("3) VALIDAÇÃO (dados do ensaio)")
    print("=" * 70)
    doses, prods = [0, 250, 500], [230, 931, 1133]
    v = relatorio_validacao(doses, prods)
    for i in v["reproducao"]:
        status = "OK " if i["ok"] else "ERRO"
        print(f"[{status}] {i['nome']}: publicado {i['publicado']} | calculado {i['calculado']:.3f} {i['unidade']}")
    print(v["inconsistencia_artigo"]["texto"])
    print(f"   L(308,8) = {v['inconsistencia_artigo']['lucro_308_8']:.2f}  |  L(380,8) = {v['inconsistencia_artigo']['lucro_380_8']:.2f}")
    a = v["ajuste"]
    print(f"Ajuste: a={a['a']:.3f} b={a['b']:.4f} c={a['c']:.6f}  gl={a['gl_residuais']}  R²={a['r2']:.4f}")
    for item in v["mitscherlich"]:
        if item["aplicavel"]:
            print(f"Mitscherlich × parábola ({item['rotulo']}): {item['dose_mitscherlich']:.1f} × {item['dose_quadratica']:.1f} kg/ha "
                  f"(dif. {item['diferenca_pct']:.1f}%)")


if __name__ == "__main__":
    main()
