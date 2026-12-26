"""工作台导航、机器人选择和总览的页面结构。"""

工作台标志 = """<div class="mantou-brand"><span class="mantou-mark" aria-hidden="true"></span><strong>馒头 <b>Bot</b></strong></div>"""

主题图标 = """
<svg class="theme-symbol" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
  <g class="moon-icon"><path d="M20.8 14A9 9 0 0 1 10 3.2 9 9 0 1 0 20.8 14Z"/><path d="M17 3v6m-3-3h6"/></g>
  <g class="sun-icon"><circle cx="12" cy="12" r="4.25"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></g>
</svg>
"""

星光图标 = """<svg class="sky-stars" viewBox="0 0 32 32" fill="currentColor" aria-hidden="true"><path d="M12 4q1.8 11 11 13-9 2-11 13Q10 19 1 17 10 15 12 4Z"/><path d="M24 0q1 6 7 7-6 1-7 7-1-6-7-7 6-1 7-7Z"/></svg>"""


图标路径 = {
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "date": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-13 5h2m4 0h2"/>',
    "refresh": '<path d="M20 11a8 8 0 1 0-2 6m2-11v5h-5"/>',
    "arrow": '<path d="M4 12h16m-6-6 6 6-6 6"/>',
    "time": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    "plane": '<path d="m3 10 18-7-7 18-3-8-8-3Zm8 3L21 3"/>',
    "novels": '<path d="M12 6v14M3 5c3-1 6-1 9 1 3-2 6-2 9-1v14c-3-1-6-1-9 1-3-2-6-2-9-1Z"/>',
    "runtime": '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.4 9a2.7 2.7 0 1 1 4.4 2.2c-1.2.9-1.8 1.4-1.8 2.8m0 3h.01"/>',
    "exit": '<path d="M10 4H5v16h5m4-12 4 4-4 4m-5-4h11"/>',
    "next": '<path d="m9 6 6 6-6 6"/>',
    "shield": '<path d="M12 3c3 2 5.5 2.8 8 3v5c0 5-3 8-8 10-5-2-8-5-8-10V6c2.5-.2 5-1 8-3Z"/><path d="m8.8 11.8 2.2 2.3 4.4-4.6"/>',
    "members": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20v-1.5c0-3 2.9-5 6.5-5s6.5 2 6.5 5V20M16 4.8a3.5 3.5 0 0 1 0 6.4m2 3c2 .7 3.5 2.1 3.5 4.3V20"/>',
}


def _图标(名称: str) -> str:
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        + 图标路径[名称]
        + "</svg>"
    )


导航入口 = (
    ("dashboard", "总览", "工作台总览"),
    ("messages", "消息", "消息记录"),
    ("bot", "机器人", "机器人与账号"),
    ("novels", "小说", "小说服务"),
    ("pans", "网盘", "网盘与分享"),
    ("runtime", "运行", "运行状态"),
    ("settings", "设置", "系统设置"),
    ("help", "帮助", "帮助指令"),
)


def _导航项(页面: str, 简称: str, 名称: str) -> str:
    return (
        f'<a href="?view={页面}" data-view="{页面}" aria-label="{名称}">'
        f'<span aria-hidden="true" class="studio-item-art art-{页面}"></span>'
        f'<span class="studio-nav-label">{简称}</span></a>'
    )


机器人入口 = """
        <div class="studio-robot">
          <div class="studio-bot-avatar bot-avatar" data-bot-avatar><span class="avatar-face">•ᴗ•</span></div>
          <div class="studio-robot-name"><strong data-bot-name>馒头助手</strong><small class="bot-profile-status" data-bot-status>状态未知</small></div>
          <button class="studio-exit" id="studio-bot-exit" type="button" title="退出机器人，返回选择页" aria-label="退出机器人">""" + _图标("exit") + """<span>退出机器人</span></button>
        </div>
"""

管理员入口 = """
        <div class="admin-menu">
          <button class="admin-chip" id="admin-chip" type="button" aria-label="账号菜单" aria-expanded="false" aria-controls="admin-popover">
            <span class="admin-avatar" id="admin-avatar" aria-hidden="true">管</span>
            <span id="admin-name">管理员</span>
            <span class="admin-chevron" aria-hidden="true"></span>
          </button>
          <div class="admin-popover" id="admin-popover" role="group" aria-label="当前登录账号" hidden>
            <div class="admin-summary">
              <span class="admin-avatar" id="admin-profile-avatar" aria-hidden="true">管</span>
              <div class="admin-identity">
                <strong id="admin-popover-name">管理员</strong>
                <span class="admin-role">""" + _图标("shield") + """<span id="admin-popover-role">控制台管理员</span></span>
              </div>
            </div>
            <button class="admin-action" id="admin-roster" type="button" aria-haspopup="dialog" hidden>
              """ + _图标("members") + """<span>管理员白名单</span>
              <span id="admin-popover-scope"></span>""" + _图标("next") + """
            </button>
            <button class="admin-action popover-logout" id="popover-logout" type="button" hidden>
              """ + _图标("exit") + """<span>退出登录</span>
            </button>
          </div>
        </div>
"""

