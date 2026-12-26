"""QQ 官方 API 的固定中文说明，按 2026-12-25 的 API v2 文档核对。

精确业务码按调用阶段解释，HTTP 状态单独处理。诊断不回显响应原文，
也不决定重试、授权、送达或群成员状态。
"""
from __future__ import annotations

import ast
import json
import re
from typing import Any


# https://bot.q.qq.com/wiki/develop/api-v2/dev-prepare/api-call-guide.html
_公共错误说明 = {
    # 公共错误码
    "10001": "账号异常",
    "10003": "子频道异常",
    "10004": "频道异常",
    "11281": "管理员身份检查遇到系统异常",
    "11282": "缺少管理员授权，请核对添加机器人时授予的权限",
    "11251": "无法识别应用，请检查 AppID 和认证配置",
    "11252": "检查应用权限时发生系统错误",
    "11253": "应用无接口访问权限",
    "11254": "该应用的接口权限已被封禁",
    "11261": "缺少 AppID",
    "11262": "该接口不支持机器人固定令牌",
    "11263": "频道权限校验遇到系统异常",
    "11264": "频道授权不足，请核对机器人权限和频道 ID",
    "11265": "机器人已被封禁",
    "11241": "缺少认证令牌",
    "11242": "校验认证令牌时发生系统错误",
    "11243": "认证令牌校验未通过，请核对凭证",
    "11273": "当前接口不支持用户 Bearer 凭证",
    "11274": "用户未授予所需的 OAuth 权限",
    "11275": "缺少 AppID",
    "11301": "HTTP 请求头无效",
    "11302": "HTTP 请求头无效",
    "11303": "获取昵称失败",
    "11304": "获取头像失败",
    "11305": "获取频道 ID 失败",
    "11306": "获取频道信息失败",
    "12001": "标识转换失败",
    "12002": "请求体格式有误",
    "12003": "响应内容有误",
    "20028": "子频道消息触发限频",
    "50006": "消息为空",
    "50035": "表单数据（form-data）内容异常",
    "50037": "Markdown 可单独发送，或与键盘组件一起发送",
    "50038": "频道或子频道不匹配",
    "50039": "获取消息失败",
    "50040": "消息模板类型错误",
    "50041": "Markdown 参数包含空值",
    "50042": "Markdown 参数列表已达长度上限",
    "50043": "guild_id 转换失败",
    "50045": "机器人不能回复自己发出的消息",
    "50046": "原消息未提及机器人",
    "50047": "原消息不是机器人发送或提及机器人的消息",
    "50048": "消息 ID 不能为空",
    "50049": "仅允许修改含有键盘组件的消息",
    "50050": "修改消息时键盘组件不能为空",
    "50051": "只能修改机器人自己发送的消息",
    "50053": "修改消息错误",
    "50054": "Markdown 模板参数错误",
    "50055": "Markdown 内容无效",
    "50056": "不允许发送原生 Markdown 内容",
    "50057": "Markdown 原生语法与模板只能使用一种",
    "301000": "参数错误",
    "301001": "查询频道信息错误",
    "301002": "查询子频道权限错误",
    "301003": "修改子频道权限错误",
    "301004": "私密子频道关联的人数到达上限",
    "301005": "调用下游服务失败",
    "301006": "非群成员没有查询权限",
    "301007": "参数超过数量限制",
    "302000": "参数错误",
    "302001": "查询频道信息错误",
    "302002": "查询日程列表失败",
    "302003": "查询日程失败",
    "302004": "修改日程失败",
    "302005": "删除日程失败",
    "302006": "创建日程失败",
    "302007": "获取创建者信息失败",
    "302008": "子频道 ID 不能为空",
    "302009": "频道系统错误，请联系客服",
    "302010": "暂无修改日程权限",
    "302011": "日程活动已被删除",
    "302012": "已达到每天 10 个日程的创建上限",
    "302013": "创建日程被安全策略拦截",
    "302014": "日程持续时间超过 7 天，请重新选择",
    "302015": "开始时间不能早于当前时间",
    "302016": "结束时间不能早于开始时间",
    "302017": "日程对象为空",
    "302018": "参数类型转换失败",
    "302019": "调用下游失败，请联系客服",
    "302020": "日程内容或账号不符合平台规定",
    "302021": "频道内当日新增活动达上限",
    "302022": "不能绑定非当前频道的子频道",
    "302023": "开始时跳转不可绑定日程子频道",
    "302024": "绑定的子频道不存在",
    "304003": "链接未报备",
    "304004": "没有发送 ARK 消息的权限",
    "304005": "embed 长度超限",
    "304006": "后台配置错误",
    "304007": "查询频道异常",
    "304008": "查询机器人异常",
    "304009": "查询子频道异常",
    "304010": "图片转存错误",
    "304011": "模板不存在",
    "304012": "取模板错误",
    "304014": "没有模板权限",
    "304016": "发消息错误",
    "304017": "图片上传错误",
    "304018": "机器人尚未连接网关",
    "304019": "@全体成员 次数超限",
    "304020": "文件大小超限",
    "304021": "下载文件错误",
    "304022": "推送消息时间限制",
    "304023": "推送请求已受理，正在等待人工审核",
    "304024": "回复请求已受理，正在等待人工审核",
    "304025": "消息被安全策略拦截",
    "304026": "回复的消息 id 错误",
    "304027": "回复的消息过期",
    "304028": "非 At 当前用户的消息不允许回复",
    "304029": "调语料服务错误",
    "304030": "语料不匹配",
    "304031": "私信已关闭",
    "304032": "私信不存在",
    "304033": "拉私信错误",
    "304034": "不是私信成员",
    "304035": "推送消息超过子频道数量限制",
    "304036": "没有使用 Markdown 模板的权限",
    "304037": "没有发消息按钮组件的权限",
    "304038": "消息按钮组件不存在",
    "304039": "消息按钮组件解析错误",
    "304040": "消息按钮组件消息内容错误",
    "304044": "取消息设置错误",
    "304045": "子频道主动消息数限频",
    "304046": "不允许在此子频道发主动消息",
    "304047": "主动消息推送超过限制的子频道数",
    "304048": "不允许在此频道发主动消息",
    "304049": "私信主动消息数限频",
    "304050": "私信主动消息总量限频",
    "304051": "消息设置引导请求构造错误",
    "304052": "发消息设置引导超频",
    "306001": "撤回参数无效",
    "306002": "消息 ID 不正确",
    "306003": "读取待撤回消息失败",
    "306004": "没有撤回该消息的权限",
    "306005": "消息撤回失败",
    "306006": "查询子频道失败",
    "501001": "参数校验失败",
    "501002": "创建子频道公告失败",
    "501003": "删除子频道公告失败",
    "501004": "获取频道信息失败",
    "501005": "消息 ID 有误",
    "501006": "创建频道全局公告失败",
    "501007": "删除频道全局公告失败",
    "501008": "消息 ID 不存在",
    "501009": "消息 ID 解析失败",
    "501010": "此条消息非子频道内消息",
    "501011": "创建精华消息失败",
    "501012": "删除精华消息失败",
    "501013": "精华消息超过最大数量",
    "501014": "公告操作被安全策略拦截",
    "501015": "此消息不允许设置",
    "501016": "频道公告子频道推荐超过最大数量",
    "501017": "需要频道主或管理员权限",
    "501018": "推荐子频道 ID 无效",
    "501019": "公告类型错误",
    "501020": "创建推荐子频道类型频道公告失败",
    "502001": "频道 id 无效",
    "502002": "频道 id 为空",
    "502003": "用户 id 无效",
    "502004": "用户 id 为空",
    "502005": "timestamp 不合法",
    "502006": "timestamp 无效",
    "502007": "参数转换错误",
    "502008": "调用下游服务失败",
    "502009": "禁言操作被安全策略拦截",
    "502010": "请求头错误",
    "503001": "频道 id 无效",
    "503002": "频道 id 为空",
    "503003": "获取子频道信息失败",
    "503004": "超出发布帖子的频次限制",
    "503005": "帖子标题为空",
    "503006": "帖子内容为空",
    "503007": "帖子ID为空",
    "503008": "获取X-Uin失败",
    "503009": "帖子ID无效或不合法",
    "503010": "通过Uin获取TinyID失败",
    "503011": "帖子ID里面的时间戳无效或不合法",
    "503012": "帖子不存在或已删除",
    "503013": "服务器内部错误",
    "503014": "帖子JSON内容解析失败",
    "503015": "帖子内容转换失败",
    "503016": "链接数量超过限制",
    "503017": "字数超过限制",
    "503018": "图片数量超过限制",
    "503019": "视频数量超过限制",
    "503020": "标题长度超过限制",
    "504001": "请求参数无效",
    "504002": "获取 HTTP 头失败",
    "504003": "无法获取机器人账号",
    "504004": "获取消息频率设置信息错误",
    "610001": "获取频道 ID 失败",
    "610002": "获取 HTTP 头失败",
    "610003": "获取机器人号码失败",
    "610004": "获取机器人角色失败",
    "610005": "获取机器人角色内部错误",
    "610006": "拉取机器人权限列表失败",
    "610007": "机器人不在频道内",
    "610008": "无效参数",
    "610009": "获取 API 接口详情失败",
    "610010": "接口已授权",
    "610011": "获取机器人信息失败",
    "610012": "频率限制检查失败",
    "610013": "已触发频率限制",
    "610014": "api 授权链接发送失败",
    "620001": "表情表态无效参数",
    "620002": "已经达到表情反应的类型数量上限",
    "620003": "已经设置过该表情表态",
    "620004": "没有设置过该表情表态",
    "620005": "没有权限设置表情表态",
    "620006": "操作限频",
    "620007": "表情表态操作失败",
    "630001": "互动回调数据更新无效参数",
    "630002": "互动回调数据更新获取AppID失败",
    "630003": "互动回调数据AppID不匹配",
    "630004": "互动回调数据更新内部存储错误",
    "630005": "互动回调数据更新内部存储读取错误",
    "630006": "互动回调数据更新读取请求AppID失败",
    "630007": "互动回调数据太大",
    "1100100": "消息触发安全策略限频",
    "1100101": "消息内容敏感，请修改后再发送",
    "1100102": "暂未获得该功能的体验资格",
    "1100103": "消息被安全策略拦截",
    "1100104": "目标群无效或不存在",
    "1100300": "系统内部错误",
    "1100301": "调用方不是群成员",
    "1100302": "获取指定频道名称失败",
    "1100303": "主页频道非管理员不允许发消息",
    "1100304": "@次数鉴权失败",
    "1100305": "TinyId 转换 Uin 失败",
    "1100306": "非私有频道成员",
    "1100307": "非白名单应用子频道",
    "1100308": "触发频道内限频",
    "1100499": "其他错误",
    "3300006": "编辑消息被安全策略拦截",
    # 最新业务错误码。官方响应可只包含 err_code。
    "40011000": "请求参数错误",
    "40011001": "请求方法不合法",
    "40011002": "不支持该调用方式",
    "40011003": "请求过于频繁",
    "40011004": "请求异常",
    "40011005": "Authorization 请求头格式有误",
    "40011006": "请求已被取消",
    "40011007": "请求无法解析，请核对字段和格式",
    "40011008": "激励广告功能尚未开放",
    "40011020": "请求中的 AppID 有误",
    "40011021": "请求参数无效",
    "40011022": "使用了不支持的请求参数",
    "40011023": "请求链路超时，建议将超时时间设为大于 5 秒",
    "40011024": "请求数据过大，读取超时",
    "40011025": "读取请求数据失败",
    "40011026": "鉴权失败，机器人不是该群成员",
    "40011027": "访问凭证无效或已过期",
    "40011028": "请求的资源不存在，用户或群可能已注销",
    "40011029": "固定令牌已停用，请改用 AccessToken 鉴权",
    "40011030": "机器人不是群管理员",
    "40011031": "机器人状态异常",
    "40011032": "请求参数无效",
    "40011033": "用户处于未成年人模式，暂不支持此操作",
    "40011034": "请求链路校验未通过",
    "40011035": "Authorization 请求头中的认证类型应为 QQBot",
    "40011036": "请求的查询参数无效",
    "40011037": "服务商凭证校验失败，请核对 Partner Token 和 X-Partner-Client-ID",
    "40011038": "无权操作此机器人，请检查所属开发者账号",
    "40011039": "该操作需要平台超级管理员权限",
    "40011040": "请求参数有误，请核对后再操作",
    "40012001": "身份认证未通过",
    "40012002": "认证令牌有误",
    "40012004": "沙箱环境不允许访问此资源",
    "40012005": "缺少管理员权限",
    "40012006": "用户尚未授权机器人执行该操作",
    "40012007": "互动应用认证未通过",
    "40012008": "机器人已下线或被封禁",
    "40012009": "频道未授予机器人对应的接口权限",
    "40012010": "应用无接口访问权限",
    "40012011": "互动应用的接口权限已被封禁",
    "40022001": "找不到该频道",
    "40023001": "接口调用频率超过限制",
    "40023002": "请求来源 IP 未加入白名单",
    "40023003": "当前网络不允许调用该接口",
    "40031001": "请求繁忙，请稍后再试",
    "40031002": "用户已经观看过该广告",
    "40032001": "广告请求参数错误",
    "40034001": "富媒体文件下载失败",
    "40034002": "不支持该富媒体文件格式",
    "40034003": "上传富媒体文件超时",
    "40034004": "富媒体信息转存失败",
    "40034005": "用于回复的消息 ID 已过期",
    "40034006": "消息内容不符合平台规定",
    "40034007": "Markdown 参数数量超过限制",
    "40034008": "Markdown 参数中存在空值",
    "40034009": "Markdown 参数不能包含换行符",
    "40034010": "模板参数中不能使用 Markdown 语法",
    "40034011": "Markdown 内容无效",
    "40034012": "不允许发送原生 Markdown",
    "40034013": "原生 Markdown 和模板不能同时使用",
    "40034014": "消息被判定为重复，请核对消息序号",
    "40034015": "流式消息 ID 无效",
    "40034016": "同一条流式消息的类型不一致",
    "40034017": "流式 Markdown 分片须以换行符结尾",
    "40034018": "流式消息已结束，无法继续发送",
    "40034019": "流式引导已结束，无法继续发送",
    "40034020": "该流式消息已超过允许的发送时长",
    "40034021": "已有其他流式消息正在发送",
    "40034022": "已开始新的流式消息",
    "40034023": "富媒体转存失败，无法发送消息",
    "40034024": "消息 ID 无效或无权使用",
    "40034025": "事件 ID 无效",
    "40034026": "事件 ID 已过期",
    "40034027": "该事件不支持回复消息",
    "40034028": "请求参数不能包含链接",
    "40034029": "内联键盘的行数或列数超过限制",
    "40034030": "消息的 content 字段不能为空",
    "40034031": "原消息被限制回复",
    "40034032": "文件信息 file_info 无效",
    "40034033": "消息类型 msg_type 无效",
    "40034034": "用户今日的广告次数已用完",
    "40034035": "请用户在机器人资料卡中开启「允许主动发消息」",
    "40034036": "原消息已过期，不能再回复",
    "40034100": "主动消息发送过于频繁",
    "40034101": "机器人不是该群成员，无法发送消息",
    "40034102": "用户已关闭主动消息推送",
    "40034103": "消息中不允许发送链接",
    "40034105": "请群主或管理员在群机器人资料卡中开启「机器人主动在群聊内发言」",
    "40034106": "请求参数错误",
    "40034107": "请求参数错误",
    "40034108": "请求参数错误",
    "40034109": "请求参数错误",
    "40034110": "请求参数错误",
    "40034111": "每天 00:00 至 05:59:59 不能推送主动消息",
    "40034112": "找不到该频道",
    "40034113": "消息中提及成员的次数超过限制",
    "40034114": "没有在该子频道发送消息的权限",
    "40034115": "频道已禁言",
    "40034116": "消息内容过长",
    "40034117": "消息发送失败",
    "40034119": "消息参数错误，无法发送",
    "40034120": "消息已提交安全审核，尚未确认送达",
    "40034122": "当前时段的召回消息次数已达上限",
    "40034123": "不支持发送召回消息",
    "40034124": "Markdown 消息参数有误",
    "40034125": "找不到指定的键盘 ID",
    "40034126": "没有使用 ARK 模板的权限",
    "40034127": "没有使用 Markdown 模板的权限",
    "40034128": "被动回复已超过时限或次数上限",
    "40034130": "子频道主动消息发送过于频繁",
    "40034131": "私信主动消息发送过于频繁",
    "40034132": "该子频道不允许发送主动消息",
    "40034133": "消息发送频率超过限制",
    "40034134": "该频道不允许发送主动消息",
    "40034135": "消息内容不能为空",
    "40034136": "消息重复，发送被拒绝",
    "40034137": "私信会话不存在",
    "40034138": "无权引用这条消息",
    "40034139": "推送消息数量已达频道上限",
    "40034140": "订阅消息发送次数已达上限",
    "40034141": "图片转存失败",
    "40034142": "@全体成员次数已达上限",
    "40034143": "@全体成员需要管理员权限",
    "40034144": "开发者尚未授权机器人使用 @全体成员",
    "40034145": "对该用户的主动消息已达每日 1000 条上限",
    "40034146": "对该群的主动消息已达每日 1000 条上限",
    "40054002": "机器人已被禁言",
    "40054003": "机器人不在该群中",
    "40054004": "当前无好友关系",
    "40054005": "消息已被去重，请核对消息序号",
    "40054006": "好友关系校验失败",
    "40054007": "消息长度超过限制",
    "40054008": "群聊已禁言",
    "40054009": "没有 @全体成员的权限",
    "40054010": "消息中不允许发送链接",
    "40054011": "ARK 消息的 JSON 格式有误",
    "40054012": "消息发送失败",
    "40054013": "用户拒收消息",
    "40054014": "流式消息分片过长，请拆分",
    "40054015": "流式消息分片数超过限制",
    "40054016": "机器人已下线",
    "40054017": "消息内容已被拦截",
    "40054018": "消息过长或内容异常",
    "40061001": "请求参数无效",
    "40061002": "消息 ID 无效",
    "40062003": "没有执行此操作的权限",
    "40064004": "消息已超过撤回时限",
    "40064005": "操作过于频繁",
    "40064007": "机器人端已关闭撤回权限",
    "40064008": "群主未授权机器人撤回他人的消息",
    "40064009": "消息已被其他成员撤回",
    "40064010": "本机器人已撤回该消息，不能重复撤回",
    "40064011": "消息已由他人撤回",
    "40071001": "群 OpenID 无效",
    "40071002": "用户 OpenID 无效",
    "40073001": "主动消息发送频率超过限制",
    "40073003": "消息已发送，但设置群待办失败，请勿重复发送",
    "40073004": "没有发送主动消息的权限",
    "40083001": "转存图片时下载原图失败",
    "40083002": "转存图片时上传原图失败",
    "40093003": "群文件已达上限",
    "40093004": "上传内容不符合平台规定",
    "40093005": "仅群主或管理员可上传文件",
    "40093006": "请求参数错误",
    "40093007": "富媒体文件下载失败",
    "40093008": "音频格式转换失败",
    "40093009": "音频文件为空",
    "40093010": "文件上传地址有误",
    "40093011": "上传文件过大",
    "40093013": "上传音频的时长超过限制",
    "40093014": "音频转换超时，请先压缩音频",
    "40103001": "查询的成员不在该群中",
    "40103002": "群成员 ID（member_id）无效",
    "40103003": "群聊当前不可用",
    "40103004": "不能对机器人、群主或管理员执行禁言或解禁",
    "40103005": "加群申请已处理",
    "40103006": "无权执行该操作",
    "40103007": "审批令牌无效或已过期",
    "40103008": "群人数已达上限，无法通过申请",
    "40103009": "请求参数无效",
    "40103010": "黑名单操作参数无效",
    "40103011": "机器人端已关闭此项操作权限",
    "40103012": "群主已关闭此项操作权限",
    "40104001": "成员不在该群中",
    "40104002": "不能移除机器人或操作者本人",
    "40104003": "指定的审批策略不存在",
    "40104004": "群成员标识 member_openid 无效",
    "40111001": "已发送的流式消息前缀不能修改",
    "40111002": "同一条流式消息的分片序号必须递增",
    "40111003": "必填参数不能为空",
    "40113001": "找不到指定的流式消息 ID",
    "40113002": "分片序号 index 必须递增",
    "40113003": "已提交的消息内容不能修改",
    "40113004": "消息分片发送过于频繁",
    "40121001": "该数据已删除",
    "40121002": "帖子正在审核，请稍后查看",
    "40121003": "无权访问该内容",
    "40121004": "帖子不存在",
    "40121005": "帖子 ID 无效",
    "40131001": "请求参数错误",
    "40131002": "请求参数错误",
    "40131003": "找不到指定的身份组",
    "40133001": "无权操作该身份组的成员",
    "40134001": "该操作已被安全策略拦截",
    "40134002": "目标用户不在该频道中",
    "40134003": "身份组人数已达上限",
    "40134004": "管理员身份组人数已达上限",
    "40134005": "子频道管理员人数已达上限",
    "40151001": "请求参数无效",
    "40151002": "接收方 ID 无效",
    "40153001": "操作者不在来源频道中",
    "40153002": "账号已失去频道资格，无法创建私信",
    "40153003": "没有创建私信的权限",
    "40154001": "接收方不在来源频道中",
    "40154002": "接收方已关闭私信",
    "40154003": "用户拒收，无法创建私信",
    "40154004": "该频道不允许创建私信",
    "40154005": "未通过安全检查",
    "40154006": "创建私信次数超过限制",
    "40154007": "当前账号不是私信会话成员",
    "40154008": "发起人和接收方不在同一频道",
    "40161001": "请求参数无效",
    "40161002": "user_ids 最多可传 50 个",
    "40161003": "请求参数校验未通过",
    "40163001": "非群成员没有查询权限",
    "40163002": "获取机器人身份失败，无法完成鉴权",
    "40164001": "私密子频道的关联人数已达上限",
    "40181001": "用户标识 user_openid 已失效",
    "40184001": "当前无好友关系",
    "50011001": "系统处理超时",
    "50011003": "系统异常",
    "50011004": "沙箱环境检查失败",
    "50012001": "管理权限检查异常",
    "50012002": "互动应用鉴权异常",
    "50015001": "系统繁忙，请稍后再试",
    "50015002": "系统繁忙，请稍后再试",
    "50015003": "系统繁忙，请稍后再试",
    "50015004": "系统繁忙，请稍后再试",
    "50015005": "系统繁忙，请稍后再试",
    "50015006": "系统繁忙，请稍后再试",
    "50015007": "系统繁忙，请稍后再试",
    "50015008": "系统繁忙，请稍后再试",
    "50015009": "系统繁忙，请稍后再试",
    "50015010": "系统繁忙，请稍后再试",
    "50015011": "系统繁忙，请稍后再试",
    "50015012": "系统繁忙，请稍后再试",
    "50015013": "系统繁忙，请稍后再试",
    "50015014": "系统繁忙，请稍后再试",
    "50015015": "系统繁忙，请稍后再试",
    "50015016": "系统繁忙，请稍后再试",
    "50015017": "系统繁忙，请稍后再试",
    "50015018": "系统繁忙，请稍后再试",
    "50015019": "系统繁忙，请稍后再试",
    "50015020": "系统繁忙，请稍后再试",
    "50015021": "系统繁忙，请稍后再试",
    "50015022": "系统繁忙，请稍后再试",
    "50015023": "系统繁忙，请稍后再试",
    "50015024": "系统繁忙，请稍后再试",
    "50015025": "系统繁忙，请稍后再试",
    "50015026": "系统繁忙，请稍后再试",
    "50035001": "消息发送异常，请稍后再试",
    "50035002": "频道信息查询失败，请稍后再试",
    "50035003": "消息发送异常，请稍后再试",
    "50035004": "图片处理异常，请稍后再试",
    "50035005": "消息发送异常，请稍后再试",
    "50035006": "消息发送异常，请稍后再试",
    "50055001": "消息发送异常，请稍后再试",
    "50055002": "消息发送异常，请稍后再试",
    "50055003": "消息发送异常，请稍后再试",
    "50055006": "ARK 消息发送异常，请稍后再试",
    "50055007": "流式消息分片发送失败",
    "50065001": "消息撤回失败，请稍后核对",
    "50095001": "文件上传失败",
    "50105001": "查询失败",
    "50105002": "处理失败，请稍后再试",
    "50135001": "系统繁忙，请稍后再试",
    "50155001": "系统繁忙，请稍后再试",
    "50155002": "系统繁忙，请稍后再试",
    "50165001": "系统繁忙，请稍后再试",
    "50165002": "系统繁忙，请稍后再试",
    "50165003": "系统繁忙，请稍后再试",
    "50165004": "系统繁忙，请稍后再试",
}

