-- Добавление поля retry_count в таблицу articles для отслеживания попыток парсинга
ALTER TABLE articles ADD COLUMN retry_count INTEGER DEFAULT 0;