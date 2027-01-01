# AGENTS.md — AI Agent Instructions (ESPHome Local MCP Server)

Unified reference for **ESPHome Local MCP Server** architecture, ESPHome Device Builder WebSocket API specifics, and critical development rules.

---

## 1. Project Overview & Related Documentation

**ESPHome Local MCP Server** is a local Python MCP (Model Context Protocol) server (`FastMCP`, `stdio` transport) providing AI agents with 30 specialized tools, 4 contextual resources, and 3 interactive prompts to manage the full ESPHome device lifecycle via WebSocket API.

- **Overview & Installation**: [README.md](README.md)
- **Complete Reference (30 tools, resources & workflows)**: [docs/ESPHOME_AGENT_GUIDE.md](docs/ESPHOME_AGENT_GUIDE.md)
- **IDE Integration Guide (Antigravity, Cursor, Copilot, etc.)**: [docs/USER_INTEGRATION_GUIDE.md](docs/USER_INTEGRATION_GUIDE.md)
- **Changelog & Version**: [CHANGELOG.md](CHANGELOG.md), [\_\_version\_\_.py](__version__.py)
- **Official ESPHome Device Builder API Spec**: `https://github.com/esphome/device-builder/blob/main/docs/API.md`
- **Target ESPHome Config Repository**: `/Users/andreyzolotnitskiy/Documents/github/esphome`

---

## 2. Server Architecture & Tech Stack

- **Main Module**: [server.py](server.py)
- **MCP Transport**: `stdio` (JSON-RPC over standard input/output).
- **Framework & Stack**: Python 3.11+ (`.venv/` virtual environment), `mcp.server.fastmcp.FastMCP`, `websockets`, `tomllib` / `tomli`.
- **ESPHome Daemon Connection**: WebSocket `ws://<host>:<port>/ws` or `wss://<host>:<port>/ws` (when `ssl = true` or ports 443/8443).
- **Environment Config**: read from `.env` in TOML format (`host`, `port`, `ssl`) with automatic fallback to `localhost:6052`.
- **Logging**: strictly to `sys.stderr` (`stdout` is reserved for MCP JSON-RPC traffic).

---

## 3. MCP Component Categories

Full signatures and call examples are documented in [docs/ESPHOME_AGENT_GUIDE.md](docs/ESPHOME_AGENT_GUIDE.md):

1. **Build, Flashing & Canary Rollback (5 tools)**:
   `validate_yaml`, `compile_firmware`, `flash_ota`, `compile_and_flash`, `flash_canary_ota`.
2. **Monitoring, Network Diagnostics & GPIO Hardware Audit (6 tools)**:
   `list_devices`, `stream_device_logs`, `decode_crash_backtrace`, `search_yaml_configs`, `troubleshoot_device`, `validate_hardware_pinout`.
3. **YAML, Packages, Secrets, Boards, Components & Automation AST Management (11 tools)**:
   `manage_device_config`, `manage_package_files`, `migrate_device_config`, `manage_automations`, `search_components`, `manage_secrets`, `manage_labels`, `batch_manage_devices`, `get_host_info`, `get_board_info`, `manage_build_jobs`.
4. **Batch Operations, Artifacts, Archive, Git History & Cluster Builds (8 tools)**:
   `batch_compile_and_flash`, `get_firmware_binaries`, `archive_devices`, `manage_device_labels`, `manage_version_history`, `manage_remote_build`, `authenticate_esphome`, `get_server_version`.
5. **Contextual Resources (4 resources)**:
   `esphome://devices`, `esphome://configs/{configuration}`, `esphome://components/{component_id}`, `esphome://boards/{board_id}`.
6. **Interactive Prompts (3 prompts)**:
   `new_device_wizard`, `troubleshoot_offline_device`, `safe_firmware_upgrade`.

---

## 4. Critical Development & ESPHome WebSocket API Rules

Strictly follow these rules whenever modifying [server.py](server.py):

