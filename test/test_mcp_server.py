import unittest
import asyncio
import json
import os
import re
import sys
import uuid

# Добавляем родительскую директорию в sys.path для импорта server
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from __version__ import __version__, __version_info__
from server import (
    load_env_config,
    resolve_configuration,
    format_ws_error,
    compute_config_sha256,
    apply_config_edits,
    apply_local_yaml_migrations,
    filter_esphome_log_line,
    _validate_automation_payload,
    _scan_nested_yaml_triggers,
    _post_flash_ota_feedback,
    _normalize_rel_posix_path,
    _is_external_package_path,
    _format_external_usage_fallback,
    _cleanup_empty_package_dirs,
    _probe_binary_http_metadata,
    manage_package_files,
    validate_yaml,
    list_devices,
    stream_device_logs,
    search_yaml_configs,
    get_board_info,
    manage_device_config,
    manage_build_jobs,
    migrate_device_config,
    search_components,
    manage_secrets,
    get_host_info,
    manage_labels,
    batch_manage_devices,
    troubleshoot_device,
    manage_version_history,
    manage_automations,
    get_firmware_binaries,
    manage_remote_build,
    authenticate_esphome,
    compile_firmware,
    flash_ota,
    validate_hardware_pinout,
    flash_canary_ota,
    analyze_canary_health,
    is_serial_port,
    evaluate_signed_ota_safety,
    extract_yaml_component_ids,
    get_server_version,
    resource_devices,
    resource_device_config,
    resource_component_schema,
    resource_board_pinout,
    prompt_new_device_wizard,
    prompt_troubleshoot_offline_device,
    prompt_safe_firmware_upgrade,
    mcp
)

MANIFEST_PATH = os.path.join(os.path.dirname(__file__), "test_devices.json")
CHANGELOG_PATH = os.path.join(os.path.dirname(__file__), "..", "CHANGELOG.md")

