"""Plugin loading with failure isolation."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from importlib import import_module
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


def load_plugins(module_names: Sequence[str]) -> PluginLoadResult:
    """Import plugin modules and isolate failures per module."""

    plugins: list[CleanupPlugin] = []
    failures: list[PluginLoadFailure] = []

    for module_name in module_names:
        try:
            module = import_module(module_name)
            for plugin in _plugins_from_module(module):
                validate_plugin_contract(plugin)
                plugins.append(plugin)
        except (ImportError, AttributeError, TypeError, PluginContractError) as exc:
            failures.append(PluginLoadFailure(module_name=module_name, message=str(exc)))

    return PluginLoadResult(plugins=tuple(plugins), failures=tuple(failures))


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
