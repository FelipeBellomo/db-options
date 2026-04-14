#!/usr/bin/env python3
"""
Script de teste para debugar os dados que chegam em upsert_options_test
"""

import sys
from pathlib import Path

# Adicionar src ao path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root / "src"))

import pandas as pd
from repositories.db_repository import DBRepository


def test_csv_import():
    """Testa importação de CSV"""
    print("=" * 80)
    print("TESTE 1: Importação de CSV")
    print("=" * 80)
    
    # Procurar um CSV existente
    csv_files = list(Path("saida_b3").glob("*.csv"))
    if not csv_files:
        csv_files = list(Path("src/launch/saida_b3").glob("*.csv"))
    
    if not csv_files:
        print("❌ Nenhum CSV encontrado em saida_b3/ ou src/launch/saida_b3/")
        return
    
    csv_path = csv_files[0]
    print(f"\n✅ Usando CSV: {csv_path}")
    
    df = pd.read_csv(csv_path)
    
    print(f"\n📊 DataFrame shape: {df.shape}")
    print(f"📊 Colunas: {list(df.columns)}")
    print(f"\n🔍 Primeiras 3 linhas:\n{df.head(3)}")
    print(f"\n📋 Info do DataFrame:")
    df.info()
    print(f"\n🔍 Primeiros dados (dict format):")
    records = df.to_dict(orient="records")
    print(f"Total de records: {len(records)}")
    print(f"\nPrimeiro record:")
    for key, value in records[0].items():
        print(f"  {key}: {value} (tipo: {type(value).__name__})")
    
    # Testar com a função (vou criar um wrapper com debug)
    wrapped_test_upsert(df)


def wrapped_test_upsert(df):
    """Wrapper para testar upsert_options_test com debug"""
    print("\n" + "=" * 80)
    print("TESTE 2: Debug da função upsert_options_test")
    print("=" * 80)
    
    if df.empty:
        print("❌ DataFrame vazio!")
        return
    
    records = df.to_dict(orient="records")
    
    print(f"\n📦 Total de records a inserir: {len(records)}")
    print(f"\nAnalisando mapeamento dos dados para os primeiros 3 records:\n")
    
    for idx, r in enumerate(records[:3]):
        print(f"\n--- Record {idx + 1} ---")
        
        # Campos principais
        ticker = r.get("ticker")
        option_type = r.get("option_type")
        expiration_date = r.get("expiration_date") or r.get("expiry_date")
        strike = r.get("strike")
        close_price = r.get("close_price")
        trade_date = r.get("trade_date")
        
        print(f"  ticker: {ticker}")
        print(f"  option_type: {option_type}")
        print(f"  expiration_date: {expiration_date}")
        print(f"  strike: {strike}")
        print(f"  close_price: {close_price}")
        print(f"  trade_date: {trade_date}")
        
        # Campos que podem ter aliases
        quantity = r.get("quantity")
        total_trade_count = r.get("total_trade_count") or r.get("trade_count")
        financial_volume = r.get("financial_volume")
        underlying_price = r.get("underlying_price")
        implied_vol = r.get("implied_vol")
        
        print(f"  quantity: {quantity}")
        print(f"  total_trade_count: {total_trade_count}")
        print(f"  financial_volume: {financial_volume}")
        print(f"  underlying_price: {underlying_price}")
        print(f"  implied_vol: {implied_vol}")
        
        # Campos de BS
        historical_vol = r.get("historical_vol")
        weekly_log_return = r.get("weekly_log_return")
        days_to_expiry = r.get("days_to_expiry")
        
        print(f"  historical_vol: {historical_vol}")
        print(f"  weekly_log_return: {weekly_log_return}")
        print(f"  days_to_expiry: {days_to_expiry}")
        
        # Campos de calibração
        p_calibrado = r.get("p_calibrado") or r.get("p_fit")
        p_calibrado_metodo = r.get("p_calibrado_metodo") or r.get("p_fit_method")
        bs_preco_modificado = r.get("bs_preco_modificado") or r.get("bs_price_modificado")
        
        print(f"  p_calibrado: {p_calibrado}")
        print(f"  p_calibrado_metodo: {p_calibrado_metodo}")
        print(f"  bs_preco_modificado: {bs_preco_modificado}")
        
        # Todas as chaves do record
        print(f"\n  ⚠️  Todas as chaves presentes: {list(r.keys())}")


if __name__ == "__main__":
    test_csv_import()
    print("\n" + "=" * 80)
    print("✅ Teste concluído!")
    print("=" * 80)
