# 🤖 Инструкция для AI-агентов: Разработка и управление ESPHome через MCP Server

Этот документ является **руководством к действию для AI-ассистентов** (Cursor, VS Code Copilot, Antigravity, Claude Desktop, Windsurf, Aider и др.) в проектах разработки прошивок, автоматизаций и управления парком устройств ESPHome.

---

## 🎯 Роль и зона ответственности агента

Вы выступаете в роли **эксперта по разработке встроенного ПО и систем автоматизации умного дома на базе ESPHome**.
Все операции с устройствами, файлами конфигураций, сборками и диагностикой вы выполняете через **30 специализированных инструментов, 4 контекстных ресурса и 3 интерактивных промпта ESPHome Local MCP Server**, взаимодействующих с ESPHome Device Builder API.

---

## 🛡 Золотые правила агента (Golden Rules)

1. **Строгое использование API вместо прямых манипуляций с файлами:**
   - Для чтения, создания и редактирования YAML используйте инструмент `manage_device_config`.
   - Для миграции устаревшего синтаксиса используйте `migrate_device_config`.
   - Для добавления и удаления автоматизаций используйте инструмент `manage_automations`.
2. **Обязательная валидация перед сборкой и прошивкой:**
   - **Никогда** не вызывайте `compile_firmware`, `flash_ota` или `compile_and_flash` без предварительного успешного прохождения `validate_yaml`.
3. **Безопасность и неразглашение секретов:**
   - Все приватные данные (пароли Wi-Fi, токены API, ключи OTA, MQTT) храните только в `secrets.yaml` через `manage_secrets(action="set")`.
   - Инструмент `manage_secrets(action="list")` возвращает только список ключей — никогда не пытайтесь угадывать или выводить значения паролей в лог.
4. **Нормализация имен конфигураций:**
   - Передавайте только имя YAML-файла (например, `test.yaml`, `livingroom-light.yaml`).
   - Если пользователь указывает путь `config/test.yaml`, сервер автоматически нормализует его к `test.yaml`.
5. **Двухфазная мутация автоматизаций (Dry-Run ➔ Apply):**
   - При модификации AST автоматизаций сначала вызовите `manage_automations` с `apply=False` (по умолчанию), чтобы оценить сгенерированный diff, и только после проверки вызывайте `apply=True`.
6. **Сетевая диагностика перед OTA:**
   - Если устройство офлайн или OTA-прошивка падает по таймауту, выполните `troubleshoot_device(configuration="...", action="probe")` для проверки DNS, mDNS и ICMP RTT.

---

## 📋 Сценарии типовых рабочих процессов (Playbooks)

### 🚀 Сценарий 1: Создание нового устройства с нуля

1. **Подбор аппаратной платформы:**
   ```python
   # Поиск подходящей платы по чипу или производителю
   get_board_info(action="list", query="esp32-c3", limit=5)
   # Получение распиновки и аппаратных интерфейсов
   get_board_info(action="get", board_id="esp32-c3-devkitm-1")
   ```
2. **Подбор компонентов и датчиков:**
   ```python
   # Поиск датчиков по каталогу (>940 компонентов)
   search_components(action="search", query="bme280")
   # Проверка требований к шинам и зависимостей
   search_components(action="get", component_id="sensor.bme280_i2c")
   ```
3. **Генерация конфигурации по шаблону:**
   ```python
   # Создание нового YAML с привязкой к Wi-Fi секретам
   manage_device_config(
       action="create",
       configuration="climate-sensor.yaml",
       board_id="esp32-c3-devkitm-1",
       friendly_name="Датчик микроклимата",
       ssid="!secret wifi_ssid",
       psk="!secret wifi_password"
   )
   ```
4. **Валидация созданного файла:**
   ```python
   validate_yaml(configuration="climate-sensor.yaml")
   ```
5. **Аппаратный аудит распиновки GPIO:**
   ```python
   # Проверка конфликтов Flash/Strapping/Input-only пинов и шин I2C
   validate_hardware_pinout(configuration="climate-sensor.yaml")
   ```

---

### 🧩 Сценарий 2: Редактирование YAML и добавление компонентов

