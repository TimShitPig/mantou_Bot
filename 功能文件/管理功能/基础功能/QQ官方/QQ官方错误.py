"""QQ 官方 API 的固定错误说明；业务码与 HTTP 状态独立解析，不自动重试。

按 2026-11-30 实际使用端点核对官方 API v2 文档。端点专属码先于公共码；
未列独立错误表的接口只使用公共表。只读取有界完整数字字段，不回显远端文本。
"""
from __future__ import annotations

import ast
import json
import re
from typing import Any


# 公共业务码来源：https://bot.q.qq.com/wiki/develop/api-v2/dev-prepare/api-call-guide.html
_公共错误说明 = {
 '40011027': '访问凭证无效或过期',
 '40011028': '请求的资源不存在',
 '40011036': '查询参数 user_id 无效',
 '40034145': '单用户主动消息已达每日上限',
 '40034146': '单群主动消息已达每日上限',
 '10001': '账号异常',
 '10003': '子频道异常',
 '10004': '频道异常',
 '11281': '检查是否是管理员失败，系统错误，一般重试一次会好，最多只能重试一次',
 '11282': '检查是否是管理员未通过，该接口需要管理员权限，但是用户在添加机器人的时候并未授予该权限，属于逻辑错误，可以提示用户进行授权',
 '11251': '参数中的 appid 错误，开发者填的 token 错误，appid 无法识别',
 '11252': '检查应用权限失败，系统错误，一般重试一次会好，最多只能重试一次',
 '11253': '检查应用权限不通过，该机器人应用未获得调用该接口的权限，需要向平台申请',
 '11254': '应用接口被封禁，该机器人虽然获得了该接口权限，但是被封禁了',
 '11261': '参数中缺少 appid，同 11251',
 '11262': '当前接口不支持使用机器人 Bot Token 调用',
 '11263': '检查频道权限失败，系统错误，一般重试一次会好，最多只能重试一次',
 '11264': '检查小站权限未通过，管理员添加机器人的时候未授予该接口权限，属于逻辑错误，可提示用户进行授权，如果已经给予授权，请检查传递的 guild id 是否正确',
 '11265': '机器人已经被封禁',
 '11241': '参数中缺少 token',
 '11242': '校验 token 失败，系统错误，一般重试一次会好，最多只能重试一次',
 '11243': '校验 token 未通过，用户填充的 token 错误，需要开发者进行检查',
 '11273': '检查用户权限失败，当前接口不支持使用 Bearer Token 调用',
 '11274': '检查用户权限未通过，用户 OAuth 授权时未给与该接口权限，可提示用户重新进行授权',
 '11275': '无 appid，同 11251',
 '11301': '无效',
 '11302': '无效',
 '11303': '获取昵称失败',
 '11304': '获取头像失败',
 '11305': '获取频道 ID 失败',
 '11306': '获取频道信息失败',
 '12001': '替换 id 失败',
 '12002': '请求体错误',
 '12003': '回包错误',
 '20028': '子频道消息触发限频',
 '50006': '消息为空',
 '50035': '内容异常',
 '50037': '带有 markdown 消息只支持 markdown 或者 keyboard 组合',
 '50038': '非同频道同子频道',
 '50039': '获取消息失败',
 '50040': '消息模版类型错误',
 '50041': 'markdown 有空值',
 '50042': 'markdown 列表长达最大值',
 '50043': 'guild_id 转换失败',
 '50045': '不能回复机器人自己产生的消息',
 '50046': '非 at 机器人消息',
 '50047': '非机器人产生的消息 或者 at 机器人消息',
 '50048': 'message id 不能为空',
 '50049': '只能修改含有 keyboard 元素的消息',
 '50050': '修改消息时，keyboard 元素不能为空',
 '50051': '只能修改机器人自己发送的消息',
 '50053': '修改消息错误',
 '50054': 'markdown 模版参数错误',
 '50055': '无效的 markdown content',
 '50056': '不允许发送 markdown content',
 '50057': 'markdown 参数只支持原生语法或者模版二选一',
 '301000': '参数错误',
 '301001': '查询频道信息错误',
 '301002': '查询子频道权限错误',
 '301003': '修改子频道权限错误',
 '301004': '私密子频道关联的人数到达上限',
 '301005': '调用 Rpc 服务失败',
 '301006': '非群成员没有查询权限',
 '301007': '参数超过数量限制',
 '302000': '参数错误',
 '302001': '查询频道信息错误',
 '302002': '查询日程列表失败',
 '302003': '查询日程失败',
 '302004': '修改日程失败',
 '302005': '删除日程失败',
 '302006': '创建日程失败',
 '302007': '获取创建者信息失败',
 '302008': '子频道 ID 不能为空',
 '302009': '频道系统错误，请联系客服',
 '302010': '暂无修改日程权限',
 '302011': '日程活动已被删除',
 '302012': '每天只能创建 10 个日程，明天再来吧！',
 '302013': '创建日程触发安全打击',
 '302014': '日程持续时间超过 7 天，请重新选择',
 '302015': '开始时间不能早于当前时间',
 '302016': '结束时间不能早于开始时间',
 '302017': 'Schedule 对象为空',
 '302018': '参数类型转换失败',
 '302019': '调用下游失败，请联系客服',
 '302020': '日程内容违规、账号违规',
 '302021': '频道内当日新增活动达上限',
 '302022': '不能绑定非当前频道的子频道',
 '302023': '开始时跳转不可绑定日程子频道',
 '302024': '绑定的子频道不存在',
 '304003': 'url 未报备',
 '304004': '没有发 ark 消息权限',
 '304005': 'embed 长度超限',
 '304006': '后台配置错误',
 '304007': '查询频道异常',
 '304008': '查询机器人异常',
 '304009': '查询子频道异常',
 '304010': '图片转存错误',
 '304011': '模板不存在',
 '304012': '取模板错误',
 '304014': '没有模板权限',
 '304016': '发消息错误',
 '304017': '图片上传错误',
 '304018': '机器人没连上 gateway',
 '304019': '@全体成员 次数超限',
 '304020': '文件大小超限',
 '304021': '下载文件错误',
 '304022': '推送消息时间限制',
 '304023': '推送消息异步调用成功，等待人工审核',
 '304024': '回复消息异步调用成功，等待人工审核',
 '304025': '消息被打击',
 '304026': '回复的消息 id 错误',
 '304027': '回复的消息过期',
 '304028': '非 At 当前用户的消息不允许回复',
 '304029': '调语料服务错误',
 '304030': '语料不匹配',
 '304031': '私信已关闭',
 '304032': '私信不存在',
 '304033': '拉私信错误',
 '304034': '不是私信成员',
 '304035': '推送消息超过子频道数量限制',
 '304036': '没有 markdown 模板的权限',
 '304037': '没有发消息按钮组件的权限',
 '304038': '消息按钮组件不存在',
 '304039': '消息按钮组件解析错误',
 '304040': '消息按钮组件消息内容错误',
 '304044': '取消息设置错误',
 '304045': '子频道主动消息数限频',
 '304046': '不允许在此子频道发主动消息',
 '304047': '主动消息推送超过限制的子频道数',
 '304048': '不允许在此频道发主动消息',
 '304049': '私信主动消息数限频',
 '304050': '私信主动消息总量限频',
 '304051': '消息设置引导请求构造错误',
 '304052': '发消息设置引导超频',
 '306001': 'param invalid 撤回消息参数错误',
 '306002': 'msgid error 消息 id 错误',
 '306003': 'fail to get message 获取消息错误',
 '306004': 'no permission to delete message 没有撤回此消息的权限',
 '306005': 'retract message error 消息撤回失败',
 '306006': 'fail to get channel 获取子频道失败',
 '501001': '参数校验失败',
 '501002': '创建子频道公告失败',
 '501003': '删除子频道公告失败',
 '501004': '获取频道信息失败',
 '501005': 'MessageID 错误',
 '501006': '创建频道全局公告失败',
 '501007': '删除频道全局公告失败',
 '501008': 'MessageID 不存在',
 '501009': 'MessageID 解析失败',
 '501010': '此条消息非子频道内消息',
 '501011': '创建精华消息失败',
 '501012': '删除精华消息失败',
 '501013': '精华消息超过最大数量',
 '501014': '安全打击',
 '501015': '此消息不允许设置',
 '501016': '频道公告子频道推荐超过最大数量',
 '501017': '非频道主或管理员',
 '501018': '推荐子频道 ID 无效',
 '501019': '公告类型错误',
 '501020': '创建推荐子频道类型频道公告失败',
 '502001': '频道 id 无效',
 '502002': '频道 id 为空',
 '502003': '用户 id 无效',
 '502004': '用户 id 为空',
 '502005': 'timestamp 不合法',
 '502006': 'timestamp 无效',
 '502007': '参数转换错误',
 '502008': 'rpc 调用失败',
 '502009': '安全打击',
 '502010': '请求头错误',
 '503001': '频道 id 无效',
 '503002': '频道 id 为空',
 '503003': '获取子频道信息失败',
 '503004': '超出发布帖子的频次限制',
 '503005': '帖子标题为空',
 '503006': '帖子内容为空',
 '503007': '帖子ID为空',
 '503008': '获取X-Uin失败',
 '503009': '帖子ID无效或不合法',
 '503010': '通过Uin获取TinyID失败',
 '503011': '帖子ID里面的时间戳无效或不合法',
 '503012': '帖子不存在或已删除',
 '503013': '服务器内部错误',
 '503014': '帖子JSON内容解析失败',
 '503015': '帖子内容转换失败',
 '503016': '链接数量超过限制',
 '503017': '字数超过限制',
 '503018': '图片数量超过限制',
 '503019': '视频数量超过限制',
 '503020': '标题长度超过限制',
 '504001': '请求参数无效错误',
 '504002': '获取 HTTP 头失败',
 '504003': '获取 BOT UIN 错误',
 '504004': '获取消息频率设置信息错误',
 '610001': '获取频道 ID 失败',
 '610002': '获取 HTTP 头失败',
 '610003': '获取机器人号码失败',
 '610004': '获取机器人角色失败',
 '610005': '获取机器人角色内部错误',
 '610006': '拉取机器人权限列表失败',
 '610007': '机器人不在频道内',
 '610008': '无效参数',
 '610009': '获取 API 接口详情失败',
 '610010': '接口已授权',
 '610011': '获取机器人信息失败',
 '610012': '限频失败',
 '610013': '已限频',
 '610014': 'api 授权链接发送失败',
 '620001': '表情表态无效参数',
 '620002': '已经达到表情反应的类型数量上限',
 '620003': '已经设置过该表情表态',
 '620004': '没有设置过该表情表态',
 '620005': '没有权限设置表情表态',
 '620006': '操作限频',
 '620007': '表情表态操作失败，请重试',
 '630001': '互动回调数据更新无效参数',
 '630002': '互动回调数据更新获取AppID失败',
 '630003': '互动回调数据AppID不匹配',
 '630004': '互动回调数据更新内部存储错误',
 '630005': '互动回调数据更新内部存储读取错误',
 '630006': '互动回调数据更新读取请求AppID失败',
 '630007': '互动回调数据太大',
 '1100100': '安全打击：消息被限频',
 '1100101': '安全打击：内容涉及敏感，请返回修改',
 '1100102': '安全打击：抱歉，暂未获得新功能体验资格',
 '1100103': '安全打击',
 '1100104': '安全打击：该群已失效或当前群已不存在',
 '1100300': '系统内部错误',
 '1100301': '调用方不是群成员',
 '1100302': '获取指定频道名称失败',
 '1100303': '主页频道非管理员不允许发消息',
 '1100304': '@次数鉴权失败',
 '1100305': 'TinyId 转换 Uin 失败',
 '1100306': '非私有频道成员',
 '1100307': '非白名单应用子频道',
 '1100308': '触发频道内限频',
 '1100499': '其他错误',
 '3300006': '安全打击'}

