import re
import logging
from typing import Dict, Any, Optional
from openai import OpenAI
from config import Config
from .prompt_loader import load_domain_pack
from .tools import Tools
from .expert_evaluator import ExpertEvaluator

logger = logging.getLogger(__name__)

CAT_SYNONYMS = {
    "кирпич": ["кирпич", "кирпичи", "кирп", "облицовочный кирпич", "пустотелый кирпич", "полнотелый"],
    "гипсокартон": ["гкл", "гипсокартон", "gypsum board", "гклист"],
    "плитка": ["плитка", "керамогранит", "кафель", "плиточка", "керамическая плитка"],
    "краски": ["краска", "краски", "краску", "красок", "эмаль", "лак", "покраска"],
    "клей": ["клей", "клея", "клеи", "клеевой", "клеящий", "адгезив", "клеевая смесь"],
    "цемент": ["цемент", "цемента", "цементный", "цементная смесь", "портландцемент"],
    "грунтовка": ["грунтовка", "грунт", "грунтовки", "грунтующий", "праймер", "грунтовочный"],
    # дополни по мере надобности
}

REASKS = {
    "brick": {
        "slots_order": ["use_case", "brick_type"],
        "questions": {
            "use_case": "Для каких задач нужен кирпич: несущие стены, перегородки или фасад?",
            "brick_type": "Какой тип предпочтителен: полнотелый, пустотелый или облицовочный?"
        }
    }
}

def detect_category(text: str) -> Optional[str]:
    """Определение категории товара по тексту"""
    t = text.lower()
    for cat, keys in CAT_SYNONYMS.items():
        if any(k in t for k in keys):
            return cat
    return None

