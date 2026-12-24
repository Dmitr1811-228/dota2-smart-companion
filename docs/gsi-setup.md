# Настройка Dota 2 Game State Integration (GSI)

Game State Integration — официальный механизм Valve, который отправляет состояние текущего матча локально на `127.0.0.1` в формате JSON.

## Установка конфига

1. Найдите папку конфигурации Dota 2 (обычно):
   ```text
   C:\Program Files (x86)\Steam\steamapps\common\dota 2 beta\game\dota\cfg\gamestate_integration\
   ```
   Если подпапки `gamestate_integration` нет — создайте её вручную.

2. Скопируйте файл [gamestate_integration_dota_smart.cfg](../gsi/gamestate_integration_dota_smart.cfg) внутрь этой папки.

3. Перезапустите Dota 2 (если она была открыта).

## Проверка

После запуска сервера (`http://127.0.0.1:8765`) и начала матча (подойдёт даже лобби с ботами) игра начнёт отправлять POST-запросы на `/api/gsi` с токеном `dota2_smart_local_token`.

> Обработчик `/api/gsi` запланирован на следующий этап разработки.