_分阶段错误说明 = {'self_info': {},
 'interaction': {'630001': '互动回应参数无效',
                 '630002': '获取机器人身份失败',
                 '630003': '机器人身份与互动不匹配',
                 '630004': '保存互动回应失败',
                 '630005': '读取互动数据失败',
                 '630006': '读取请求头中的机器人身份失败',
                 '630007': '互动回应数据过大',
                 '630008': '互动预处理失败'},
 'share_link': {'10001': '请求参数异常',
                '10002': '请求头异常',
                '10003': '查询机器人信息异常',
                '10044': '从协议头获取uin失败',
                '11004': '生成分享ARK失败'},
 'group_messages': {'22006': '消息类型与内容不匹配',
                    '304004': '无权限使用该ARK模板',
                    '304036': '无Markdown模板权限',
                    '304061': '消息内容无效',
                    '304064': '订阅消息未授权',
                    '304080': '文件信息无效',
                    '304103': '消息ID已过期，不能回复',
                    '305007': '键盘样式参数错误',
                    '340069': '消息类型无效',
                    '40034004': '富媒体信息转存失败',
                    '40034005': '回复消息msg_id已过期',
                    '40034006': '消息内容违规',
                    '40034008': 'markdown参数有空值',
                    '40034009': 'markdown参数有换行符',
                    '40034010': '模版参数中不能含有markdown语法',
                    '40034011': '无效的markdown内容',
                    '40034024': '请求参数msg_id无效或越权',
                    '40034025': '请求参数event_id无效',
                    '40034026': '请求参数event_id已过期',
                    '40034027': '该事件不支持回复消息',
                    '40034029': '内联键盘行/列超限',
                    '40034100': '主动消息发送超过频控限制',
                    '40034101': '机器人非群成员',
                    '40034105': '主动消息发送失败，无权限',
                    '40034106': '消息不支持该指令类型',
                    '40034108': '指令参数长度超限',
                    '40034109': '指令参数解析失败',
                    '40034124': 'markdown消息参数错误',
                    '40034127': '无markdown模板权限',
                    '40034128': '被动回复时间或次数超限',
                    '40054002': '机器人被禁言',
                    '40054003': '机器人不是群成员',
                    '40054005': '消息被去重',
                    '40054007': '消息长度超限',
                    '40054010': '不允许发送URL',
                    '40054016': '机器人已下线',
                    '50055001': '消息发送异常，请稍后重试',
                    '50055006': 'ARK消息发送异常，请稍后重试'},
 'user_messages': {'22006': '消息类型与内容不匹配',
                   '50059': '输入类型错误',
                   '304004': '无权限使用该ARK模板',
                   '304061': '消息内容无效',
                   '304062': '订阅按钮数量达到上限',
                   '304064': '订阅消息未授权',
                   '304080': '文件信息无效',
                   '304103': '消息ID已过期，不能回复',
                   '340067': '获取机器人信息失败',
                   '40034004': '富媒体信息转存失败',
                   '40034005': '回复消息msg_id已过期',
                   '40034006': '消息内容违规',
                   '40034008': 'markdown参数有空值',
                   '40034009': 'markdown参数有换行符',
                   '40034010': '模版参数中不能含有markdown语法',
                   '40034011': '无效的markdown内容',
                   '40034024': '请求参数msg_id无效或越权',
                   '40034025': '请求参数event_id无效',
                   '40034026': '请求参数event_id已过期',
                   '40034027': '该事件不支持回复消息',
                   '40034029': '内联键盘行/列超限',
                   '40034100': '主动消息发送超过频控限制',
                   '40034105': '主动消息发送失败，无权限',
                   '40034106': '消息不支持该指令类型',
                   '40034108': '指令参数长度超限',
                   '40034109': '指令参数解析失败',
                   '40034122': '召回消息已达区间上限',
                   '40034123': '不支持召回消息',
                   '40034124': 'markdown消息参数错误',
                   '40034127': '无markdown模板权限',
                   '40034128': '被动回复时间或次数超限',
                   '40054004': '无好友关系',
                   '40054005': '消息被去重',
                   '40054006': '验证好友关系失败',
                   '40054007': '消息长度超限',
                   '40054013': '用户拒收消息',
                   '40054016': '机器人已下线',
                   '40054018': '消息过长或异常',
                   '50055002': '消息发送异常，请稍后重试'},
 'group_recall': {'40061001': '请求参数无效',
                  '40062003': '无操作权限',
                  '40064004': '已超出消息撤回时限',
                  '40064009': '操作失败，消息已被其他成员撤回',
                  '40064010': '操作失败，消息已被本机器人撤回，无法重复操作',
                  '50065001': '消息撤回失败，请稍后重试'},
 'user_recall': {'306009': '用户openid无效',
                 '40061001': '请求参数无效',
                 '40061002': '请求参数msgid无效',
                 '40064004': '已超出消息撤回时限'},
 'group_files': {'850018': '群被禁言或者机器人被禁言',
                 '850019': '不支持的文件格式',
                 '850026': '下载原始文件失败',
                 '850031': '上传文件超过大小限制',
                 '850027': '发送数据超时',
                 '10000': '不支持的操作',
                 '40093001': '文件上传失败，请重试',
                 '40093002': '超过今天发送文件容量上限'},
 'user_files': {'850018': '群被禁言或者机器人被禁言',
                '850019': '不支持的文件格式',
                '850026': '下载原始文件失败',
                '850031': '上传文件超过大小限制',
                '850027': '发送数据超时',
                '10000': '不支持的操作',
                '40093001': '文件上传失败，请重试',
                '40093002': '超过今天发送文件容量上限'},
 'group_upload_prepare': {'850018': '群被禁言或者机器人被禁言',
                          '850019': '不支持的文件格式',
                          '850026': '下载原始文件失败',
                          '850031': '上传文件超过大小限制',
                          '850027': '发送数据超时',
                          '10000': '不支持的操作',
                          '40093001': '文件上传失败，请重试'},
 'user_upload_prepare': {'850018': '群被禁言或者机器人被禁言',
                         '850019': '不支持的文件格式',
                         '850026': '下载原始文件失败',
                         '850031': '上传文件超过大小限制',
                         '850027': '发送数据超时',
                         '10000': '不支持的操作',
                         '40093001': '文件上传失败，请重试'},
 'group_upload_part_finish': {'850018': '群被禁言或者机器人被禁言',
                              '850019': '不支持的文件格式',
                              '850026': '下载原始文件失败',
                              '850031': '上传文件超过大小限制',
                              '850027': '发送数据超时',
                              '10000': '不支持的操作',
                              '40093001': '文件上传失败，请重试',
                              '40093002': '超过今天发送文件容量上限'},
 'user_upload_part_finish': {'850018': '群被禁言或者机器人被禁言',
                             '850019': '不支持的文件格式',
                             '850026': '下载原始文件失败',
                             '850031': '上传文件超过大小限制',
                             '850027': '发送数据超时',
                             '10000': '不支持的操作',
                             '40093001': '文件上传失败，请重试',
                             '40093002': '超过今天发送文件容量上限'},
 'group_info': {'11253': '应用无接口访问权限'},
 'group_announces': {'11253': '机器人未开通群公告查询权限，请联系 QQ 平台运营申请白名单'},
 'user_info': {'40184001': '无好友关系'},
 'group_bot_state': {'11253': '未开通机器人群内状态查询，请联系 QQ 平台运营申请白名单（11253）'},
 'group_members': {'11253': '未开通群成员列表查询，请联系 QQ 平台运营申请白名单（11253）'},
 'group_member': {'40103002': '请求错误', '40011028': '请求的资源不存在(用户/群已注销)',
                  '11253': '未开通群成员信息查询，请联系 QQ 平台运营申请白名单（11253）'},
 'group_remove': {'40103012': '请群主为机器人开启本群「移除群成员」权限（40103012）',
                  '40103011': '请在 QQ 机器人 Web 管理端开启「移除群成员」权限（40103011）'},
 'group_blacklist_get': {'11253': '应用无接口访问权限'},
 'group_blacklist_set': {'11253': '应用无接口访问权限'},
 'group_mute_get': {},
 'group_mute': {},
 'material_prepare': {'40035001': '图片格式不支持（扩展名与 Content-Type 需为 png/jpeg/gif/webp 且一致）',
                      '40035002': '图片超过大小上限（默认 10MB）',
                      '40035003': '上传任务不存在、已过期（超过 4 小时）或不属于当前机器人',
                      '40035006': '服务端内部错误（COS 处理、链接生成等失败），可稍后重试',
                      '40035007': '图片数量超过上限（100 张），删除部分图片后重试',
                      '40035008': '图片不存在或已被删除',
                      '40035009': '图片已过期或已被删除，引用链接不再可用',
                      '40035010': '引用链接无效，或不属于当前机器人'},
 'material_complete': {'40035001': '图片格式不支持（扩展名与 Content-Type 需为 png/jpeg/gif/webp 且一致）',
                       '40035002': '图片超过大小上限（默认 10MB）',
                       '40035003': '上传任务不存在、已过期（超过 4 小时）或不属于当前机器人',
                       '40035006': '服务端内部错误（COS 处理、链接生成等失败），可稍后重试',
                       '40035007': '图片数量超过上限（100 张），删除部分图片后重试',
                       '40035008': '图片不存在或已被删除',
                       '40035009': '图片已过期或已被删除，引用链接不再可用',
                       '40035010': '引用链接无效，或不属于当前机器人'},
 'access_token': {'100001': '获取访问凭证过于频繁',
                  '100007': '机器人应用身份无效或机器人状态异常',
                  '100016': '机器人应用身份或密钥不正确',
                  '10004': '机器人不存在'},
 'message': {'22006': '消息类型与内容不匹配',
             '304004': '无权限使用该ARK模板',
             '304036': '无Markdown模板权限',
             '304061': '消息内容无效',
             '304064': '订阅消息未授权',
             '304080': '文件信息无效',
             '304103': '消息ID已过期，不能回复',
             '305007': '键盘样式参数错误',
             '340069': '消息类型无效',
             '40034004': '富媒体信息转存失败',
             '40034005': '回复消息msg_id已过期',
             '40034006': '消息内容违规',
             '40034008': 'markdown参数有空值',
             '40034009': 'markdown参数有换行符',
             '40034010': '模版参数中不能含有markdown语法',
             '40034011': '无效的markdown内容',
             '40034024': '请求参数msg_id无效或越权',
             '40034025': '请求参数event_id无效',
             '40034026': '请求参数event_id已过期',
             '40034027': '该事件不支持回复消息',
             '40034029': '内联键盘行/列超限',
             '40034100': '主动消息发送超过频控限制',
             '40034101': '机器人非群成员',
             '40034105': '主动消息发送失败，无权限',
             '40034106': '消息不支持该指令类型',
             '40034108': '指令参数长度超限',
             '40034109': '指令参数解析失败',
             '40034124': 'markdown消息参数错误',
             '40034127': '无markdown模板权限',
             '40034128': '被动回复时间或次数超限',
             '40054002': '机器人被禁言',
             '40054003': '机器人不是群成员',
             '40054005': '消息被去重',
             '40054007': '消息长度超限',
             '40054010': '不允许发送URL',
             '40054016': '机器人已下线',
             '50055001': '消息发送异常，请稍后重试',
             '50055006': 'ARK消息发送异常，请稍后重试',
             '50059': '输入类型错误',
             '304062': '订阅按钮数量达到上限',
             '340067': '获取机器人信息失败',
             '40034122': '召回消息已达区间上限',
             '40034123': '不支持召回消息',
             '40054004': '无好友关系',
             '40054006': '验证好友关系失败',
             '40054013': '用户拒收消息',
             '40054018': '消息过长或异常',
             '50055002': '消息发送异常，请稍后重试'},
 'profile': {'11253': '应用无接口访问权限', '40184001': '无好友关系'}}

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
  'code_count': 3,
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