class Agent:
    def __init__(self, store, domain_name: str, sheets_client=None, kb_client=None, config=None):
        from agent.prompt_loader import load_domain_pack
        from agent.tools import Tools
        
        self.store = store
        self.domain_name = domain_name
        self.config = config or Config()
        self.pack = load_domain_pack(domain_name)
        
        # Сохраняем ссылки на клиентов
        self.sheets_client = sheets_client
        self.kb_client = kb_client
        
        # Инициализация экспертной системы
        self.expert_evaluator = ExpertEvaluator(self.config)
        
        # Инициализация tools только если переданы клиенты
        if sheets_client and kb_client:
            self.tools = Tools(sheets_client, kb_client, self.pack["meta"])
        else:
            self.tools = None
            
        self.client = OpenAI(api_key=self.config.OPENAI_API_KEY)
        
        # Active category tracking
        self.active_category = None
        
        # Domain configuration
        self.domain_config = self.pack.get('meta', {})
        self.domain_pack = self.pack
    
    def _should_greet(self, user: Dict, is_start: bool = False) -> bool:
        if is_start or not user:
            return True
        return not user.get("greeted", False)
    
    def greet(self, chat_id: int, user: Dict = None) -> str:
        name = user.get("name") if user else None
        msg = f"Здравствуйте, {name}! Чем могу помочь?" if name else "Здравствуйте! Чем могу помочь?"
        self.store.upsert_user(chat_id, greeted=1)
        return msg
    
    def _get_state(self, chat_id: int):
        sess = self.store.get_session(chat_id)
        return sess, sess["state"]

    def _save_state(self, chat_id: int, sess, state):
        self.store.save_session(chat_id, sess["memory"], sess["cart"], state)
    
    def _is_context_switch(self, current_category: str, new_text: str) -> bool:
        """Проверяет, является ли запрос переключением контекста"""
        new_category = detect_category(new_text)
        if not new_category:
            return False
        return new_category != current_category
    
    def _validate_products_availability(self, products: list) -> list:
        """Проверяет доступность товаров перед рекомендацией"""
        if not self.tools or not products:
            return products
        
        validated_products = []
        for product in products:
            sku = product.get("SKU") or product.get("sku")
            if sku:
                stock_info = self.tools.check_stock(sku)
                if stock_info.get("available", False):
                    product["stock_quantity"] = stock_info.get("quantity", 0)
                    validated_products.append(product)
        
        return validated_products
    
    def _maintain_context_focus(self, category: str, text: str) -> str:
        """Поддерживает фокус на текущей категории"""
        tl = text.lower()
        
        # Обработка общих запросов о товарах
        if any(phrase in tl for phrase in ["какие есть товары", "что у вас есть", "что можете предложить", 
                                          "какие товары", "что есть в наличии", "покажите товары",
                                          "какой ассортимент", "что продаете"]):
            return self._handle_general_catalog_request()
        
        # Если пользователь хочет другие товары или сменить тему
        if any(phrase in tl for phrase in ["другие товары", "другой товар", "что еще", "еще что", "покажи другое"]):
            return "Конечно! Какие еще строительные материалы вас интересуют? Могу помочь с плиткой, краской, клеем, гипсокартоном и другими материалами."
        
        # Если пользователь согласился или подтвердил
        if any(phrase in tl for phrase in ["да", "хорошо", "понятно", "ок", "давай"]):
            context_responses = {
                "кирпич": "Отлично! Уточните тип кирпича (полнотелый/пустотелый/облицовочный) или назначение (стены/перегородки/фасад)?",
                "плитка": "Хорошо! Какой размер плитки и тип покрытия вас интересует?",
                "краски": "Прекрасно! Уточните площадь покраски или тип поверхности?",
                "клей": "Отлично! Для какого материала и какой площади нужен клей?"
            }
            return context_responses.get(category, f"Хорошо! Что именно по категории «{category}» вас интересует?")
        
        # Если пользователь сказал "нет" или отказался
        if any(phrase in tl for phrase in ["нет", "не нужно", "не надо"]):
            return "Понял. Чем еще могу помочь? Какие строительные материалы вас интересуют?"
        
        # Общие ответы для поддержания контекста
        context_responses = {
            "кирпич": "Продолжаем с кирпичом. Уточните тип (полнотелый/пустотелый/облицовочный) или назначение (стены/перегородки/фасад)?",
            "плитка": "Остаемся в теме плитки. Какой размер и тип покрытия вас интересует?",
            "краски": "Продолжаем обсуждение красок. Уточните площадь покраски или тип поверхности?",
            "клей": "Говорим о клее. Для какого материала и какой площади нужен клей?"
        }
        
        return context_responses.get(category, f"Продолжаем обсуждение категории «{category}». Что уточним?")
    
    def _detect_intent(self, text: str) -> str:
        """Определяет интент пользователя"""
        tl = text.lower()
        
        # Проверяем, есть ли в тексте упоминание категории
        detected_category = detect_category(text)
        
        # Общие запросы о товарах
        if any(phrase in tl for phrase in ["какие есть товары", "что у вас есть", "что можете предложить",
                                          "какие товары", "что есть в наличии", "покажите товары",
                                          "какой ассортимент", "что продаете"]):
            return "general_catalog"
        
        # Расчеты краски
        if any(phrase in tl for phrase in ["расчет краски", "сколько краски", "расход краски", "покрасить"]):
            return "calc_paint"
        
        # Расчеты клея
        if any(phrase in tl for phrase in ["расчет клея", "сколько клея", "расход клея", "клеить плитку"]):
            return "calc_adhesive"
        
        # Если есть категория и запрос о наличии/товарах - это каталог
        if detected_category and any(phrase in tl for phrase in ["какие есть", "есть в наличии", "что есть", "интересует"]):
            return "ask_catalog"
        
        # Поиск товаров
        if any(phrase in tl for phrase in ["найти", "показать", "есть ли", "цена", "стоимость"]):
            return "ask_catalog"
        
        # Экспертные вопросы (только если нет категории)
        if not detected_category and any(phrase in tl for phrase in ["как", "почему", "что лучше", "какой выбрать", "рекомендуете"]):
            return "expert_qna"
        
        return "ask_catalog"  # По умолчанию
    
    def _handle_catalog(self, text: str) -> str:
        """Handle catalog inquiry"""
        if not self.tools:
            return "Каталог временно недоступен. Уточните категорию вручную?"
        
        # Проверяем, есть ли конкретная категория в запросе
        detected_category = detect_category(text)
        
        if detected_category:
            # Ищем товары конкретной категории
            results = self.tools.sheets_search({"query": {"category": detected_category}})
            
            if not results:
                return f"К сожалению, товары категории '{detected_category}' временно отсутствуют в каталоге."
            
            # Формируем ответ с товарами конкретной категории
            products_info = []
            for product in results[:10]:  # Ограничиваем до 10 товаров
                name = product.get("Name", "")
                price = product.get("Price", "")
                stock = product.get("Stock", 0)
                available = product.get("Available", True)
                
                product_line = f"• {name}"
                if price:
                    # Получаем валюту из данных продукта или используем тенге по умолчанию
                    currency = product.get("Currency", "тенге")
                    if currency == "ТТ":
                        currency = "тенге"
                    product_line += f" - {price} {currency}"
                if not available or stock == 0:
                    product_line += f" (нет в наличии)"
                elif isinstance(stock, int) and stock > 0:
                    product_line += f" (в наличии: {stock} шт.)"
                
                products_info.append(product_line)
            
            if products_info:
                return f"Товары категории '{detected_category}':\n\n" + "\n".join(products_info)
            else:
                return f"К сожалению, товары категории '{detected_category}' временно отсутствуют."
        else:
            # Общий каталог - показываем доступные категории
            results = self.tools.sheets_search({"query": {"category": "*"}})
            
            if not results:
                return "Каталог временно недоступен. Уточните категорию вручную?"
            
            categories = sorted(list(set(r.get("Category", "") for r in results if r.get("Category"))))[:8]
            
            return f"В наличии: {', '.join(categories)}. Что именно интересует?"
    
    def _handle_calc_paint(self, text: str) -> str:
        """Handle paint calculation"""
        # Extract area from text
        match = re.search(r'(\d+(?:\.\d+)?)\s*(?:м²|м2|квадрат)', text)
        area = float(match.group(1)) if match else 12.0
        
        if not self.tools:
            # Простой расчет без tools
            liters = area * 0.15 * 2  # примерно 0.15л/м² в 2 слоя
            return f"Расход краски на {area} м²: примерно {liters:.1f} литров в 2 слоя"
        
        result = self.tools.calc_paint(area, coats=2)
        note = result.pop("note", "")
        
        parts = [f"{k}: {v}" for k, v in result.items()]
        return f"Расход краски на {area} м²: {', '.join(parts)}. {note}. Проверить наличие?"
    
    def _handle_calc_adhesive(self, text: str) -> str:
        """Handle adhesive calculation"""
        # Extract tile size and area
        tile_match = re.search(r'(\d+)\s*[x×]\s*(\d+)', text)
        area_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:м²|м2)', text)
        
        tile_size = int(tile_match.group(1)) if tile_match else 600
        area = float(area_match.group(1)) if area_match else 10.0
        
        if not self.tools:
            # Простой расчет без tools
            kg = area * 3.5  # примерно 3.5 кг/м²
            bags = int(kg / 25) + (1 if kg % 25 > 0 else 0)
            return f"Для плитки {tile_size}×{tile_size}мм на {area} м²: примерно {kg:.1f} кг ({bags} мешков по 25 кг)"
        
        result = self.tools.calc_adhesive(tile_size, area)
        
        return f"Для плитки {tile_size}×{tile_size}мм на {area} м²: {result['kg']} кг ({result['bags_25kg']} мешков по 25 кг). {result['note']}"
    
    def _handle_expert_qna(self, text: str) -> str:
        """Обрабатывает экспертные вопросы через базу знаний"""
        if not self.kb_client:
            return "Извините, база знаний временно недоступна."
        
        results = self.kb_client.search(text, k=3)
        if not results:
            return "К сожалению, не нашел информации по вашему вопросу. Можете уточнить запрос?"
        
        context = "\n".join([r["chunk"] for r in results])
        return self._llm_response(text, context)
    
    def _handle_general_catalog_request(self) -> str:
        """Обрабатывает общие запросы о товарах в каталоге"""
        categories = [
            "🎨 **Краски** - интерьерные, фасадные, грунтовки, эмали",
            "🔧 **Клей** - плиточный, для обоев, монтажные клеи", 
            "🏗️ **Цемент** - портландцемент, быстротвердеющий",
            "🏠 **Плитка** - керамическая, керамогранит, мозаика",
            "⚡ **Грунтовка** - универсальные, глубокого проникновения"
        ]
        
        response = "У нас в наличии следующие категории стройматериалов:\n\n"
        response += "\n".join(categories)
        response += "\n\n💡 Выберите интересующую категорию, и я покажу конкретные товары с ценами и характеристиками!"
        
        return response

    def _llm_response(self, query: str, context: str = "") -> str:
        """Generate response using LLM"""
        system_prompt = self.pack["system"]
        
        messages = [
            {"role": "system", "content": system_prompt}
        ]
        
        if context:
            messages.append({
                "role": "system",
                "content": f"Контекст из базы знаний:\n{context}"
            })
        
        messages.append({"role": "user", "content": query})
        
        try:
            response = self.client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=messages,
                max_tokens=500,
                temperature=0.7
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"Извините, произошла ошибка: {str(e)}"
    
    def reply(self, chat_id: int, text: str, is_start: bool = False) -> str:
        """Main reply handler with improved context management and expert evaluation"""
        user = self.store.get_user(chat_id)
        sess, state = self._get_state(chat_id)
        self.store.touch(chat_id)

        # Приветствие только когда надо
        if self._should_greet(user, is_start):
            return self.greet(chat_id, user)

        # НОВАЯ ЛОГИКА: Экспертная оценка запроса
        try:
            expert_evaluation = self.expert_evaluator.evaluate_query_complexity(text)
            
            # Если требуется экспертная оценка
            if expert_evaluation['needs_expert']:
                # Уведомляем пользователя о переходе в экспертный режим
                transition_msg = self.expert_evaluator.get_transition_message(expert_evaluation)
                
                # Получаем контекст из каталога если возможно
                context = ""
                if self.tools:
                    try:
                        # Пытаемся найти релевантные товары для контекста
                        detected_category = detect_category(text)
                        if detected_category:
                            catalog_data = self.tools.sheets_search({"query": {"category": detected_category}})
                            if catalog_data:
                                context = f"Доступные товары категории '{detected_category}':\n"
                                for item in catalog_data[:5]:  # Ограничиваем контекст
                                    context += f"- {item.get('Name', '')}: {item.get('Price', '')} {item.get('Currency', 'тенге')}\n"
                    except Exception as e:
                        logger.warning(f"Ошибка получения контекста каталога: {e}")
                
                # Генерируем экспертный ответ
                expert_response = self.expert_evaluator.generate_expert_response(text, context)
                
                # Сохраняем состояние
                sess["memory"]["last_query"] = text
                state["active_intent"] = "expert_consultation"
                state["expert_evaluation"] = expert_evaluation
                self._save_state(chat_id, sess, state)
                
                # Возвращаем комбинированный ответ
                return f"{transition_msg}\n\n{expert_response}"
            
            # Если экспертная оценка не требуется, но нужно заблокировать каталог
            elif self.expert_evaluator.should_block_catalog(expert_evaluation):
                # Блокируем автоматическую выдачу каталога, но даем базовый ответ
                sess["memory"]["last_query"] = text
                state["active_intent"] = "blocked_catalog"
                state["expert_evaluation"] = expert_evaluation
                self._save_state(chat_id, sess, state)
                
                return ("Ваш вопрос требует дополнительного анализа. "
                       "Могу предложить обратиться к нашему специалисту для получения точной консультации, "
                       "или попробуйте переформулировать запрос более конкретно.")
                
        except Exception as e:
            logger.error(f"Ошибка экспертной оценки: {e}")
            # Продолжаем с обычной логикой при ошибке

        # СУЩЕСТВУЮЩАЯ ЛОГИКА (без изменений)
        # Проверяем запросы на сброс контекста и переключение категории
        reset_patterns = [
            r'другие?\s+товары?',
            r'что\s+еще\s+есть',
            r'не\s+то',
            r'не\s+подходит',
            r'покажи\s+все',
            r'сменить?\s+тему',
            r'другая\s+категория',
            r'что\s+еще\s+можете\s+предложить'
        ]
        
        reset_match = any(re.search(pattern, text.lower()) for pattern in reset_patterns)
        if reset_match:
            # Сбрасываем состояние
            state = {"active_category": None, "active_intent": None, "slots": {}}
            self._save_state(chat_id, sess, state)
            
            # Определяем активную категорию из текста пользователя
            detected_category = None
            if hasattr(self, 'domain_config') and 'categories' in self.domain_config:
                for cat_key, cat_data in self.domain_config['categories'].items():
                    if isinstance(cat_data, dict) and 'name' in cat_data:
                        cat_name = cat_data['name'].lower()
                        if cat_name in text.lower():
                            detected_category = cat_key
                            break
            
            if detected_category and detected_category != current_category:
                self.active_category = detected_category
                state["active_category"] = detected_category
                # Сбрасываем контекст при смене категории
            
            # Формируем список доступных категорий из domain.yaml
            categories_list = []
            if hasattr(self, 'domain_pack') and 'product_categories' in self.domain_pack.get('meta', {}):
                for cat_key, cat_data in self.domain_pack['meta']['product_categories'].items():
                    if isinstance(cat_data, dict) and 'name' in cat_data:
                        categories_list.append(cat_data['name'])
            
            if categories_list:
                categories_text = ', '.join(categories_list)
                return f"Конечно! У нас есть следующие категории строительных материалов: {categories_text}. Что вас интересует?"
            else:
                return "Конечно! Давайте выберем другую категорию. Что вас интересует из строительных материалов?"

        # Сначала проверяем глобальные интенты (приоритет над категориями)
        intent = self._detect_intent(text)
        
        # Обработка глобальных интентов
        if intent == "general_catalog":
            response = self._handle_general_catalog_request()
            sess["memory"]["last_query"] = text
            state["active_intent"] = intent
            self._save_state(chat_id, sess, state)
            return response
        elif intent == "calc_paint":
            response = self._handle_calc_paint(text)
            sess["memory"]["last_query"] = text
            state["active_intent"] = intent
            self._save_state(chat_id, sess, state)
            return response
        elif intent == "calc_adhesive":
            response = self._handle_calc_adhesive(text)
            sess["memory"]["last_query"] = text
            state["active_intent"] = intent
            self._save_state(chat_id, sess, state)
            return response
        elif intent == "ask_catalog":
            response = self._handle_catalog(text)
            sess["memory"]["last_query"] = text
            state["active_intent"] = intent
            self._save_state(chat_id, sess, state)
            return response
        elif intent == "expert_qna":
            response = self._handle_expert_qna(text)
            sess["memory"]["last_query"] = text
            state["active_intent"] = intent
            self._save_state(chat_id, sess, state)
            return response

        # Получаем текущую категорию из состояния
        current_category = state.get("active_category")
        
        # Проверяем на переключение контекста
        if current_category and self._is_context_switch(current_category, text):
            # Явное переключение контекста - пользователь хочет сменить тему
            explicit_cat = detect_category(text)
            state["active_category"] = explicit_cat
            state["active_intent"] = "material_pick"
            state["slots"] = {}  # reset slots
            self._save_state(chat_id, sess, state)
            return f"Переключаемся на {explicit_cat}. Что именно вас интересует?"

        # 1) Фиксируем/обновляем категорию только при явном упоминании
        explicit_cat = detect_category(text)
        if explicit_cat and not current_category:
            state["active_category"] = explicit_cat
            state["active_intent"] = "material_pick"
            state["slots"] = {}  # reset slots
            self._save_state(chat_id, sess, state)

        # 2) Если категория уже есть — поддерживаем контекст
        cat = state.get("active_category")
        if not cat and not explicit_cat:
            # Общая развилка, попросим назвать категорию
            return "Подскажите, что именно нужно: кирпич, плитка, краска, клей или цемент?"

        # 3) Slot-filling для кирпича с улучшенной логикой
        if cat == "кирпич":
            state["active_intent"] = "material_pick"
            slots = state.get("slots", {})
            
            # Сохраняем предыдущее состояние слотов для сравнения
            previous_slots = slots.copy()
            
            # Извлечение слотов по ключевым словам
            tl = text.lower()
            slot_extracted = False
            
            # Проверяем назначение
            if "стен" in tl or "перегород" in tl or "фасад" in tl:
                if "перегород" in tl or "стен" in tl:
                    slots["use_case"] = "стены/перегородки"
                else:
                    slots["use_case"] = "фасад"
                slot_extracted = True
            
            # Проверяем тип кирпича
            if any(w in tl for w in ["полнотел", "пустотел", "облицов"]):
                if "полнотел" in tl: 
                    slots["brick_type"] = "полнотелый"
                    slot_extracted = True
                elif "пустотел" in tl: 
                    slots["brick_type"] = "пустотелый"
                    slot_extracted = True
                elif "облицов" in tl: 
                    slots["brick_type"] = "облицовочный"
                    slot_extracted = True

            # Если извлекли новую информацию, подтверждаем это
            if slot_extracted and slots != previous_slots:
                state["slots"] = slots
                self._save_state(chat_id, sess, state)
                
                # Подтверждаем понимание и проверяем, нужно ли еще что-то
                confirmations = []
                if "use_case" in slots and "use_case" not in previous_slots:
                    confirmations.append(f"назначение: {slots['use_case']}")
                if "brick_type" in slots and "brick_type" not in previous_slots:
                    confirmations.append(f"тип: {slots['brick_type']}")
                
                confirmation_text = "Понял, " + ", ".join(confirmations) + ". "
                
                # Проверяем, нужны ли еще данные
                order = REASKS["brick"]["slots_order"]
                for sname in order:
                    if sname not in slots:
                        q = REASKS["brick"]["questions"][sname]
                        return confirmation_text + q
                
                # Если все слоты заполнены, переходим к поиску
                # (код поиска остается без изменений)
            
            # Проверяем на общие фразы только если НЕ извлекли слот
            if not slot_extracted:
                general_phrases = ["да", "нет", "хорошо", "понятно", "спасибо", "ок", "давай", "другие товары"]
                if any(phrase in tl for phrase in general_phrases):
                    return self._maintain_context_focus(cat, text)

            # Спросить недостающий слот (не больше одного за раз)
            order = REASKS["brick"]["slots_order"]
            for sname in order:
                if sname not in slots:
                    q = REASKS["brick"]["questions"][sname]
                    state["slots"] = slots
                    self._save_state(chat_id, sess, state)
                    return q

            # Когда слоты готовы — ищем ТОЛЬКО кирпич с проверкой наличия
            state["slots"] = slots
            self._save_state(chat_id, sess, state)
            
            if self.tools:
                data = self.tools.sheets_search({"query":{"category":"кирпич","attr":{"type":slots.get("brick_type")}}})
                
                # Проверяем доступность товаров
                validated_data = self._validate_products_availability(data)
                
                if not validated_data:
                    return ("К сожалению, подходящий кирпич временно отсутствует на складе. "
                            "Могу предложить альтернативные варианты или уведомить о поступлении?")
                
                # Показываем только доступные товары
                names = []
                for d in validated_data[:3]:
                    stock_info = f" (в наличии: {d.get('stock_quantity', 'уточняется')} шт)" if d.get('stock_quantity') else ""
                    names.append(f"{d.get('Name')} — {d.get('Price')} тг/шт{stock_info}")
                
                return "Подойдут такие позиции:\n• " + "\n• ".join(names) + "\nОформить заказ или нужна дополнительная информация?"
            else:
                return f"Для задачи '{slots.get('use_case', 'общие работы')}' рекомендую {slots.get('brick_type', 'универсальный')} кирпич. Проверить наличие?"

        # 4) Обработка красок
        if cat == "краски":
            if self.tools:
                data = self.tools.sheets_search({"query":{"category":"краски"}})
                
                # Проверяем доступность товаров
                validated_data = self._validate_products_availability(data)
                
                if not validated_data:
                    return ("К сожалению, краски временно отсутствуют на складе. "
                            "Могу предложить альтернативные варианты или уведомить о поступлении?")
                
                # Показываем только доступные товары
                names = []
                for d in validated_data:
                    stock_info = f" (в наличии: {d.get('stock_quantity', 'уточняется')} л)" if d.get('stock_quantity') else ""
                    price_info = f" — {d.get('Price')} тг/л" if d.get('Price') else ""
                    names.append(f"{d.get('Name')}{price_info}{stock_info}")
                
                return "Краски в наличии:\n• " + "\n• ".join(names) + "\n\nОформить заказ или нужна дополнительная информация?"
            else:
                return "Проверяю наличие красок в каталоге..."

        # 5) Обработка других категорий с сохранением контекста
        # Если дошли до этого места, значит нет глобальных интентов
        # Fallback to LLM для неопознанных запросов
        response = self._llm_response(text)

        # Сохраняем сессию
        sess["memory"]["last_query"] = text
        state["active_intent"] = "unknown"
        self._save_state(chat_id, sess, state)
        
        return response