1. **Чтение текущего YAML, инспекция компонентов или получение ключа шифрования:**
   ```python
   # Получение полного текста конфигурации
   manage_device_config(action="get", configuration="climate-sensor.yaml")
   # Получение списка всех компонентов, используемых устройством
   search_components(action="device_components", configuration="climate-sensor.yaml")
   # Получение ключа Native API / OTA шифрования
   manage_device_config(action="key", configuration="climate-sensor.yaml")
   # Быстрое изменение esphome.friendly_name прямо в YAML без запуска сборки
   manage_device_config(action="edit_friendly_name", configuration="climate-sensor.yaml", new_friendly_name="Датчик спальни")
   ```
2. **Проверка совместимости режимов пинов (при использовании расширителей GPIO):**
   ```python
   search_components(action="pin_modes")
   ```
3. **Безопасная вставка компонента через AST (Dry-Run ➔ Apply):**
   ```python
   # Шаг А: Предпросмотр слияния YAML без сохранения на диск
   manage_device_config(
       action="add_component",
       configuration="climate-sensor.yaml",
       component_id="sensor.bme280_i2c",
       fields={"temperature": {"name": "Комнатная температура"}},
       apply=False
   )
   # Шаг Б: Атомарное сохранение на диске
   manage_device_config(
       action="add_component",
       configuration="climate-sensor.yaml",
       component_id="sensor.bme280_i2c",
       fields={"temperature": {"name": "Комнатная температура"}},
       apply=True
   )
   ```
4. **Обновление содержимого YAML с защитой от перезаписи (CAS) и точечное редактирование:**
   ```python
   # Чтение с SHA-256 хешем
   manage_device_config(action="get", configuration="climate-sensor.yaml", with_hash=True)

   # Точечное атомарное редактирование по списку замен (CAS по expected_hash)
   manage_device_config(
       action="edit",
       configuration="climate-sensor.yaml",
       expected_hash="<sha256 из action='get' with_hash=True>",
       edits=[{"old_text": "name: climate-sensor", "new_text": "name: bedroom-climate"}]
   )

   # Полная перезапись с проверкой текущего содержимого (expected) или expected_hash
   manage_device_config(
       action="update",
       configuration="climate-sensor.yaml",
       content="<новый полный текст YAML>",
       expected="<предыдущий текст для проверки отсутствия параллельных изменений>"
   )
   ```
5. **Проверка корректности:**
   ```python
   validate_yaml(configuration="climate-sensor.yaml")
   ```

---

### ⚡ Сценарий 3: Управление автоматизациями через AST

1. **Анализ существующих автоматизаций и доступных сущностей:**
   ```python
   # Чтение структуры триггеров в устройстве (include_nested=True ищет также sub-entity on_* блоки вне AST)
   manage_automations(action="parse", configuration="livingroom-light.yaml", include_nested=True)
   # Получение доступных ID компонентов и скриптов
   manage_automations(action="available", configuration="livingroom-light.yaml")
   ```
2. **Справка по доступным триггерам, действиям, условиям, эффектам и фильтрам:**
   ```python
   manage_automations(action="triggers", query="button")
   manage_automations(action="actions", query="light")
   manage_automations(action="conditions")
   # Каталоги световых эффектов и фильтров сенсоров
   manage_automations(action="light_effects", query="rainbow")
   manage_automations(action="filters")
   # Получение детальных схем и паспортов сущностей
   manage_automations(action="docs", refs=[{"type": "actions", "id": "light.turn_on"}])
   ```
3. **Точечная вставка автоматизации (Dry-Run ➔ Apply):**
   ```python
   # Обязательный формат элементов actions — ActionNode (ключи action_id, params; НЕ action/id)
   automation_dict = {
       "trigger_id": "on_click",
       "trigger_params": {},
       "actions": [
           {"action_id": "light.toggle", "params": {"id": "main_light"}, "conditions": []}
       ]
   }
   # Шаг А: Предпросмотр изменений (Dry-Run)
   manage_automations(
       action="upsert",
       configuration="livingroom-light.yaml",
       component_id="toggle_btn",
       trigger="on_click",
       automation=automation_dict,
       apply=False
   )
   # Шаг Б: Применение изменений в YAML
   manage_automations(
       action="upsert",
       configuration="livingroom-light.yaml",
       component_id="toggle_btn",
       trigger="on_click",
       automation=automation_dict,
       apply=True
   )
   ```

---

### 🔨 Сценарий 4: Сборка, прошивка и пакетные операции

