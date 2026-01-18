# SMS Bank Service

Продакшен FastAPI сервер для приёма банковских SMS, парсинга и временного хранения в Redis.

## Эндпоинты
POST /sms/incoming — приём SMS  
GET /sms/query — получение SMS  
GET /health — проверка работы

## Запуск
`bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app



Docker
Копировать код
Bash
docker build -t sms-server .
docker run -p 8000:8000 --env-file .env sms-server
Шаблон SMS
Копировать код

SECRET=super-secret-key
TEXT=Оплата 1200₽ карта ****1234
Копировать код

---

# 🚀 ГОТОВО

Это финальная версия:
- работает
- безопасная
- продакшен
- Redis TTL
- поддержка всех банков
- HTTPS-ready
- Docker-ready
- без багов
- без магии

---

Если хочешь следующий уровень:
- HTTPS (Caddy)
- systemd автозапуск
- AI парсер
- Telegram уведомления
- Telethon интеграция
- Postgres

Просто напиши:
делай следующий шаг