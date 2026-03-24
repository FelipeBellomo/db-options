"""
Implementação do modelo Black-Scholes.

Este módulo contém a implementação concreta do modelo de precificação
Black-Scholes, seguindo a interface PricingModel.
"""

import math
import numpy as np
import pandas as pd

from models.strategy_interfaces import PricingModel


class BlackScholesModel(PricingModel):
    """Implementação do modelo Black-Scholes."""

    SQRT_2PI = math.sqrt(2.0 * math.pi)

    @staticmethod
    def _std_norm_cdf(x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    @staticmethod
    def _std_norm_pdf(x: float) -> float:
        return math.exp(-0.5 * x * x) / BlackScholesModel.SQRT_2PI

    def _bs_d1_d2(self, S: float, K: float, T: float, r: float, sigma: float) -> tuple[float, float]:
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