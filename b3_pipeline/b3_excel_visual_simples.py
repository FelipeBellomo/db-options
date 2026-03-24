from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# ============================================================
# SCRIPT VISUAL (COM COLUNAS DE VOLATILIDADE IMPLÍCITA)
# Detecta automaticamente o CSV mais recente gerado pelo pipeline
# ============================================================

BASE_DIR = Path(".")
OUTPUT_DIR = BASE_DIR / "saida_b3"

# ------------------------------------------------------------
# Detectar automaticamente o CSV mais recente do pipeline
# Padrão: bova11_tabela_final_top15_periodo_*_3vols.csv
# ------------------------------------------------------------
csv_candidates = sorted(
    OUTPUT_DIR.glob("bova11_tabela_final_top15_periodo_*_3vols.csv"),
    key=lambda p: p.stat().st_mtime,
    reverse=True,
)

if not csv_candidates:
    raise FileNotFoundError(
        "Nenhum CSV do pipeline encontrado em saida_b3/. "
        "Rode primeiro o script b3_bova11_top15_3vols.py"
    )

INPUT_FILE = csv_candidates[0]

# Gera o nome do Excel com o mesmo sufixo do CSV
# Ex: bova11_tabela_final_top15_periodo_jan_fev_mar_2026_3vols.csv
#  -> bova11_visual_simples_periodo_jan_fev_mar_2026_3vols.xlsx
csv_stem = INPUT_FILE.stem  # sem extensão
period_suffix = csv_stem.replace("bova11_tabela_final_top15_", "")
OUTPUT_FILE = OUTPUT_DIR / f"bova11_visual_simples_{period_suffix}.xlsx"

print(f"[INFO] CSV detectado:  {INPUT_FILE.name}")
print(f"[INFO] Excel de saída: {OUTPUT_FILE.name}")

df = pd.read_csv(INPUT_FILE, low_memory=False)

# ------------------------------------------------------------
# Renomear colunas para português
# ------------------------------------------------------------
COLUNAS_PT = {
    "trade_date": "Data_Pregao",
    "ticker": "Ticker",
    "option_type": "Tipo_Opcao",
    "strike": "Strike",
    "maturity_date": "Data_Vencimento",
    "expiration_date": "Data_Vencimento",
    "days_to_maturity_corridos": "Dias_Venc_Corridos",
    "bus_days_to_maturity": "Dias_Uteis_Venc",
    "T_years": "T_Anos",
    "sum_trade_count": "Qtd_Negocios",
    "sum_quantity": "Qtd_Contratos",
    "sum_financial_volume": "Volume_Financeiro",
    "weighted_price_contract": "Preco_Medio_Pond",
    "option_price_obs": "Preco_Opcao_Obs",
    "bova11_close": "BOVA11_Fechamento",
    "bova11_avg": "BOVA11_Media",
    "bova11_trade_count": "BOVA11_Qtd_Negocios",
    "bova11_quantity": "BOVA11_Qtd_Contratos",
    "bova11_financial_volume": "BOVA11_Volume_Fin",
    "risk_free_rate": "Taxa_Livre_Risco",
    "rank_top15": "Ranking_Top15",
    "liquidity_score": "Score_Liquidez",
    "sigma_iv": "Vol_Implicita_IV",
    "bs_price_iv": "Preco_BS_IV",
    "abs_error_bs_iv": "Erro_Abs_BS_IV",
    "rel_error_bs_iv": "Erro_Rel_BS_IV",
    "sigma_21": "Vol_Hist_21d",
    "bs_price_21": "Preco_BS_21d",
    "abs_error_bs_21": "Erro_Abs_BS_21d",
    "rel_error_bs_21": "Erro_Rel_BS_21d",
    "sigma_63": "Vol_Hist_63d",
    "bs_price_63": "Preco_BS_63d",
    "abs_error_bs_63": "Erro_Abs_BS_63d",
    "rel_error_bs_63": "Erro_Rel_BS_63d",
    "sigma_126": "Vol_Hist_126d",
    "bs_price_126": "Preco_BS_126d",
    "abs_error_bs_126": "Erro_Abs_BS_126d",
    "rel_error_bs_126": "Erro_Rel_BS_126d",
    "iv_minus_hv21": "Spread_IV_HV21",
    "iv_minus_hv63": "Spread_IV_HV63",
    "iv_minus_hv126": "Spread_IV_HV126",
}

