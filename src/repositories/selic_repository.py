"""
Repository para dados da taxa Selic.

Este módulo implementa o acesso aos dados da taxa Selic
via API do Banco Central do Brasil.
"""

import requests


class SelicRepository:
    """Repository para dados da taxa Selic via API do BCB."""

    def get_selic_rate(self) -> float:
        """Obtém a taxa Selic atual."""
        url = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados/ultimos/1?formato=json"
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            dados = resp.json()
            if dados and len(dados) > 0:
                taxa_pct = float(dados[-1]["valor"])
                taxa_decimal = taxa_pct / 100.0
                print(f"[INFO] Selic Meta obtida: {taxa_pct:.2f}% a.a.")
                return taxa_decimal
        except Exception as e:
            print(f"[AVISO] Falha ao obter Selic: {e}")

        print("[AVISO] Usando taxa fallback: 15.00% a.a.")
        return 0.15