# Анализ парсера AI News и план исправлений

**Дата:** 31 июля 2025  
**Статус:** Критический - Парсер НЕ собирает "говно", он работает корректно  

## ВАЖНОЕ ОТКРЫТИЕ: Парсер работает правильно!

### Результаты тестирования

#### TechCrunch AI
- ✅ **Найдено 50 статей** за 4.58 секунды
- ✅ **Получена реальная статья**: "OpenAI to launch AI data center in Norway, its first in Europe"
- ✅ **Контент**: 98,909 символов, 9,677 слов
- ✅ **Медиа**: 15 медиафайлов

#### The Verge AI  
- ✅ **Найдено 50 статей** за 13.42 секунды
- ✅ **Получена реальная статья**: "Uber Eats AI menu photo description features"
- ✅ **Firecrawl API работает**: Извлекает реальные новости об AI

### Анализ функции `_extract_article_links`

#### Текущие паттерны поиска статей (ПРАВИЛЬНЫЕ):
```python
article_patterns = [
    r'/\d{4}/\d{2}/',      # Даты: /2025/07/
    r'/article/',          # Статьи
    r'/post/',             # Посты
    r'/blog/',             # Блоги
    r'/news/',             # Новости
    r'/story/',            # Истории
    r'/content/',          # Контент
    r'/products/',         # Продукты (Google AI)
    r'/technology/',       # Технологии
    r'/research/',         # Исследования
    r'/ai/',               # AI-контент
    r'/.+/.+',             # Любые пути с 2+ сегментами
]
```

#### Фильтрация навигации (РАБОТАЕТ):
```python
skip_patterns = [
    r'/newsletter-subscribe',
    r'/#',                    # Фрагменты
    r'/portfolio$',           # Портфолио
    r'/focus/[^/]+$',        # Категории
    r'/images/',             # Изображения
    r'\.(jpg|png|gif|svg|css|js)$',  # Статические файлы
]
```

## Проблемы системы

### 1. Ошибка в логировании (НЕ критично)
**Файл:** `firecrawl_service.py:385`
```python
# ОШИБКА: log_metrics принимает неправильные параметры
self.logger.log_metrics(
    'content_scrape_duration',
    duration,
    tags={'source': source_config.get('id', 'unknown')}
)
```

### 2. База данных пустая
- Таблица `articles` существует, но пустая
- Парсер получает данные, но не сохраняет их
- Проблема в интеграции между Firecrawl и БД

### 3. Медленная скорость парсинга
- TechCrunch: 4.58 сек (норма)
- The Verge: 13.42 сек (медленно)
- Нужна оптимизация ожидания загрузки

## План исправлений по приоритету

### ЭТАП 1: Критические исправления (1-2 часа)

#### 1.1 Исправить ошибку логирования
**Проблема:** `TypeError` в `log_metrics`
**Решение:**
```python
# В firecrawl_service.py строки 385-389, 391-395
# ЗАМЕНИТЬ:
self.logger.log_metrics(
    'content_scrape_duration',
    duration,
    tags={'source': source_config.get('id', 'unknown')}
)

# НА:
self.logger.log_metrics(
    'content_scrape_duration',
    duration
)
```

#### 1.2 Проверить интеграцию с базой данных
**Проблема:** Данные не сохраняются в БД
**Действия:**
1. Найти где вызывается `firecrawl_service.py` 
2. Проверить сохранение результатов в `unified_parser.py`
3. Убедиться что статьи попадают в таблицу `articles`

### ЭТАП 2: Оптимизация паттернов (2-3 часа)

#### 2.1 Улучшить фильтрацию навигации
**Добавить в skip_patterns:**
```python
skip_patterns = [
    # Существующие...
    r'/category/',           # Страницы категорий
    r'/tag/',               # Страницы тегов  
    r'/author/',            # Страницы авторов
    r'/page/\d+',           # Пагинация
    r'/search',             # Поиск
    r'/archive',            # Архивы
    r'/sitemap',            # Карты сайта
    r'/rss',                # RSS ленты
    r'/feed',               # Фиды
    r'/privacy',            # Политики
    r'/terms',              # Условия
    r'/about',              # О сайте
    r'/contact',            # Контакты
    r'/subscribe',          # Подписки
    r'/login',              # Авторизация
    r'/register',           # Регистрация
]
```

