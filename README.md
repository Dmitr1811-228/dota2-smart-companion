# Dota 2 Smart Companion

Локальный помощник для Dota 2, объединяющий две задачи:

1. **Драфт-помощник** — распознавание пиков по фото или скриншоту через Gemini Vision (с ручным фолбэком) и подбор героев под твой личный пул через OpenDota API.
2. **Живые таймеры (GSI)** — подключение к официальному Dota 2 Game State Integration для отслеживания таймингов матча (руны мудрости, лотосы, торментор, рошан, байбэк) на втором экране или с телефона по локальному Wi-Fi.

> Проект использует только официальный **Game State Integration** и публичный **OpenDota API** — без модификации файлов игры и без риска блокировки.

## Текущий статус (v0.1.0 — День 1)

- [x] Каркас репозитория, `.gitignore`, шаблон `.env.example`
- [x] Локальное хранилище настроек и кэша (`SQLite`)
- [x] Базовый `FastAPI` сервер (`/api/health`, `/api/settings`)
- [x] Шаблон конфигурации **Dota 2 GSI** и инструкция по установке
- [ ] Интеграция с OpenDota API и движок рекомендаций по пикам
- [ ] Распознавание драфта по фото через Gemini Vision
- [ ] Приёмник GSI-событий и WebSocket-поток таймеров
- [ ] Интерфейс (PC + iPhone PWA)
- [ ] Опциональный Telegram-бот для отправки фото драфта с телефона

## Структура проекта

```text
├── backend/
│   ├── config.py          # чтение настроек из .env
│   ├── db.py              # SQLite: настройки пользователя и API-кэш
│   ├── main.py            # точка входа FastAPI
│   └── requirements.txt
├── docs/
│   └── gsi-setup.md       # инструкция по подключению Dota 2 GSI
├── gsi/
│   └── gamestate_integration_dota_smart.cfg
├── .env.example
└── .gitignore
```

## Безопасность

Все ключи и локальная база данных исключены из Git через `.gitignore`:
- `.env` никогда не коммитится в репозиторий.
- `backend/data/*.db` хранится только локально.

## Быстрый старт (backend)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example ..\.env
uvicorn main:app --host 0.0.0.0 --port 8765 --reload
```

Проверка: откройте `http://127.0.0.1:8765/api/health` или интерактивную документацию `http://127.0.0.1:8765/docs`.

## Ветки

- `main` — стабильная релизная ветка
- `develop` — тестовая ветка для проверки фич перед мёржем в `main`