class TestMCPServerUnit(unittest.TestCase):
    """
    Модульные тесты внутренней логики MCP-сервера.
    """

    def test_version_semver_format(self):
        """Проверка соответствия __version__ стандарту SemVer 2.0.0."""
        semver_regex = r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[a-zA-Z0-9.-]+)?(?:\+[a-zA-Z0-9.-]+)?$"
        self.assertRegex(__version__, semver_regex, f"__version__ '{__version__}' не соответствует SemVer")
        self.assertIsInstance(__version_info__, tuple)
        self.assertGreaterEqual(len(__version_info__), 3)

    def test_version_in_changelog(self):
        """Проверка наличия текущей версии в CHANGELOG.md."""
        self.assertTrue(os.path.isfile(CHANGELOG_PATH), "Файл CHANGELOG.md не найден")
        with open(CHANGELOG_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn(f"[{__version__}]", content, f"Версия {__version__} не найдена в CHANGELOG.md")

    def test_resolve_configuration_simple(self):
        self.assertEqual(resolve_configuration("test.yaml"), "test.yaml")
        self.assertEqual(resolve_configuration("my_device"), "my_device")

    def test_resolve_configuration_prefix(self):
        self.assertEqual(resolve_configuration("config/test.yaml"), "test.yaml")
        self.assertEqual(resolve_configuration("config/sub/device.yaml"), "sub/device.yaml")

    def test_resolve_configuration_no_disk_read(self):
        # Проверяем, что передачи абсолютных или неизвестных путей возвращаются как строки без обращения к файловой системе
        dummy_path = "/non_existent_directory_12345/dummy.yaml"
        res = resolve_configuration(dummy_path)
        self.assertEqual(res, dummy_path)

    def test_get_server_version_output(self):
        """Тест вызова инструмента get_server_version."""
        loop = asyncio.new_event_loop()
        try:
            res = loop.run_until_complete(get_server_version())
            self.assertIn(f"v{__version__}", res)
            self.assertIn("Semantic Versioning 2.0.0", res)
            self.assertIn("30", res)
            self.assertIn("Resources", res)
            self.assertIn("Prompts", res)
        finally:
            loop.close()

    def test_tool_signatures_defaults(self):
        """Проверка сигнатур и значений по умолчанию расширенных инструментов прошивки и конфигураций."""
        import inspect
        from server import (
            compile_firmware,
            flash_ota,
            compile_and_flash,
            batch_compile_and_flash,
            manage_device_config,
            get_board_info,
            manage_build_jobs
        )

        sig_compile = inspect.signature(compile_firmware)
        self.assertIn("force_local", sig_compile.parameters)
        self.assertFalse(sig_compile.parameters["force_local"].default)

        sig_flash = inspect.signature(flash_ota)
        self.assertIn("port", sig_flash.parameters)
        self.assertEqual(sig_flash.parameters["port"].default, "OTA")
        self.assertIn("bootloader", sig_flash.parameters)
        self.assertFalse(sig_flash.parameters["bootloader"].default)
        self.assertIn("wait_for_online", sig_flash.parameters)
        self.assertFalse(sig_flash.parameters["wait_for_online"].default)
        self.assertIn("online_timeout", sig_flash.parameters)
        self.assertEqual(sig_flash.parameters["online_timeout"].default, 20)
        self.assertIn("api_port", sig_flash.parameters)

        sig_candf = inspect.signature(compile_and_flash)
        self.assertIn("port", sig_candf.parameters)
        self.assertEqual(sig_candf.parameters["port"].default, "OTA")
        self.assertIn("force_local", sig_candf.parameters)
        self.assertFalse(sig_candf.parameters["force_local"].default)
        self.assertIn("bootloader", sig_candf.parameters)
        self.assertFalse(sig_candf.parameters["bootloader"].default)
        self.assertIn("wait_for_online", sig_candf.parameters)
        self.assertFalse(sig_candf.parameters["wait_for_online"].default)
        self.assertIn("online_timeout", sig_candf.parameters)
        self.assertEqual(sig_candf.parameters["online_timeout"].default, 20)
        self.assertIn("api_port", sig_candf.parameters)

        sig_batch = inspect.signature(batch_compile_and_flash)
        self.assertIn("port", sig_batch.parameters)
        self.assertEqual(sig_batch.parameters["port"].default, "OTA")
        self.assertIn("force_local", sig_batch.parameters)
        self.assertIn("bootloader", sig_batch.parameters)
        self.assertIn("api_port", sig_batch.parameters)

        sig_manage = inspect.signature(manage_device_config)
        self.assertIn("board_id", sig_manage.parameters)
        self.assertEqual(sig_manage.parameters["board_id"].default, "")
        self.assertIn("friendly_name", sig_manage.parameters)
        self.assertIn("ssid", sig_manage.parameters)
        self.assertIn("psk", sig_manage.parameters)
        self.assertIn("config_only", sig_manage.parameters)
        self.assertTrue(sig_manage.parameters["config_only"].default)
        self.assertIn("overwrite", sig_manage.parameters)
        self.assertTrue(sig_manage.parameters["overwrite"].default)
        self.assertIn("with_hash", sig_manage.parameters)
        self.assertFalse(sig_manage.parameters["with_hash"].default)
        self.assertIn("expected_hash", sig_manage.parameters)
        self.assertEqual(sig_manage.parameters["expected_hash"].default, "")
        self.assertIn("edits", sig_manage.parameters)
        self.assertIsNone(sig_manage.parameters["edits"].default)

        sig_logs = inspect.signature(stream_device_logs)
        self.assertIn("level", sig_logs.parameters)
        self.assertEqual(sig_logs.parameters["level"].default, "")
        self.assertIn("tags", sig_logs.parameters)
        self.assertIsNone(sig_logs.parameters["tags"].default)
        self.assertIn("max_lines", sig_logs.parameters)
        self.assertEqual(sig_logs.parameters["max_lines"].default, 0)

        sig_pkg = inspect.signature(manage_package_files)
        self.assertIn("action", sig_pkg.parameters)
        self.assertIn("path", sig_pkg.parameters)
        self.assertIn("new_path", sig_pkg.parameters)
        self.assertIn("content", sig_pkg.parameters)
        self.assertIn("configuration", sig_pkg.parameters)
        self.assertIn("skip", sig_pkg.parameters)
        self.assertIn("include_external", sig_pkg.parameters)
        self.assertTrue(sig_pkg.parameters["include_external"].default)
        self.assertIn("cleanup_empty_dirs", sig_pkg.parameters)
        self.assertFalse(sig_pkg.parameters["cleanup_empty_dirs"].default)

        sig_board = inspect.signature(get_board_info)
        self.assertIn("variant", sig_board.parameters)
        self.assertEqual(sig_board.parameters["variant"].default, "")
        self.assertIn("mcu", sig_board.parameters)
        self.assertEqual(sig_board.parameters["mcu"].default, "")
        self.assertIn("tag", sig_board.parameters)
        self.assertEqual(sig_board.parameters["tag"].default, "")
        self.assertIn("offset", sig_board.parameters)
        self.assertEqual(sig_board.parameters["offset"].default, 0)
        self.assertIn("limit", sig_board.parameters)
        self.assertEqual(sig_board.parameters["limit"].default, 20)

        sig_jobs = inspect.signature(manage_build_jobs)
        self.assertIn("configuration", sig_jobs.parameters)
        self.assertEqual(sig_jobs.parameters["configuration"].default, "")
        self.assertIn("job_id", sig_jobs.parameters)
        self.assertEqual(sig_jobs.parameters["job_id"].default, "")
        self.assertIn("status_filter", sig_jobs.parameters)
        self.assertEqual(sig_jobs.parameters["status_filter"].default, "")

        sig_mig = inspect.signature(migrate_device_config)
        self.assertIn("configuration", sig_mig.parameters)
        self.assertEqual(sig_mig.parameters["configuration"].default, "")
        self.assertIn("content", sig_mig.parameters)
        self.assertEqual(sig_mig.parameters["content"].default, "")
        self.assertIn("apply", sig_mig.parameters)
        self.assertFalse(sig_mig.parameters["apply"].default)

        sig_comp = inspect.signature(search_components)
        self.assertIn("action", sig_comp.parameters)
        self.assertEqual(sig_comp.parameters["action"].default, "search")
        self.assertIn("query", sig_comp.parameters)
        self.assertEqual(sig_comp.parameters["query"].default, "")
        self.assertIn("category", sig_comp.parameters)
        self.assertEqual(sig_comp.parameters["category"].default, "")
        self.assertIn("platform", sig_comp.parameters)
        self.assertEqual(sig_comp.parameters["platform"].default, "")
        self.assertIn("component_id", sig_comp.parameters)
        self.assertEqual(sig_comp.parameters["component_id"].default, "")
        self.assertIn("limit", sig_comp.parameters)
        self.assertEqual(sig_comp.parameters["limit"].default, 20)
        self.assertIn("offset", sig_comp.parameters)
        self.assertEqual(sig_comp.parameters["offset"].default, 0)

        sig_sec = inspect.signature(manage_secrets)
        self.assertIn("action", sig_sec.parameters)
        self.assertEqual(sig_sec.parameters["action"].default, "list")
        self.assertIn("key", sig_sec.parameters)
        self.assertEqual(sig_sec.parameters["key"].default, "")
        self.assertIn("value", sig_sec.parameters)
        self.assertEqual(sig_sec.parameters["value"].default, "")
        self.assertIn("ssid", sig_sec.parameters)
        self.assertEqual(sig_sec.parameters["ssid"].default, "")
        self.assertIn("psk", sig_sec.parameters)
        self.assertEqual(sig_sec.parameters["psk"].default, "")
        self.assertIn("password", sig_sec.parameters)
        self.assertEqual(sig_sec.parameters["password"].default, "")

        sig_host = inspect.signature(get_host_info)
        self.assertIn("action", sig_host.parameters)
        self.assertEqual(sig_host.parameters["action"].default, "version")

        sig_lbl = inspect.signature(manage_labels)
        self.assertIn("action", sig_lbl.parameters)
        self.assertEqual(sig_lbl.parameters["action"].default, "list")
        self.assertIn("label_id", sig_lbl.parameters)
        self.assertEqual(sig_lbl.parameters["label_id"].default, "")
        self.assertIn("name", sig_lbl.parameters)
        self.assertEqual(sig_lbl.parameters["name"].default, "")
        self.assertIn("color", sig_lbl.parameters)
        self.assertEqual(sig_lbl.parameters["color"].default, "")

        sig_bulk = inspect.signature(batch_manage_devices)
        self.assertIn("action", sig_bulk.parameters)
        self.assertEqual(sig_bulk.parameters["action"].default, "archive")
        self.assertIn("configurations", sig_bulk.parameters)
        self.assertEqual(sig_bulk.parameters["configurations"].default, None)
        self.assertIn("label_ids", sig_bulk.parameters)
        self.assertEqual(sig_bulk.parameters["label_ids"].default, None)
        self.assertIn("updates", sig_bulk.parameters)
        self.assertEqual(sig_bulk.parameters["updates"].default, None)

        sig_tb = inspect.signature(troubleshoot_device)
        self.assertIn("configuration", sig_tb.parameters)
        self.assertEqual(sig_tb.parameters["configuration"].default, "")
        self.assertIn("action", sig_tb.parameters)
        self.assertEqual(sig_tb.parameters["action"].default, "probe")

        sig_vh = inspect.signature(manage_version_history)
        self.assertIn("action", sig_vh.parameters)
        self.assertEqual(sig_vh.parameters["action"].default, "log")
        self.assertIn("configuration", sig_vh.parameters)
        self.assertEqual(sig_vh.parameters["configuration"].default, "")
        self.assertIn("sha", sig_vh.parameters)
        self.assertEqual(sig_vh.parameters["sha"].default, "")

        sig_auto = inspect.signature(manage_automations)
        self.assertIn("action", sig_auto.parameters)
        self.assertEqual(sig_auto.parameters["action"].default, "parse")
        self.assertIn("configuration", sig_auto.parameters)
        self.assertEqual(sig_auto.parameters["configuration"].default, "")
        self.assertIn("component_id", sig_auto.parameters)
        self.assertEqual(sig_auto.parameters["component_id"].default, "")
        self.assertIn("trigger", sig_auto.parameters)
        self.assertEqual(sig_auto.parameters["trigger"].default, "")
        self.assertIn("expected", sig_auto.parameters)
        self.assertEqual(sig_auto.parameters["expected"].default, None)
        self.assertIn("apply", sig_auto.parameters)
        self.assertEqual(sig_auto.parameters["apply"].default, False)
        self.assertIn("include_nested", sig_auto.parameters)
        self.assertTrue(sig_auto.parameters["include_nested"].default)

        sig_bin = inspect.signature(get_firmware_binaries)
        self.assertIn("configuration", sig_bin.parameters)
        self.assertIn("action", sig_bin.parameters)
        self.assertEqual(sig_bin.parameters["action"].default, "list")
        self.assertIn("file", sig_bin.parameters)
        self.assertEqual(sig_bin.parameters["file"].default, "")
        self.assertIn("save_path", sig_bin.parameters)
        self.assertEqual(sig_bin.parameters["save_path"].default, "")
        self.assertIn("include_metadata", sig_bin.parameters)
        self.assertTrue(sig_bin.parameters["include_metadata"].default)

        sig_rb = inspect.signature(manage_remote_build)
        self.assertIn("action", sig_rb.parameters)
        self.assertEqual(sig_rb.parameters["action"].default, "get_settings")
        self.assertIn("enabled", sig_rb.parameters)
        self.assertEqual(sig_rb.parameters["enabled"].default, None)
        self.assertIn("hostname", sig_rb.parameters)
        self.assertEqual(sig_rb.parameters["hostname"].default, "")
        self.assertIn("peer_id", sig_rb.parameters)
        self.assertEqual(sig_rb.parameters["peer_id"].default, "")
        self.assertIn("dashboard_id", sig_rb.parameters)
        self.assertEqual(sig_rb.parameters["dashboard_id"].default, "")
        self.assertIn("pin_sha256", sig_rb.parameters)
        self.assertEqual(sig_rb.parameters["pin_sha256"].default, "")

    def test_manage_device_config_validation(self):
        """Проверка локальной валидации аргументов в manage_device_config."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(manage_device_config(action="unknown_action", configuration="test.yaml"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Update без content
            res_no_content = loop.run_until_complete(manage_device_config(action="update", configuration="test.yaml"))
            self.assertIn("необходимо указать параметр content", res_no_content)

            # 3. Create без content и без board_id
            res_no_create = loop.run_until_complete(manage_device_config(action="create", configuration="test.yaml"))
            self.assertIn("необходимо указать либо параметр content", res_no_create)

            # 4. Rename без new_name
            res_no_rename = loop.run_until_complete(manage_device_config(action="rename", configuration="test.yaml"))
            self.assertIn("необходимо указать параметр new_name", res_no_rename)

            # 5. Add_component без component_id
            res_no_comp = loop.run_until_complete(manage_device_config(action="add_component", configuration="test.yaml"))
            self.assertIn("необходимо указать параметр component_id", res_no_comp)
        finally:
            loop.close()

    def test_manage_build_jobs_validation(self):
        """Проверка локальной валидации аргументов в manage_build_jobs."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(manage_build_jobs(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Get без job_id
            res_no_jid = loop.run_until_complete(manage_build_jobs(action="get"))
            self.assertIn("необходимо указать параметр job_id", res_no_jid)

            # 3. Cancel без job_id
            res_no_cancel_jid = loop.run_until_complete(manage_build_jobs(action="cancel"))
            self.assertIn("необходимо указать параметр job_id", res_no_cancel_jid)

            # 4. Clean без configuration
            res_no_cfg = loop.run_until_complete(manage_build_jobs(action="clean"))
            self.assertIn("необходимо указать параметр configuration", res_no_cfg)

            # 5. Clear_queued без configuration
            res_no_queued_cfg = loop.run_until_complete(manage_build_jobs(action="clear_queued"))
            self.assertIn("необходимо указать параметр configuration", res_no_queued_cfg)

            # 6. Analyze_memory без configuration
            res_no_mem_cfg = loop.run_until_complete(manage_build_jobs(action="analyze_memory"))
            self.assertIn("необходимо указать параметр configuration", res_no_mem_cfg)
        finally:
            loop.close()

    def test_migrate_device_config_validation(self):
        """Проверка локальной валидации аргументов в migrate_device_config."""
        loop = asyncio.new_event_loop()
        try:
            # Вызов без configuration и content
            res_no_args = loop.run_until_complete(migrate_device_config())
            self.assertIn("необходимо указать либо параметр 'configuration'", res_no_args)
        finally:
            loop.close()

    def test_search_components_validation(self):
        """Проверка локальной валидации аргументов в search_components."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(search_components(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Get без component_id и query
            res_no_id = loop.run_until_complete(search_components(action="get"))
            self.assertIn("необходимо указать параметр 'component_id' или 'query'", res_no_id)
        finally:
            loop.close()

    def test_manage_secrets_validation(self):
        """Проверка локальной валидации аргументов в manage_secrets."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(manage_secrets(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Set без key или без value
            res_no_key = loop.run_until_complete(manage_secrets(action="set", value="abc"))
            self.assertIn("необходимо указать оба параметра", res_no_key)

            # 3. Set_wifi без ssid
            res_no_ssid = loop.run_until_complete(manage_secrets(action="set_wifi"))
            self.assertIn("необходимо указать параметр 'ssid'", res_no_ssid)
        finally:
            loop.close()

    def test_get_host_info_validation(self):
        """Проверка локальной валидации аргументов в get_host_info."""
        loop = asyncio.new_event_loop()
        try:
            res_unknown = loop.run_until_complete(get_host_info(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)
        finally:
            loop.close()

    def test_manage_labels_validation(self):
        """Проверка локальной валидации аргументов в manage_labels."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(manage_labels(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Create без name
            res_no_name = loop.run_until_complete(manage_labels(action="create"))
            self.assertIn("необходимо указать параметр 'name'", res_no_name)

            # 3. Update без label_id
            res_no_lid = loop.run_until_complete(manage_labels(action="update", name="Tag"))
            self.assertIn("необходимо указать параметр 'label_id'", res_no_lid)

            # 4. Update без name и без color
            res_no_upd = loop.run_until_complete(manage_labels(action="update", label_id="abc"))
            self.assertIn("необходимо указать хотя бы один изменяемый параметр", res_no_upd)

            # 5. Delete без label_id
            res_no_del_lid = loop.run_until_complete(manage_labels(action="delete"))
            self.assertIn("необходимо указать параметр 'label_id'", res_no_del_lid)
        finally:
            loop.close()

    def test_batch_manage_devices_validation(self):
        """Проверка локальной валидации аргументов в batch_manage_devices."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(batch_manage_devices(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Archive без configurations
            res_no_arc_cfg = loop.run_until_complete(batch_manage_devices(action="archive"))
            self.assertIn("необходимо передать список 'configurations'", res_no_arc_cfg)

            # 3. Delete без configurations
            res_no_del_cfg = loop.run_until_complete(batch_manage_devices(action="delete"))
            self.assertIn("необходимо передать список 'configurations'", res_no_del_cfg)

            # 4. Set_labels без configurations и без updates
            res_no_lbl_args = loop.run_until_complete(batch_manage_devices(action="set_labels"))
            self.assertIn("необходимо передать либо 'configurations'", res_no_lbl_args)
        finally:
            loop.close()

    def test_troubleshoot_device_validation(self):
        """Проверка локальной валидации аргументов в troubleshoot_device."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(troubleshoot_device(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Probe без configuration
            res_no_cfg = loop.run_until_complete(troubleshoot_device(action="probe"))
            self.assertIn("необходимо указать параметр 'configuration'", res_no_cfg)
        finally:
            loop.close()

    def test_manage_version_history_validation(self):
        """Проверка локальной валидации аргументов в manage_version_history."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(manage_version_history(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Show без configuration
            res_no_cfg = loop.run_until_complete(manage_version_history(action="show"))
            self.assertIn("необходимо указать параметр 'configuration'", res_no_cfg)

            # 3. Restore без configuration
            res_no_res_cfg = loop.run_until_complete(manage_version_history(action="restore", sha="123456"))
            self.assertIn("необходимо указать параметр 'configuration'", res_no_res_cfg)

            # 4. Restore без sha
            res_no_res_sha = loop.run_until_complete(manage_version_history(action="restore", configuration="test.yaml"))
            self.assertIn("необходимо указать хэш коммита", res_no_res_sha)
        finally:
            loop.close()

    def test_manage_automations_validation(self):
        """Проверка локальной валидации аргументов в manage_automations."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(manage_automations(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. Parse без configuration
            res_no_parse_cfg = loop.run_until_complete(manage_automations(action="parse"))
            self.assertIn("необходимо указать параметр 'configuration'", res_no_parse_cfg)

            # 3. Upsert без component_id
            res_no_cid = loop.run_until_complete(manage_automations(action="upsert", configuration="test.yaml"))
            self.assertIn("необходимо указать параметр 'component_id'", res_no_cid)

            # 4. Upsert без trigger
            res_no_trig = loop.run_until_complete(manage_automations(action="upsert", configuration="test.yaml", component_id="sw1"))
            self.assertIn("необходимо указать параметр 'trigger'", res_no_trig)

            # 5. Upsert без automation dict
            res_no_auto = loop.run_until_complete(manage_automations(action="upsert", configuration="test.yaml", component_id="sw1", trigger="on_turn_on"))
            self.assertIn("необходимо указать словарь 'automation'", res_no_auto)

            # 6. Delete без trigger
            res_del_no_trig = loop.run_until_complete(manage_automations(action="delete", configuration="test.yaml", component_id="sw1"))
            self.assertIn("необходимо указать параметр 'trigger'", res_del_no_trig)

            # 7. Docs без refs
            res_docs_no_refs = loop.run_until_complete(manage_automations(action="docs"))
            self.assertIn("необходимо указать параметр 'refs'", res_docs_no_refs)
        finally:
            loop.close()

    def test_get_firmware_binaries_validation(self):
        """Проверка локальной валидации аргументов в get_firmware_binaries."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Без configuration
            res_no_cfg = loop.run_until_complete(get_firmware_binaries(configuration=""))
            self.assertIn("обязателен для работы с артефактами", res_no_cfg)

            # 2. Неизвестное действие
            res_unknown = loop.run_until_complete(get_firmware_binaries(configuration="test.yaml", action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 3. Token без file
            res_no_tok_file = loop.run_until_complete(get_firmware_binaries(configuration="test.yaml", action="token", file=""))
            self.assertIn("необходимо указать параметр 'file'", res_no_tok_file)

            # 4. Download без file
            res_no_down_file = loop.run_until_complete(get_firmware_binaries(configuration="test.yaml", action="download", file=""))
            self.assertIn("необходимо указать параметр 'file'", res_no_down_file)
        finally:
            loop.close()

    def test_manage_remote_build_validation(self):
        """Проверка локальной валидации аргументов в manage_remote_build."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Неизвестное действие
            res_unknown = loop.run_until_complete(manage_remote_build(action="unknown_action"))
            self.assertIn("неизвестное действие", res_unknown)

            # 2. preview_pair без hostname
            res_no_host = loop.run_until_complete(manage_remote_build(action="preview_pair", hostname=""))
            self.assertIn("необходимо указать параметр 'hostname'", res_no_host)

            # 3. request_pair без hostname
            res_no_req_host = loop.run_until_complete(manage_remote_build(action="request_pair", hostname=""))
            self.assertIn("необходимо указать параметр 'hostname'", res_no_req_host)

            # 4. approve_peer без peer_id
            res_no_pid = loop.run_until_complete(manage_remote_build(action="approve_peer", peer_id=""))
            self.assertIn("необходимо указать параметр 'peer_id'", res_no_pid)

            # 5. unpair без peer_id
            res_no_unpair_pid = loop.run_until_complete(manage_remote_build(action="unpair", peer_id=""))
            self.assertIn("необходимо указать параметр 'peer_id'", res_no_unpair_pid)
        finally:
            loop.close()

    def test_validate_hardware_pinout_unit(self):
        """Модульный тест инструмента validate_hardware_pinout: правила Flash, Input-only, дубликаты пинов и I2C коллизии."""
        loop = asyncio.new_event_loop()
        try:
            # 1. Вызов без параметров
            res_no_params = loop.run_until_complete(validate_hardware_pinout())
            self.assertIn("необходимо указать либо параметр configuration", res_no_params)

            # 2. YAML с фатальными конфликтами
            bad_yaml = """
esphome:
  name: bad-esp32
esp32:
  board: esp32dev
  framework:
    type: esp-idf

i2c:
  sda: GPIO21
  scl: GPIO22

sensor:
  - platform: bme280_i2c
    temperature:
      name: "Temp 1"
    address: 0x76
  - platform: bmp280
    temperature:
      name: "Temp 2"
    address: 0x76

output:
  - platform: gpio
    pin: GPIO6
    id: led_flash
  - platform: gpio
    pin: GPIO34
    id: led_input_only
  - platform: gpio
    pin: GPIO18
    id: out_1
  - platform: gpio
    pin: GPIO18
    id: out_2
"""
            res_bad = loop.run_until_complete(validate_hardware_pinout(content=bad_yaml))
            self.assertIn("ОБНАРУЖЕНЫ КРИТИЧЕСКИЕ АППАРАТНЫЕ ОШИБКИ", res_bad)
            self.assertIn("Критические аппаратные конфликты (FATAL)", res_bad)
            self.assertIn("SPI Flash", res_bad)
            self.assertIn("Input-only", res_bad)
            self.assertIn("одновременно назначен нескольким компонентам", res_bad)
            self.assertIn("0x76", res_bad)
            self.assertIn("КОЛЛИЗИЯ", res_bad)

            # 3. Чистый корректный YAML без предупреждений
            clean_yaml = """
esphome:
  name: clean-esp32
esp32:
  board: esp32dev

output:
  - platform: gpio
    pin: GPIO16
    id: my_led

binary_sensor:
  - platform: gpio
    pin:
      number: GPIO17
      inverted: true
    id: btn
"""
            res_clean = loop.run_until_complete(validate_hardware_pinout(content=clean_yaml))
            self.assertIn("PASSED", res_clean)
            self.assertIn("GPIO16", res_clean)
            self.assertIn("GPIO17", res_clean)
            self.assertNotIn("FATAL", res_clean)
        finally:
            loop.close()

    def test_analyze_canary_health_unit(self):
        """Модульный тест детектора сбоев Canary Watchdog (Guru Meditation, Backtrace, WDT, Bootloop, Safe Mode)."""
        # 1. Штатный стабильный лог
        clean_logs = [
            "[I][app:102]: ESPHome version 2026.10.0 compiled on Oct 2 2026",
            "[I][wifi:600]: WiFi Connected! IP: 192.168.1.105",
            "[D][sensor:120]: Temperature: 22.4 C",
            "[I][ota:045]: OTA version 2.0 ready"
        ]
        h_clean = analyze_canary_health(clean_logs)
        self.assertTrue(h_clean["is_healthy"])
        self.assertEqual(len(h_clean["crash_markers"]), 0)
        self.assertFalse(h_clean["in_safe_mode"])

        # 2. Guru Meditation Panic и Backtrace
        panic_logs = [
            "Guru Meditation Error: Core 0 panic'ed (LoadProhibited). Exception was unhandled.",
            "Backtrace: 0x400d1234:0x3ffb1234 0x400d5678:0x3ffb5678"
        ]
        h_panic = analyze_canary_health(panic_logs)
        self.assertFalse(h_panic["is_healthy"])
        self.assertGreaterEqual(len(h_panic["crash_markers"]), 2)
        self.assertEqual(len(h_panic["backtrace_lines"]), 1)

        # 3. Abort / Assertion failure
        abort_logs = ["abort() was called at PC 0x40081234 on core 0"]
        h_abort = analyze_canary_health(abort_logs)
        self.assertFalse(h_abort["is_healthy"])

        # 4. Watchdog Reset & Bootloop (>2 рестарта)
        bootloop_logs = [
            "rst:0x1 (POWERON_RESET)",
            "rst:0x10 (RTCWDT_RTC_RESET)",
            "rst:0x10 (RTCWDT_RTC_RESET)"
        ]
        h_bootloop = analyze_canary_health(bootloop_logs)
        self.assertFalse(h_bootloop["is_healthy"])
        self.assertTrue(any("Bootloop" in m for m in h_bootloop["crash_markers"]))

        # 5. Safe Mode
        safemode_logs = ["WARNING: ESPHome is in safe mode!"]
        h_safe = analyze_canary_health(safemode_logs)
        self.assertFalse(h_safe["is_healthy"])
        self.assertTrue(h_safe["in_safe_mode"])

    def test_edit_friendly_name_and_rename_validation_unit(self):
        """Модульный тест валидации аргументов edit_friendly_name и rename в manage_device_config."""
        loop = asyncio.new_event_loop()
        try:
            res_no_friendly = loop.run_until_complete(
                manage_device_config(action="edit_friendly_name", configuration="test.yaml")
            )
            self.assertIn("необходимо указать параметр new_friendly_name", res_no_friendly)

            res_no_rename = loop.run_until_complete(
                manage_device_config(action="rename", configuration="test.yaml", new_name="")
            )
            self.assertIn("необходимо указать параметр new_name", res_no_rename)
        finally:
            loop.close()

    def test_signed_ota_safety_unit(self):
        """Модульный тест проверки безопасности Signed OTA (is_serial_port и evaluate_signed_ota_safety)."""
        self.assertFalse(is_serial_port("OTA"))
        self.assertFalse(is_serial_port("192.168.1.105"))
        self.assertFalse(is_serial_port("test.local"))
        self.assertTrue(is_serial_port("/dev/ttyUSB0"))
        self.assertTrue(is_serial_port("/dev/cu.usbserial-1410"))
        self.assertTrue(is_serial_port("COM3"))

        dev_conflict = {
            "configuration": "test.yaml",
            "name": "test",
            "ota_signing_key": False,
            "runtime_state": {"ota_signed": True}
        }
        # 1. Блокировка при прошивке по OTA без ключа подписи
        ok_ota, msg_ota = evaluate_signed_ota_safety(dev_conflict, "OTA")
        self.assertFalse(ok_ota)
        self.assertIn("Отказ безопасности Signed OTA", msg_ota)
        self.assertIn("signing_key", msg_ota)

        # 2. Блокировка при прошивке по IP без ключа подписи
        ok_ip, _ = evaluate_signed_ota_safety(dev_conflict, "192.168.1.50")
        self.assertFalse(ok_ip)

        # 3. Разрешение прошивки через проводной порт USB/Serial
        ok_ser, msg_ser = evaluate_signed_ota_safety(dev_conflict, "/dev/ttyUSB0")
        self.assertTrue(ok_ser)
        self.assertEqual(msg_ser, "OK")

        # 4. Разрешение при наличии ключа подписи в YAML
        dev_signed_ok = {
            "configuration": "test.yaml",
            "ota_signing_key": True,
            "runtime_state": {"ota_signed": True}
        }
        ok_both, _ = evaluate_signed_ota_safety(dev_signed_ok, "OTA")
        self.assertTrue(ok_both)

        # 5. Разрешение для обычных неподписанных устройств
        dev_unsigned = {
            "configuration": "test.yaml",
            "ota_signing_key": False,
            "runtime_state": {"ota_signed": False}
        }
        ok_unsigned, _ = evaluate_signed_ota_safety(dev_unsigned, "OTA")
        self.assertTrue(ok_unsigned)

    def test_device_components_extraction_and_validation_unit(self):
        """Модульный тест извлечения компонентов устройства (extract_yaml_component_ids и валидация device_components)."""
        loop = asyncio.new_event_loop()
        try:
            res_no_cfg = loop.run_until_complete(
                search_components(action="device_components", configuration="")
            )
            self.assertIn("необходимо указать параметр 'configuration'", res_no_cfg)
        finally:
            loop.close()

        sample_yaml = """
esphome:
  name: test-node
substitutions:
  dev_name: test
esp32:
  board: esp32dev
wifi:
  ssid: !secret wifi_ssid
api:
ota:
  - platform: esphome
i2c:
  sda: GPIO21
  scl: GPIO22
sensor:
  - platform: bme280_i2c
  - platform: uptime
switch:
  - platform: gpio
"""
        extracted = extract_yaml_component_ids(sample_yaml)
        self.assertNotIn("esphome", extracted)
        self.assertNotIn("substitutions", extracted)
        self.assertIn("esp32", extracted)
        self.assertIn("wifi", extracted)
        self.assertIn("api", extracted)
        self.assertIn("ota.esphome", extracted)
        self.assertIn("i2c", extracted)
        self.assertIn("sensor.bme280_i2c", extracted)
        self.assertIn("sensor.uptime", extracted)
        self.assertIn("switch.gpio", extracted)

    def test_load_env_config_ssl_false_unit(self):
        """Проверка, что явное ssl = false в .env не сбрасывается в None."""
        import tempfile
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            env_path = os.path.join(tmpdir, ".env")
            with open(env_path, "w", encoding="utf-8") as f:
                f.write('host = "10.0.0.5"\nport = 8443\nssl = false\n')
            # Временно подменяем __file__ у модуля server, чтобы читал .env только из tmpdir
            import server as srv_mod
            orig_file = srv_mod.__file__
            try:
                os.chdir(tmpdir)
                srv_mod.__file__ = os.path.join(tmpdir, "server.py")
                host, port, ssl_flag = load_env_config()
                self.assertEqual(host, "10.0.0.5")
                self.assertEqual(port, 8443)
                self.assertIs(ssl_flag, False)
            finally:
                srv_mod.__file__ = orig_file
                os.chdir(orig_cwd)

    def test_resolve_configuration_subfolders_unit(self):
        """Проверка нормализации путей с подпапками devices/ и пробелами."""
        self.assertEqual(resolve_configuration("devices/lights/desk.yaml"), "devices/lights/desk.yaml")
        self.assertEqual(resolve_configuration("config/devices/lights/desk.yaml"), "devices/lights/desk.yaml")
        self.assertEqual(resolve_configuration("  ./config/test.yaml  "), "test.yaml")
        self.assertEqual(resolve_configuration("config/test.yaml"), "test.yaml")

    def test_format_ws_error_unit(self):
        """Проверка диагностики кодов ошибок API 1.30.2."""
        msg_peer = format_ws_error({"error_code": "no_compatible_peer", "details": "No builder online"})
        self.assertIn("no_compatible_peer", msg_peer)
        self.assertIn("force_local=True", msg_peer)

        msg_pre = format_ws_error({"error_code": "precondition_failed", "details": "ESPHome < 2026.12.0"})
        self.assertIn("precondition_failed", msg_pre)
        self.assertIn("prune_build_env", msg_pre)

        msg_dup = format_ws_error({"error_code": "already_exists", "details": "File exists"})
        self.assertIn("already_exists", msg_dup)

    def test_manage_package_files_validation_unit(self):
        """Проверка локальной валидации всех 6 действий manage_package_files."""
        loop = asyncio.new_event_loop()
        try:
            r_bad = loop.run_until_complete(manage_package_files(action="unknown"))
            self.assertIn("неизвестное действие", r_bad)

            r_create_no_path = loop.run_until_complete(manage_package_files(action="create", content="wifi: {}"))
            self.assertIn("'path'", r_create_no_path)

            r_create_no_content = loop.run_until_complete(manage_package_files(action="create", path="packages/a.yaml", content="   "))
            self.assertIn("'content'", r_create_no_content)

            r_del = loop.run_until_complete(manage_package_files(action="delete"))
            self.assertIn("'path'", r_del)

            r_ren = loop.run_until_complete(manage_package_files(action="rename", path="packages/a.yaml"))
            self.assertIn("'new_path'", r_ren)

            r_use = loop.run_until_complete(manage_package_files(action="usage"))
            self.assertIn("'path'", r_use)

            r_dep = loop.run_until_complete(manage_package_files(action="dependencies"))
            self.assertIn("'configuration'", r_dep)
        finally:
            loop.close()

    def test_manage_device_config_edit_and_hash_unit(self):
        """Проверка compute_config_sha256, apply_config_edits и валидации action='edit'."""
        yaml_a = "esphome:\n  name: node-a\nlogger:\n"
        yaml_crlf = "esphome:\r\n  name: node-a\r\nlogger:\r\n\r\n"
        hash_a = compute_config_sha256(yaml_a)
        self.assertEqual(hash_a, compute_config_sha256(yaml_crlf))
        self.assertEqual(len(hash_a), 64)

        # Успешная замена
        updated, new_hash = apply_config_edits(
            yaml_a,
            [{"old_text": "name: node-a", "new_text": "name: node-b"}],
            expected_hash=hash_a,
        )
        self.assertIn("name: node-b", updated)
        self.assertNotEqual(new_hash, hash_a)

        # Неверный expected_hash
        with self.assertRaises(ValueError) as ctx_hash:
            apply_config_edits(yaml_a, [{"old_text": "name: node-a", "new_text": "name: node-b"}], expected_hash="deadbeef")
        self.assertIn("precondition_failed", str(ctx_hash.exception))

        # 0 совпадений
        with self.assertRaises(ValueError) as ctx_zero:
            apply_config_edits(yaml_a, [{"old_text": "missing_key", "new_text": "x"}])
        self.assertIn("не найден", str(ctx_zero.exception))

        # >1 совпадений
        dup_yaml = "a: 1\nb: 1\n"
        with self.assertRaises(ValueError) as ctx_multi:
            apply_config_edits(dup_yaml, [{"old_text": "1", "new_text": "2"}])
        self.assertIn("2 раз", str(ctx_multi.exception))

        # Пустой результат
        with self.assertRaises(ValueError) as ctx_empty:
            apply_config_edits("hello", [{"old_text": "hello", "new_text": "   "}])
        self.assertIn("invalid_args", str(ctx_empty.exception))

        # Валидация инструмента
        loop = asyncio.new_event_loop()
        try:
            r_no_edits = loop.run_until_complete(manage_device_config(action="edit", configuration="test.yaml"))
            self.assertIn("edits", r_no_edits)
            r_bad_edit = loop.run_until_complete(manage_device_config(action="edit", configuration="test.yaml", edits=[{"old_text": "", "new_text": "x"}]))
            self.assertIn("old_text", r_bad_edit)
        finally:
            loop.close()

    def test_stream_device_logs_filter_unit(self):
        """Проверка фильтрации строк лога ESPHome по level/tags и валидации аргументов."""
        line_err = "[10:00:01][E][wifi:123]: Connection lost"
        line_warn = "[10:00:02][W][sensor:045]: Timeout"
        line_dbg = "[10:00:03][D][wifi:200]: Signal -60 dBm"
        line_state = "[S][sensor:temp]: 23.4"
        line_cli = "INFO Starting log output from test.local..."

        self.assertEqual(filter_esphome_log_line(line_err, "WARN"), (True, True))
        self.assertEqual(filter_esphome_log_line(line_warn, "WARN"), (True, True))
        self.assertEqual(filter_esphome_log_line(line_dbg, "WARN"), (True, False))
        self.assertEqual(filter_esphome_log_line(line_dbg, "", ["WIFI"]), (True, True))
        self.assertEqual(filter_esphome_log_line(line_warn, "", ["wifi"]), (True, False))
        self.assertEqual(filter_esphome_log_line(line_state, "INFO"), (False, False))
        self.assertEqual(filter_esphome_log_line(line_cli, "INFO"), (False, False))
        self.assertEqual(filter_esphome_log_line(line_cli), (False, True))

        loop = asyncio.new_event_loop()
        try:
            r_lvl = loop.run_until_complete(stream_device_logs(configuration="test.yaml", level="TRACE"))
            self.assertIn("недопустимый уровень", r_lvl)
            r_tags = loop.run_until_complete(stream_device_logs(configuration="test.yaml", tags=[f"t{i}" for i in range(21)]))
            self.assertIn("не более 20 тегов", r_tags)
        finally:
            loop.close()

    def test_prompts_valid_actions_unit(self):
        """Проверка, что встроенные промпты используют валидные action для manage_version_history."""
        p_trouble = prompt_troubleshoot_offline_device("test.yaml")
        self.assertNotIn('action="list_versions"', p_trouble)
        self.assertNotIn('action="get_diff"', p_trouble)
        self.assertIn('action="log"', p_trouble)
        self.assertIn('action="diff"', p_trouble)

        p_upgrade = prompt_safe_firmware_upgrade("test.yaml")
        self.assertNotIn('action="list_versions"', p_upgrade)
        self.assertIn('action="log"', p_upgrade)

    def test_authenticate_esphome_requires_auth_false_unit(self):
        """Проверка различия между отключённой авторизацией (requires_auth=false) и not_authenticated."""
        from unittest.mock import patch

        class _FakeWS:
            def __init__(self, first_msg, responses=None):
                self._first_msg = first_msg
                self._responses = list(responses or [])
                self.sent = []

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def recv(self):
                return json.dumps(self._first_msg)

            async def send(self, msg):
                self.sent.append(json.loads(msg))

            def __aiter__(self):
                self._iter = iter(self._responses)
                return self

            async def __anext__(self):
                try:
                    return json.dumps(next(self._iter))
                except StopIteration:
                    raise StopAsyncIteration

        loop = asyncio.new_event_loop()
        try:
            # 1. requires_auth=False для всех трёх действий
            for act, expected in (
                ("login", "не требует аутентификации"),
                ("refresh", "отключена"),
                ("logout", "отключена"),
            ):
                fake_ws = _FakeWS({"requires_auth": False})
                with patch("server.websockets.connect", return_value=fake_ws):
                    res = loop.run_until_complete(
                        authenticate_esphome(action=act, token="tok")
                    )
                self.assertIn("requires_auth=false", res)
                self.assertIn(expected, res)
                self.assertEqual(fake_ws.sent, [])

            # 2. requires_auth=True и not_authenticated -> сообщение об ошибке аутентификации
            fake_ws_auth = _FakeWS(
                {"requires_auth": True},
                [{"message_id": "auth_refresh_1", "error_code": "not_authenticated", "details": "invalid"}],
            )
            with patch("server.websockets.connect", return_value=fake_ws_auth):
                res_err = loop.run_until_complete(
                    authenticate_esphome(action="refresh", token="bad-tok")
                )
            self.assertIn("Ошибка аутентификации", res_err)
        finally:
            loop.close()

    def test_mcp_resources_and_templates_exposure_unit(self):
        """Проверка экспозиции статического ресурса и трёх шаблонных URI в FastMCP."""
        loop = asyncio.new_event_loop()
        try:
            resources = loop.run_until_complete(mcp.list_resources())
            templates = loop.run_until_complete(mcp.list_resource_templates())
        finally:
            loop.close()

        res_uris = [str(r.uri) for r in resources]
        tmpl_uris = [t.uriTemplate for t in templates]
        self.assertIn("esphome://devices", res_uris)
        self.assertIn("esphome://configs/{configuration}", tmpl_uris)
        self.assertIn("esphome://components/{component_id}", tmpl_uris)
        self.assertIn("esphome://boards/{board_id}", tmpl_uris)

        dev_res = next(r for r in resources if str(r.uri) == "esphome://devices")
        self.assertIn("esphome://configs/{configuration}", dev_res.description or "")
        self.assertIn("esphome://components/{component_id}", dev_res.description or "")
        self.assertIn("esphome://boards/{board_id}", dev_res.description or "")

    def test_manage_automations_action_node_and_nested_triggers_unit(self):
        """Проверка валидации ActionNode в upsert и сканера вложенных триггеров YAML."""
        # 1. Корректный payload
        ok_payload = {
            "trigger_id": "switch.on_turn_on",
            "trigger_params": {},
            "actions": [{"action_id": "logger.log", "params": {"format": "ON"}, "conditions": []}],
        }
        self.assertIsNone(_validate_automation_payload(ok_payload))

        # 2. Некорректный payload (action/id вместо action_id)
        bad_payload = {
            "trigger_id": "switch.on_turn_on",
            "actions": [{"action": "logger.log", "id": "log1"}],
        }
        err_msg = _validate_automation_payload(bad_payload)
        self.assertIsNotNone(err_msg)
        self.assertIn("action_id", err_msg)
        self.assertIn("ActionNode", err_msg)

        # 3. Проверка ранней валидации внутри manage_automations(upsert)
        loop = asyncio.new_event_loop()
        try:
            res = loop.run_until_complete(
                manage_automations(
                    action="upsert",
                    configuration="test.yaml",
                    component_id="relay_switch",
                    trigger="on_turn_on",
                    automation=bad_payload,
                )
            )
            self.assertIn("action_id", res)
        finally:
            loop.close()

        # 4. Сканер вложенных триггеров (binary_sensor -> stream_server -> connected -> on_press/on_release)
        sample_yaml = (
            "binary_sensor:\n"
            "  - platform: stream_server\n"
            "    connected:\n"
            "      name: Connected\n"
            "      on_press:\n"
            "        - logger.log: \"Client connected\"\n"
            "      on_release:\n"
            "        - lambda: |-\n"
            "            on_fake_inside_lambda: true\n"
            "switch:\n"
            "  - platform: gpio\n"
            "    id: relay_switch\n"
            "    on_turn_on:\n"
            "      - logger.log: \"Already parsed\"\n"
        )
        # Строки 10-14 считаем уже покрытыми нативным AST
        nested = _scan_nested_yaml_triggers(sample_yaml, parsed_ranges=[(10, 14)])
        paths = [n["path"] for n in nested]
        self.assertEqual(len(nested), 2, nested)
        self.assertTrue(any("connected > on_press" in p for p in paths), paths)
        self.assertTrue(any("connected > on_release" in p for p in paths), paths)
        self.assertFalse(any("on_fake_inside_lambda" in p for p in paths), paths)
        self.assertFalse(any("on_turn_on" in p for p in paths), paths)

    def test_migrate_device_config_legacy_ota_unit(self):
        """Проверка локальной миграции legacy ota:, идемпотентности и предупреждения safe_mode."""
        # 1. Legacy ota: password:
        legacy_ota = 'ota:\n  password: "123"\napi:\n  encryption: {}\n'
        migrated, changes, warnings = apply_local_yaml_migrations(legacy_ota)
        self.assertIn("ota:\n  - platform: esphome\n    password: \"123\"\n", migrated)
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["scope"], "ota")
        self.assertEqual(warnings, [])

        # 2. Идемпотентность
        migrated2, changes2, warnings2 = apply_local_yaml_migrations(migrated)
        self.assertEqual(migrated2, migrated)
        self.assertEqual(changes2, [])
        self.assertEqual(warnings2, [])

        # 3. ota: !include не трогается
        inc_ota = "ota: !include packages/ota.yaml\n"
        migrated_inc, changes_inc, _ = apply_local_yaml_migrations(inc_ota)
        self.assertEqual(migrated_inc, inc_ota)
        self.assertEqual(changes_inc, [])

        # 4. safe_mode внутри legacy ota: вызывает предупреждение
        sm_ota = "ota:\n  safe_mode: true\n  password: \"secret\"\n"
        migrated_sm, changes_sm, warnings_sm = apply_local_yaml_migrations(sm_ota)
        self.assertIn("- platform: esphome", migrated_sm)
        self.assertEqual(len(changes_sm), 1)
        self.assertEqual(len(warnings_sm), 1)
        self.assertIn("safe_mode", warnings_sm[0])

    def test_ota_post_flash_hint_unit(self):
        """Проверка подсказки после OTA (без маркера 'ОШИБКА') и пропуска для serial-портов."""
        loop = asyncio.new_event_loop()
        try:
            ok_res = "Статус выполнения (firmware/install): УСПЕШНО\n\nЛог процесса:\nDone"
            # OTA с wait_for_online=False добавляет подсказку без слова ОШИБКА
            with_hint = loop.run_until_complete(
                _post_flash_ota_feedback(ok_res, "OTA", "localhost", 6052, "test.yaml", False, 20)
            )
            self.assertIn("wait_for_online=True", with_hint)
            self.assertIn("flash_canary_ota", with_hint)
            self.assertNotIn("ОШИБКА", with_hint)
            self.assertNotIn("Критическая ошибка", with_hint)

            # Serial-порт не получает OTA-подсказку
            serial_res = loop.run_until_complete(
                _post_flash_ota_feedback(ok_res, "/dev/ttyUSB0", "localhost", 6052, "test.yaml", False, 20)
            )
            self.assertEqual(serial_res, ok_res)

            # При неуспехе подсказка не добавляется
            err_res = "Статус выполнения (firmware/upload): ОШИБКА (failed)\n\nЛог процесса:\nTimeout"
            err_out = loop.run_until_complete(
                _post_flash_ota_feedback(err_res, "OTA", "localhost", 6052, "test.yaml", False, 20)
            )
            self.assertEqual(err_out, err_res)
        finally:
            loop.close()

    def test_manage_package_files_external_and_cleanup_unit(self):
        """Проверка нормализации внешних путей и безопасной очистки пустых подпапок."""
        import tempfile

        self.assertEqual(_normalize_rel_posix_path("../packages\\common.yaml"), "../packages/common.yaml")
        self.assertTrue(_is_external_package_path("../packages/common.yaml"))
        self.assertTrue(_is_external_package_path("/abs/path.yaml"))
        self.assertFalse(_is_external_package_path("packages/common.yaml"))

        with tempfile.TemporaryDirectory() as tmpdir:
            # 1. Пустая подпапка mcp_smoke_pkg/nested удаляется каскадно
            nested_dir = os.path.join(tmpdir, "mcp_smoke_pkg", "nested")
            os.makedirs(nested_dir)
            removed, status = _cleanup_empty_package_dirs("mcp_smoke_pkg/nested/tmp.yaml", "localhost", config_dir_override=tmpdir)
            self.assertEqual(status, "ok")
            self.assertEqual(removed, ["mcp_smoke_pkg/nested", "mcp_smoke_pkg"])
            self.assertFalse(os.path.exists(os.path.join(tmpdir, "mcp_smoke_pkg")))

            # 2. Защищённая подпапка devices/ не удаляется
            dev_sub = os.path.join(tmpdir, "devices", "empty")
            os.makedirs(dev_sub)
            removed_dev, _ = _cleanup_empty_package_dirs("devices/empty/a.yaml", "localhost", config_dir_override=tmpdir)
            self.assertEqual(removed_dev, [])
            self.assertTrue(os.path.isdir(dev_sub))

            # 3. Защищённая подпапка archive/ не удаляется
            arc_sub = os.path.join(tmpdir, "archive")
            os.makedirs(arc_sub)
            removed_arc, _ = _cleanup_empty_package_dirs("archive/a.yaml", "localhost", config_dir_override=tmpdir)
            self.assertEqual(removed_arc, [])
            self.assertTrue(os.path.isdir(arc_sub))

            # 4. Непустая подпапка не удаляется
            non_empty = os.path.join(tmpdir, "shared_pkg")
            os.makedirs(non_empty)
            with open(os.path.join(non_empty, "keep.yaml"), "w", encoding="utf-8") as f:
                f.write("esphome:\n")
            removed_ne, _ = _cleanup_empty_package_dirs("shared_pkg/deleted.yaml", "localhost", config_dir_override=tmpdir)
            self.assertEqual(removed_ne, [])
            self.assertTrue(os.path.isdir(non_empty))

        # 5. Удалённый хост -> отказ без обращения к локальной ФС
        removed_remote, st_remote = _cleanup_empty_package_dirs("pkg/a.yaml", "192.168.1.50")
        self.assertEqual(removed_remote, [])
        self.assertEqual(st_remote, "remote_host")

        # 6. Сопоставление относительного ../packages/... с абсолютным путём в files/dependencies
        ext_map = {"/repo/esphome/packages/common.yaml": ["test.yaml", "node2.yaml"]}
        usage_out = _format_external_usage_fallback("../packages/common.yaml", ext_map)
        self.assertIn("used_by`, 2", usage_out)
        self.assertIn("test.yaml", usage_out)
        self.assertIn("node2.yaml", usage_out)


class TestMCPServerIntegration(unittest.IsolatedAsyncioTestCase):
    """
    Интеграционные тесты работы MCP-сервера с ESPHome API.
    Адаптивно использует манифест test/test_devices.json при наличии.
    """

    def setUp(self):
        self.manifest = None
        self.safe_mode = True

        if os.path.isfile(MANIFEST_PATH):
            try:
                with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "devices" in data:
                        self.manifest = data
                        self.safe_mode = False
            except Exception as e:
                print(f"[TEST WARNING] Ошибка парсинга {MANIFEST_PATH}: {e}. Переход в Safe Mode.")
        else:
            print(f"[TEST WARNING] Файл манифеста {MANIFEST_PATH} не найден. Переход в Safe Mode.")

    async def test_safe_mode_or_full_pipeline(self):
        """
        Тестирование работы с ESPHome API.
        """
        print(f"\n--- Запуск тестов MCP-сервера (Safe Mode: {self.safe_mode}) ---")

        # 1. Проверка получения списка устройств (Read-only)
        list_res = await list_devices()
        self.assertIsInstance(list_res, str)
        print(f"✅ list_devices: {list_res[:100]}...")

        # 2. Проверка поиска по YAML (Read-only)
        search_res = await search_yaml_configs(query="esphome", context_lines=1)
        self.assertIsInstance(search_res, str)
        print(f"✅ search_yaml_configs: {search_res[:100]}...")

        # 3. Проверка информации о плате (Read-only)
        board_res = await get_board_info(action="get", board_id="esp32dev")
        self.assertIsInstance(board_res, str)
        print(f"✅ get_board_info: {board_res[:100]}...")

        if self.safe_mode or not self.manifest:
            print("ℹ️ Безопасный режим (Safe Mode): выполнены только read-only тесты, не меняющие состояние устройств.")
            return

        # Запуск тестов на основе манифеста устройств
        devices = self.manifest.get("devices", [])
        self.assertGreater(len(devices), 0, "Манифест устройств не должен быть пустым.")

        for dev in devices:
            cfg = dev.get("configuration")
            desc = dev.get("description", "")
            allow_compile = dev.get("allow_compile", False)
            allow_ota = dev.get("allow_ota_flash", False)

            print(f"\n📱 Тестирование устройства из манифеста: `{cfg}` ({desc})")

            # Валидация YAML
            val_res = await validate_yaml(cfg)
            self.assertIsInstance(val_res, str)
            print(f"  - validate_yaml ({cfg}): {val_res[:120]}...")

            # Чтение конфигурации через manage_device_config (action=get)
            get_cfg_res = await manage_device_config(action="get", configuration=cfg)
            self.assertIsInstance(get_cfg_res, str)
            print(f"  - manage_device_config (get, {cfg}): {get_cfg_res[:120]}...")

            # Компиляция при наличии флага allow_compile
            if allow_compile:
                print(f"  - Запуск компиляции firmware ({cfg}, force_local=False)...")
                compile_res = await compile_firmware(cfg, force_local=False)
                self.assertIsInstance(compile_res, str)
                print(f"  - compile_firmware ({cfg}): {compile_res[:150]}...")

            # OTA-прошивка при наличии флага allow_ota_flash
            if allow_ota:
                print(f"  - Запуск OTA прошивки ({cfg}, port='OTA', bootloader=False)...")
                ota_res = await flash_ota(cfg, port="OTA", bootloader=False)
                self.assertIsInstance(ota_res, str)
                print(f"  - flash_ota ({cfg}): {ota_res[:150]}...")

    async def test_device_config_crud_lifecycle(self):
        """
        Тестирование жизненного цикла управления конфигурацией (get, update, validate)
        на разрешенной Тестовой конфигурации (test.yaml) с гарантированным Teardown Guard.
        """
        cfg_file = "test.yaml"
        print(f"\n🔄 Запуск теста жизненного цикла конфигурации: `{cfg_file}`")

        # 1. Чтение оригинального содержимого test.yaml
        get_res = await manage_device_config(action="get", configuration=cfg_file)
        self.assertIn("### Содержимое конфигурации `test.yaml`", get_res)
        orig_content = get_res.split("```yaml\n", 1)[1].rsplit("\n```", 1)[0] if "```yaml\n" in get_res else get_res

        try:
            # 2. Валидация исходного файла через ESPHome API
            val_res = await validate_yaml(cfg_file)
            self.assertIn("УСПЕШНО", val_res)
            print(f"  - validate_yaml ({cfg_file}): исходный файл валиден")

            # 3. Временная мутация содержимого (update) с тестовым маркером
            marker = "# MCP-TEST-MUTATION-GUARD"
            mutated_content = f"{orig_content}\n{marker}\n"
            update_res = await manage_device_config(action="update", configuration=cfg_file, content=mutated_content)
            self.assertIn("успешно обновлена", update_res)
            print(f"  - update ({cfg_file}): временная мутация успешно применена")

            # 4. Проверка, что файл обновился
            get_mutated = await manage_device_config(action="get", configuration=cfg_file)
            self.assertIn(marker, get_mutated)
            print(f"  - get ({cfg_file}): подтверждено наличие временного маркера")

        finally:
            # 5. Teardown Guard: гарантированное восстановление исходного содержимого test.yaml
            print(f"  - Teardown: восстановление `{cfg_file}` в исходное состояние...")
            restore_res = await manage_device_config(action="update", configuration=cfg_file, content=orig_content)
            self.assertIn("успешно обновлена", restore_res)
            get_restored = await manage_device_config(action="get", configuration=cfg_file)
            self.assertNotIn("# MCP-TEST-MUTATION-GUARD", get_restored)
            print("  ✅ Teardown завершен: исходное состояние test.yaml полностью восстановлено.")

    async def test_get_board_info_extended_filters(self):
        """Тестирование расширенной фильтрации каталога плат (variant, platform, limit, offset)."""
        print("\n🔍 Запуск тестов расширенной фильтрации get_board_info...")

        # 1. Поиск по variant="esp32c3"
        res_c3 = await get_board_info(action="list", platform="esp32", variant="esp32c3", limit=5)
        self.assertIn("Каталог плат ESPHome", res_c3)
        self.assertIn("esp32c3", res_c3.lower())
        print(f"  - get_board_info (variant='esp32c3'): найдено плат")

        # 2. Поиск по platform="rp2040"
        res_rp = await get_board_info(action="list", platform="rp2040", limit=5)
        self.assertIn("Каталог плат ESPHome", res_rp)
        self.assertIn("rp2040", res_rp.lower())
        print(f"  - get_board_info (platform='rp2040'): найдено плат")

        # 3. Пагинация (limit + offset)
        res_page = await get_board_info(action="list", limit=3, offset=3)
        self.assertIn("Каталог плат ESPHome", res_page)
        print(f"  - get_board_info (limit=3, offset=3): пагинация работает")

    async def test_manage_build_jobs_actions(self):
        """Тестирование расширенных действий управления задачами сборки (list, clear, clear_queued)."""
        print("\n⚙️ Запуск тестов действий manage_build_jobs...")

        # 1. Получение списка задач
        list_res = await manage_build_jobs(action="list")
        self.assertTrue("Задачи сборки ESPHome" in list_res or "Задачи в очереди не найдены" in list_res)
        print(f"  - manage_build_jobs (action='list'): {list_res[:100]}...")

        # 2. Очистка истории задач (firmware/clear)
        clear_res = await manage_build_jobs(action="clear")
        self.assertIn("успешно очищена", clear_res)
        print(f"  - manage_build_jobs (action='clear'): {clear_res}")

        # 3. Сброс отложенного обновления устройства (firmware/clear_queued_update)
        queued_res = await manage_build_jobs(action="clear_queued", configuration="test.yaml")
        self.assertIn("успешно сброшено", queued_res)
        print(f"  - manage_build_jobs (action='clear_queued'): {queued_res}")

    async def test_migrate_device_config_content_and_lifecycle(self):
        """Тестирование автоматической миграции YAML синтаксиса (Dry-Run и Apply Lifecycle)."""
        print("\n🔄 Запуск тестов migrate_device_config...")

        # 1. Проверка актуального YAML (не требует миграции)
        actual_yaml = "esphome:\n  name: test-act\nesp32:\n  board: esp32dev\n"
        res_actual = await migrate_device_config(content=actual_yaml)
        self.assertIn("не требует миграции", res_actual)
        print(f"  - migrate_device_config (актуальный YAML): подтверждено отсутствие необходимости миграции")

        # 2. Dry-Run проверка устаревшего YAML (services -> actions)
        legacy_yaml = (
            "esphome:\n"
            "  name: test-legacy\n\n"
            "esp32:\n"
            "  board: esp32dev\n\n"
            "api:\n"
            "  services:\n"
            "    - service: custom_service\n"
            "      then:\n"
            "        - logger.log: \"Legacy service test\"\n"
        )
        res_legacy_dry = await migrate_device_config(content=legacy_yaml, apply=False)
        self.assertIn("Анализ миграции синтаксиса ESPHome", res_legacy_dry)
        self.assertIn("actions", res_legacy_dry)
        print(f"  - migrate_device_config (Dry-Run): успешно обнаружены устаревшие поля")

        # 3. Проверка работы с файлом разрешенной конфигурации test.yaml
        cfg_file = "test.yaml"
        print(f"  - Запуск проверки миграции для конфигурации `{cfg_file}`...")
        res_cfg_dry = await migrate_device_config(configuration=cfg_file, apply=False)
        self.assertTrue("не требует миграции" in res_cfg_dry or "Анализ миграции" in res_cfg_dry)
        print(f"  - migrate_device_config ({cfg_file}, apply=False): статус успешно проверен")

        res_cfg_apply = await migrate_device_config(configuration=cfg_file, apply=True)
        self.assertTrue("не требует миграции" in res_cfg_apply or "успешно применена" in res_cfg_apply)
        print(f"  - migrate_device_config ({cfg_file}, apply=True): статус применения успешно проверен")

    async def test_search_components_search_and_get(self):
        """Тестирование поиска и детальной спецификации компонентов ESPHome."""
        print("\n🔍 Запуск тестов search_components (search & get)...")

        # 1. Поиск по query="bme280"
        search_res = await search_components(action="search", query="bme280")
        self.assertIn("Каталог компонентов ESPHome", search_res)
        self.assertIn("bme280", search_res.lower())
        print(f"  - search_components (query='bme280'): {search_res[:100]}...")

        # 2. Поиск по category="display" с пагинацией
        disp_res = await search_components(action="search", category="display", limit=3, offset=3)
        self.assertIn("Каталог компонентов ESPHome", disp_res)
        print(f"  - search_components (category='display', limit=3, offset=3): пагинация работает")

        # 3. Детальный технический паспорт компонента (action="get")
        get_res = await search_components(action="get", component_id="sensor.bme280_i2c")
        self.assertIn("Компонент ESPHome", get_res)
        self.assertIn("Категория", get_res)
        self.assertIn("i2c", get_res.lower())
        print(f"  - search_components (get 'sensor.bme280_i2c'): {get_res[:120]}...")

    async def test_search_components_categories_and_pin_modes(self):
        """Тестирование справочника категорий и режимов пинов GPIO-расширителей."""
        print("\n📚 Запуск тестов search_components (categories & pin_modes)...")

        # 1. Список категорий компонентов
        cats_res = await search_components(action="categories")
        self.assertIn("Категории компонентов ESPHome", cats_res)
        self.assertIn("sensor", cats_res.lower())
        self.assertIn("display", cats_res.lower())
        print(f"  - search_components (action='categories'): {cats_res[:100]}...")

        # 2. Справочник режимов пинов
        pins_res = await search_components(action="pin_modes")
        self.assertIn("Справочник режимов пинов", pins_res)
        self.assertTrue("pcf8574" in pins_res.lower() or "mcp23xxx" in pins_res.lower() or "input" in pins_res.lower())
        print(f"  - search_components (action='pin_modes'): {pins_res[:100]}...")

    async def test_manage_secrets_list_and_privacy(self):
        """Тестирование чтения списка секретов с обеспечением приватности значений."""
        print("\n🔒 Запуск теста manage_secrets (list & privacy)...")
        res_list = await manage_secrets(action="list")
        self.assertIn("Зарегистрированные ключи секретов ESPHome", res_list)
        self.assertIn("приватные значения секретов не отображаются", res_list)
        print(f"  - manage_secrets (action='list'): успешно получены ключи без раскрытия значений")

    async def test_manage_secrets_lifecycle_with_snapshot_guard(self):
        """
        Тестирование записи секрета с гарантированным Teardown Guard.
        Сохраняет исходный снимок secrets.yaml и восстанавливает его байт-в-байт после завершения.
        """
        print("\n🛡 Запуск теста жизненного цикла manage_secrets с Teardown Guard...")

        secrets_path_candidates = [
            "/Users/andreyzolotnitskiy/Documents/github/esphome/config/secrets.yaml",
            os.path.expanduser("~/Documents/github/esphome/config/secrets.yaml"),
        ]
        target_secrets_path = None
        original_snapshot = None

        for cand in secrets_path_candidates:
            if os.path.exists(cand):
                target_secrets_path = cand
                with open(cand, "r", encoding="utf-8") as f:
                    original_snapshot = f.read()
                break

        uid = uuid.uuid4().hex[:6]
        temp_key = f"mcp_test_key_{uid}"
        temp_value = f"probe_val_{uid}"

        try:
            # 1. Запись временного секрета
            set_res = await manage_secrets(action="set", key=temp_key, value=temp_value)
            self.assertIn(f"Секрет `{temp_key}` успешно", set_res)
            self.assertIn("значение скрыто в целях безопасности", set_res)
            self.assertNotIn(temp_value, set_res)
            print(f"  - manage_secrets (action='set', key='{temp_key}'): успешно записан")

            # 2. Проверка появления ключа в списке
            list_res = await manage_secrets(action="list")
            self.assertIn(f"`{temp_key}`", list_res)
            print(f"  - manage_secrets (action='list'): временный ключ обнаружен в каталоге")

        finally:
            # 3. Teardown Guard: гарантированное восстановление secrets.yaml
            if target_secrets_path and original_snapshot is not None:
                print(f"  - Teardown Guard: восстановление `{target_secrets_path}` до исходного снимка...")
                with open(target_secrets_path, "w", encoding="utf-8") as f:
                    f.write(original_snapshot)
                print("  ✅ secrets.yaml успешно восстановлен в исходное состояние.")

            # Проверяем, что временный ключ исчез
            final_list = await manage_secrets(action="list")
            self.assertNotIn(f"`{temp_key}`", final_list)

    async def test_get_host_info_version_and_ports(self):
        """Тестирование получения версий сервера и Serial-портов."""
        print("\n🖥 Запуск тестов get_host_info (version & serial_ports)...")

        # 1. Version
        ver_res = await get_host_info(action="version")
        self.assertIn("Информация о сервере ESPHome", ver_res)
        self.assertIn("ESPHome Core Version", ver_res)
        self.assertIn("Device Builder Backend", ver_res)
        print(f"  - get_host_info (action='version'): {ver_res[:100]}...")

        # 2. Serial ports
        ports_res = await get_host_info(action="serial_ports")
        self.assertIn("Подключенные USB-Serial порты хоста", ports_res)
        print(f"  - get_host_info (action='serial_ports'): {ports_res[:100]}...")

        # 3. All
        all_res = await get_host_info(action="all")
        self.assertIn("Информация о сервере ESPHome", all_res)
        self.assertIn("Подключенные USB-Serial порты хоста", all_res)
        print(f"  - get_host_info (action='all'): успешно получена сводная информация")

    async def test_manage_labels_lifecycle(self):
        """Тестирование полного CRUD жизненного цикла каталога меток (manage_labels)."""
        print("\n🏷 Запуск тестов жизненного цикла manage_labels...")

        uid = uuid.uuid4().hex[:6]
        tag_name = f"TestTag_{uid}"
        upd_name = f"UpdTag_{uid}"
        tag_color = "#112233"
        upd_color = "#445566"
        created_lid = None

        try:
            # 1. Создание метки
            create_res = await manage_labels(action="create", name=tag_name, color=tag_color)
            self.assertIn(f"Метка `{tag_name}`", create_res)
            self.assertIn("успешно создана", create_res)
            print(f"  - manage_labels (create): {create_res}")

            # 2. Получение списка меток и поиск созданной
            list_res = await manage_labels(action="list")
            self.assertIn(tag_name, list_res)
            print("  - manage_labels (list): метка найдена в каталоге")

            # Извлекаем ID метки из текста ответа
            match = re.search(rf"- \*\*{tag_name}\*\*.*?ID: `([a-f0-9]+)`", list_res)
            self.assertIsNotNone(match, "ID созданной метки не найден в выводе manage_labels action='list'")
            created_lid = match.group(1)

            # 3. Обновление метки (имя и цвет)
            upd_res = await manage_labels(action="update", label_id=created_lid, name=upd_name, color=upd_color)
            self.assertIn("успешно обновлена", upd_res)
            self.assertIn(upd_name, upd_res)
            print(f"  - manage_labels (update): {upd_res}")

            # 4. Проверка обновленного списка
            list_upd = await manage_labels(action="list")
            self.assertIn(upd_name, list_upd)
            self.assertNotIn(tag_name, list_upd)

            # 5. Удаление метки
            del_res = await manage_labels(action="delete", label_id=created_lid)
            self.assertIn("успешно удалена", del_res)
            print(f"  - manage_labels (delete): {del_res}")

            # 6. Проверка отсутствия в каталоге
            final_list = await manage_labels(action="list")
            self.assertNotIn(upd_name, final_list)

        finally:
            # Teardown Guard: если созданная метка не была удалена
            if created_lid:
                await manage_labels(action="delete", label_id=created_lid)

    async def test_batch_manage_devices_lifecycle(self):
        """Тестирование пакетных операций над устройствами (batch_manage_devices) на разрешенной конфигурации test.yaml."""
        print("\n📦 Запуск тестов пакетных операций batch_manage_devices...")

        uid = uuid.uuid4().hex[:6]
        tag_name = f"BulkTag_{uid}"
        created_lid = None

        # 1. Создаем временную метку
        lbl_res = await manage_labels(action="create", name=tag_name, color="#00aa00")
        match = re.search(r"ID: `([a-f0-9]+)`", lbl_res)
        if match:
            created_lid = match.group(1)

        try:
            # 2. Пакетное назначение меток (set_labels) на разрешенную test.yaml
            if created_lid:
                bulk_lbl_res = await batch_manage_devices(
                    action="set_labels",
                    configurations=["test.yaml"],
                    label_ids=[created_lid]
                )
                self.assertIn("Результат пакетной операции `set_labels`", bulk_lbl_res)
                self.assertIn("`test.yaml`: ✅ Успешно", bulk_lbl_res)
                print(f"  - batch_manage_devices (set_labels): метка успешно назначена на test.yaml")

                # Очищаем метки у test.yaml
                await batch_manage_devices(
                    action="set_labels",
                    configurations=["test.yaml"],
                    label_ids=[]
                )
                print(f"  - batch_manage_devices (set_labels): метки test.yaml успешно сброшены")

        finally:
            # 3. Teardown Guard: удаление временной метки
            if created_lid:
                await manage_labels(action="delete", label_id=created_lid)
            print("  ✅ Teardown пакетных операций завершен.")

    async def test_troubleshoot_device_states(self):
        """Тестирование получения таблицы онлайн/офлайн статусов устройств (action='states')."""
        print("\n📊 Запуск теста troubleshoot_device (action='states')...")
        res_states = await troubleshoot_device(action="states")
        self.assertIn("Статусы сетевой доступности устройств ESPHome", res_states)
        self.assertIn("Онлайн", res_states)
        self.assertIn("Офлайн", res_states)
        print(f"  - troubleshoot_device (states): {res_states[:120]}...")

    async def test_troubleshoot_device_probe(self):
        """Тестирование глубокой сетевой диагностики онлайн и офлайн устройств (action='probe')."""
        print("\n🔍 Запуск тестов troubleshoot_device (action='probe')...")

        # 1. Диагностика базового тестового устройства test.yaml
        res_probe_online = await troubleshoot_device(action="probe", configuration="test.yaml")
        self.assertIn("Сетевая диагностика устройства `test.yaml`", res_probe_online)
        self.assertIn("DNS разрешение:", res_probe_online)
        self.assertIn("mDNS / Zeroconf:", res_probe_online)
        self.assertIn("ICMP Ping:", res_probe_online)
        print(f"  - troubleshoot_device (probe test.yaml): успешно получены сетевые метрики")

        # 2. Диагностика устройства r5-gate-01.yaml (проверка локализации)
        res_probe_off = await troubleshoot_device(action="probe", configuration="r5-gate-01.yaml")
        self.assertIn("Сетевая диагностика устройства `r5-gate-01.yaml`", res_probe_off)
        self.assertIn("DNS разрешение:", res_probe_off)
        self.assertIn("ICMP Ping:", res_probe_off)
        print(f"  - troubleshoot_device (probe r5-gate-01.yaml): успешно диагностировано состояние")

    async def test_manage_version_history_log_show_diff(self):
        """Тестирование чтения истории коммитов, ревизий и diff (action='log', 'show', 'diff', 'deleted')."""
        print("\n📜 Запуск тестов manage_version_history (log, show, diff, deleted)...")

        # 1. log test.yaml
        res_log = await manage_version_history(action="log", configuration="test.yaml")
        self.assertIn("История версий конфигурации `test.yaml`", res_log)
        print("  - manage_version_history (log test.yaml): история успешно получена")

        # Извлекаем sha первого коммита
        match = re.search(r"- `([0-9a-fA-F]+)` \|", res_log)
        self.assertIsNotNone(match)
        first_sha = match.group(1)

        # 2. show test.yaml at sha
        res_show = await manage_version_history(action="show", configuration="test.yaml", sha=first_sha)
        self.assertIn(f"Содержимое `test.yaml` на момент коммита `{first_sha}`", res_show)
        self.assertIn("esphome:", res_show)
        print(f"  - manage_version_history (show {first_sha}): ревизия прочитана")

        # 3. diff test.yaml
        res_diff = await manage_version_history(action="diff", configuration="test.yaml")
        self.assertTrue("Различия (diff)" in res_diff or "изменения отсутствуют" in res_diff)
        print("  - manage_version_history (diff): успешно получен отчет сравнения")

        # 4. deleted configs
        res_del = await manage_version_history(action="deleted")
        self.assertTrue("Удаленные конфигурации в истории Git" in res_del or "не найдено записей" in res_del)
        print("  - manage_version_history (deleted): успешно проверена история удалений")

    async def test_manage_version_history_restore_lifecycle(self):
        """Тестирование чтения истории коммитов и diff (log, diff) на разрешенном test.yaml."""
        print("\n🔄 Запуск теста manage_version_history (log, diff)...")
        cfg = "test.yaml"

        # 1. Проверяем историю коммитов
        res_log = await manage_version_history(action="log", configuration=cfg)
        self.assertTrue("История версий" in res_log or "коммит" in res_log or "не найдена" in res_log)
        print("  - manage_version_history (log): история успешно получена")

        # 2. Проверяем diff
        res_diff = await manage_version_history(action="diff", configuration=cfg)
        self.assertTrue("Различия (diff)" in res_diff or "изменения отсутствуют" in res_diff)
        print("  - manage_version_history (diff): отчет diff успешно получен")

    async def test_manage_automations_catalogs(self):
        """Тестирование каталогов триггеров, действий и условий (triggers, actions, conditions)."""
        print("\n⚡ Запуск тестов manage_automations (каталоги triggers, actions, conditions)...")

        # 1. triggers
        res_trig = await manage_automations(action="triggers", query="button")
        self.assertIn("Каталог триггеров автоматизаций ESPHome", res_trig)
        self.assertIn("button.", res_trig)
        print("  - manage_automations (triggers): каталог успешно получен")

        # 2. actions
        res_act = await manage_automations(action="actions", query="logger")
        self.assertIn("Каталог действий (Actions) ESPHome", res_act)
        self.assertIn("logger.", res_act)
        print("  - manage_automations (actions): каталог успешно получен")

        # 3. conditions
        res_cond = await manage_automations(action="conditions", query="switch")
        self.assertIn("Каталог условий (Conditions) ESPHome", res_cond)
        self.assertIn("switch.", res_cond)
        print("  - manage_automations (conditions): каталог успешно получен")

    async def test_manage_automations_parse_available(self):
        """Тестирование разбора AST и доступных сущностей (available, parse)."""
        print("\n📋 Запуск тестов manage_automations (available, parse)...")

        # 1. available test.yaml
        res_avail = await manage_automations(action="available", configuration="test.yaml")
        self.assertIn("Доступные сущности для автоматизаций в `test.yaml`", res_avail)
        self.assertIn("test_zabbix_alert", res_avail)
        print("  - manage_automations (available test.yaml): сущности получены")

        # 2. parse test.yaml
        res_parse = await manage_automations(action="parse", configuration="test.yaml")
        self.assertIn("Автоматизации устройства `test.yaml`", res_parse)
        self.assertIn("on_press", res_parse)
        print("  - manage_automations (parse test.yaml): AST дерево успешно разобрано")

    async def test_manage_automations_mutation_lifecycle(self):
        """Тестирование жизненного цикла точечной модификации AST автоматизаций (upsert/delete) на test.yaml с Teardown Guard."""
        print("\n🔧 Запуск теста жизненного цикла manage_automations (upsert, dry-run, apply, delete)...")
        cfg = "test.yaml"

        # 1. Считываем оригинальный конфиг test.yaml
        get_orig = await manage_device_config(action="get", configuration=cfg)
        orig_content = get_orig.split("```yaml\n", 1)[1].rsplit("\n```", 1)[0] if "```yaml\n" in get_orig else get_orig

        try:
            # 2. Dry-Run Upsert на существующий relay_switch
            automation_payload = {
                "trigger_id": "switch.on_turn_on",
                "trigger_params": {},
                "actions": [
                    {
                        "action_id": "logger.log",
                        "params": {"format": "Switch Turned ON!"},
                        "conditions": []
                    }
                ]
            }
            res_dry = await manage_automations(
                action="upsert",
                configuration=cfg,
                component_id="relay_switch",
                trigger="on_turn_on",
                automation=automation_payload,
                apply=False
            )
            self.assertIn("Предпросмотр вставки автоматизации", res_dry)
            self.assertIn("on_turn_on:", res_dry)
            print("  - manage_automations (upsert dry-run): diff рассчитан успешно")

            # 3. Apply Upsert (нативное сохранение в файл!)
            res_apply = await manage_automations(
                action="upsert",
                configuration=cfg,
                component_id="relay_switch",
                trigger="on_turn_on",
                automation=automation_payload,
                apply=True
            )
            self.assertIn("Автоматизация успешно добавлена", res_apply)
            print("  - manage_automations (upsert apply=True): автоматизация нативно сохранена в YAML")

            # 4. Parse (проверяем, что AST распознает добавленную автоматизацию)
            res_parsed = await manage_automations(action="parse", configuration=cfg)
            self.assertIn("on_turn_on", res_parsed)
            print("  - manage_automations (parse): автоматизация успешно валидирована в AST")

            # 5. Delete (apply=True)
            res_delete = await manage_automations(
                action="delete",
                configuration=cfg,
                component_id="relay_switch",
                trigger="on_turn_on",
                apply=True
            )
            self.assertIn("успешно удалена", res_delete)
            print("  - manage_automations (delete apply=True): автоматизация нативно удалена из YAML")

        finally:
            # 6. Teardown Guard: гарантированное восстановление test.yaml
            print(f"  - Teardown: восстановление исходного содержимого `{cfg}`...")
            await manage_device_config(action="update", configuration=cfg, content=orig_content)
            print("  ✅ Teardown: test.yaml гарантированно восстановлен в исходное состояние.")

    async def test_get_firmware_binaries_list_and_token(self):
        """Тестирование получения списка бинарных артефактов и выпуска токенов (list, token)."""
        print("\n📦 Запуск тестов get_firmware_binaries (list, token)...")

        # 1. list для test.yaml
        res_list = await get_firmware_binaries(configuration="test.yaml", action="list")
        self.assertIn("Скомпилированные артефакты прошивки для `test.yaml`", res_list)
        self.assertIn("firmware.factory.bin", res_list)
        print("  - get_firmware_binaries (list test.yaml): список артефактов успешно получен")

        # 2. token для test.yaml (firmware.factory.bin)
        res_tok = await get_firmware_binaries(
            configuration="test.yaml",
            action="token",
            file="firmware.factory.bin"
        )
        self.assertIn("Токен и ссылка для скачивания `test-firmware.factory.bin`", res_tok)
        self.assertIn("/api/firmware/download?token=", res_tok)
        print("  - get_firmware_binaries (token test.yaml): токен и ссылка сгенерированы успешно")

    async def test_get_firmware_binaries_download_lifecycle(self):
        """Тестирование скачивания бинарного артефакта на диск (download) с Teardown Guard."""
        print("\n📥 Запуск теста жизненного цикла get_firmware_binaries (download)...")
        tmp_download_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "scratch", f"test_fw_{uuid.uuid4().hex[:6]}.factory.bin")
        )

        try:
            # 1. Скачиваем бинарник
            res_down = await get_firmware_binaries(
                configuration="test.yaml",
                action="download",
                file="firmware.factory.bin",
                save_path=tmp_download_path
            )
            self.assertIn("Артефакт прошивки успешно скачан", res_down)
            self.assertIn("SHA-256", res_down)
            print("  - get_firmware_binaries (download test.yaml): бинарник успешно скачан через HTTP")

            # 2. Проверяем файл на диске
            self.assertTrue(os.path.exists(tmp_download_path))
            file_size = os.path.getsize(tmp_download_path)
            self.assertGreater(file_size, 100 * 1024)  # > 100 KB
            print(f"  - Проверка файла на диске: размер {file_size:,} байт — подтвержден")

        finally:
            # 3. Teardown Guard: удаление скачанного тестового файла
            if os.path.exists(tmp_download_path):
                os.remove(tmp_download_path)
                print(f"  ✅ Teardown: временный бинарный файл {tmp_download_path} удален.")

    async def test_manage_remote_build_settings_lifecycle(self):
        """Тестирование жизненного цикла настроек кластерной компиляции (get_settings, set_settings) с Teardown Guard."""
        print("\n🏗 Запуск теста жизненного цикла manage_remote_build (settings)...")

        # 1. Считываем исходные настройки
        res_initial = await manage_remote_build(action="get_settings")
        self.assertIn("Настройки кластерной компиляции ESPHome", res_initial)
        initial_enabled = "enabled=True" in res_initial
        print("  - manage_remote_build (get_settings): исходные настройки прочитаны")

        try:
            # 2. Обновляем параметры (set_settings)
            res_set = await manage_remote_build(
                action="set_settings",
                enabled=True,
                cleanup_ttl_seconds=43200
            )
            self.assertIn("Настройки кластерной компиляции успешно обновлены", res_set)
            self.assertIn("43,200", res_set)
            print("  - manage_remote_build (set_settings): параметры обновлены")

            # 3. Проверяем обновленное состояние
            res_check = await manage_remote_build(action="get_settings")
            self.assertIn("43,200 сек", res_check)
            self.assertIn("enabled=True", res_check)

        finally:
            # 4. Teardown Guard: восстановление исходного состояния сервера
            await manage_remote_build(
                action="set_settings",
                enabled=initial_enabled,
                cleanup_ttl_seconds=86400
            )
            print("  ✅ Teardown: исходные настройки remote_build восстановлены.")

    async def test_manage_remote_build_preview_pair(self):
        """Тестирование предварительной проверки сопряжения (preview_pair)."""
        print("\n🤝 Запуск теста manage_remote_build (preview_pair)...")

        res_prev = await manage_remote_build(
            action="preview_pair",
            hostname="127.0.0.1",
            target_port=6052
        )
        # Сервер корректно пытается связаться с пиром и возвращает диагностический ответ
        self.assertTrue("Результат проверки узла" in res_prev or "Ошибка предварительной проверки" in res_prev)
        print("  - manage_remote_build (preview_pair): сетевой handshake корректно обработан")


    async def test_manage_device_config_key_and_add_component_and_cas(self):
        """Тестирование получения ключа шифрования (key), CAS защиты (expected) и add_component на разрешенном test.yaml."""
        print("\n🔑 Запуск тестов manage_device_config (key, add_component, CAS expected)...")

        # 1. Получение ключа шифрования для test.yaml
        res_key = await manage_device_config(action="key", configuration="test.yaml")
        self.assertIn("Ключ шифрования устройства `test.yaml`", res_key)
        print("  - manage_device_config (key test.yaml): ключ шифрования успешно получен")

        # 2. Получение ключа шифрования для r5-gate-01.yaml
        res_key_r5 = await manage_device_config(action="key", configuration="r5-gate-01.yaml")
        self.assertIn("Ключ шифрования устройства `r5-gate-01.yaml`", res_key_r5)
        print("  - manage_device_config (key r5-gate-01.yaml): ключ шифрования успешно получен")

        # 3. Добавление компонента в режиме предпросмотра (Dry-run, apply=False)
        res_add = await manage_device_config(
            action="add_component",
            configuration="test.yaml",
            component_id="status_led",
            fields={"pin": "GPIO2"},
            apply=False
        )
        self.assertIn("Предпросмотр добавления компонента `status_led`", res_add)
        self.assertIn("status_led", res_add)
        print("  - manage_device_config (add_component dry-run): предпросмотр YAML успешно сформирован")

        # 4. CAS-защита (expected mismatch): передача неверного expected должна отклонить сохранение
        res_cas_fail = await manage_device_config(
            action="update",
            configuration="test.yaml",
            content="esphome:\n  name: test-bad\n",
            expected="INVALID_NON_MATCHING_EXPECTED_STRING_12345"
        )
        self.assertIn("differs from the expected text", res_cas_fail)
        print("  - manage_device_config (CAS expected mismatch): сохранение корректно заблокировано")

    async def test_manage_build_jobs_analyze_memory(self):
        """Тестирование анализа расхода памяти PlatformIO/RAM/Flash (analyze_memory) на разрешенном test.yaml."""
        print("\n📊 Запуск теста manage_build_jobs (analyze_memory)...")

        res_mem = await manage_build_jobs(action="analyze_memory", configuration="test.yaml")
        self.assertIn("Анализ расхода памяти для `test.yaml`", res_mem)
        self.assertIn("УСПЕШНО ✅", res_mem)
        print("  - manage_build_jobs (analyze_memory test.yaml): профилирование памяти успешно выполнено")

    async def test_manage_automations_extended_catalogs_and_docs(self):
        """Тестирование световых эффектов (light_effects), фильтров (filters) и паспортов схем (docs)."""
        print("\n💡 Запуск тестов manage_automations (light_effects, filters, docs)...")

        # 1. light_effects
        res_le = await manage_automations(action="light_effects", query="rainbow")
        self.assertIn("Каталог световых эффектов ESPHome", res_le)
        self.assertIn("rainbow", res_le.lower())
        print("  - manage_automations (light_effects query='rainbow'): эффекты получены")

        # 2. filters
        res_flt = await manage_automations(action="filters", query="offset")
        self.assertIn("Каталог фильтров сенсоров ESPHome", res_flt)
        self.assertIn("offset", res_flt.lower())
        print("  - manage_automations (filters query='offset'): фильтры получены")

        # 3. docs
        res_docs = await manage_automations(
            action="docs",
            refs=[
                {"type": "actions", "id": "switch.toggle"},
                {"type": "filters", "id": "offset"}
            ]
        )
        self.assertIn("Паспорта элементов автоматизаций", res_docs)
        self.assertIn("Switch → Toggle", res_docs)
        self.assertIn("Sensor → Offset", res_docs)
        print("  - manage_automations (docs/bodies): паспорта схемы параметров получены")

    async def test_stream_device_logs_no_states(self):
        """Тестирование сбора логов устройства с параметром no_states=True на разрешенном test.yaml."""
        print("\n📜 Запуск теста stream_device_logs (no_states=True)...")

        res_logs = await stream_device_logs(
            configuration="test.yaml",
            duration_seconds=2,
            lines_count=10,
            no_states=True
        )
        self.assertTrue("Собрано" in res_logs or "Лог пуст" in res_logs)
        print("  - stream_device_logs (no_states=True): логи успешно собраны с фильтрацией")

    async def test_get_host_info_preferences(self):
        """Тестирование чтения и записи пользовательских настроек (config/get_preferences, config/set_preferences)."""
        print("\n⚙️ Запуск тестов get_host_info (preferences)...")

        # 1. Чтение preferences
        res_pref = await get_host_info(action="preferences")
        self.assertIn("Настройки интерфейса дашборда", res_pref)
        self.assertIn("Тема оформления", res_pref)
        print("  - get_host_info (action='preferences'): настройки успешно получены")

        # 2. Запись preferences
        res_set = await get_host_info(action="set_preferences", preferences={"theme": "dark"})
        self.assertIn("Настройки дашборда ESPHome успешно обновлены", res_set)
        print("  - get_host_info (action='set_preferences'): настройки успешно сохранены")

    async def test_authenticate_esphome_actions(self):
        """Тестирование действий authenticate_esphome (logout, refresh, валидация)."""
        print("\n🔐 Запуск тестов authenticate_esphome (logout, refresh)...")

        # 1. Неизвестное действие
        res_inv = await authenticate_esphome(action="invalid_action")
        self.assertIn("неизвестное действие", res_inv)
        print("  - authenticate_esphome (валидация неизвестного action): корректно")

        # 2. logout
        res_logout = await authenticate_esphome(action="logout")
        self.assertTrue("auth/logout" in res_logout or "requires_auth=false" in res_logout, res_logout)
        print("  - authenticate_esphome (action='logout'): команда выполнена")

        # 3. refresh (при отключённой авторизации явно сообщает requires_auth=false)
        res_refresh = await authenticate_esphome(action="refresh")
        self.assertTrue("auth/refresh" in res_refresh or "requires_auth=false" in res_refresh or "Ошибка" in res_refresh, res_refresh)
        print("  - authenticate_esphome (action='refresh'): команда выполнена")

    async def test_manage_remote_build_extended_actions(self):
        """Тестирование новых команд cluster build (set_pairing_window, set_offloader_settings)."""
        print("\n🌐 Запуск тестов manage_remote_build (extended actions)...")

        # 1. set_pairing_window
        res_win = await manage_remote_build(action="set_pairing_window", open_window=True)
        self.assertIn("Окно сопряжения Noise XX успешно", res_win)
        print("  - manage_remote_build (set_pairing_window): окно сопряжения открыто")

        # 2. set_offloader_settings
        res_off = await manage_remote_build(
            action="set_offloader_settings",
            remote_builds_enabled=True,
            version_match_policy="any"
        )
        self.assertIn("Настройки планировщика кластерной сборки успешно обновлены", res_off)
        print("  - manage_remote_build (set_offloader_settings): настройки планировщика обновлены")

    async def test_manage_device_config_metadata_and_ignore(self):
        """Тестирование управления метаданными (metadata) и сокрытия (ignore) на разрешенном test.yaml."""
        print("\n📝 Запуск тестов manage_device_config (metadata, ignore)...")

        # 1. Обновление метаданных устройства test.yaml
        res_meta = await manage_device_config(
            action="metadata",
            configuration="test.yaml",
            comment="Тестовое устройство (MCP Test Suite)"
        )
        self.assertIn("Метаданные устройства `test.yaml` успешно обновлены", res_meta)
        print("  - manage_device_config (metadata test.yaml): метаданные успешно обновлены")

        # 2. Проверка команды ignore
        res_ign = await manage_device_config(
            action="ignore",
            configuration="nonexistent-dummy",
            ignore_device=False
        )
        self.assertIn("восстановлено в дашборде", res_ign)
        print("  - manage_device_config (ignore): команда видимости успешно обработана")

    async def test_mcp_resources(self):
        """Тестирование динамических ресурсов MCP (esphome://devices, configs, components, boards)."""
        print("\n📦 Запуск тестов динамических ресурсов MCP (Phase 4.1)...")

        # 1. Проверка регистрации ресурсов и шаблонов в менеджере FastMCP
        res_keys = list(mcp._resource_manager._resources.keys())
        tmpl_keys = list(mcp._resource_manager._templates.keys())
        self.assertIn("esphome://devices", res_keys)
        self.assertIn("esphome://configs/{configuration}", tmpl_keys)
        self.assertIn("esphome://components/{component_id}", tmpl_keys)
        self.assertIn("esphome://boards/{board_id}", tmpl_keys)
        print("  - Регистрация ресурсов и шаблонов URI в FastMCP: УСПЕШНО")

        # 2. Чтение esphome://devices
        dev_r_obj = await mcp._resource_manager.get_resource("esphome://devices")
        dev_content = await dev_r_obj.read()
        self.assertIsInstance(dev_content, str)
        dev_data = json.loads(dev_content)
        self.assertIn("total", dev_data)
        self.assertIn("devices", dev_data)
        print(f"  - Ресурс esphome://devices: получено {dev_data['total']} устройств")

        # 3. Чтение esphome://configs/{configuration} на разрешенных устройствах манифеста
        cfg_r_obj = await mcp._resource_manager.get_resource("esphome://configs/test.yaml")
        cfg_content = await cfg_r_obj.read()
        self.assertIsInstance(cfg_content, str)
        self.assertTrue(cfg_content.startswith("#") or "esphome:" in cfg_content)
        print("  - Ресурс esphome://configs/test.yaml: исходный YAML успешно прочитан")

        # 4. Чтение esphome://components/{component_id}
        comp_r_obj = await mcp._resource_manager.get_resource("esphome://components/sensor.bme280_i2c")
        comp_content = await comp_r_obj.read()
        self.assertIsInstance(comp_content, str)
        comp_data = json.loads(comp_content)
        self.assertEqual(comp_data.get("id"), "sensor.bme280_i2c")
        print("  - Ресурс esphome://components/sensor.bme280_i2c: паспорт компонента получен")

        # 5. Чтение esphome://boards/{board_id}
        board_r_obj = await mcp._resource_manager.get_resource("esphome://boards/esp32dev")
        board_content = await board_r_obj.read()
        self.assertIsInstance(board_content, str)
        board_data = json.loads(board_content)
        self.assertEqual(board_data.get("id"), "esp32dev")
        print("  - Ресурс esphome://boards/esp32dev: спецификация платы получена")

    async def test_mcp_prompts(self):
        """Тестирование интерактивных промптов MCP (new_device_wizard, troubleshoot, safe_upgrade)."""
        print("\n💬 Запуск тестов интерактивных промптов MCP (Phase 4.2)...")

        # 1. Проверка регистрации промптов
        prompt_keys = list(mcp._prompt_manager._prompts.keys())
        self.assertIn("new_device_wizard", prompt_keys)
        self.assertIn("troubleshoot_offline_device", prompt_keys)
        self.assertIn("safe_firmware_upgrade", prompt_keys)
        print("  - Регистрация промптов в FastMCP: УСПЕШНО")

        # 2. Рендеринг new_device_wizard
        p1_rendered = await mcp._prompt_manager.render_prompt(
            "new_device_wizard",
            {"board_id": "esp32dev", "device_name": "temp-sensor", "friendly_name": "Living Room Temp"}
        )
        self.assertTrue(len(p1_rendered) > 0)
        p1_text = p1_rendered[0].content.text
        self.assertIn("esp32dev", p1_text)
        self.assertIn("temp-sensor", p1_text)
        self.assertIn("Living Room Temp", p1_text)
        print("  - Промпт new_device_wizard: рендеринг успешно проверен")

        # 3. Рендеринг troubleshoot_offline_device на разрешенном test.yaml
        p2_rendered = await mcp._prompt_manager.render_prompt(
            "troubleshoot_offline_device",
            {"configuration": "test.yaml"}
        )
        self.assertTrue(len(p2_rendered) > 0)
        p2_text = p2_rendered[0].content.text
        self.assertIn("test.yaml", p2_text)
        self.assertIn("troubleshoot_device", p2_text)
        print("  - Промпт troubleshoot_offline_device: чеклист диагностики сформирован")

        # 4. Рендеринг safe_firmware_upgrade на разрешенном test.yaml
        p3_rendered = await mcp._prompt_manager.render_prompt(
            "safe_firmware_upgrade",
            {"configuration": "test.yaml", "target_port": "OTA"}
        )
        self.assertTrue(len(p3_rendered) > 0)
        p3_text = p3_rendered[0].content.text
        self.assertIn("test.yaml", p3_text)
        self.assertIn("flash_ota", p3_text)
        print("  - Промпт safe_firmware_upgrade: сценарий безопасной прошивки сформирован")

    async def test_validate_hardware_pinout_integration(self):
        """Интеграционное тестирование инструмента validate_hardware_pinout на разрешенных манифестом устройствах."""
        print("\n⚡ Запуск тестов валидации аппаратной распиновки (validate_hardware_pinout, Phase 5.1.1)...")

        allowed_configs = ["test.yaml", "liligo-t-internet.yaml", "r5-gate-01.yaml"]
        for cfg in allowed_configs:
            res = await validate_hardware_pinout(configuration=cfg)
            self.assertIsInstance(res, str)
            self.assertIn("Аппаратный аудит распиновки GPIO", res)
            self.assertIn(cfg, res)
            print(f"  - Аудит распиновки {cfg}: УСПЕШНО")

    async def test_flash_canary_ota_integration(self):
        """Интеграционное тестирование безопасной Canary OTA-прошивки (flash_canary_ota, Phase 5.3.1)."""
        print("\n🐥 Запуск тестов безопасной Canary OTA-прошивки (flash_canary_ota, Phase 5.3.1)...")

        # 1. Проверка безопасной остановки на несуществующей конфигурации
        res_fail = await flash_canary_ota(
            configuration="non_existent_canary_device_12345.yaml",
            compile_first=True
        )
        self.assertIn("СБОРКА НЕ УДАЛАСЬ", res_fail)
        print("  - Безопасная остановка при сбое компиляции: УСПЕШНО")

        # 2. Canary прошивка разрешенного устройства test.yaml
        res_canary = await flash_canary_ota(
            configuration="test.yaml",
            port="OTA",
            compile_first=True,
            monitor_seconds=5,
            auto_rollback=True
        )
        self.assertIsInstance(res_canary, str)
        self.assertIn("Результаты безопасной Canary OTA-прошивки", res_canary)
        self.assertIn("test.yaml", res_canary)
        self.assertIn("CANARY PASSED", res_canary)
        print("  - Canary OTA прошивка и сторожевой мониторинг test.yaml: CANARY PASSED")

    async def test_search_device_components_integration(self):
        """Интеграционное тестирование search_components(action='device_components') на разрешенных устройствах."""
        print("\n🧩 Запуск тестов извлечения компонентов устройства (search_components, action='device_components')...")
        res = await search_components(action="device_components", configuration="test.yaml")
        self.assertIsInstance(res, str)
        self.assertIn("Компоненты устройства `test.yaml`", res)
        print("  - Извлечение компонентов test.yaml: УСПЕШНО")

    async def test_edit_friendly_name_integration(self):
        """Интеграционное тестирование manage_device_config(action='edit_friendly_name') на разрешенном test.yaml."""
        print("\n✏️ Запуск тестов точечного обновления friendly_name в YAML (edit_friendly_name)...")
        orig_res = await manage_device_config(action="get", configuration="test.yaml")
        m_yaml = re.search(r"```yaml\n(.*?)\n```", orig_res, re.DOTALL)
        orig_yaml = m_yaml.group(1) if m_yaml else ""

        try:
            edit_res = await manage_device_config(
                action="edit_friendly_name",
                configuration="test.yaml",
                new_friendly_name="Test Node Updated"
            )
            self.assertIsInstance(edit_res, str)
            self.assertTrue("Отображаемое имя" in edit_res or "edit_friendly_name" in edit_res)
            print("  - Точечное обновление esphome.friendly_name в test.yaml: УСПЕШНО")
        finally:
            if orig_yaml:
                await manage_device_config(action="update", configuration="test.yaml", content=orig_yaml)

    async def test_manage_package_files_integration(self):
        """Интеграционное тестирование manage_package_files (list и dependencies на test.yaml)."""
        print("\n📁 Запуск тестов manage_package_files (files/list_packages, files/dependencies)...")
        res_list = await manage_package_files(action="list")
        self.assertIsInstance(res_list, str)
        self.assertTrue("Package-YAML" in res_list or "не найдены" in res_list, res_list)
        res_deps = await manage_package_files(action="dependencies", configuration="test.yaml")
        self.assertIsInstance(res_deps, str)
        self.assertIn("Зависимости устройства `test.yaml`", res_deps)
        print("  - files/list_packages и files/dependencies: УСПЕШНО")

    async def test_get_host_info_disk_usage_integration(self):
        """Интеграционное тестирование get_host_info(action='disk_usage') через subscribe_events."""
        print("\n💾 Запуск теста get_host_info(action='disk_usage')...")
        res = await get_host_info(action="disk_usage")
        self.assertIsInstance(res, str)
        self.assertIn("Использование диска ESPHome", res)
        print("  - disk_usage (initial_state): УСПЕШНО")

    async def test_manage_device_config_with_hash_and_edit_lifecycle(self):
        """Интеграционное тестирование get(with_hash=True) и edit(expected_hash=...) с откатом на test.yaml."""
        print("\n🔒 Запуск теста manage_device_config (with_hash + edit CAS)...")
        orig_res = await manage_device_config(action="get", configuration="test.yaml", with_hash=True)
        m_hash = re.search(r"\*\*SHA256:\*\* `([0-9a-f]{64})`", orig_res)
        m_yaml = re.search(r"```yaml\n(.*?)\n```", orig_res, re.DOTALL)
        self.assertIsNotNone(m_hash, f"SHA256 не найден в ответе: {orig_res[:300]}")
        self.assertIsNotNone(m_yaml, "YAML не найден в ответе")
        orig_hash = m_hash.group(1)
        orig_yaml = m_yaml.group(1)

        marker = "# v1.19.0-cas-test-marker"
        try:
            edit_res = await manage_device_config(
                action="edit",
                configuration="test.yaml",
                expected_hash=orig_hash,
                edits=[{"old_text": "esphome:", "new_text": f"{marker}\nesphome:"}],
            )
            self.assertIn("успешно", edit_res.lower(), edit_res)
            self.assertIn("Новый SHA256", edit_res)
            print("  - edit с проверкой SHA256: УСПЕШНО")
        finally:
            await manage_device_config(action="update", configuration="test.yaml", content=orig_yaml)


if __name__ == "__main__":
    unittest.main()
