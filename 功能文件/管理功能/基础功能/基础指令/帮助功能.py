from __future__ import annotations

import copy
import hashlib
import random
import re
import time
from typing import Any, Callable, Iterator

from astrbot.api import logger

from 功能文件.管理功能.基础功能.插件运行.权限工具 import (
    获取发送者QQ,
    是群文件清理管理员,
    读取字段,
)

from 功能文件.管理功能.基础功能.QQ官方.QQ官方错误 import 获取QQ官方异常说明

from 功能文件.管理功能.基础功能.QQ官方.QQ官方资料通道 import Route, 事件客户端匹配, 获取QQ认证通道
from 功能文件.管理功能.基础功能.QQ官方.QQ官方消息发送 import (
    提交QQ消息, 提取QQ消息错误字段, QQ消息错误分类, 被动回复已过期,
)


帮助选择等待秒数 = 120
每行按钮数 = 2
待选择帮助会话: dict[str, dict[str, Any]] = {}
返回上一步别名 = {"返回上一步", "返回", "上一步", "返回上一级", "上一级"}
帮助菜单回调前缀 = "帮助回调:菜单:"
帮助命令回调前缀 = "帮助回调:命令:"
静默翻页回调数据 = frozenset(帮助命令回调前缀 + 方向 for 方向 in ("上一页", "下一页"))
QQ官方成员OpenID规则 = re.compile(r"^[A-Za-z0-9_-]{5,128}$")
QQ官方提及Markdown开头规则 = re.compile(r"^\s*<@[A-Za-z0-9_-]{5,128}>(?:\s|\r|\n)*")


def 获取帮助网页地址(配置: Any = None) -> str:
    """控制台现在由 AstrBot 插件页面承载，不再生成独立网页地址。"""
    return ""


def 附加帮助网页地址(文本: str, 配置: Any = None) -> str:
    return 文本

