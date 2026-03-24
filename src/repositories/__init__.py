"""
Módulo de repositories para acesso a dados externos.
"""

from .selic_repository import SelicRepository
from .cotahist_repository import CotahistRepository

__all__ = ["SelicRepository", "CotahistRepository"]