### 4.1. Path Normalization (`configuration`)
- All tools operate via WebSocket API without direct local filesystem reads.
- The `config/` (and `./config/`) prefix in `configuration` is stripped automatically (`config/test.yaml` ➔ `test.yaml`, `config/devices/lights/desk.yaml` ➔ `devices/lights/desk.yaml`).
- Subdirectory device configs under `devices/` (ESPHome 2026.12+) are preserved intact; package YAMLs in other subfolders are managed via `manage_package_files` (`files/*`). Because native `files/list_packages` and `files/usage` are restricted to `config_dir`, `manage_package_files` supplements them with WebSocket `files/dependencies` aggregation for external packages (matching relative `../` paths against absolute dependency paths) and provides opt-in `cleanup_empty_dirs=True` on `localhost` for `action="delete"`.
- In `migrate_device_config`, native `editor/migrate_config` migrations are complemented by local MCP structural rule `apply_local_yaml_migrations()` (legacy mapping `ota:` ➔ `- platform: esphome`, with warning for `safe_mode:`).
- In batch tools (`batch_compile_and_flash`, `batch_manage_devices`), `configurations` and `label_ids` must be passed strictly as string lists (`list[str]`).

### 4.2. Event Names in Streaming Commands
- Streaming commands (`firmware/follow_job`, `devices/validate`) return ESPHome messages of types **`"output"`** (log lines) and **`"result"`** (final status).
- Events `job_output`, `job_completed`, and `job_failed` are used **only** on the global `subscribe_events` bus — do not confuse them.

### 4.3. Authentication & `ServerInfoMessage`
- Immediately after opening a WebSocket connection, the server sends `ServerInfoMessage`.
- Always read it (`await asyncio.wait_for(ws.recv(), timeout=2.0)`) and check `requires_auth`.

### 4.4. No `stdout` Output
- Any `print()` calls in server code are **strictly forbidden** as they corrupt the MCP JSON-RPC stream on `stdout`. Use `logger` writing to `sys.stderr` only.

### 4.5. Two-Step & Streaming API Commands
- `firmware/compile`, `firmware/upload`, `firmware/install`, `firmware/clean`, `firmware/reset_build_env`, and `firmware/prune_build_env` return a `job_id`, after which they require subscription via `firmware/follow_job`. Always check `error_code` / `type == "error"` inside `follow_job` loops.
- `devices/logs` is an infinite stream; always wrap reads in `asyncio.wait_for(..., timeout)`.
- `devices/create` may slugify the filename — always use the actual name from `result.configuration`.

---

## 5. Testing & Quality Assurance

- **Test Runner**: [test/test_mcp_server.py](test/test_mcp_server.py)
- **Allowed Test Devices Manifest**: [test/test_devices.json](test/test_devices.json) (`test.yaml`, `liligo-t-internet.yaml`, `r5-gate-01.yaml` with `allow_compile`, `allow_ota_flash`, `allow_state_mutation` flags). Testing against any production device outside this manifest is forbidden.
- **Test Command**:
  ```bash
  .venv/bin/python3 test/test_mcp_server.py
  ```

---

## 6. Versioning (SemVer), Documentation & Git Workflow

1. **Single Version Source**: [\_\_version\_\_.py](__version__.py) (`__version__ = "X.Y.Z"`).
2. **Version Bump Script**:
   ```bash
   .venv/bin/python3 scripts/bump_version.py patch|minor|major
   ```
3. **Documentation Sync & Language Policy**: when adding or changing tools/parameters in [server.py](server.py), synchronously update [README.md](README.md), [docs/ESPHOME_AGENT_GUIDE.md](docs/ESPHOME_AGENT_GUIDE.md), [CHANGELOG.md](CHANGELOG.md), and this [AGENTS.md](AGENTS.md). Keep user-facing documentation ([README.md](README.md)) and code comments in Russian; keep this [AGENTS.md](AGENTS.md) in English.
4. **Version Control & Commits**: execute all commits, version predictions, and PRs via the `git-release-workflow` skill using `release-worker` (profile P5, `flash`) and the `release-manager` MCP server (`analyze_staged_changes_for_commit` ➔ `validate_commit_message`).

---

## Agent Routing

Follows global baseline `~/.gemini/config/rules/AGENTS.md`:
- Commits & releases → `release-worker` (`git-release-workflow`, profile P5, `flash`).
- Code edits & pytest/build runs → P4 subagent (`flash` for 1–2 files, `pro` for cross-module changes), `BypassSandbox: false`.
- MCP verification → `mcp-worker` (P2, `esphome-local` scoping; `flash_lite` `[EFFORT: LOW]` for read-only verification / `flash` `[EFFORT: MEDIUM]` for write/pipeline).