帮助大类 = [
    {
        "名称": "主动触发",
        "小类": [
            {
                "名称": "管理功能",
                "触发项": [
                    {
                        "名称": "群禁言",
                        "触发": "禁言 @成员 / 禁 @成员 1 / 解 @成员",
                        "详情": "管理员可按 @成员 设置禁言时长或解除单个成员禁言；禁言默认 7 天，不带单位的数字按天计算，支持秒、分、时和天。单成员禁言成功后会提及被禁言成员并提示联系群主。",
                        "快捷命令": ["禁言 @成员", "禁 @成员 1", "解 @成员"],
                    },
                    {
                        "名称": "成员移除",
                        "触发": "踢 @成员 / @成员 踢 / 踢了 @成员",
                        "详情": "插件管理员可在 QQ 官方群从提及列表选择成员，例如「@成员甲 @成员乙 踢」。去重后每次最多 20 人，仅移出当前群。权限以 QQ 返回为准。",
                        "快捷命令": ["踢 @成员", "@成员 踢"],
                    },
                    {
                        "名称": "广告拦截开关",
                        "触发": "开广告 / 关广告 / 广告状态",
                        "详情": "插件管理员可在 QQ 官方群内按群独立开启或关闭广告、卡片和数字消息的自动撤回；默认关闭，开启后只处理当前消息，状态保存到运行状态数据库。",

                        "快捷命令": ["开广告", "关广告", "广告状态"],
                    },
                    {
                        "名称": "小说开关",
                        "触发": "小说 / 开小说 / 关小说 / 开番茄 / 开七猫 / 开书旗 / 开追书 / 开QQ阅读 / 开QQ浏览器 / 开得间 / 开点众 / 开盐言 / 开塔读 / 开百度 / 开小米 / 开宜搜 / 开米读 / 开猫眼 / 开酷我 / 开酷匠 / 开连城 / 开西瓜免费小说 / 开疯读 / 开少年梦 / 开菠萝包 / 开晋江 / 开话本 / 开疯狂追书 / 开梧桐 / 开书耽 / 开ZLibrary / 开起点 / 关闭对应功能 / 开测试 / 关测试",
                        "详情": "发送「小说」可查看全局小说功能和各平台状态。管理员发送「关小说」会关闭全部群聊的小说下载与找书；发送「开小说」只恢复全局开关，已单独关闭的平台继续关闭。管理员可用「开平台名」或「开启平台名」切换各平台下载功能。",
                        "快捷命令": [
                            "小说",
                            "开小说",
                            "关小说",
                            "开番茄",
                            "开七猫",
                            "开书旗",
                            "开追书",
                            "开QQ阅读",
                            "开QQ浏览器",
                            "开得间",
                            "开点众",
                            "开盐言",
                            "开塔读",
                            "开百度",
                            "开小米",
                            "开宜搜",
                            "开米读",
                            "开猫眼",
                            "开酷我",
                            "开酷匠",
                            "开连城",
                            "开西瓜免费小说",
                            "开疯读",
                            "开少年梦",
                            "开菠萝包",
                            "开晋江",
                            "开话本",
                            "开疯狂追书",
                            "开梧桐",
                            "开书耽",
                            "开ZLibrary",
                            "开起点",
                            "开测试",
                            "关测试",
                        ],
                    },
                    {
                        "名称": "ZLibrary账号创建",
                        "触发": "注册ZLibrary / 创建ZLibrary账号",
                        "详情": "白名单管理员每次主动命令通过 API 创建一个随机域名邮箱，等待验证码、注册并用全新会话验证登录。须先在插件配置填写邮箱 API Key 并配置可用 MySQL；账号仅保存到数据库供找书搜索使用，不在聊天或控制台显示凭据，公开链接下载仍可独立使用。",
                        "快捷命令": ["注册ZLibrary", "创建ZLibrary账号"],
                    },
                    {
                        "名称": "小说网盘",
                        "触发": "网盘 / 网盘状态 / 当前网盘 / 换UC / 换夸克 / 换百度 / UC换N / 夸换N / 夸克换N / 百换N / 百度换N / 夸克登录 / 添加夸克 / 夸克账号 / 删夸克N / 直接粘贴网盘 Cookie",
                        "详情": "查看或切换 UC、夸克和百度主分享网盘，并查看各平台账号数量。群内发送「关网盘」只关闭本群小说网盘并直接发送文件，「开网盘」恢复所有机器人共用的默认网盘；也可在消息页群菜单选择。插件配置 Cookie 作为账号1，白名单管理员继续粘贴同平台 Cookie 会新增账号；在群内发送「UC换N」「夸换N」或「百度换N」只切换当前群对应平台账号，未设置时默认账号1，三个平台互不影响。白名单管理员可私聊发送「夸克登录」获取网页扫码二维码，扫码成功后保存为新的夸克账号；私聊发送「添加夸克」查看添加方式，发送「夸克账号」可查看夸克账号名称和脱敏手机号，发送「删夸克N」删除账号；也可直接粘贴普通 Cookie、Cookie 请求头、curl、Cookie Editor JSON 或 cookies.txt。",
                        "快捷命令": [
                            "网盘状态",
                            "UC换2",
                            "夸换2",
                            "百度换2",
                            "夸克登录",
                            "添加夸克",
                            "夸克账号",
                            "删夸克2",
                            "换UC",
                            "换夸克",
                            "换百度",
                        ],
                    },
                    {
                        "名称": "QQ阅读登录",
                        "触发": "直接发送含 ywguid / ywkey 的 Cookie",
                        "详情": "直接粘贴 QQ阅读 Cookie，无需命令前缀；支持普通 Cookie、ywkey/ywguid 冒号两行文本、Cookie 头、curl、Cookie Editor JSON 和 cookies.txt。有效登录态保存到 MySQL，新 Cookie 会覆盖旧登录态。",
                    },
                    {
                        "名称": "状态",
                        "触发": "状态",
                        "详情": "查看系统位数、CPU占用、物理内存、磁盘空间、系统进程、操作系统、框架版本、数据库状态、运行时间和当前时间；每次输入时检查一次数据库。",
                    },
                    {
                        "名称": "帮助",
                        "触发": "帮助 / 帮助 数字 / 0",
                        "详情": "查看帮助菜单，数字选择下一层，0 返回上一层。",
                    },
                    {
                        "名称": "进群欢迎开关",
                        "触发": "开启进群欢迎 / 关闭进群欢迎 / 进群欢迎状态",
                        "详情": "插件管理员可设置本群的自动欢迎，默认开启。同群机器人共用。关闭后，新成员或机器人入群时不发欢迎消息，仍可使用帮助和教程。",
                        "快捷命令": ["开启进群欢迎", "关闭进群欢迎", "进群欢迎状态"],
                    },
                ],
            },
        ],
    },
    {
        "名称": "被动触发",
        "小类": [
            {
                "名称": "小说功能",
                "触发项": [
                    {
                        "名称": "找书",
                        "触发": "找关键词 / 找书 关键词 / 找书名 关键词 / 找作者 关键词 / 平台名找关键词 / 上一页 / 下一页",
                        "详情": "聚合搜索番茄、番茄畅听、七猫、QQ阅读、QQ浏览器、书旗、追书、得间、点众、塔读、百度小说、小米小说、宜搜、米读、猫眼、酷我、酷匠、连城、西瓜免费小说、疯读、少年梦、菠萝包、晋江、话本、疯狂追书、梧桐、书耽、起点和 Z-Library；Z-Library 使用数据库中已验证账号搜索。起点仅收录公开免费完整章节。番茄与番茄畅听分别请求、分别显示，共用现有番茄开关。发送“番茄找书名”“番茄畅听找书名”“七猫找书名”“QQ阅读找书名”“QQ浏览器找书名”等仅搜索指定平台，兼容大小写及空格；同样支持“平台名找作者 作者名”。可自动识别或显式指定书名、作者，按匹配方式、实际匹配字数、覆盖率和跨平台共识排序，无关结果不展示；每页 5 条，编号跨页连续，直接发送编号下载；点击书名或作者后也可发送选书指令。每本两行显示书名及作者、平台和完结/连载状态，未知状态如实显示；点击本人翻页按钮直接翻页，兼容文字翻页。",
                    },
                    {
                        "名称": "七猫小说",
                        "触发": "七猫链接/七猫分享卡片",
                        "详情": "识别七猫链接或分享卡片，下载完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "书旗小说",
                        "触发": "书旗链接/书旗分享卡片",
                        "详情": "识别书旗长篇、短篇和短链；一次读取完整目录后按正文 URL 动态并发下载单章，仅重试失败章节，缺章时停止；完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "追书小说",
                        "触发": "追书神器链接/追书分享卡片",
                        "详情": "识别追书神器分享链接，自动建立游客会话并按目录逐章获取密钥与正文；复用异步 HTTP 会话，正文和密钥并发请求，完整合成 TXT 后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "QQ阅读",
                        "触发": "QQ阅读详情/目录/分享链接",
                        "详情": "识别 QQ阅读链接，使用 App 身份、csigs 签名、动态密钥池和 Fetcher 下载正文；数据库存在 QQ阅读登录态时以最新 Cookie 的 ywguid/ywkey 覆盖固定账号字段；site=4 出版书同时解析 CTEB 与 EPUB 加密资源；完整合成 TXT 后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "QQ浏览器小说",
                        "触发": "QQ浏览器小说链接 / qb://ext/novelreader 深链",
                        "详情": "使用 QQ 浏览器公开搜索、详情、目录和正文接口，按番茄格式生成完整 TXT；不包含 Cookie、EPUB、封面或独立上传功能。",
                    },
                    {
                        "名称": "番茄小说",
                        "触发": "番茄链接/番茄 JSON 分享卡片",
                        "详情": "识别番茄链接或分享卡片，使用小说功能内置的番茄畅听下载逻辑；完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "得间小说",
                        "触发": "得间/掌阅链接",
                        "详情": "识别得间/掌阅链接，使用本地 App 接口下载；完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "点众小说",
                        "触发": "点众链接",
                        "详情": "识别点众链接，使用本地 App 接口下载（含广告解锁）；完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "盐言 / 知乎小说",
                        "触发": "知乎找关键词 / 盐言找关键词 / 盐言与知乎书籍、章节链接和分享卡片",
                        "详情": "支持指定知乎或盐言找书及聚合搜索，搜索结果翻页和编号选书共用原流程；缺失的作者、状态保持未知，不把合集名称当作者。保留原盐言 / 知乎分享链接、文章和专栏下载；在控制台知乎分区登录并核实 VIP 后，使用新增 App 正文、详情、解密和链接转换。未登录、非 VIP 或状态未确认时继续原流程，单章分享保持单章；TXT 与当前选择的小说网盘交付保持一致。",
                    },
                    {
                        "名称": "塔读小说",
                        "触发": "塔读链接/找书结果",
                        "详情": "识别 reader.tadu.com 书籍链接和找书结果，使用塔读 App 接口获取详情、目录和 TDZ 正文；目录和正文通过异步 HTTP 连接复用，最高 400 路并发，内嵌加密与正文解析逻辑，缺章不生成部分 TXT，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "百度小说",
                        "触发": "百度小说链接/百度小说分享卡片",
                        "详情": "识别百度小说链接或分享卡片，使用百度详情、目录和 AES 正文接口，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "小米小说",
                        "触发": "小米小说链接/小米小说分享卡片",
                        "详情": "识别小米浏览器小说链接或分享卡片，使用详情、目录和正文接口，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "宜搜小说",
                        "触发": "宜搜小说链接/分享卡片",
                        "详情": "识别宜搜链接或分享卡片，使用异步复用会话和库解密正文，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "米读小说",
                        "触发": "米读小说链接/分享卡片",
                        "详情": "识别米读链接或分享卡片，使用异步复用会话读取详情、目录和正文，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "猫眼小说",
                        "触发": "猫眼/掌阅链接",
                        "详情": "识别猫眼或掌阅链接，使用异步复用会话读取详情、目录和正文，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "酷我小说",
                        "触发": "酷我小说链接/分享卡片",
                        "详情": "识别酷我链接，使用异步复用会话读取详情、目录和明文正文，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "酷匠小说",
                        "触发": "酷匠小说链接/分享卡片",
                        "详情": "识别酷匠链接，使用异步复用会话和库解密正文，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "连城小说",
                        "触发": "连城小说链接/分享卡片",
                        "详情": "识别连城链接，使用异步复用会话读取详情、目录和 HTML 正文，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "西瓜免费小说",
                        "触发": "西瓜找关键词 / 找书结果",
                        "详情": "使用西瓜免费小说 App 接口，以游客身份搜索和下载；200 路异步并发、同本书复用 HTTP 会话，提示和 TXT 格式与番茄一致，完成后沿用当前群的网盘或文件直发设置。",
                    },
                    {
                        "名称": "疯读小说",
                        "触发": "疯读找关键词 / 找书结果 / 疯读小说链接",
                        "详情": "使用疯读 App 游客接口搜索和下载；连续章节每批100章、最多8路异步并发，同本书复用HTTP会话，保持标准下载提示与TXT格式，完成后沿用当前群的网盘或文件直发设置。",
                    },
                    {
                        "名称": "少年梦小说",
                        "触发": "少年梦找关键词 / 找书结果 / 少年梦 书籍ID / 官网分享链接",
                        "详情": "搜索少年梦书名或作者后选号，也可发送少年梦书籍ID或官网分享链接。正文通过草稿接口获取，最多200路异步请求，同本书复用HTTP会话；下载提示、TXT以及当前群网盘或文件直发沿用统一流程。",
                    },
                    {
                        "名称": "菠萝包小说",
                        "触发": "菠萝包小说链接/分享卡片",
                        "详情": "识别菠萝包链接，使用异步复用会话读取详情、目录和明文正文，按番茄格式生成完整 TXT；缺少任意章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "晋江小说",
                        "触发": "晋江链接/分享卡片",
                        "详情": "识别晋江书籍链接或分享卡片，只下载接口确认可公开读取的章节；复用异步 HTTP 会话并发请求明文正文，付费章节不请求，缺少任意公开章节时不生成部分 TXT，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "话本小说",
                        "触发": "话本小说链接/分享卡片/找书结果",
                        "详情": "识别 ihuaben.com 书籍及目录链接，复用异步 HTTP 连接读取详情、目录和正文，按章节数量动态调节并发，最高 400 路；按番茄格式生成完整 TXT，缺少章节时停止，完成后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "疯狂追书小说",
                        "触发": "找书结果 / 疯狂追书 书籍ID",
                        "详情": "使用找书指令搜索书名或作者，或发送疯狂追书加24位书籍ID；复用异步 HTTP 会话，按章节数量动态调节并发，最高400路，使用解密库读取正文；下载提示、字数、TXT文件名、声明、头部与编码均复用番茄格式，完整下载后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "梧桐小说",
                        "触发": "找书结果 / 梧桐 书籍ID",
                        "详情": "使用找书指令搜索书名或作者，或发送梧桐加24位书籍ID；复用异步 HTTP 会话，按章节数量动态调节并发，最高400路，使用解密库读取正文；下载提示、字数、TXT文件名、声明、头部与编码均复用番茄格式，完整下载后上传当前选择的小说网盘并发送“点击打开”按钮。",
                    },
                    {
                        "名称": "书耽小说",
                        "触发": "书耽详情链接 / 分享卡片 / 书耽找关键词 / 找书结果",
                        "详情": "直接发送书耽详情链接即可下载，也可以按书名或作者搜索后发送结果编号。下载复用一个异步 HTTP 会话，正文最多同时请求 200 章，下载提示和 TXT 沿用番茄格式，再通过当前群选择的网盘交付。",
                    },
                    {
                        "名称": "Z-Library小说",
                        "触发": "zh.z-library.sk/book/书籍ID 链接",
                        "详情": "不使用账号登录；读取公开详情页提供的整本文件，支持 EPUB、FB2、PDF、HTML 和 TXT 转换为小说 TXT 后上传网盘。",
                    },
                    {
                        "名称": "起点小说",
                        "触发": "起点分享链接 / 起点找关键词 / 起点找作者 作者名",
                        "详情": "直接发送起点书籍链接或官方分享短链即可下载。也可以发送「起点找书名 仙逆」或「起点找作者 耳根」，再按结果编号选书。起点仅收录起点 App 公开免费完整章节，不含付费、限免或需登录的章节。",
                    },
                ],
            },
            {
                "名称": "群管功能",
                "触发项": [
                    {
                        "名称": "成员禁言",
                        "触发": "禁言 @成员 / 禁 @成员 1 / 解除禁言 @成员 / 解 @成员",
                        "详情": "管理员可按 @成员 设置禁言时长；禁言默认 7 天，不带单位的数字按天计算，支持秒、分、时和天，成功后会 @被禁言成员并提示联系群主，使用解除禁言或解立即解除。",
                    },
                    {
                        "名称": "成员移除",
                        "触发": "踢 @成员 / @成员 踢 / 踢了 @成员",
                        "详情": "仅插件管理员可用。从 QQ 提及列表选择成员，例如「@成员甲 @成员乙 踢」，去重后每次最多 20 人，仅移出当前群。",
                    },
                    {
                        "名称": "数字撤回",
                        "触发": "连续 9-12 位数字",
                        "详情": "QQ群主和管理员不撤回；普通成员撤回当前消息并拉取 100 条群历史，最多撤回该用户最近 8 条消息。",
                    },
                    {
                        "名称": "卡片撤回",
                        "触发": "群名片/JSON 卡片/群分享卡片",
                        "详情": "QQ群主和管理员不撤回；普通成员自动撤回当前卡片消息，并最多撤回该用户最近 8 条消息；成功禁言后只发送一条发送者提醒。",
                    },
                    {
                        "名称": "合并转发撤回",
                        "触发": "合并转发/聊天记录",
                        "详情": "QQ群主和管理员不撤回；普通成员自动撤回当前合并转发消息，并最多撤回该用户最近 8 条消息；成功禁言后只发送一条发送者提醒。",
                    },
                    {
                        "名称": "QQ闪传撤回",
                        "触发": "QQ闪传",
                        "详情": "QQ群主和管理员不撤回；普通成员自动撤回当前 QQ 闪传消息，并最多撤回该用户最近 8 条消息；成功禁言后只发送一条发送者提醒。",
                    },
                ],
            },
        ],
    },
]