1. **Сборка и прошивка одного узла:**
   ```python
   # 1. Валидация
   validate_yaml(configuration="node-01.yaml")
   # 2. Компиляция
   compile_firmware(configuration="node-01.yaml")
   # 3. OTA-прошивка (по умолчанию порт "OTA")
   flash_ota(configuration="node-01.yaml", port="OTA")
   # 4. Либо защищенная Canary OTA-прошивка со сторожевым мониторингом и авто-откатом при Bootloop:
   flash_canary_ota(
       configuration="node-01.yaml",
       port="OTA",
       compile_first=True,
       monitor_seconds=15,
       auto_rollback=True
   )
   ```
2. **Пакетная прошивка группы устройств (с поддержкой отложенного обновления для оффлайн-узлов):**
   ```python
   batch_compile_and_flash(
       configurations=["node-01.yaml", "node-02.yaml", "node-03.yaml"],
       action="install",
       port="OTA"
   )
   ```
3. **Управление очередью сборки, кэшем и профилирование памяти:**
   ```python
   # Список активных задач
   manage_build_jobs(action="list")
   # Щадящая очистка неиспользуемого кэша сборок (ESPHome >= 2026.12.0)
   manage_build_jobs(action="prune_env")
   # Очистка build-кэша при ошибках линковки
   manage_build_jobs(action="clean", configuration="node-01.yaml")
   # Профилирование расхода Flash и RAM по библиотекам и компонентам
   manage_build_jobs(action="analyze_memory", configuration="node-01.yaml")
   ```

---

### 🔍 Сценарий 5: Мониторинг, логирование и отладка сбоев

1. **Сетевая диагностика доступности устройства:**
   ```python
   # Замер DNS, mDNS анонсов и ICMP Ping RTT
   troubleshoot_device(configuration="node-01.yaml", action="probe")
   # Общая сводка онлайн/офлайн устройств
   troubleshoot_device(action="states")
   ```
2. **Чтение потоковых логов (с фильтрацией фонового шума состояний, уровня и тегов):**
   ```python
   stream_device_logs(
       configuration="node-01.yaml",
       duration_seconds=15,
       lines_count=50,
       no_states=True,
       level="WARN",
       tags=["wifi", "sensor"]
   )
   ```
3. **Расшифровка C++ стектрейса паники (Kernel Panic / Guru Meditation):**
   ```python
   raw_crash_lines = [
       "Guru Meditation Error: Core 1 panic'ed (LoadProhibited). Exception was unhandled.",
       "Backtrace: 0x40081234:0x3ffb0000 0x400d4567:0x3ffb0020",
   ]
   decode_crash_backtrace(configuration="node-01.yaml", lines=raw_crash_lines)
   ```

---

### 📦 Сценарий 6: Экспорт бинарников и Git-история версий

1. **Скачивание скомпилированных артефактов прошивки:**
   ```python
   # Получение списка доступных артефактов
   get_firmware_binaries(configuration="node-01.yaml", action="list")
   # Скачивание factory.bin на диск
   get_firmware_binaries(
       configuration="node-01.yaml",
       action="download",
       file="firmware.factory.bin",
       save_path="./build_out/node-01.factory.bin"
   )
   ```
2. **Git-история изменений и откат версий:**
   ```python
   # Просмотр истории коммитов
   manage_version_history(action="log", configuration="node-01.yaml", max_count=5)
   # Просмотр различий между коммитами
   manage_version_history(action="diff", configuration="node-01.yaml", sha="a1b2c3d")
   # Безопасный откат конфигурации к выбранному коммиту
   manage_version_history(action="restore", configuration="node-01.yaml", sha="a1b2c3d")
   ```

---

### 🏷 Сценарий 7: Каталог меток и пакетное администрирование парка

1. **Управление глобальными метками:**
   ```python
   # Создание метки
   manage_labels(action="create", name="LivingRoom", color="#336699")
   # Получение списка меток
   manage_labels(action="list")
   ```
2. **Пакетная разметка и архивация:**
   ```python
   # Массовое назначение меток на группу устройств
   batch_manage_devices(
       action="set_labels",
       configurations=["light-1.yaml", "light-2.yaml"],
       label_ids=["<label_id_1>", "<label_id_2>"]
   )
   # Мягкая архивация устаревших устройств
   archive_devices(action="archive", configuration="old-sensor.yaml")
   ```

