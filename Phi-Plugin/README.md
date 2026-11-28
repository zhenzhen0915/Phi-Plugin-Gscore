# Phi-Plugin · On Gscore

原作者为 [Catrong](https://github.com/Catrong) 及 [Catrong/phi-plugin](https://github.com/Catrong/phi-plugin) 贡献者。

本项目是 **OpenAI Codex 辅助完成的 AI 移植版**。插件使用 Python，成绩图由 Pillow 渲染。

## 安装

直接克隆到 GsCore 的 `gsuid_core/plugins/` 请见[仓库安装说明](https://github.com/zhenzhen0915/Phi-Plugin-Gscore#安装到-gscore)。以下为 ZIP 或复制目录的安装方式。

将本文件所在的整个 **Phi-Plugin** 目录复制到：

```text
gsuid_core/plugins/Phi-Plugin/
├── __init__.py
├── __nest__.py
├── pyproject.toml
└── Phi-Plugin/
    ├── __init__.py
    ├── __full__.py
    ├── phigros_commands/
    ├── utils/
    └── resources/
```

重启 GsCore。核心启用自动安装依赖时，会读取本插件的 pyproject.toml。
若关闭自动安装，在 GsCore 根目录使用**运行核心的同一 Python 环境**安装依赖。

```sh
python -m pip install ./gsuid_core/plugins/Phi-Plugin
```

需要已经连接 GsCore 的上游适配器才能收发消息。发送 `phi帮助` 获取分类图片帮助。
B30 优先使用存档里选中的 Phigros 头像。头像未收录时会使用游戏默认头像。自定义 `Phi-Plugin/resources/avatar.jpg` 可用于帮助横幅及离线回退，重启核心即可启用。
前缀默认为 `phi`、`pg`、`phigros`，兼容 `#phi`、`/phi`、`#pg`、`/pg`；可在核心控制台调整。

## 使用

先在**私聊**中发送 `phi绑定 <25位 SessionToken>`。支持 `phi gbBind <Token>` 国际服绑定。
`phi登录` 提供国服 TapTap 扫码；实际授权须使用用户自己的 TapTap 账号确认。
绑定会读取云存档，之后查询使用本地快照；游戏内同步新成绩后发送 `phi update`。

| 功能 | 命令 |
| --- | --- |
| 帮助、解绑、刷新 | `phi帮助`、`phi解绑`、`phi更新存档` |
| B30 图片、五维雷达、文字榜 | `phi b30`、`phi b30 9`、`phi best 30`、`phi fc30` |
| 五维谱面实力分析 | `phi实力分析`、`phi profile` |
| 个人统计、单曲成绩 | `phi info`、`phi score Rrhar'il IN` |
| 推分、历史变化 | `phi suggest 0.01`、`phi hisb30` |
| 成绩筛选 | `phi list -dif 14-15 -acc 98-100 IN FC` |
| 章节成绩、最低 ACC RKS | `phi chap 过去的章节`、`phi lmtacc 98` |
| 曲目信息、谱面、别名、曲绘 | `phi song Credits`、`phi chart Credits AT`、`phi alias Credits`、`phi ill Credits` |
| 定数表、选曲、随机课题 | `phi table 15-16 IN`、`phi rand 14-15 IN`、`phi randclg 45` |
| 曲库检索 | `phi search bpm 180-200`、`phi search dif 15-16`、`phi search name Rrhar` |
| 猜曲 | `phi tipgame`、`phi ltr`、`phi guess`、`phi fib` |
| 游戏控制 | `phi tip`、`phi open a`、`phi ans`，兼容 `#tip`、`#open a`、`#ans` |
| 日常与 Data | `phi sign`、`phi jrrp`、`phi data` |

猜曲游戏中直接回复完整曲名或已知别名。每个群/私聊独立，5 分钟后失效。
`fib` 当前比较章节、曲师、BPM 和 IN 定数，共 10 次机会。

## 配置与数据

核心控制台的 Phi-Plugin 配置提供：

| 配置 | 默认 | 用途 |
| --- | --- | --- |
| `font_path` | 空 | 中文字体的绝对 TTF/TTC 路径；自动检测 Windows 微软雅黑、Linux Noto/WenQuanYi |
| `illustrations` | 空 | 可指定优先使用的本地曲绘目录，支持 `ill/`、`illLow/` |
| `timeout` | 25 | 上游请求超时秒数 |
| `update_cooldown` | 30 | 同账号刷新冷却秒数 |

B30、更新变化图和 `phi ill` 会尝试下载缺少的曲绘，自动校验并缓存到 GsCore 的 `data/Phi-Plugin/illustrations/illLow/`。
如果要提前补齐曲绘，在仓库根目录使用 `python tools/prepare_covers.py`。命令只下载缺失或校验失败的文件，支持 `--proxy` 和 `--output`。
曲绘来自 [phi-plugin-ill](https://github.com/Catrong/phi-plugin-ill)，也可以配置 `illustrations` 指向独立曲绘库。
B30 使用三列磨砂玻璃卡片，显示定数、等效 RKS、成绩、评级与 ACC，并支持独立的 Overflow 分区。
B30 以 2 倍分辨率绘制后导出为 1560 像素宽的 PNG。底部直方图的档位和刻度放大显示，圆角、雷达和曲绘裁切经过抗锯齿处理。
底部等效 RKS 直方图展示 Phi3 + Best27 的 30 个计分位；Phi 成绩可重复进入 Best27，空位计 0，Overflow 不计入。
平均线与计算 RKS 一致。缺少资源的歌曲会显示占位图与提示，仍可生成 B30。
Linux 建议安装 Noto CJK 或指定中文字体，否则系统英文字体可能无法显示中文。

`phi b30` 下方直接展示五维雷达和强弱项，也可用 `phi实力分析` 单独查看。分析使用当前缓存中的成绩和随插件附带的[空游的小站](https://kyou.net.cn/)谱面投票快照，维度是读谱、硬抗、拆谱、定位和多指。
单曲 RKS 至少 0.5 才参与分析。各维度和词条分别取最多 8 张单曲 RKS 最高的谱面，按相应票数占比加权。只有 1–2 张谱面的维度标为估算，强弱项词条至少有 3 张样本。
强项和薄弱词条按该玩家自己的词条评分比较。图中展示分析覆盖率和投票日期，计算在本机完成。

`phi更新存档` 成功后发送图片，显示 RKS 变化、新增或变动的成绩、进入及退出 Best27 / Phi3 的谱面。
分数、ACC、FC 和榜单归属都没变的谱面会跳过，即使榜内名次移动。超过 12 项时分页，重复刷新会显示本次无变化。

运行数据位于核心 `data/Phi-Plugin/`。账号数据由 Fernet 加密，包含绑定凭据、当前/上一份成绩与签到余额；
更新采用原子文件替换。同平台不同机器人账号与用户隔离。备份时同时保存 `accounts/secret.key` 和 `.bin` 文件。
解绑会删除此账号的本地数据。凭据不显示在回复中，也不传给曲绘服务器。

RKS 按 `Best 27 + 最佳 3 个 100% ACC 成绩` 的总和除以 30 计算，不足部分记 0。
同一个 PHI 可以同时计入 Best27 与 Phi3。推分目标是**计算 RKS 的增量**，按百分比向上取整到两位小数，
会模拟满分进入 Phi3 的情况。曲库缺失的谱面会明确提示，推分暂停。

## 当前移植范围

已实现以上查分、曲库、日常与小游戏命令。不是上游全部功能的一比一复制：
尚未迁移上游社区 API（云排行、评论、在线标签查询与投票、APIID）、主题市场、用户间 Notes 转账、任务系统、
新版特殊 SP 资料、谱面物量与版本历史，以及原版多曲开字母和完整版 Friberg 比较。
本地历史保留当前与上一份不同时间的快照，不提供上游完整历史曲线。

离线测试使用合成存档和模拟 HTTP，不需要真实账号，67 项测试通过。
已在 Python 3.13 的 GsCore 实际加载，通过 10 项本机消息测试，覆盖帮助图片、曲绘、曲库、随机课题、绑定校验和猜曲。
真实 TapTap 授权与账号云存档仍需由用户绑定后验证。

存档接口使用 `/1.1/gamesaves`；末尾多余斜杠会引起 HTTP 301，已修正国服与国际服请求。
`gameProgress` 按原项目读取共用的前部字段，不再因文件头版本超过 4 而拒绝绑定；新增尾部字段不影响 Data 读取。
成绩文件 `gameRecord` 继续严格校验版本、难度、数值与长度；加密数据和前部字段损坏仍会报错。

许可证和上游数据来源见 [NOTICE](NOTICE.md) 与 [LICENSE](LICENSE)。
