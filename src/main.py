#!/usr/bin/env python3
"""
Ponto de entrada principal para o pipeline B3.

Este script executa o processamento completo de dados
de opções da B3 usando a arquitetura modular.
"""

import sys
import argparse
from pathlib import Path

# Adicionar src ao path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from services.pipeline import B3Pipeline


def main():
    """Função principal."""
    parser = argparse.ArgumentParser(description="Pipeline de processamento B3")
    parser.add_argument("cotahist_file", help="Arquivo COTAHIST para processar")
    parser.add_argument("--output-dir", default="saida_b3",
                       help="Diretório de saída (padrão: saida_b3)")

    args = parser.parse_args()

    # Verificar se arquivo existe
    if not Path(args.cotahist_file).exists():
        print(f"Erro: Arquivo {args.cotahist_file} não encontrado.")
        sys.exit(1)

    # Criar diretório de saída se não existir
    Path(args.output_dir).mkdir(exist_ok=True)

    # Executar pipeline
    try:
        pipeline = B3Pipeline()
        pipeline.run_pipeline(args.cotahist_file, args.output_dir)
        print("Processamento concluído com sucesso!")
    except Exception as e:
        print(f"Erro durante processamento: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()