df.rename(columns=COLUNAS_PT, inplace=True)

with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
    df.to_excel(writer, index=False, sheet_name="Base_Final")

wb = load_workbook(OUTPUT_FILE)
ws = wb["Base_Final"]

# ------------------------------------------------------------
# 1. Comentários explicativos em cada coluna
# ------------------------------------------------------------
COMENTARIOS = {
    "Data_Pregao": "Data do pregão (dia de negociação na B3).",
    "Ticker": "Código de negociação da opção (ex: BOVAK135).",
    "Tipo_Opcao": "Tipo da opção: CALL (compra) ou PUT (venda).",
    "Strike": "Preço de exercício da opção (em R$).",
    "Data_Vencimento": "Data de vencimento (expiração) da opção.",
    "Dias_Venc_Corridos": "Dias corridos até o vencimento da opção.",
    "Dias_Uteis_Venc": "Dias úteis até o vencimento da opção.",
    "T_Anos": "Tempo até o vencimento expresso em fração de ano (base dias úteis / 252).",
    "Qtd_Negocios": "Quantidade total de negócios realizados com a opção no dia.",
    "Qtd_Contratos": "Quantidade total de contratos negociados da opção no dia.",
    "Volume_Financeiro": "Volume financeiro total negociado da opção no dia (em R$).",
    "Preco_Medio_Pond": "Preço médio ponderado pelo volume dos contratos negociados (em R$).",
    "Preco_Opcao_Obs": "Preço observado da opção usado como referência para o modelo (em R$).",
    "BOVA11_Fechamento": "Preço de fechamento do BOVA11 (ativo-objeto) no dia (em R$).",
    "BOVA11_Media": "Preço médio do BOVA11 no dia (em R$).",
    "BOVA11_Qtd_Negocios": "Quantidade de negócios do BOVA11 no dia.",
    "BOVA11_Qtd_Contratos": "Quantidade de cotas de BOVA11 negociadas no dia.",
    "BOVA11_Volume_Fin": "Volume financeiro do BOVA11 no dia (em R$).",
    "Taxa_Livre_Risco": "Taxa livre de risco (Selic over anualizada) usada no modelo Black-Scholes.",
    "Ranking_Top15": "Posição no ranking das 15 opções mais líquidas do dia.",
    "Score_Liquidez": "Score de liquidez calculado (combina volume, negócios e contratos).",
    "Vol_Implicita_IV": (
        "Volatilidade Implícita (IV): volatilidade extraída inversamente do preço "
        "de mercado da opção via Black-Scholes. Reflete a expectativa do mercado "
        "para a volatilidade futura."
    ),
    "Preco_BS_IV": (
        "Preço teórico da opção calculado pelo modelo Black-Scholes "
        "usando a volatilidade implícita (IV). Deve ser ≈ preço observado."
    ),
    "Erro_Abs_BS_IV": (
        "Erro absoluto: |Preço BS(IV) - Preço Observado|. "
        "Deve ser ~0, pois IV é calibrada a partir do próprio preço."
    ),
    "Erro_Rel_BS_IV": (
        "Erro relativo: Erro Absoluto / Preço Observado. "
        "Deve ser ~0% (controle de qualidade da calibração)."
    ),
    "Vol_Hist_21d": (
        "Volatilidade Histórica de 21 dias úteis (~1 mês). "
        "Calculada com retornos logarítmicos do BOVA11, anualizada (×√252)."
    ),
    "Preco_BS_21d": "Preço teórico Black-Scholes usando a volatilidade histórica de 21 dias.",
    "Erro_Abs_BS_21d": "Erro absoluto: |Preço BS(HV21) - Preço Observado| (em R$).",
    "Erro_Rel_BS_21d": "Erro relativo: Erro Absoluto / Preço Observado (HV 21 dias).",
    "Vol_Hist_63d": (
        "Volatilidade Histórica de 63 dias úteis (~3 meses). "
        "Calculada com retornos logarítmicos do BOVA11, anualizada (×√252)."
    ),
    "Preco_BS_63d": "Preço teórico Black-Scholes usando a volatilidade histórica de 63 dias.",
    "Erro_Abs_BS_63d": "Erro absoluto: |Preço BS(HV63) - Preço Observado| (em R$).",
    "Erro_Rel_BS_63d": "Erro relativo: Erro Absoluto / Preço Observado (HV 63 dias).",
    "Vol_Hist_126d": (
        "Volatilidade Histórica de 126 dias úteis (~6 meses). "
        "Calculada com retornos logarítmicos do BOVA11, anualizada (×√252)."
    ),
    "Preco_BS_126d": "Preço teórico Black-Scholes usando a volatilidade histórica de 126 dias.",
    "Erro_Abs_BS_126d": "Erro absoluto: |Preço BS(HV126) - Preço Observado| (em R$).",
    "Erro_Rel_BS_126d": "Erro relativo: Erro Absoluto / Preço Observado (HV 126 dias).",
    "Spread_IV_HV21": (
        "Spread IV - HV21: diferença entre a volatilidade implícita e a histórica de 21 dias. "
        "Positivo = opções 'caras' vs histórico recente. "
        "Negativo = opções 'baratas' vs histórico recente."
    ),
    "Spread_IV_HV63": (
        "Spread IV - HV63: diferença entre a volatilidade implícita e a histórica de 63 dias. "
        "Positivo = opções 'caras' vs histórico de 3 meses. "
        "Negativo = opções 'baratas' vs histórico de 3 meses."
    ),
    "Spread_IV_HV126": (
        "Spread IV - HV126: diferença entre a volatilidade implícita e a histórica de 126 dias. "
        "Positivo = opções 'caras' vs histórico de 6 meses. "
        "Negativo = opções 'baratas' vs histórico de 6 meses."
    ),
}

