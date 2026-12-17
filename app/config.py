import os

BASE_DIR = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
DB_PATH = os.path.join(BASE_DIR, "terminals_fleet.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"
CSV_DATA_PATH = os.path.join(BASE_DIR, "data", "payment_terminals_monitoring.csv")

CBR_API_URL = "https://www.cbr-xml-daily.ru/daily_json.js"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
