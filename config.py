import os
from dotenv import load_dotenv, find_dotenv

# Конфигурация загрузки переменных окружения
# 1) Приоритетно загружаем .env.local (если есть) для личных локальных настроек
#    override=True — значения из .env.local перекрывают системные и дефолтные.
# 2) Затем загружаем стандартный .env для общих настроек.
# Примечание: оба файла игнорируются .gitignore и не попадают в репозиторий.
load_dotenv(dotenv_path=find_dotenv('.env.local'), override=True)
load_dotenv()

class Config:
    # API Keys
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
    
    # Domain Configuration
    DOMAIN_PACK = os.getenv("DOMAIN_PACK", "building_materials")
    
    # Google Sheets
    SHEETS_SPREADSHEET_ID = os.getenv("SHEETS_SPREADSHEET_ID", "")
    SHEETS_RANGE_PRODUCTS = os.getenv("SHEETS_RANGE_PRODUCTS", "Products!A:H")
    SHEETS_CREDENTIALS_PATH = os.getenv("SHEETS_CREDENTIALS_PATH", "credentials.json")
    
    # Database
    DB_PATH = os.getenv("DB_PATH", "app.db")
    SESSION_TIMEOUT_HOURS = int(os.getenv("SESSION_TIMEOUT_HOURS", "24"))
    
    # Vector Database
    VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", ".data/chroma")
    
    # OpenAI
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
