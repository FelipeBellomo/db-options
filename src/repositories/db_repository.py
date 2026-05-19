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

    def _ensure_table_exists(self, table_name: str):
        sql = f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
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
                sigma_21 NUMERIC,
                sigma_63 NUMERIC,
                sigma_126 NUMERIC,
                weekly_log_return NUMERIC,
                days_to_expiry INTEGER,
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
            cur.execute(f"""
                ALTER TABLE {table_name}
                    ADD COLUMN IF NOT EXISTS data_referencia DATE,
                    ADD COLUMN IF NOT EXISTS atualizado_em TIMESTAMP DEFAULT NOW(),
                    ADD COLUMN IF NOT EXISTS sigma_21 NUMERIC,
                    ADD COLUMN IF NOT EXISTS sigma_63 NUMERIC,
                    ADD COLUMN IF NOT EXISTS sigma_126 NUMERIC,
                    ADD COLUMN IF NOT EXISTS iv_minus_hv21 NUMERIC,
                    ADD COLUMN IF NOT EXISTS iv_minus_hv63 NUMERIC,
                    ADD COLUMN IF NOT EXISTS iv_minus_hv126 NUMERIC;
            """)
            cur.execute(
                f"CREATE UNIQUE INDEX IF NOT EXISTS {table_name}_ticker_data_referencia_idx "
                f"ON {table_name} (ticker, data_referencia);"
            )
            self.conn.commit()

    def upsert_options(self, df: pd.DataFrame, table_name: str):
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
        insert_sql = f"""
            INSERT INTO {table_name} (
                ticker, data_referencia, option_type, expiration_date, strike,
                close_price, trade_date, quantity, total_trade_count, financial_volume,
                underlying_price, implied_vol, historical_vol, sigma_21, sigma_63, sigma_126,
                weekly_log_return, days_to_expiry, iv_minus_hv21, iv_minus_hv63, iv_minus_hv126,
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
                sigma_21 = EXCLUDED.sigma_21,
                sigma_63 = EXCLUDED.sigma_63,
                sigma_126 = EXCLUDED.sigma_126,
                weekly_log_return = EXCLUDED.weekly_log_return,
                days_to_expiry = EXCLUDED.days_to_expiry,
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
            close_price = r.get("close_price")
            trade_date = r.get("trade_date")
            quantity = r.get("quantity")
            total_trade_count = r.get("total_trade_count") or r.get("trade_count")
            financial_volume = r.get("financial_volume")
            underlying_price = r.get("underlying_price")
            implied_vol = r.get("implied_vol")
            historical_vol = r.get("historical_vol")
            sigma_21 = r.get("sigma_21")
            sigma_63 = r.get("sigma_63")
            sigma_126 = r.get("sigma_126")
            weekly_log_return = r.get("weekly_log_return")
            days_to_expiry = r.get("days_to_expiry")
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
                close_price,
                trade_date,
                quantity,
                total_trade_count,
                financial_volume,
                underlying_price,
                implied_vol,
                historical_vol,
                sigma_21,
                sigma_63,
                sigma_126,
                weekly_log_return,
                days_to_expiry,
                iv_minus_hv21,
                iv_minus_hv63,
                iv_minus_hv126,
                p_calibrado,
                p_calibrado_metodo,
                bs_preco_modificado,
                bs_preco_modificado_erro_abs,
                bs_preco_modificado_erro_rel
            ))
        
        with self.conn.cursor() as cur:
            execute_values(cur, insert_sql, mapped_values)
            self.conn.commit()
            print(f"Upserted {len(mapped_values)} records into {table_name}.")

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
                sigma_21 NUMERIC,
                sigma_63 NUMERIC,
                sigma_126 NUMERIC,
                weekly_log_return NUMERIC,
                days_to_expiry INTEGER,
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
                ALTER TABLE bova11
                    ADD COLUMN IF NOT EXISTS data_referencia DATE,
                    ADD COLUMN IF NOT EXISTS atualizado_em TIMESTAMP DEFAULT NOW(),
                    ADD COLUMN IF NOT EXISTS sigma_21 NUMERIC,
                    ADD COLUMN IF NOT EXISTS sigma_63 NUMERIC,
                    ADD COLUMN IF NOT EXISTS sigma_126 NUMERIC,
                    ADD COLUMN IF NOT EXISTS iv_minus_hv21 NUMERIC,
                    ADD COLUMN IF NOT EXISTS iv_minus_hv63 NUMERIC,
                    ADD COLUMN IF NOT EXISTS iv_minus_hv126 NUMERIC;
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
