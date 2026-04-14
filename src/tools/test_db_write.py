#!/usr/bin/env python3
"""
Script de diagnóstico para testar escrita na tabela bova11
"""

import sys
from pathlib import Path
import traceback

# Adicionar src ao path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root / "src"))

import pandas as pd
from repositories.db_repository import DBRepository

def test_db_connection():
    """Testa conexão com o banco"""
    print("=" * 80)
    print("TESTE 1: Conexão com PostgreSQL")
    print("=" * 80)
    
    try:
        db_config = {
            "host": "localhost",
            "dbname": "black-scholes-db",
            "user": "postgres",
            "password": "bc123",
            "port": "5432",
        }
        
        db = DBRepository(**db_config)
        print("✅ Conexão bem-sucedida!")
        
        # Verificar tabela
        with db.conn.cursor() as cur:
            cur.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = 'bova11'
                );
            """)
            exists = cur.fetchone()[0]
            if exists:
                print("✅ Tabela 'bova11' existe")
                
                # Contar registros
                cur.execute("SELECT COUNT(*) FROM bova11;")
                count = cur.fetchone()[0]
                print(f"   Registros atuais: {count}")
                
                # Mostrar estrutura
                cur.execute("""
                    SELECT column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_name = 'bova11'
                    ORDER BY ordinal_position;
                """)
                print("\n   Colunas da tabela:")
                for col in cur.fetchall():
                    nullable = "NULL" if col[2] == "YES" else "NOT NULL"
                    print(f"     - {col[0]}: {col[1]} ({nullable})")
            else:
                print("❌ Tabela 'bova11' NÃO existe!")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"❌ Erro na conexão: {e}")
        traceback.print_exc()
        return False


def test_insert_test_data():
    """Testa inserção com dados de teste"""
    print("\n" + "=" * 80)
    print("TESTE 2: Inserção com dados simples de teste")
    print("=" * 80)
    
    try:
        # Criar DataFrame de teste minimalista
        test_data = {
            'ticker': ['BOVAD180', 'BOVAD180'],
            'option_type': ['CALL', 'PUT'],
            'expiration_date': ['2026-04-17', '2026-04-17'],
            'strike': [180.0, 180.0],
            'close_price': [2.75, 1.50],
            'trade_date': ['2026-03-20', '2026-03-21'],
            'quantity': [7676402, 5000000],
            'total_trade_count': [2113, 1500],
            'financial_volume': [21058287.38, 7500000.0],
            'underlying_price': [173.01, 174.0],
            'implied_vol': [0.25, 0.26],
            'historical_vol': [0.22, 0.23],
            'weekly_log_return': [-0.0088, 0.01],
            'days_to_expiry': [19, 19],
            'p_calibrado': [0.99, 0.98],
            'p_calibrado_metodo': ['root', 'root'],
            'bs_preco_modificado': [2.75, 1.50],
            'bs_preco_modificado_erro_abs': [1e-14, 2e-14],
            'bs_preco_modificado_erro_rel': [5e-15, 1e-14],
        }
        
        df_test = pd.DataFrame(test_data)
        
        print(f"📊 DataFrame de teste criado:")
        print(f"   Shape: {df_test.shape}")
        print(f"   Colunas: {list(df_test.columns)}")
        print(f"\n   Primeiros dados:")
        print(df_test)
        
        db_config = {
            "host": "localhost",
            "dbname": "black-scholes-db",
            "user": "postgres",
            "password": "bc123",
            "port": "5432",
        }
        
        db = DBRepository(**db_config)
        
        print(f"\n📝 Tentando inserir {len(df_test)} registros...")
        db.upsert_options_test(df_test)
        print("✅ Inserção bem-sucedida!")
        
        # Verificar inserção
        with db.conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM bova11;")
            count = cur.fetchone()[0]
            print(f"   Total de registros na tabela: {count}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"❌ Erro na inserção: {e}")
        traceback.print_exc()
        return False


def test_insert_csv_data():
    """Testa inserção com dados do CSV real"""
    print("\n" + "=" * 80)
    print("TESTE 3: Inserção com dados do CSV real")
    print("=" * 80)
    
    try:
        csv_files = list(Path("src/launch/saida_b3").glob("bova11_tabela*.csv"))
        
        if not csv_files:
            print("❌ Nenhum CSV encontrado em src/launch/saida_b3/")
            return False
        
        csv_path = csv_files[0]
        print(f"📂 Usando CSV: {csv_path}")
        
        df = pd.read_csv(csv_path)
        print(f"📊 CSV carregado: {df.shape} registros")
        
        # Renomear coluna se necessário
        if 'trade_count' in df.columns and 'total_trade_count' not in df.columns:
            df['total_trade_count'] = df['trade_count']
            print("   ✓ Coluna 'trade_count' mapeada para 'total_trade_count'")
        
        print(f"\n   Colunas presentes: {list(df.columns)}")
        print(f"\n   Tipos de dados:")
        for col in df.columns:
            print(f"     - {col}: {df[col].dtype}")
        
        db_config = {
            "host": "localhost",
            "dbname": "black-scholes-db",
            "user": "postgres",
            "password": "bc123",
            "port": "5432",
        }
        
        db = DBRepository(**db_config)
        
        print(f"\n📝 Tentando inserir {len(df)} registros do CSV...")
        db.upsert_options_test(df)
        print("✅ Inserção bem-sucedida!")
        
        # Verificar inserção
        with db.conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM bova11;")
            count = cur.fetchone()[0]
            print(f"   Total de registros na tabela: {count}")
            
            # Mostrar últimos registros inseridos
            cur.execute("SELECT ticker, option_type, trade_date, close_price FROM bova11 ORDER BY created_at DESC LIMIT 3;")
            print(f"\n   Últimos 3 registros inseridos:")
            for row in cur.fetchall():
                print(f"     - {row[0]} {row[1]} {row[2]} @ {row[3]}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"❌ Erro na inserção: {e}")
        traceback.print_exc()
        return False


def test_query_constraints():
    """Testa violação de constraints"""
    print("\n" + "=" * 80)
    print("TESTE 4: Testando UNIQUE constraint")
    print("=" * 80)
    
    try:
        db_config = {
            "host": "localhost",
            "dbname": "black-scholes-db",
            "user": "postgres",
            "password": "bc123",
            "port": "5432",
        }
        
        db = DBRepository(**db_config)
        
        # Tentar inserir dados duplicados
        test_data = {
            'ticker': ['BOVAD180', 'BOVAD180'],
            'option_type': ['CALL', 'CALL'],
            'expiration_date': ['2026-04-17', '2026-04-17'],
            'strike': [180.0, 180.0],
            'close_price': [2.75, 2.80],
            'trade_date': ['2026-03-20', '2026-03-20'],  # Mesmo trade_date = violação
            'quantity': [7676402, 8000000],
            'total_trade_count': [2113, 2200],
            'financial_volume': [21058287.38, 22000000.0],
            'underlying_price': [173.01, 173.5],
            'implied_vol': [0.25, 0.25],
            'historical_vol': [0.22, 0.22],
            'weekly_log_return': [-0.0088, -0.008],
            'days_to_expiry': [19, 19],
            'p_calibrado': [0.99, 0.99],
            'p_calibrado_metodo': ['root', 'root'],
            'bs_preco_modificado': [2.75, 2.80],
            'bs_preco_modificado_erro_abs': [1e-14, 1e-14],
            'bs_preco_modificado_erro_rel': [5e-15, 5e-15],
        }
        
        df_dup = pd.DataFrame(test_data)
        
        print("📝 Testando inserção com dados duplicados (deve usar ON CONFLICT)...")
        db.upsert_options_test(df_dup)
        print("✅ ON CONFLICT funcionou corretamente!")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"⚠️  Erro (esperado para testes de constraint): {e}")
        traceback.print_exc()
        return False


if __name__ == "__main__":
    results = []
    
    results.append(("Conexão com DB", test_db_connection()))
    results.append(("Inserção teste", test_insert_test_data()))
    results.append(("Inserção CSV", test_insert_csv_data()))
    results.append(("Constraints", test_query_constraints()))
    
    print("\n" + "=" * 80)
    print("RESUMO DOS TESTES")
    print("=" * 80)
    
    for test_name, result in results:
        status = "✅ PASSOU" if result else "❌ FALHOU"
        print(f"{test_name}: {status}")
