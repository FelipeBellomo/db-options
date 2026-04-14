import math
from datetime import datetime
from scipy.stats import norm
from scipy.optimize import brentq, minimize_scalar

def preco_modificado(S, E, r, data_atual, data_venc, sigma, p=1.0):
    T = (data_venc - datetime(1970, 1, 1)).days/365
    t = (data_atual - datetime(1970, 1, 1)).days/365
    tau = T - t
    if tau <= 0:
        return max(0.0, S - E)

    fator = math.exp((p - 1.0) * (sigma**2) * tau / 2.0)
    denom = sigma * math.sqrt(max(p, 1e-16) * tau)

    base = math.log(S/E) - 0.5*sigma**2*tau + r*tau
    d1 = (base + p*sigma**2*tau) / denom
    d2 = base / denom

    return fator * S * norm.cdf(d1) - math.exp(-r*tau) * E * norm.cdf(d2)

def resolve_p_por_preco(S, E, r, data_atual, data_venc, sigma, preco_mkt,
                        p_low=1e-6, p_high=10.0):
    # f(p) = modelo - mercado
    f = lambda p: preco_modificado(S,E,r,data_atual,data_venc,sigma,p) - preco_mkt

    # 1) Tenta bracketar (garantir sinais opostos)
    f_low, f_high = f(p_low), f(p_high)

    # Expande automaticamente se não houver mudança de sinal
    expand = 0
    while f_low * f_high > 0 and expand < 10:
        # expande para cima e para baixo (mantendo p>0)
        p_low = max(1e-12, p_low/2)
        p_high = p_high*2
        f_low, f_high = f(p_low), f(p_high)
        expand += 1

    if f_low * f_high <= 0:
        # 2) Temos mudança de sinal: usa Brentq (preciso e rápido)
        p_star = brentq(f, p_low, p_high, xtol=1e-10, rtol=1e-10, maxiter=200)
        return p_star, 'root'
    else:
        # 3) Sem raiz no intervalo razoável → minimiza SSE como fallback
        def sse(p):
            diff = f(p)
            return diff*diff
        res = minimize_scalar(sse, bounds=(p_low, p_high), method='bounded', options={'xatol':1e-9})
        return res.x, 'sse'

# ----- Exemplo rápido com seus dados -----
if __name__ == "__main__":
    S = 52.42
    E = 52.94
    r = 0.15
    sigma = 0.18
    data_atual = datetime(2025, 7, 30)
    data_venc = datetime(2025, 8, 15)

    preco_mkt = 1.12  # coloque aqui o preço observado da opção, prefira sempre a VWAP

    p_otimo, metodo = resolve_p_por_preco(S,E,r,data_atual,data_venc,sigma,preco_mkt)
    preco_fit = preco_modificado(S,E,r,data_atual,data_venc,sigma,p_otimo)
    print(f"Método: {metodo} | p* = {p_otimo:.10f} | preço(modelo) = {preco_fit:.6f} | preço(mkt) = {preco_mkt:.6f}")
