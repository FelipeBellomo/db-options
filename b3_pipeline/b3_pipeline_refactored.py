"""
B3 Options Pipeline - Refactored Version

Este módulo implementa um pipeline para análise de opções BOVA11 da B3,
aplicando princípios SOLID e padrões de design para alta coesão e baixo acoplamento.

Arquitetura:
- Strategy Pattern: Modelos de precificação e solvers de volatilidade
- Repository Pattern: Acesso a dados externos (API BCB, arquivos COTAHIST)
- Facade/Service Layer: Pipeline orquestradora
"""

from __future__ import annotations

import csv
import math
import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Protocol, Tuple
from datetime import datetime, timedelta
import warnings

import numpy as np
import pandas as pd
import requests
from bizdays import Calendar

warnings.filterwarnings("ignore", category=FutureWarning)

# ============================================================
# CONFIGURAÇÕES GLOBAIS
# ============================================================

BASE_DIR = Path(".")
OUTPUT_DIR = BASE_DIR / "saida_b3"
RISK_FREE_RATE_FALLBACK = 0.15
CAL_ANBIMA = Calendar.load("ANBIMA")

# Parâmetros do solver de IV
IV_MAX_ITER = 100
IV_TOLERANCE = 1e-8
IV_LOWER_BOUND = 0.01
IV_UPPER_BOUND = 5.00
IV_INITIAL_GUESS = 0.30

# ============================================================
# MODELOS DE DADOS
# ============================================================

@dataclass
class OptionData:
    """Dados de uma opção."""
    ticker: str
    option_type: str
    expiration_date: pd.Timestamp
    strike: float
    close_price: float
    trade_date: pd.Timestamp
    quantity: int
    trade_count: int
    financial_volume: float

@dataclass
class UnderlyingData:
    """Dados do underlying BOVA11."""
    trade_date: pd.Timestamp
    close_price: float
    avg_price: float
    trade_count: int
    quantity: int
    financial_volume: float

@dataclass
class VolatilityData:
    """Dados de volatilidade."""
    sigma_21: Optional[float]
    sigma_63: Optional[float]
    sigma_126: Optional[float]

@dataclass
class PricingResult:
    """Resultado de precificação."""
    option_price: float
    implied_vol: Optional[float]
    bs_price_iv: Optional[float]
    bs_price_21: Optional[float]
    bs_price_63: Optional[float]
    bs_price_126: Optional[float]

# ============================================================
# STRATEGY PATTERN - MODELOS MATEMÁTICOS
# ============================================================

class PricingModel(ABC):
    """Interface para modelos de precificação de opções."""

    @abstractmethod
    def price(
        self,
        S: float,
        K: float,
        T: float,
        r: float,
        sigma: float,
        option_type: str
    ) -> float:
        """Calcula o preço da opção."""
        pass

    @abstractmethod
    def vega(self, S: float, K: float, T: float, r: float, sigma: float) -> float:
        """Calcula o Vega da opção."""
        pass

