from __future__ import annotations

# ============================================================
# SCRIPT PRINCIPAL (COM VOLATILIDADE IMPLÍCITA) - VERSÃO PARA UM TXT POR VEZ
# Objetivo:
# 1. Receber o caminho do COTAHIST (ex: COTAHIST_A2026.TXT)
# 2. Carregar dados do underlying (BOVA11) de anos anteriores + atual para volatilidades
# 3. Extrair opções apenas do arquivo atual para reduzir uso de memória
# 4. Calcular 3 volatilidades históricas: 21, 63 e 126 dias
# 5. Calcular volatilidade implícita (IV) via Newton-Raphson
# 6. Calcular 4 preços de Black-Scholes (3 hist + 1 IV)
# 7. Gerar tabela final para comparação
#
# ATUALIZAÇÃO: período detectado automaticamente a partir dos dados do arquivo atual
# ============================================================

import csv
import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from bizdays import Calendar

warnings.filterwarnings("ignore", category=FutureWarning)

# ============================================================
# CONFIGURAÇÕES
# ============================================================

BASE_DIR = Path(".")
OUTPUT_DIR = BASE_DIR / "saida_b3"

RISK_FREE_RATE_FALLBACK = 0.15

CAL_ANBIMA = Calendar.load("ANBIMA")

# Parâmetros do solver de IV
IV_MAX_ITER = 100
IV_TOLERANCE = 1e-8
IV_LOWER_BOUND = 0.01    # 1%
IV_UPPER_BOUND = 5.00    # 500%
IV_INITIAL_GUESS = 0.30  # 30%

# ============================================================
# OBTER TAXA SELIC VIA API DO BANCO CENTRAL
# ============================================================

def fetch_selic_meta_from_bcb() -> float:
    url = (
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1"
        "?formato=json"
    )
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        dados = resp.json()
        if dados and len(dados) > 0:
            taxa_pct = float(dados[-1]["valor"])
            taxa_decimal = taxa_pct / 100.0
            print(
                f"[INFO] Selic Meta obtida via API BCB: {taxa_pct:.2f}% a.a. "
                f"(data ref: {dados[-1]['data']})"
            )
            return taxa_decimal
    except Exception as e:
        print(f"[AVISO] Falha ao obter Selic via API BCB: {e}")

    print(f"[AVISO] Usando taxa fallback: {RISK_FREE_RATE_FALLBACK * 100:.2f}% a.a.")
    return RISK_FREE_RATE_FALLBACK

# ============================================================
# DIAS ÚTEIS COM CALENDÁRIO ANBIMA
# ============================================================

def business_days_between(date_from, date_to) -> int:
    try:
        d1 = date_from.date() if hasattr(date_from, "date") else date_from
        d2 = date_to.date() if hasattr(date_to, "date") else date_to
        return CAL_ANBIMA.bizdays(d1, d2)
    except Exception:
        return int(
            np.busday_count(
                np.datetime64(date_from, "D"), np.datetime64(date_to, "D")
            )
        )

# ============================================================
# LEITURA DO COTAHIST
# ============================================================

def b3_price_to_float(value: str):
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    s = "".join(ch for ch in s if ch.isdigit() or ch == "-")
    if not s:
        return None
    return int(s) / 100.0

def parse_cotahist_line(line: str) -> dict:
    return {
        "record_type": line[0:2],
        "trade_date": line[2:10],
        "bdi_code": line[10:12],
        "ticker": line[12:24].strip(),
        "market_type": int(line[24:27]),
        "issuer_short_name": line[27:39].strip(),
        "specification": line[39:49].strip(),
        "term_days": line[49:52].strip(),
        "currency": line[52:56].strip(),
        "open_price": b3_price_to_float(line[56:69]),
        "high_price": b3_price_to_float(line[69:82]),
        "low_price": b3_price_to_float(line[82:95]),
        "avg_price": b3_price_to_float(line[95:108]),
        "close_price": b3_price_to_float(line[108:121]),
        "best_bid": b3_price_to_float(line[121:134]),
        "best_ask": b3_price_to_float(line[134:147]),
        "trade_count": int(line[147:152]),
        "quantity": int(line[152:170]),
        "financial_volume": b3_price_to_float(line[170:188]),
        "strike_price": b3_price_to_float(line[188:201]),
        "strike_price_correction": line[201:202],
        "expiration_date": line[202:210],
        "quotation_factor": int(line[210:217]),
        "strike_price_points": b3_price_to_float(line[217:230]),
        "isin": line[230:242].strip(),
        "distribution_number": int(line[242:245]),
    }

