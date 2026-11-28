"""GsCore entry point when the Git checkout is installed directly."""

from importlib import import_module

if __name__.startswith("plugins."):
    import_module(".Phi-Plugin", __name__)