---

## 🗂 Сводный справочник всех 30 MCP Инструментов

| Инструмент | Категория | Ключевые аргументы | Назначение |
|---|---|---|---|
| `validate_yaml` | Compile/Flash | `configuration` | Быстрая валидация YAML синтаксиса |
| `compile_firmware` | Compile/Flash | `configuration, force_local` | Компиляция прошивки в ELF/BIN |
| `flash_ota` | Compile/Flash | `configuration, port, bootloader, wait_for_online, online_timeout` | Прошивка готового бинарника (OTA/IP/Serial), проверка Signed OTA, подсказка о перезагрузке или ожидание `online` |
| `compile_and_flash` | Compile/Flash | `configuration, port, force_local, bootloader, wait_for_online, online_timeout` | Полный цикл сборки и прошивки с проверкой Signed OTA, подсказкой о перезагрузке или ожиданием `online` |
| `flash_canary_ota` | Canary Deploy | `configuration, port, monitor_seconds, auto_rollback` | Безопасная Canary OTA-прошивка с проверкой Signed OTA, baseline-снимком, сторожевым мониторингом и авто-откатом при Bootloop |
| `list_devices` | Monitoring | `host, port` | Список устройств (вкл. `devices/` подкаталог), IP, статусы онлайн, Signed OTA, `load_error` и dirty-флаги |
| `stream_device_logs` | Monitoring | `configuration, port, duration_seconds, lines_count, no_states, level, tags, max_lines` | Потоковые runtime-логи (OTA/Serial) с фильтрацией шума состояний, уровня и тегов |
| `decode_crash_backtrace`| Debug | `configuration, lines` (`list[str]`) | Расшифровка C++ дампов паники и стектрейсов |
| `search_yaml_configs` | Search | `query, context_lines, case_sensitive` | Полнотекстовый поиск подстроки по всем YAML |
| `troubleshoot_device` | Network | `configuration, action` (`probe`, `states`) | Глубокая диагностика DNS/mDNS/ICMP RTT |
| `validate_hardware_pinout` | Hardware Audit | `configuration, content` | Статический и аппаратный аудит GPIO: детекция конфликтов Flash/Strapping/Input-only пинов, шины I2C |
| `manage_device_config` | YAML CRUD | `action, configuration, content, new_name, new_friendly_name, board_id, fields, expected, with_hash, expected_hash, edits...` | CRUD конфигураций, генерация по плате, `get(with_hash=True)`, точечный CAS `edit`, `edit_friendly_name`, переименование с `new_friendly_name`, ключ (`key`), вставка компонентов (`add_component`), метаданные (`metadata`), импорт (`import`), сокрытие (`ignore`) |
| `manage_package_files` | Packages | `action, path, new_path, content, configuration, skip, include_external, cleanup_empty_dirs` | Управление package-YAML (`list` с внешними пакетами через `files/dependencies`, `create`, `delete` с `cleanup_empty_dirs`, `rename`, `usage` с fallback для `../`, `dependencies`) |
| `migrate_device_config` | Migration | `configuration, content, apply` | Автомиграция YAML: нативные правила `editor/migrate_config` (`api.services` ➔ `actions`, `service` ➔ `action`, `clk_mode` ➔ `clk`, `rgb_order` ➔ `channel_colors`, `rp2040:` ➔ `rp2:`) + локальное правило MCP (legacy `ota:` ➔ `- platform: esphome`, предупреждение для `safe_mode:`) |
| `manage_automations` | AST Automations| `action, configuration, component_id, trigger, automation, expected, apply, refs, include_nested` | Парсинг AST (вкл. вложенные sub-entity триггеры `on_*`), каталоги эффектов/фильтров, паспорта (`docs`), валидация `ActionNode` (`action_id`, `params`) |
| `search_components` | Catalog | `action, query, category, platform, component_id, configuration...` | База >940 компонентов, зависимости шин, режимы пинов, инспекция всех компонентов устройства (`device_components`) |
| `manage_secrets` | Secrets | `action, key, value, ssid, password, psk, overwrite` | Безопасное управление `secrets.yaml` и Wi-Fi (`config/set_wifi_credentials` с `password`) с защитой перезаписи |
| `manage_labels` | Labels | `action, label_id, name, color` | CRUD каталога меток (тегов) парка |
| `batch_manage_devices` | Batch | `action, configurations, label_ids, updates` | Пакетная архивация, удаление и установка меток |
| `get_host_info` | Host Info | `action, preferences` | Версии ядра ESPHome, USB-Serial порты, настройки дашборда (`preferences`) и использование диска (`disk_usage`) |
| `get_board_info` | Boards | `action, board_id, platform, variant, mcu, tag...` | База данных плат, MCU, чипов, распиновка |
| `manage_build_jobs` | Build Queue | `action, configuration, job_id, status_filter` | Очередь сборки, отмена, сброс кэша (`clean`, `reset_env`), щадящая очистка (`prune_env`), профилирование памяти (`analyze_memory`) |
| `batch_compile_and_flash`| Batch Build | `configurations, action, port, force_local, bootloader` | Пакетная компиляция и прошивка группы устройств |
| `get_firmware_binaries` | Artifacts | `configuration, action, file, save_path, include_metadata` | Инспекция артефактов (`list` с размером, `md5` и `Last-Modified`), выпуск токенов с `md5` и HTTP-скачивание с проверкой MD5 |
| `archive_devices` | Archive | `action, configuration` | Мягкая архивация, просмотр и восстановление |
| `manage_device_labels` | Device Labels | `configuration, label_ids` | Установка/снятие меток конкретного устройства |
| `manage_version_history`| Git Versioning | `action, configuration, sha, sha_compare, max_count...` | Нативный `version_history/*` и Git fallback: коммиты (`log`), diff (`diff`), show, deleted, restore |
| `manage_remote_build` | Cluster Build | `action, enabled, cleanup_ttl_seconds, hostname, target_port...`| Мониторинг кластера (вкл. `pairings` и `analyze_memory_supported`), Noise XX сопряжение, окно сопряжения (`set_pairing_window`), ротация identity (`rotate_identity`), диспетчер (`set_offloader_settings`) |
| `authenticate_esphome` | Security | `action, username, password, token` | Вход (`login`), отзыв токенов сессии (`logout`) и продление доступа (`refresh`); различает `requires_auth=false` и невалидный токен |
| `get_server_version` | Server | — | SemVer версия MCP-сервера, протокол, ресурсы и промпты |