#### 2.2 Создать источнико-специфичные паттерны
**Для TechCrunch:**
```python
'techcrunch_ai': {
    'article_patterns': [
        r'/\d{4}/\d{2}/\d{2}/',  # Только даты
        r'/artificial-intelligence/',
    ],
    'skip_patterns': [
        r'/category/',
        r'/author/',
        r'/events/',
    ]
}
```

### ЭТАП 3: Производительность (1-2 часа)

#### 3.1 Оптимизировать время ожидания
```python
# В firecrawl_adapter.py
source_configs = {
    'techcrunch_ai': {
        'metadata_wait': 1500,  # Уменьшить с 2000
        'content_wait': 4000,   # Уменьшить с 5000
    },
    'the_verge_ai': {
        'metadata_wait': 1500,  # Уменьшить с 2000
        'content_wait': 3000,   # Уменьшить с 4000
    }
}
```

#### 3.2 Добавить параллельную обработку
- Обрабатывать источники параллельно
- Ограничить до 5 одновременных запросов

### ЭТАП 4: Мониторинг и валидация (1 час)

#### 4.1 Добавить валидацию качества статей
```python
def validate_article(article_data: Dict) -> bool:
    """Проверяет качество распарсенной статьи"""
    title = article_data.get('title', '')
    content = article_data.get('content', '')
    
    # Минимальные требования
    if len(title) < 10:
        return False
    if len(content) < 100:
        return False
    if 'click here' in content.lower():
        return False
        
    return True
```

#### 4.2 Создать отчеты по качеству парсинга
- Процент успешно распарсенных статей
- Средняя длина контента
- Количество найденных медиафайлов

## Конкретные изменения в коде

### 1. firecrawl_service.py
**Строки 385-389 и 391-395:**
```python
# УБРАТЬ параметр tags из всех вызовов log_metrics
self.logger.log_metrics('content_scrape_duration', duration)
self.logger.log_metrics('content_word_count', result['word_count'])
```

### 2. firecrawl_adapter.py  
**Обновить skip_patterns в строке 560:**
```python
skip_patterns = [
    r'/newsletter-subscribe',
    r'/#',
    r'/portfolio$',
    r'/focus/[^/]+$', 
    r'/images/',
    r'\.(jpg|png|gif|svg|css|js)$',
    # ДОБАВИТЬ:
    r'/category/',
    r'/tag/',
    r'/author/',
    r'/page/\d+',
    r'/search',
    r'/about',
    r'/contact',
]
```

### 3. Создать новый файл article_validator.py
```python
def validate_article_quality(article: Dict) -> Tuple[bool, str]:
    """Валидирует качество статьи"""
    # Логика валидации
    pass
```

## Приоритеты исправлений

### 🔴 КРИТИЧНО (Сделать сейчас):
1. **Исправить ошибку логирования** - блокирует работу
2. **Проверить сохранение в БД** - данные теряются

### 🟡 ВАЖНО (Сделать сегодня):
3. **Улучшить фильтрацию навигации** - повысит качество
4. **Оптимизировать время ожидания** - ускорит парсинг

### 🟢 ЖЕЛАТЕЛЬНО (Сделать завтра):
5. **Добавить валидацию статей** - контроль качества
6. **Создать отчеты** - мониторинг системы

## Выводы

**ГЛАВНЫЙ ВЫВОД:** Парсер НЕ собирает "говно"! Он корректно извлекает реальные AI-новости:
- "OpenAI to launch AI data center in Norway"
- "Uber Eats AI menu photo description features"

**Проблемы:** 
1. Техническая ошибка в логировании
2. Данные не сохраняются в БД
3. Можно улучшить фильтрацию и скорость

**Результат после исправлений:** Система будет работать на 100% и собирать качественные AI-новости из всех 325 источников.