# ===== 状态机 =====
# 层级: 大类 -> 小类 -> 触发项 -> 详情
# 状态字段: 层级, 大类序号, 小类序号, 触发项序号(小类内)


def 处理帮助指令(event: Any, 命令文本: str, 配置: Any) -> str | None:
    文本 = str(命令文本 or "").strip()
    if not 文本:
        return None

    会话键 = 获取帮助会话键(event)
    帮助匹配 = re.fullmatch(r"帮助\s*(\d{1,2})?", 文本, re.IGNORECASE)
    if 帮助匹配:
        if not 是群文件清理管理员(event, 配置):
            return None
        编号 = 帮助匹配.group(1)
        if 编号:
            return 进入大类小类列表(会话键, 编号)
        设置帮助状态(会话键, "大类")
        return 附加帮助网页地址(格式化帮助大类(), 配置)

    帮助状态 = 获取有效帮助状态(会话键)
    目标 = 匹配任意层级名称(文本)
    if not (
        (帮助状态 is not None and re.fullmatch(r"\d{1,2}", 文本))
        or 文本 in 返回上一步别名
        or 目标 is not None
    ):
        return None
    是管理员 = 是群文件清理管理员(event, 配置)
    if 帮助状态 is not None and (
        re.fullmatch(r"\d{1,2}", 文本) or 文本 in 返回上一步别名
    ):
        if not 是管理员:
            待选择帮助会话.pop(会话键, None)
            return None
        编号文本 = "0" if 文本 in 返回上一步别名 else 文本
        return 处理帮助数字选择(会话键, 帮助状态, 编号文本, 配置)
    if 帮助状态 is None and 文本 in 返回上一步别名:
        if not 是管理员:
            return None
        设置帮助状态(会话键, "大类")
        return 格式化帮助大类()
    if 目标 is not None:
        if not 是管理员:
            if 帮助状态 is not None:
                待选择帮助会话.pop(会话键, None)
                return None
            return None
        return 跳转到目标(会话键, 目标)

    return None


def 设置帮助状态(
    会话键: str,
    层级: str,
    大类序号: int | None = None,
    小类序号: int | None = None,
    触发项序号: int | None = None,
) -> None:
    待选择帮助会话[会话键] = {
        "时间": time.time(),
        "层级": 层级,
        "大类序号": 大类序号,
        "小类序号": 小类序号,
        "触发项序号": 触发项序号,
    }


def 获取有效帮助状态(会话键: str) -> dict[str, Any] | None:
    帮助状态 = 待选择帮助会话.get(会话键)
    if not 帮助状态:
        return None
    开始时间 = 帮助状态.get("时间")
    if (
        isinstance(开始时间, (int, float))
        and time.time() - 开始时间 <= 帮助选择等待秒数
    ):
        return 帮助状态
    待选择帮助会话.pop(会话键, None)
    return None


# ===== 纯文本版 =====


def 格式化帮助大类() -> str:
    行列表 = ["请选择帮助大类："]
    for 序号, 大类 in enumerate(帮助大类, start=1):
        行列表.append(f"{序号}. {大类['名称']}")
    return "\n".join(行列表)


def 进入大类小类列表(会话键: str, 编号文本: str) -> str:
    编号 = int(编号文本)
    if 编号 < 1 or 编号 > len(帮助大类):
        return f"帮助编号无效，请发送 1-{len(帮助大类)}"
    设置帮助状态(会话键, "小类", 编号 - 1)
    return 格式化小类列表(编号 - 1)


def 格式化小类列表(大类序号: int) -> str:
    大类 = 帮助大类[大类序号]
    行列表 = [f"{大类['名称']}："]
    for 序号, 小类 in enumerate(大类["小类"], start=1):
        行列表.append(f"{序号}. {小类['名称']}")
    行列表.append("0. 返回上一步")
    return "\n".join(行列表)


def 格式化小类触发项列表(大类序号: int, 小类序号: int) -> str:
    大类 = 帮助大类[大类序号]
    小类 = 大类["小类"][小类序号]
    行列表 = [f"{大类['名称']} - {小类['名称']}："]
    for 序号, 触发项 in enumerate(小类["触发项"], start=1):
        行列表.append(f"{序号}. {触发项['触发']}")
    行列表.append("0. 返回上一步")
    return "\n".join(行列表)


