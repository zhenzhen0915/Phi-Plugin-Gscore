"""Phigros support for GsCore."""

from gsuid_core.sv import Plugins

Plugins(
    name="Phi-Plugin",
    force_prefix=["phi", "phigros", "pg", "#phi", "/phi", "#pg", "/pg"],
    allow_empty_prefix=False,
    alias=["Phigros查分"],
)
