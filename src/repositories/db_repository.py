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
        print(f"Conectado ao PostgreSQL em {host}:{port}, banco: {dbname}")
        self._ensure_table_exists2()

    def _ensure_table_exists(self):
        sql = """
        CREATE TABLE IF NOT EXISTS bova11_options (
            ticker TEXT,
            data_referencia DATE,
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
            p_calibrado NUMERIC,
            p_calibrado_metodo TEXT,
            bs_preco_modificado NUMERIC,
            bs_preco_modificado_erro_abs NUMERIC,
            bs_preco_modificado_erro_rel NUMERIC,
            created_at TIMESTAMP DEFAULT NOW(),
            atualizado_em TIMESTAMP DEFAULT NOW(),
            PRIMARY KEY (ticker, data_referencia)
        );
        """
        with self.conn.cursor() as cur:
            cur.execute(sql)
            # Caso a tabela exista de versão antiga, garante colunas novas obrigatórias
            cur.execute("""
                ALTER TABLE bova11_options
                    ADD COLUMN IF NOT EXISTS data_referencia DATE,
                    ADD COLUMN IF NOT EXISTS atualizado_em TIMESTAMP DEFAULT NOW(),
                    ADD COLUMN IF NOT EXISTS p_calibrado NUMERIC,
                    ADD COLUMN IF NOT EXISTS p_calibrado_metodo TEXT,
                    ADD COLUMN IF NOT EXISTS bs_preco_modificado NUMERIC,
                    ADD COLUMN IF NOT EXISTS bs_preco_modificado_erro_abs NUMERIC,
                    ADD COLUMN IF NOT EXISTS bs_preco_modificado_erro_rel NUMERIC;
            """)
            cur.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS bova11_options_ticker_data_referencia_idx "
                "ON bova11_options (ticker, data_referencia);"
            )
            self.conn.commit()

    def upsert_options(self, df: pd.DataFrame):
        if df.empty:
            return

        # Remove duplicatas mantendo a última ocorrência de cada chave UNIQUE
       
        unique_cols = ['ticker', 'data_referencia']
        
        # Checar quais colunas estão presentes
        present_cols = [col for col in unique_cols if col in df.columns]
        
        if present_cols:
            original_count = len(df)
            df = df.drop_duplicates(subset=present_cols, keep='last')
            if len(df) < original_count:
                print(f"⚠️  Removidas {original_count - len(df)} linhas duplicadas (por {present_cols})")

        # Normaliza nomes de colunas para o mapeamento dos dados
        records = df.to_dict(orient="records")
        insert_sql = """
            INSERT INTO bova11_options (
                ticker, data_referencia, option_type, expiration_date, strike,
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
                iv_minus_hv21, iv_minus_hv63, iv_minus_hv126,
                p_calibrado, p_calibrado_metodo, bs_preco_modificado, bs_preco_modificado_erro_abs, bs_preco_modificado_erro_rel
            ) VALUES %s
            ON CONFLICT (ticker, data_referencia)
            DO UPDATE SET
                option_type = EXCLUDED.option_type,
                expiration_date = EXCLUDED.expiration_date,
                strike = EXCLUDED.strike,
                total_trade_count = EXCLUDED.total_trade_count,
                total_quantity = EXCLUDED.total_quantity,
                total_financial_volume = EXCLUDED.total_financial_volume,
                first_trade_date = EXCLUDED.first_trade_date,
                last_trade_date = EXCLUDED.last_trade_date,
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
                iv_minus_hv126 = EXCLUDED.iv_minus_hv126,
                p_calibrado = EXCLUDED.p_calibrado,
                p_calibrado_metodo = EXCLUDED.p_calibrado_metodo,
                bs_preco_modificado = EXCLUDED.bs_preco_modificado,
                bs_preco_modificado_erro_abs = EXCLUDED.bs_preco_modificado_erro_abs,
                bs_preco_modificado_erro_rel = EXCLUDED.bs_preco_modificado_erro_rel,
                atualizado_em = NOW()
        """

 
        mapped_values = []
        for r in records:
            ticker = r.get("ticker")
            data_referencia = r.get("trade_date") or r.get("last_trade_date")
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
            p_calibrado = r.get("p_calibrado") or r.get("p_fit")
            p_calibrado_metodo = r.get("p_calibrado_metodo") or r.get("p_fit_method")
            bs_preco_modificado = r.get("bs_preco_modificado") or r.get("bs_price_modificado")
            bs_preco_modificado_erro_abs = r.get("bs_preco_modificado_erro_abs") or r.get("abs_error_bs_modificado")
            bs_preco_modificado_erro_rel = r.get("bs_preco_modificado_erro_rel") or r.get("rel_error_bs_modificado")

            mapped_values.append((
                ticker,
                data_referencia,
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
                p_calibrado,
                p_calibrado_metodo,
                bs_preco_modificado,
                bs_preco_modificado_erro_abs,
                bs_preco_modificado_erro_rel,
            ))

        with self.conn.cursor() as cur:
            execute_values(cur, insert_sql, mapped_values)
            self.conn.commit()

    def _ensure_table_exists2(self):
        sql = """
            CREATE TABLE IF NOT EXISTS bova11 (
                ticker TEXT,
                data_referencia DATE,
                option_type TEXT,
                expiration_date DATE,
                strike NUMERIC,
                close_price NUMERIC,
                trade_date DATE,
                quantity BIGINT,
                total_trade_count BIGINT,
                financial_volume NUMERIC,
                underlying_price NUMERIC,
                implied_vol NUMERIC,
                historical_vol NUMERIC,
                weekly_log_return NUMERIC,
                days_to_expiry INTEGER,
                p_calibrado NUMERIC,
                p_calibrado_metodo TEXT,
                bs_preco_modificado NUMERIC,
                bs_preco_modificado_erro_abs NUMERIC,
                bs_preco_modificado_erro_rel NUMERIC,
                created_at TIMESTAMP DEFAULT NOW(),
                atualizado_em TIMESTAMP DEFAULT NOW(),
                PRIMARY KEY (ticker, data_referencia)
            );
            """
        with self.conn.cursor() as cur:
            cur.execute(sql)
            # Caso a tabela exista de versão antiga, garante colunas novas obrigatórias
            cur.execute("""
                ALTER TABLE bova11
                    ADD COLUMN IF NOT EXISTS data_referencia DATE,
                    ADD COLUMN IF NOT EXISTS atualizado_em TIMESTAMP DEFAULT NOW();
            """)
            cur.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS bova11_ticker_data_referencia_idx "
                "ON bova11 (ticker, data_referencia);"
            )
            self.conn.commit()

    def upsert_options_test(self, df: pd.DataFrame):
        if df.empty:
            return
        
        # Remove duplicatas mantendo a última ocorrência de cada chave UNIQUE
        unique_cols = ['ticker', 'data_referencia']
        
        # Checar quais colunas estão presentes
        present_cols = [col for col in unique_cols if col in df.columns]
        
        if present_cols:
            original_count = len(df)
            df = df.drop_duplicates(subset=present_cols, keep='last')
            if len(df) < original_count:
                print(f"⚠️  Removidas {original_count - len(df)} linhas duplicadas (por {present_cols})")
        
        records = df.to_dict(orient="records")
        insert_sql = """
            INSERT INTO bova11 (
                ticker, data_referencia, option_type, expiration_date, strike,
                close_price, trade_date, quantity, total_trade_count, financial_volume,
                underlying_price, implied_vol, historical_vol, weekly_log_return, days_to_expiry,
                p_calibrado, p_calibrado_metodo, bs_preco_modificado, bs_preco_modificado_erro_abs, bs_preco_modificado_erro_rel
            ) VALUES %s
            ON CONFLICT (ticker, data_referencia)
            DO UPDATE SET
                option_type = EXCLUDED.option_type,
                expiration_date = EXCLUDED.expiration_date,
                strike = EXCLUDED.strike,
                close_price = EXCLUDED.close_price,
                trade_date = EXCLUDED.trade_date,
                quantity = EXCLUDED.quantity,
                total_trade_count = EXCLUDED.total_trade_count,
                financial_volume = EXCLUDED.financial_volume,
                underlying_price = EXCLUDED.underlying_price,
                implied_vol = EXCLUDED.implied_vol,
                historical_vol = EXCLUDED.historical_vol,
                weekly_log_return = EXCLUDED.weekly_log_return,
                days_to_expiry = EXCLUDED.days_to_expiry,
                p_calibrado = EXCLUDED.p_calibrado,
                p_calibrado_metodo = EXCLUDED.p_calibrado_metodo,
                bs_preco_modificado = EXCLUDED.bs_preco_modificado,
                bs_preco_modificado_erro_abs = EXCLUDED.bs_preco_modificado_erro_abs,
                bs_preco_modificado_erro_rel = EXCLUDED.bs_preco_modificado_erro_rel,
                atualizado_em = NOW()
        """

        mapped_values = []
        for r in records:
            ticker = r.get("ticker")
            data_referencia = r.get("trade_date") or r.get("last_trade_date")
            option_type = r.get("option_type")
            expiration_date = r.get("expiration_date") or r.get("expiry_date")
            strike = r.get("strike")
            close_price = r.get("close_price")
            trade_date = r.get("trade_date")
            quantity = r.get("quantity")
            total_trade_count = r.get("total_trade_count") or r.get("trade_count")
            financial_volume = r.get("financial_volume")
            underlying_price = r.get("underlying_price")
            implied_vol = r.get("implied_vol")
            historical_vol = r.get("historical_vol")
            weekly_log_return = r.get("weekly_log_return")
            days_to_expiry = r.get("days_to_expiry")
            p_calibrado = r.get("p_calibrado") or r.get("p_fit")
            p_calibrado_metodo = r.get("p_calibrado_metodo") or r.get("p_fit_method")
            bs_preco_modificado = r.get("bs_preco_modificado") or r.get("bs_price_modificado")
            bs_preco_modificado_erro_abs = r.get("bs_preco_modificado_erro_abs") or r.get("abs_error_bs_modificado")
            bs_preco_modificado_erro_rel = r.get("bs_preco_modificado_erro_rel") or r.get("rel_error_bs_modificado")    
            
            mapped_values.append((
                ticker,
                data_referencia,
                option_type,
                expiration_date,
                strike,
                close_price,
                trade_date,
                quantity,
                total_trade_count,
                financial_volume,
                underlying_price,
                implied_vol,
                historical_vol,
                weekly_log_return,
                days_to_expiry,
                p_calibrado,
                p_calibrado_metodo,
                bs_preco_modificado,
                bs_preco_modificado_erro_abs,
                bs_preco_modificado_erro_rel
            ))
        
        with self.conn.cursor() as cur:
            execute_values(cur, insert_sql, mapped_values)
            self.conn.commit()
            print(f"Upserted {len(mapped_values)} records into bova11 (test table).")
    
        
    def close(self):
        if self.conn:
            self.conn.close()
