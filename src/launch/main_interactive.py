#!/usr/bin/env python3
"""
Launcher interativo para pipeline B3.

Este script pergunta o nome do arquivo COTAHIST e executa o pipeline completo:
1) lê TXT
2) cria CSV em saida_b3
3) insere resultados no Postgres (bova11_options)
"""

import sys
from pathlib import Path

# Configurar import para o package src (raiz do projeto)
project_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(project_root / "src"))

try:
    from services.pipeline import B3Pipeline
except ModuleNotFoundError as e:
    missing_pkg = e.name
    print(f"Erro: módulo requerido não encontrado: {missing_pkg}")
    print("Por favor ative seu virtualenv e instale dependências:")
    print("  source .venv/bin/activate")
    print("  pip install -r requirements.txt")
    sys.exit(1)


def main():
    print("=== B3 Pipeline Interativo ===")
    arquivo = input("Digite o caminho do arquivo COTAHIST (ex: COTAHIST_A2026.TXT): ").strip()
    if not arquivo:
        print("Nenhum arquivo informado. Saindo.")
        return

    path = Path(arquivo)
    if not path.exists():
        print(f"Arquivo nao encontrado: {path}")
        return

    output_dir = Path("saida_b3")
    output_dir.mkdir(parents=True, exist_ok=True)

    periodo = input("Período (7days/all) [all]: ").strip().lower() or "all"
    if periodo not in ["7days", "all"]:
        print("Período inválido, usando 'all'.")
        periodo = "all"

    db_config = {
        "host": "localhost",
        "dbname": "black-scholes-db",
        "user": "postgres",
        "password": "bc123",
        "port": "5432",
    }

    pipeline = B3Pipeline(save_to_db=True, db_config=db_config)

    try:
        pipeline.run_pipeline(str(path), str(output_dir), period=periodo)
        print("Pipeline executado com sucesso.")
        print(f"CSV gerado em: {output_dir}")
        print("Dados inseridos em bova11_options (Postgres).")
    except Exception as e:
        print(f"Erro ao executar pipeline: {e}")


if __name__ == "__main__":
    main()
