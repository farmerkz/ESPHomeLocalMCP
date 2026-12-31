# ESPHome Local MCP Server

[![Version](https://img.shields.io/badge/version-1.19.1-blue.svg)](CHANGELOG.md)
[![SemVer 2.0.0](https://img.shields.io/badge/SemVer-2.0.0-green.svg)](https://semver.org/)
[![Documentation](https://img.shields.io/badge/docs-API.md-orange.svg)](https://github.com/esphome/device-builder/blob/main/docs/API.md)

Локальный сервер протокола MCP (Model Context Protocol) для интеграции **ESPHome Device Builder** с AI-ассистентами (Cursor, VS Code Copilot, Claude Desktop, Gemini CLI, Antigravity).

Позволяет языковым моделям (LLM) автономно управлять всем жизненным циклом устройств ESPHome: валидировать конфигурации, компилировать и прошивать (OTA) прошивки, читать runtime-логи, расшифровывать дампы паники, производить поиск по всем конфигурациям, управлять платами, задачами сборки, архивом устройств и правами доступа — напрямую через WebSocket API ESPHome Device Builder.

## 📖 Официальная документация API

Сервер полностью построен на спецификации протокола **ESPHome Device Builder API**:

- **Официальный справочник API:** [**ESPHome Device Builder API Reference (docs/API.md)**](https://github.com/esphome/device-builder/blob/main/docs/API.md)
- Спецификация описывает:
  - Форматы сообщений WebSocket (`CommandMessage`, `ResultMessage`, `EventMessage`, `ErrorMessage`)
  - Все группы команд (`devices/*`, `firmware/*`, `boards/*`, `components/*`, `automations/*`, `remote_build/*`, `config/*`, `labels/*`, `auth/*` и др.)
  - Коды ошибок (`ErrorCode`) и контракты потоковых подписок (`output` ➔ `result`)
  - Процедуру рукопожатия (Noise XX handshake) и аутентификации

## 🌟 Возможности

- **Интеграция через WebSockets:** Напрямую общается с локальным ESPHome Device Builder API (по умолчанию `ws://localhost:6052/ws`).
- **Гибкая конфигурация (.env):** Поддерживает чтение IP-адреса (`host`) и порта (`port`) сервера API из файла `.env` в формате TOML с автоматическим возвратом к `localhost:6052` при отсутствии файла или ошибках парсинга.
- **Умная обработка логов:** Очищает вывод ESPHome от ANSI-цветовых кодов для обеспечения чистого и читаемого ответа для LLM, поддерживает подавление фонового шума сенсоров (`no_states`).
- **Двухшаговый трекинг задач:** Корректно подписывается на задачи компиляции и прошивки (`firmware/follow_job`) и дожидается их завершения (событие `result`).
- **Работа исключительно через API:** Вся информация о конфигурациях передается строго через WebSocket API ESPHome Device Builder без доступа к локальным файлам хоста.
- **Нормализация путей:** Поддерживает форматы параметра `configuration`:
  - `mcp-test.yaml` — имя конфигурации в ESPHome API
  - `config/mcp-test.yaml` — автоматически обрезает префикс `config/`
  - `devices/lights/desk.yaml` — конфигурации в подкаталоге `devices/` (API 2026.12)
- **Гибкая OTA и Serial-прошивка:** Инструменты установки по умолчанию используют `port: "OTA"` для сетевой прошивки «по воздуху», а также поддерживают передачу явного IP-адреса/hostname или Serial-порта (`/dev/ttyUSB0`).
- **Проверка авторизации:** Сервер корректно определяет флаг `requires_auth` и предупредит агента, если ESPHome защищён паролем.
- **Семантическое версионирование (SemVer):** Встроенное отслеживание версий, журнал изменений [`CHANGELOG.md`](CHANGELOG.md) и инструмент `get_server_version`.

## 🛠 Доступные MCP Инструменты

Сервер предоставляет **30 инструментов** для AI-агентов, разбитых на 4 группы. Каждая команда поддерживает опциональное переопределение `host` и `port` (`api_port`).

---

### Группа 1: Базовые и Защищенные операции (Compile, Flash & Canary Rollback)

| # | Инструмент | API-команда | Описание |
|---|-----------|-------------|----------|
| 1 | `validate_yaml(configuration, host, port)` | `devices/validate` | Быстрая проверка синтаксиса и структуры YAML без компиляции C++ кода |
| 2 | `compile_firmware(configuration, force_local, host, port)` | `firmware/compile` | Полная компиляция прошивки без загрузки; поддерживает принудительную локальную сборку (`force_local`) |
| 3 | `flash_ota(configuration, port, bootloader, wait_for_online, online_timeout, host, api_port)` | `firmware/upload` | Прошивка готового бинарника (по умолчанию `"OTA"`, явный IP или Serial); проверка Signed OTA, подсказка о паузе перезагрузки или опциональное ожидание `online` (`wait_for_online=True`) |
| 4 | `compile_and_flash(configuration, port, force_local, bootloader, wait_for_online, online_timeout, host, api_port)` | `firmware/install` | Полный цикл сборки и прошивки (OTA / IP / Serial); `force_local`, `bootloader`, проверка Signed OTA, подсказка о паузе или опциональное ожидание `online` (`wait_for_online=True`) |
| 5 | `flash_canary_ota(configuration, port, compile_first, monitor_seconds, auto_rollback, force_local, bootloader, host, api_port)` | `devices/get_config`, `firmware/*`, `devices/logs`, `devices/decode_backtrace` | Защищенная Canary OTA-прошивка: проверка Signed OTA, сохранение baseline-снимка, сборка, прошивка, сторожевой мониторинг запуска (Canary Watchdog), выявление Guru Meditation/Bootloop/Safe Mode и экстренный авто-откат (Auto-Rollback) |

---

### Группа 2: Мониторинг, Отладка, Сетевая Диагностика и Аппаратный Аудит (P0/P2/Phase 5)

| # | Инструмент | API-команда | Описание |
|---|-----------|-------------|----------|
| 6 | `list_devices(host, port)` | `devices/list` | Список всех устройств (вкл. подкаталог `devices/` и `load_error`) с IP-адресами, статусами (online/offline), Signed OTA, версиями прошивки и флагами незакомпилированных изменений |
| 7 | `stream_device_logs(configuration, port, duration_seconds, lines_count, no_states, level, tags, max_lines, host, api_port)` | `devices/logs` | Чтение runtime-логов работы устройства по OTA или Serial в реальном времени с фильтрацией шума состояний (`no_states`), уровня (`level`), тегов (`tags`) и лимитом `max_lines` |
| 8 | `decode_crash_backtrace(configuration, lines, host, port)` | `devices/decode_backtrace` | Расшифровка C++ стектрейсов/дампов паники устройства с помощью `addr2line` и ELF-символов сборки |
| 9 | `search_yaml_configs(query, context_lines, case_sensitive, host, port)` | `yaml/search` | Полнотекстовый поиск подстроки по всем YAML-конфигурациям ESPHome с выводом контекстных строк |
| 10 | `troubleshoot_device(configuration, action, host, port)` | `devices/troubleshoot`, `devices/get_states` | Глубокая сетевая диагностика доступности узла (DNS resolve, mDNS/Zeroconf анонсы, ICMP Ping с замером RTT в мс) и получение матрицы онлайн/офлайн состояний |
| 11 | `validate_hardware_pinout(configuration, content, host, port)` | `devices/get_config`, `boards/get_board` | Интеллектуальный статический и аппаратный аудит GPIO: детекция конфликтов SPI Flash, входных пинов (Input-only), повторного использования пинов, коллизий адресов I2C, предупреждения Strapping/ADC2 пинов |

---

### Группа 3: Управление Конфигурациями, Секретами, Метками, AST Автоматизациями, Платами и Сборками (P1/P2)

| # | Инструмент | API-команды | Описание |
|---|-----------|-------------|----------|
| 12 | `manage_device_config(action, configuration, content, new_name, new_friendly_name, board_id, friendly_name, comment, ssid, psk, config_only, overwrite, allow_wipe, fields, sub_entities, expected, apply, project_name, ignore_device, with_hash, expected_hash, edits, host, port)` | `devices/get_config`, `devices/update_config`, `devices/create`, `devices/rename`, `devices/edit_friendly_name`, `devices/delete`, `devices/get_encryption_key`, `devices/add_component`, `devices/update`, `devices/import`, `devices/ignore` | Управление YAML и реестром: CRUD, `get(with_hash=True)`, точечный CAS `edit`, создание по шаблону платы, `edit_friendly_name`, переименование с `new_friendly_name`, ключ шифрования (`key`), вставка компонентов (`add_component`), CAS-защита (`expected`/`expected_hash`), метаданные (`metadata`), импорт (`import`), сокрытие (`ignore`) |
| 13 | `manage_package_files(action, path, new_path, content, configuration, skip, include_external, cleanup_empty_dirs, host, port)` | `files/list_packages`, `files/create`, `files/delete`, `files/rename`, `files/usage`, `files/dependencies` | Управление package-YAML файлами и графом зависимостей: список (вкл. внешние пакеты вне `config_dir` через `files/dependencies`), создание, удаление с опциональной очисткой пустых подпапок (`cleanup_empty_dirs` на `localhost`), переименование, обратные ссылки (`usage` с fallback для `../`) и зависимости устройства (`dependencies`) |
| 14 | `migrate_device_config(configuration, content, apply, host, port)` | `editor/migrate_config`, `devices/get_config`, `devices/update_config` | Автомиграция устаревшего YAML синтаксиса ESPHome (нативные правила: `api.services` ➔ `actions`, `clk_mode` ➔ `clk` и др.; локальное правило MCP: legacy `ota:` ➔ `- platform: esphome`) |
| 15 | `manage_automations(action, configuration, component_id, trigger, kind, automation, expected, apply, query, platform, board_id, refs, include_advanced, include_nested, host, port)` | `automations/parse`, `automations/get_available`, `automations/get_triggers`, `automations/get_actions`, `automations/get_conditions`, `automations/get_light_effects`, `automations/get_filters`, `automations/get_bodies`, `automations/upsert`, `automations/delete` | Управление AST автоматизаций ESPHome: парсинг (вкл. скан вложенных sub-entity триггеров при `include_nested=True`), каталоги и паспорта (`bodies`), предвалидация `ActionNode` (`action_id`, `params`) и точечный upsert/delete с `expected` |
| 16 | `search_components(action, query, category, platform, component_id, board_id, configuration, limit, offset, host, port)` | `components/get_components`, `components/get_component_bodies`, `components/get_categories`, `components/get_pin_registry_modes` | Каталог компонентов ESPHome (>940 записей): поиск, зависимости (I2C/SPI/UART), ограничения шин, паспорт компонента, категории, режимы пинов и список всех компонентов устройства (`action="device_components"`) |
| 17 | `manage_secrets(action, key, value, ssid, psk, overwrite, password, host, port)` | `config/get_secrets`, `config/set_secret`, `config/set_wifi_credentials` | Безопасное управление секретами (`secrets.yaml`): просмотр доступных ключей, атомарная запись секретов (с защитой `overwrite=False`), настройка Wi-Fi (`password` / алиас `psk`) |
| 18 | `manage_labels(action, label_id, name, color, host, port)` | `labels/list`, `labels/create`, `labels/update`, `labels/delete` | Управление глобальным каталогом меток (тегов): создание меток с HEX-цветом (`#rrggbb`), редактирование, просмотр каталога и каскадное удаление |
| 19 | `batch_manage_devices(action, configurations, label_ids, updates, host, port)` | `devices/archive_bulk`, `devices/delete_bulk`, `devices/set_labels_bulk` | Пакетные операции над устройствами: массовая архивация, массовое безвозвратное удаление и массовое назначение меток на группу устройств |
| 20 | `get_host_info(action, preferences, host, port)` | `config/version`, `config/serial_ports`, `config/get_preferences`, `config/set_preferences`, `subscribe_events` | Информация о хосте ESPHome: версии бэкенда/ESPHome Core, USB-Serial порты, настройки дашборда (`preferences`/`set_preferences`) и использование диска (`disk_usage` из `initial_state`) |
| 21 | `get_board_info(action, board_id, platform, variant, mcu, tag, query, limit, offset, host, port)` | `boards/get_boards`, `boards/get_board`, `boards/get_compatible_boards` | Каталог плат ESPHome: поиск по платформе, чипу (`variant`), MCU, тегам, пагинация (`offset`), полная распиновка и совместимость |
| 22 | `manage_build_jobs(action, configuration, job_id, status_filter, host, port)` | `firmware/get_jobs`, `firmware/get_job`, `firmware/cancel`, `firmware/clean`, `firmware/reset_build_env`, `firmware/prune_build_env`, `firmware/clear`, `firmware/clear_queued_update`, `firmware/analyze_memory` | Управление сборками: мониторинг задач, отмена, очистка кэша, сброс окружения, щадящая очистка (`prune_env`, ESPHome >= 2026.12.0), очистка истории задач (`clear`), сброс отложенных обновлений (`clear_queued`), профилирование памяти (`analyze_memory`) |

---

### Группа 4: Пакетные Операции Сборки, Архивация, Git-История, Кластерная Сборка, Безопасность и Версии (P2)

| # | Инструмент | API-команды | Описание |
|---|-----------|-------------|----------|
| 23 | `batch_compile_and_flash(configurations, action, port, force_local, bootloader, host, api_port)` | `firmware/compile_bulk`, `firmware/install_bulk` | Пакетная компиляция и/или OTA/Serial-прошивка группы устройств; поддерживает отложенные обновления (deferred install) для оффлайн-устройств, флаги `force_local` и `bootloader` |
| 24 | `get_firmware_binaries(configuration, action, file, save_path, include_metadata, host, port)` | `firmware/get_binaries`, `firmware/download_token` | Инспекция артефактов (`list` с размером в байтах, `md5` и `Last-Modified` при `include_metadata=True`), выпуск токенов с `md5` (`token`) и безопасное скачивание с проверкой MD5 (`download`) |
| 25 | `archive_devices(action, configuration, host, port)` | `devices/archive`, `devices/unarchive`, `devices/list_archived`, `devices/delete_archived` | Мягкое удаление устройств в архив (обратимо), восстановление и просмотр архива |
| 26 | `manage_device_labels(configuration, label_ids, host, port)` | `devices/set_labels` | Установка/удаление меток (тегов) одного конкретного устройства |
| 27 | `manage_version_history(action, configuration, sha, sha_compare, max_count, config_dir, host, port)` | `version_history/*` (+ fallback Git CLI) | История изменений конфигураций: нативный `version_history/*` (`list_versions`, `get_diff`, `get_version`, `list_deleted`, `restore`) с fallback на локальный Git CLI |
| 28 | `manage_remote_build(action, enabled, cleanup_ttl_seconds, hostname, target_port, pairing_key, peer_id, dashboard_id, pin_sha256, receiver_label, offloader_label, open_window, version_match_policy, include_local_in_pool, remote_builds_enabled, host, port)` | `remote_build/*`, `subscribe_events` | Управление распределенной кластерной компиляцией: настройки, `pairings` и `analyze_memory_supported`, Noise XX сопряжение, окно сопряжения (`set_pairing_window`), ротация identity (`rotate_identity`), политики планировщика (`set_offloader_settings`) и управление пирами |
| 29 | `authenticate_esphome(action, username, password, token, host, port)` | `auth/login`, `auth/logout`, `auth/refresh` | Аутентификация на защищенных ESPHome-серверах (`login`), отзыв токенов сессии (`logout`) и продление доступа (`refresh`); корректно отличает отключённую авторизацию (`requires_auth=false`) от неверного токена |
| 30 | `get_server_version()` | internal / SSOT | Получение информации о версии MCP-сервера (SemVer), протоколе, ресурсах и промптах |

---

### 📦 Контекстные ресурсы MCP (MCP Resources)

Сервер предоставляет языковым моделям и AI-ассистентам прямой доступ к контексту через URI протокола MCP без необходимости дополнительных вызовов инструментов:

| Ресурс (URI) | MIME-тип | Описание |
|---|:---:|---|
| `esphome://devices` | `application/json` | Актуальный живой реестр всех устройств ESPHome с их IP-адресами, статусом онлайн/офлайн (на основе `devices/get_states`), версиями прошивок, платформами и списком шаблонных URI (`resource_templates`). |

> **Примечание о шаблонных ресурсах:** согласно спецификации MCP, `resources/list` возвращает только статический ресурс `esphome://devices`. Три шаблонных URI (`esphome://configs/{configuration}`, `esphome://components/{component_id}`, `esphome://boards/{board_id}`) публикуются через `resources/templates/list` и дополнительно перечислены в описании и JSON-ответе `esphome://devices`.
| `esphome://configs/{configuration}` | `text/yaml` | Прямое чтение исходного YAML-кода конфигурации устройства для мгновенной передачи в контекст чата (`@esphome://configs/test.yaml`). |
| `esphome://components/{component_id}` | `application/json` | Детальный паспорт компонента (схема `config_entries`, требования к шинам I2C/SPI, поддерживаемые платформы). |
| `esphome://boards/{board_id}` | `application/json` | Спецификация платы микроконтроллера и аппаратная распиновка пинов GPIO (доступность, strapping, Flash). |

---

### 💬 Интерактивные стандартизированные промпты MCP (MCP Prompts)

Готовые шаблоны регламентов и чеклистов для автономного выполнения сложных инженерных задач:

| Промпт (Prompt) | Аргументы | Назначение |
|---|---|---|
| `new_device_wizard` | `board_id`, `device_name`, `friendly_name`, `components` | Пошаговый мастер проектирования нового устройства умного дома: аудит платы, проверка шин, генерация конфига, валидация и тестовая компиляция. |
| `troubleshoot_offline_device` | `configuration` (обязательный) | Регламент автономной диагностики оффлайн-узла: сетевой зонд (Ping/DNS/mDNS), анализ недавних коммитов Git, проверка дампов паники и откат прошивки. |
| `safe_firmware_upgrade` | `configuration` (обязательный), `target_port` | Чеклист безопасного обновления прошивки: контрольная точка отката, валидация синтаксиса, профилирование памяти, OTA-прошивка и пост-мониторинг запуска. |

---

### Форматы параметра `configuration`

Инструменты, принимающие `configuration`, работают исключительно через ESPHome API:

| Формат | Пример | Поведение |
|--------|--------|-----------|
| Имя файла/конфигурации | `mcp-test.yaml` | Передаётся напрямую в ESPHome API |
| Относительный с префиксом | `config/mcp-test.yaml` | Префикс `config/` обрезается автоматически |

---

## 🚀 Установка и Настройка

Сервер запускается напрямую из Python-виртуального окружения (venv) — без Docker.

### 1. Клонирование репозитория и установка

```bash
git clone https://github.com/farmerkz/ESPHomeLocalMCP.git
cd ESPHomeLocalMCP
bash setup.sh
```

Скрипт создаст папку `.venv/` и установит необходимые зависимости (`mcp`, `websockets`).

### 2. Обновление сервера

Для получения последней версии сервера выполните следующие команды в директории проекта:

```bash
cd ESPHomeLocalMCP

# 1. Получить изменения из репозитория
git pull

# 2. Обновить зависимости (если изменился requirements.txt)
.venv/bin/pip install -r requirements.txt
```

> **Примечание:** Файл `.env` с вашими настройками при обновлении **не затрагивается** — он внесён в `.gitignore`.

После обновления **перезапустите** AI-ассистент или перезагрузите конфигурацию MCP-серверов, чтобы изменения вступили в силу.

### 3. Конфигурация (.env)

Сервер позволяет задавать параметры подключения к ESPHome в файле `.env` в формате TOML.

Создайте файл `.env` на основе шаблона `.env.example`:

```bash
cp .env.example .env
```

Содержимое `.env` для локального подключения:
```toml
# Настройки подключения к ESPHome Device Builder API (формат TOML)
host = "192.168.1.50"
port = 6052
```

Содержимое `.env` для подключения через **Traefik / HTTPS** (reverse proxy):
```toml
host = "esphome.example.com"
port = 443
# ssl = true   # можно не указывать — автоматически определится по порту 443
```

#### Параметр `ssl`

| Значение | Протокол | Описание |
|----------|----------|----------|
| `true`   | `wss://` | Принудительно WebSocket Secure (для Traefik/HTTPS) |
| `false`  | `ws://`  | Принудительно plain WebSocket |
| *(не задан)* | авто | `wss://` для портов 443/8443, иначе `ws://` |

> **Примечание:** Если файл `.env` отсутствует или содержит синтаксические ошибки, сервер автоматически перейдет на `localhost` и порт `6052`.

### 4. Подключение в Cursor / VS Code (Cline / Copilot) / Claude Desktop

Добавьте следующую конфигурацию в настройки MCP-серверов вашего редактора:

```json
{
  "mcpServers": {
    "esphome-local": {
      "command": "/ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/.venv/bin/python",
      "args": [
        "-u",
        "/ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/server.py"
      ]
    }
  }
}
```

> **Важно:** Укажите абсолютный путь до проекта. Флаг `-u` (unbuffered output для Python) обязателен для корректной работы stdio транспорта протокола MCP.

### 5. Подключение в Gemini CLI

Для использования сервера с **Gemini CLI** зарегистрируйте его с помощью команды:

```bash
gemini mcp add esphome-local -- /ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/.venv/bin/python -u /ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/server.py
```

Либо добавьте конфигурацию в ваш файл `~/.gemini/config.json`:

```json
{
  "mcpServers": {
    "esphome-local": {
      "command": "/ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/.venv/bin/python",
      "args": [
        "-u",
        "/ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/server.py"
      ]
    }
  }
}
```

### 6. Подключение в Antigravity (mcp_config.json)

```json
{
  "mcpServers": {
    "esphome-local": {
      "command": "/ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/.venv/bin/python",
      "args": [
        "-u",
        "/ПОЛНЫЙ/ПУТЬ/К/ESPHomeLocalMCP/server.py"
      ]
    }
  }
}
```

---

## 🏗 Архитектура

- **Транспорт:** `stdio` (стандартный ввод-вывод) — стандарт для локальных MCP-серверов.
- **Фреймворк:** `mcp.server.fastmcp.FastMCP` (официальный Python SDK).
- **Окружение:** Python venv (`.venv/`), зависимости: `mcp`, `websockets`.
- **Конфигурация:** Библиотека `tomllib` (стандартная в Python 3.11+) для считывания параметров IP и порта из `.env` файла.
- **Связь с ESPHome:** Библиотека `websockets`. Запросы отправляются в виде JSON-совместимых сообщений протокола ESPHome Device Builder API (обёртка параметров в `args`, ожидание потока событий `output` и завершающего события `result`).
- **Нормализация путей:** Поддерживаются имена конфигураций (`test.yaml`, `devices/lights/desk.yaml`) и относительные пути с префиксом `config/` (префикс автоматически отбрасывается). Локальные файлы хоста не читаются.

## 📝 Логирование и отладка

Сервер настроен на перенаправление всех логов в `stderr` (`sys.stderr`), так как `stdout` зарезервирован исключительно для передачи MCP-протокола.

Для просмотра логов в реальном времени (при ручном запуске):
```bash
.venv/bin/python -u server.py 2>mcp_debug.log
```

## 🤖 Инструкции для AI-агентов и интеграция в проекты

Для эффективной работы AI-ассистентов (Cursor, Antigravity, VS Code Copilot, Claude Desktop, Windsurf, Aider) в самом репозитории сервера и в пользовательских проектах ESPHome подготовлены специализированные руководства:

- [**`AGENTS.md`**](AGENTS.md) — **Главные инструкции для AI-агентов в этом репозитории**: архитектура MCP-сервера, правила работы со `stdio`/`sys.stderr`, контракты WebSocket API и пайплайн релизов.
- [**`docs/ESPHOME_AGENT_GUIDE.md`**](docs/ESPHOME_AGENT_GUIDE.md) — **Инструкция для AI-агентов по работе с устройствами ESPHome**: Золотые правила разработки, 7 типовых сценариев (создание с нуля, AST-автоматизации, сборка, расшифровка сбоев, работа с секретами) и полный справочник 30 инструментов.
- [**`docs/USER_INTEGRATION_GUIDE.md`**](docs/USER_INTEGRATION_GUIDE.md) — **Руководство пользователя по интеграции**: Пошаговые примеры подключения файла инструкций к проектам для различных AI IDE (`AGENTS.md`, `.agents/rules/`, `.cursorrules`, `.cursor/rules/*.mdc`, `.github/copilot-instructions.md`, `CLAUDE.md`, `.windsurfrules`).

## 🗺 Дорожная карта развития (Roadmap)

Подробный план развития сервера, перечень задач по интеграции новых возможностей ESPHome Device Builder API и трекер статусов реализации доступны в файле [**`ROADMAP.md`**](ROADMAP.md).

## 🔖 Версионирование и релизы

Проект следует стандарту [Semantic Versioning 2.0.0](https://semver.org/lang/ru/) и ведет журнал изменений в [**`CHANGELOG.md`**](CHANGELOG.md).

Для повышения версии проекта используется встроенный скрипт:

```bash
# Повышение patch-версии (1.0.0 -> 1.0.1)
.venv/bin/python3 scripts/bump_version.py patch

# Повышение minor-версии (1.0.0 -> 1.1.0)
.venv/bin/python3 scripts/bump_version.py minor

# Просмотр изменений без применения (dry-run)
.venv/bin/python3 scripts/bump_version.py patch --dry-run
```

## 📦 Зависимости

Зависимости перечислены в `requirements.txt`:
- `mcp` — официальный Python SDK для Model Context Protocol
- `websockets` — асинхронная работа с WebSocket-соединениями
- `tomllib` / `tomli` — модуль для парсинга TOML конфигураций из `.env`