# 公共表给出的区间只能说明类别。未单列的号码仍要显示原码，不能用区间推断具体原因。
_公共错误类别 = (
    (301000, 301099, "子频道权限"),
    (501000, 501999, "公告"),
    (502000, 502099, "禁言"),
    (504000, 504999, "消息频率"),
    (610000, 619999, "频道权限"),
    (620001, 629999, "表情表态"),
    (630001, 639999, "互动回调数据更新"),
    (1000000, 2999999, "发送消息"),
    (3000000, 3999999, "编辑消息"),
)


def _公共项(*号码: str) -> dict[str, str]:
    """接口表和公共表同义时，复用已核实的说明。"""
    return {码: _公共错误说明[码] for 码 in 号码}


_发送共有项 = {
    **_公共项(
        "40034004", "40034005", "40034006", "40034008", "40034009", "40034010",
        "40034011", "40034024", "40034025", "40034026", "40034027", "40034029",
        "40034100", "40034124", "40034127", "40034128", "40054005", "40054007", "40054016",
    ),
    "22006": "消息内容与所选类型不匹配",
    "304004": "没有使用该 ARK 模板的权限",
    "304061": "消息内容无效",
    "304064": "尚未获得订阅消息授权",
    "304080": "文件信息无效",
    "304103": "原消息已过期，不能再回复",
    "40034106": "该消息不支持所选指令类型",
    "40034108": "指令参数过长",
    "40034109": "无法解析指令参数",
}
_群消息项 = {
    **_发送共有项,
    **_公共项(
        "304036", "40034101", "40034105", "40054002", "40054003",
        "40054010", "50055001", "50055006",
    ),
    "305007": "键盘样式参数错误",
    "340069": "消息类型无效",
}
_单聊消息项 = {
    **_发送共有项,
    **_公共项("40034122", "40034123", "40054004", "40054006", "40054013", "40054018", "50055002"),
    "50059": "输入类型错误",
    "304062": "订阅按钮数量已达上限",
    "340067": "无法获取机器人信息",
    "40034105": "没有发送主动消息的权限",
}
_上传准备项 = {
    "10000": "不支持此操作",
    "850018": "群聊或机器人已被禁言",
    "850019": "不支持该文件格式",
    "850026": "无法下载原始文件",
    "850027": "发送文件数据超时",
    "850031": "上传文件过大",
    "40093001": "文件上传失败",
}
_文件上传项 = {**_上传准备项, "40093002": "今日发送文件的总容量已达上限"}
_素材项 = {
    "40035001": "图片扩展名和内容类型须一致，支持 PNG、JPEG、GIF 和 WebP",
    "40035002": "图片大小超过限制，默认上限为 10 MB",
    "40035003": "上传任务不存在、已超过 4 小时或不属于当前机器人",
    "40035006": "素材处理或链接生成失败",
    "40035007": "已达到 100 张图片上限，请清理不再使用的图片",
    "40035008": "图片不存在或已删除",
    "40035009": "图片已过期或删除，原引用链接不可用",
    "40035010": "引用链接无效或不属于当前机器人",
}

