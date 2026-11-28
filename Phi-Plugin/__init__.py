"""Phi-Plugin GsCore plugin distribution."""

from importlib import import_module

if __name__.startswith("plugins."):
    import_module(".Phi-Plugin.phigros_commands", __name__)
