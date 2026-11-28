# Phi-Plugin · On Gscore

原版由 [Catrong](https://github.com/Catrong) 及贡献者开发。项目地址为 [Catrong/phi-plugin](https://github.com/Catrong/phi-plugin)。

本项目是 **OpenAI Codex 辅助完成的 AI 移植版**。原版面向 Yunzai-Bot，本版面向 GsCore（早柚核心），使用 Python 和 Pillow 实现，提供 Phigros 查分、B30、谱面实力分析和云存档更新对比图。

插件源码位于 `Phi-Plugin/`。安装方法、指令和可选曲绘配置见 [插件说明](Phi-Plugin/README.md)。
代码沿用 [GPL-3.0](LICENSE)，资源来源与署名见 [NOTICE](Phi-Plugin/NOTICE.md)。

开发验证：安装 `Phi-Plugin/pyproject.toml` 的依赖与 dev 依赖，然后执行：

```powershell
python -m pytest -q
ruff check Phi-Plugin tests tools
ruff format --check Phi-Plugin tests tools
basedpyright
```

`tools/fetch_reference.py` 只下载研发参考文件；插件运行无需 `reference/` 目录。
