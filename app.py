"""
📺 Streamlit - Média de Preço de Televisores
App para exibir média de preço com planilha simples.

Autor: Fabricia Oliveira Montoia Franca (P)
Última atualização: out 2025
"""

from typing import List, Dict, Any, Optional
import os
import re
import statistics
import streamlit as st
import requests
import pandas as pd
from dotenv import load_dotenv

# -----------------------
# 🔹 Carrega variáveis do .env
# -----------------------
load_dotenv()
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY")

# -----------------------
# 🔹 Função utilitária
# -----------------------
def normalize_price(text: str) -> Optional[float]:
    """Extrai número de um texto que representa preço. Retorna float em BRL."""
    if not text or not isinstance(text, str):
        return None
    txt = text.strip().replace("R$", "").replace("$", "").replace("USD", "").replace(" ", "")
    if re.search(r"\d+\.\d+,\d+", txt):
        txt = txt.replace(".", "").replace(",", ".")
    else:
        if txt.count(",") == 1 and txt.count(".") == 0:
            txt = txt.replace(",", ".")
        else:
            txt = txt.replace(",", "")
    m = re.search(r"-?\d+(\.\d+)?", txt)
    if not m:
        return None
    try:
        return float(m.group(0))
    except:
        return None

# -----------------------
# 🔹 Coleta de dados das fontes
# -----------------------
@st.cache_data(ttl=600)
def fetch_mercadolivre(query: str, limit: int = 30) -> List[Dict[str, Any]]:
    url = "https://api.mercadolibre.com/sites/MLB/search"
    params = {"q": query, "limit": limit}
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        results = []
        for item in data.get("results", []):
            price = item.get("price")
            currency = item.get("currency_id")
            if price is None or currency != "BRL":
                continue
            seller = item.get("seller", {}).get("nickname") or item.get("seller", {}).get("id")
            results.append({
                "source": "Mercado Livre",
                "seller": seller or "Desconhecido",
                "title": item.get("title"),
                "price_raw": f"{price}",
                "price": float(price),
                "currency": "BRL",
                "link": item.get("permalink")
            })
        return results
    except Exception as e:
        print(f"[Aviso] Erro ao consultar Mercado Livre: {e}")
        return []

@st.cache_data(ttl=600)
def fetch_serpapi(query: str, num: int = 10) -> List[Dict[str, Any]]:
    if not SERPAPI_API_KEY:
        return []
    url = "https://serpapi.com/search.json"
    params = {
        "q": query,
        "engine": "google_shopping",
        "api_key": SERPAPI_API_KEY,
        "num": num,
        "gl": "br",
        "hl": "pt-BR"
    }
    try:
        resp = requests.get(url, params=params, timeout=12)
        resp.raise_for_status()
        data = resp.json()
        products = data.get("shopping_results") or []
        out = []
        for p in products:
            price = normalize_price(str(p.get("price") or p.get("extracted_price") or ""))
            currency = p.get("currency") or "BRL"
            if price is None or currency != "BRL":
                continue
            seller_name = (p.get("source") or p.get("store") or "Desconhecido").lower()
            if not any(s in seller_name for s in [
                "magalu", "casas bahia", "ponto", "mercado livre",
                "amazon.com.br", "americanas", "kabum", "submarino"
            ]):
                continue
            out.append({
                "source": "Google Shopping",
                "seller": p.get("source") or p.get("store") or "Desconhecido",
                "title": p.get("title"),
                "price_raw": p.get("price"),
                "price": price,
                "currency": "BRL",
                "link": p.get("link")
            })
        return out
    except Exception as e:
        print(f"[Aviso] Erro ao consultar SerpApi: {e}")
        return []

def fallback_mock_data(query: str) -> List[Dict[str, Any]]:
    return [
        {"source": "Amazon", "seller": "Amazon Brasil", "title": f"{query} - oferta A", "price": 3299.00, "link": ""},
        {"source": "Magazine Luiza", "seller": "Magalu", "title": f"{query} - oferta B", "price": 3149.00, "link": ""},
        {"source": "Casas Bahia", "seller": "Casas Bahia", "title": f"{query} - oferta C", "price": 3390.00, "link": ""},
        {"source": "Ponto", "seller": "Ponto Frio", "title": f"{query} - oferta D", "price": 2999.00, "link": ""},
    ]

# -----------------------
# 🔹 Estatísticas de preços
# -----------------------
def aggregate_prices(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    prices = [it["price"] for it in items if isinstance(it.get("price"), (int, float))]
    out = {"count": len(prices)}
    if not prices:
        out.update({"mean": None, "median": None, "min": None, "max": None, "std": None})
        return out
    out.update({
        "mean": statistics.mean(prices),
        "median": statistics.median(prices),
        "min": min(prices),
        "max": max(prices),
        "std": statistics.pstdev(prices)
    })
    return out

# -----------------------
# 🔹 Interface Streamlit
# -----------------------
st.set_page_config(page_title="📺 Consultar Preço", layout="wide")
st.image("image/novo_logo.png", width=750)
st.title("🔥 Consultor de Preço")

with st.sidebar:
    st.header("⚙️ Configuração")
    st.info("SERPAPI_API_KEY (opcional)")
    st.markdown("---")
    st.caption("Modo teste usa dados simulados se as APIs falharem.")

user_query = st.text_input("Digite o modelo ou marca:", placeholder="Ex: Samsung 55 polegadas")

if user_query:
    with st.spinner("🔍 Buscando modelos disponíveis..."):
        preliminary_results = fetch_mercadolivre(user_query) + fetch_serpapi(user_query)
        if not preliminary_results:
            preliminary_results = fallback_mock_data(user_query)

        models_df = pd.DataFrame(preliminary_results)
        models_df["model_title"] = models_df["title"].str[:80]
        model_options = models_df["model_title"].unique().tolist()

    model_query = st.selectbox("Selecione o modelo desejado:", model_options)

    if st.button("Analisar modelo selecionado"):
        with st.spinner("🔍 Consultando preços do modelo..."):
            allowed_sites = ["Mercado Livre", "Google Shopping", "Magalu", "Amazon", "Casas Bahia", "Ponto"]
            N = 10
            filtered_items = [
                i for i in preliminary_results
                if model_query in i["title"] and i["source"] in allowed_sites and i.get("currency") == "BRL"
            ][:N]

            if not filtered_items:
                st.warning("Nenhum preço encontrado. Usando dados simulados.")
                filtered_items = fallback_mock_data(model_query)

            df = pd.DataFrame(filtered_items)
            stats = aggregate_prices(filtered_items)

        # Formata preços em BRL
        df["Preço (R$)"] = df["price"].apply(lambda v: f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))

        # Adiciona linha da média de forma segura
        media = stats["mean"]
        if media is not None:
            df.loc[len(df)] = {
                "source": "Média",
                "seller": "-",
                "title": "-",
                "price": media,
                "Preço (R$)": f"R$ {media:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            }

        # Exibe planilha com média incluída
        st.subheader("📋 Ofertas e Média de Preço")
        st.dataframe(df[["source", "seller", "title", "Preço (R$)"]].rename(columns={
            "source": "Fonte",
            "seller": "Loja/Vendedor",
            "title": "Modelo"
        }))