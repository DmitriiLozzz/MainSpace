"""Редактор запускает этот файл сам при старте. Здесь только ожидание, вся работа в cabin_import.py."""
import re

import unreal


def _headless():
    """Сборка из командной строки (-run=Cook) или без присмотра: импортировать нельзя, выходим молча."""
    system = unreal.SystemLibrary
    command = system.get_command_line() if hasattr(system, "get_command_line") else ""
    unattended = system.is_unattended() if hasattr(system, "is_unattended") else False
    return not unreal.is_editor() or unattended or re.search(r"(^|\s)-run=", command, re.IGNORECASE) is not None


def _wait_for_editor():
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    handle = []

    def tick(_seconds):
        if not handle or registry.is_loading_assets():
            return
        # Снять до работы: окно прогресса само вызывает тики.
        unreal.unregister_slate_post_tick_callback(handle.pop())
        try:
            import cabin_import
            cabin_import.run()
        except Exception as error:
            unreal.log_error(f"Кабина: импорт не запустился: {error}")

    handle.append(unreal.register_slate_post_tick_callback(tick))


try:
    if not _headless():
        _wait_for_editor()
except Exception as error:
    unreal.log_error(f"Кабина: автоматический импорт не включился: {error}")