def 格式化帮助详情(大类序号: int, 小类序号: int, 触发编号文本: str) -> str:
    小类 = 帮助大类[大类序号]["小类"][小类序号]
    if not 触发编号文本.isdigit():
        return f"帮助编号无效，请发送 1-{len(小类['触发项'])} 或 0 返回上一步"
    触发编号 = int(触发编号文本)
    if 触发编号 < 1 or 触发编号 > len(小类["触发项"]):
        return f"帮助编号无效，请发送 1-{len(小类['触发项'])} 或 0 返回上一步"

    触发项 = 小类["触发项"][触发编号 - 1]
    return "\n".join(
        [
            触发项["名称"],
            f"触发：{触发项['触发']}",
            触发项["详情"],
            "0. 返回上一步",
        ]
    )


def 处理帮助数字选择(
    会话键: str, 帮助状态: dict[str, Any], 编号文本: str, 配置: Any = None
) -> str:
    层级 = 帮助状态.get("层级")
    大类序号 = 帮助状态.get("大类序号")
    小类序号 = 帮助状态.get("小类序号")

    if 编号文本 == "0":
        return 返回帮助上一层(会话键, 层级, 大类序号, 小类序号, 配置)

    if 层级 == "大类":
        return 进入大类小类列表(会话键, 编号文本)

    if 层级 == "小类" and isinstance(大类序号, int):
        编号 = int(编号文本)
        小类列表 = 帮助大类[大类序号]["小类"]
        if 编号 < 1 or 编号 > len(小类列表):
            return f"帮助编号无效，请发送 1-{len(小类列表)} 或 0 返回上一步"
        设置帮助状态(会话键, "触发项", 大类序号, 编号 - 1)
        return 格式化小类触发项列表(大类序号, 编号 - 1)

    if (
        层级 in {"触发项", "详情"}
        and isinstance(大类序号, int)
        and isinstance(小类序号, int)
    ):
        触发项序号 = int(编号文本) - 1 if 编号文本.isdigit() else None
        设置帮助状态(会话键, "详情", 大类序号, 小类序号, 触发项序号)
        return 格式化帮助详情(大类序号, 小类序号, 编号文本)

    设置帮助状态(会话键, "大类")
    return 附加帮助网页地址(格式化帮助大类(), 配置)


def 返回帮助上一层(
    会话键: str,
    层级: str,
    大类序号: Any,
    小类序号: Any,
    配置: Any = None,
) -> str:
    if 层级 == "详情" and isinstance(大类序号, int) and isinstance(小类序号, int):
        设置帮助状态(会话键, "触发项", 大类序号, 小类序号)
        return 格式化小类触发项列表(大类序号, 小类序号)
    if 层级 == "触发项" and isinstance(大类序号, int) and isinstance(小类序号, int):
        设置帮助状态(会话键, "小类", 大类序号)
        return 格式化小类列表(大类序号)
    if 层级 == "小类" and isinstance(大类序号, int):
        设置帮助状态(会话键, "大类")
        return 附加帮助网页地址(格式化帮助大类(), 配置)
    待选择帮助会话.pop(会话键, None)
    return "已退出帮助菜单"


# ===== Markdown 版 =====


def 格式化帮助大类MD() -> str:
    行列表 = ["## 请选择帮助大类\n"]
    for 序号, 大类 in enumerate(帮助大类, start=1):
        行列表.append(f"**{序号}.** {大类['名称']}")
    return "\n".join(行列表)


def 进入大类小类列表MD(会话键: str, 编号文本: str) -> str:
    编号 = int(编号文本)
    if 编号 < 1 or 编号 > len(帮助大类):
        return f"帮助编号无效，请发送 1-{len(帮助大类)}"
    设置帮助状态(会话键, "小类", 编号 - 1)
    return 格式化小类列表MD(编号 - 1)


def 格式化小类列表MD(大类序号: int) -> str:
    大类 = 帮助大类[大类序号]
    行列表 = [f"## {大类['名称']}\n"]
    for 序号, 小类 in enumerate(大类["小类"], start=1):
        行列表.append(f"**{序号}.** {小类['名称']}")
    行列表.append("\n**0.** 返回上一步")
    return "\n".join(行列表)


def 格式化小类触发项列表MD(大类序号: int, 小类序号: int) -> str:
    大类 = 帮助大类[大类序号]
    小类 = 大类["小类"][小类序号]
    行列表 = [f"## {大类['名称']} - {小类['名称']}\n"]
    for 序号, 触发项 in enumerate(小类["触发项"], start=1):
        行列表.append(f"**{序号}.** `{触发项['触发']}`")
    行列表.append("\n**0.** 返回上一步")
    return "\n".join(行列表)


def 格式化帮助详情MD(大类序号: int, 小类序号: int, 触发编号文本: str) -> str:
    小类 = 帮助大类[大类序号]["小类"][小类序号]
    if not 触发编号文本.isdigit():
        return f"帮助编号无效，请发送 1-{len(小类['触发项'])} 或 0 返回上一步"
    触发编号 = int(触发编号文本)
    if 触发编号 < 1 or 触发编号 > len(小类["触发项"]):
        return f"帮助编号无效，请发送 1-{len(小类['触发项'])} 或 0 返回上一步"

    触发项 = 小类["触发项"][触发编号 - 1]
    return "\n".join(
        [
            f"## {触发项['名称']}\n",
            f"**触发：** `{触发项['触发']}`\n",
            触发项["详情"],
            "\n**0.** 返回上一步",
        ]
    )


def 处理帮助数字选择MD(
    会话键: str, 帮助状态: dict[str, Any], 编号文本: str, 配置: Any = None
) -> str:
    层级 = 帮助状态.get("层级")
    大类序号 = 帮助状态.get("大类序号")
    小类序号 = 帮助状态.get("小类序号")

    if 编号文本 == "0":
        return 返回帮助上一层MD(会话键, 层级, 大类序号, 小类序号, 配置)

    if 层级 == "大类":
        return 进入大类小类列表MD(会话键, 编号文本)

    if 层级 == "小类" and isinstance(大类序号, int):
        编号 = int(编号文本)
        小类列表 = 帮助大类[大类序号]["小类"]
        if 编号 < 1 or 编号 > len(小类列表):
            return f"帮助编号无效，请发送 1-{len(小类列表)} 或 0 返回上一步"
        设置帮助状态(会话键, "触发项", 大类序号, 编号 - 1)
        return 格式化小类触发项列表MD(大类序号, 编号 - 1)

    if (
        层级 in {"触发项", "详情"}
        and isinstance(大类序号, int)
        and isinstance(小类序号, int)
    ):
        触发项序号 = int(编号文本) - 1 if 编号文本.isdigit() else None
        设置帮助状态(会话键, "详情", 大类序号, 小类序号, 触发项序号)
        return 格式化帮助详情MD(大类序号, 小类序号, 编号文本)

    设置帮助状态(会话键, "大类")
    return 附加帮助网页地址(格式化帮助大类MD(), 配置)


def 返回帮助上一层MD(
    会话键: str,
    层级: str,
    大类序号: Any,
    小类序号: Any,
    配置: Any = None,
) -> str:
    if 层级 == "详情" and isinstance(大类序号, int) and isinstance(小类序号, int):
        设置帮助状态(会话键, "触发项", 大类序号, 小类序号)
        return 格式化小类触发项列表MD(大类序号, 小类序号)
    if 层级 == "触发项" and isinstance(大类序号, int) and isinstance(小类序号, int):
        设置帮助状态(会话键, "小类", 大类序号)
        return 格式化小类列表MD(大类序号)
    if 层级 == "小类" and isinstance(大类序号, int):
        设置帮助状态(会话键, "大类")
        return 附加帮助网页地址(格式化帮助大类MD(), 配置)
    待选择帮助会话.pop(会话键, None)
    return "已退出帮助菜单"


# ===== 键盘按钮生成 =====


def 生成按钮(
    编号: str,
    标签: str,
    点击后标签: str = "",
    自动发送: bool = False,
    data为标签: bool = True,
) -> dict[str, Any]:
    """生成 QQ 官方指令按钮。

    自动发送参数仅保留兼容旧调用；当前群聊和私聊统一使用同一套按钮格式，
    指令按钮固定 enter=True，点击后直接发送。
    """
    data值 = 标签 if data为标签 else 编号
    动作: dict[str, Any] = {
        "type": 2,
        "permission": {"type": 2},
        "data": data值,
        "enter": True,
        "unsupport_tips": "请发送对应文字",
    }
    return {
        "id": data值,
        "render_data": {"label": 标签, "visited_label": 点击后标签 or 标签},
        "action": 动作,
    }