def load_one_cotahist(path: Path) -> pd.DataFrame:
    rows = []
    with path.open("r", encoding="latin1") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n")
            if len(line) < 245:
                continue
            if line[0:2] != "01":
                continue
            rows.append(parse_cotahist_line(line))

    df = pd.DataFrame(rows)
    df["trade_date"] = pd.to_datetime(
        df["trade_date"], format="%Y%m%d", errors="coerce"
    )
    df["expiration_date"] = pd.to_datetime(
        df["expiration_date"], format="%Y%m%d", errors="coerce"
    )
    return df

def load_underlying_cotahist(path: Path) -> pd.DataFrame:
    """Carrega apenas dados do BOVA11 para economizar memória."""
    rows = []
    with path.open("r", encoding="latin1") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n")
            if len(line) < 245:
                continue
            if line[0:2] != "01":
                continue
            # Filtrar apenas BOVA11
            ticker = line[12:24].strip()
            if ticker.upper() != "BOVA11":
                continue
            rows.append(parse_cotahist_line(line))

    df = pd.DataFrame(rows)
    df["trade_date"] = pd.to_datetime(
        df["trade_date"], format="%Y%m%d", errors="coerce"
    )
    df["expiration_date"] = pd.to_datetime(
        df["expiration_date"], format="%Y%m%d", errors="coerce"
    )
    return df

def load_options_cotahist(path: Path) -> pd.DataFrame:
    """Carrega apenas opções BOVA para economizar memória."""
    rows = []
    with path.open("r", encoding="latin1") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n")
            if len(line) < 245:
                continue
            if line[0:2] != "01":
                continue
            # Filtrar apenas opções (market_type 70 ou 80) e relacionadas a BOVA
            market_type = int(line[24:27])
            if market_type not in [70, 80]:
                continue
            ticker = line[12:24].strip().upper()
            issuer = line[27:39].strip().upper()
            spec = line[39:49].strip().upper()
            if not (
                ticker.startswith("BOVA") or
                "BOVA" in issuer or
                "BOVA" in spec
            ):
                continue
            parsed = parse_cotahist_line(line)
            parsed["option_type"] = "CALL" if market_type == 70 else "PUT"
            rows.append(parsed)

    df = pd.DataFrame(rows)
    df["trade_date"] = pd.to_datetime(
        df["trade_date"], format="%Y%m%d", errors="coerce"
    )
    df["expiration_date"] = pd.to_datetime(
        df["expiration_date"], format="%Y%m%d", errors="coerce"
    )
    return df

