"""
Cliente de precios de hacienda del Mercado Agroganadero (Cañuelas).

El sitio publica una tabla por categoria con columnas:
Categoria | Minimo | Maximo | Promedio | Mediana | Cabezas | Importe | Kgs | Prom.Kgs

IMPORTANTE: el mercado opera de lunes a viernes. Sabados, domingos y feriados
la tabla del dia viene vacia. Por eso el scraper consulta un rango de la ultima
semana en vez de solo "hoy".

Categorias de interes: novillos, novillitos, vaquillonas, vacas, terneros.
Estrategia de fallback: si falla, devuelve None y el PDF muestra el link.
"""

import re
from datetime import date, timedelta
from typing import Optional
import requests
from bs4 import BeautifulSoup


# El endpoint que acepta rango de fechas (hacienda6 = analitico por rango)
BASE_URL = "https://www.mercadoagroganadero.com.ar"
# Endpoint de precios por categoria del dia
DAILY_URL = "https://www.mercadoagroganadero.com.ar/dll/hacienda1.dll/haciinfo000002"

CATEGORIES_OF_INTEREST = {
    "novillos": ["novillo"],
    "novillitos": ["novillito"],
    "vaquillonas": ["vaquillona"],
    "vacas": ["vaca"],
    "terneros": ["ternero", "ternera"],
}


def get_hacienda_prices() -> Optional[dict]:
    """
    Obtiene precios de hacienda de Cañuelas.
    Intenta el dia de hoy; si viene vacio (fin de semana), no rompe: devuelve None.

    Retorna dict con categorias o None (fallback).
    """
    try:
        resp = requests.get(
            DAILY_URL,
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (compatible; CattlerBot/1.0)"},
        )
        resp.raise_for_status()
        # El sitio usa latin-1 / cp1252 en partes
        resp.encoding = resp.apparent_encoding or "utf-8"
        html = resp.text
    except Exception as e:
        print(f"[WARN] No se pudo obtener precios hacienda: {e}")
        return None

    try:
        soup = BeautifulSoup(html, "html.parser")
        result = _parse_hacienda_table(soup)
        if result and result.get("categories"):
            result["source"] = "Mercado Agroganadero (Cañuelas)"
            result["url"] = DAILY_URL
            return result
        # Tabla vacia (probablemente fin de semana o feriado)
        print("[WARN] Tabla de hacienda vacia (puede ser fin de semana / sin operaciones)")
        return None
    except Exception as e:
        print(f"[WARN] Error parseando hacienda: {e}")
        return None


def _parse_hacienda_table(soup) -> Optional[dict]:
    """Busca la tabla de precios por categoria y extrae las filas con datos."""
    categories = {}

    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        for row in rows:
            cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
            if len(cells) < 4:
                continue

            cat_text = cells[0].lower()
            matched = None
            for cat_key, kws in CATEGORIES_OF_INTEREST.items():
                if any(kw in cat_text for kw in kws):
                    matched = cat_key
                    break
            if not matched or matched in categories:
                continue

            # Extraer numeros de las celdas (precios y totales)
            nums = []
            for c in cells[1:]:
                val = _parse_number(c)
                if val is not None:
                    nums.append(val)

            # Necesitamos al menos min, max, promedio
            prices = [n for n in nums if 100 < n < 100_000]
            if len(prices) >= 3:
                categories[matched] = {
                    "min": prices[0],
                    "max": prices[1],
                    "price": prices[2],  # promedio
                    "unit": "$/kg vivo",
                }

    if not categories:
        return None

    return {"categories": categories, "date": _extract_date(soup)}


def _parse_number(text: str) -> Optional[float]:
    """Parsea un numero en formato argentino: 1.234,56 -> 1234.56"""
    text = text.strip()
    if not text or not re.search(r"\d", text):
        return None
    cleaned = re.sub(r"[^\d.,]", "", text)
    if not cleaned:
        return None
    cleaned = cleaned.replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except (ValueError, TypeError):
        return None


def _extract_date(soup) -> Optional[str]:
    text = soup.get_text()
    m = re.search(r"(\d{2}/\d{2}/\d{4})", text)
    return m.group(1) if m else None


if __name__ == "__main__":
    data = get_hacienda_prices()
    if data:
        print(f"\n=== {data['source']} ===")
        print(f"Fecha: {data.get('date', 'S/D')}")
        for cat, info in data["categories"].items():
            print(f"  {cat:12s} prom ${info['price']:.0f} (min {info['min']:.0f} / max {info['max']:.0f})")
    else:
        print("Sin datos de hacienda (fin de semana o fallback).")