# 与下方文档清单逐项对应。未单列错误表的接口沿用公共码。
_分阶段错误说明 = {
    "interaction": {
        "630001": "互动回应参数无效",
        "630002": "获取机器人身份失败",
        "630003": "机器人身份与互动不匹配",
        "630004": "保存互动回应失败",
        "630005": "读取互动数据失败",
        "630006": "读取请求头中的机器人身份失败",
        "630007": "互动回应数据过大",
        "630008": "互动预处理失败",
    },
    "share_link": {
        "10001": "请求参数异常",
        "10002": "请求头异常",
        "10003": "查询机器人信息异常",
        "10044": "无法从请求头读取账号标识",
        "11004": "生成分享卡片失败",
    },
    "group_messages": _群消息项,
    "user_messages": _单聊消息项,
    "group_recall": _公共项("40061001", "40062003", "40064004", "40064009", "40064010", "50065001"),
    "user_recall": {**_公共项("40061001", "40061002", "40064004"), "306009": "用户 OpenID 无效"},
    "group_files": _文件上传项,
    "user_files": _文件上传项,
    "group_upload_prepare": _上传准备项,
    "user_upload_prepare": _上传准备项,
    "group_upload_part_finish": _文件上传项,
    "user_upload_part_finish": _文件上传项,
    "group_info": _公共项("40011028"),
    "user_info": _公共项("40184001"),
    "group_announces": _公共项("40011028"),
    "group_bot_state": _公共项("40011028"),
    "group_members": _公共项("11253"),
    "group_member": _公共项("11253", "40011028"),
    "group_remove": {
        "40103011": "请在 QQ 机器人 Web 管理端开启「移除群成员」权限（40103011）",
        "40103012": "请群主为机器人开启本群「移除群成员」权限（40103012）",
    },
    "group_blacklist_get": _公共项("11253"),
    "group_blacklist_set": _公共项("11253"),
    "material_prepare": _素材项,
    "material_complete": _素材项,
    "access_token": {
        "100001": "获取访问凭证过于频繁",
        "100007": "机器人应用身份无效或机器人状态异常",
        "100016": "机器人应用身份或密钥不正确",
        "10004": "机器人不存在",
    },
    # 未区分发送目标的旧调用使用通用提示，避免把群主动发言开关提示给私聊。
    "message": {**_群消息项, **_单聊消息项},
    "profile": _公共项("11253", "40184001"),
}

