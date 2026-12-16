"""帮助网页的独立登录页模板。"""

from .登录页面样式 import 登录页样式
from ..公共样式.新版外观样式 import 新版外观样式
from ..控制台.工作台框架 import 工作台标志, 星光图标, 主题图标
from .登录页面脚本 import 登录页脚本

登录页前缀 = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f2f6fd">
  <title>管理员登录 · 馒头工作台</title>
  <script>
    (() => {
      const saved = window.__MANTOU_THEME_PREFERENCE__;
      const host = window.__MANTOU_HOST_THEME__;
      const preference = saved === 'dark' || saved === 'light'
        ? saved : (host === 'dark' ? 'dark' : 'light');
      document.documentElement.dataset.themePreference = preference;
      document.documentElement.dataset.theme = preference;
      const meta = document.querySelector('meta[name="theme-color"]');
      if (meta) meta.content = preference === 'dark' ? '#0d1528' : '#f2f6fd';
    })();
  </script>
  <style>"""
登录页样式后缀 = """</style>
</head>
<body class="login-page">
  <header class="login-topbar">
    """ + 工作台标志 + """
    <label class="login-theme-control" for="login-theme-select">
      """ + 主题图标 + """
      <select id="login-theme-select" aria-label="主题模式"><option value="light">浅色模式</option><option value="dark">深色模式</option></select>
    </label>
  </header>
  <main class="login-stage">
    <section class="login-panel" aria-labelledby="login-heading">
      <div class="login-intro">
        <p class="login-kicker" lang="en">MANTOU CONSOLE</p>
        <h1 id="login-heading">欢迎回来""" + 星光图标 + """</h1>
        <p>登录后管理你的 QQ 机器人。</p>
      </div>
      <form id="login-form" class="login-form" method="post" action="/api/login">
        <div class="login-field">
          <label for="login-username">管理员账号</label>
          <div class="login-field-control">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3"/><path d="M5 19v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1"/></svg>
            <input id="login-username" name="username" autocomplete="username" placeholder="输入管理员账号" required>
          </div>
        </div>
        <div class="login-field">
          <label for="login-password">密码</label>
          <div class="login-field-control login-password-wrap">
            <svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="10" width="14" height="10" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 4v2"/></svg>
            <input id="login-password" name="password" type="password" autocomplete="current-password" placeholder="输入密码" required>
            <button id="login-password-toggle" class="login-password-toggle" type="button" aria-label="显示密码" aria-pressed="false">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>
            </button>
          </div>
        </div>
        <button class="login-button" type="submit">
          <span>登录工作台</span>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-5-5 5 5-5 5"/></svg>
        </button>
      </form>
      <p id="login-message" class="login-message" role="alert" aria-live="polite"></p>
      <div class="login-note">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 5 6v5c0 5 3 8 7 10 4-2 7-5 7-10V6Z"/><path d="m9 12 2 2 4-4"/></svg>
        <span>本设备保留登录状态 30 天，换设备需重新登录。</span>
      </div>
    </section>
  </main>"""
登录页脚本前缀 = """
  <script>"""
登录页脚本后缀 = """</script>
</body>
</html>
"""
_登录页面缓存: str | None = None


def 渲染登录页面() -> str:
    global _登录页面缓存
    if _登录页面缓存 is None:
        _登录页面缓存 = (
            登录页前缀
            + 新版外观样式
            + 登录页样式
            + 登录页样式后缀
            + 登录页脚本前缀
            + 登录页脚本
            + 登录页脚本后缀
        )
    return _登录页面缓存