AUTOR = "B3 Pipeline"

for cell in ws[1]:
    col_name = cell.value
    if col_name in COMENTARIOS:
        cell.comment = Comment(COMENTARIOS[col_name], AUTOR)

# ------------------------------------------------------------
# 2. Cabeçalho
# ------------------------------------------------------------
header_fill = PatternFill("solid", fgColor="1F4E78")
header_font = Font(color="FFFFFF", bold=True, size=10)

for cell in ws[1]:
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = Alignment(
        horizontal="center", vertical="center", wrap_text=True
    )

ws.freeze_panes = "A2"
ws.auto_filter.ref = ws.dimensions

# ------------------------------------------------------------
# 3. Ajuste de largura das colunas
# ------------------------------------------------------------
for col_cells in ws.columns:
    col_letter = get_column_letter(col_cells[0].column)
    max_len = 0
    for cell in col_cells:
        value = "" if cell.value is None else str(cell.value)
        max_len = max(max_len, len(value))
    ws.column_dimensions[col_letter].width = min(max_len + 2, 28)

# ------------------------------------------------------------
# 4. Destacar colunas por grupo de volatilidade
# ------------------------------------------------------------
header_map = {cell.value: cell.column for cell in ws[1]}

highlight_colors = {
    # IV (roxo claro)
    "Vol_Implicita_IV": "E8DAEF",
    "Preco_BS_IV": "E8DAEF",
    "Erro_Abs_BS_IV": "E8DAEF",
    "Erro_Rel_BS_IV": "E8DAEF",
    # HV21 (azul claro)
    "Vol_Hist_21d": "D9EAF7",
    "Preco_BS_21d": "D9EAF7",
    "Erro_Abs_BS_21d": "D9EAF7",
    "Erro_Rel_BS_21d": "D9EAF7",
    # HV63 (verde claro)
    "Vol_Hist_63d": "E2F0D9",
    "Preco_BS_63d": "E2F0D9",
    "Erro_Abs_BS_63d": "E2F0D9",
    "Erro_Rel_BS_63d": "E2F0D9",
    # HV126 (amarelo claro)
    "Vol_Hist_126d": "FFF2CC",
    "Preco_BS_126d": "FFF2CC",
    "Erro_Abs_BS_126d": "FFF2CC",
    "Erro_Rel_BS_126d": "FFF2CC",
    # Spreads IV - HV (laranja claro)
    "Spread_IV_HV21": "FCE4D6",
    "Spread_IV_HV63": "FCE4D6",
    "Spread_IV_HV126": "FCE4D6",
}