# 旧版权限码仍可能随新业务码返回。提供核对途径，不推断本群角色或授权。
_群查询权限提示 = {
    "group_announces": "群公告查询",
    "group_bot_state": "机器人群内状态查询",
    "group_members": "群成员列表查询",
    "group_member": "群成员信息查询",
}

QQ官方错误码覆盖 = ({'stage': 'self_info',
  'endpoint': 'GET /users/@me',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/users_me.get.html',
  'code_count': 0,
  'table': 'none'},
 {'stage': 'interaction',
  'endpoint': 'PUT /interactions/{interaction_id}',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/interactions_interaction_id.put.html',
  'code_count': 8,
  'table': 'endpoint'},
 {'stage': 'share_link',
  'endpoint': 'POST /v2/generate_url_link',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_generate_url_link.post.html',
  'code_count': 5,
  'table': 'endpoint'},
 {'stage': 'group_messages',
  'endpoint': 'POST /v2/groups/{group_openid}/messages',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_messages.post.html',
  'code_count': 38,
  'table': 'endpoint'},
 {'stage': 'user_messages',
  'endpoint': 'POST /v2/users/{user_openid}/messages',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_users_user_openid_messages.post.html',
  'code_count': 39,
  'table': 'endpoint'},
 {'stage': 'group_recall',
  'endpoint': 'DELETE /v2/groups/{group_openid}/messages/{message_id}',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_messages_message_id.delete.html',
  'code_count': 6,
  'table': 'endpoint'},
 {'stage': 'user_recall',
  'endpoint': 'DELETE /v2/users/{user_openid}/messages/{message_id}',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_users_user_openid_messages_message_id.delete.html',
  'code_count': 4,
  'table': 'endpoint'},
 {'stage': 'group_files',
  'endpoint': 'POST /v2/groups/{group_openid}/files',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_files.post.html',
  'code_count': 8,
  'table': 'endpoint'},
 {'stage': 'user_files',
  'endpoint': 'POST /v2/users/{user_openid}/files',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_users_user_openid_files.post.html',
  'code_count': 8,
  'table': 'endpoint'},
 {'stage': 'group_upload_prepare',
  'endpoint': 'POST /v2/groups/{group_id}/upload_prepare',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_id_upload_prepare.post.html',
  'code_count': 7,
  'table': 'endpoint'},
 {'stage': 'user_upload_prepare',
  'endpoint': 'POST /v2/users/{user_id}/upload_prepare',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_users_user_id_upload_prepare.post.html',
  'code_count': 7,
  'table': 'endpoint'},
 {'stage': 'group_upload_part_finish',
  'endpoint': 'POST /v2/groups/{group_id}/upload_part_finish',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_id_upload_part_finish.post.html',
  'code_count': 8,
  'table': 'endpoint'},
 {'stage': 'user_upload_part_finish',
  'endpoint': 'POST /v2/users/{user_id}/upload_part_finish',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_users_user_id_upload_part_finish.post.html',
  'code_count': 8,
  'table': 'endpoint'},
 {'stage': 'group_info',
  'endpoint': 'GET /v2/groups/{group_openid}/info',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_info.get.html',
  'code_count': 1,
  'table': 'endpoint'},
 {'stage': 'user_info',
  'endpoint': 'GET /v2/users/{user_openid}/info',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_users_user_openid_info.get.html',
  'code_count': 1,
  'table': 'endpoint'},
 {'stage': 'group_announces',
  'endpoint': 'GET /v2/groups/{group_openid}/announces',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_announces.get.html',
  'code_count': 1,
  'table': 'endpoint'},
 {'stage': 'group_bot_state',
  'endpoint': 'GET /v2/groups/{group_openid}/bot_state',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_bot_state.get.html',
  'code_count': 1,
  'table': 'endpoint'},
 {'stage': 'group_approval_list',
  'endpoint': 'GET /v2/groups/join_approval_strategy',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_join_approval_strategy.get.html',
  'code_count': 0,
  'table': 'none'},
 {'stage': 'group_approval_create',
  'endpoint': 'POST /v2/groups/join_approval_strategy',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_join_approval_strategy.post.html',
  'code_count': 0,
  'table': 'none'},
 {'stage': 'group_approval_update',
  'endpoint': 'PATCH /v2/groups/join_approval_strategy/{strategy_id}',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_join_approval_strategy_strategy_id.patch.html',
  'code_count': 0,
  'table': 'none'},
 {'stage': 'group_approval_whitelist',
  'endpoint': 'POST /v2/groups/join_approval_strategy/{strategy_id}/whitelist_users',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_join_approval_strategy_strategy_id_whitelist_users.post.html',
  'code_count': 0,
  'table': 'none'},
 {'stage': 'group_members',
  'endpoint': 'GET /v2/groups/{group_openid}/members',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_members.get.html',
  'code_count': 1,
  'table': 'endpoint'},
 {'stage': 'group_member',
  'endpoint': 'GET /v2/groups/{group_openid}/members/{member_openid}',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_members_member_openid.get.html',
  'code_count': 2,
  'table': 'endpoint'},
 {'stage': 'group_remove',
  'endpoint': 'POST /v2/groups/{group_openid}/batch_remove_members',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_batch_remove_members.post.html',
  'code_count': 2,
  'table': 'endpoint'},
 {'stage': 'group_blacklist_get',
  'endpoint': 'GET /v2/groups/{group_openid}/member_blacklist',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_member_blacklist.get.html',
  'code_count': 1,
  'table': 'endpoint'},
 {'stage': 'group_blacklist_set',
  'endpoint': 'POST /v2/groups/{group_openid}/member_blacklist',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_member_blacklist.post.html',
  'code_count': 1,
  'table': 'endpoint'},
 {'stage': 'group_mute_get',
  'endpoint': 'GET /v2/groups/{group_openid}/restrict_chat_setting',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_restrict_chat_setting.get.html',
  'code_count': 0,
  'table': 'none'},
 {'stage': 'group_mute',
  'endpoint': 'POST /v2/groups/{group_openid}/restrict_chat_setting',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/autogen/api/v2_groups_group_openid_restrict_chat_setting.post.html',
  'code_count': 0,
  'table': 'none'},
 {'stage': 'material_prepare',
  'endpoint': 'POST /v2/media-images/prepare',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/server-inter/message/material-management.html',
  'code_count': 8,
  'table': 'shared'},
 {'stage': 'material_complete',
  'endpoint': 'POST /v2/media-images/complete',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/server-inter/message/material-management.html',
  'code_count': 8,
  'table': 'shared'},
 {'stage': 'access_token',
  'endpoint': 'POST /app/getAppAccessToken',
  'source': 'https://bot.q.qq.com/wiki/develop/api-v2/dev-prepare/access-token.html',
  'code_count': 4,
  'table': 'endpoint'})

