"""
Cliente de precios de granos: trigo, maiz, soja.

Fuente: Camara Arbitral de la Bolsa de Comercio de Rosario (cac.bcr.com.ar).
Es la pizarra de Rosario, referencia para Santa Fe. HTML limpio y estable.

Estrategia de fallback: si el scraping falla, devuelve None y el PDF muestra
un link a la fuente.
"""

import re
from typing import Optional
import requests
from bs4 import BeautifulSoup


PRICES_URL = "https://www.cac.bcr.com.ar/es/precios-de-pizarra"

# Granos que nos interesan y como aparecen en el sitio
GRAINS_OF_INTEREST = ["Trigo", "Maíz", "Soja"]


def get_grains_prices() -> Optional[dict]:
    """
    Obtiene precios de pizarra de Rosario.

    Retorna:
      {
        "source": "Camara Arbitral de Rosario (BCR)",
        "url": "...",
        "date": "DD/MM/YYYY" o None,
        "grains": {
          "Trigo": {"price_ars": 298400.0, "price_usd": 212.99, "unit": "$/tn"},
          "Maiz":  {...},
          "Soja":  {...},
        }
      }
    O None si no se pudo obtener.
    """
    try:
        resp = requests.get(
            PRICES_URL,
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0 (compatible; CattlerBot/1.0)"},
        )
        resp.raise_for_status()
        html = resp.text
    except Exception as e:
        print(f"[WARN] No se pudo obtener precios granos: {e}")
        return None

    try:
        soup = BeautifulSoup(html, "html.parser")
        grains = _parse_grains(soup)
        if grains:
            return {
                "source": "Camara Arbitral de Rosario (BCR)",
                "url": PRICES_URL,
                "date": _extract_date(soup),
                "grains": grains,
            }
        print("[WARN] No se pudieron extraer precios de granos del HTML")
        return None
    except Exception as e:
        print(f"[WARN] Error parseando HTML de granos: {e}")
        return None


def _parse_grains(soup) -> dict:
    """
    El sitio de Rosario estructura cada grano en un heading con el nombre,
    seguido del precio en pesos ($XXX.XXX,XX) y en dolares (US$ XXX,XX).

    Estrategia: recorrer el texto buscando, para cada grano, el bloque que
    sigue a su nombre y extraer el primer precio en pesos y el primero en USD.
    """
    grains = {}
    full_text = soup.get_text(separator="\n")
    lines = [l.strip() for l in full_text.split("\n") if l.strip()]

    for grain in GRAINS_OF_INTEREST:
        key = _normalize(grain)
        # Buscar la linea que es exactamente el nombre del grano
        for i, line in enumerate(lines):
            if _normalize(line) == key:
                # Mirar las siguientes ~6 lineas para encontrar precios.
                # Las juntamos en un solo texto para tolerar que "US$" y el
                # numero queden en lineas separadas.
                window_lines = lines[i + 1:i + 7]
                # Cortar si aparece otro grano en la ventana
                cut = len(window_lines)
                for j, w in enumerate(window_lines):
                    if any(_normalize(w) == _normalize(g) for g in GRAINS_OF_INTEREST):
                        cut = j
                        break
                window_lines = window_lines[:cut]
                window_text = " ".join(window_lines)

                price_ars = _parse_ars_from_block(window_text)
                price_usd = _parse_usd(window_text)

                if price_ars is not None:
                    grains[grain] = {
                        "price_ars": price_ars,
                        "price_usd": price_usd,
                        "unit": "$/tn",
                    }
                break

    return grains if grains else None


def _parse_ars_from_block(text: str) -> Optional[float]:
    """
    Extrae el primer precio en pesos de un bloque de texto.
    Toma el primer patron $XXX.XXX,XX que NO sea parte de US$.
    """
    # Remover los segmentos US$ XXX,XX para no confundir
    cleaned = re.sub(r"US\$\s*[\d\.]+,\d{2}", " ", text)
    m = re.search(r"\$\s*([\d\.]+),(\d{2})", cleaned)
    if not m:
        return None
    try:
        entero = m.group(1).replace(".", "")
        return float(f"{entero}.{m.group(2)}")
    except (ValueError, TypeError):
        return None


def _parse_ars(text: str) -> Optional[float]:
    """Extrae un precio en pesos formato $XXX.XXX,XX. Evita capturar US$."""
    if "US$" in text or "u$s" in text.lower():
        return None
    m = re.search(r"\$\s*([\d\.]+),(\d{2})", text)
    if not m:
        return None
    try:
        entero = m.group(1).replace(".", "")
        return float(f"{entero}.{m.group(2)}")
    except (ValueError, TypeError):
        return None


def _parse_usd(text: str) -> Optional[float]:
    """Extrae un precio en dolares formato US$ XXX,XX."""
    m = re.search(r"US\$\s*([\d\.]+),(\d{2})", text)
    if not m:
        return None
    try:
        entero = m.group(1).replace(".", "")
        return float(f"{entero}.{m.group(2)}")
    except (ValueError, TypeError):
        return None


def _extract_date(soup) -> Optional[str]:
    """Busca la fecha de la pizarra (formato DD/MM/YYYY)."""
    text = soup.get_text()
    m = re.search(r"del d[ií]a\s*(\d{2}/\d{2}/\d{4})", text)
    if m:
        return m.group(1)
    return None


def _normalize(text: str) -> str:
    text = text.lower().strip()
    for a, b in {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u"}.items():
        text = text.replace(a, b)
    return text


if __name__ == "__main__":
    data = get_grains_prices()
    if data:
        print(f"\n=== {data['source']} ===")
        print(f"Fecha: {data.get('date', 'S/D')}")
        for grain, info in data["grains"].items():
            ars = f"${info['price_ars']:,.0f}".replace(",", ".") if info.get("price_ars") else "S/D"
            usd = f"US${info['price_usd']:.2f}" if info.get("price_usd") else ""
            print(f"  {grain:8s} {ars}  {usd}")
    else:
        print("No se pudieron obtener precios (fallback).")
