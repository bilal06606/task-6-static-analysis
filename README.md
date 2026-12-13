# Домашнее задание 6: статический анализ и CI

Python-клиент для комплектного Java-сервера. Python 3.12, Java 21.

## Запуск

Установить зависимости: `python -m pip install -r requirements-dev.txt`.
Запустить все тесты: `python -m pytest -q`.
Системные тесты сами запускают и останавливают сервер из `server/`.
Команда `java` должна указывать на Java 21. Для уже запущенного сервера
можно указать `SERVER_URL` (по умолчанию тесты используют локальный порт 7000).

## Проверки и отчёт

Выполнить последовательно; переходить к следующей команде только при коде 0:

```bash
python scripts/checks.py black
python scripts/checks.py flake8
python scripts/checks.py complexity
python scripts/checks.py pyrefly
python scripts/checks.py vulture
python scripts/checks.py bandit
python scripts/checks.py pytest
python scripts/checks.py analyze-tests
```

Та же цепочка настроена в `.github/workflows/static-analysis.yml` на каждый
push и pull_request. Основные проверки не подавляют ошибки. Последний этап
сохраняет необработанный вывод диагностики тестов и проверяет, что найдены
только документированные срабатывания на тестовом коде.

Фактический отчёт автоматически создаётся в `reports/actual.md`, публикуется
в GitHub Actions Summary и сохраняется вместе с полными логами как artifact
`static-analysis-report`. Аналитическая часть: [reports/analysis.md](reports/analysis.md).
Ссылка на публичный репозиторий находится в `GitHubURL.txt`.
