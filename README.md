# B3 Options Pipeline (BOVA11)

Este projeto processa dados COTAHIST da B3 para opções de BOVA11, calcula volatilidade histórica e implícita, exporta relatórios em CSV e grava resultados em um banco PostgreSQL.

## Organização do Projeto

- `main.py` - entrypoint principal com CLI (processa COTAHIST e persiste opcionalmente no DB)
- `src/services/pipeline.py` - orquestra pipeline de leitura, filtragem, cálculo e salvamento
- `src/repositories/cotahist_repository.py` - parser e carregamento de COTAHIST
- `src/repositories/db_repository.py` - modelagem de banco e upsert para a tabela `bova11_options`
- `src/launch/main_interactive.py` - modo interativo para execução guiada
- `src/pricing/black_scholes.py` - BS + vega
- `src/solvers/newton_raphson.py` - solver IV
- `src/utils/financial_utils.py` - utilidades de volatilidade e bizdays
- `db_black/` - container docker PostgreSQL / DB structure
- `b3_pipeline/` - scripts antigos mantidos

## Dependências

Instale em um virtualenv:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Uso principal

### Processar COTAHIST (tudo)

```bash
python3 main.py COTAHIST_A2026.TXT --output-dir saida_b3_teste --save-to-db --period all
```

### Processar COTAHIST (7 dias mais recentes)

```bash
python3 main.py COTAHIST_A2026.TXT --output-dir saida_b3_teste --save-to-db --period 7days
```

### Importar CSV existente direto para DB

```bash
python3 main.py --import-csv saida_b3/bova11_tabela_final_top15_periodo_jan_fev_mar_2026_3vols_2026.csv
```

### Modo interativo

```bash
python3 src/launch/main_interactive.py
```

## Schema DB (Postgres)

Tabela criada em `bova11_options` com campos:
- `ticker`, `option_type`, `expiration_date`, `strike`
- `total_trade_count`, `total_quantity`, `total_financial_volume`
- `first_trade_date`, `last_trade_date`, `score_*`, `liquidity_score`, `rank_top15`
- `bova11_*` (close/avg/trade_count/quantity/financial_volume)
- `sigma_21`, `sigma_63`, `sigma_126`
- `bus_days_to_maturity`, `days_to_maturity_corridos`, `T_years`, `risk_free_rate`
- `option_price_obs`, `sigma_iv`, `bs_price_iv`, `abs_error_*`, `rel_error_*`, `iv_minus_hv*`

## Banco de dados

No docker compose `db_black/docker-compose.yml`:
- user: postgres
- password: bc123
- db: black-scholes-db
- porta: 5432

