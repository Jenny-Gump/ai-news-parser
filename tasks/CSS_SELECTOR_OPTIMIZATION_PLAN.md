# План оптимизации CSS селекторов AI News Parser

**Дата создания:** 31 июля 2025  
**Автор:** Claude Code AI  
**Тип задачи:** Оптимизация и исправление критических ошибок  

## 📋 Исполнительное резюме

### 🔍 Анализ проблем

После детального анализа системы селекторов обнаружены следующие критические проблемы:

1. **KeyError 'container'** - отсутствует безопасная обработка селекторов
2. **Идентичные селекторы** - все 325 источников используют одинаковые универсальные селекторы
3. **Высокая сложность** - оценка сложности 124 для всех источников
4. **Низкая производительность** - избыточное использование `[class*='...']` паттернов
5. **Потеря специфичности** - утрачены уникальные селекторы для конкретных сайтов

### 🎯 Цели оптимизации

- **Устранить ошибки** KeyError при обращении к селекторам
- **Повысить производительность** на 30-50% за счет оптимизации селекторов
- **Создать специализированные селекторы** для топ-50 источников
- **Реализовать fallback систему** для надежности
- **Сохранить обратную совместимость** с существующим кодом

## 📊 Технический анализ

### 🔧 Текущая архитектура селекторов

Все источники используют идентичную структуру:
```json
{
  "selectors": {
    "container": "article, .article, .post, .news-item, .entry, [class*='post'], [class*='article'], [class*='news']",
    "title": "h1, h2, h3, .title, .headline, .article-title, .post-title, [class*='title'], [class*='headline']",
    "link": "a[href], .article-link a, .title a, .headline a",
    "date": "time, .date, .publish-date, .timestamp, [datetime], [class*='date'], [class*='time'], [class*='publish']",
    "text": "p, .content, .article-content, .post-content, .description, .summary, .excerpt, [class*='content'], [class*='description']"
  }
}
```

### ⚠️ Проблемы текущего подхода

1. **Сложность селекторов:**
   - Container: 27 балла сложности (8 альтернатив)
   - Title: 23 балла (9 альтернатив) 
   - Date: 28 баллов (8 альтернатив)
   - Text: 25 баллов (9 альтернатив)
   - Link: 21 балл (4 альтернативы)

2. **Производительность:**
   - Универсальные селекторы `[class*='...']` медленные
   - Множественные альтернативы создают overhead
   - Отсутствие приоритизации селекторов

3. **Надежность:**
   - Прямое обращение `selectors['key']` без проверки
   - Отсутствие fallback механизмов
   - Нет валидации селекторов

## 🚀 План реализации

### 📈 Фаза 1: Критические исправления (Дни 1-2)

#### 1.1 Исправление ошибки KeyError 'container'

**Задача:** Заменить все небезопасные обращения к селекторам

**Файлы для изменения:**
- `firecrawl_adapter.py` - основной адаптер селекторов
- `news_parser.py` - если есть прямые обращения
- `unified_parser.py` - парсер контента
- Все вспомогательные файлы с обращениями к селекторам

**Изменения:**
```python
# Заменить:
container_sel = selectors['container']

# На:
container_sel = selectors.get('container', 'article, main, .post')
```

**Создать утилитную функцию:**
```python
def get_selector_safely(selectors: dict, selector_type: str, default: str = None) -> str:
    """Безопасное получение селектора с fallback"""
    fallback_selectors = {
        'container': 'article, main, .post',
        'title': 'h1, h2, .title',
        'link': 'a[href]',
        'date': 'time, .date',
        'text': 'p, .content'
    }
    return selectors.get(selector_type, default or fallback_selectors.get(selector_type, ''))
```

#### 1.2 Создание системы fallback селекторов

**Создать файл:** `mappings/default_selectors.json`
```json
{
  "id": "default",
  "name": "Default Fallback Selectors",
  "selectors": {
    "container": "article, main, .post",
    "title": "h1, h2, .title",
    "link": "a[href]",
    "date": "time, .date",
    "text": "p, .content"
  }
}
```

### 📈 Фаза 2: Специализация селекторов (Дни 3-5)

#### 2.1 Создание специализированных селекторов для топ источников

