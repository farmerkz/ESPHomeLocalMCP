# 🗺 Дорожная карта развития (Roadmap) — ESPHome Local MCP Server

Этот документ содержит структурированный перечень рекомендаций и задач по развитию MCP-сервера для интеграции с **ESPHome Device Builder API**. Формат оптимизирован как для разработчиков, так и для автономной работы AI-агентов (Cursor, Copilot, Antigravity, Claude Desktop, Gemini CLI).

> **Справочная документация:** [ESPHome Device Builder API Reference](https://github.com/esphome/device-builder/blob/main/docs/API.md)

---

## 📊 Текущее состояние

- **Реализовано возможностей:** 30 инструментов + 4 динамических ресурса + 3 интерактивных промпта (актуализировано под ESPHome `2026.12` / Device Builder `1.30.2`).
- **Базовый стек:** Python 3.11+, FastMCP, websockets, `.env` (TOML-конфигурация).
- **Завершенные фазы и программы:**
  - **Фаза 1 (P0):** Валидация YAML, компиляция, гибкие порты OTA/Serial, параметры `force_local`/`bootloader`, шаблоны плат, онлайн/офлайн переименование, расширенные фильтры плат и управление задачами.
  - **Фаза 2 (P1):** Автомиграция синтаксиса, каталог >940 компонентов и шин, безопасные секреты (`secrets.yaml`), Serial-порты хоста, метки и пакетные операции.
  - **Фаза 3 (P2):** Сетевая диагностика (`troubleshoot_device`), Git-версионирование (`manage_version_history`), AST автоматизаций (`manage_automations`), экспорт артефактов (`get_firmware_binaries`), кластерная компиляция (`manage_remote_build`).
  - **Фаза 4 (MCP Native):** Динамические ресурсы (`esphome://devices`, `esphome://configs/{configuration}`, `esphome://components/{component_id}`, `esphome://boards/{board_id}`) и интерактивные промпты (`new_device_wizard`, `troubleshoot_offline_device`, `safe_firmware_upgrade`).
  - **Фаза 5.1 (Hardware Intelligence, v1.16.0):** Аппаратный аудит распиновки GPIO (`validate_hardware_pinout`), проверка SPI Flash, Input-only, Strapping пинов, повторных назначений и коллизий адресов I2C шины.
  - **Фаза 5.3 (Canary Deployment & Auto-Rollback, v1.17.0):** Безопасная Canary OTA-прошивка (`flash_canary_ota`) со сторожевым мониторингом запуска (Canary Watchdog) и автоматическим откатом при Guru Meditation / Bootloop / Safe Mode.
  - **Программа актуализации API (2026.10–2026.12):** Полностью завершены **Этап 1** (v1.12.1), **Этап 2** (v1.13.0), **Этап 3** (v1.14.0), **Этап 4** (v1.18.0) и **Этап 5** (v1.19.0 — `files/*`, `firmware/prune_build_env`, `disk_usage`, `md5`, `load_error`/`devices/`, `pairings.analyze_memory_supported`, `no_compatible_peer`, CAS `edit`/`with_hash`, фильтры логов и фикс `set_wifi_credentials`).

---

## 📋 Инструкция для AI-агентов по выполнению задач

1. Перед началом работы над пунктом изучите спецификацию соответствующей команды в [ESPHome API.md](https://raw.githubusercontent.com/esphome/device-builder/main/docs/API.md).
2. Соблюдайте критические правила разработки из [`AGENTS.md`](AGENTS.md):
   - Все логи только в `sys.stderr` (никаких `print()` в stdout).
   - Корректная обработка событий `output`/`result` в потоковых командах.
   - Поддержка параметров `host` и `port` во всех инструментах.
   - Нормализация параметра `configuration` через `resolve_configuration`.
3. После реализации функционала:
   - Добавьте/обновите тесты в [`test/test_mcp_server.py`](test/test_mcp_server.py).
   - Запустите тесты: `.venv/bin/python3 test/test_mcp_server.py`.
   - Актуализируйте документацию в [`README.md`](README.md) и [`AGENTS.md`](AGENTS.md).
   - **Отметьте выполненный пункт зеленым чекбоксом `[x] ✅` в этом файле (`ROADMAP.md`).**

---

## 🎯 Фаза 1: Устранение критических ограничений и доработка существующих инструментов (P0)

Задачи по повышению отказоустойчивости, безопасности и расширению параметров базовых инструментов.

### 1.1. Сквозная сессионная аутентификация (Token / Bearer Auth)

> [!NOTE]
> **Статус:** Команды управления сессиями (`login`, `logout`, `refresh`) полностью реализованы в инструменте `authenticate_esphome` в рамках Этапа 3 (v1.14.0). Сквозная авто-подстановка токена из `.env` при фоновом подключении ко всем инструментам может быть добавлена при возникновении практической потребности.

- [ ] **1.1.1. Поддержка сохранения токена в `.env` и авто-авторизации в middleware**
  - **Команды API:** `auth/login`, `ServerInfoMessage` (`requires_auth: true`).
  - **Описание:** Сейчас при `requires_auth: true` на защищенном сервере инструменты требуют явного вызова `authenticate_esphome`. Можно реализовать прозрачную авто-авторизацию: чтение токена или логина/пароля из `.env` и автоматический вызов `auth/login` при установлении каждого соединения.
  - **Критерий приемки:** Все 30 инструментов прозрачно выполняют запросы к защищенному серверу без предварительного ручного логина.
- [x] ✅ **1.1.2. Добавление команд управления сессией**
  - **Команды API:** `auth/logout`, `auth/refresh`.
  - **Инструмент:** `authenticate_esphome(action="logout"|"refresh")`.
  - **Описание:** Реализован отзыв токена (`auth/logout`) и продление времени жизни токена (`auth/refresh`) в рамках инструмента `authenticate_esphome` (версия 1.14.0).

---

### 1.2. Расширение параметров прошивки и компиляции
- [x] ✅ **1.2.1. Гибкий выбор целевого порта/адреса для прошивки**
  - **Команды API:** `firmware/upload`, `firmware/install`.
  - **Инструменты:** `flash_ota`, `compile_and_flash`.
  - **Описание:** Сейчас параметр `port="OTA"` зашит жестко. Добавить возможность передачи:
    - `"OTA"` (по умолчанию)
    - Конкретный IP-адрес или hostname (например `"192.168.1.105"`)
    - Путь к serial-порту (например `"/dev/ttyUSB0"`, `"COM3"`).
  - **Критерий приемки:** Агент может прошить устройство по явному IP или через USB/Serial.
- [x] ✅ **1.2.2. Поддержка параметров `bootloader` и `force_local`**
  - **Команды API:** `firmware/upload` (`bootloader?: bool`), `firmware/install` (`force_local?: bool`, `bootloader?: bool`).
  - **Инструменты:** `flash_ota`, `compile_and_flash`, `compile_firmware`, `batch_compile_and_flash`.
  - **Описание:** Добавить опциональный флаг `bootloader=True` (прошивка bootloader-образа) и `force_local=True` (принудительная сборка локально без offloading).

---

### 1.3. Расширение управления конфигурациями (`manage_device_config`)
- [x] ✅ **1.3.1. Создание устройств по шаблону платы и интеграция с secrets**
  - **Команда API:** `devices/create`.
  - **Описание:** Расширить `manage_device_config(action="create")`:
    - Поддержка параметров `board_id` (генерация конфига из шаблона платы), `friendly_name`, `ssid`, `psk`.
    - При передаче `ssid`/`psk` API сохраняет учетные данные в `secrets.yaml` и использует `!secret wifi_ssid`.
  - **Критерий приемки:** Возможность создать устройство без ручной передачи полного YAML, указав только `name` и `board_id`.
- [x] ✅ **1.3.2. Поддержка онлайн двухшагового переименования**
  - **Команда API:** `devices/rename`.
  - **Описание:** Добавить параметр `config_only: bool = True` (по умолчанию офлайн-переименование файла). При `config_only=False` запускать двухшаговую цепочку: сборка нового конфига → OTA-прошивка старого адреса → атомарная смена файлов при успехе.

---

### 1.4. Расширение каталога плат и управления задачами сборки
- [x] ✅ **1.4.1. Дополнительные фильтры плат в `get_board_info`**
  - **Команда API:** `boards/get_boards`.
  - **Описание:** Добавить фильтры `variant` (esp32c3, esp32s3 и т.д.), `mcu` (rp2040/rp2350), `tag`, `offset`.
  - **Критерий приемки:** Агент может запросить платы по чипу (например `variant="esp32c6"`).
- [x] ✅ **1.4.2. Очистка завершенных задач и отмена отложенных обновлений**
  - **Команды API:** `firmware/clear` (`status?`), `firmware/clear_queued_update` (`configuration`).
  - **Инструмент:** `manage_build_jobs`.
  - **Описание:** Добавить в `manage_build_jobs` действия `action="clear"` (очистка истории задач) и `action="clear_queued"` (сброс staged offline update).

---

## 🚀 Фаза 2: Новые инструменты для генерации, миграции и конфигурации (P1)

Задачи по внедрению инструментов, упрощающих написание конфигураций и автоматизацию миграций.

### 2.1. Автоматическая миграция устаревшего YAML синтаксиса
- [x] ✅ **2.1.1. Новый инструмент `migrate_device_config`**
  - **Команда API:** `editor/migrate_config` (`{content}`).
  - **Описание:** Инструмент отправляет YAML-конфигурацию в API и получает дифференциальный патч (`YamlDiff`) с автоматической заменой устаревших директив (`services:` → `actions:`, `clk_mode` → `clk`, `rgb_order` → `channel_colors`, `rp2040:` → `rp2:` и др.).
  - **Критерий приемки:** Агент может в один шаг обновить синтаксис устаревшего YAML до актуальной версии ESPHome.

---

### 2.2. Каталог и схема компонентов ESPHome (`components/*`)
- [x] ✅ **2.2.1. Новый инструмент `search_components` / `get_component_schema`**
  - **Команды API:** `components/get_categories`, `components/get_components`, `components/get_component_bodies`, `components/get_pin_registry_modes`.
  - **Описание:** Предоставить агенту доступ к каталогу из >940 компонентов ESPHome:
    - Поиск компонентов по платформе, плате, категории и предоставляемым сервисам (`provides`).
    - Получение точной схемы настроек компонента (`config_entries`), типов полей и ограничений шин (`bus_constraints` для I2C/SPI/UART).
  - **Критерий приемки:** Агент может точно узнать схему любого сенсора/интеграции без риска галлюцинаций параметров.

---

### 2.3. Управление секретами, Wi-Fi и Serial-портами хоста (`config/*`)
- [x] ✅ **2.3.1. Новый инструмент `manage_secrets`**
  - **Команды API:** `config/get_secrets`, `config/set_secret`, `config/set_wifi_credentials`.
  - **Описание:**
    - Чтение списка ключей секретов (без раскрытия приватных данных при get_secrets).
    - Атомарная запись нового секрета в `secrets.yaml`.
    - Быстрая установка Wi-Fi реквизитов (`wifi_ssid` / `wifi_password`).
  - **Критерий приемки:** Агент может безопасно конфигурировать `secrets.yaml` через API.
- [x] ✅ **2.3.2. Новый инструмент `get_host_info` / `list_serial_ports`**
  - **Команды API:** `config/version`, `config/serial_ports`.
  - **Описание:** Получение версий сервера ESPHome/бэкенда и списка подключенных USB-Serial адаптеров (с VID/PID и описанием чипов).

---

### 2.4. Глобальный справочник меток и пакетные операции
- [x] ✅ **2.4.1. Управление справочником меток (`labels/*`)**
  - **Команды API:** `labels/list`, `labels/create`, `labels/update`, `labels/delete`.
  - **Описание:** CRUD-операции над глобальным каталогом меток (создание метки с именем и `#rrggbb` цветом, переименование, удаление с каскадной очисткой устройств).
- [x] ✅ **2.4.2. Пакетные операции над устройствами**
  - **Команды API:** `devices/delete_bulk`, `devices/archive_bulk`, `devices/set_labels_bulk`.
  - **Описание:** Поддержка массового удаления, массовой архивации и массового назначения меток.

---

## 🔮 Фаза 3: Расширенные возможности, диагностика и Git-версионирование (P2)

Глубокая сетевая диагностика, работа с историей изменений и расширенным инструментарием.

### 3.1. Диагностика сети и доступности устройств
- [x] ✅ **3.1.1. Новый инструмент `troubleshoot_device`**
  - **Команды API:** `devices/troubleshoot`, `devices/get_states`.
  - **Описание:** Глубокая диагностика доступности оффлайн-устройства: одновременная проверка ICMP-пинга, DNS-резолвинга, mDNS/Zeroconf кэша и поиск сетевых аномалий.
  - **Критерий приемки:** Агент может детально ответить пользователю, почему устройство недоступно (проблема mDNS, DNS или потеря IP).

---

### 3.2. История версий конфигураций (Git Version History)
- [x] ✅ **3.2.1. Новый инструмент `manage_version_history`**
  - **Команды / Реализация:** Интеграция с Git-репозиторием конфигураций (`log`, `diff`, `show`, `deleted`, `restore`).
  - **Описание:**
    - Просмотр истории Git-коммитов по конфигурационному файлу или всему каталогу.
    - Просмотр изменений (`diff`) между ревизиями или рабочей копией.
    - Чтение архивного содержимого на выбранном коммите (`sha`).
    - Поиск ранее удаленных конфигураций устройств.
    - Безопасное восстановление и откат файлов на выбранный коммит (`sha`) через API ESPHome.
  - **Критерий приемки:** Агент может просмотреть историю правок YAML и откатить ошибочное изменение.

---

### 3.3. Визуальный редактор и AST автоматизаций (`automations/*`)
- [x] ✅ **3.3.1. Инструменты работы с AST автоматизаций (`manage_automations`)**
  - **Команды API:** `automations/parse`, `automations/upsert`, `automations/delete`, `automations/get_available`, `automations/get_triggers`, `automations/get_actions`, `automations/get_conditions`.
  - **Описание:** Предоставление агенту интерфейса для чтения, валидации и точечной модификации блоков `on_*`, `interval`, `script` и эффектов подсветки без нарушения форматирования файла.

---

### 3.4. Экспорт артефактов прошивки
- [x] ✅ **3.4.1. Новый инструмент `get_firmware_binaries`**
  - **Команды API:** `firmware/get_binaries`, `firmware/download_token`.
  - **Описание:** Получение списка скомпилированных артефактов (`firmware.bin`, `factory.bin`, `firmware.elf`) и генерация токена для скачивания бинарников через HTTP.

---

### 3.5. Кластерная сборка (Remote Build / Offloading)
- [x] ✅ **3.5.1. Управление узлами распределенной сборки (`manage_remote_build`)**
  - **Команды API:** `remote_build/get_settings`, `remote_build/set_settings`, `remote_build/preview_pair`, `remote_build/request_pair`, `remote_build/unpair`, `remote_build/approve_peer`, `remote_build/remove_peer`.
  - **Описание:** Мониторинг и управление сопряжением с удаленными серверами компиляции.

---

## 🚀 Фаза 4: Расширение возможностей протокола MCP (Prompts & Resources)

Задачи по интеграции специфических возможностей протокола Model Context Protocol для оптимизации работы с контекстом и стандартизации сценариев AI-агентов.

### 4.1. Динамические ресурсы MCP (Context Resources)
- [x] ✅ **4.1.1. Ресурс реестра устройств (`esphome://devices`)**
  - **Описание:** Предоставление живого реестра устройств, IP-адресов, версий и статусов онлайн/офлайн как ресурса MCP для мгновенного считывания контекста моделью без вызова инструментов.
- [x] ✅ **4.1.2. Ресурс прямого чтения конфигураций (`esphome://configs/{configuration}`)**
  - **Описание:** Чтение YAML-конфигураций устройств как URI-ресурсов для контекстного анализа в Cursor/Antigravity (`@esphome://configs/...`).
- [x] ✅ **4.1.3. Ресурсы каталога компонентов и плат (`esphome://components/{id}`, `esphome://boards/{id}`)**
  - **Описание:** Предоставление документации и распиновки компонентов/плат в виде статических/кешированных ресурсов.

---

### 4.2. Интерактивные промпты MCP (Prompt Templates)
- [x] ✅ **4.2.1. Мастер создания устройств (`prompt:new_device_wizard`)**
  - **Описание:** Готовый интерактивный промпт для пошагового проектирования устройства: выбор платы, датчиков, шин I2C/SPI, конфигурации Wi-Fi и валидации.
- [x] ✅ **4.2.2. Промпт глубокой диагностики (`prompt:troubleshoot_offline_device`)**
  - **Описание:** Стандартизированный чеклист автономной диагностики проблем сетевой доступности (DNS ➔ mDNS ➔ ICMP ➔ логи).
- [x] ✅ **4.2.3. Промпт безопасного обновления прошивки (`prompt:safe_firmware_upgrade`)**
  - **Описание:** Сценарий обновления с предварительным созданием Git-точки восстановления, компиляцией, прошивкой и верификацией логов запуска.

---

## ⚡ Фаза 5: Аппаратный аудит и профилирование памяти (Hardware & Memory Intelligence)

Задачи по предотвращению аппаратных ошибок распиновки и оптимизации микроконтроллерных ресурсов.

### 5.1. Валидация аппаратных конфликтов распиновки
- [x] ✅ **5.1.1. Новый инструмент `validate_hardware_pinout`**
  - **Инструмент:** `validate_hardware_pinout(configuration?, content?, host?, port?)` (реализован в v1.16.0).
  - **Описание:** Интеллектуальный статический и аппаратный анализ YAML-конфигурации на предмет аппаратных конфликтов:
    - Попытка использования зарезервированных пинов встроенной SPI Flash (GPIO6-GPIO11 на ESP32/ESP8266, GPIO12-17 на C3, GPIO26-32 на S3) — вердикт FATAL.
    - Использование пинов только для чтения (Input-only GPIO34-39 на ESP32) в качестве выходов/ШИМ/I2C — вердикт FATAL.
    - Повторное использование одного и того же GPIO несколькими компонентами схемы — вердикт FATAL.
    - Проверка совпадения адресов I2C на одной шине (коллизии адресов) — вердикт FATAL.
    - Конфликты Strapping-пинов при старте (GPIO0, GPIO2, GPIO12, GPIO15) и конфликты ADC2 с Wi-Fi — вердикт WARNINGS.
    - Интеграция с базой распиновок ESPHome `boards/get_board` для извлечения аппаратных примечаний и ограничений.

---

### 5.2. Профилирование памяти и размера прошивки
- [x] ✅ **5.2.1. Профилирование памяти и размера прошивки (`manage_build_jobs(action="analyze_memory")`)**
  - **Команда API:** `firmware/analyze_memory` (`{configuration}`).
  - **Инструмент:** `manage_build_jobs(action="analyze_memory")`.
  - **Описание:** Анализ скомпилированных артефактов и профилирование расхода памяти микроконтроллера через нативный вызов API ESPHome:
    - Детализация по компонентам и библиотекам прошивки.
    - Распределение по секциям памяти (Flash/RAM, `.text`, `.rodata`, `.data`, `.bss`).
    - Форматированный Markdown-отчёт с байтами и процентным соотношением (реализовано в версии 1.13.0).

---

### 5.3. Безопасная Canary OTA-прошивка с автоматическим откатом
- [x] ✅ **5.3.1. Реализация сценария отката прошивки при Bootloop**
  - **Инструмент:** `flash_canary_ota(configuration, port?, compile_first?, monitor_seconds?, auto_rollback?, force_local?, bootloader?, host?, api_port?)` (реализован в v1.17.0).
  - **Описание:** Двухэтапная безопасная Canary-прошивка:
    - Снятие контрольного снимка (Baseline Snapshot) через `devices/get_config` до отправки новой версии.
    - Контролируемая сборка (`firmware/compile`) и OTA-загрузка (`firmware/upload`).
    - Сторожевой мониторинг первого запуска микроконтроллера (Canary Watchdog) через `devices/logs` с фильтрацией шума (`no_states=True`).
    - Детекция фатальных аппаратных аварий ядра (Guru Meditation, Backtrace, abort(), assert failed, WDT Reset, Bootloop >2 рестартов, Safe Mode).
    - Автоматический экстренный откат (Auto-Rollback) конфигурации из снимка, сборка и OTA-прошивка в окно Safe Mode при аварии.
    - Автоматическая расшифровка дампов паники `Backtrace` через `decode_crash_backtrace`.

---

## 🌐 Фаза 6: Многоузловая инфраструктура и событийная шина (Multi-Instance & Event Bus)

Задачи по масштабированию сервера на распределенные инфраструктуры умного дома.

### 6.1. Мульти-серверные профили подключения
- [ ] **6.1.1. Новый инструмент `manage_server_profiles`**
  - **Описание:** Поддержка нескольких экземпляров ESPHome (например, Home Assistant Addon `192.168.1.10:6052`, локальный Docker `localhost:6052`, тестовый стенд `10.0.0.5:6052`) с динамическим переключением активного хоста.

---

### 6.2. Фоновый мониторинг глобальных событий
- [ ] **6.2.1. Инструмент подписки на шину событий (`subscribe_events`)**
  - **Команда API:** `subscribe_events`.
  - **Описание:** Подписка на шину событий ESPHome: появление новых устройств в сети (mDNS discovery), изменение статусов компиляций и онлайн-статусов узлов в реальном времени.

---

## 📦 Фаза 7: Экосистема, дистрибуция и CI/CD

Задачи по упрощению установки и интеграции в рабочие процессы разработчиков.

### 7.1. Пакетная публикация и контейнеризация
- [ ] **7.1.1. Публикация пакета в PyPI (`uvx` / `pipx`)**
  - **Описание:** Обеспечение возможности запуска MCP-сервера без ручного клонирования репозитория: `uvx esphome-local-mcp`.
- [ ] **7.1.2. Официальный Docker-образ**
  - **Описание:** Легковесный OCI/Docker контейнер с автоматической сборкой через GitHub Actions.

---

## 🔄 Актуализация API: Синхронизация с ESPHome Device Builder API (2026.10)

Программа поэтапной доработки сервера на основе ревизии официальной спецификации API Device Builder. Каждый этап выполняется строго последовательно после полного завершения и тестирования предыдущего.

### 🎯 Этап 1: Исправление критических несоответствий и багов интеграции (P0)

- [x] ✅ **1.1. Перевод `manage_version_history` на нативные WebSocket-команды**
  - **Команды API:** `version_history/list_versions`, `version_history/get_version`, `version_history/get_diff`, `version_history/list_deleted`, `version_history/restore`.
  - **Описание:** Замена локальных вызовов CLI `git` (через `subprocess.run`) на удаленные WebSocket-команды ESPHome API с сохранением надежного Git fallback. Обеспечивает полную работоспособность при подключении к удаленным хостам (Home Assistant OS, Docker) и локальным dev-окружениям.
  - **Критерий приемки:** Просмотр истории версий, diff, содержимого и откат конфигурации работают через нативный API ESPHome.
- [x] ✅ **1.2. Корректировка сигнатур и параметров в `manage_remote_build`**
  - **Команды API:** `remote_build/approve_peer`, `remote_build/remove_peer`, `remote_build/unpair`, `remote_build/request_pair`, `remote_build/get_identity`.
  - **Описание:** 
    - Добавлены параметры `dashboard_id`, `pin_sha256`, `receiver_label`, `offloader_label`, действие `get_identity`.
    - В команды `approve_peer` и `remove_peer` передается `dashboard_id` (с fallback на `peer_id`).
    - В команду `unpair` передается `pin_sha256` (с fallback на `peer_id`).
    - В `request_pair` передается полный набор полей, а при отсутствии `pin_sha256` он автоматически запрашивается через `preview_pair`.
  - **Критерий приемки:** Команды одобрения, удаления пиров и сопряжения полностью соответствуют официальному протоколу API.
- [x] ✅ **1.3. Исправление получения паспорта компонента в `search_components`**
  - **Команда API:** `components/get_component_bodies`.
  - **Описание:** В действии `action="get"` реализован запрос полной схемы компонента через `components/get_component_bodies` с выводом параметров `config_entries` (типы, дефолты, обязательность, флаги).
  - **Критерий приемки:** Агент получает полное тело компонента с детальной схемой параметров.
- [x] ✅ **1.4. Нативное атомарное применение AST в `manage_automations`**
  - **Команды API:** `automations/upsert`, `automations/delete`.
  - **Описание:** При `apply=True` передается `save: true` и параметр оптимистичной блокировки `expected` напрямую в API ESPHome без промежуточных вызовов и наложения текстового diff.
  - **Критерий приемки:** Автоматизации сохраняются атомарно на стороне сервера ESPHome.

---

### 🚀 Этап 2: Расширение ключевых инструментов и новые параметры (P1)

- [x] ✅ **2.1. Получение ключей шифрования в `manage_device_config`**
  - **Команда API:** `devices/get_encryption_key` (`{configuration}`).
  - **Описание:** Добавлено действие `action="key"` для получения Native API / OTA ключа шифрования устройства.
- [x] ✅ **2.2. Анализ расхода памяти в `manage_build_jobs`**
  - **Команда API:** `firmware/analyze_memory` (`{configuration}`).
  - **Описание:** Добавлено действие `action="analyze_memory"` для компиляции и профилирования расхода RAM/Flash по компонентам.
- [x] ✅ **2.3. Прямое добавление компонентов в `manage_device_config`**
  - **Команда API:** `devices/add_component` (`{configuration, component_id, fields?, sub_entities?, yaml?}`).
  - **Описание:** Добавлено действие `action="add_component"` с поддержкой dry-run предпросмотра (`apply=False`) и атомарного сохранения (`apply=True`).
- [x] ✅ **2.4. Поддержка параметров безопасности и оптимистичной блокировки**
  - **Команды API:** `devices/update_config` (`expected`), `config/set_secret` (`overwrite`), `devices/logs` (`no_states`).
  - **Описание:** Поддержаны Compare-and-Swap защита от перезаписи при сохранении YAML (`expected`), явный запрет перезаписи секретов (`overwrite`), и подавление шума состояний в логах (`no_states`).
- [x] ✅ **2.5. Расширение каталогов автоматизаций в `manage_automations`**
  - **Команды API:** `automations/get_light_effects`, `automations/get_filters`, `automations/get_bodies`.
  - **Описание:** Добавлены действия `light_effects`, `filters` и `docs` (детальные паспорта и схемы параметров триггеров/действий/условий/эффектов).

---

### 🔮 Этап 3: Платформенные возможности, профили и метаданные (P2)

- [x] ✅ **3.1. Управление метаданными sidecar JSON (`devices/update`)**
  - **Команда API:** `devices/update` (`{configuration, friendly_name?, comment?, board_id?}`).
  - **Описание:** Обновление дружественного имени, комментария и платы без перезаписи и компиляции YAML-конфигурации через `manage_device_config(action="metadata")`.
- [x] ✅ **3.2. Настройки дашборда в `get_host_info`**
  - **Команды API:** `config/get_preferences`, `config/set_preferences`.
  - **Описание:** Чтение и управление глобальными настройками (тема, режим отображения, version_history_enabled, раскладки редакторов) через `action="preferences"` и `action="set_preferences"`.
- [x] ✅ **3.3. Управление сессиями авторизации в `authenticate_esphome`**
  - **Команды API:** `auth/logout`, `auth/refresh`.
  - **Описание:** Отзыв токенов сессии (`action="logout"`) и продление срока действия (`action="refresh"`).
- [x] ✅ **3.4. Расширенные команды кластерной сборки в `manage_remote_build`**
  - **Команды API:** `remote_build/set_pairing_window`, `remote_build/get_identity`, `remote_build/rotate_identity`, `remote_build/set_offloader_settings`, `remote_build/set_pairing_enabled`.
  - **Описание:** Полное управление жизненным циклом и политиками сопряжения кластера, открытие окон сопряжения, ротация Noise XX ключей и настройка offloader.
- [x] ✅ **3.5. Интеграция обнаружения устройств в `manage_device_config`**
  - **Команды API:** `devices/import`, `devices/ignore`.
  - **Описание:** Принятие/импорт обнаруженных в сети устройств (`action="import"`) и управление их видимостью (`action="ignore"`).

---

### 🛡️ Этап 4: Свежие обновления спецификации API (2026.10 — Signed OTA, Friendly Name & Device Components)

- [x] ✅ **4.1. Точечное обновление отображаемого имени в YAML (`devices/edit_friendly_name`)**
  - **Команда API:** `devices/edit_friendly_name` (`{configuration, new_friendly_name}`).
  - **Описание:** Реализовано действие `manage_device_config(action="edit_friendly_name")` для перезаписи `esphome.friendly_name` непосредственно в YAML-файле без запуска задач сборки и прошивки.
- [x] ✅ **4.2. Атомарное обновление `new_friendly_name` при переименовании (`devices/rename`)**
  - **Команда API:** `devices/rename` (`{configuration, new_name, config_only?, new_friendly_name?}`).
  - **Описание:** Поддержка опционального аргумента `new_friendly_name` при переименовании устройства через `manage_device_config(action="rename")`.
- [x] ✅ **4.3. Аппаратная защита прошивки с цифровой подписью (Signed OTA Verification Safety)**
  - **Поля API:** `Device.runtime_state.ota_signed`, `Device.ota_signing_key`.
  - **Описание:** Пре-чек безопасности в `flash_ota`, `compile_and_flash` и `flash_canary_ota` (`evaluate_signed_ota_safety`), блокирующий отправку неподписанного OTA-образа на микроконтроллер с активным `ota_signed=True` и направляющий прошивку на USB/Serial или добавление `signing_key`.
- [x] ✅ **4.4. Инспекция компонентов конфигурации устройства (`get_config_components`)**
  - **Команды API:** `devices/list` (`component_ids`, `loaded_platforms`, `loaded_integrations`), `devices/get_config`, `components/get_component_bodies`.
  - **Описание:** Реализовано действие `search_components(action="device_components", configuration=...)` с парсером `extract_yaml_component_ids` и обогащением из каталога компонентов.

---

### 🌐 Этап 5: Актуализация API 2026.12 / Device Builder 1.30.2 (v1.19.0)

- [x] ✅ **5.1. Управление package-YAML файлами (`files/*`)**
  - **Инструмент:** `manage_package_files` (Инструмент №29; `get_server_version` стал №30).
  - **Команды API:** `files/list_packages`, `files/create`, `files/delete`, `files/rename`, `files/usage`, `files/dependencies`.
- [x] ✅ **5.2. Щадящая очистка сборочного окружения (`firmware/prune_build_env`)**
  - **Инструмент:** `manage_build_jobs(action="prune_env")`.
- [x] ✅ **5.3. Контрольная сумма `md5` при скачивании бинарников**
  - **Инструмент:** `get_firmware_binaries(action="token"|"download")` — вывод `md5`, `asyncio.to_thread`, `os.path.basename` и проверка целостности до записи на диск.
- [x] ✅ **5.4. Поддержка подпапок `devices/` и поля `Device.load_error`**
  - **Инструменты/ресурсы:** `resolve_configuration`, `list_devices`, `esphome://devices`, `archive_devices`, `manage_device_labels`.
- [x] ✅ **5.5. Мониторинг диска (`disk_usage`) и метаданные offloader (`analyze_memory_supported`, `no_compatible_peer`)**
  - **Инструменты:** `get_host_info(action="disk_usage")`, `manage_remote_build(action="get_settings")`, `format_ws_error`.
- [x] ✅ **5.6. Точечный CAS-редактор YAML, фильтры логов и багфиксы**
  - **Изменения:** `manage_device_config(with_hash, expected_hash, action="edit")`, `stream_device_logs(level, tags, max_lines)`, `load_env_config` (`ssl = false`), `config/set_wifi_credentials` (`password` + алиас `psk`), обработка ошибок в `firmware/follow_job` и исправленные встроенные промпты.

---

## 📈 Журнал обновлений дорожной карты

| Дата | Версия | Описание изменений |
| **2026-12-31** | `1.19.0` | **Завершен Этап 5 актуализации API (2026.12 / Device Builder 1.30.2):** добавлен инструмент `manage_package_files` (`files/*`), `manage_build_jobs(action="prune_env")`, `get_host_info(action="disk_usage")`, верификация `md5` в `get_firmware_binaries`, поддержка `devices/` и `Device.load_error`, отображение `pairings`/`analyze_memory_supported` в `manage_remote_build`, обработка `no_compatible_peer`, `with_hash`/`expected_hash`/`action="edit"` в `manage_device_config`, фильтры `level`/`tags`/`max_lines` в `stream_device_logs`. Исправлены `ssl = false`, `config/set_wifi_credentials` (`password`), пропущенные `resolve_configuration`, зависание в `follow_job`, промпты и документация. |
| **2026-10-26** | `1.18.0` | **Завершен Этап 4 актуализации API (2026.10):** реализованы `manage_device_config(action="edit_friendly_name")` (`devices/edit_friendly_name`), параметр `new_friendly_name` в `devices/rename`, пре-чек безопасности цифровой подписи прошивки `Signed OTA` (`ota_signed` / `ota_signing_key`) в `flash_ota`, `compile_and_flash`, `flash_canary_ota` и `list_devices`, а также инспекция компонентов устройства `search_components(action="device_components")`. Исправлена локальная валидация `refs` в `manage_automations(action="docs")`. Добавлены новые модульные и интеграционные тесты. |
| **2026-10-02** | `1.17.0` | **Завершена Фаза 5.3 (Canary OTA & Auto-Rollback):** реализован инструмент `flash_canary_ota` (Инструмент №29) для двухэтапной безопасной Canary-прошивки с baseline-снимком, сторожевым мониторингом запуска (Canary Watchdog), авто-детекцией паники ядра/WDT/бутлупа и экстренным авто-откатом (Auto-Rollback) прошивки через технологическое окно Safe Mode. Добавлены unit и интеграционные тесты. |
| **2026-10-02** | `1.16.0` | **Завершена Фаза 5.1 (Hardware Intelligence):** реализован инструмент `validate_hardware_pinout` (Инструмент №28) для интеллектуального статического и аппаратного аудита GPIO (SPI Flash, Input-only, повторные назначения, коллизии адресов I2C, Strapping/ADC2 пины). Добавлены тесты. |
| **2026-10-02** | `1.15.0` | **Завершена Фаза 4 (MCP Resources & Prompts):** реализованы контекстные динамические ресурсы протокола MCP (`esphome://devices`, `esphome://configs/{configuration}`, `esphome://components/{component_id}`, `esphome://boards/{board_id}`) и интерактивные стандартизированные промпты (`new_device_wizard`, `troubleshoot_offline_device`, `safe_firmware_upgrade`). Тестовый комплекс расширен. |
| **2026-10-02** | `1.14.0` | **Ревизия дорожной карты:** закрыты пункты 1.1.2 (управление сессиями `logout`/`refresh` через `authenticate_esphome`) и 5.2.1 (профилирование памяти через `manage_build_jobs(action="analyze_memory")`). Актуализирован статус сквозной авторизации (1.1.1). Покрытие возможностей ESPHome Device Builder API достигло ~98%. |
| **2026-10-02** | `1.14.0` | **Завершен Этап 3 (P2 Platform):** обновление метаданных устройств `action="metadata"`, импорт `action="import"` и скрытие `action="ignore"` в `manage_device_config`, чтение и настройка параметров дашборда `preferences` / `set_preferences` в `get_host_info`, управление сессиями `logout` и `refresh` в `authenticate_esphome`, окно сопряжения `set_pairing_window`, ротация ключей `rotate_identity`, настройки планировщика `set_offloader_settings` и селективная маршрутизация `set_pairing_enabled` в `manage_remote_build`. Тесты расширены и успешно пройдены. |
| **2026-10-02** | `1.13.0` | **Завершен Этап 2 (P1 Extensions):** получение ключей шифрования `action="key"` и прямое добавление компонентов `action="add_component"` в `manage_device_config`, профилирование памяти `action="analyze_memory"` в `manage_build_jobs`, CAS-защита `expected` при `update`, `overwrite` в `manage_secrets`, `no_states` в `stream_device_logs`, каталоги `light_effects`, `filters` и паспорта схем `docs` в `manage_automations`. 47 тестов пройдены успешно. |
| **2026-10-02** | `1.12.1` | **Завершен Этап 1 (P0 Fixes):** нативный WebSocket API в `manage_version_history`, исправление аргументов в `manage_remote_build`, получение паспорта компонента через `components/get_component_bodies` в `search_components`, атомарное нативное применение AST в `manage_automations`. 43 теста пройдены успешно. |
| **2026-10-02** | `1.12.0` | **Программа актуализации API:** зафиксированы Этапы 1 (P0 Fixes), 2 (P1 Extensions) и 3 (P2 Platform) для синхронизации с актуальной спецификацией ESPHome Device Builder API. |
| **2026-08-21** | `1.12.0` | **Обновление дорожной карты:** зафиксировано завершение Фаз 1, 2 и 3 (27 инструментов). Сформированы и добавлены **Фаза 4** (MCP Prompts & Resources), **Фаза 5** (Hardware & Memory Intelligence), **Фаза 6** (Multi-Instance & Event Bus) и **Фаза 7** (Экосистема, PyPI и Docker). |
| **2026-08-21** | `1.12.0` | Реализован пункт 3.5: новый инструмент `manage_remote_build` для мониторинга кластерной компиляции, настройки TTL кэша и сопряжения с удаленными узлами сборки. **Полностью завершена Фаза 3 (P2)**! |
| **2026-08-21** | `1.11.0` | Реализован пункт 3.4: новый инструмент `get_firmware_binaries` для инспекции артефактов прошивки, генерации токенов скачивания и прямой загрузки бинарников по HTTP. |
| **2026-08-21** | `1.10.0` | Реализован пункт 3.3: новый инструмент `manage_automations` для работы с AST автоматизаций ESPHome (parse, available, triggers, actions, conditions, upsert, delete с поддержкой dry-run и apply). |
| **2026-08-21** | `1.9.0` | Реализован пункт 3.2: новый инструмент `manage_version_history` для Git-версионирования конфигураций (log, diff, show, deleted, restore с откатом через API ESPHome). |
| **2026-08-21** | `1.8.0` | Реализован пункт 3.1: новый инструмент `troubleshoot_device` для глубокой сетевой диагностики устройств (DNS, mDNS, ICMP Ping RTT) и матриц доступности (`get_states`). Начата **Фаза 3 (P2)**. |
| **2026-08-21** | `1.7.0` | Реализован пункт 2.4: новые инструменты `manage_labels` (CRUD глобального каталога меток) и `batch_manage_devices` (массовая архивация, удаление и назначение меток). Полностью завершена **Фаза 2 (P1)**. |
| **2026-08-21** | `1.6.0` | Реализован пункт 2.3: новые инструменты `manage_secrets` (безопасное управление secrets.yaml и Wi-Fi) и `get_host_info` (версии и Serial-порты). |
| **2026-08-21** | `1.5.0` | Реализован пункт 2.2: новый инструмент `search_components` для каталога из >940 компонентов, категорий и режимов пинов. |
| **2026-08-21** | `1.4.0` | Реализован пункт 2.1: новый инструмент `migrate_device_config` для автоматической миграции устаревшего YAML синтаксиса. |
| **2026-08-21** | `1.3.0` | Реализован пункт 1.4: расширенные фильтры плат (`variant`, `mcu`, `tag`, `offset`) и управление задачами (`clear`, `clear_queued`). Завершена Фаза 1 (P0). |
| **2026-08-21** | `1.2.0` | Реализован пункт 1.3: создание конфигураций по шаблону платы, secrets, офлайн и онлайн переименование. |
| **2026-08-21** | `1.1.0` | Реализован пункт 1.2: поддержка целевых портов (OTA/Serial/IP), параметров `force_local` и `bootloader`. |
| **2026-08-21** | `1.0.1` | Добавлена пометка о статусе и отложенной доработке авторизации в Фазе 1. |
| **2026-08-21** | `1.0.0` | Первичная фиксация дорожной карты на основе ревизии ESPHome Device Builder API. |
