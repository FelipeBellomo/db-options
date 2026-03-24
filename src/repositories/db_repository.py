"""
Repositório de persistência em PostgreSQL.
"""

from typing import Optional

import pandas as pd

try:
    import psycopg2
    from psycopg2.extras import execute_values
except ImportError as e:
    raise ImportError(
        "psycopg2 não encontrado. Instale com 'pip install psycopg2-binary'"
    ) from e


class DBRepository:
    """Repositório para gravar dados no PostgreSQL."""

    def __init__(
        self,
        host: str = "localhost",
        dbname: str = "black-scholes-db",
        user: str = "postgres",
        password: str = "bc123",
        port: str = "5432",
    ):
        self.conn = psycopg2.connect(
            host=host,
            database=dbname,
            user=user,
            password=password,
            port=port,
        )
        self._ensure_table_exists()

    def _ensure_table_exists(self):
        sql = """
        DROP TABLE IF EXISTS bova11_options;
        CREATE TABLE bova11_options (
            id SERIAL PRIMARY KEY,
            ticker TEXT,
            option_type TEXT,
            expiration_date DATE,
            strike NUMERIC,
            total_trade_count BIGINT,
            total_quantity BIGINT,
            total_financial_volume NUMERIC,
            first_trade_date DATE,
            last_trade_date DATE,
            score_trade_count NUMERIC,
            score_quantity NUMERIC,
            score_financial_volume NUMERIC,
            liquidity_score NUMERIC,
            rank_top15 INTEGER,
            bova11_close NUMERIC,
            bova11_avg NUMERIC,
            bova11_trade_count BIGINT,
            bova11_quantity BIGINT,
            bova11_financial_volume NUMERIC,
            sigma_21 NUMERIC,
            sigma_63 NUMERIC,
            sigma_126 NUMERIC,
            bus_days_to_maturity INTEGER,
            days_to_maturity_corridos INTEGER,
            T_years NUMERIC,
            risk_free_rate NUMERIC,
            option_price_obs NUMERIC,
            sigma_iv NUMERIC,
            bs_price_iv NUMERIC,
            abs_error_bs_iv NUMERIC,
            rel_error_bs_iv NUMERIC,
            bs_price_21 NUMERIC,
            abs_error_bs_21 NUMERIC,
            rel_error_bs_21 NUMERIC,
            bs_price_63 NUMERIC,
            abs_error_bs_63 NUMERIC,
            rel_error_bs_63 NUMERIC,
            bs_price_126 NUMERIC,
            abs_error_bs_126 NUMERIC,
            rel_error_bs_126 NUMERIC,
            iv_minus_hv21 NUMERIC,
            iv_minus_hv63 NUMERIC,
            iv_minus_hv126 NUMERIC,
            created_at TIMESTAMP DEFAULT NOW(),
            UNIQUE (ticker, expiration_date, strike, option_type, first_trade_date, last_trade_date)
        );
        """
        with self.conn.cursor() as cur:
            cur.execute(sql)
            self.conn.commit()

    def upsert_options(self, df: pd.DataFrame):
        if df.empty:
            return

        # Normaliza nomes de colunas para o mapeamento dos dados
        records = df.to_dict(orient="records")
        insert_sql = """
            INSERT INTO bova11_options (
                ticker, option_type, expiration_date, strike,
                total_trade_count, total_quantity, total_financial_volume,
                first_trade_date, last_trade_date,
                score_trade_count, score_quantity, score_financial_volume,
                liquidity_score, rank_top15,
                bova11_close, bova11_avg, bova11_trade_count, bova11_quantity, bova11_financial_volume,
                sigma_21, sigma_63, sigma_126,
                bus_days_to_maturity, days_to_maturity_corridos, T_years, risk_free_rate,
                option_price_obs, sigma_iv,
                bs_price_iv, abs_error_bs_iv, rel_error_bs_iv,
                bs_price_21, abs_error_bs_21, rel_error_bs_21,
                bs_price_63, abs_error_bs_63, rel_error_bs_63,
                bs_price_126, abs_error_bs_126, rel_error_bs_126,
                iv_minus_hv21, iv_minus_hv63, iv_minus_hv126
            ) VALUES %s
            ON CONFLICT (ticker, expiration_date, strike, option_type, first_trade_date, last_trade_date)
            DO UPDATE SET
                total_trade_count = EXCLUDED.total_trade_count,
                total_quantity = EXCLUDED.total_quantity,
                total_financial_volume = EXCLUDED.total_financial_volume,
                score_trade_count = EXCLUDED.score_trade_count,
                score_quantity = EXCLUDED.score_quantity,
                score_financial_volume = EXCLUDED.score_financial_volume,
                liquidity_score = EXCLUDED.liquidity_score,
                rank_top15 = EXCLUDED.rank_top15,
                bova11_close = EXCLUDED.bova11_close,
                bova11_avg = EXCLUDED.bova11_avg,
                bova11_trade_count = EXCLUDED.bova11_trade_count,
                bova11_quantity = EXCLUDED.bova11_quantity,
                bova11_financial_volume = EXCLUDED.bova11_financial_volume,
                sigma_21 = EXCLUDED.sigma_21,
                sigma_63 = EXCLUDED.sigma_63,
                sigma_126 = EXCLUDED.sigma_126,
                bus_days_to_maturity = EXCLUDED.bus_days_to_maturity,
                days_to_maturity_corridos = EXCLUDED.days_to_maturity_corridos,
                T_years = EXCLUDED.T_years,
                risk_free_rate = EXCLUDED.risk_free_rate,
                option_price_obs = EXCLUDED.option_price_obs,
                sigma_iv = EXCLUDED.sigma_iv,
                bs_price_iv = EXCLUDED.bs_price_iv,
                abs_error_bs_iv = EXCLUDED.abs_error_bs_iv,
                rel_error_bs_iv = EXCLUDED.rel_error_bs_iv,
                bs_price_21 = EXCLUDED.bs_price_21,
                abs_error_bs_21 = EXCLUDED.abs_error_bs_21,
                rel_error_bs_21 = EXCLUDED.rel_error_bs_21,
                bs_price_63 = EXCLUDED.bs_price_63,
                abs_error_bs_63 = EXCLUDED.abs_error_bs_63,
                rel_error_bs_63 = EXCLUDED.rel_error_bs_63,
                bs_price_126 = EXCLUDED.bs_price_126,
                abs_error_bs_126 = EXCLUDED.abs_error_bs_126,
                rel_error_bs_126 = EXCLUDED.rel_error_bs_126,
                iv_minus_hv21 = EXCLUDED.iv_minus_hv21,
                iv_minus_hv63 = EXCLUDED.iv_minus_hv63,
                iv_minus_hv126 = EXCLUDED.iv_minus_hv126
        """

        mapped_values = []
        for r in records:
            ticker = r.get("ticker")
            option_type = r.get("option_type")
            expiration_date = r.get("expiration_date") or r.get("expiry_date")
            strike = r.get("strike")
            total_trade_count = r.get("total_trade_count") or r.get("sum_trade_count") or r.get("trade_count")
            total_quantity = r.get("total_quantity") or r.get("sum_quantity") or r.get("quantity")
            total_financial_volume = r.get("total_financial_volume") or r.get("sum_financial_volume") or r.get("financial_volume")
            first_trade_date = r.get("first_trade_date")
            last_trade_date = r.get("last_trade_date")
            score_trade_count = r.get("score_trade_count")
            score_quantity = r.get("score_quantity")
            score_financial_volume = r.get("score_financial_volume")
            liquidity_score = r.get("liquidity_score")
            rank_top15 = r.get("rank_top15")
            bova11_close = r.get("bova11_close")
            bova11_avg = r.get("bova11_avg")
            bova11_trade_count = r.get("bova11_trade_count")
            bova11_quantity = r.get("bova11_quantity")
            bova11_financial_volume = r.get("bova11_financial_volume")
            sigma_21 = r.get("sigma_21")
            sigma_63 = r.get("sigma_63")
            sigma_126 = r.get("sigma_126")
            bus_days_to_maturity = r.get("bus_days_to_maturity")
            days_to_maturity_corridos = r.get("days_to_maturity_corridos")
            T_years = r.get("T_years")
            risk_free_rate = r.get("risk_free_rate")
            option_price_obs = r.get("option_price_obs") or r.get("preco_opcao") or r.get("option_price")
            sigma_iv = r.get("sigma_iv")
            bs_price_iv = r.get("bs_price_iv")
            abs_error_bs_iv = r.get("abs_error_bs_iv")
            rel_error_bs_iv = r.get("rel_error_bs_iv")
            bs_price_21 = r.get("bs_price_21")
            abs_error_bs_21 = r.get("abs_error_bs_21")
            rel_error_bs_21 = r.get("rel_error_bs_21")
            bs_price_63 = r.get("bs_price_63")
            abs_error_bs_63 = r.get("abs_error_bs_63")
            rel_error_bs_63 = r.get("rel_error_bs_63")
            bs_price_126 = r.get("bs_price_126")
            abs_error_bs_126 = r.get("abs_error_bs_126")
            rel_error_bs_126 = r.get("rel_error_bs_126")
            iv_minus_hv21 = r.get("iv_minus_hv21")
            iv_minus_hv63 = r.get("iv_minus_hv63")
            iv_minus_hv126 = r.get("iv_minus_hv126")

            mapped_values.append((
                ticker,
                option_type,
                expiration_date,
                strike,
                total_trade_count,
                total_quantity,
                total_financial_volume,
                first_trade_date,
                last_trade_date,
                score_trade_count,
                score_quantity,
                score_financial_volume,
                liquidity_score,
                rank_top15,
                bova11_close,
                bova11_avg,
                bova11_trade_count,
                bova11_quantity,
                bova11_financial_volume,
                sigma_21,
                sigma_63,
                sigma_126,
                bus_days_to_maturity,
                days_to_maturity_corridos,
                T_years,
                risk_free_rate,
                option_price_obs,
                sigma_iv,
                bs_price_iv,
                abs_error_bs_iv,
                rel_error_bs_iv,
                bs_price_21,
                abs_error_bs_21,
                rel_error_bs_21,
                bs_price_63,
                abs_error_bs_63,
                rel_error_bs_63,
                bs_price_126,
                abs_error_bs_126,
                rel_error_bs_126,
                iv_minus_hv21,
                iv_minus_hv63,
                iv_minus_hv126,
            ))

        with self.conn.cursor() as cur:
            execute_values(cur, insert_sql, mapped_values)
            self.conn.commit()

    def close(self):
        if self.conn:
            self.conn.close()
