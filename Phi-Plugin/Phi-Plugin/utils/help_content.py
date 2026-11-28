"""Command groups used by the illustrated help menu."""

from dataclasses import dataclass


@dataclass(frozen=True)
class HelpItem:
    name: str
    command: str
    examples: tuple[str, ...]
    badge: str


@dataclass(frozen=True)
class HelpGroup:
    name: str
    description: str
    color: str
    items: tuple[HelpItem, ...]


HELP_GROUPS = (
    HelpGroup(
        "账号与云存档",
        "登录与绑定请在私聊中操作 · 新成绩需先在游戏内云同步",
        "#f49eb7",
        (
            HelpItem("TapTap 扫码登录", "login", ("phi登录",), "QR"),
            HelpItem("国服 Token 绑定", "bind", ("phi绑定 <SessionToken>",), "CN"),
            HelpItem("国际服绑定", "gbbind", ("phi gbBind <Token>",), "GB"),
            HelpItem("更新云存档与变动图", "update", ("phi更新存档",), "UP"),
            HelpItem("解除账号绑定", "unbind", ("phi解绑",), "OFF"),
        ),
    ),
    HelpGroup(
        "成绩查询",
        "绑定后可用 · 查询使用本地缓存，发送 phi update 刷新",
        "#bda6fa",
        (
            HelpItem("B30 成绩图", "b30", ("phi b30 [额外数 0-72]",), "B30"),
            HelpItem("文字成绩榜", "best", ("phi best [条数 1-99]",), "TOP"),
            HelpItem("FC 成绩图", "fc30", ("phi fc30",), "FC"),
            HelpItem("个人成绩统计", "info", ("phi info",), "RKS"),
            HelpItem("单曲成绩", "score", ("phi score <曲名> [IN]",), "1"),
            HelpItem("历史成绩对比", "hisb30", ("phi hisb30",), "HIS"),
            HelpItem("章节成绩", "chap", ("phi chap <章节>",), "CH"),
            HelpItem("查看 Data", "data", ("phi data",), "DB"),
            HelpItem("谱面实力分析", "profile", ("phi实力分析", "phi profile"), "图"),
        ),
    ),
    HelpGroup(
        "推分与筛选",
        "按目标 RKS、定数和 ACC 查找成绩",
        "#7dd8dc",
        (
            HelpItem("推分建议", "suggest", ("phi suggest [RKS增量]", "例如 phi suggest 0.01"), "+"),
            HelpItem("成绩条件筛选", "list", ("phi list -dif 14-15", "-acc 98-100 IN FC"), "LV"),
            HelpItem("最低 ACC 计算", "lmtacc", ("phi lmtacc <0-100>",), "ACC"),
        ),
    ),
    HelpGroup(
        "曲库与选曲",
        "无需绑定 · 曲绘查询与猜曲绘需要安装曲绘资源",
        "#e9c88c",
        (
            HelpItem("曲目信息", "song", ("phi song <曲名>",), "MUS"),
            HelpItem("谱面资料", "chart", ("phi chart <曲名> [IN]",), "IN"),
            HelpItem("查询曲目别名", "alias", ("phi alias <曲名>",), "AKA"),
            HelpItem("查看曲绘", "ill", ("phi ill <曲名>",), "ART"),
            HelpItem("定数表", "table", ("phi table 15-16 [IN]",), "DIF"),
            HelpItem("随机选曲", "rand", ("phi rand 14-15 [IN]",), "RND"),
            HelpItem("随机课题", "randclg", ("phi randclg [总等级]", "例如 phi randclg 45"), "3"),
            HelpItem("曲库检索", "search", ("phi search bpm 180-200", "或 dif 15-16 / name 曲名"), "FIND"),
        ),
    ),
    HelpGroup(
        "猜曲小游戏",
        "直接回复完整曲名或别名 · 每个会话独立，5 分钟后过期",
        "#9ec7ff",
        (
            HelpItem("提示猜曲", "tipgame", ("phi tipgame",), "?"),
            HelpItem("开字母猜曲", "ltr", ("phi ltr",), "A"),
            HelpItem("猜曲绘", "guess", ("phi guess",), "IMG"),
            HelpItem("曲目信息比较", "fib", ("phi fib", "共 10 次猜测机会"), "VS"),
            HelpItem("获取提示", "tip", ("phi tip / #tip",), "TIP"),
            HelpItem("打开字母", "open", ("phi open <字符>", "或 #open <字符>"), "ABC"),
            HelpItem("结束并公布答案", "ans", ("phi ans / #ans",), "END"),
        ),
    ),
    HelpGroup(
        "日常与帮助",
        "日常服务 · 支持 phi / pg / phigros 前缀",
        "#a8d6af",
        (
            HelpItem("每日签到", "sign", ("phi sign / phi签到",), "DAY"),
            HelpItem("今日人品", "jrrp", ("phi jrrp",), "LUCK"),
            HelpItem("插件帮助", "help", ("phi帮助 / phi help",), "i"),
        ),
    ),
)
