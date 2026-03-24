"""
Interfaces para os padrões Strategy.

Este módulo define as interfaces abstratas para modelos de precificação
e solvers de volatilidade, seguindo o padrão Strategy.
"""

from abc import ABC, abstractmethod
from typing import Optional, Protocol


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