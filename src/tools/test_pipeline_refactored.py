#!/usr/bin/env python3
"""
Teste do pipeline refatorado com dados simulados.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

# Adicionar src ao path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

import pandas as pd
from services.pipeline import B3Pipeline
from models.data_models import OptionData

def test_pipeline_refactored():
    """Testa o pipeline refatorado com dados simulados."""
    print("=" * 80)
    print("TESTE DO PIPELINE REFATORADO")
    print("=" * 80)

    # Criar dados simulados de opções
    options_data = pd.DataFrame({
        'ticker': ['BOVAD180', 'BOVAD181'],
        'option_type': ['CALL', 'PUT'],
        'expiration_date': [datetime(2026, 5, 1), datetime(2026, 5, 1)],
        'strike': [120.0, 110.0],
        'close_price': [5.0, 3.0],
        'trade_date': [datetime(2026, 4, 10), datetime(2026, 4, 10)],
        'quantity': [1000, 2000],
        'trade_count': [10, 20],
        'financial_volume': [5000.0, 6000.0]
    })

    # Criar dados simulados de underlying
    underlying_data = pd.DataFrame({
        'trade_date': [datetime(2026, 4, 10)],
        'close_price': [115.0],
        'avg_price': [114.5]
    })

    # Mock dos repositórios para evitar dependências externas
    from unittest.mock import Mock, patch

    with patch('services.pipeline.CotahistRepository') as mock_cotahist, \
         patch('services.pipeline.SelicRepository') as mock_selic, \
         patch('services.pipeline.DBRepository') as mock_db:

        # Configurar mocks
        mock_cotahist.return_value.load_options_data.return_value = options_data
        mock_cotahist.return_value.load_underlying_data.return_value = underlying_data
        mock_selic.return_value.get_selic_rate.return_value = 0.105  # 10.5%

        # Mock DB
        mock_db_instance = Mock()
        mock_db.return_value = mock_db_instance

        # Executar pipeline
        pipeline = B3Pipeline(save_to_db=True, db_config={})

        # Criar diretório de saída
        Path("test_output").mkdir(exist_ok=True)

        try:
            pipeline.run_pipeline("fake_file.txt", "test_output", period="7days")
            print("✅ Pipeline executado com sucesso!")

            # Verificar se _persist_to_db foi chamado corretamente
            assert mock_db_instance._ensure_table_exists.call_count == 2, "Deve chamar _ensure_table_exists 2 vezes"
            assert mock_db_instance.upsert_options.call_count == 2, "Deve chamar upsert_options 2 vezes"

            # Verificar argumentos
            calls = mock_db_instance._ensure_table_exists.call_args_list
            table_names = [call[0][0] for call in calls]
            assert "bova11_options_historico" in table_names, "Deve criar tabela historico"
            assert "bova11_options_7dias" in table_names, "Deve criar tabela 7dias"

            print("✅ Teste de refatoração passou!")

        except Exception as e:
            print(f"❌ Erro no pipeline: {e}")
            import traceback
            traceback.print_exc()
            return False

    return True

if __name__ == "__main__":
    success = test_pipeline_refactored()
    if success:
        print("\n🎉 Todos os testes passaram!")
    else:
        print("\n💥 Testes falharam!")
        sys.exit(1)