def 解析帮助回调命令(文本: str) -> tuple[str, str] | None:
    """解析 QQ 官方原生回调投递的帮助菜单或快捷命令。"""
    数据 = str(文本 or "").strip()
    for 类型, 前缀 in (("菜单", 帮助菜单回调前缀), ("命令", 帮助命令回调前缀)):
        if 数据.startswith(前缀):
            命令 = 数据[len(前缀) :].strip()
            if 命令 and len(命令) <= 100:
                return 类型, 命令
    return None


def 生成帮助回调按钮(
    编号: str,
    标签: str,
    点击后标签: str = "",
    自动发送: bool = False,
    data为标签: bool = True,
    快捷命令: bool = False,
) -> dict[str, Any]:
    """生成帮助菜单专用的 QQ 官方原生回调按钮。

    `action.type=1` 点击后只向后端投递互动事件，不会把按钮数据发到聊天。
    `自动发送` 仅保留原调用兼容；帮助按钮始终使用回调模式。
    """
    del 自动发送
    命令 = str(标签 if data为标签 else 编号).strip()
    前缀 = 帮助命令回调前缀 if 快捷命令 else 帮助菜单回调前缀
    数据 = 前缀 + 命令
    按钮ID = "help_" + hashlib.sha1(数据.encode("utf-8")).hexdigest()[:24]
    return {
        "id": 按钮ID,
        "render_data": {"label": 标签, "visited_label": 点击后标签 or 标签},
        "action": {
            "type": 1,
            "permission": {"type": 2},
            "data": 数据,
            "unsupport_tips": "当前客户端暂不支持该操作",
        },
    }


def 生成返回按钮(自动发送: bool = False) -> dict[str, Any]:
    return 生成按钮("返回上一步", "返回上一步", "已返回", 自动发送, data为标签=False)


def 生成帮助返回回调按钮(自动发送: bool = False) -> dict[str, Any]:
    return 生成帮助回调按钮(
        "返回上一步", "返回上一步", "已返回", 自动发送, data为标签=False
    )


def 按钮分行(
    按钮列表: list[dict[str, Any]], 每行最多: int = 每行按钮数
) -> list[dict[str, Any]]:
    return [
        {"buttons": 按钮列表[开始 : 开始 + 每行最多]}
        for 开始 in range(0, len(按钮列表), 每行最多)
    ]


def 按钮分行带返回(
    按钮列表: list[dict[str, Any]], 返回按钮: dict[str, Any], 每行最多: int = 每行按钮数
) -> list[dict[str, Any]]:
    行 = 按钮分行(按钮列表, 每行最多)
    行.append({"buttons": [返回按钮]})
    return 行


def 生成帮助网页按钮(配置: Any = None) -> dict[str, Any] | None:
    return None


def 生成帮助大类键盘(
    自动发送: bool = False, 配置: Any = None
) -> dict[str, Any]:
    按钮列表 = [
        生成帮助回调按钮(大类["名称"], 大类["名称"], 自动发送=自动发送)
        for 大类 in 帮助大类
    ]
    网页按钮 = 生成帮助网页按钮(配置)
    if 网页按钮 is not None:
        按钮列表.append(网页按钮)
    return {"rows": 按钮分行带返回(按钮列表, 生成帮助返回回调按钮(自动发送))}


def 生成小类键盘(大类序号: int, 自动发送: bool = False) -> dict[str, Any]:
    大类 = 帮助大类[大类序号]
    按钮列表 = [
        生成帮助回调按钮(小类["名称"], 小类["名称"], 自动发送=自动发送)
        for 小类 in 大类["小类"]
    ]
    return {"rows": 按钮分行带返回(按钮列表, 生成帮助返回回调按钮(自动发送))}


def 生成小类触发项键盘(
    大类序号: int, 小类序号: int, 自动发送: bool = False
) -> dict[str, Any]:
    小类 = 帮助大类[大类序号]["小类"][小类序号]
    用按钮字 = bool(小类.get("按钮字触发"))
    按钮列表 = []
    for 触发项 in 小类["触发项"]:
        if 用按钮字:
            data值 = 触发项.get("按钮data") or 触发项["名称"]
            按钮列表.append(
                生成帮助回调按钮(
                    data值, 触发项["名称"], 自动发送=自动发送, data为标签=False
                )
            )
        elif 触发项.get("快捷命令"):
            按钮列表.append(
                生成帮助回调按钮(触发项["名称"], 触发项["名称"], 自动发送=自动发送)
            )
        else:
            按钮列表.append(
                生成帮助回调按钮(触发项["名称"], 触发项["名称"], 自动发送=自动发送)
            )
    return {"rows": 按钮分行带返回(按钮列表, 生成帮助返回回调按钮(自动发送))}


def 生成帮助详情键盘(
    触发项: dict[str, Any] | None = None,
    自动发送: bool = False,
    配置: Any = None,
    群号: str = "",
) -> dict[str, Any]:
    快捷命令 = 触发项.get("快捷命令") if isinstance(触发项, dict) else None
    if not 快捷命令:
        return {"rows": [{"buttons": [生成帮助返回回调按钮(自动发送)]}]}
    行: list[dict[str, Any]] = []
    静态按钮列表 = []
    for 命令 in 快捷命令:
        if isinstance(命令, dict):
            data值 = str(命令.get("data") or "")
            标签 = str(命令.get("label") or data值)
            静态按钮列表.append(
                生成帮助回调按钮(
                    data值, 标签, 自动发送=自动发送, data为标签=False, 快捷命令=True
                )
            )
        else:
            静态按钮列表.append(
                生成帮助回调按钮(命令, 命令, 自动发送=自动发送, 快捷命令=True)
            )
    行.extend(按钮分行(静态按钮列表, 每行最多=每行按钮数))
    行.append({"buttons": [生成帮助返回回调按钮(自动发送)]})
    return {"rows": 行}


def 获取帮助键盘(
    会话键: str, 自动发送: bool = False, 配置: Any = None, 群号: str = ""
) -> dict[str, Any] | None:
    帮助状态 = 获取有效帮助状态(会话键)
    if 帮助状态 is None:
        return None
    层级 = 帮助状态.get("层级")
    大类序号 = 帮助状态.get("大类序号")
    小类序号 = 帮助状态.get("小类序号")
    if 层级 == "大类":
        return 生成帮助大类键盘(自动发送, 配置)
    if 层级 == "小类" and isinstance(大类序号, int):
        键盘 = 生成小类键盘(大类序号, 自动发送)
        return 检查键盘行数(键盘, 大类序号, None)
    if 层级 == "触发项" and isinstance(大类序号, int) and isinstance(小类序号, int):
        键盘 = 生成小类触发项键盘(大类序号, 小类序号, 自动发送)
        return 检查键盘行数(键盘, 大类序号, 小类序号)
    if 层级 == "详情":
        触发项序号 = 帮助状态.get("触发项序号")
        触发项 = None
        if (
            isinstance(大类序号, int)
            and isinstance(小类序号, int)
            and isinstance(触发项序号, int)
        ):
            小类 = 帮助大类[大类序号]["小类"][小类序号]
            if 0 <= 触发项序号 < len(小类["触发项"]):
                触发项 = 小类["触发项"][触发项序号]
        键盘 = 生成帮助详情键盘(触发项, 自动发送, 配置, 群号)
        return 检查键盘行数(键盘, 大类序号, 小类序号)
    return None


def 检查键盘行数(
    键盘: dict[str, Any], 大类序号: int, 小类序号: int | None
) -> dict[str, Any] | None:
    """QQ 官方限制：单条消息 keyboard 最多 5 行按钮，超限降级为不发按钮（只发 markdown 文本）"""
    行数 = len(键盘.get("rows", []))
    if 行数 > 5:
        位置 = (
            f"大类{大类序号 + 1}"
            if 小类序号 is None
            else f"大类{大类序号 + 1}小类{小类序号 + 1}"
        )
        logger.info(
            f"[帮助键盘] {位置} 按钮行数={行数} 超过 QQ 官方 5 行限制，降级为无按钮 markdown"
        )
        return None
    return 键盘


