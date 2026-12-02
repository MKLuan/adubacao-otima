# Adubo Ótimo

Sistema web que recomenda a **dose econômica ótima de adubo NPK no feijão-caupi** a partir dos preços informados pelo agricultor.
O problema é modelado com **cálculo diferencial** (1ª e 2ª derivadas, análise de fronteira e sensibilidade), resolvido com **SymPy** e validado com **dados reais de um ensaio da Embrapa** no Pará.

Projeto do 2º bimestre de *Resolução Diferencial de Problemas* · Ciência da Computação · Centro Universitário do Estado do Pará.

---

## 1. O problema

**Fonte (artigo científico):**
RODRIGUES, J. E. L. F.; TEIXEIRA, R. N. G. *Adubação NPK em feijão-caupi BR-3 Tracuateua, no Município de Ponta de Pedras*. Belém, PA: Embrapa Amazônia Oriental, 2007. (Comunicado Técnico, 191).

**Recorte:** ensaio em Jagarajó, Ponta de Pedras (Marajó, PA), Latossolo Amarelo, cultivar BR-3 Tracuateua, adubo NPK 18-18-18, doses de 0, 250 e 500 kg/ha.

**Persona:** Seu Raimundo (fictício), agricultor familiar que aduba "pelo costume" e não sabe se o último quilo de adubo compensa, nem quanto reduzir quando o preço sobe.

### Modelo matemático

| Símbolo | Significado |
|---|---|
| `x` | dose de adubo (kg/ha), variável de decisão, `0 ≤ x ≤ 500` |
| `Y(x) = a + b·x + c·x²` | produtividade (kg/ha), com `c < 0` |
| `Py`, `Px` | preço do feijão e do adubo (R$/kg) |
| `ch` | custo de colheita por kg (opcional, padrão 0) |
| `L(x) = (Py − ch)·Y(x) − Px·x` | **função objetivo**: lucro bruto por hectare |

**Solução** (detalhada, com os números do usuário, na seção *"Como a solução foi escolhida"* do sistema):

1. `L'(x) = m·(b + 2c·x) − Px = 0`, com `m = Py − ch`  →  `x* = (Px/m − b) / (2c)`
2. `L''(x) = 2·c·m < 0` → ponto crítico é **máximo** (função côncava)
3. Compara-se `L` em `x*` com `L(0)` e `L(500)` (**fronteira**)
4. **Sensibilidade:** `∂x*/∂Px = 1 / (2·c·m)`
5. Se `Px/m ≥ b`, o sistema recomenda **não adubar**
6. Conferência numérica independente (busca em grade com NumPy, 200 001 pontos)

Resultado com a equação do artigo (`Y = 230,67 + 3,798x − 0,004x²`, `Py = 1,33`, `Px = 1,00`): **x\* ≈ 380,8 kg/ha**, lucro bruto de R$ 1.078/ha, contra R$ 1.031/ha na dose de máxima produção (474,75 kg/ha).

---

## 2. Requisitos

- Python 3.10 ou superior
- Git
- Navegador moderno (Chrome, Edge, Firefox)
- Não precisa de internet para usar o sistema (a interface não usa CDN)

Bibliotecas (`requirements.txt`): FastAPI, Uvicorn, SymPy, NumPy, python-multipart, pytest, httpx.

## 3. Instalação e execução (Windows / PowerShell)

```powershell
git clone https://github.com/<seu-usuario>/adubacao-otima.git
cd adubacao-otima

python -m venv .venv
.venv\Scripts\Activate.ps1          # se der erro de política: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
pip install -r requirements.txt

python -m uvicorn app.main:app --reload
```

Abra **http://127.0.0.1:8000** no navegador. A documentação interativa da API fica em **/docs**.

Linux/Mac: `python3 -m venv .venv && source .venv/bin/activate` no lugar da ativação acima.

## 4. Como usar

1. Informe o preço do feijão e do adubo e clique em **Calcular e salvar**.
2. O sistema mostra a recomendação, o lucro esperado, os gráficos e a justificativa matemática.
3. Em **Sensibilidade**, mova o controle de preço do adubo e veja a dose ótima mudar (modo exploração, não salva).
4. Em **Dados**, adicione linhas, importe/exporte CSV e escolha a curva "ajustada aos dados".
5. Em **Validação**, veja a reprodução dos números do artigo, o ajuste e a comparação com outro modelo.

### Exemplos de uso da API

```powershell
# Otimizar (preços do artigo)
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/otimizar -ContentType "application/json" `
  -Body '{"preco_produto":1.33,"preco_insumo":1.00}'

# Adubo mais caro, com custo de colheita
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/otimizar -ContentType "application/json" `
  -Body '{"preco_produto":1.33,"preco_insumo":2.00,"custo_colheita":0.10,"salvar":false}'
```