工作台导航 = """
    <nav class="studio-nav" id="console-dock" aria-label="工作台导航" hidden>
""" + "".join(_导航项(*项) for 项 in 导航入口[:4]) + """
      <button id="studio-menu" class="studio-menu" type="button" aria-controls="studio-more" aria-expanded="false">
        """ + _图标("menu") + """<span>更多</span>
      </button>
      <div id="studio-more" class="studio-more">
""" + "".join(_导航项(*项) for 项 in 导航入口[4:]) + """
      </div>
    </nav>
"""

机器人选择 = """
      <section id="bot-picker" class="bot-picker studio-picker" aria-labelledby="bot-picker-title" tabindex="-1">
        <header class="studio-picker-banner">
          <div>
            <span class="studio-kicker">账号与设置共用 · 消息独立</span>
            <h1 id="bot-picker-title" tabindex="-1">选择机器人""" + 星光图标 + """</h1>
          </div>
          <div class="studio-picker-actions">
            <span id="bot-picker-count" class="studio-picker-count"></span>
            <button id="bot-picker-refresh" class="outline-button" type="button" aria-controls="bot-profile-list">""" + _图标("refresh") + """刷新列表</button>
          </div>
        </header>
        <p id="bot-picker-error" class="bot-picker-error" role="status" hidden></p>
        <div id="bot-profile-list" class="bot-profile-list" role="region" tabindex="0" aria-label="机器人列表" aria-live="polite">
          <div class="bot-selector-empty">正在读取机器人…</div>
        </div>
      </section>
"""

总览服务 = (
    ("novels", "小说服务", "global", "管理小说服务"),
    ("pans", "分享网盘", "pan", "管理分享网盘"),
    ("settings", "数据库", "db", "管理数据库"),
    ("runtime", "插件版本", "version", "查看运行状态"),
)


def _服务入口(页面: str, 名称: str, 指标: str, 操作: str) -> str:
    return f"""
              <a class="dash-service" href="?view={页面}" data-view="{页面}" aria-label="{操作}"
                 aria-describedby="metric-{指标} metric-{指标}-meta">
                <span class="studio-item-art art-{页面}" aria-hidden="true"></span>
                <span>{名称}<small id="metric-{指标}-meta">读取中</small></span>
                <strong id="metric-{指标}">—</strong>{_图标("next")}
              </a>"""


工作台总览 = """
        <section id="page-dashboard" class="page-view studio-dashboard" data-page="dashboard" aria-label="工作台总览">
          <header class="dash-welcome">
            <div class="dash-date">""" + _图标("date") + """<span id="dashboard-date">工作台总览</span></div>
            <h1><span>你好，</span><strong data-bot-name>馒头助手</strong>""" + 星光图标 + """</h1>
            <p>欢迎回到馒头工作台</p>
            <div class="dash-actions">
              <a href="?view=messages" data-view="messages">""" + _图标("plane") + """打开消息</a>
              <a href="?view=novels" data-view="novels">""" + _图标("novels") + """小说服务</a>
            </div>
            <a class="dash-guide" href="?view=help" data-view="help">""" + _图标("help") + """查看帮助指令""" + _图标("arrow") + """</a>
          </header>
          <article class="dash-report">
            <h2>""" + 星光图标 + """服务概况</h2>
            <div class="dash-services">
""" + "".join(_服务入口(*服务) for 服务 in 总览服务) + """
            </div>
            <a class="dash-snap" href="?view=runtime" data-view="runtime">
              <h3>""" + _图标("runtime") + """系统快照""" + _图标("next") + """</h3>
              <div class="dash-resources">
                <div><span>CPU</span><strong id="dashboard-cpu">—</strong>
                  <progress id="dashboard-cpu-usage" aria-hidden="true" max="100" hidden></progress>
                </div>
                <div><span>内存</span><strong id="dashboard-memory">—</strong>
                  <progress id="dashboard-memory-usage" aria-hidden="true" max="100" hidden></progress>
                </div>
              </div>
              <div class="dash-uptime">""" + _图标("time") + """系统运行时间<strong id="dashboard-runtime">—</strong></div>
            </a>
          </article>
        </section>
"""