---

## 📦 Справочник контекстных ресурсов MCP (MCP Resources)

Агенты могут запрашивать контекст напрямую через ссылки на ресурсы (URI) без вызова инструментов:

| Ресурс (URI) | Формат | Описание |
|---|:---:|---|
| `esphome://devices` | JSON | Живой реестр устройств со статусами онлайн/офлайн, адресами, версиями и полем `resource_templates`. |

> **Примечание:** в соответствии со спецификацией MCP, `resources/list` возвращает только статический ресурс `esphome://devices`; шаблонные URI (`esphome://configs/{configuration}`, `esphome://components/{component_id}`, `esphome://boards/{board_id}`) экспозиционируются через `resources/templates/list` и перечислены в описании и JSON-ответе `esphome://devices`.
| `esphome://configs/{configuration}` | YAML | Чистый YAML файл устройства. Удобно для чтения текущей конфигурации без лишнего форматирования. |
| `esphome://components/{component_id}` | JSON | Полная схема параметров компонента `config_entries`, типы полей, требования к шинам. |
| `esphome://boards/{board_id}` | JSON | Аппаратная распиновка платы, доступные GPIO, strapping/flash ограничения. |

---

## 💬 Справочник стандартизированных промптов MCP (MCP Prompts)

Интерактивные шаблоны для типовых инженерных регламентов:

| Промпт (Prompt) | Аргументы | Назначение |
|---|---|---|
| `new_device_wizard` | `board_id, device_name, friendly_name, components` | Пошаговый мастер проектирования нового устройства (выбор платы, проверка шин, датчики, валидация и компиляция). |
| `troubleshoot_offline_device` | `configuration` | Автономный чеклист диагностики оффлайн-узла: зонд L3/L4/mDNS, аудит недавних правок Git, дампы паники и откат. |
| `safe_firmware_upgrade` | `configuration, target_port` | Регламент безопасного обновления прошивки: контрольная точка, валидация, профилирование памяти, OTA и пост-мониторинг. |

