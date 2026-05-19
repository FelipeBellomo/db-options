"""
Serviço principal para processamento de dados B3.

Este módulo contém a classe B3Pipeline que orquestra
todo o processamento de dados de opções da B3.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Optional

from models.data_models import OptionData, UnderlyingData
from repositories.cotahist_repository import CotahistRepository
from repositories.selic_repository import SelicRepository
from repositories.db_repository import DBRepository
from pricing.black_scholes import BlackScholesModel
from solvers.newton_raphson import NewtonRaphsonSolver
from utils.financial_utils import calculate_historical_vol, business_days_between


class B3Pipeline:
    """Pipeline principal para processamento de dados B3."""

    def __init__(self, save_to_db: bool = False, db_config: dict | None = None):
        self.cotahist_repo = CotahistRepository()
        self.selic_repo = SelicRepository()
        self.pricing_model = BlackScholesModel()
        self.vol_solver = NewtonRaphsonSolver(self.pricing_model)
        self.db_repo = None

        if save_to_db:
            db_config = db_config or {}
            self.db_repo = DBRepository(
                host=db_config.get("host", "localhost"),
                dbname=db_config.get("dbname", "black-scholes-db"),
                user=db_config.get("user", "postgres"),
                password=db_config.get("password", "bc123"),
                port=db_config.get("port", "5432"),
            )

    def run_pipeline(self, cotahist_file: str, output_dir: str = "saida_b3", period: str = "7days") -> None:
        """Executa o pipeline completo de processamento."""
        print("Iniciando pipeline B3...")

        # 1. Carregar dados
        print("Carregando dados COTAHIST...")
        options_data = self.cotahist_repo.load_options_data(cotahist_file)
        underlying_data = self.cotahist_repo.load_underlying_data(cotahist_file)

        if options_data.empty:
            print("Nenhum dado de opções encontrado.")
            return

        if underlying_data.empty:
            print("Nenhum dado de underlying encontrado (BOVA11).")
            return

        # 2. Filtrar período (7dias ou tudo)
        print(f"Filtrando período: {period}...")
        options_data = self._filter_period(options_data, period)

        if options_data.empty:
            print("Nenhum dado encontrado no período selecionado.")
            return

        # 3. Preparar dados de underlying
        print("Preparando dados do ativo subjacente...")
        underlying_data = self._get_underlying_data(underlying_data)

        # 4. Calcular volatilidade histórica
        print("Calculando volatilidade histórica...")
        underlying_data = self._calculate_historical_vol(underlying_data)

        # 5. Calcular taxa Selic
        print("Obtendo taxa Selic...")
        selic_rate = self.selic_repo.get_selic_rate()

        # 6. Processar opções
        print("Processando opções...")
        processed_options = self._process_options(options_data, underlying_data, selic_rate)

        # 7. Gerar relatórios
        print("Gerando relatórios...")
        self._generate_reports(processed_options, output_dir)

        # 8. Persistir no banco (opcional)
        if self.db_repo is not None:
            print("Persistindo dados no banco...")
            self._persist_to_db(processed_options, "bova11_options_historico")
            max_date = max(opt.trade_date for opt in processed_options)
            cutoff_date = max_date - timedelta(days=7)
            options_7dias = [opt for opt in processed_options if opt.trade_date >= cutoff_date]
            self._persist_to_db(options_7dias, "bova11_options_7dias")
            self.db_repo.close()

        print("Pipeline concluído!")

    def _filter_period(self, df: pd.DataFrame, period: str) -> pd.DataFrame:
        """Filtra dados de acordo com o período selecionado."""
        if period == "all":
            return df

        if period == "7days":
            max_date = df["trade_date"].max()
            if pd.isna(max_date):
                return pd.DataFrame()
            cutoff_date = max_date - timedelta(days=7)
            return df[df["trade_date"] >= cutoff_date]

        raise ValueError(f"Período desconhecido: {period}. Use '7days' ou 'all'.")

    def _get_underlying_data(self, underlying_df: pd.DataFrame) -> pd.DataFrame:
        """Prepara dados do ativo subjacente (BOVA11)."""
        underlying = underlying_df.groupby("trade_date").agg({
            "close_price": "first",
            "avg_price": "first"
        }).reset_index()
        underlying = underlying.rename(columns={
            "close_price": "preco_ativo",
            "avg_price": "preco_medio"
        })
        return underlying

    def _calculate_historical_vol(self, underlying_data: pd.DataFrame) -> pd.DataFrame:
        """Calcula volatilidade histórica e retorno logarítmico semanal."""
        underlying_data["vol_hist"] = calculate_historical_vol(
            underlying_data["preco_ativo"], window=20
        )
        underlying_data["sigma_21"] = calculate_historical_vol(
            underlying_data["preco_ativo"], window=21
        )
        underlying_data["sigma_63"] = calculate_historical_vol(
            underlying_data["preco_ativo"], window=63
        )
        underlying_data["sigma_126"] = calculate_historical_vol(
            underlying_data["preco_ativo"], window=126
        )
        underlying_data["weekly_log_return"] = np.log(
            underlying_data["preco_ativo"]
            / underlying_data["preco_ativo"].shift(5)
        )
        return underlying_data

    def _process_options(self, options_data: pd.DataFrame,
                        underlying_data: pd.DataFrame,
                        selic_rate: float) -> List[OptionData]:
        """Processa cada opção calculando IV."""
        processed_options = []

        for _, option_row in options_data.iterrows():
            try:
                # Encontrar dados do subjacente na data da opção
                underlying_row = underlying_data[
                    underlying_data["trade_date"] == option_row["trade_date"]
                ]

                if underlying_row.empty:
                    continue

                underlying_price = underlying_row["preco_ativo"].iloc[0]
                vol_hist = underlying_row["vol_hist"].iloc[0]

                # Calcular dias até vencimento
                days_to_expiry = business_days_between(
                    option_row["trade_date"], option_row["expiration_date"]
                )

                if days_to_expiry <= 0:
                    continue

                # Calcular implied volatility
                iv = self.vol_solver.solve(
                    market_price=option_row["close_price"],
                    S=underlying_price,
                    K=option_row["strike"],
                    T=days_to_expiry / 252,
                    r=selic_rate,
                    option_type=option_row["option_type"],
                )

                # Se IV falhar, mantém valores nulos de p e preço modificado
                p_calibrado, p_calibrado_metodo = (None, None)
                bs_preco_modificado = np.nan
                bs_preco_modificado_erro_abs = np.nan
                bs_preco_modificado_erro_rel = np.nan

                if iv is not None and not pd.isna(iv):
                    p_calibrado, p_calibrado_metodo = self.pricing_model.resolve_p_por_preco(
                        S=underlying_price,
                        K=option_row["strike"],
                        T=days_to_expiry / 252,
                        r=selic_rate,
                        sigma=iv,
                        preco_mkt=option_row["close_price"],
                    )

                    if p_calibrado is not None and not pd.isna(p_calibrado):
                        bs_preco_modificado = self.pricing_model.price_modificado(
                            S=underlying_price,
                            K=option_row["strike"],
                            T=days_to_expiry / 252,
                            r=selic_rate,
                            sigma=iv,
                            p=p_calibrado,
                        )

                        if not pd.isna(bs_preco_modificado):
                            bs_preco_modificado_erro_abs = bs_preco_modificado - option_row["close_price"]
                            bs_preco_modificado_erro_rel = bs_preco_modificado_erro_abs / option_row["close_price"] if option_row["close_price"] else np.nan

                sigma_21 = underlying_row["sigma_21"].iloc[0] if "sigma_21" in underlying_row.columns else None
                sigma_63 = underlying_row["sigma_63"].iloc[0] if "sigma_63" in underlying_row.columns else None
                sigma_126 = underlying_row["sigma_126"].iloc[0] if "sigma_126" in underlying_row.columns else None
                iv_minus_hv21 = iv - sigma_21 if iv is not None and not pd.isna(iv) and sigma_21 is not None and not pd.isna(sigma_21) else np.nan
                iv_minus_hv63 = iv - sigma_63 if iv is not None and not pd.isna(iv) and sigma_63 is not None and not pd.isna(sigma_63) else np.nan
                iv_minus_hv126 = iv - sigma_126 if iv is not None and not pd.isna(iv) and sigma_126 is not None and not pd.isna(sigma_126) else np.nan

                # Criar objeto OptionData
                option_data = OptionData(
                    ticker=option_row["ticker"],
                    option_type=option_row["option_type"],
                    expiration_date=option_row["expiration_date"],
                    strike=option_row["strike"],
                    close_price=option_row["close_price"],
                    trade_date=option_row["trade_date"],
                    quantity=option_row.get("quantity", 0),
                    trade_count=option_row.get("trade_count", 0),
                    financial_volume=option_row.get("financial_volume", 0.0),
                    underlying_price=underlying_price,
                    implied_vol=iv,
                    historical_vol=vol_hist,
                    sigma_21=sigma_21,
                    sigma_63=sigma_63,
                    sigma_126=sigma_126,
                    iv_minus_hv21=iv_minus_hv21,
                    iv_minus_hv63=iv_minus_hv63,
                    iv_minus_hv126=iv_minus_hv126,
                    weekly_log_return=underlying_row["weekly_log_return"].iloc[0] if "weekly_log_return" in underlying_row.columns else None,
                    days_to_expiry=days_to_expiry,
                    p_calibrado=p_calibrado,
                    p_calibrado_metodo=p_calibrado_metodo,
                    bs_preco_modificado=bs_preco_modificado,
                    bs_preco_modificado_erro_abs=bs_preco_modificado_erro_abs,
                    bs_preco_modificado_erro_rel=bs_preco_modificado_erro_rel,
                )

                processed_options.append(option_data)

            except Exception as e:
                print(f"Erro processando opção {option_row.get('codigo', 'N/A')}: {e}")
                continue

        return processed_options

    def _generate_reports(self, options: List[OptionData], output_dir: str) -> None:
        """Gera relatórios CSV."""
        if not options:
            return

        # Converter para DataFrame
        df = pd.DataFrame([opt.__dict__ for opt in options])

        # Relatório resumo por período
        summary = df.groupby(pd.Grouper(key="trade_date", freq="D")).agg({
            "implied_vol": ["mean", "std", "count"],
            "historical_vol": "mean",
            "weekly_log_return": "mean"
        }).round(4)

        # Ajuste de nomes: 5 colunas esperadas (mean/std/count + hv_mean + weekly_log_return_mean)
        summary.columns = ["iv_mean", "iv_std", "count", "hv_mean", "weekly_log_return_mean"]
        summary = summary.reset_index()

        # Salvar relatórios
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        df.to_csv(f"{output_dir}/bova11_tabela_final_top15_periodo_ultimos_7_dias_3vols_{timestamp}.csv", index=False)
        summary.to_csv(f"{output_dir}/bova11_resumo_top15_periodo_ultimos_7_dias_3vols_{timestamp}.csv", index=False)

        print(f"Relatórios salvos em {output_dir}/")

    def _persist_to_db(self, options, table_name: str):
        if not self.db_repo or not options:
            return

        df = pd.DataFrame([opt.__dict__ for opt in options])
        self.db_repo._ensure_table_exists(table_name)
        self.db_repo.upsert_options(df, table_name)