def 获取QQ官方错误说明(code: Any, stage: str = "") -> str:
    """返回已核实的固定说明；未知业务码只保留数字，不猜测权限或成功。"""
    number = 获取QQ官方错误码(code)
    if number is None:
        return "QQ官方接口请求失败"
    if number == "0":
        return "请求成功"
    stage = _阶段别名.get(stage, stage) if isinstance(stage, str) else ""
    message = _分阶段错误说明.get(stage, {}).get(number) or _公共错误说明.get(number)
    return message if message else "QQ官方接口返回未知错误（错误码：" + number + "）"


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
    normalized_stage = _阶段别名.get(stage, stage) if isinstance(stage, str) else ""
    # 未公开的子码不能遮住另一个字段中已有的官方固定说明。
    for name in ("err_code", "code"):
        number = fields[name]
        if number not in (None, "0"):
            message = (_分阶段错误说明.get(normalized_stage, {}).get(number)
                       or _公共错误说明.get(number))
            if message:
                return message
    if all(fields[name] not in (None, "0") for name in ("code", "err_code")):
        return ("QQ官方接口返回未知错误（code=" + fields["code"]
                + "，err_code=" + fields["err_code"] + "）")
    for name in ("err_code", "code"):
        if fields[name] not in (None, "0"):
            return 获取QQ官方错误说明(fields[name], stage)
    if fields["http_status"] is not None and not 200 <= int(fields["http_status"]) < 300:
        return 获取QQ官方HTTP说明(fields["http_status"])
    return "QQ官方接口请求失败"
