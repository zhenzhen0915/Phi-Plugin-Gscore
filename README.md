# Phi-Plugin · On Gscore

原版由 [Catrong](https://github.com/Catrong) 及贡献者开发。项目地址为 [Catrong/phi-plugin](https://github.com/Catrong/phi-plugin)。

本项目是 **OpenAI Codex 辅助完成的 AI 移植版**。原版面向 Yunzai-Bot，本版面向 GsCore（早柚核心），使用 Python 和 Pillow 实现，提供 Phigros 查分、B30、谱面实力分析和云存档更新对比图。

> [!TIP]
> 本项目在本人平台测试完成可以正常成功运行，可能存在铺面图的下载问题。本人对于此部分了解较少但暂时又想做，因此使用Gpt6.1/6.2Sol AI完成此项目。
> 如果有运行相关的问题，可以在Issue发布相关问题。谢谢！

## 安装到 GsCore

从 GsCore 仓库根目录执行以下命令。插件由 GsCore 启动，需要已有的 GsCore 和机器人适配器。

```sh
git clone https://github.com/zhenzhen0915/Phi-Plugin-Gscore.git gsuid_core/plugins/Phi-Plugin-Gscore
```

GsCore 会在启用自动安装依赖时读取插件的 `pyproject.toml`。手动安装依赖时，在 GsCore 根目录用运行核心的 Python 执行 `python -m pip install ./gsuid_core/plugins/Phi-Plugin-Gscore`。随后启动或重启 GsCore，向已连接的机器人发送 `phi帮助`。

同一个 GsCore 实例只需保留一份插件目录。如果已安装复制版，可继续使用复制方式更新。

曲绘会在使用时自动补齐。也可以在本仓库根目录执行 `python tools/prepare_covers.py`，预先下载整套曲绘。

插件源码位于 `Phi-Plugin/`。通过 ZIP 或复制目录安装、指令和可选曲绘配置见 [插件说明](Phi-Plugin/README.md)。
代码沿用 [GPL-3.0](LICENSE)，资源来源与署名见 [NOTICE](Phi-Plugin/NOTICE.md)。

## 开发验证

在本项目根目录执行以下命令。

```powershell
python -m pip install ".[dev]"
python -m pytest -q
ruff check __init__.py Phi-Plugin tests tools
ruff format --check __init__.py Phi-Plugin tests tools
basedpyright
```

`tools/fetch_reference.py` 只下载研发参考文件；插件运行无需 `reference/` 目录。