_阶段别名 = {
    "recall": "group_recall", "send": "message", "messages": "message",
    "prepare": "material_prepare", "complete": "material_complete",
    "group_blacklist": "group_blacklist_get", "group_restrict": "group_mute",
    "upload_prepare": "group_upload_prepare", "upload_part_finish": "group_upload_part_finish",
    "files": "group_files", "members": "group_members", "member": "group_member",
    "remove": "group_remove", "bot_state": "group_bot_state",
}
_字段别名 = {
    "http_status": ("status", "status_code", "http_status"),
    "code": ("code", "ret_code", "error_code"),
    "err_code": ("err_code", "business_code"),
}
_HTTP说明 = {401: "认证失败", 403: "访问被拒绝", 404: "接口不存在",
           405: "请求方法不支持", 408: "请求超时", 429: "请求频率受限",
           500: "服务处理失败", 502: "网关处理失败", 503: "服务暂不可用", 504: "网关超时"}
_响应上限 = 16 * 1024


def 获取QQ官方错误码(value: Any) -> str | None:
    """仅接受不超过十位的整数或十进制整数字符串，拒绝布尔与浮点。"""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return None
    if isinstance(value, int):
        return str(value) if -9999999999 <= value <= 9999999999 else None
    text = value.strip()
    return str(int(text)) if re.fullmatch(r"-?[0-9]{1,10}", text) else None