# ===== 跨层匹配与跳转 =====


def 匹配任意层级名称(文本: str) -> tuple[str, int, int | None, int | None] | None:
    """跨层级匹配名称，返回 (目标层级, 大类序号, 小类序号或None, 触发项序号或None) 或 None"""
    for 序号, 大类 in enumerate(帮助大类):
        if 大类["名称"] == 文本:
            return ("小类", 序号, None, None)
    for 大类序号, 大类 in enumerate(帮助大类):
        for 小类序号, 小类 in enumerate(大类["小类"]):
            if 小类["名称"] == 文本:
                return ("触发项", 大类序号, 小类序号, None)
    for 大类序号, 大类 in enumerate(帮助大类):
        for 小类序号, 小类 in enumerate(大类["小类"]):
            for 触发项序号, 触发项 in enumerate(小类["触发项"]):
                if 触发项["名称"] == 文本 or 触发项.get("按钮data") == 文本:
                    return ("详情", 大类序号, 小类序号, 触发项序号)
    return None


def 跳转到目标(会话键: str, 目标: tuple[str, int, int | None, int | None]) -> str:
    层级, 大类序号, 小类序号, 触发项序号 = 目标
    if 层级 == "小类":
        设置帮助状态(会话键, "小类", 大类序号)
        return 格式化小类列表(大类序号)
    if 层级 == "触发项" and isinstance(小类序号, int):
        设置帮助状态(会话键, "触发项", 大类序号, 小类序号)
        return 格式化小类触发项列表(大类序号, 小类序号)
    if 层级 == "详情" and isinstance(小类序号, int) and isinstance(触发项序号, int):
        设置帮助状态(会话键, "详情", 大类序号, 小类序号, 触发项序号)
        return 格式化帮助详情(大类序号, 小类序号, str(触发项序号 + 1))
    设置帮助状态(会话键, "大类")
    return 格式化帮助大类()


def 跳转到目标MD(会话键: str, 目标: tuple[str, int, int | None, int | None]) -> str:
    层级, 大类序号, 小类序号, 触发项序号 = 目标
    if 层级 == "小类":
        设置帮助状态(会话键, "小类", 大类序号)
        return 格式化小类列表MD(大类序号)
    if 层级 == "触发项" and isinstance(小类序号, int):
        设置帮助状态(会话键, "触发项", 大类序号, 小类序号)
        return 格式化小类触发项列表MD(大类序号, 小类序号)
    if 层级 == "详情" and isinstance(小类序号, int) and isinstance(触发项序号, int):
        设置帮助状态(会话键, "详情", 大类序号, 小类序号, 触发项序号)
        return 格式化帮助详情MD(大类序号, 小类序号, str(触发项序号 + 1))
    设置帮助状态(会话键, "大类")
    return 格式化帮助大类MD()


# ===== MD + 键盘主入口 =====


def 处理帮助指令MD带键盘(
    event: Any, 命令文本: str, 配置: Any
) -> tuple[str | None, dict[str, Any] | None]:
    文本 = str(命令文本 or "").strip()
    if not 文本:
        return None, None

    会话键 = 获取帮助会话键(event)
    # 帮助菜单的所有可操作按钮均使用 QQ 官方原生回调，不向聊天发送指令文本。
    按钮自动发送 = False
    键盘群号 = ""
    帮助匹配 = re.fullmatch(r"帮助\s*(\d{1,2})?", 文本, re.IGNORECASE)
    if 帮助匹配:
        if not 是群文件清理管理员(event, 配置):
            return None, None
        编号 = 帮助匹配.group(1)
        if 编号:
            md文本 = 进入大类小类列表MD(会话键, 编号)
        else:
            设置帮助状态(会话键, "大类")
            md文本 = 附加帮助网页地址(格式化帮助大类MD(), 配置)
        键盘 = 获取帮助键盘(会话键, 按钮自动发送, 配置, 键盘群号)
        return md文本, 键盘

    帮助状态 = 获取有效帮助状态(会话键)
    目标 = 匹配任意层级名称(文本)
    if not (
        (帮助状态 is not None and re.fullmatch(r"\d{1,2}", 文本))
        or 文本 in 返回上一步别名
        or 目标 is not None
    ):
        return None, None
    是管理员 = 是群文件清理管理员(event, 配置)
    if 帮助状态 is not None and (
        re.fullmatch(r"\d{1,2}", 文本) or 文本 in 返回上一步别名
    ):
        if not 是管理员:
            待选择帮助会话.pop(会话键, None)
            return None, None
        编号文本 = "0" if 文本 in 返回上一步别名 else 文本
        md文本 = 处理帮助数字选择MD(会话键, 帮助状态, 编号文本, 配置)
        键盘 = 获取帮助键盘(会话键, 按钮自动发送, 配置, 键盘群号)
        return md文本, 键盘
    if 帮助状态 is None and 文本 in 返回上一步别名:
        if not 是管理员:
            return None, None
        设置帮助状态(会话键, "大类")
        md文本 = 附加帮助网页地址(格式化帮助大类MD(), 配置)
        键盘 = 获取帮助键盘(会话键, 按钮自动发送, 配置, 键盘群号)
        return md文本, 键盘
    if 目标 is not None:
        if not 是管理员:
            if 帮助状态 is not None:
                待选择帮助会话.pop(会话键, None)
                return None, None
            return None, None
        md文本 = 跳转到目标MD(会话键, 目标)
        键盘 = 获取帮助键盘(会话键, 按钮自动发送, 配置, 键盘群号)
        return md文本, 键盘

    return None, None


# ===== 会话与群号工具 =====


def 获取帮助会话键(event: Any) -> str:
    群号 = 获取群号(event)
    用户QQ = 获取发送者QQ(event)
    return f"{群号 or 'private'}:{用户QQ or 'unknown'}"


def 获取群号(event: Any) -> str:
    for 方法名 in ("get_group_id",):
        方法 = getattr(event, 方法名, None)
        if callable(方法):
            try:
                值 = 方法()
            except Exception:
                continue
            if hasattr(值, "__await__"):
                continue
            if 值:
                return str(值)

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        值 = 读取字段(对象, "group_id")
        if hasattr(值, "group_id"):
            值 = 值.group_id
        if isinstance(值, dict):
            值 = 值.get("group_id") or 值.get("group_openid") or 值.get("id")
        if 值:
            return str(值)
    return ""


def 获取群openid同步(event: Any) -> str:
    return 获取群号(event)


def 获取用户openid同步(event: Any) -> str:
    方法 = getattr(event, "get_sender_id", None)
    if callable(方法):
        try:
            值 = 方法()
            if hasattr(值, "__await__"):
                值 = None
            if 值:
                return str(值)
        except Exception:
            pass

    消息对象 = getattr(event, "message_obj", None)
    for 对象 in (event, 消息对象):
        值 = 读取字段(对象, "sender")
        if 值:
            if hasattr(值, "user_id"):
                值 = 值.user_id
            elif isinstance(值, dict):
                值 = (
                    值.get("user_id")
                    or 值.get("user_openid")
                    or 值.get("member_openid")
                )
            if 值:
                return str(值)
        值 = 读取字段(对象, "user_openid") or 读取字段(对象, "openid")
        if 值:
            return str(值)
    return ""


def 构造QQ官方提及Markdown(event: Any, 文本: str) -> str:
    原文本 = str(文本 or "")
    if QQ官方提及Markdown开头规则.match(原文本):
        return 原文本
    成员OpenID = 获取用户openid同步(event)
    if not 获取群openid同步(event) or not QQ官方成员OpenID规则.fullmatch(成员OpenID):
        return 原文本
    return f"<@{成员OpenID}>\n\n{原文本}"


def 清空QQ官方书名作者(文本: Any) -> str:
    """内容违规时保留消息结构，只清空书名和作者值。"""
    原文本 = str(文本 or "")
    if not 原文本:
        return ""
    清空文本 = re.sub(r"(?im)^([ \t]*(?:[0-9]+、[ \t]*)?书名[ \t]*[:：])[ \t]*.*$", r"\1", 原文本)
    清空文本 = re.sub(r"(?im)^([ \t]*作者[ \t]*[:：])[ \t]*.*$", r"\1", 清空文本)
    return 清空文本 if 清空文本 != 原文本 else ""


