"""
Модуль экспертной оценки запросов пользователей.
Определяет, когда требуется экспертное мнение вместо автоматической выдачи каталога.
"""

import re
import json
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
from openai import OpenAI
from config import Config

logger = logging.getLogger(__name__)


class ExpertEvaluator:
    """Система экспертной оценки запросов пользователей"""
    
    def __init__(self, config: Config = None):
        """Инициализация экспертной системы"""
        self.config = config or Config()
        self.client = OpenAI(api_key=self.config.OPENAI_API_KEY)
        self.expert_history = []
        
        # Улучшенные правила для определения сложности
        self.complexity_patterns = {
            'high': [
                # Технические расчеты и проектирование
                r'рассчита[йт]|расчет|расход|пропорц|соотношен',
                r'несущ[ая|ие]|нагрузк|прочност|армирован',
                r'фундамент|плит[аы]|перекрыт|стен[аы]|конструкц',
                
                # Специфические условия
                r'температур|мороз|жар[ак]|влажност|сыр[ость]',
                r'грунт|почв[аы]|глин[аы]|песок|скал[аы]',
                r'сейсмик|землетрясен|подвижк',
                
                # Проблемы и дефекты
                r'трещин|разруш|деформац|проблем|дефект',
                r'ремонт|восстановлен|укреплен|усилен',
                
                # Совместимость и смешивание
                r'смешива[ть]|совмест|комбинир|сочета[ть]',
                r'можно ли|нельзя ли|допустим|разреш',
                
                # Сравнительные вопросы
                r'лучше|хуже|сравн|разниц|отлич|выбра[ть]',
                r'какой.*лучше|что.*лучше|который.*лучше',
                
                # Временные факторы
                r'срок|время|быстр|медленн|схватыван|твердени',
                r'старый|новый|просроч|годност'
            ],
            'medium': [
                # Характеристики и свойства
                r'характеристик|свойств|качеств|параметр',
                r'марк[аи]|класс|тип|вид|категор',
                r'применен|использован|подход|назначен',
                
                # Базовые технические вопросы
                r'как.*использова[ть]|как.*применя[ть]',
                r'для чего|зачем|почему|когда',
                r'состав|компонент|добавк|примес',
                
                # Количество и объемы
                r'сколько.*нужно|количеств|объем|масс[аы]',
                r'упаковк|мешок|тонн|килограмм|литр'
            ],
            'low': [
                # Простые каталожные запросы
                r'^[а-яё\s]*м\d+[а-яё\s]*$',  # "цемент м500"
                r'цена|стоимост|купить|заказа[ть]',
                r'наличи|есть ли|имеется|в продаж',
                r'каталог|список|ассортимент|товар',
                
                # Простые вопросы
                r'^что такое|^где купить|^сколько стоит',
                r'адрес|телефон|контакт|доставк'
            ]
        }
        
        # Критерии для определения сложности запроса
        self.complexity_indicators = {
            'high': [
                # Сравнительные вопросы
                r'что\s+лучше',
                r'какой\s+выбрать',
                r'сравнить',
                r'отличие',
                r'разница',
                r'преимущества',
                r'недостатки',
                
                # Технические консультации
                r'как\s+правильно',
                r'технология',
                r'способ\s+применения',
                r'рекомендации',
                r'совет',
                r'подскажите\s+как',
                
                # Проблемы и решения
                r'проблема',
                r'не\s+получается',
                r'ошибка',
                r'что\s+делать\s+если',
                r'как\s+исправить',
                
                # Специфические условия
                r'для\s+влажных\s+помещений',
                r'морозостойк',
                r'температурный\s+режим',
                r'совместимость',
                r'можно\s+ли\s+использовать',
            ],
            'medium': [
                # Вопросы о характеристиках
                r'характеристики',
                r'свойства',
                r'параметры',
                r'состав',
                r'расход',
                
                # Применение
                r'для\s+чего\s+подходит',
                r'где\s+использовать',
                r'область\s+применения',
            ],
            'low': [
                # Простые запросы каталога
                r'есть\s+ли',
                r'какие\s+есть',
                r'показать',
                r'цена',
                r'стоимость',
                r'в\s+наличии',
                r'каталог',
                r'товары',
            ]
        }
        
        # Паттерны, которые всегда требуют экспертной оценки
        self.expert_required_patterns = [
            r'что\s+лучше.*или',
            r'какой.*выбрать.*для',
            r'рекомендуете.*для.*условий',
            r'проблема.*с.*материалом',
            r'совместим.*ли.*с',
            r'можно.*ли.*смешивать',
            r'температура.*применения',
            r'влажность.*помещения',
        ]
        
        # История экспертных оценок для обучения
        self.expert_history = []
        
    def evaluate_query_complexity(self, query: str) -> Dict[str, Any]:
        """
        Оценивает сложность запроса и необходимость экспертного вмешательства
        
        Args:
            query: Текст запроса пользователя
            
        Returns:
            Dict с результатами оценки:
            - needs_expert: bool - требуется ли экспертная оценка
            - complexity_level: str - уровень сложности (low/medium/high)
            - confidence: float - уверенность в оценке (0-1)
            - reasoning: str - обоснование решения
            - suggested_action: str - рекомендуемое действие
        """
        
        query_lower = query.lower().strip()
        
        # Проверяем паттерны, которые всегда требуют эксперта
        for pattern in self.expert_required_patterns:
            if re.search(pattern, query_lower):
                return {
                    'needs_expert': True,
                    'complexity_level': 'high',
                    'complexity_score': 0.95,
                    'confidence': 0.95,
                    'reasons': f'Обнаружен паттерн высокой сложности: {pattern}',
                    'reasoning': f'Обнаружен паттерн высокой сложности: {pattern}',
                    'suggested_action': 'expert_consultation',
                    'matched_pattern': pattern
                }
        
        # Используем улучшенные паттерны сложности
        complexity_scores = {'high': 0, 'medium': 0, 'low': 0}
        matched_patterns = []
        
        # Анализируем с улучшенными весами
        for level, patterns in self.complexity_patterns.items():
            level_score = 0
            for pattern in patterns:
                matches = len(re.findall(pattern, query_lower))
                if matches > 0:
                    # Улучшенные веса для разных типов паттернов
                    weight = self._get_pattern_weight(pattern, level)
                    level_score += matches * weight
                    matched_patterns.append((level, pattern, matches, weight))
            complexity_scores[level] = level_score
        
        # Дополнительные проверки с помощью OpenAI
        ai_evaluation = self._ai_complexity_check(query)
        
        # Комбинируем результаты с улучшенной логикой
        final_complexity = self._combine_evaluations_improved(
            complexity_scores, 
            ai_evaluation,
            query_lower
        )
        
        # Определяем необходимость эксперта с более точными критериями
        needs_expert = self._determine_expert_need(final_complexity, complexity_scores, query_lower)
        
        return {
            'needs_expert': needs_expert,
            'complexity_level': final_complexity['level'],
            'complexity_score': final_complexity['confidence'],
            'confidence': final_complexity['confidence'],
            'reasons': self._generate_reasoning_improved(matched_patterns, ai_evaluation, final_complexity),
            'reasoning': self._generate_reasoning_improved(matched_patterns, ai_evaluation, final_complexity),
            'suggested_action': 'expert_consultation' if needs_expert else 'catalog_search',
            'matched_patterns': matched_patterns,
            'ai_evaluation': ai_evaluation
        }
    
    def _get_pattern_weight(self, pattern: str, level: str) -> float:
        """Возвращает вес для конкретного паттерна"""
        
        # Высокие веса для критически важных паттернов
        high_priority_patterns = [
            r'лучше|хуже|сравн|разниц|отлич|выбра[ть]',
            r'можно ли|нельзя ли|допустим|разреш',
            r'проблем|дефект|трещин|разруш',
            r'смешива[ть]|совмест|комбинир'
        ]
        
        # Средние веса для технических паттернов
        medium_priority_patterns = [
            r'характеристик|свойств|качеств',
            r'применен|использован|подход',
            r'расчет|расход|пропорц'
        ]
        
        for hp_pattern in high_priority_patterns:
            if re.search(hp_pattern, pattern):
                return 2.0 if level == 'high' else 1.5
        
        for mp_pattern in medium_priority_patterns:
            if re.search(mp_pattern, pattern):
                return 1.5 if level == 'medium' else 1.0
        
        # Базовые веса
        weights = {'high': 1.8, 'medium': 1.2, 'low': 0.8}
        return weights.get(level, 1.0)
    
    def _combine_evaluations_improved(self, rule_scores: Dict, ai_evaluation: Dict, query: str) -> Dict[str, Any]:
        """Улучшенное комбинирование результатов правил и AI оценки"""
        
        # Определяем доминирующий уровень из правил
        max_rule_score = max(rule_scores.values())
        rule_level = 'low'
        
        if max_rule_score > 0:
            rule_level = max(rule_scores.keys(), key=lambda k: rule_scores[k])
        
        # Нормализуем уверенность на основе силы сигналов
        rule_confidence = min(0.9, 0.4 + (max_rule_score * 0.1))
        
        # AI оценка
        ai_level = ai_evaluation.get('complexity_level', 'medium')
        ai_confidence = ai_evaluation.get('confidence', 0.5)
        
        # Специальные правила для повышения точности
        final_level, final_confidence = self._apply_special_rules(
            rule_level, rule_confidence, rule_scores,
            ai_level, ai_confidence, query
        )
        
        return {
            'level': final_level,
            'confidence': final_confidence,
            'rule_scores': rule_scores,
            'max_rule_score': max_rule_score
        }
    
    def _apply_special_rules(self, rule_level: str, rule_confidence: float, rule_scores: Dict,
                           ai_level: str, ai_confidence: float, query: str) -> Tuple[str, float]:
        """Применяет специальные правила для повышения точности"""
        
        # Правило 1: Если есть сильные сигналы высокой сложности
        if rule_scores['high'] >= 3.0 or (rule_scores['high'] >= 2.0 and 'лучше' in query):
            return 'high', min(0.95, rule_confidence + 0.2)
        
        # Правило 2: Простые каталожные запросы
        simple_patterns = [r'^[а-яё\s]*м\d+[а-яё\s]*$', r'^цена', r'^есть ли', r'^каталог']
        for pattern in simple_patterns:
            if re.search(pattern, query):
                return 'low', max(0.8, rule_confidence)
        
        # Правило 3: Согласованность AI и правил
        level_weights = {'low': 1, 'medium': 2, 'high': 3}
        
        if abs(level_weights[rule_level] - level_weights[ai_level]) <= 1:
            # Согласованные оценки - повышаем уверенность
            combined_level = rule_level if rule_confidence > ai_confidence else ai_level
            combined_confidence = min(0.95, (rule_confidence + ai_confidence) / 2 + 0.15)
        else:
            # Расхождение - берем более консервативную оценку
            if rule_confidence > ai_confidence:
                combined_level = rule_level
                combined_confidence = rule_confidence * 0.8
            else:
                combined_level = ai_level
                combined_confidence = ai_confidence * 0.8
        
        return combined_level, combined_confidence
    
    def _determine_expert_need(self, complexity_info: Dict, rule_scores: Dict, query: str) -> bool:
        """Определяет необходимость экспертной консультации с улучшенной логикой"""
        
        level = complexity_info['level']
        confidence = complexity_info['confidence']
        
        # Всегда требуют эксперта
        if level == 'high' and confidence > 0.7:
            return True
        
        # Средняя сложность с высокой уверенностью
        if level == 'medium' and confidence > 0.8:
            return True
        
        # Специальные случаи для повышения точности
        expert_keywords = ['лучше', 'выбрать', 'сравнить', 'проблема', 'совместим', 'можно ли']
        keyword_count = sum(1 for keyword in expert_keywords if keyword in query)
        
        if keyword_count >= 2:
            return True
        
        # Высокие баллы по правилам
        if rule_scores['high'] >= 2.5:
            return True
        
        return False
    
    def _generate_reasoning_improved(self, matched_patterns: List, ai_evaluation: Dict, complexity_info: Dict) -> str:
        """Генерирует улучшенное обоснование для принятого решения"""
        
        reasoning_parts = []
        
        if matched_patterns:
            high_patterns = [p for p in matched_patterns if p[0] == 'high' and p[3] >= 1.5]
            if high_patterns:
                reasoning_parts.append(f"Высокая сложность: {len(high_patterns)} критических паттернов")
            
            medium_patterns = [p for p in matched_patterns if p[0] == 'medium']
            if medium_patterns:
                reasoning_parts.append(f"Средняя сложность: {len(medium_patterns)} технических паттернов")
        
        if ai_evaluation.get('reasoning'):
            reasoning_parts.append(f"AI: {ai_evaluation['reasoning']}")
        
        if complexity_info.get('max_rule_score', 0) > 2.0:
            reasoning_parts.append(f"Высокий балл правил: {complexity_info['max_rule_score']:.1f}")
        
        return '; '.join(reasoning_parts) if reasoning_parts else "Базовая оценка сложности"
    
    def _ai_complexity_check(self, query: str) -> Dict[str, Any]:
        """Использует OpenAI для дополнительной оценки сложности запроса"""
        
        try:
            prompt = f"""
            Оцени сложность запроса пользователя о строительных материалах.
            
            Запрос: "{query}"
            
            Критерии оценки:
            - LOW: простые вопросы о наличии, цене, каталоге товаров
            - MEDIUM: вопросы о характеристиках, применении, расходе материалов
            - HIGH: сравнительные вопросы, технические консультации, решение проблем, специфические условия применения
            
            Ответь в формате JSON:
            {{
                "complexity_level": "low|medium|high",
                "confidence": 0.0-1.0,
                "reasoning": "краткое обоснование",
                "requires_expert": true/false
            }}
            """
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=200
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
            
        except Exception as e:
            logger.warning(f"Ошибка AI оценки: {e}")
            return {
                'complexity_level': 'medium',
                'confidence': 0.5,
                'reasoning': 'Ошибка AI оценки, используется средний уровень',
                'requires_expert': False
            }
    
    def generate_expert_response(self, query: str, context: str = "") -> str:
        """
        Генерирует экспертный ответ с использованием OpenAI
        
        Args:
            query: Запрос пользователя
            context: Дополнительный контекст (данные каталога, история и т.д.)
            
        Returns:
            Экспертный ответ
        """
        
        try:
            system_prompt = """
            Ты - эксперт по строительным материалам с 15-летним опытом.
            Твоя задача - давать профессиональные, точные и практичные советы.
            
            Принципы ответов:
            1. Всегда учитывай специфику применения и условия эксплуатации
            2. Предоставляй сравнительный анализ когда это уместно
            3. Указывай на потенциальные проблемы и способы их решения
            4. Рекомендуй конкретные материалы из каталога когда возможно
            5. Используй профессиональную терминологию, но объясняй сложные моменты
            
            Формат ответа:
            - Краткий анализ ситуации
            - Рекомендации с обоснованием
            - Конкретные материалы (если есть в каталоге)
            - Дополнительные советы по применению
            """
            
            user_prompt = f"""
            Вопрос клиента: {query}
            
            Доступная информация о товарах:
            {context}
            
            Дай экспертный ответ с учетом всех нюансов.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,
                max_tokens=800
            )
            
            expert_answer = response.choices[0].message.content
            
            # Сохраняем в историю для обучения
            self._save_expert_interaction(query, expert_answer, context)
            
            return expert_answer
            
        except Exception as e:
            logger.error(f"Ошибка генерации экспертного ответа: {e}")
            return ("Извините, сейчас не могу предоставить экспертную консультацию. "
                   "Попробуйте переформулировать вопрос или обратитесь к нашему специалисту.")
    
    def _save_expert_interaction(self, query: str, response: str, context: str):
        """Сохраняет экспертное взаимодействие для обучения системы"""
        
        interaction = {
            'timestamp': datetime.now().isoformat(),
            'query': query,
            'response': response,
            'context': context,
            'query_length': len(query),
            'response_length': len(response)
        }
        
        self.expert_history.append(interaction)
        
        # Ограничиваем размер истории
        if len(self.expert_history) > 1000:
            self.expert_history = self.expert_history[-800:]
    
    def get_transition_message(self, complexity_info: Dict) -> str:
        """
        Генерирует сообщение о переходе в экспертный режим
        
        Args:
            complexity_info: Информация о сложности запроса
            
        Returns:
            Сообщение для пользователя
        """
        
        if complexity_info['complexity_level'] == 'high':
            return ("🔬 Ваш вопрос требует экспертной оценки. "
                   "Сейчас я проанализирую все нюансы и дам профессиональную рекомендацию...")
        elif complexity_info['complexity_level'] == 'medium':
            return ("💡 Для точного ответа на ваш вопрос требуется дополнительный анализ. "
                   "Подготавливаю детальную консультацию...")
        else:
            return ("📋 Анализирую ваш запрос для предоставления наиболее подходящих вариантов...")
    
    def should_block_catalog(self, evaluation: Dict) -> bool:
        """
        Определяет, нужно ли заблокировать автоматическую выдачу каталога
        
        Args:
            evaluation: Результат оценки запроса
            
        Returns:
            True если нужно заблокировать каталог
        """
        
        return (
            evaluation['needs_expert'] and 
            evaluation['complexity_level'] in ['high', 'medium'] and
            evaluation['confidence'] > 0.6
        )
    
    def get_learning_insights(self) -> Dict[str, Any]:
        """Возвращает аналитику для улучшения системы"""
        
        if not self.expert_history:
            return {'message': 'Недостаточно данных для анализа'}
        
        total_interactions = len(self.expert_history)
        avg_query_length = sum(i['query_length'] for i in self.expert_history) / total_interactions
        avg_response_length = sum(i['response_length'] for i in self.expert_history) / total_interactions
        
        return {
            'total_expert_interactions': total_interactions,
            'average_query_length': round(avg_query_length, 1),
            'average_response_length': round(avg_response_length, 1),
            'recent_queries': [i['query'][:100] + '...' for i in self.expert_history[-5:]],
            'system_performance': 'Система активно обучается на экспертных взаимодействиях'
        }
    
    def save_expert_interaction(self, query: str, expert_response: str, context: str = ""):
        """Сохраняет взаимодействие с экспертом для обучения системы"""
        
        interaction = {
            'timestamp': datetime.now().isoformat(),
            'query': query,
            'expert_response': expert_response,
            'context': context,
            'query_length': len(query),
            'response_length': len(expert_response)
        }
        
        # Добавляем в историю
        if not hasattr(self, 'expert_history'):
            self.expert_history = []
        
        self.expert_history.append(interaction)
        
        # Ограничиваем размер истории
        if len(self.expert_history) > 1000:
            self.expert_history = self.expert_history[-500:]  # Оставляем последние 500
        
        logger.info(f"Сохранено экспертное взаимодействие: {query[:50]}...")
        
        return interaction