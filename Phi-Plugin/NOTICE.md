Phi-Plugin · On Gscore

原作者：Catrong 及 phi-plugin 贡献者。

本版本由 OpenAI Codex 辅助进行 AI 移植，参考 Catrong/phi-plugin 的查询功能、云存档格式与 RKS 计算，采用 Python 移植到早柚核心。

上游项目：https://github.com/Catrong/phi-plugin

曲目、谱面定数、别名与章节数据来自上游 `resources/info`，参考版本：
`295e32a026f83ec6d06cd442459e00846ad633d5`（2026-10-13 获取）。

二进制读写、AES 参数和 TapTap 接口参考上游 `lib/`；原作者为 Catrong 及贡献者。
原项目采用 GPL-3.0；本项目保留相同许可证，完整文本见 LICENSE。

GsCore 框架：https://github.com/Genshin-bots/gsuid_core

部署者可将自定义头像放在 resources/avatar.jpg，同时用于帮助图横幅。
可选曲绘资源来自 Catrong/phi-plugin-ill 的 illLow 目录，参考提交：
`34958d79502c91f5af16b92f87eaf209f2cafc5a`。`resources/cover_index.json` 记录该提交的 327 张曲绘及其 Git blob 哈希，用于验证下载。
游戏头像来自上游 Catrong/phi-plugin 固定提交的 `resources/html/avatar/`，由 `resources/avatar_index.json` 校验下载。
资源来源：https://github.com/Catrong/phi-plugin-ill
曲绘的版权属于原创作者；本移植版不主张这些素材的版权。游戏字体未随包提供。
Phigros 及其素材权利属于 Pigeon Games 与相应创作者。

谱面实力分析使用空游的小站（https://kyou.net.cn/）公开的谱面标签分类及汇总投票数。
`resources/chart_votes.json` 为 2026-11-28 获取的快照，包含与本插件曲库匹配的 467 张谱面。
项目目录下的 `tools/prepare_chart_votes.py` 可重新生成快照。