async def 发送QQ官方提及Markdown(event: Any, 文本: str) -> bool:
    return await 发送Markdown键盘消息(event, 文本, None)


def _记录QQ官方Markdown发送失败(
    异常: Exception, 阶段: str = "http_send", *, 回复模式: str = "", 目标类型: str = "",
) -> None:
    """只输出固定原因与数字诊断，区分事件回复、消息回复和主动发送。"""
    字段 = 提取QQ消息错误字段(异常)
    logger.warning(
        "QQ官方Markdown发送失败：stage=%s, reason=%s, error_type=%s, http_status=%s, code=%s, err_code=%s, reply_mode=%s, target_type=%s, description=%s",
        阶段, QQ消息错误分类(异常), type(异常).__name__,
        *[字段[键] if 字段[键] is not None else "none" for 键 in ("http_status", "code", "err_code")],
        回复模式 or "unknown", 目标类型 or "unknown",
        获取QQ官方异常说明(异常, "user_messages" if 目标类型 == "user" else "group_messages"),
    )


def 统一QQ按钮样式(键盘: dict[str, Any]) -> dict[str, Any]:
    """使用 QQ 官方蓝色线框样式，保留调用方的完整键盘与动作。"""
    副本 = copy.deepcopy(键盘)
    行列表 = 副本.get("rows")
    if not isinstance(行列表, list):
        return 副本
    for 行 in 行列表:
        按钮列表 = 行.get("buttons") if isinstance(行, dict) else None
        if not isinstance(按钮列表, list):
            continue
        for 按钮 in 按钮列表:
            渲染资料 = 按钮.get("render_data") if isinstance(按钮, dict) else None
            if isinstance(渲染资料, dict):
                渲染资料["style"] = 1
    return 副本


async def 发送Markdown键盘消息(
    event: Any,
    md文本: str,
    键盘: dict[str, Any] | None,
    *,
    主动发送: bool = False,
    自动提及: bool = True,
    被动事件ID: str | None = None,
    记录展示文本: str | None = None,
    超限分段: Callable[[], Iterator[str]] | None = None,
) -> bool:
    原始正文 = md文本
    if 自动提及:
        md文本 = 构造QQ官方提及Markdown(event, md文本)
        if 记录展示文本 is not None:
            记录展示文本 = 构造QQ官方提及Markdown(event, 记录展示文本)
    bot = getattr(event, "bot", None)
    api = getattr(bot, "api", None) if bot else None
    _http = 获取QQ认证通道(bot)
    身份来源 = getattr(_http, "_token", None)
    发送AppID = str(getattr(身份来源, "app_id", "") or "")
    if not re.fullmatch(r"[0-9]{4,32}", 发送AppID):
        logger.warning("QQ官方Markdown发送失败：stage=init, reason=identity_missing")
        return False

    消息对象 = getattr(event, "message_obj", None)
    if not 事件客户端匹配(event, bot):
        return False
    原消息编号 = 读取字段(消息对象, "message_id")
    if 被动事件ID is None and 读取字段(消息对象, "mantou_help_callback") is True:
        # 由交互桥保存的外层网关事件编号；按钮 interaction.id 不是消息编号。
        被动事件ID = 读取字段(消息对象, "mantou_callback_event_id")
        if not isinstance(被动事件ID, str) or not 被动事件ID.strip():
            logger.warning("QQ官方Markdown发送失败：stage=init, reason=callback_event_id_missing")
            return False
    消息ID = ""
    if 被动事件ID is None:
        for 对象 in (event, 消息对象):
            值 = (
                读取字段(对象, "message_id")
                or 读取字段(对象, "id")
                or 读取字段(对象, "msg_id")
            )
            if 值:
                消息ID = str(值)
                break

    消息体: dict[str, Any] = {
        "content": "",
        "msg_type": 2,
        "markdown": {"content": md文本},
        "msg_seq": random.randint(1, 10000),
    }
    if 键盘 is not None:
        消息体["keyboard"] = {"content": 统一QQ按钮样式(键盘)}

    群openid = 获取群openid同步(event)
    用户openid = 获取用户openid同步(event)
    if 被动事件ID is not None and (
        主动发送
        or not (群openid or 用户openid)
        or not isinstance(被动事件ID, str)
        or not 被动事件ID
        or 被动事件ID != 被动事件ID.strip()
        or any(ord(字符) < 32 or ord(字符) == 127 for 字符 in 被动事件ID)
    ):
        logger.warning("QQ官方Markdown发送失败：stage=init, reason=invalid_event_reply")
        return False
    try:
        from 功能文件.管理功能.基础功能.消息管理.消息记录 import (
            主动消息是否允许,
            _实时消息数据库键,
            查询群主动消息权限,
            记录主动消息权限,
            主动消息无权限,
        )
    except Exception:
        主动消息是否允许 = lambda *args, **kwargs: None
        查询群主动消息权限 = None
        记录主动消息权限 = lambda *args, **kwargs: None
        主动消息无权限 = lambda *args, **kwargs: False
        _实时消息数据库键 = lambda: ""
    数据库键 = _实时消息数据库键()
    目标会话 = str(群openid or 用户openid or "").strip()
    目标类型 = "group" if 群openid else "user"
    # msg_id 回复用户消息，event_id 响应官方支持的事件；两者都缺失才是主动推送。
    实际主动发送 = bool(主动发送 or not (消息ID or 被动事件ID))
    if 实际主动发送 and 目标会话:
        查询权限 = None
        if 目标类型 == "group" and callable(查询群主动消息权限):
            try:
                查询权限 = await 查询群主动消息权限(目标会话, 发送AppID)
            except Exception as 查询异常:
                logger.debug("QQ官方主动消息权限查询失败：错误类型=%s", type(查询异常).__name__)
        if (
            (目标类型 == "group" and 查询权限 is False)
            or (目标类型 != "group" and 主动消息是否允许(目标会话, 目标类型, 发送AppID) is False)
        ):
            logger.info(
                "QQ官方Markdown发送诊断：stage=permissions, reason=permissions_denied, target_type=%s",
                目标类型,
            )
            return False
        if 目标类型 == "group" and 查询权限 is None:
            # 未知权限不等于明确禁止；完成预检查后由官方发送接口判定。
            logger.debug(
                "QQ官方Markdown发送诊断：stage=permissions, reason=permissions_unknown, target_type=group"
            )
    if not QQ官方成员OpenID规则.fullmatch(目标会话):
        logger.warning("QQ官方Markdown发送失败：stage=init, reason=invalid_target")
        return False
    if 被动事件ID is not None:
        消息体["event_id"] = 被动事件ID
    elif 消息ID and not 主动发送:
        消息体["msg_id"] = 消息ID

    if 群openid:
        route = Route("POST", "/v2/groups/{group_openid}/messages", group_openid=目标会话)
    else:
        route = Route("POST", "/v2/users/{openid}/messages", openid=目标会话)

    def 身份有效() -> bool:
        return (
            事件客户端匹配(event, bot) and getattr(bot, "api", None) is api
            and getattr(event, "message_obj", None) is 消息对象
            and 读取字段(消息对象, "message_id") == 原消息编号 and _实时消息数据库键() == 数据库键
            and 获取QQ认证通道(bot) is _http and _http._token is 身份来源
            and str(身份来源.app_id) == 发送AppID and 获取群openid同步(event) == 群openid
            and 获取用户openid同步(event) == 用户openid
        )

    async def 提交消息(内容: dict[str, Any]) -> dict[str, Any]:
        return await 提交QQ消息(_http, route, 内容, 发送AppID, 校验身份=身份有效)

    回复模式 = "event" if 被动事件ID is not None else "proactive" if 实际主动发送 else "message"
    记录文本 = md文本 if 记录展示文本 is None else 记录展示文本
    try:
        if 实际主动发送:
            logger.debug(
                "QQ官方Markdown发送诊断：stage=http_send, reason=request_started, target_type=%s",
                目标类型,
            )
        发送结果 = await 提交消息(消息体)
        if not 身份有效():
            return True
        if 实际主动发送 and 目标会话:
            记录主动消息权限(目标会话, 目标类型, True, 发送AppID)
        响应消息ID = _提取发送响应消息ID(发送结果)
        _记录MD键盘发送(
            群openid,
            用户openid,
            记录文本,
            appid=发送AppID,
            消息ID=响应消息ID,
            自身REFIDX=_提取发送响应REFIDX(发送结果),
            键盘=键盘,
        )
        return True
    except Exception as e:
        if 实际主动发送 and 目标会话 and 身份有效() and 主动消息无权限(e):
            记录主动消息权限(目标会话, 目标类型, False, 发送AppID)
        分类 = QQ消息错误分类(e)
        if not 身份有效():
            return False
        if 分类 == "message_too_long":
            logger.info(
                "QQ官方Markdown长度超限：code=40054007, type=%s, chars=%s, utf8_bytes=%s, reply_mode=%s, target_type=%s",
                "search" if 超限分段 else "other", len(md文本), len(md文本.encode("utf-8", errors="replace")),
                回复模式, 目标类型,
            )
            # 仅接受业务层给出的完整书目边界。原消息明确拒绝后，最多顺序发送两段。
            if 超限分段 and not 实际主动发送 and 记录展示文本 is None:
                提及前缀 = md文本.removesuffix(原始正文)
                for 序号, 段 in enumerate(超限分段(), 1):
                    段正文 = 提及前缀 + 段
                    分段消息体 = dict(消息体)
                    分段消息体["markdown"] = {"content": 段正文}
                    分段消息体["msg_seq"] = (消息体["msg_seq"] + 序号 - 1) % 10000 + 1
                    if 序号 == 1:
                        分段消息体.pop("keyboard", None)
                    try:
                        分段结果 = await 提交消息(分段消息体)
                        if not 身份有效():
                            return 序号 == 2
                    except Exception as 分段异常:
                        _记录QQ官方Markdown发送失败(
                            分段异常, f"length_part_{序号}", 回复模式=回复模式, 目标类型=目标类型,
                        )
                        return False
                    _记录MD键盘发送(
                        群openid, 用户openid, 段正文, appid=发送AppID,
                        消息ID=_提取发送响应消息ID(分段结果),
                        自身REFIDX=_提取发送响应REFIDX(分段结果),
                        键盘=键盘 if 序号 == 2 else None,
                    )
                    if 序号 == 2:
                        logger.debug("QQ官方Markdown分段发送完成：type=search, parts=2")
                        return True
            _记录QQ官方Markdown发送失败(e, 回复模式=回复模式, 目标类型=目标类型)
            return False
        if 分类 == "content_violation":
            降级文本 = 清空QQ官方书名作者(md文本)
            if 降级文本:
                记录文本 = 降级文本 if 记录展示文本 is None else (清空QQ官方书名作者(记录展示文本) or 记录展示文本)
                降级消息体 = dict(消息体)
                降级消息体["markdown"] = {"content": 降级文本}
                降级消息体["msg_seq"] = random.randint(1, 10000)
                消息体 = 降级消息体
                try:
                    降级结果 = await 提交消息(降级消息体)
                    if not 身份有效():
                        return True
                    if 实际主动发送 and 目标会话:
                        记录主动消息权限(目标会话, 目标类型, True, 发送AppID)
                    _记录MD键盘发送(
                        群openid,
                        用户openid,
                        记录文本,
                        appid=发送AppID,
                        消息ID=_提取发送响应消息ID(降级结果),
                        自身REFIDX=_提取发送响应REFIDX(降级结果),
                        键盘=键盘,
                    )
                    logger.info("[帮助MD键盘] 内容违规，已清空书名和作者后重发")
                    return True
                except Exception as 降级异常:
                    e = 降级异常
                    logger.debug(
                        "[帮助MD键盘] 书名作者清空后发送失败：错误类型=%s",
                        type(e).__name__,
                    )
        被动消息已过期 = 被动回复已过期(e)
        # 只有官方明确指出被动 msg_id 失效时才改用主动发送。
        # 网络超时/连接异常不能确认首个 POST 是否已成功，盲目重发会造成两条消息。
        if 被动事件ID is not None or not 消息ID or 主动发送 or not 被动消息已过期:
            _记录QQ官方Markdown发送失败(e, 回复模式=回复模式, 目标类型=目标类型)
            return False

        # 下载等耗时任务完成时，原消息可能已经超过被动回复窗口。
        # QQ 官方 API 支持不带 msg_id 的主动发送，避免完成按钮丢失。
        主动消息体 = dict(消息体)
        主动消息体.pop("msg_id", None)
        if 目标会话:
            查询权限 = None
            if 目标类型 == "group" and callable(查询群主动消息权限):
                try:
                    查询权限 = await 查询群主动消息权限(目标会话, 发送AppID)
                except Exception as 查询异常:
                    logger.debug("QQ官方主动消息权限查询失败：错误类型=%s", type(查询异常).__name__)
            if (
                (目标类型 == "group" and 查询权限 is False)
                or (目标类型 != "group" and 主动消息是否允许(目标会话, 目标类型, 发送AppID) is False)
            ):
                logger.info(
                    "QQ官方Markdown发送诊断：stage=permissions_retry, reason=permissions_denied, target_type=%s",
                    目标类型,
                )
                return False
            if 目标类型 == "group" and 查询权限 is None:
                logger.debug(
                    "QQ官方Markdown发送诊断：stage=permissions_retry, reason=permissions_unknown, target_type=group"
                )
        try:
            主动发送结果 = await 提交消息(主动消息体)
            if not 身份有效():
                return True
            if 目标会话:
                记录主动消息权限(目标会话, 目标类型, True, 发送AppID)
            _记录MD键盘发送(
                群openid,
                用户openid,
                记录文本,
                appid=发送AppID,
                消息ID=_提取发送响应消息ID(主动发送结果),
                自身REFIDX=_提取发送响应REFIDX(主动发送结果),
                键盘=键盘,
            )
            return True
        except Exception as 主动异常:
            if 目标会话 and 身份有效() and 主动消息无权限(主动异常):
                记录主动消息权限(目标会话, 目标类型, False, 发送AppID)
            _记录QQ官方Markdown发送失败(主动异常, "http_send_retry", 回复模式="proactive", 目标类型=目标类型)
            return False


