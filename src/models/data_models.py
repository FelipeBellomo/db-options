"""
Modelos de dados para o sistema B3 Options Pipeline.

Este módulo contém as dataclasses que representam as entidades
do domínio de análise de opções.
"""

from dataclasses import dataclass
from typing import Optional
import pandas as pd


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
    underlying_price: float | None = None
    implied_vol: float | None = None
    historical_vol: float | None = None
    weekly_log_return: float | None = None
    days_to_expiry: int | None = None
    sigma_21: float | None = None
    sigma_63: float | None = None
    sigma_126: float | None = None
    iv_minus_hv21: float | None = None
    iv_minus_hv63: float | None = None
    iv_minus_hv126: float | None = None
    p_calibrado: float | None = None
    p_calibrado_metodo: str | None = None
    bs_preco_modificado: float | None = None
    bs_preco_modificado_erro_abs: float | None = None
    bs_preco_modificado_erro_rel: float | None = None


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