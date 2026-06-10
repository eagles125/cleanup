"""Plugin loading with failure isolation."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from importlib import import_module, util
from pathlib import Path
from types import ModuleType
from typing import Any

from cleanup_assistant.plugins.contract import (
    CleanupPlugin,
    PluginContractError,
    validate_plugin_contract,
)


@dataclass(slots=True)
class PluginLoadFailure:
    """Non-fatal plugin loading failure."""

    module_name: str
    message: str


@dataclass(slots=True)
class PluginLoadResult:
    """Loaded plugins and isolated failures."""

    plugins: tuple[CleanupPlugin, ...]
    failures: tuple[PluginLoadFailure, ...]


def load_plugins(
    module_names: Sequence[str],
    *,
    extension_paths: Sequence[Path] = (),
) -> PluginLoadResult:
    """Import plugin modules and isolate failures per module."""

    plugins: list[CleanupPlugin] = []
    failures: list[PluginLoadFailure] = []

    for module_name in module_names:
        _load_module_plugins(
            module_name=module_name,
            plugins=plugins,
            failures=failures,
        )

    for extension_path in extension_paths:
        for plugin_file in _extension_plugin_files(extension_path):
            _load_extension_plugin(
                plugin_file=plugin_file,
                plugins=plugins,
                failures=failures,
            )

    return PluginLoadResult(plugins=tuple(plugins), failures=tuple(failures))


def _load_module_plugins(
    *,
    module_name: str,
    plugins: list[CleanupPlugin],
    failures: list[PluginLoadFailure],
) -> None:
    try:
        module = import_module(module_name)
        _append_valid_plugins(module, plugins)
    except (ImportError, AttributeError, TypeError, PluginContractError) as exc:
        failures.append(PluginLoadFailure(module_name=module_name, message=str(exc)))


def _load_extension_plugin(
    *,
    plugin_file: Path,
    plugins: list[CleanupPlugin],
    failures: list[PluginLoadFailure],
) -> None:
    module_name = f"cleanup_assistant_extension_{plugin_file.stem}"
    try:
        module = _load_module_from_file(module_name=module_name, plugin_file=plugin_file)
        _append_valid_plugins(module, plugins)
    except (ImportError, AttributeError, TypeError, PluginContractError, OSError) as exc:
        failures.append(PluginLoadFailure(module_name=str(plugin_file), message=str(exc)))


def _append_valid_plugins(module: ModuleType, plugins: list[CleanupPlugin]) -> None:
    for plugin in _plugins_from_module(module):
        validate_plugin_contract(plugin)
        plugins.append(plugin)


def _extension_plugin_files(extension_path: Path) -> Iterable[Path]:
    if not extension_path.exists() or not extension_path.is_dir():
        return ()
    return tuple(
        path
        for path in sorted(extension_path.glob("*.py"))
        if path.name != "__init__.py" and not path.name.startswith("_")
    )


def _load_module_from_file(*, module_name: str, plugin_file: Path) -> ModuleType:
    spec = util.spec_from_file_location(module_name, plugin_file)
    if spec is None or spec.loader is None:
        msg = f"Cannot load plugin module from {plugin_file}"
        raise ImportError(msg)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _plugins_from_module(module: Any) -> Iterable[CleanupPlugin]:
    if hasattr(module, "get_plugins"):
        plugins = module.get_plugins()
        yield from plugins
        return
    if hasattr(module, "PLUGIN"):
        yield module.PLUGIN
        return
    if hasattr(module, "Plugin"):
        yield module.Plugin()
        return
    msg = f"{module.__name__} does not expose get_plugins, PLUGIN, or Plugin"
    raise AttributeError(msg)
