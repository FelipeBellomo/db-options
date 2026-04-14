#!/usr/bin/env python3
"""
Ponto de entrada principal para o pipeline B3.

Este script executa o processamento completo de dados
de opções da B3 usando a arquitetura modular.
"""

import sys
import argparse
from pathlib import Path

# Adicionar src ao path para permitir imports robustos de qualquer cwd
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root / "src"))

from services.pipeline import B3Pipeline
from repositories.db_repository import DBRepository


def main():
    """Função principal."""
    parser = argparse.ArgumentParser(description="Pipeline de processamento B3")
    parser.add_argument("cotahist_file", nargs="?", default=None,
                        help="Arquivo COTAHIST para processar (ex: COTAHIST_A2026.TXT)")
    parser.add_argument("--import-csv", default=None,
                        help="Importa CSV existente direto para o banco (sem pipeline COTAHIST)")
    parser.add_argument("--output-dir", default="saida_b3",
                       help="Diretório de saída (padrão: saida_b3)")
    parser.add_argument("--period", default="all", choices=["7days", "all"],
                       help="Período de dados: 7days ou all (padrão: all)")
    parser.add_argument("--save-to-db", action="store_true",
                       help="Persistir os resultados de opções no banco Postgres")
    parser.add_argument("--db-host", default="localhost")
    parser.add_argument("--db-name", default="black-scholes-db")
    parser.add_argument("--db-user", default="postgres")
    parser.add_argument("--db-password", default="bc123")
    parser.add_argument("--db-port", default="5432")

    args = parser.parse_args()

    # Seleção de fluxo: import CSV ou processar COTAHIST
    if not args.import_csv and not args.cotahist_file:
        print("Erro: forneça --import-csv <arquivo.csv> ou um cotahist_file.")
        sys.exit(1)

    if args.import_csv:
        import pandas as pd

        csv_path = Path(args.import_csv)
        if not csv_path.exists():
            print(f"Erro: CSV {csv_path} não encontrado.")
            sys.exit(1)

        df = pd.read_csv(csv_path)

        # Normalização de colunas para o DB
        if "ticker" in df.columns and "symbol" not in df.columns:
            df["symbol"] = df["ticker"]

        if "option_price_obs" in df.columns and "option_price" not in df.columns:
            df["option_price"] = df["option_price_obs"]

        if "expiration_date" in df.columns and "expiry_date" not in df.columns:
            df["expiry_date"] = df["expiration_date"]

        if "trade_date" in df.columns:
            df["trade_date"] = pd.to_datetime(df["trade_date"], errors="coerce")

        if "expiry_date" in df.columns:
            df["expiry_date"] = pd.to_datetime(df["expiry_date"], errors="coerce")

        db_config = {
            "host": args.db_host,
            "dbname": args.db_name,
            "user": args.db_user,
            "password": args.db_password,
            "port": args.db_port,
        }
        db = DBRepository(**db_config)
        db.upsert_options_test(df)
        db.close()

        print(f"Importação de CSV realizada com sucesso em {csv_path}.")
        return

    # Verificar se arquivo existe
    if not Path(args.cotahist_file).exists():
        print(f"Erro: Arquivo {args.cotahist_file} não encontrado.")
        sys.exit(1)

    # Criar diretório de saída se não existir
    Path(args.output_dir).mkdir(exist_ok=True)

    # Executar pipeline
    try:
        db_config = {
            "host": args.db_host,
            "dbname": args.db_name,
            "user": args.db_user,
            "password": args.db_password,
            "port": args.db_port,
        }

        pipeline = B3Pipeline(save_to_db=args.save_to_db, db_config=db_config if args.save_to_db else None)
        pipeline.run_pipeline(args.cotahist_file, args.output_dir, period=args.period)
        print("Processamento concluído com sucesso!")
    except Exception as e:
        print(f"Erro durante processamento: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()