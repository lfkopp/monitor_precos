# Monitor de Precos - Supermercados RJ

Monitoramento automatico de precos de supermercados do Rio de Janeiro via APIs publicas.

## Supermercados Monitorados

| Supermercado | Tipo | API | Status |
|-------------|------|-----|--------|
| **Zona Sul** | Varejo | GraphQL VTEX | ✅ Ativo |
| **Guanabara** | Varejo | HTML Scraping | ✅ Ativo |
| **Atacadao** | Atacarejo | Catalog VTEX | ✅ Ativo |
| **Prezunic** | Varejo | Catalog VTEX | ✅ Ativo |
| **Pao de Acucar** | Varejo | GPA/Linx API | ✅ Ativo |
| **Mundial / Mundial Total** | Atacarejo | Next.js data + GraphQL (site/app) | ✅ Ativo |

## Estrutura

```
monitor_precos/
├── zsul.py              # Scraper Zona Sul (GraphQL VTEX)
├── guanabara.py         # Scraper Guanabara (HTML)
├── atacadao.py          # Scraper Atacadao (Catalog VTEX)
├── prezunic.py          # Scraper Prezunic (Catalog VTEX)
├── paodeacucar.py       # Scraper Pao de Acucar (GPA/Linx API)
├── mundial.py            # Scraper Mundial / Mundial Total (Next.js + GraphQL)
├── test_mundial.py       # Testes unitarios do scraper Mundial
├── requirements.txt     # Dependencias Python
└── .github/workflows/
    └── python-app.yml   # CI/CD diario
```

## Formato de Saida

Dados salvos em arquivos `.txt` com separador `;`:

```csv
data;cod;produto;preco;unidade;fator_unid;cod_id;cod_sku;marca
2026-08-17;arroz-tio-joao-1kg;Arroz Tio Joao 1kg;8.99;kg;1.0;12345;67890;Tio Joao
```

Arquivos mensais: `zsul_202608.txt`, `atacadao_202608.txt`, `prezunic_202608.txt`, `paodeacucar_202608.txt`

O Mundial grava em `mundial_YYYYMM.txt` com colunas:

```csv
data;cod;produto;preco;preco_original;unidade;loja;marca;ean;fonte
```

`fonte` identifica a origem: `Mundial-site` (ofertas do site), `Mundial-api` / `Mundial-dev` (GraphQL) ou `MundialTotal-app` (precos exclusivos do app). Ofertas repetidas entre fontes sao removidas.

O notebook `analise_precos.ipynb` exporta o consolidado em arquivos mensais comprimidos `dados_completos_YYYYMM.csv.gz` (colunas `data,supermercado,produto,preco`), evitando um unico arquivo maior que o limite do GitHub.

## Execucao Local

```bash
# Instalar dependencias
pip install -r requirements.txt

# Rodar scripts individualmente
python zsul.py
python guanabara.py
python atacadao.py
python prezunic.py
python paodeacucar.py
python ifood.py
python mundial.py

# Testes
python -m unittest test_mundial -v
```

## CI/CD

O GitHub Actions executa diariamente as 06:30 (horario de Brasilia):
1. Roda `guanabara.py`
2. Roda `zsul.py`
3. Roda `atacadao.py`
4. Roda `prezunic.py`
5. Roda `paodeacucar.py`
6. Roda `mundial.py`
7. Roda `ifood.py`
8. Executa `analise_precos.ipynb` (inclui Mundial e atualiza os graficos)
9. Commita alteracoes automaticamente

O cron `30 9 * * *` equivale a 06:30 (horario de Brasilia).

## Analises Possiveis

- Comparacao de precos entre redes
- Historico de precos (tendencias)
- Alertas de promocao (queda > 20%)
- Analise por categoria
- Previsao de precos (series temporais)

## Notas Tecnicas

- **Zona Sul**: Usa API GraphQL com clusters de produtos
- **Guanabara**: Scraping HTML direto (BeautifulSoup)
- **Atacadao**: API VTEX publica (catalog_system)
- **Prezunic**: API VTEX publica (catalog_system)
- **Pao de Acucar**: API GPA/Linx (POST category-page)
- **Mundial**: dados paginados do site (`/_next/data/.../ofertas.json`, buildId lido do HTML) e GraphQL em `mundial-api.supermercadosmundial.com.br/graphql`, com `mundial-server-develop.mable.agency/graphql` como fonte complementar. O provedor `mercafacil` traz os precos exclusivos do app Mundial Total. Nao exige celular nem token.