def load_cotahist_for_year(target_year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Carrega dados do underlying de anos anteriores + atual (filtrado para BOVA11).
    Carrega opções apenas do ano atual (filtrado para opções BOVA).
    """
    underlying_dfs = []
    options_df = None

    for year in range(2024, target_year + 1):
        file_path = BASE_DIR / f"COTAHIST_A{year}.TXT"
        if not file_path.exists():
            print(f"[AVISO] Arquivo não encontrado: {file_path}")
            continue

        print(f"[INFO] Carregando underlying de {file_path}...")
        underlying = load_underlying_cotahist(file_path)
        underlying_dfs.append(underlying)

        # Opções apenas do ano atual
        if year == target_year:
            print(f"[INFO] Carregando opções de {file_path}...")
            options_df = load_options_cotahist(file_path)

    if not underlying_dfs:
        raise ValueError("Nenhum arquivo de underlying encontrado!")

    underlying_full = pd.concat(underlying_dfs, ignore_index=True).sort_values(["trade_date", "ticker"]).reset_index(drop=True)

    if options_df is None or options_df.empty:
        raise ValueError(f"Nenhum dado de opções encontrado para o ano {target_year}!")

    return underlying_full, options_df

# ============================================================
# BLACK-SCHOLES + GREGAS
# ============================================================

SQRT_2PI = math.sqrt(2.0 * math.pi)

def std_norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def std_norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / SQRT_2PI

def _bs_d1_d2(S, K, T, r, sigma):
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return d1, d2

def black_scholes_price(S, K, T, r, sigma, option_type):
    if pd.isna(S) or pd.isna(K) or pd.isna(T) or pd.isna(r) or pd.isna(sigma):
        return np.nan
    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        return np.nan

    d1, d2 = _bs_d1_d2(S, K, T, r, sigma)

    if option_type == "CALL":
        return S * std_norm_cdf(d1) - K * math.exp(-r * T) * std_norm_cdf(d2)
    else:
        return K * math.exp(-r * T) * std_norm_cdf(-d2) - S * std_norm_cdf(-d1)

def bs_vega(S, K, T, r, sigma):
    if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
        return 0.0
    d1, _ = _bs_d1_d2(S, K, T, r, sigma)
    return S * math.sqrt(T) * std_norm_pdf(d1)

# ============================================================
# VOLATILIDADE IMPLÍCITA — NEWTON-RAPHSON
# ============================================================

def implied_volatility(
    market_price, S, K, T, r, option_type,
    max_iter=IV_MAX_ITER,
    tol=IV_TOLERANCE,
) -> float:
    if (
        pd.isna(market_price)
        or pd.isna(S)
        or pd.isna(K)
        or pd.isna(T)
        or pd.isna(r)
    ):
        return np.nan
    if market_price <= 0 or S <= 0 or K <= 0 or T <= 0:
        return np.nan

    if option_type == "CALL":
        intrinsic = max(S - K * math.exp(-r * T), 0.0)
        if market_price > S:
            return np.nan
    else:
        intrinsic = max(K * math.exp(-r * T) - S, 0.0)
        if market_price > K * math.exp(-r * T):
            return np.nan

    if market_price < intrinsic - 0.01:
        return np.nan

    sigma = IV_INITIAL_GUESS

    for i in range(max_iter):
        price = black_scholes_price(S, K, T, r, sigma, option_type)
        if pd.isna(price):
            return np.nan

        diff = price - market_price

        if abs(diff) < tol:
            return sigma

        vega = bs_vega(S, K, T, r, sigma)

        if abs(vega) < 1e-12:
            return _iv_bisection(market_price, S, K, T, r, option_type)

        sigma = sigma - diff / vega

        if sigma <= IV_LOWER_BOUND:
            sigma = IV_LOWER_BOUND
        elif sigma >= IV_UPPER_BOUND:
            sigma = IV_UPPER_BOUND

    return _iv_bisection(market_price, S, K, T, r, option_type)

def _iv_bisection(
    market_price, S, K, T, r, option_type,
    lo=IV_LOWER_BOUND,
    hi=IV_UPPER_BOUND,
    max_iter=200,
    tol=IV_TOLERANCE,
) -> float:
    price_lo = black_scholes_price(S, K, T, r, lo, option_type)
    price_hi = black_scholes_price(S, K, T, r, hi, option_type)

    if pd.isna(price_lo) or pd.isna(price_hi):
        return np.nan

    if not (min(price_lo, price_hi) <= market_price <= max(price_lo, price_hi)):
        return np.nan

    for _ in range(max_iter):
        mid = (lo + hi) / 2.0
        price_mid = black_scholes_price(S, K, T, r, mid, option_type)
        if pd.isna(price_mid):
            return np.nan

        if abs(price_mid - market_price) < tol:
            return mid

        if price_mid > market_price:
            hi = mid
        else:
            lo = mid

    return (lo + hi) / 2.0

# ============================================================
# VOLATILIDADE HISTÓRICA
# ============================================================

def annualized_hist_vol(prices: pd.Series, window: int) -> pd.Series:
    logret = np.log(prices / prices.shift(1))
    return logret.rolling(window).std() * np.sqrt(252)

# ============================================================
# FILTROS
# ============================================================

def select_top15_period(options_df: pd.DataFrame) -> pd.DataFrame:
    agg = (
        options_df.groupby("ticker", as_index=False)
        .agg(
            option_type=("option_type", "first"),
            expiration_date=("expiration_date", "first"),
            strike=("strike_price", "first"),
            total_trade_count=("trade_count", "sum"),
            total_quantity=("quantity", "sum"),
            total_financial_volume=("financial_volume", "sum"),
            first_trade_date=("trade_date", "min"),
            last_trade_date=("trade_date", "max"),
        )
    )

    def norm(s):
        m = s.max()
        if pd.isna(m) or m == 0:
            return pd.Series(0, index=s.index)
        return s / m

    agg["score_trade_count"] = norm(agg["total_trade_count"])
    agg["score_quantity"] = norm(agg["total_quantity"])
    agg["score_financial_volume"] = norm(agg["total_financial_volume"])

    agg["liquidity_score"] = (
        0.50 * agg["score_financial_volume"]
        + 0.30 * agg["score_trade_count"]
        + 0.20 * agg["score_quantity"]
    )

    agg = agg.sort_values(
        ["liquidity_score", "total_financial_volume", "total_trade_count"],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    agg["rank_top15"] = agg.index + 1
    return agg.head(15).copy()

# ============================================================
# HELPERS PARA NOMES DINÂMICOS
# ============================================================

MESES_PT = {
    1: "jan", 2: "fev", 3: "mar", 4: "abr", 5: "mai", 6: "jun",
    7: "jul", 8: "ago", 9: "set", 10: "out", 11: "nov", 12: "dez",
}

def build_period_label(start_date: pd.Timestamp, end_date: pd.Timestamp) -> str:
    """
    Gera um label tipo 'jan_fev_mar_2026' a partir das datas reais.
    Se cruzar anos, inclui ambos.
    """
    months_seen = []
    current = start_date.to_period("M")
    end_period = end_date.to_period("M")

    while current <= end_period:
        months_seen.append((current.month, current.year))
        current += 1

    years = sorted(set(y for _, y in months_seen))
    month_names = "_".join(MESES_PT[m] for m, _ in months_seen)

    if len(years) == 1:
        return f"{month_names}_{years[0]}"
    else:
        return f"{month_names}_{years[0]}_{years[-1]}"

# ============================================================
# ROTINA PRINCIPAL
# ============================================================

def main(cotahist_path: str):
    path = Path(cotahist_path)
    if not path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")

    # Extrair ano do nome do arquivo (assume formato COTAHIST_A{ano}.TXT)
    filename = path.name
    if not filename.startswith("COTAHIST_A") or not filename.endswith(".TXT"):
        raise ValueError("Nome do arquivo deve ser COTAHIST_A{ano}.TXT")

    try:
        target_year = int(filename[10:-4])  # COTAHIST_A2026.TXT -> 2026
    except ValueError:
        raise ValueError("Não foi possível extrair o ano do nome do arquivo")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    risk_free_rate = fetch_selic_meta_from_bcb()

    underlying_full, options = load_cotahist_for_year(target_year)

    # Detecta período automaticamente a partir dos dados do ano atual
    options_current = options[options["trade_date"].dt.year == target_year]

    if options_current.empty:
        raise ValueError(f"Nenhum dado de opções encontrado para o ano {target_year}!")

    START_DATE = options_current["trade_date"].min()
    END_DATE = options_current["trade_date"].max()

    period_label = build_period_label(START_DATE, END_DATE)

    print(f"[INFO] Período detectado: {START_DATE.strftime('%d/%m/%Y')} "
          f"até {END_DATE.strftime('%d/%m/%Y')} ({period_label})")

    # Série completa do BOVA11 para calcular volatilidades
    underlying_daily_full = (
        underlying_full.groupby("trade_date", as_index=False)
        .agg(
            bova11_close=("close_price", "first"),
            bova11_avg=("avg_price", "first"),
            bova11_trade_count=("trade_count", "sum"),
            bova11_quantity=("quantity", "sum"),
            bova11_financial_volume=("financial_volume", "sum"),
        )
        .sort_values("trade_date")
    )

    # As 3 volatilidades históricas
    underlying_daily_full["sigma_21"] = annualized_hist_vol(
        underlying_daily_full["bova11_close"], 21
    )
    underlying_daily_full["sigma_63"] = annualized_hist_vol(
        underlying_daily_full["bova11_close"], 63
    )
    underlying_daily_full["sigma_126"] = annualized_hist_vol(
        underlying_daily_full["bova11_close"], 126
    )

    # Recorte do período de interesse
    options_period = options[
        (options["trade_date"] >= START_DATE) & (options["trade_date"] <= END_DATE)
    ].copy()

    options_period = options_period[
        (options_period["close_price"] > 0)
        & (options_period["strike_price"] > 0)
        & options_period["expiration_date"].notna()
        & (options_period["expiration_date"] >= options_period["trade_date"])
    ].copy()

    # Top 15 do período
    top15 = select_top15_period(options_period)
    work = options_period.merge(top15[["ticker"]], on="ticker", how="inner").copy()

    # Preço observado ponderado
    work["weight_main"] = np.where(
        work["quantity"] > 0, work["quantity"], work["trade_count"]
    )
    work["weight_main"] = np.where(
        work["weight_main"] > 0, work["weight_main"], 1
    )

    # Agregação diária por contrato
    def agg_daily_contract(g):
        return pd.Series(
            {
                "trade_date": g["trade_date"].iloc[0],
                "ticker": g["ticker"].iloc[0],
                "option_type": g["option_type"].iloc[0],
                "expiration_date": g["expiration_date"].iloc[0],
                "strike": g["strike_price"].iloc[0],
                "weighted_price_contract": np.average(
                    g["close_price"], weights=g["weight_main"]
                ),
                "sum_trade_count": g["trade_count"].sum(),
                "sum_quantity": g["quantity"].sum(),
                "sum_financial_volume": g["financial_volume"].sum(),
            }
        )

    daily_contract = (
        work.groupby(
            ["trade_date", "ticker"], as_index=False, group_keys=False
        )
        .apply(agg_daily_contract)
        .reset_index(drop=True)
    )

    daily_contract["trade_date"] = pd.to_datetime(daily_contract["trade_date"])
    daily_contract["expiration_date"] = pd.to_datetime(
        daily_contract["expiration_date"]
    )

    # Junta com o BOVA11
    final_df = daily_contract.merge(
        underlying_daily_full[
            [
                "trade_date",
                "bova11_close",
                "bova11_avg",
                "bova11_trade_count",
                "bova11_quantity",
                "bova11_financial_volume",
                "sigma_21",
                "sigma_63",
                "sigma_126",
            ]
        ],
        on="trade_date",
        how="left",
    )

    final_df = final_df.merge(
        top15[["ticker", "rank_top15", "liquidity_score"]],
        on="ticker",
        how="left",
    )

    # Dias úteis até o vencimento (calendário ANBIMA)
    final_df["bus_days_to_maturity"] = final_df.apply(
        lambda row: business_days_between(
            row["trade_date"], row["expiration_date"]
        ),
        axis=1,
    )
    final_df["days_to_maturity_corridos"] = (
        final_df["expiration_date"] - final_df["trade_date"]
    ).dt.days
    final_df["T_years"] = final_df["bus_days_to_maturity"] / 252.0
    final_df["risk_free_rate"] = risk_free_rate
    final_df["option_price_obs"] = final_df["weighted_price_contract"]

    # Volatilidade implícita
    print("[INFO] Calculando volatilidade implícita (pode levar alguns segundos)...")

    final_df["sigma_iv"] = final_df.apply(
        lambda row: implied_volatility(
            market_price=row["option_price_obs"],
            S=row["bova11_close"],
            K=row["strike"],
            T=row["T_years"],
            r=row["risk_free_rate"],
            option_type=row["option_type"],
        ),
        axis=1,
    )

    iv_ok = final_df["sigma_iv"].notna().sum()
    iv_fail = final_df["sigma_iv"].isna().sum()
    print(f"[INFO] IV calculada: {iv_ok} OK, {iv_fail} sem convergência")

    # BS com IV
    final_df["bs_price_iv"] = final_df.apply(
        lambda row: black_scholes_price(
            row["bova11_close"],
            row["strike"],
            row["T_years"],
            row["risk_free_rate"],
            row["sigma_iv"],
            row["option_type"],
        ),
        axis=1,
    )
    final_df["abs_error_bs_iv"] = (
        final_df["option_price_obs"] - final_df["bs_price_iv"]
    ).abs()
    final_df["rel_error_bs_iv"] = final_df["abs_error_bs_iv"] / final_df[
        "option_price_obs"
    ].replace(0, np.nan)

    # BS com volatilidades históricas
    for window_label, sigma_col in [("21", "sigma_21"), ("63", "sigma_63"), ("126", "sigma_126")]:
        final_df[f"bs_price_{window_label}"] = final_df.apply(
            lambda row, sc=sigma_col: black_scholes_price(
                row["bova11_close"],
                row["strike"],
                row["T_years"],
                row["risk_free_rate"],
                row[sc],
                row["option_type"],
            ),
            axis=1,
        )
        final_df[f"abs_error_bs_{window_label}"] = (
            final_df["option_price_obs"] - final_df[f"bs_price_{window_label}"]
        ).abs()
        final_df[f"rel_error_bs_{window_label}"] = (
            final_df[f"abs_error_bs_{window_label}"]
            / final_df["option_price_obs"].replace(0, np.nan)
        )

    # Spread IV vs HV
    final_df["iv_minus_hv21"] = final_df["sigma_iv"] - final_df["sigma_21"]
    final_df["iv_minus_hv63"] = final_df["sigma_iv"] - final_df["sigma_63"]
    final_df["iv_minus_hv126"] = final_df["sigma_iv"] - final_df["sigma_126"]

    # Ordenação final
    final_df = final_df.sort_values(
        ["rank_top15", "trade_date", "ticker"]
    ).reset_index(drop=True)

    # Saídas (nomes dinâmicos)
    suffix = f"periodo_{period_label}_3vols_{target_year}"

    file_top15 = OUTPUT_DIR / f"bova11_top15_{suffix}.csv"
    file_final = OUTPUT_DIR / f"bova11_tabela_final_top15_{suffix}.csv"
    file_resumo = OUTPUT_DIR / f"bova11_resumo_top15_{suffix}.csv"

    top15.to_csv(file_top15, index=False, quoting=csv.QUOTE_MINIMAL)
    final_df.to_csv(file_final, index=False, quoting=csv.QUOTE_MINIMAL)

    # Resumo
    resumo = pd.DataFrame(
        [
            {"item": "periodo_inicio", "valor": START_DATE.strftime("%Y-%m-%d")},
            {"item": "periodo_fim", "valor": END_DATE.strftime("%Y-%m-%d")},
            {"item": "taxa_selic_utilizada", "valor": risk_free_rate},
            {"item": "contratos_top15", "valor": len(top15)},
            {"item": "datas_na_tabela", "valor": final_df["trade_date"].nunique()},
            {"item": "linhas_tabela_final", "valor": len(final_df)},
            {"item": "linhas_com_iv", "valor": iv_ok},
            {"item": "linhas_sem_iv", "valor": iv_fail},
            {"item": "iv_media", "valor": final_df["sigma_iv"].mean()},
            {"item": "iv_mediana", "valor": final_df["sigma_iv"].median()},
            {"item": "iv_min", "valor": final_df["sigma_iv"].min()},
            {"item": "iv_max", "valor": final_df["sigma_iv"].max()},
            {"item": "erro_medio_abs_iv", "valor": final_df["abs_error_bs_iv"].mean()},
            {"item": "erro_medio_abs_21", "valor": final_df["abs_error_bs_21"].mean()},
            {"item": "erro_medio_abs_63", "valor": final_df["abs_error_bs_63"].mean()},
            {"item": "erro_medio_abs_126", "valor": final_df["abs_error_bs_126"].mean()},
            {"item": "erro_medio_rel_iv", "valor": final_df["rel_error_bs_iv"].mean()},
            {"item": "erro_medio_rel_21", "valor": final_df["rel_error_bs_21"].mean()},
            {"item": "erro_medio_rel_63", "valor": final_df["rel_error_bs_63"].mean()},
            {"item": "erro_medio_rel_126", "valor": final_df["rel_error_bs_126"].mean()},
            {"item": "spread_medio_iv_hv21", "valor": final_df["iv_minus_hv21"].mean()},
            {"item": "spread_medio_iv_hv63", "valor": final_df["iv_minus_hv63"].mean()},
            {"item": "spread_medio_iv_hv126", "valor": final_df["iv_minus_hv126"].mean()},
            {"item": "linhas_sem_bs_21", "valor": final_df["bs_price_21"].isna().sum()},
            {"item": "linhas_sem_bs_63", "valor": final_df["bs_price_63"].isna().sum()},
            {"item": "linhas_sem_bs_126", "valor": final_df["bs_price_126"].isna().sum()},
        ]
    )
    resumo.to_csv(file_resumo, index=False)

    print(f"\nArquivos gerados com sucesso para {target_year}:")
    print(f"  {file_top15}")
    print(f"  {file_final}")
    print(f"  {file_resumo}")

    # Diagnóstico rápido no console
    print(f"\n{'='*60}")
    print("DIAGNÓSTICO RÁPIDO")
    print(f"{'='*60}")
    print(f"Período:               {START_DATE.strftime('%d/%m/%Y')} a {END_DATE.strftime('%d/%m/%Y')}")
    print(f"Selic utilizada:       {risk_free_rate*100:.2f}%")
    print(f"Linhas totais:         {len(final_df)}")
    print(f"IV calculada em:       {iv_ok}/{iv_ok+iv_fail} linhas")
    print(f"IV média:              {final_df['sigma_iv'].mean()*100:.2f}%")
    print(f"HV21 média (período):  {final_df['sigma_21'].mean()*100:.2f}%")
    print(f"HV63 média (período):  {final_df['sigma_63'].mean()*100:.2f}%")
    print(f"HV126 média (período): {final_df['sigma_126'].mean()*100:.2f}%")
    print(f"Spread IV-HV21 médio:  {final_df['iv_minus_hv21'].mean()*100:+.2f}pp")
    print(f"Spread IV-HV63 médio:  {final_df['iv_minus_hv63'].mean()*100:+.2f}pp")
    print(f"Spread IV-HV126 médio: {final_df['iv_minus_hv126'].mean()*100:+.2f}pp")
    print(f"Erro médio abs BS(IV): {final_df['abs_error_bs_iv'].mean():.6f}")
    print(f"  (deve ser ~0, pois IV é extraída do próprio preço)")
    print(f"{'='*60}")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Uso: python b3_pipeline_one_txt.py <caminho_para_COTAHIST_Aano.TXT>")
        sys.exit(1)

    cotahist_path = sys.argv[1]
    main(cotahist_path)