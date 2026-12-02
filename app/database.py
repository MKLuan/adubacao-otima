"""Persistência em SQLite: dados do ensaio e histórico de cenários calculados."""
from __future__ import annotations

import csv
import io
import json
import math
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .erros import ErroDeNegocio, NaoEncontrado

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PADRAO = BASE_DIR / "data" / "ensaio_embrapa_191.csv"
LIMITE_LINHAS = 1000

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ensaio (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dose REAL NOT NULL CHECK (dose >= 0),
    produtividade REAL NOT NULL CHECK (produtividade >= 0)
);
CREATE TABLE IF NOT EXISTS cenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    criado_em TEXT NOT NULL,
    modelo TEXT NOT NULL,
    preco_produto REAL NOT NULL,
    preco_insumo REAL NOT NULL,
    custo_colheita REAL NOT NULL,
    dose_otima REAL NOT NULL,
    produtividade_otima REAL NOT NULL,
    lucro_otimo REAL NOT NULL,
    dose_tecnica REAL NOT NULL,
    recomendacao TEXT NOT NULL,
    resultado_json TEXT NOT NULL
);
"""


class ErroDeDados(ErroDeNegocio):
    """Dados de ensaio inválidos (CSV malformado, valores fora da faixa etc.)."""


# ----------------------------------------------------------------------------
# Leitura/escrita de CSV
# ----------------------------------------------------------------------------
def ler_csv_ensaio(texto: str, limite: int = LIMITE_LINHAS) -> list[tuple[float, float]]:
    """Converte CSV (dose, produtividade) em lista de pares.

    Aceita separador vírgula (decimal com ponto) ou ponto e vírgula (decimal com vírgula),
    cabeçalho opcional e linhas em branco. Qualquer erro cancela a importação inteira.
    """
    primeira = next((ln for ln in texto.splitlines() if ln.strip()), "")
    delim = ";" if ";" in primeira else ","
    leitor = csv.reader(io.StringIO(texto), delimiter=delim)
    dados: list[tuple[float, float]] = []
    primeira_linha = True
    for campos in leitor:
        n = leitor.line_num
        if not campos or all(not c_.strip() for c_ in campos):
            continue
        eh_primeira, primeira_linha = primeira_linha, False
        if len(campos) < 2:
            raise ErroDeDados(f"Linha {n}: esperadas 2 colunas (dose e produtividade).")
        bruto = [c_.strip() for c_ in campos[:2]]
        if delim == ";":
            bruto = [c_.replace(",", ".") for c_ in bruto]
        try:
            dose, prod = float(bruto[0]), float(bruto[1])
        except ValueError:
            if eh_primeira:  # cabeçalho
                continue
            raise ErroDeDados(f"Linha {n}: valores não numéricos ({campos[0]!r}, {campos[1]!r}).") from None
        if not (math.isfinite(dose) and math.isfinite(prod)):
            raise ErroDeDados(f"Linha {n}: valores devem ser números finitos.")
        if dose < 0 or prod < 0:
            raise ErroDeDados(f"Linha {n}: dose e produtividade não podem ser negativas.")
        dados.append((dose, prod))
        if len(dados) > limite:
            raise ErroDeDados(f"O arquivo excede o limite de {limite} linhas.")
    if not dados:
        raise ErroDeDados("O arquivo não contém linhas de dados válidas (esperado: dose,produtividade).")
    return dados


def escrever_csv(cabecalho: list[str], linhas: Iterable[Iterable]) -> str:
    saida = io.StringIO()
    w = csv.writer(saida, lineterminator="\n")
    w.writerow(cabecalho)
    w.writerows(linhas)
    return saida.getvalue()


# ----------------------------------------------------------------------------
# Repositório
# ----------------------------------------------------------------------------
class Repositorio:
    def __init__(self, caminho: str | Path):
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as con:
            con.executescript(ESQUEMA)
        if self.contar_ensaio() == 0:
            self.restaurar_padrao()

    @contextmanager
    def _conn(self):
        con = sqlite3.connect(self.caminho, timeout=10)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    # ---- ensaio ----------------------------------------------------------
    def contar_ensaio(self) -> int:
        with self._conn() as con:
            return con.execute("SELECT COUNT(*) FROM ensaio").fetchone()[0]

    def listar_ensaio(self) -> list[dict]:
        with self._conn() as con:
            rows = con.execute("SELECT id, dose, produtividade FROM ensaio ORDER BY dose, id").fetchall()
        return [dict(r) for r in rows]

    def adicionar_ensaio(self, dose: float, produtividade: float) -> dict:
        with self._conn() as con:
            cur = con.execute("INSERT INTO ensaio (dose, produtividade) VALUES (?, ?)", (dose, produtividade))
            return {"id": cur.lastrowid, "dose": dose, "produtividade": produtividade}

    def remover_ensaio(self, id_: int) -> None:
        with self._conn() as con:
            cur = con.execute("DELETE FROM ensaio WHERE id = ?", (id_,))
            if cur.rowcount == 0:
                raise NaoEncontrado(f"Não existe linha de ensaio com id {id_}.")

    def substituir_ensaio(self, pares: list[tuple[float, float]]) -> int:
        with self._conn() as con:
            con.execute("DELETE FROM ensaio")
            con.executemany("INSERT INTO ensaio (dose, produtividade) VALUES (?, ?)", pares)
        return len(pares)

    def acrescentar_ensaio(self, pares: list[tuple[float, float]]) -> int:
        with self._conn() as con:
            con.executemany("INSERT INTO ensaio (dose, produtividade) VALUES (?, ?)", pares)
        return len(pares)

    def restaurar_padrao(self) -> int:
        pares = ler_csv_ensaio(CSV_PADRAO.read_text(encoding="utf-8"))
        return self.substituir_ensaio(pares)

    def exportar_ensaio_csv(self) -> str:
        return escrever_csv(
            ["dose_kg_ha", "produtividade_kg_ha"], ((r["dose"], r["produtividade"]) for r in self.listar_ensaio())
        )

    # ---- cenários --------------------------------------------------------
    def salvar_cenario(self, nome_modelo: str, entrada: dict, resultado: dict) -> int:
        enxuto = {k: v for k, v in resultado.items() if k != "curva"}
        with self._conn() as con:
            cur = con.execute(
                """INSERT INTO cenarios (criado_em, modelo, preco_produto, preco_insumo, custo_colheita,
                       dose_otima, produtividade_otima, lucro_otimo, dose_tecnica, recomendacao, resultado_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    nome_modelo,
                    entrada["preco_produto"],
                    entrada["preco_insumo"],
                    entrada["custo_colheita"],
                    resultado["otimo"]["dose"],
                    resultado["otimo"]["produtividade"],
                    resultado["otimo"]["lucro"],
                    resultado["tecnico"]["dose"],
                    resultado["recomendacao"],
                    json.dumps(enxuto, ensure_ascii=False),
                ),
            )
            return cur.lastrowid

    def listar_cenarios(self, limite: int = 50) -> list[dict]:
        with self._conn() as con:
            rows = con.execute(
                """SELECT id, criado_em, modelo, preco_produto, preco_insumo, custo_colheita, dose_otima,
                          produtividade_otima, lucro_otimo, dose_tecnica, recomendacao
                   FROM cenarios ORDER BY id DESC LIMIT ?""",
                (limite,),
            ).fetchall()
        return [dict(r) for r in rows]

    def limpar_cenarios(self) -> None:
        with self._conn() as con:
            con.execute("DELETE FROM cenarios")

    def exportar_cenarios_csv(self) -> str:
        rows = self.listar_cenarios(limite=100000)
        cab = ["id", "criado_em", "modelo", "preco_produto", "preco_insumo", "custo_colheita",
               "dose_otima", "produtividade_otima", "lucro_otimo", "dose_tecnica", "recomendacao"]
        return escrever_csv(cab, ([r[k] for k in cab] for r in rows))
