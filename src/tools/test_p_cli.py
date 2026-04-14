#!/usr/bin/env python3
"""Teste CLI para calibrar p no modelo Black-Scholes modificado."""

import argparse
import sys
from pathlib import Path
import numpy as np

# Garante import local do pacote src
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root / 'src'))

from pricing.black_scholes import BlackScholesModel
import psycopg2


def _fetch_rows_from_db(host, dbname, user, password, port, limit):
    query = """
        SELECT ticker, option_type, expiration_date, strike,
            option_price_obs AS preco_mkt,
            COALESCE(bova11_close, bova11_avg) AS underlying_price,
            T_years, days_to_maturity_corridos,
            COALESCE(risk_free_rate, 0.0) AS r,
            COALESCE(sigma_iv, sigma_21, sigma_63, sigma_126) AS sigma
        FROM bova11_options
        WHERE option_price_obs IS NOT NULL
          AND (bova11_close IS NOT NULL OR bova11_avg IS NOT NULL)
          AND (T_years IS NOT NULL OR days_to_maturity_corridos IS NOT NULL)
          AND (sigma_iv IS NOT NULL OR sigma_21 IS NOT NULL OR sigma_63 IS NOT NULL OR sigma_126 IS NOT NULL)
        ORDER BY expiration_date DESC
        LIMIT %s
    """
    conn = psycopg2.connect(host=host, database=dbname, user=user, password=password, port=port)
    cur = conn.cursor()
    cur.execute(query, (limit,))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def main():
    parser = argparse.ArgumentParser(description="Calibra p a partir de um preço de mercado e imprime o preço ajustado")
    parser.add_argument("--S", type=float, required=False, help="Preço do ativo subjacente")
    parser.add_argument("--K", type=float, required=False, help="Strike da opção")
    parser.add_argument("--T", type=float, default=None, help="Tempo para vencimento em anos")
    parser.add_argument("--days", type=float, default=None, help="Tempo para vencimento em dias úteis (usa 252 dias ano)")
    parser.add_argument("--r", type=float, required=False, help="Taxa livre de risco anual (ex: 0.15)")
    parser.add_argument("--sigma", type=float, required=False, help="Volatilidade implícita")
    parser.add_argument("--preco-mkt", type=float, required=False, help="Preço de mercado da opção")
    parser.add_argument("--p-low", type=float, default=1e-6, help="Limite inferior para calibragem de p")
    parser.add_argument("--p-high", type=float, default=10.0, help="Limite superior para calibragem de p")

    parser.add_argument("--db", action="store_true", help="Ler dados direto do banco em vez de argumentos explícitos")
    parser.add_argument("--db-host", default="localhost")
    parser.add_argument("--db-name", default="black-scholes-db")
    parser.add_argument("--db-user", default="postgres")
    parser.add_argument("--db-password", default="bc123")
    parser.add_argument("--db-port", default="5432")
    parser.add_argument("--db-limit", type=int, default=10, help="Número de linhas a testar do banco")

    args = parser.parse_args()

    model = BlackScholesModel()

    if args.db:
        print("[PASSO 1] Conectando ao banco de dados")
        rows = _fetch_rows_from_db(
            host=args.db_host,
            dbname=args.db_name,
            user=args.db_user,
            password=args.db_password,
            port=args.db_port,
            limit=args.db_limit,
        )

        if not rows:
            raise SystemExit("Nenhuma linha retornada do banco de dados")

        total = 0
        ok = 0

        for i, row in enumerate(rows, start=1):
            ticker, option_type, expiration_date, strike, preco_mkt, under_price, T_years, r, sigma = row
            total += 1
            print(f"\n[PASSO 2] Linha {i}/{len(rows)}: ticker={ticker}, strike={strike}, T_years={T_years}, sigma={sigma}")

            if any(v is None for v in (under_price, strike, preco_mkt, T_years, r, sigma)):
                print("- Ignorando devido a valores nulos")
                continue

            print(f"- Underlying={under_price}, preco_mkt={preco_mkt}, r={r}")
            p_fit, method = model.resolve_p_por_preco(
                S=under_price,
                K=strike,
                T=T_years,
                r=r,
                sigma=sigma,
                preco_mkt=preco_mkt,
                p_low=args.p_low,
                p_high=args.p_high,
            )

            if p_fit is None or (isinstance(p_fit, float) and np.isnan(p_fit)):
                print("- Falha na calibração p (retornou None/NaN)")
                continue

            precom = model.price_modificado(under_price, strike, T_years, r, sigma, p_fit)
            erro_abs = precom - preco_mkt
            erro_rel = erro_abs / preco_mkt if preco_mkt != 0 else None

            print(f"- Resultado p_calibrado={p_fit:.8f} ({method})")
            print(f"- price_modificado={precom:.8f}, preco_mkt={preco_mkt:.8f}")
            print(f"- erro_abs={erro_abs:.8e}, erro_rel={erro_rel:.8e}")

            ok += 1

        print(f"\n[PASSO FINAL] {ok}/{total} casos calculados com sucesso")
        return

    if args.S is None or args.K is None or args.r is None or args.sigma is None or args.preco_mkt is None:
        raise SystemExit("Parâmetros necessários ausentes: use --S --K --r --sigma --preco-mkt quando não usar --db")

    if args.T is None:
        if args.days is None:
            raise SystemExit("Informe --T ou --days")
        T = args.days / 252.0
    else:
        T = args.T

    if T <= 0:
        raise SystemExit("T deve ser > 0")

    p_fit, method = model.resolve_p_por_preco(
        S=args.S,
        K=args.K,
        T=T,
        r=args.r,
        sigma=args.sigma,
        preco_mkt=args.preco_mkt,
        p_low=args.p_low,
        p_high=args.p_high,
    )

    price_mod = model.price_modificado(args.S, args.K, T, args.r, args.sigma, p=p_fit if p_fit is not None else 1.0)

    print("p_calibrado:", p_fit)
    print("metodo:", method)
    print("price_modificado:", price_mod)
    print("preco_mkt:", args.preco_mkt)
    print("erro_abs:", price_mod - args.preco_mkt if p_fit is not None else None)
    print("erro_rel:", (price_mod - args.preco_mkt) / args.preco_mkt if p_fit is not None and args.preco_mkt != 0 else None)


if __name__ == "__main__":
    main()
