"""
Utilitários para cálculos financeiros.

Este módulo contém funções auxiliares para cálculos
de volatilidade histórica e dias úteis.
"""

import numpy as np
import pandas as pd
from bizdays import Calendar

CAL_ANBIMA = Calendar.load("ANBIMA")


def calculate_historical_vol(prices: pd.Series, window: int) -> pd.Series:
    """Calcula volatilidade histórica."""
    logret = np.log(prices / prices.shift(1))
    return logret.rolling(window).std() * np.sqrt(252)


def business_days_between(date_from, date_to) -> int:
    """Calcula dias úteis entre datas."""
    try:
        d1 = date_from.date() if hasattr(date_from, "date") else date_from
        d2 = date_to.date() if hasattr(date_to, "date") else date_to
        return CAL_ANBIMA.bizdays(d1, d2)
    except:
        return int(np.busday_count(np.datetime64(date_from, "D"), np.datetime64(date_to, "D")))