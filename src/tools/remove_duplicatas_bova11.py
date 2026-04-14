#!/usr/bin/env python3
"""
Script para remover duplicatas da tabela bova11 no PostgreSQL.

Uso:
    python remove_duplicatas_bova11.py                    # Remove duplicatas (modo real)
    python remove_duplicatas_bova11.py --dry-run          # Mostra estatísticas sem deletar
    python remove_duplicatas_bova11.py --key-cols col1,col2,col3  # Define colunas chave customizadas
    python remove_duplicatas_bova11.py --host dbhost --port 5432  # Usa host/port customizados
"""

import argparse
import sys
import os

# Adiciona o diretório de scripts ao path para importar Conexao
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'db_black', 'scripts'))

try:
    from db_conexao import Conexao
except ImportError as e:
    print(f"Erro ao importar Conexao: {e}", file=sys.stderr)
    print("Certifique-se que db_black/scripts/db_conexao.py existe", file=sys.stderr)
    sys.exit(1)


def parse_args():
    """Parse argumentos da linha de comando."""
    parser = argparse.ArgumentParser(
        description="Remove duplicatas da tabela bova11 no PostgreSQL",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  %(prog)s                                      # Remove duplicatas (modo real)
  %(prog)s --dry-run                            # Mostra estatísticas sem deletar
  %(prog)s --key-cols ticker,expiration_date   # Define colunas chave customizadas
  %(prog)s --host localhost --port 5432         # Usa host/port customizados
        """
    )
    
    parser.add_argument(
        "--host", 
        default="localhost", 
        help="Host do banco PostgreSQL (default: localhost)"
    )
    parser.add_argument(
        "--port", 
        default="5432", 
        help="Porta do banco PostgreSQL (default: 5432)"
    )
    parser.add_argument(
        "--dbname", 
        default="black-scholes-db", 
        help="Nome do banco de dados (default: black-scholes-db)"
    )
    parser.add_argument(
        "--user", 
        default="postgres", 
        help="Usuário do banco (default: postgres)"
    )
    parser.add_argument(
        "--password", 
        default="bc123", 
        help="Senha do banco (default: bc123)"
    )
    parser.add_argument(
        "--table",
        default="bova11",
        help="Nome da tabela (default: bova11)"
    )
    parser.add_argument(
        "--key-cols",
        default="ticker,option_type,expiration_date,strike",
        help="Colunas que definem uma linha única (comma-separated). "
             "Default: ticker,option_type,expiration_date,strike"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Mostra contagem de duplicatas sem deletar"
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Modo verbose com mais detalhes"
    )
    
    return parser.parse_args()


def get_table_stats(conexao, table_name):
    """Obtém estatísticas da tabela."""
    stats = {}
    
    # Total de linhas
    result = conexao.consultar(f"SELECT COUNT(*) as total FROM {table_name}")
    if result:
        stats['total_rows'] = result[0]['total']
    
    # Colunas da tabela
    result = conexao.consultar(f"""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = %s 
        ORDER BY ordinal_position
    """, (table_name,))
    if result:
        stats['columns'] = [row['column_name'] for row in result]
    
    return stats


def count_duplicates(conexao, table_name, key_cols):
    """
    Conta grupos que têm duplicatas baseado nas colunas chave.
    Retorna os grupos duplicados com suas contagens.
    """
    cols_str = ", ".join(key_cols)
    
    sql = f"""
    SELECT {cols_str}, COUNT(*) as duplicates
    FROM {table_name}
    GROUP BY {cols_str}
    HAVING COUNT(*) > 1
    ORDER BY COUNT(*) DESC
    """
    
    result = conexao.consultar(sql)
    return result if result else []


def count_total_duplicate_rows(conexao, table_name, key_cols):
    """Conta o total de linhas duplicadas (linhas que serão deletadas)."""
    cols_str = ", ".join(key_cols)
    
    sql = f"""
    WITH duplicates AS (
        SELECT id, 
               ROW_NUMBER() OVER (PARTITION BY {cols_str} ORDER BY id ASC) as rn
        FROM {table_name}
    )
    SELECT COUNT(*) as total_to_delete
    FROM duplicates
    WHERE rn > 1
    """
    
    result = conexao.consultar(sql)
    return result[0]['total_to_delete'] if result else 0


def delete_duplicates(conexao, table_name, key_cols):
    """
    Remove duplicatas mantendo a linha com menor ID para cada grupo.
    Retorna o número de linhas deletadas.
    """
    cols_str = ", ".join(key_cols)
    
    sql = f"""
    WITH duplicates AS (
        SELECT id,
               ROW_NUMBER() OVER (PARTITION BY {cols_str} ORDER BY id ASC) as rn
        FROM {table_name}
    )
    DELETE FROM {table_name}
    WHERE id IN (SELECT id FROM duplicates WHERE rn > 1)
    """
    
    return conexao.manipular(sql)


def main():
    args = parse_args()
    
    # Parse das colunas chave
    key_cols = [col.strip() for col in args.key_cols.split(',')]
    
    if not key_cols:
        print("Erro: Nenhuma coluna chave especificada", file=sys.stderr)
        return 1
    
    print(f"{'='*70}")
    print(f"Remoção de Duplicatas - Tabela: {args.table}")
    print(f"{'='*70}")
    print(f"Configuração do Banco:")
    print(f"  Host: {args.host}:{args.port}")
    print(f"  Banco: {args.dbname}")
    print(f"  Usuário: {args.user}")
    print(f"\nColunas Chave: {', '.join(key_cols)}")
    print(f"Modo: {'DRY-RUN' if args.dry_run else 'REAL'}")
    print(f"{'='*70}\n")
    
    # Conecta ao banco
    try:
        conexao = Conexao(
            mhost=args.host,
            db=args.dbname,
            usr=args.user,
            pwd=args.password,
            porta=args.port
        )
    except Exception as e:
        print(f"Erro ao conectar ao banco: {e}", file=sys.stderr)
        return 1
    
    try:
        # Obtém estatísticas da tabela
        print("Coletando informações da tabela...")
        stats = get_table_stats(conexao, args.table)
        
        if not stats:
            print(f"Erro: Tabela {args.table} não encontrada", file=sys.stderr)
            return 1
        
        print(f"\nEstatísticas da Tabela:")
        print(f"  Total de linhas: {stats['total_rows']:,}")
        print(f"  Colunas: {len(stats['columns'])}")
        if args.verbose:
            print(f"      {', '.join(stats['columns'])}")
        
        # Conta duplicatas
        print(f"\nAnalisando duplicatas...")
        dup_groups = count_duplicates(conexao, args.table, key_cols)
        
        if not dup_groups:
            print(f"\n✓ Nenhuma duplicata encontrada!")
            print(f"  A tabela já está limpa.")
            return 0
        
        # Conta linhas a deletar
        rows_to_delete = count_total_duplicate_rows(conexao, args.table, key_cols)
        
        print(f"\nResultado da Análise:")
        print(f"  Grupos com duplicatas: {len(dup_groups)}")
        print(f"  Linhas a deletar: {rows_to_delete}")
        print(f"  Linhas após limpeza: {stats['total_rows'] - rows_to_delete:,}")
        
        if args.verbose and len(dup_groups) <= 10:
            print(f"\nGrupos duplicados (top 10):")
            for i, group in enumerate(dup_groups[:10], 1):
                dup_count = group.pop('duplicates', group.pop('COUNT(*)', 0))
                print(f"  {i}. {group} -> {dup_count} ocorrências")
        
        # Modo dry-run
        if args.dry_run:
            print(f"\n{'='*70}")
            print("MODO DRY-RUN: Nenhuma exclusão foi realizada.")
            print(f"{'='*70}")
            return 0
        
        # Confirma deleção
        print(f"\n{'='*70}")
        response = input(f"Deseja deletar {rows_to_delete} linhas duplicadas? (s/n): ").strip().lower()
        
        if response != 's':
            print("Operação cancelada pelo usuário.")
            return 0
        
        # Deleta duplicatas
        print(f"\nDeletando duplicatas...")
        success = delete_duplicates(conexao, args.table, key_cols)
        
        if success:
            print(f"✓ Sucesso! Deletadas {rows_to_delete} linhas.")
            
            # Verifica resultado
            stats_after = get_table_stats(conexao, args.table)
            print(f"\nEstatísticas após limpeza:")
            print(f"  Total de linhas: {stats_after['total_rows']:,}")
            print(f"  Linhas removidas: {stats['total_rows'] - stats_after['total_rows']:,}")
        else:
            print(f"Erro ao deletar duplicatas.", file=sys.stderr)
            return 1
        
        print(f"\n{'='*70}\nOperação concluída com sucesso!")
        return 0
        
    except KeyboardInterrupt:
        print("\n\nOperação cancelada pelo usuário.", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Erro inesperado: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1
    finally:
        conexao.fechar()


if __name__ == "__main__":
    sys.exit(main())
