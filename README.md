# AI Sales Expert Bot

Универсальный AI-бот для продаж с экспертными знаниями через RAG и Domain Packs.

## Возможности

✅ **Универсальная архитектура** - смена домена без изменения кода  
✅ **RAG (Retrieval Augmented Generation)** - ответы на основе реальных документов  
✅ **Google Sheets интеграция** - каталог товаров в реальном времени  
✅ **Умные калькуляторы** - расчет материалов (краска, клей, бетон)  
✅ **Контекстная память** - бот помнит имя и историю диалога  
✅ **No re-greetings** - естественное общение без повторных приветствий  

## Быстрый старт

### 1. Установка

```bash
# Клонируйте репозиторий
git clone <repo-url>
cd ai-sales-bot

# Создайте виртуальное окружение
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows

# Установите зависимости
pip install -r requirements.txt

# Настройте проект
python setup.py
```

### 2. Конфигурация

Создайте `.env` файл:

```bash
cp .env.example .env
```

Заполните обязательные параметры:
- `OPENAI_API_KEY` - ключ OpenAI API
- `TELEGRAM_TOKEN` - токен бота от @BotFather
- `SHEETS_SPREADSHEET_ID` - ID Google Sheets с каталогом
- `SHEETS_CREDENTIALS_PATH` - путь к credentials.json

### 3. Google Sheets Setup

Создайте таблицу со структурой:

| SKU | Name | Category | Price | Stock | Description | AttributesJSON | Unit |
|-----|------|----------|-------|-------|-------------|----------------|------|
| PAINT-001 | Краска матовая белая | Краски | 8500 | 15 | Интерьерная краска | {"finish":"matte","coverage":12} | л |
| TILE-001 | Клей Ceresit CM17 | Клей | 2800 | 50 | Для керамогранита | {"class":"C2","trowel":10} | 25кг |

#### Примеры каталогов товаров

В проекте настроена интеграция с Google Sheets, содержащей каталоги строительных материалов:

**Основная таблица:** `1OLnyhsHVUBR2TW-xISoL4h9fBSScSzi_BGJ69eVUjbE`

**Доступные категории товаров:**

- **Краски** - [Каталог красок](https://docs.google.com/spreadsheets/d/1OLnyhsHVUBR2TW-xISoL4h9fBSScSzi_BGJ69eVUjbE/edit?gid=1867972347#gid=1867972347)
  - Интерьерные и фасадные краски
  - Грунтовки и эмали
  - Лаки и пропитки

- **Клей** - [Каталог клеев](https://docs.google.com/spreadsheets/d/1OLnyhsHVUBR2TW-xISoL4h9fBSScSzi_BGJ69eVUjbE/edit?gid=6730360#gid=6730360)
  - Плиточный клей
  - Клей для обоев
  - Монтажные клеи

- **Цемент** - [Каталог цемента](https://docs.google.com/spreadsheets/d/1OLnyhsHVUBR2TW-xISoL4h9fBSScSzi_BGJ69eVUjbE/edit?gid=2051271344#gid=2051271344)
  - Портландцемент
  - Быстротвердеющий цемент
  - Специальные виды цемента

- **Плитка** - [Каталог плитки](https://docs.google.com/spreadsheets/d/1OLnyhsHVUBR2TW-xISoL4h9fBSScSzi_BGJ69eVUjbE/edit?gid=1526210070#gid=1526210070)
  - Керамическая плитка
  - Керамогранит
  - Мозаика

- **Грунтовка** - [Каталог грунтовок](https://docs.google.com/spreadsheets/d/1OLnyhsHVUBR2TW-xISoL4h9fBSScSzi_BGJ69eVUjbE/edit?gid=2076192524#gid=2076192524)
  - Универсальные грунтовки
  - Глубокого проникновения
  - Специализированные грунтовки

### 4. Запуск

```bash
python main.py
```

## Структура проекта

```
.
├── main.py                 # Точка входа
├── config.py              # Конфигурация
├── adapters/
│   └── telegram.py        # Telegram адаптер
├── agent/
│   ├── engine.py          # Логика агента
│   ├── prompt_loader.py   # Загрузка domain packs
│   ├── rag.py            # RAG (Sheets + KB)
│   └── tools.py          # Инструменты и калькуляторы
├── state/
│   └── store.py          # База данных (SQLite)
└── domains/
    └── building_materials/
        ├── domain.yaml    # Конфигурация домена
        ├── system.md      # Системный промпт
        ├── fewshot/       # Примеры диалогов
        └── kb/            # База знаний (PDF/MD)
```

## Переключение домена

Для создания нового домена (например, "auto_parts"):

1. Создайте структуру:
```bash
mkdir -p domains/auto_parts/{fewshot,kb}
```

2. Скопируйте шаблоны:
```bash
cp domains/building_materials/domain.yaml domains/auto_parts/
cp domains/building_materials/system.md domains/auto_parts/
```

3. Адаптируйте контент под новый домен

4. Переключите домен:
```bash
export DOMAIN_PACK=auto_parts
python main.py
```

## Добавление знаний в KB

1. Положите документы в `domains/<domain>/kb/`:
   - Технические карты (PDF)
   - Инструкции (MD)
   - FAQ (TXT)
   - Регламенты (PDF)

2. Запустите индексацию (будет добавлено позже)

## Калькуляторы

Доступные калькуляторы:

### calc_paint
Расчет краски по площади
```python
calc_paint(area_m2=12, coats=2, coverage=14)
# → {"liters": 1.7, "note": "по паспортной норме"}
```

### calc_adhesive
Расчет клея для плитки
```python
calc_adhesive(tile_size_mm=600, area_m2=20)
# → {"kg": 240, "bags_25kg": 10, "trowel_mm": 10}
```

## Разработка

### Добавление нового инструмента

1. Добавьте метод в `agent/tools.py`:
```python
def calc_grout(self, area_m2: float, joint_width_mm: int) -> Dict:
    # логика расчета затирки
    return {"kg": result}
```

2. Добавьте в `domain.yaml`:
```yaml
intents:
  calc_grout: [calc_grout]
```

### Тестирование

```bash
# Unit тесты
python -m pytest tests/

# Интеграционные тесты
python -m pytest tests/integration/
```

## Troubleshooting

**Бот не отвечает**
- Проверьте токен Telegram
- Проверьте логи: `tail -f bot.log`

**Ошибка Google Sheets**
- Убедитесь что credentials.json корректен
- Проверьте права доступа к таблице

**Нет ответов из KB**
- Добавьте документы в `domains/<domain>/kb/`
- Запустите индексацию векторной БД

## License

MIT