def 获取QQ已受理消息说明(字段: dict[str, Any]) -> str | None:
    """审核中或仅附加操作失败并非明确拒绝。只据数字回执防止重复提交。"""
    for 键 in ("err_code", "code"):
        码 = 获取QQ官方错误码(字段.get(键))
        if 码 in {"304023", "304024", "40034120", "40073003"}:
            return _公共错误说明[码]
    return None


def QQ官方重试策略(字段: dict[str, Any]) -> str:
    """2026-12-18 调用指南。仅明确的 err_code 可触发恢复，不从提示文字或 HTTP 5xx 猜测。"""
    if 获取QQ官方错误码(字段.get("http_status")) == "429":
        return ""
    if 获取QQ官方错误码(字段.get("code")) == "100016":
        return ""
    码 = 获取QQ官方错误码(字段.get("err_code"))
    if 码 == "40011027":
        return "refresh"
    if 码 and 50000000 <= int(码) <= 59999999:
        return "backoff"
    return ""


def _精确错误说明(号码: str, 阶段: str) -> str | None:
    if 号码 in ("11253", "40012010") and 阶段 in _群查询权限提示:
        return f"应用无接口访问权限，请核对{_群查询权限提示[阶段]}白名单（{号码}）"
    return _分阶段错误说明.get(阶段, {}).get(号码) or _公共错误说明.get(号码)


