#!/bin/bash

# Запуск системы мониторинга AI News Parser
# Обычный режим с выводом в консоль

echo "🚀 Запуск системы мониторинга AI News Parser..."
echo "📊 База данных: data/ainews.db"
echo "🌐 Веб-интерфейс будет доступен по адресу: http://localhost:8001"
echo "⚡ Для остановки нажмите Ctrl+C"
echo ""

# Переходим в директорию скрипта
cd "$(dirname "$0")"

# Проверяем наличие базы данных
if [ ! -f "data/ainews.db" ]; then
    echo "❌ Ошибка: База данных data/ainews.db не найдена!"
    echo "Сначала запустите парсер для создания базы данных."
    exit 1
fi

# Определяем Python из виртуального окружения
if [ -f "venv/bin/python" ]; then
    PYTHON="venv/bin/python"
    PIP="venv/bin/pip"
elif [ -n "$VIRTUAL_ENV" ]; then
    PYTHON="python"
    PIP="pip"
else
    echo "⚠️  Виртуальное окружение не найдено!"
    echo "Создайте его командой: python3 -m venv venv"
    exit 1
fi

# Проверяем установлены ли зависимости
if ! $PYTHON -c "import fastapi" 2>/dev/null; then
    echo "⚠️  FastAPI не установлен. Устанавливаем зависимости..."
    $PIP install fastapi uvicorn psutil
fi

# Запускаем мониторинг
$PYTHON -m monitoring.app