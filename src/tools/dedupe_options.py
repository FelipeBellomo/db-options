#!/usr/bin/env python3
"""Remove duplicatas na tabela bova11_options, mantendo apenas uma linha de cada opção."""

import argparse
import sys

try:
    import psycopg2
except ImportError as e:
    raise ImportError("psycopg2 não encontrado. Instale com 'pip install psycopg2-binary'") from e


def parse_args():
    parser = argparse.ArgumentParser(description="Deduplica a tabela bova11 no PostgreSQL")
    parser.add_argument("--host", default="localhost", help="Host do banco (default localhost)")
    parser.add_argument("--port", default="5432", help="Porta do banco (default 5432)")
    parser.add_argument("--dbname", default="black-scholes-db", help="Nome do banco (default black-scholes-db)")
    parser.add_argument("--user", default="postgres", help="Usuário do banco (default postgres)")
    parser.add_argument("--password", default="bc123", help="Senha do banco (default bc123)")
    parser.add_argument("--dry-run", action="store_true", help="Mostra contagem de duplicatas sem deletar")
    parser.add_argument("--by-first-last", action="store_true", help="Considera first_trade_date e last_trade_date na definição de duplicata")
    return parser.parse_args()


def connect_db(host, port, dbname, user, password):
    return psycopg2.connect(host=host, port=port, database=dbname, user=user, password=password)


def count_duplicates(cur, key_columns):
    cols = ", ".join(key_columns)
    cur.execute(f"""
        SELECT COUNT(*)
        FROM (
            SELECT {cols}, COUNT(*) AS c
            FROM bova11
            GROUP BY {cols}
            HAVING COUNT(*) > 1
        ) sub;
    """)
    return cur.fetchone()[0]


def delete_duplicates(cur, key_columns):
    cols = ", ".join(key_columns)
    # Mantém a menor id para cada grupo e remove os demais
    cur.execute(f"""
        WITH duplicates AS (
            SELECT id,
                   ROW_NUMBER() OVER (PARTITION BY {cols} ORDER BY id ASC) AS rn
            FROM bova11
        )
        DELETE FROM bova11
        WHERE id IN (SELECT id FROM duplicates WHERE rn > 1);
    """)
    return cur.rowcount


def main():
    args = parse_args()
    key_columns = ["ticker", "option_type", "expiration_date", "strike"]
    if args.by_first_last:
        key_columns += ["first_trade_date", "last_trade_date"]

    conn = connect_db(args.host, args.port, args.dbname, args.user, args.password)

    try:
        with conn.cursor() as cur:
            total_repeat_groups = count_duplicates(cur, key_columns)
            if total_repeat_groups == 0:
                print("Nenhuma duplicata encontrada para as colunas: {}".format(", ".join(key_columns)))
                return 0

            print(f"Grupos de duplicata encontrados: {total_repeat_groups} (chaves: {', '.join(key_columns)})")
            if args.dry_run:
                print("Dry-run ativo; nenhuma exclusão foi realizada.")
                return 0

            deleted_rows = delete_duplicates(cur, key_columns)
            conn.commit()
            print(f"Excluídas {deleted_rows} linhas duplicadas.")
            return 0

    except Exception as e:
        conn.rollback()
        print("Erro ao deduplicar:", e, file=sys.stderr)
        return 1

    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
