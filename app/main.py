"""API FastAPI + servidor da interface web.

Execução:  uvicorn app.main:app --reload     →  http://127.0.0.1:8000
Documentação interativa da API:               →  http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import os
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from . import optimizer as opt
from .database import BASE_DIR, ErroDeDados, Repositorio, ler_csv_ensaio
from .erros import ErroDeNegocio, NaoEncontrado
from .logging_config import configurar_logs
from .schemas import EnsaioIn, OtimizarIn
from .validacao import relatorio_validacao

STATIC_DIR = Path(__file__).resolve().parent / "static"
TAMANHO_MAX_UPLOAD = 1_000_000  # 1 MB

def _n(v) -> str:
    try:
        return f"{float(v):g}".replace(".", ",")
    except (TypeError, ValueError):
        return str(v)


_MENSAGENS = {
    "missing": lambda ctx: "Campo obrigatório.",
    "greater_than": lambda ctx: f"Deve ser maior que {_n(ctx.get('gt'))}.",
    "greater_than_equal": lambda ctx: f"Deve ser maior ou igual a {_n(ctx.get('ge'))}.",
    "less_than_equal": lambda ctx: f"Deve ser menor ou igual a {_n(ctx.get('le'))}.",
    "less_than": lambda ctx: f"Deve ser menor que {_n(ctx.get('lt'))}.",
    "float_parsing": lambda ctx: "Informe um número válido.",
    "float_type": lambda ctx: "Informe um número válido.",
    "literal_error": lambda ctx: "Valor não permitido.",
    "json_invalid": lambda ctx: "JSON inválido.",
}


def _traduzir(erro: dict) -> str:
    fn = _MENSAGENS.get(erro.get("type", ""))
    return fn(erro.get("ctx") or {}) if fn else str(erro.get("msg", "Valor inválido."))


def create_app(db_path: str | Path | None = None) -> FastAPI:
    log = configurar_logs()
    caminho = db_path or os.getenv("ADUBO_DB") or (BASE_DIR / "data" / "app.db")
    repo = Repositorio(caminho)

    app = FastAPI(
        title="Adubo Ótimo",
        version=__version__,
        description="Dose econômica ótima de NPK no feijão-caupi (derivadas + SymPy).",
    )
    app.state.repo = repo
    log.info("Aplicação iniciada. Banco de dados: %s", repo.caminho)

    # ------------------------------------------------------------------ erros
    @app.exception_handler(NaoEncontrado)
    async def _nao_encontrado(request: Request, exc: NaoEncontrado):
        log.warning("404 %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(status_code=404, content={"erro": str(exc)})

    @app.exception_handler(ErroDeNegocio)
    async def _erro_negocio(request: Request, exc: ErroDeNegocio):
        log.warning("422 %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(status_code=422, content={"erro": str(exc)})

    @app.exception_handler(RequestValidationError)
    async def _validacao(request: Request, exc: RequestValidationError):
        campos = [
            {"campo": ".".join(str(p) for p in e["loc"] if p not in ("body", "query")), "mensagem": _traduzir(e)}
            for e in exc.errors()
        ]
        log.warning("422 %s %s: campos inválidos %s", request.method, request.url.path, campos)
        return JSONResponse(status_code=422, content={"erro": "Alguns campos estão inválidos.", "campos": campos})

    @app.exception_handler(Exception)
    async def _inesperado(request: Request, exc: Exception):
        log.exception("500 %s %s: erro inesperado", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"erro": "Erro interno inesperado. O problema foi registrado no arquivo de log."},
        )

    @app.middleware("http")
    async def _registrar_requisicoes(request: Request, call_next):
        t0 = time.perf_counter()
        resposta = await call_next(request)
        if request.url.path.startswith("/api"):
            log.info("%s %s -> %s (%.1f ms)", request.method, request.url.path, resposta.status_code,
                     (time.perf_counter() - t0) * 1000)
        return resposta

    # ------------------------------------------------------------ utilidades
    def resolver_modelo(nome: str):
        """Devolve (Modelo, dose_min, dose_max, métricas do ajuste ou None)."""
        if nome == "artigo":
            return opt.ARTIGO, 0.0, opt.DOSE_MAX_ARTIGO, None
        linhas = repo.listar_ensaio()
        modelo, met = opt.ajustar_quadratica([r["dose"] for r in linhas], [r["produtividade"] for r in linhas])
        return modelo, met["dose_min"], met["dose_max"], met

    # ------------------------------------------------------------------ rotas
    @app.get("/api/saude", tags=["sistema"])
    def saude():
        return {"status": "ok", "versao": __version__, "linhas_ensaio": repo.contar_ensaio()}

    @app.post("/api/otimizar", tags=["otimização"])
    def otimizar(dados: OtimizarIn):
        modelo, dmin, dmax, met = resolver_modelo(dados.modelo)
        res = opt.otimizar(modelo, dados.preco_produto, dados.preco_insumo, dados.custo_colheita, dmin, dmax)
        res["modelo_escolhido"] = dados.modelo
        res["ajuste"] = met
        res["id_cenario"] = None
        if dados.salvar:
            res["id_cenario"] = repo.salvar_cenario(dados.modelo, dados.model_dump(), res)
        log.info(
            "Otimização [%s] Py=%.2f Px=%.2f ch=%.2f -> x*=%.1f kg/ha, L*=%.2f%s",
            dados.modelo, dados.preco_produto, dados.preco_insumo, dados.custo_colheita,
            res["otimo"]["dose"], res["otimo"]["lucro"], "" if dados.salvar else " (não salvo)",
        )
        return res

    @app.get("/api/validacao", tags=["otimização"])
    def validacao():
        linhas = repo.listar_ensaio()
        return relatorio_validacao([r["dose"] for r in linhas], [r["produtividade"] for r in linhas])

    @app.get("/api/historico", tags=["histórico"])
    def historico(limite: int = 50):
        return {"cenarios": repo.listar_cenarios(max(1, min(limite, 500)))}

    @app.get("/api/historico/exportar", tags=["histórico"])
    def historico_exportar():
        return Response(
            repo.exportar_cenarios_csv(), media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="historico_cenarios.csv"'},
        )

    @app.delete("/api/historico", tags=["histórico"])
    def historico_limpar():
        repo.limpar_cenarios()
        log.info("Histórico de cenários apagado.")
        return {"ok": True}

    @app.get("/api/dados", tags=["dados do ensaio"])
    def dados_listar():
        linhas = repo.listar_ensaio()
        return {"n": len(linhas), "linhas": linhas}

    @app.post("/api/dados", status_code=201, tags=["dados do ensaio"])
    def dados_adicionar(linha: EnsaioIn):
        novo = repo.adicionar_ensaio(linha.dose, linha.produtividade)
        log.info("Linha de ensaio adicionada: %s", novo)
        return novo

    @app.delete("/api/dados/{id_linha}", tags=["dados do ensaio"])
    def dados_remover(id_linha: int):
        repo.remover_ensaio(id_linha)
        log.info("Linha de ensaio %s removida.", id_linha)
        return {"ok": True}

    @app.post("/api/dados/importar", tags=["dados do ensaio"])
    def dados_importar(arquivo: UploadFile = File(...), modo: str = Form("substituir")):
        if modo not in ("substituir", "acrescentar"):
            raise ErroDeDados("O modo de importação deve ser 'substituir' ou 'acrescentar'.")
        bruto = arquivo.file.read(TAMANHO_MAX_UPLOAD + 1)
        if len(bruto) > TAMANHO_MAX_UPLOAD:
            raise ErroDeDados("Arquivo muito grande (limite de 1 MB).")
        try:
            texto = bruto.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = bruto.decode("latin-1")
        pares = ler_csv_ensaio(texto)
        n = repo.substituir_ensaio(pares) if modo == "substituir" else repo.acrescentar_ensaio(pares)
        log.info("Importação de CSV (%s): %d linhas de %s", modo, n, arquivo.filename)
        return {"importadas": n, "modo": modo}

    @app.get("/api/dados/exportar", tags=["dados do ensaio"])
    def dados_exportar():
        return Response(
            repo.exportar_ensaio_csv(), media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="ensaio.csv"'},
        )

    @app.post("/api/dados/restaurar", tags=["dados do ensaio"])
    def dados_restaurar():
        n = repo.restaurar_padrao()
        log.info("Dados do ensaio restaurados para o padrão do artigo (%d linhas).", n)
        return {"restauradas": n}

    # --------------------------------------------------------------- interface
    @app.get("/", include_in_schema=False)
    def indice():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return Response(status_code=204)

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()
