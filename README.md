# Pipeline B3 & Precificação Black-Scholes (Foco BOVA11)

Este repositório contém uma solução modular de engenharia de dados e finanças quantitativas projetada para a ingestão, processamento, calibração e armazenamento de dados de opções da B3 (foco no ativo BOVA11). O sistema realiza a leitura de arquivos históricos `COTAHIST`, calcula a volatilidade histórica (HV) e implícita (IV), exporta relatórios consolidados em CSV e persiste os resultados em um banco de dados relacional PostgreSQL.

---

## 🏗️ 1. Arquitetura e Organização do Projeto

O projeto segue um design de separação de responsabilidades para garantir escalabilidade no processamento de séries temporais financeiras:

- **`main.py`** - *Entrypoint* principal com CLI (Processa o COTAHIST, realiza chamadas de *upsert* e orquestra fluxos).
- **`src/launch/main_interactive.py`** - Modo interativo TUI (Text User Interface) para execução guiada do pipeline.
- **`src/services/pipeline.py`** - Serviço orquestrador responsável pela leitura, filtragem de liquidez, cálculos em lote e salvamento.
- **`src/repositories/cotahist_repository.py`** - *Parser* especializado para extração e tipagem dos arquivos transacionais da B3.
- **`src/repositories/db_repository.py`** - Abstração de dados (DAL) e *upsert* direto para a tabela `bova11_options` no Postgres.
- **`src/pricing/black_scholes.py`** - Implementação analítica do modelo Black-Scholes, cálculo de gregas (Vega) e variantes com fator paramétrico `p`.
- **`src/solvers/newton_raphson.py`** - Motor numérico para calibração de Volatilidade Implícita (IV) com base no prêmio de mercado.
- **`src/utils/financial_utils.py`** - Funções utilitárias financeiras, incluindo cálculo de dias úteis (`bizdays`) e janelas de volatilidade.
- **`db_black/`** - Infraestrutura em contêiner (`docker-compose`) e *scripts* de definição do banco de dados.
- **`b3_pipeline/`** - Diretório mantendo os *scripts* legados do pipeline para retrocompatibilidade e referência.

---

## ⚙️ 2. Configuração do Ambiente

### Inicialização do Banco de Dados (Docker)
Antes de rodar o pipeline para persistência, suba a infraestrutura do banco de dados. Navegue até a raiz do projeto e execute:
```bash
docker-compose -f db_black/docker-compose.yml up -d
```
**Credenciais instanciadas:**
- **Usuário:** `postgres` | **Senha:** `bc123`
- **Database:** `black-scholes-db` | **Porta:** `5432`

### Inicialização do Python
Isole o ambiente de execução instanciando um *virtualenv*:
```bash
python3 -m venv venv
source venv/bin/activate  # No Windows: .\venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 💻 3. Utilização da Interface de Linha de Comando (CLI)

O sistema suporta múltiplas rotas de execução, adaptando-se a processamentos em lote (batch) ou injeção de bases estáticas.

### Processamento de Arquivos Brutos B3 (COTAHIST)
Processar todo o período histórico do arquivo e persistir no banco de dados:
```bash
python3 main.py COTAHIST_A2026.TXT --output-dir saida_b3_teste --save-to-db --period all
```

Restringir o processamento logarítmico e matemático apenas aos 7 dias úteis mais recentes:
```bash
python3 main.py COTAHIST_A2026.TXT --output-dir saida_b3_teste --save-to-db --period 7days
```

### Ingestão de Dados Pré-Processados (Bypass)
Carregar um arquivo CSV exportado previamente e injetar de forma direta no esquema do PostgreSQL:
```bash
python3 main.py --import-csv saida_b3/bova11_tabela_final_top15_periodo_jan_fev_mar_2026_3vols_2026.csv
```

### Execução Guiada
Para rodar o assistente interativo:
```bash
python3 src/launch/main_interactive.py
```

---

## 🧮 4. Motor Quantitativo e Solucionadores

O pipeline vai além do ETL tradicional, aplicando rigor matemático no tratamento de opções sobre BOVA11:
1. **Métricas de Volatilidade:** Realiza o cálculo de múltiplos horizontes de Volatilidade Histórica (Janelas estáticas: `sigma_21`, `sigma_63`, `sigma_126`).
2. **Volatilidade Implícita (IV):** Implementa algoritmos robustos de busca de raízes (como o **Newton-Raphson** via `src/solvers/newton_raphson.py`) para derivar a $\sigma_{iv}$ ancorada nos prêmios negociados.
3. **Calibração de Superfície (Fator `p`):** O módulo `black_scholes.py` fornece uma extensão ao modelo clássico, permitindo o ajuste paramétrico exponencial da variância para adequação ao mercado extrínseco.

---

## 🗄️ 5. Esquema de Dados (PostgreSQL)

Os dados são ingeridos através de rotinas otimizadas de *Upsert* (garantindo que não haja duplicação de dias/strikes) para a tabela central `bova11_options`. O esquema suporta análises complexas de séries temporais e regressão.

**Atributos mapeados na tabela `bova11_options`:**
- **Contrato e Série:** `ticker`, `option_type` (Call/Put), `expiration_date`, `strike`
- **Métricas de Liquidez:** `total_trade_count`, `total_quantity`, `total_financial_volume`, `liquidity_score`, `rank_top15`, `first_trade_date`, `last_trade_date`, `score_*`
- **Métricas do Ativo-Objeto (BOVA11):** `bova11_close`, `bova11_avg`, `bova11_trade_count`, `bova11_quantity`, `bova11_financial_volume`
- **Gama de Volatilidades (HV):** `sigma_21`, `sigma_63`, `sigma_126`
- **Parâmetros de Precificação:** `bus_days_to_maturity`, `days_to_maturity_corridos`, `T_years`, `risk_free_rate`
- **Derivativos e Residuais:** `option_price_obs`, `sigma_iv`, `bs_price_iv`, `abs_error_*`, `rel_error_*`, `iv_minus_hv*`