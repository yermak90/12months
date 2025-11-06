#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестирование системы экспертной оценки запросов
"""

import os
import sys
import logging
from typing import Dict, Any

# Добавляем путь к проекту
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agent.expert_evaluator import ExpertEvaluator
from config import Config

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_expert_evaluator():
    """Тестирование экспертной системы на различных типах запросов"""
    
    # Инициализация
    config = Config()
    evaluator = ExpertEvaluator(config)
    
    # Тестовые запросы разной сложности
    test_queries = [
        # Простые запросы (не требуют экспертизы)
        {
            "query": "цемент м500",
            "expected_expert": False,
            "description": "Простой поиск по каталогу"
        },
        {
            "query": "какой цемент лучше?",
            "expected_expert": False,
            "description": "Базовый вопрос о выборе"
        },
        
        # Сложные запросы (требуют экспертизы)
        {
            "query": "Нужно построить несущую стену в доме из газобетона, какой цемент использовать для кладочного раствора при температуре -5 градусов?",
            "expected_expert": True,
            "description": "Сложный технический вопрос с условиями"
        },
        {
            "query": "Можно ли смешивать цемент М400 с М500 для фундамента двухэтажного дома на глинистой почве?",
            "expected_expert": True,
            "description": "Вопрос о совместимости с техническими условиями"
        },
        {
            "query": "Рассчитайте расход цемента для заливки плиты 10x15 метров толщиной 20 см с учетом армирования",
            "expected_expert": True,
            "description": "Сложный расчет с множественными параметрами"
        },
        {
            "query": "У меня цемент полгода лежал в сарае, можно ли его использовать для ответственных конструкций?",
            "expected_expert": True,
            "description": "Вопрос о качестве и безопасности"
        },
        
        # Пограничные случаи
        {
            "query": "сколько стоит цемент м500 30 кг",
            "expected_expert": False,
            "description": "Вопрос о цене"
        },
        {
            "query": "какая разница между цементом м400 и м500",
            "expected_expert": False,
            "description": "Базовое сравнение характеристик"
        }
    ]
    
    print("🧪 ТЕСТИРОВАНИЕ СИСТЕМЫ ЭКСПЕРТНОЙ ОЦЕНКИ")
    print("=" * 60)
    
    correct_predictions = 0
    total_tests = len(test_queries)
    
    for i, test_case in enumerate(test_queries, 1):
        query = test_case["query"]
        expected = test_case["expected_expert"]
        description = test_case["description"]
        
        print(f"\n📝 Тест {i}/{total_tests}: {description}")
        print(f"Запрос: '{query}'")
        
        try:
            # Оценка сложности
            evaluation = evaluator.evaluate_query_complexity(query)
            actual = evaluation['needs_expert']
            
            # Проверка результата
            is_correct = actual == expected
            if is_correct:
                correct_predictions += 1
                status = "✅ ПРАВИЛЬНО"
            else:
                status = "❌ ОШИБКА"
            
            print(f"Ожидалось: {'Эксперт' if expected else 'Авто'}")
            print(f"Получено: {'Эксперт' if actual else 'Авто'}")
            print(f"Оценка сложности: {evaluation['complexity_score']:.2f}")
            print(f"Причины: {', '.join(evaluation['reasons'])}")
            print(f"Результат: {status}")
            
            # Если требуется экспертиза, тестируем генерацию ответа
            if actual:
                print("\n🤖 Генерация экспертного ответа...")
                expert_response = evaluator.generate_expert_response(query)
                print(f"Ответ: {expert_response[:200]}...")
                
                transition_msg = evaluator.get_transition_message(evaluation)
                print(f"Сообщение о переходе: {transition_msg}")
            
        except Exception as e:
            print(f"❌ ОШИБКА при обработке: {e}")
            logger.error(f"Ошибка в тесте {i}: {e}")
    
    # Итоговая статистика
    accuracy = (correct_predictions / total_tests) * 100
    print("\n" + "=" * 60)
    print(f"📊 РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ")
    print(f"Правильных предсказаний: {correct_predictions}/{total_tests}")
    print(f"Точность: {accuracy:.1f}%")
    
    if accuracy >= 80:
        print("🎉 Система работает хорошо!")
    elif accuracy >= 60:
        print("⚠️ Система требует доработки")
    else:
        print("🚨 Система требует серьезной доработки")
    
    return accuracy

def test_learning_system():
    """Тестирование системы обучения"""
    print("\n🎓 ТЕСТИРОВАНИЕ СИСТЕМЫ ОБУЧЕНИЯ")
    print("=" * 60)
    
    config = Config()
    evaluator = ExpertEvaluator(config)
    
    # Симуляция экспертного взаимодействия
    test_interaction = {
        "user_query": "Какой цемент лучше для фундамента в условиях высокой влажности?",
        "expert_response": "Для фундамента в условиях высокой влажности рекомендую использовать сульфатостойкий портландцемент марки М400-М500. Важно добавить гидрофобизирующие добавки и обеспечить качественную гидроизоляцию.",
        "context": "Строительство фундамента, влажные условия"
    }
    
    try:
        # Сохранение взаимодействия
        evaluator.save_expert_interaction(
            test_interaction["user_query"],
            test_interaction["expert_response"],
            test_interaction["context"]
        )
        print("✅ Взаимодействие успешно сохранено для обучения")
        
        # Проверка, что система учитывает сохраненные данные
        evaluation = evaluator.evaluate_query_complexity(test_interaction["user_query"])
        print(f"Повторная оценка запроса: {evaluation}")
        
    except Exception as e:
        print(f"❌ Ошибка в системе обучения: {e}")
        logger.error(f"Ошибка системы обучения: {e}")

if __name__ == "__main__":
    try:
        # Основное тестирование
        accuracy = test_expert_evaluator()
        
        # Тестирование обучения
        test_learning_system()
        
        print(f"\n🏁 Тестирование завершено. Общая точность: {accuracy:.1f}%")
        
    except Exception as e:
        logger.error(f"Критическая ошибка при тестировании: {e}")
        print(f"❌ Критическая ошибка: {e}")
        sys.exit(1)