class BlackScholesModel(PricingModel):
    """Implementação do modelo Black-Scholes."""

    SQRT_2PI = math.sqrt(2.0 * math.pi)

    @staticmethod
    def _std_norm_cdf(x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    @staticmethod
    def _std_norm_pdf(x: float) -> float:
        return math.exp(-0.5 * x * x) / BlackScholesModel.SQRT_2PI

    def _bs_d1_d2(self, S: float, K: float, T: float, r: float, sigma: float) -> Tuple[float, float]:
        d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
        d2 = d1 - sigma * math.sqrt(T)
        return d1, d2

    def price(self, S: float, K: float, T: float, r: float, sigma: float, option_type: str) -> float:
        if pd.isna(S) or pd.isna(K) or pd.isna(T) or pd.isna(r) or pd.isna(sigma):
            return np.nan
        if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
            return np.nan

        d1, d2 = self._bs_d1_d2(S, K, T, r, sigma)

        if option_type.upper() == "CALL":
            return S * self._std_norm_cdf(d1) - K * math.exp(-r * T) * self._std_norm_cdf(d2)
        else:
            return K * math.exp(-r * T) * self._std_norm_cdf(-d2) - S * self._std_norm_cdf(-d1)

    def vega(self, S: float, K: float, T: float, r: float, sigma: float) -> float:
        if S <= 0 or K <= 0 or T <= 0 or sigma <= 0:
            return 0.0
        d1, _ = self._bs_d1_d2(S, K, T, r, sigma)
        return S * math.sqrt(T) * self._std_norm_pdf(d1)

class VolatilitySolver(ABC):
    """Interface para solvers de volatilidade implícita."""

    @abstractmethod
    def solve(
        self,
        market_price: float,
        S: float,
        K: float,
        T: float,
        r: float,
        option_type: str
    ) -> Optional[float]:
        """Resolve a volatilidade implícita."""
        pass

class NewtonRaphsonSolver(VolatilitySolver):
    """Solver usando método de Newton-Raphson."""

    def __init__(self, pricing_model: PricingModel):
        self.pricing_model = pricing_model

    def solve(
        self,
        market_price: float,
        S: float,
        K: float,
        T: float,
        r: float,
        option_type: str
    ) -> Optional[float]:
        if (
            pd.isna(market_price) or pd.isna(S) or pd.isna(K) or pd.isna(T) or pd.isna(r)
        ):
            return None
        if market_price <= 0 or S <= 0 or K <= 0 or T <= 0:
            return None

        sigma = IV_INITIAL_GUESS

        for _ in range(IV_MAX_ITER):
            price = self.pricing_model.price(S, K, T, r, sigma, option_type)
            if pd.isna(price):
                return None

            diff = price - market_price
            if abs(diff) < IV_TOLERANCE:
                return sigma

            vega = self.pricing_model.vega(S, K, T, r, sigma)
            if abs(vega) < 1e-12:
                return self._bisection_fallback(market_price, S, K, T, r, option_type)

            sigma = sigma - diff / vega
            sigma = max(IV_LOWER_BOUND, min(IV_UPPER_BOUND, sigma))

        return self._bisection_fallback(market_price, S, K, T, r, option_type)

    def _bisection_fallback(
        self,
        market_price: float,
        S: float,
        K: float,
        T: float,
        r: float,
        option_type: str
    ) -> Optional[float]:
        """Fallback usando bisseção."""
        price_lo = self.pricing_model.price(S, K, T, r, IV_LOWER_BOUND, option_type)
        price_hi = self.pricing_model.price(S, K, T, r, IV_UPPER_BOUND, option_type)

        if pd.isna(price_lo) or pd.isna(price_hi):
            return None

        if not (min(price_lo, price_hi) <= market_price <= max(price_lo, price_hi)):
            return None

        lo, hi = IV_LOWER_BOUND, IV_UPPER_BOUND
        for _ in range(200):
            mid = (lo + hi) / 2.0
            price_mid = self.pricing_model.price(S, K, T, r, mid, option_type)
            if pd.isna(price_mid):
                return None

            if abs(price_mid - market_price) < IV_TOLERANCE:
                return mid

            if price_mid > market_price:
                hi = mid
            else:
                lo = mid

        return (lo + hi) / 2.0

# ============================================================
# REPOSITORY PATTERN - ACESSO A DADOS
# ============================================================

class SelicRepository:
    """Repository para dados da taxa Selic via API do BCB."""

    def get_selic_rate(self) -> float:
        """Obtém a taxa Selic atual."""
        url = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json"
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            dados = resp.json()
            if dados and len(dados) > 0:
                taxa_pct = float(dados[-1]["valor"])
                taxa_decimal = taxa_pct / 100.0
                print(f"[INFO] Selic Meta obtida: {taxa_pct:.2f}% a.a.")
                return taxa_decimal
        except Exception as e:
            print(f"[AVISO] Falha ao obter Selic: {e}")

        print(f"[AVISO] Usando taxa fallback: {RISK_FREE_RATE_FALLBACK * 100:.2f}% a.a.")
        return RISK_FREE_RATE_FALLBACK

class CotahistRepository:
    """Repository para dados COTAHIST da B3."""

    def parse_cotahist_line(self, line: str) -> dict:
        """Parse uma linha do COTAHIST."""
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
            "open_price": self._b3_price_to_float(line[56:69]),
            "high_price": self._b3_price_to_float(line[69:82]),
            "low_price": self._b3_price_to_float(line[82:95]),
            "avg_price": self._b3_price_to_float(line[95:108]),
            "close_price": self._b3_price_to_float(line[108:121]),
            "best_bid": self._b3_price_to_float(line[121:134]),
            "best_ask": self._b3_price_to_float(line[134:147]),
            "trade_count": int(line[147:152]),
            "quantity": int(line[152:170]),
            "financial_volume": self._b3_price_to_float(line[170:188]),
            "strike_price": self._b3_price_to_float(line[188:201]),
            "strike_price_correction": line[201:202],
            "expiration_date": line[202:210],
            "quotation_factor": int(line[210:217]),
            "strike_price_points": self._b3_price_to_float(line[217:230]),
            "isin": line[230:242].strip(),
            "distribution_number": int(line[242:245]),
        }

    @staticmethod
    def _b3_price_to_float(value: str) -> Optional[float]:
        if not value or value.strip() == "":
            return None
        s = "".join(ch for ch in value.strip() if ch.isdigit() or ch == "-")
        if not s:
            return None
        return int(s) / 100.0

    def load_underlying(self, path: Path) -> List[UnderlyingData]:
        """Carrega dados do BOVA11."""
        data = []
        with path.open("r", encoding="latin1") as f:
            for raw_line in f:
                line = raw_line.rstrip("\n")
                if len(line) < 245 or line[0:2] != "01":
                    continue
                if line[12:24].strip().upper() != "BOVA11":
                    continue
                parsed = self.parse_cotahist_line(line)
                data.append(UnderlyingData(
                    trade_date=pd.to_datetime(parsed["trade_date"], format="%Y%m%d"),
                    close_price=parsed["close_price"],
                    avg_price=parsed["avg_price"],
                    trade_count=parsed["trade_count"],
                    quantity=parsed["quantity"],
                    financial_volume=parsed["financial_volume"]
                ))
        return data

    def load_options(self, path: Path) -> List[OptionData]:
        """Carrega dados de opções BOVA."""
        data = []
        with path.open("r", encoding="latin1") as f:
            for raw_line in f:
                line = raw_line.rstrip("\n")
                if len(line) < 245 or line[0:2] != "01":
                    continue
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
                parsed = self.parse_cotahist_line(line)
                data.append(OptionData(
                    ticker=parsed["ticker"],
                    option_type="CALL" if market_type == 70 else "PUT",
                    expiration_date=pd.to_datetime(parsed["expiration_date"], format="%Y%m%d"),
                    strike=parsed["strike_price"],
                    close_price=parsed["close_price"],
                    trade_date=pd.to_datetime(parsed["trade_date"], format="%Y%m%d"),
                    quantity=parsed["quantity"],
                    trade_count=parsed["trade_count"],
                    financial_volume=parsed["financial_volume"]
                ))
        return data

