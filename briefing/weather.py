"""
Cliente de Open-Meteo para pronostico de 7 dias con comparacion de modelos.
Usa best_match (consolidado) + GFS y ECMWF para detectar incertidumbre.
"""

from datetime import datetime
from typing import Optional
import requests


DEFAULT_LAT = -29.7937
DEFAULT_LON = -60.4674
DEFAULT_LOCATION_NAME = "Estancia Las Aves"

DISAGREEMENT_MM_THRESHOLD = 5.0
DISAGREEMENT_PCT_THRESHOLD = 0.5


def get_weekly_forecast(lat: float = DEFAULT_LAT, lon: float = DEFAULT_LON) -> Optional[dict]:
    consolidated = _fetch_forecast(lat, lon, model="best_match")
    if not consolidated:
        return None

    gfs = _fetch_forecast(lat, lon, model="gfs_seamless") or {}
    ecmwf = _fetch_forecast(lat, lon, model="ecmwf_ifs04") or {}

    days = []
    for day_consol in consolidated["days"]:
        date_key = day_consol["date"]
        gfs_day = _find_day(gfs, date_key)
        ecmwf_day = _find_day(ecmwf, date_key)

        models = {}
        if gfs_day:
            models["GFS"] = gfs_day["rain_mm"]
        if ecmwf_day:
            models["ECMWF"] = ecmwf_day["rain_mm"]

        day_consol["models"] = models
        day_consol["disagreement"] = _check_disagreement(models)
        days.append(day_consol)

    rainy_days = sum(1 for d in days if d["will_rain"])
    peak_day = max(days, key=lambda d: d["rain_mm"]) if days else None
    if peak_day and peak_day["rain_mm"] < 1.0:
        peak_day = None

    return {
        "location": DEFAULT_LOCATION_NAME,
        "lat": lat,
        "lon": lon,
        "days": days,
        "rain_total_mm": sum(d["rain_mm"] for d in days),
        "rainy_days": rainy_days,
        "frost_days": sum(1 for d in days if d["frost_risk"]),
        "peak_day": peak_day,
    }


def _fetch_forecast(lat, lon, model="best_match") -> Optional[dict]:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat, "longitude": lon, "models": model,
        "daily": ",".join([
            "temperature_2m_max", "temperature_2m_min", "precipitation_sum",
            "precipitation_probability_max", "precipitation_hours",
            "windspeed_10m_max", "weather_code",
        ]),
        "hourly": "precipitation",
        "timezone": "America/Argentina/Buenos_Aires",
        "forecast_days": 7,
    }
    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"[WARN] Modelo {model} fallo: {e}")
        return None

    daily = data.get("daily", {})
    dates = daily.get("time", [])
    t_max = daily.get("temperature_2m_max", [])
    t_min = daily.get("temperature_2m_min", [])
    rain = daily.get("precipitation_sum", [])
    rain_prob = daily.get("precipitation_probability_max", [])
    rain_hours = daily.get("precipitation_hours", [])
    wind = daily.get("windspeed_10m_max", [])
    codes = daily.get("weather_code", [])
    hourly = data.get("hourly", {})
    hourly_times = hourly.get("time", [])
    hourly_precip = hourly.get("precipitation", [])

    days = []
    for i, date_str in enumerate(dates):
        try:
            dt = datetime.fromisoformat(date_str).date()
        except (ValueError, TypeError):
            continue
        tmin = _safe_float(t_min, i)
        tmax = _safe_float(t_max, i)
        rain_mm = _safe_float(rain, i, 0.0) or 0.0
        rain_pct = _safe_float(rain_prob, i, 0.0) or 0.0
        rain_hrs = _safe_float(rain_hours, i, 0.0) or 0.0
        wind_kmh = _safe_float(wind, i, 0.0) or 0.0
        wcode = codes[i] if i < len(codes) else 0
        days.append({
            "date": dt, "day_name": _day_name_es(dt),
            "t_min": tmin, "t_max": tmax, "rain_mm": rain_mm,
            "rain_probability": rain_pct, "rain_hours": rain_hrs,
            "wind_kmh": wind_kmh,
            "frost_risk": tmin is not None and tmin <= 2.0,
            "description": _describe_weather_code(wcode),
            "peak_rain_hour": _find_peak_hour(dt, hourly_times, hourly_precip),
            "will_rain": rain_mm >= 1.0 or rain_pct >= 50,
        })
    return {"days": days}


def _find_day(forecast_data, date_value):
    if not forecast_data:
        return None
    for d in forecast_data.get("days", []):
        if d["date"] == date_value:
            return d
    return None


def _check_disagreement(models: dict) -> Optional[dict]:
    if len(models) < 2:
        return None
    values = list(models.values())
    vmax, vmin = max(values), min(values)
    diff = vmax - vmin
    if diff < DISAGREEMENT_MM_THRESHOLD or vmax == 0:
        return None
    if diff / vmax < DISAGREEMENT_PCT_THRESHOLD:
        return None
    return {"min_mm": vmin, "max_mm": vmax, "diff_mm": diff, "models": models}


def _safe_float(arr, i, default=None):
    if i >= len(arr):
        return default
    val = arr[i]
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _find_peak_hour(target_date, hourly_times, hourly_precip):
    max_precip, peak_hour = 0.0, None
    for i, time_str in enumerate(hourly_times):
        if i >= len(hourly_precip):
            break
        try:
            dt = datetime.fromisoformat(time_str)
        except (ValueError, TypeError):
            continue
        if dt.date() != target_date:
            continue
        precip = hourly_precip[i] or 0
        if precip > max_precip:
            max_precip, peak_hour = precip, dt.strftime("%H:%M")
    return peak_hour if max_precip >= 0.5 else None


def _day_name_es(d):
    return ["Lunes", "Martes", "Miercoles", "Jueves", "Viernes", "Sabado", "Domingo"][d.weekday()]


def _describe_weather_code(code):
    if code is None:
        return "-"
    mapping = {
        0: "Despejado", 1: "Mayormente despejado", 2: "Parcialmente nublado",
        3: "Nublado", 45: "Niebla", 48: "Niebla escarcha",
        51: "Llovizna leve", 53: "Llovizna", 55: "Llovizna intensa",
        61: "Lluvia leve", 63: "Lluvia", 65: "Lluvia intensa",
        71: "Nieve leve", 73: "Nieve", 75: "Nieve intensa",
        80: "Chaparrones", 81: "Chaparrones fuertes", 82: "Chaparrones violentos",
        95: "Tormenta", 96: "Tormenta con granizo", 99: "Tormenta intensa con granizo",
    }
    try:
        return mapping.get(int(code), "-")
    except (ValueError, TypeError):
        return "-"