| Método e rota | Função |
|---|---|
| `POST /api/otimizar` | calcula a dose ótima (`modelo`: `artigo` ou `ajustado`; `salvar`: true/false) |
| `GET /api/validacao` | reprodução do artigo, ajuste, modelo concorrente e limitações |
| `GET/POST /api/dados`, `DELETE /api/dados/{id}` | dados do ensaio |
| `POST /api/dados/importar`, `GET /api/dados/exportar`, `POST /api/dados/restaurar` | CSV |
| `GET /api/historico`, `GET /api/historico/exportar`, `DELETE /api/historico` | cenários calculados |
| `GET /api/saude` | verificação de funcionamento |

## 5. Reproduzir os experimentos com SymPy

```powershell
python scripts/reproduzir_sympy.py                       # caso do artigo
python scripts/reproduzir_sympy.py --py 1.33 --px 1.50   # outro cenário de preços
```

O script imprime a derivação simbólica geral (`L'`, `L''`, `x*`, derivadas parciais), o passo a passo numérico, a conferência com o artigo e a comparação com o modelo de Mitscherlich. O código simbólico está em `app/optimizer.py`.

## 6. Importar e exportar dados

- **Exportar:** botão *Exportar CSV* (ou `GET /api/dados/exportar`) gera `ensaio.csv`.
- **Importar:** botão *Importar* ou `POST /api/dados/importar` (campos `arquivo` e `modo` = `substituir` ou `acrescentar`).
- **Formato:** duas colunas, `dose_kg_ha,produtividade_kg_ha`, cabeçalho opcional. Aceita `,` (decimal com ponto) ou `;` (decimal com vírgula). Valores devem ser números não negativos; qualquer erro cancela a importação inteira e informa a linha.
- Para voltar aos dados do artigo: *Restaurar dados do artigo*.
- Exemplo pronto: `data/ensaio_embrapa_191.csv`.

## 7. Banco de dados (SQLite)

Arquivo `data/app.db`, criado automaticamente na primeira execução.

- **`ensaio`**: `id`, `dose` (kg/ha), `produtividade` (kg/ha). Iniciada com os 3 pontos do artigo.
- **`cenarios`**: `id`, `criado_em`, `modelo`, `preco_produto`, `preco_insumo`, `custo_colheita`, `dose_otima`, `produtividade_otima`, `lucro_otimo`, `dose_tecnica`, `recomendacao`, `resultado_json` (resultado completo).

## 8. Erros e logs

- Entradas inválidas (preço negativo, custo de colheita ≥ preço, CSV malformado, menos de 3 doses para ajustar) retornam **HTTP 422** com mensagem em português; recurso inexistente retorna **404**; falhas inesperadas retornam **500** sem expor detalhes internos.
- Logs no console e em `logs/app.log` (arquivo rotativo): requisições, otimizações, importações, avisos e *stack traces* de erros inesperados.

## 9. Testes

```powershell
python -m pytest -q
```

52 testes cobrem: reprodução dos números do artigo, 2ª derivada, fronteira, forma fechada `x*(r) = 474,75 − 125·r`, sensibilidade, casos "não adubar", entradas inválidas, ajuste e modelo concorrente, API completa e importação de CSV.

## 10. Estrutura

```
adubacao-otima/
├── app/
│   ├── main.py            # API FastAPI, rotas, tratamento de erros e logs
│   ├── optimizer.py       # núcleo matemático (SymPy): derivadas, fronteira, sensibilidade
│   ├── validacao.py       # reprodução do artigo, ajuste, modelo concorrente
│   ├── database.py        # SQLite e leitura/escrita de CSV
│   ├── schemas.py         # validação de entrada (Pydantic)
│   ├── logging_config.py
│   └── static/            # interface (HTML, CSS, JavaScript puro)
├── data/ensaio_embrapa_191.csv
├── scripts/reproduzir_sympy.py
├── tests/
├── requirements.txt
└── LICENSE
```

## 11. Limitações

- O ensaio tem só 3 doses: a parábola passa exatamente pelos 3 pontos (sem graus de liberdade), então a forma da curva não é testável estatisticamente. A comparação com o modelo de Mitscherlich mostra que a dose ótima varia ~1% nos preços do artigo e ~9% quando `Px/Py = 1`.
- Um local, uma cultivar, um ano. Preços do artigo de janeiro de 2006.
- O lucro inclui só adubo (e opcionalmente colheita); não inclui frete, aplicação nem risco.
- A recomendação vale na faixa testada (0 a 500 kg/ha).
- O artigo traz uma inconsistência de digitação (308,8 na Tabela 2 × 380,8 no texto); o cálculo confirma 380,8.

## 12. Licença

MIT. Veja `LICENSE`.