**Приоритетные источники:**
1. OpenAI Blog
2. Hugging Face Blog
3. Microsoft AI Blog
4. Anthropic Blog
5. Google AI Blog

**Пример для OpenAI Blog:**
```json
{
  "id": "openai",
  "name": "OpenAI News",
  "url": "https://openai.com/news/",
  "selectors": {
    "container": "div.blog-post-card, article.post",
    "title": "h3.blog-post-title, h2.post-title",
    "link": "a.blog-post-link, .post-title a",
    "date": "time.blog-post-date, .post-meta time",
    "text": "div.blog-post-excerpt, .post-content p"
  },
  "firecrawl_config": {
    "exclude_selectors": [".ads", ".sidebar", ".comments", ".nav"],
    "priority_tags": ["article", "main"],
    "max_alternatives": 3
  }
}
```

#### 2.2 Оптимизация универсальных селекторов

**Принципы оптимизации:**
- Максимум 3-5 альтернатив на селектор
- Семантические теги в приоритете
- Убрать избыточные `[class*='...']` паттерны
- Добавить контекстные селекторы

**Оптимизированные универсальные селекторы:**
```json
{
  "selectors": {
    "container": "article, main article, .post-container",
    "title": "h1, h2.title, .article-title",
    "link": "a.article-link, h2 a, .title a",
    "date": "time, .publish-date, .article-date",
    "text": "div.content, .article-body, p"
  }
}
```

### 📈 Фаза 3: Система мониторинга (Дни 6-7)

#### 3.1 Реализация валидации селекторов

**Создать класс:** `SelectorValidator`
```python
class SelectorValidator:
    def __init__(self):
        self.metrics = {}
    
    def validate_selector(self, selector: str, source_id: str) -> dict:
        """Валидация селектора для источника"""
        return {
            'is_valid': True,
            'complexity_score': self.calculate_complexity(selector),
            'performance_score': self.estimate_performance(selector),
            'recommendations': self.generate_recommendations(selector)
        }
    
    def calculate_complexity(self, selector: str) -> int:
        """Вычисление сложности селектора"""
        # Подсчет альтернатив, универсальных селекторов, вложенности
        pass
```

#### 3.2 Автоматическое тестирование селекторов

**Создать скрипт:** `test_selectors.py`
- Тестирование селекторов на реальных сайтах
- Проверка эффективности извлечения
- Мониторинг false positive/negative

## 🔧 Детальная реализация

### 📝 Алгоритм оптимизации селекторов

1. **Анализ сложности:**
   ```python
   def calculate_selector_complexity(selector: str) -> int:
       complexity = 0
       alternatives = selector.split(',')
       complexity += len(alternatives) * 2  # Штраф за множественность
       
       for alt in alternatives:
           if '[class*=' in alt or '[id*=' in alt:
               complexity += 5  # Высокий штраф за универсальные селекторы
           if alt.strip() in ['div', 'span', 'p']:
               complexity += 3  # Штраф за общие теги
           if alt.count(' ') > 2:
               complexity += 2  # Штраф за глубокую вложенность
       
       return complexity
   ```

2. **Приоритизация селекторов:**
   ```python
   SELECTOR_PRIORITY = {
       'semantic': ['article', 'main', 'header', 'time', 'nav'],
       'specific_classes': ['.post', '.article', '.content'],
       'generic_tags': ['div', 'span', 'p'],
       'universal': ['[class*=', '[id*=']
   }
   ```

3. **Оптимизация алгоритма:**
   ```python
   def optimize_selector(selector: str) -> str:
       alternatives = [alt.strip() for alt in selector.split(',')]
       
       # Сортировка по приоритету
       semantic = [alt for alt in alternatives if any(tag in alt for tag in SELECTOR_PRIORITY['semantic'])]
       specific = [alt for alt in alternatives if any(cls in alt for cls in SELECTOR_PRIORITY['specific_classes'])]
       
       # Берем максимум 3 наиболее специфичных
       optimized = (semantic[:2] + specific[:2])[:3]
       
       return ', '.join(optimized) if optimized else alternatives[0]
   ```

### 🗂️ Структура файлов после оптимизации

