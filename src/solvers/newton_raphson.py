"""
Implementação do solver de Newton-Raphson para volatilidade implícita.

Este módulo contém a implementação concreta do solver de volatilidade
implícita usando o método de Newton-Raphson com fallback para bisseção.
"""

import numpy as np
import pandas as pd

from models.strategy_interfaces import PricingModel, VolatilitySolver

# Parâmetros do solver
IV_MAX_ITER = 100
IV_TOLERANCE = 1e-8
IV_LOWER_BOUND = 0.01
IV_UPPER_BOUND = 5.00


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
    ) -> float | None:
        if (
            pd.isna(market_price) or pd.isna(S) or pd.isna(K) or pd.isna(T) or pd.isna(r)
        ):
            return None
        if market_price <= 0 or S <= 0 or K <= 0 or T <= 0:
            return None

        sigma = 0.30  # Initial guess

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
    ) -> float | None:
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