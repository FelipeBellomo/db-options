"""
Repository para dados COTAHIST da B3.

Este módulo implementa o parsing e leitura dos arquivos
COTAHIST da Bolsa de Valores Brasileira (B3).
"""

from pathlib import Path
from typing import List, Optional
import pandas as pd

from models.data_models import OptionData, UnderlyingData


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

    def load_underlying_data(self, path: Path | str) -> pd.DataFrame:
        """Carrega dados do BOVA11 e retorna DataFrame."""
        path_obj = path if isinstance(path, Path) else Path(path)
        underlying = self.load_underlying(path_obj)
        if not underlying:
            return pd.DataFrame()
        return pd.DataFrame([u.__dict__ for u in underlying])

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

    def load_options_data(self, path: Path | str) -> pd.DataFrame:
        """Carrega opções e retorna em DataFrame."""
        path_obj = path if isinstance(path, Path) else Path(path)
        options = self.load_options(path_obj)
        if not options:
            return pd.DataFrame()
        return pd.DataFrame([o.__dict__ for o in options])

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