from datetime import datetime
import requests
from app.config import CBR_API_URL, OPEN_METEO_URL

_cbr_cache = {"time": None, "data": None}

def get_cbr_rates(): # Получаем данные курса валют с сайта ЦБ РФ через запросы
    now = datetime.now()
    if _cbr_cache["data"] and _cbr_cache["time"]:
        if (now - _cbr_cache["time"]).total_seconds() < 1800:
            return _cbr_cache["data"]
    try:
        response = requests.get(CBR_API_URL, timeout=5)
        if response.status_code == 200:
            raw = response.json()
            valute = raw.get("Valute", {})
            data = {
                "source": "ЦБ РФ (cbr-xml-daily.ru)",
                "date": str(raw.get("Date", ""))[:10],
                "rates": {
                    "USD": round(valute.get("USD", {}).get("Value", 96.5), 2),
                    "EUR": round(valute.get("EUR", {}).get("Value", 104.2), 2),
                    "CNY": round(valute.get("CNY", {}).get("Value", 13.3), 2),
                },
            }
            _cbr_cache["time"] = now
            _cbr_cache["data"] = data
            return data
    except requests.RequestException:
        pass
    return {
        "source": "резервный кеш ЦБ РФ",
        "date": now.strftime("%Y-%m-%d"),
        "rates": {"USD": 96.5, "EUR": 104.2, "CNY": 13.3},
    }

def convert_turnover(total_rub): # Перевод суточного оборота терминала из рубля в доллары и евро по курсу ЦБ РФ
    cbr = get_cbr_rates()
    rates = cbr["rates"]
    return {
        "RUB": round(total_rub, 2),
        "USD": round(total_rub / rates["USD"], 2),
        "EUR": round(total_rub / rates["EUR"], 2),
        "rates": rates,
        "source": cbr["source"],
        "date": cbr["date"],
    }

def get_city_weather(latitude, longitude): # Смотрим локацию терминала по координатам и получаем температуру на улице через Open Meteo API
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
                "temperature_c": weather.get("temperature", 15.0),
                "windspeed": weather.get("windspeed", 4.0),
            }
    except requests.RequestException:
        pass
    return {"status": "Резерв", "temperature_c": 15.0, "windspeed": 4.0}