# ============================================================
# SERVICE LAYER / FACADE
# ============================================================

class B3Pipeline:
    """
    Pipeline orquestradora para análise de opções BOVA11.

    Encapsula toda a lógica de negócio, utilizando os padrões Strategy e Repository.
    """

    def __init__(
        self,
        pricing_model: PricingModel,
        volatility_solver: VolatilitySolver,
        selic_repo: SelicRepository,
        cotahist_repo: CotahistRepository
    ):
        self.pricing_model = pricing_model
        self.volatility_solver = volatility_solver
        self.selic_repo = selic_repo
        self.cotahist_repo = cotahist_repo

    def run_pipeline(self, cotahist_path: str) -> None:
        """Executa o pipeline completo de análise."""
        path = Path(cotahist_path)
        if not path.exists():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")

        # Extrair ano
        filename = path.name
        if not filename.startswith("COTAHIST_A") or not filename.endswith(".TXT"):
            raise ValueError("Nome do arquivo deve ser COTAHIST_A{ano}.TXT")
        target_year = int(filename[10:-4])

        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        # Obter taxa Selic
        risk_free_rate = self.selic_repo.get_selic_rate()

        # Carregar dados
        underlying_data = []
        options_data = []

        for year in range(2024, target_year + 1):
            file_path = BASE_DIR / f"COTAHIST_A{year}.TXT"
            if not file_path.exists():
                print(f"[AVISO] Arquivo não encontrado: {file_path}")
                continue

            print(f"[INFO] Carregando underlying de {file_path}...")
            underlying_data.extend(self.cotahist_repo.load_underlying(file_path))

            if year == target_year:
                print(f"[INFO] Carregando opções de {file_path}...")
                options_data = self.cotahist_repo.load_options(file_path)

        if not underlying_data:
            raise ValueError("Nenhum dado de underlying encontrado!")

        # Converter para DataFrames
        underlying_df = pd.DataFrame([u.__dict__ for u in underlying_data])
        options_df = pd.DataFrame([o.__dict__ for o in options_data])

        # Filtrar últimos 7 dias
        current_date = pd.Timestamp(datetime.now().date())
        end_date = current_date
        start_date = end_date - pd.Timedelta(days=7)

        print(f"[INFO] Filtrando período: {start_date.strftime('%d/%m/%Y')} "
              f"até {end_date.strftime('%d/%m/%Y')} (últimos 7 dias)")

        # Processar underlying
        underlying_daily = (
            underlying_df.groupby("trade_date", as_index=False)
            .agg({
                "close_price": "first",
                "avg_price": "first",
                "trade_count": "sum",
                "quantity": "sum",
                "financial_volume": "sum"
            })
            .sort_values("trade_date")
        )

        # Calcular volatilidades
        underlying_daily["sigma_21"] = self._calculate_historical_vol(underlying_daily["close_price"], 21)
        underlying_daily["sigma_63"] = self._calculate_historical_vol(underlying_daily["close_price"], 63)
        underlying_daily["sigma_126"] = self._calculate_historical_vol(underlying_daily["close_price"], 126)

        # Filtrar opções do período
        options_period = options_df[
            (options_df["trade_date"] >= start_date) &
            (options_df["trade_date"] <= end_date) &
            (options_df["close_price"] > 0) &
            (options_df["strike"] > 0) &
            options_df["expiration_date"].notna() &
            (options_df["expiration_date"] >= options_df["trade_date"])
        ].copy()

        if options_period.empty:
            print("[AVISO] Nenhum dado de opções encontrado nos últimos 7 dias.")
            return

        # Selecionar top 15
        top15 = self._select_top15(options_period)

        # Agregar dados diários
        work = options_period.merge(pd.DataFrame({"ticker": top15["ticker"]}), on="ticker")
        daily_contract = self._aggregate_daily_contracts(work)

        # Juntar com underlying
        final_df = daily_contract.merge(
            underlying_daily[["trade_date", "close_price", "avg_price", "trade_count", "quantity", "financial_volume", "sigma_21", "sigma_63", "sigma_126"]],
            on="trade_date",
            how="left"
        ).merge(
            top15[["ticker", "rank_top15", "liquidity_score"]],
            on="ticker",
            how="left"
        )

        # Calcular dias úteis
        final_df["bus_days_to_maturity"] = final_df.apply(
            lambda row: self._business_days_between(row["trade_date"], row["expiration_date"]),
            axis=1
        )
        final_df["T_years"] = final_df["bus_days_to_maturity"] / 252.0
        final_df["risk_free_rate"] = risk_free_rate

        # Calcular IV
        print("[INFO] Calculando volatilidade implícita...")
        final_df["sigma_iv"] = final_df.apply(
            lambda row: self.volatility_solver.solve(
                row["weighted_price_contract"],
                row["close_price"],
                row["strike"],
                row["T_years"],
                risk_free_rate,
                row["option_type"]
            ),
            axis=1
        )

        iv_ok = final_df["sigma_iv"].notna().sum()
        print(f"[INFO] IV calculada: {iv_ok} OK, {final_df['sigma_iv'].isna().sum()} sem convergência")

        # Calcular preços BS
        for sigma_col, label in [("sigma_iv", "iv"), ("sigma_21", "21"), ("sigma_63", "63"), ("sigma_126", "126")]:
            final_df[f"bs_price_{label}"] = final_df.apply(
                lambda row: self.pricing_model.price(
                    row["close_price"],
                    row["strike"],
                    row["T_years"],
                    risk_free_rate,
                    row[sigma_col],
                    row["option_type"]
                ) if pd.notna(row[sigma_col]) else np.nan,
                axis=1
            )

        # Calcular erros
        for label in ["iv", "21", "63", "126"]:
            final_df[f"abs_error_bs_{label}"] = (
                final_df["weighted_price_contract"] - final_df[f"bs_price_{label}"]
            ).abs()
            final_df[f"rel_error_bs_{label}"] = final_df[f"abs_error_bs_{label}"] / final_df["weighted_price_contract"].replace(0, np.nan)

        # Spreads
        final_df["iv_minus_hv21"] = final_df["sigma_iv"] - final_df["sigma_21"]
        final_df["iv_minus_hv63"] = final_df["sigma_iv"] - final_df["sigma_63"]
        final_df["iv_minus_hv126"] = final_df["sigma_iv"] - final_df["sigma_126"]

        # Ordenar
        final_df = final_df.sort_values(["rank_top15", "trade_date", "ticker"]).reset_index(drop=True)

        # Salvar saídas
        suffix = f"periodo_ultimos_7_dias_3vols_{target_year}"
        self._save_outputs(final_df, top15, start_date, end_date, risk_free_rate, suffix)

    def _calculate_historical_vol(self, prices: pd.Series, window: int) -> pd.Series:
        """Calcula volatilidade histórica."""
        logret = np.log(prices / prices.shift(1))
        return logret.rolling(window).std() * np.sqrt(252)

    def _select_top15(self, options_df: pd.DataFrame) -> pd.DataFrame:
        """Seleciona top 15 contratos por liquidez."""
        agg = (
            options_df.groupby("ticker", as_index=False)
            .agg({
                "option_type": "first",
                "expiration_date": "first",
                "strike": "first",
                "trade_count": "sum",
                "quantity": "sum",
                "financial_volume": "sum",
                "trade_date": ["min", "max"]
            })
        )
        agg.columns = ["ticker", "option_type", "expiration_date", "strike", "total_trade_count", "total_quantity", "total_financial_volume", "first_trade_date", "last_trade_date"]

        def norm(s):
            m = s.max()
            return s / m if pd.notna(m) and m != 0 else pd.Series(0, index=s.index)

        agg["score_trade_count"] = norm(agg["total_trade_count"])
        agg["score_quantity"] = norm(agg["total_quantity"])
        agg["score_financial_volume"] = norm(agg["total_financial_volume"])
        agg["liquidity_score"] = 0.5 * agg["score_financial_volume"] + 0.3 * agg["score_trade_count"] + 0.2 * agg["score_quantity"]

        agg = agg.sort_values(["liquidity_score", "total_financial_volume", "total_trade_count"], ascending=[False, False, False]).reset_index(drop=True)
        agg["rank_top15"] = agg.index + 1
        return agg.head(15)

    def _aggregate_daily_contracts(self, work: pd.DataFrame) -> pd.DataFrame:
        """Agrega contratos por dia."""
        work["weight_main"] = np.where(work["quantity"] > 0, work["quantity"], work["trade_count"])
        work["weight_main"] = np.where(work["weight_main"] > 0, work["weight_main"], 1)

        def agg_func(g):
            return pd.Series({
                "trade_date": g["trade_date"].iloc[0],
                "ticker": g["ticker"].iloc[0],
                "option_type": g["option_type"].iloc[0],
                "expiration_date": g["expiration_date"].iloc[0],
                "strike": g["strike"].iloc[0],
                "weighted_price_contract": np.average(g["close_price"], weights=g["weight_main"]),
                "sum_trade_count": g["trade_count"].sum(),
                "sum_quantity": g["quantity"].sum(),
                "sum_financial_volume": g["financial_volume"].sum(),
            })

        return work.groupby(["trade_date", "ticker"], as_index=False, group_keys=False).apply(agg_func).reset_index(drop=True)

    def _business_days_between(self, date_from, date_to) -> int:
        """Calcula dias úteis entre datas."""
        try:
            d1 = date_from.date() if hasattr(date_from, "date") else date_from
            d2 = date_to.date() if hasattr(date_to, "date") else date_to
            return CAL_ANBIMA.bizdays(d1, d2)
        except:
            return int(np.busday_count(np.datetime64(date_from, "D"), np.datetime64(date_to, "D")))

    def _save_outputs(self, final_df: pd.DataFrame, top15: pd.DataFrame, start_date: pd.Timestamp, end_date: pd.Timestamp, risk_free_rate: float, suffix: str) -> None:
        """Salva os arquivos de saída."""
        file_top15 = OUTPUT_DIR / f"bova11_top15_{suffix}.csv"
        file_final = OUTPUT_DIR / f"bova11_tabela_final_top15_{suffix}.csv"
        file_resumo = OUTPUT_DIR / f"bova11_resumo_top15_{suffix}.csv"

        top15.to_csv(file_top15, index=False, quoting=csv.QUOTE_MINIMAL)
        final_df.to_csv(file_final, index=False, quoting=csv.QUOTE_MINIMAL)

        # Resumo
        resumo_data = [
            {"item": "periodo_inicio", "valor": start_date.strftime("%Y-%m-%d")},
            {"item": "periodo_fim", "valor": end_date.strftime("%Y-%m-%d")},
            {"item": "taxa_selic_utilizada", "valor": risk_free_rate},
            {"item": "contratos_top15", "valor": len(top15)},
            {"item": "datas_na_tabela", "valor": final_df["trade_date"].nunique()},
            {"item": "linhas_tabela_final", "valor": len(final_df)},
            {"item": "linhas_com_iv", "valor": final_df["sigma_iv"].notna().sum()},
            {"item": "linhas_sem_iv", "valor": final_df["sigma_iv"].isna().sum()},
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
        resumo = pd.DataFrame(resumo_data)
        resumo.to_csv(file_resumo, index=False)

        print(f"\nArquivos gerados com sucesso para {suffix.split('_')[-1]} (últimos 7 dias):")
        print(f"  {file_top15}")
        print(f"  {file_final}")
        print(f"  {file_resumo}")

        # Diagnóstico
        print(f"\n{'='*60}")
        print("DIAGNÓSTICO RÁPIDO")
        print(f"{'='*60}")
        print(f"Período:               {start_date.strftime('%d/%m/%Y')} a {end_date.strftime('%d/%m/%Y')}")
        print(f"Selic utilizada:       {risk_free_rate*100:.2f}%")
        print(f"Linhas totais:         {len(final_df)}")
        print(f"IV calculada em:       {final_df['sigma_iv'].notna().sum()}/{len(final_df)} linhas")
        print(f"IV média:              {final_df['sigma_iv'].mean()*100:.2f}%")
        print(f"HV21 média:            {final_df['sigma_21'].mean()*100:.2f}%")
        print(f"HV63 média:            {final_df['sigma_63'].mean()*100:.2f}%")
        print(f"HV126 média:           {final_df['sigma_126'].mean()*100:.2f}%")
        print(f"Spread IV-HV21 médio:  {final_df['iv_minus_hv21'].mean()*100:+.2f}pp")
        print(f"Spread IV-HV63 médio:  {final_df['iv_minus_hv63'].mean()*100:+.2f}pp")
        print(f"Spread IV-HV126 médio: {final_df['iv_minus_hv126'].mean()*100:+.2f}pp")
        print(f"Erro médio abs BS(IV): {final_df['abs_error_bs_iv'].mean():.6f}")
        print(f"{'='*60}")

# ============================================================
# PONTO DE ENTRADA
# ============================================================

def main():
    if len(sys.argv) != 2:
        print("Uso: python b3_pipeline_refactored.py <caminho_para_COTAHIST_Aano.TXT>")
        sys.exit(1)

    # Instanciar dependências
    pricing_model = BlackScholesModel()
    volatility_solver = NewtonRaphsonSolver(pricing_model)
    selic_repo = SelicRepository()
    cotahist_repo = CotahistRepository()

    # Criar pipeline
    pipeline = B3Pipeline(pricing_model, volatility_solver, selic_repo, cotahist_repo)

    # Executar
    pipeline.run_pipeline(sys.argv[1])

if __name__ == "__main__":
    main()