def 选择QQ官方说明码(字段: dict[str, Any], stage: str = "") -> str | None:
    """优先选明确的 err_code，未列明时允许 code 补充精确说明。"""
    阶段 = _阶段别名.get(stage, stage) if isinstance(stage, str) else ""
    for 键 in ("err_code", "code"):
        号码 = 获取QQ官方错误码(字段.get(键))
        if 号码 not in (None, "0") and _精确错误说明(号码, 阶段):
            return 号码
    return None


def 获取QQ官方错误说明(code: Any, stage: str = "") -> str:
    """只解释明确的数字码。区间提示保留原码，不能作为具体错误的判定依据。"""
    number = 获取QQ官方错误码(code)
    if number is None:
        return "QQ官方接口请求失败"
    if number == "0":
        return "请求成功"
    stage = _阶段别名.get(stage, stage) if isinstance(stage, str) else ""
    message = _精确错误说明(number, stage)
    if message:
        return message
    value = int(number)
    for start, end, category in _公共错误类别:
        if start <= value <= end:
            return f"QQ官方接口返回{category}相关错误（错误码：{number}）"
    return "QQ官方接口返回未知错误（错误码：" + number + "）"


def 获取QQ官方HTTP说明(status: Any) -> str:
    """HTTP 状态不进入业务码映射；不据 401/403 推断具体授权开关。"""
    number = 获取QQ官方错误码(status)
    if number is None or not 100 <= int(number) <= 599:
        return "QQ官方接口请求失败"
    value = int(number)
    message = "请求成功" if 200 <= value < 300 else _HTTP说明.get(value, "请求未成功")
    return "QQ官方接口" + message + "（HTTP " + number + "）"


