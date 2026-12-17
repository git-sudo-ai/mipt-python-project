from datetime import datetime

import requests

from app.config import CBR_API_URL, OPEN_METEO_URL

_cbr_cache = {}


def get_cbr_rates():  # получаем курсы валют с сайта ЦБ РФ
    now = datetime.now()
    cached_time = _cbr_cache.get("time")
    cached_data = _cbr_cache.get("data")
    if cached_data and cached_time and (now - cached_time).total_seconds() < 1800:
        return cached_data
    try:
        response = requests.get(CBR_API_URL, timeout=5)
        if response.status_code == 200:
            raw = response.json()
            valute = raw.get("Valute", {})
            usd = valute.get("USD", {}).get("Value")
            eur = valute.get("EUR", {}).get("Value")
            cny = valute.get("CNY", {}).get("Value")
            if usd and eur and cny:
                data = {
                    "source": "ЦБ РФ (cbr-xml-daily.ru)",
                    "date": str(raw.get("Date", ""))[:10],
                    "rates": {
                        "USD": round(usd, 2),
                        "EUR": round(eur, 2),
                        "CNY": round(cny, 2),
                    },
                }
                _cbr_cache["time"] = now
                _cbr_cache["data"] = data
                return data
    except (requests.RequestException, ValueError):
        pass
    if cached_data:
        return cached_data
    return {
        "source": "ЦБ РФ недоступен",
        "date": None,
        "rates": None,
    }


def convert_turnover(
    total_rub,
):  # переводим суточный оборот в доллары и евро по курсу ЦБ РФ
    cbr = get_cbr_rates()
    rates = cbr["rates"]
    if not rates:
        return {
            "RUB": round(total_rub, 2),
            "USD": None,
            "EUR": None,
            "rates": None,
            "source": cbr["source"],
            "date": cbr["date"],
        }
    return {
        "RUB": round(total_rub, 2),
        "USD": round(total_rub / rates["USD"], 2),
        "EUR": round(total_rub / rates["EUR"], 2),
        "rates": rates,
        "source": cbr["source"],
        "date": cbr["date"],
    }


def get_city_weather(
    latitude, longitude
):  # получаем погоду по координатам терминала через Open-Meteo
    try:
        params = {
            "latitude": round(latitude, 4),
            "longitude": round(longitude, 4),
            "current_weather": "true",
        }
        response = requests.get(OPEN_METEO_URL, params=params, timeout=5)
        if response.status_code == 200:
            weather = response.json().get("current_weather", {})
            return {
                "status": "OK",
                "temperature_c": weather.get("temperature"),
                "windspeed": weather.get("windspeed"),
            }
    except (requests.RequestException, ValueError):
        pass
    return {"status": "Нет связи", "temperature_c": None, "windspeed": None}