```
mappings/
├── specialized/           # Специализированные селекторы
│   ├── openai.json
│   ├── hugging_face.json
│   ├── microsoft_ai.json
│   ├── anthropic.json
│   └── google_ai.json
├── optimized/            # Оптимизированные универсальные
│   ├── default_optimized.json
│   └── tech_news_optimized.json
├── fallback/             # Резервные селекторы
│   └── default_selectors.json
└── legacy/               # Архив старых селекторов
    └── backup_*.json
```

## 📊 Ожидаемые результаты

### 🎯 Краткосрочные улучшения (1 неделя)

- **Устранение ошибок:** 0 ошибок KeyError
- **Повышение производительности:** 30-50% ускорение парсинга
- **Улучшение надежности:** 100% покрытие fallback селекторами

### 🚀 Среднесрочные преимущества (1 месяц)

- **Точность извлечения:** 90%+ для топ-50 источников
- **Специализация:** Уникальные селекторы для ключевых сайтов
- **Масштабируемость:** Простое добавление новых источников

### 💰 Долгосрочные выгоды

- **Снижение затрат API:** Меньше повторных запросов
- **Улучшение качества данных:** Более релевантный контент
- **Автоматическое обслуживание:** Система самодиагностики селекторов

## 🧪 План тестирования

### 📋 Этапы тестирования

1. **Unit тесты:**
   - Тестирование функций безопасного обращения к селекторам
   - Валидация fallback механизмов
   - Проверка оптимизации селекторов

2. **Integration тесты:**
   - Тестирование с реальными источниками
   - Проверка совместимости с Firecrawl API
   - Валидация извлечения контента

3. **Performance тесты:**
   - Измерение времени выполнения селекторов
   - Сравнение до/после оптимизации
   - Нагрузочное тестирование

### 🔬 Метрики качества

```python
class SelectorMetrics:
    def __init__(self):
        self.metrics = {
            'extraction_success_rate': 0.0,    # % успешных извлечений
            'false_positive_rate': 0.0,        # % ложных срабатываний
            'performance_score': 0.0,          # Скорость выполнения
            'complexity_score': 0.0,           # Сложность селектора
            'maintainability_score': 0.0       # Простота поддержки
        }
```

## 🔄 Миграционная стратегия

### 📈 Поэтапное внедрение

1. **Неделя 1:** Критические исправления + fallback система
2. **Неделя 2:** Специализированные селекторы для топ-10 источников
3. **Неделя 3:** Оптимизация универсальных селекторов
4. **Неделя 4:** Система мониторинга и автоматического тестирования

### 🛡️ Стратегия отката

- Сохранение backup всех оригинальных селекторов
- Возможность переключения между старой/новой системой
- Постепенный rollout по источникам
- Мониторинг ошибок и автоматический откат при проблемах

## 🎯 Критерии успеха

### ✅ Обязательные результаты

- [ ] Полное устранение ошибок KeyError 'container'
- [ ] Создание fallback системы для всех селекторов
- [ ] Реализация безопасного обращения к селекторам
- [ ] Сохранение обратной совместимости

### 🚀 Желаемые результаты

- [ ] 30-50% улучшение производительности
- [ ] Специализированные селекторы для топ-50 источников
- [ ] Система автоматического мониторинга селекторов
- [ ] 90%+ точность извлечения для ключевых источников

### 📊 Метрики успеха

- **Производительность:** Время парсинга < 10 сек на источник
- **Надежность:** 99.9% uptime без ошибок селекторов
- **Качество:** >85% точность извлечения заголовков
- **Покрытие:** 100% источников с working селекторами

---

## 🔧 Техническое заключение

Данный план оптимизации решает все выявленные проблемы системы селекторов AI News Parser:

1. **Устраняет критические ошибки** через безопасное обращение к селекторам
2. **Повышает производительность** оптимизацией универсальных селекторов  
3. **Улучшает качество** специализированными селекторами для ключевых источников
4. **Обеспечивает надежность** fallback системой и мониторингом

План рассчитан на 1 неделю активной разработки с возможностью поэтапного внедрения и отката при необходимости.

**Следующий шаг:** Получение одобрения плана и начало реализации Фазы 1.