def _安全属性(value: Any, name: str) -> Any:
    try:
        return getattr(value, name, None)
    except Exception:
        return None


def _完整响应(value: Any) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    if isinstance(value, bytes):
        if len(value) > _响应上限:
            return None
        try:
            value = value.decode("utf-8")
        except UnicodeError:
            return None
    if not isinstance(value, str) or len(value) > _响应上限:
        return None
    try:
        if len(value.encode("utf-8")) > _响应上限:
            return None
    except UnicodeError:
        return None
    value = value.strip()
    if not (value.startswith("{") and value.endswith("}")):
        return None
    try:
        result = json.loads(value)
    except (ValueError, RecursionError):
        try:
            result = ast.literal_eval(value)
        except (ValueError, SyntaxError, MemoryError, RecursionError):
            return None
    return result if isinstance(result, dict) else None


def 提取QQ官方错误字段(value: Any) -> dict[str, str | None]:
    """保留 SDK 明确属性及有界完整响应的数字字段，不扫描异常字符串。"""
    result: dict[str, str | None] = {name: None for name in _字段别名}
    for name, aliases in _字段别名.items():
        for alias in aliases:
            number = 获取QQ官方错误码(_安全属性(value, alias))
            if number is not None:
                result[name] = number
                break
    args = _安全属性(value, "args")
    candidates = [value, _安全属性(value, "msgs")]
    if isinstance(args, (list, tuple)):
        candidates.extend(args[:16])
    for candidate in candidates:
        data = _完整响应(candidate)
        if data is None:
            continue
        for name, aliases in _字段别名.items():
            if result[name] is not None:
                continue
            for alias in aliases:
                number = 获取QQ官方错误码(data.get(alias))
                if number is not None:
                    result[name] = number
                    break
    status = result["http_status"]
    if status is not None and not 100 <= int(status) <= 599:
        result["http_status"] = None
    return result


def 获取QQ官方异常说明(value: Any, stage: str = "") -> str:
    fields = 提取QQ官方错误字段(value)
    number = 选择QQ官方说明码(fields, stage)
    if number is not None:
        return 获取QQ官方错误说明(number, stage)
    if all(fields[name] not in (None, "0") for name in ("code", "err_code")):
        return ("QQ官方接口返回未知错误（code=" + fields["code"]
                + "，err_code=" + fields["err_code"] + "）")
    for name in ("err_code", "code"):
        if fields[name] not in (None, "0"):
            return 获取QQ官方错误说明(fields[name], stage)
    if fields["http_status"] is not None and not 200 <= int(fields["http_status"]) < 300:
        return 获取QQ官方HTTP说明(fields["http_status"])
    return "QQ官方接口请求失败"
