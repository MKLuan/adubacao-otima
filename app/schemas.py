"""Modelos de entrada da API (validação automática com Pydantic)."""
from typing import Literal

from pydantic import BaseModel, Field


class OtimizarIn(BaseModel):
    preco_produto: float = Field(gt=0, le=1000, description="Preço do feijão (R$/kg)")
    preco_insumo: float = Field(ge=0, le=1000, description="Preço do adubo (R$/kg)")
    custo_colheita: float = Field(default=0.0, ge=0, le=1000, description="Custo de colheita por kg de produto (R$/kg)")
    modelo: Literal["artigo", "ajustado"] = "artigo"
    salvar: bool = True


class EnsaioIn(BaseModel):
    dose: float = Field(ge=0, le=100000, description="Dose de adubo (kg/ha)")
    produtividade: float = Field(ge=0, le=1000000, description="Produtividade (kg/ha)")