for col_name, color in highlight_colors.items():
    if col_name in header_map:
        col_idx = header_map[col_name]
        fill = PatternFill("solid", fgColor=color)
        for row in range(1, ws.max_row + 1):
            ws.cell(row=row, column=col_idx).fill = fill

# Reaplica cabeçalho nas colunas com destaque
for col_name in highlight_colors:
    if col_name in header_map:
        col_idx = header_map[col_name]
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )

# ------------------------------------------------------------
# 5. Formatação numérica
# ------------------------------------------------------------
money_cols = [
    "Preco_Medio_Pond",
    "Preco_Opcao_Obs",
    "BOVA11_Fechamento",
    "BOVA11_Media",
    "Preco_BS_IV",
    "Preco_BS_21d",
    "Preco_BS_63d",
    "Preco_BS_126d",
    "Erro_Abs_BS_IV",
    "Erro_Abs_BS_21d",
    "Erro_Abs_BS_63d",
    "Erro_Abs_BS_126d",
    "Strike",
]

pct_cols = [
    "Taxa_Livre_Risco",
    "Vol_Implicita_IV",
    "Vol_Hist_21d",
    "Vol_Hist_63d",
    "Vol_Hist_126d",
    "Erro_Rel_BS_IV",
    "Erro_Rel_BS_21d",
    "Erro_Rel_BS_63d",
    "Erro_Rel_BS_126d",
    "Spread_IV_HV21",
    "Spread_IV_HV63",
    "Spread_IV_HV126",
]

decimal4_cols = [
    "T_Anos",
    "Score_Liquidez",
]

integer_cols = [
    "Dias_Uteis_Venc",
    "Dias_Venc_Corridos",
    "Qtd_Negocios",
    "Qtd_Contratos",
    "BOVA11_Qtd_Negocios",
    "BOVA11_Qtd_Contratos",
    "Ranking_Top15",
]

volume_cols = [
    "Volume_Financeiro",
    "BOVA11_Volume_Fin",
]

for col_name in money_cols:
    if col_name in header_map:
        col_idx = header_map[col_name]
        for row in range(2, ws.max_row + 1):
            ws.cell(row=row, column=col_idx).number_format = "#,##0.00"

for col_name in pct_cols:
    if col_name in header_map:
        col_idx = header_map[col_name]
        for row in range(2, ws.max_row + 1):
            ws.cell(row=row, column=col_idx).number_format = "0.00%"

for col_name in decimal4_cols:
    if col_name in header_map:
        col_idx = header_map[col_name]
        for row in range(2, ws.max_row + 1):
            ws.cell(row=row, column=col_idx).number_format = "0.0000"

for col_name in integer_cols:
    if col_name in header_map:
        col_idx = header_map[col_name]
        for row in range(2, ws.max_row + 1):
            ws.cell(row=row, column=col_idx).number_format = "#,##0"

for col_name in volume_cols:
    if col_name in header_map:
        col_idx = header_map[col_name]
        for row in range(2, ws.max_row + 1):
            ws.cell(row=row, column=col_idx).number_format = "#,##0.00"

# ------------------------------------------------------------
# 6. Bordas e alinhamento
# ------------------------------------------------------------
thin_border = Border(
    left=Side(style="thin", color="D0D0D0"),
    right=Side(style="thin", color="D0D0D0"),
    top=Side(style="thin", color="D0D0D0"),
    bottom=Side(style="thin", color="D0D0D0"),
)

for row in ws.iter_rows(
    min_row=2, max_row=ws.max_row, max_col=ws.max_column
):
    for cell in row:
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="center", vertical="center")

# ------------------------------------------------------------
# 7. Zebra stripes (linhas alternadas)
# ------------------------------------------------------------
zebra_fill = PatternFill("solid", fgColor="F2F2F2")

for row_idx in range(3, ws.max_row + 1, 2):
    for col_idx in range(1, ws.max_column + 1):
        col_name_for_cell = None
        for name, cidx in header_map.items():
            if cidx == col_idx:
                col_name_for_cell = name
                break
        if col_name_for_cell not in highlight_colors:
            ws.cell(row=row_idx, column=col_idx).fill = zebra_fill

# ------------------------------------------------------------
# 8. Salva
# ------------------------------------------------------------
wb.save(OUTPUT_FILE)

print(f"\nArquivo Excel gerado com sucesso: {OUTPUT_FILE}")
