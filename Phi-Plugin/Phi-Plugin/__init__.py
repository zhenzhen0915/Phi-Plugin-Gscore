"""Phigros support for GsCore."""

from gsuid_core.sv import Plugins

HOST_PLUGIN_NAME = __name__.split(".")[1]

Plugins(
    name=HOST_PLUGIN_NAME,
    force_prefix=["phi", "phigros", "pg", "#phi", "/phi", "#pg", "/pg"],
    allow_empty_prefix=False,
    alias=["Phigros查分"],
)