def _记录MD键盘发送(
    群openid: str,
    用户openid: str,
    md文本: str,
    appid: str,
    消息ID: str = "",
    自身REFIDX: str = "",
    键盘: dict[str, Any] | None = None,
) -> None:
    """机器人主动发送（MD 键盘/下载完成按钮）成功后写入消息记录，网页可查看。"""
    try:
        from 功能文件.管理功能.基础功能.消息管理.消息记录 import (
            记录发送消息,
            提取消息键盘按钮,
        )

        appid = str(appid or "").strip()
        if not re.fullmatch(r"[0-9]{4,32}", appid):
            return
        会话标识 = str(群openid or "").strip() or str(用户openid or "").strip()
        if not 会话标识:
            return
        类型 = "group" if str(群openid or "").strip() else "user"
        展示文本 = str(md文本 or "").strip()
        if not 展示文本:
            return
        记录发送消息(
            会话标识,
            类型,
            展示文本,
            appid,
            消息ID=str(消息ID or "").strip(),
            自身REFIDX=str(自身REFIDX or "").strip(),
            键盘按钮=提取消息键盘按钮({"keyboard": {"content": 键盘}}) if 键盘 else None,
            发送者昵称="机器人",
            来源="bot_active",
        )
    except Exception as 异常:
        logger.debug("帮助MD键盘消息记录失败：错误类型=%s", type(异常).__name__)


def _提取发送响应消息ID(发送结果: Any) -> str:
    """从 QQ 官方发送消息响应中提取消息 ID（兼容 dict 与对象两种形态）。"""
    try:
        if isinstance(发送结果, dict):
            return str(发送结果.get("id") or "")
        标识 = getattr(发送结果, "id", None)
        return str(标识 or "") if 标识 is not None else ""
    except Exception:
        return ""


def _提取发送响应REFIDX(发送结果: Any) -> str:
    """读取 QQ 官方发送响应中的 ext_info.ref_idx。"""
    try:
        扩展 = 读取字段(发送结果, "ext_info")
        return str(读取字段(扩展, "ref_idx") or 读取字段(扩展, "refidx") or "").strip()
    except Exception:
        return ""
