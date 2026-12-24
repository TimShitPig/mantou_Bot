"""馒头控制台页面模板。

页面结构、样式和脚本分别维护，后端只负责把模板作为 HTML 响应返回。
"""

from ..公共样式.新版外观样式 import 新版外观样式
from .总览外观 import 总览外观
from .业务管理.业务工作台 import 业务页面
from .业务管理.业务工作台样式 import 业务样式
from .业务管理.业务工作台脚本 import 业务脚本
from .工作台框架 import 工作台标志, 主题图标, 机器人入口, 工作台导航, 工作台总览, 机器人选择
from .工作台样式 import 工作台样式
from .帮助网页样式 import 控制台样式
from .消息记录皮肤 import 消息记录皮肤
from .系统运维.系统工作台 import 系统页面
from .系统运维.系统工作台样式 import 系统样式
from .系统运维.系统工作台脚本 import 系统脚本
from .帮助网页脚本 import 控制台脚本

页面头部前缀 = """<!doctype html>
<html lang="zh-CN" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#f2f6fd">
  <title>馒头控制台</title>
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
页面头部后缀 = """</style>
</head>
"""
页面主体 = """
<body>
  <svg class="msg-svg-defs" aria-hidden="true" focusable="false"><defs><linearGradient id="msg-document-fill" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#3ba2ff"/><stop offset=".55" stop-color="#168bff"/><stop offset="1" stop-color="#0075ff"/></linearGradient><symbol id="msg-document-symbol" viewBox="0 0 42 50"><path fill="url(#msg-document-fill)" d="M6 0h21l15 15v30a5 5 0 0 1-5 5H6a5 5 0 0 1-5-5V5a5 5 0 0 1 5-5Z"/><path fill="var(--msg-document-fold, #0878ee)" d="m27 0 15 15H31a4 4 0 0 1-4-4Z"/><path fill="none" stroke="var(--msg-document-lines, #e6f6ff)" stroke-width="3" stroke-linecap="round" d="M12 22h17M12 29h17M12 36h10"/></symbol></defs></svg>
  <div class="shell bot-picker-open">
    <header class="topbar">
      <div class="studio-brand">
        """ + 工作台标志 + """
        <span class="version-badge" id="console-version" hidden></span>
      </div>
""" + 工作台导航 + """
      <div class="top-actions">
""" + 机器人入口 + """
        <div class="theme-control"><button id="theme-toggle" class="theme-toggle-button" type="button" aria-label="切换到深色模式" title="切换到深色模式" aria-pressed="false">""" + 主题图标 + """</button></div>
        <div class="admin-menu">
          <button class="admin-chip" id="admin-chip" type="button" aria-expanded="false" aria-controls="admin-popover"><span class="admin-avatar" id="admin-avatar">管</span><span id="admin-name">管理员</span><span class="admin-chevron" aria-hidden="true"></span></button>
          <div class="admin-popover" id="admin-popover" hidden>
            <strong id="admin-popover-name">管理员</strong>
            <small id="admin-popover-role">控制台管理员 · 当前会话</small>
            <small id="admin-popover-scope">插件管理员白名单：读取中</small>
            <button class="popover-logout" id="popover-logout" type="button" hidden>退出登录</button>
          </div>
        </div>
      </div>
    </header>
    <main class="main">
""" + 机器人选择 + """
      <div class="content" id="console-workspace" hidden>
        <div class="page-heading"><div><p id="page-eyebrow" class="page-kicker">馒头Bot / 管理台</p><h1 id="page-title">控制台</h1><p id="page-subtitle">查看机器人和小说服务的实时状态</p></div><div class="heading-actions"><span id="updated" class="updated-label">--</span></div></div>
        <div id="notice" class="notice"></div>
""" + 工作台总览 + 业务页面 + 系统页面 + """
        <section id="page-messages" class="page-view" data-page="messages" hidden>
          <h1 class="sr-only">消息记录</h1>
          <div class="msg-shell" id="msg-shell">
            <div class="msg-panel chat-list-panel" id="msg-chat-list-panel">
              <button class="msg-panel-toggle msg-list-collapse" id="msg-list-collapse" type="button" aria-expanded="true" aria-label="收起会话列表" title="收起会话列表">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg>
              </button>
              <div class="msg-list-head">
                <div class="msg-list-tools">
                  <div class="msg-filter" id="msg-filter" role="group" aria-label="消息过滤">
                    <button type="button" data-msg-filter="all" class="active">全部</button>
                    <button type="button" data-msg-filter="group">群聊</button>
                    <button type="button" data-msg-filter="user">私聊</button>
                    <button type="button" data-msg-filter="removed">已移除</button>
                  </div>
                  <button class="msg-panel-toggle msg-search-toggle" id="msg-search-toggle" type="button" aria-expanded="false" aria-controls="msg-search" aria-label="搜索会话" title="搜索群 ID 或用户 ID">
                    <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.75"/><path d="m16 16 5 5"/></svg>
                  </button>
                </div>
                <div class="msg-search" id="msg-search" role="search" aria-label="搜索会话" hidden>
                  <input type="search" id="msg-search-input" placeholder="群 ID、用户 ID 或名称" aria-label="搜索群 ID、用户 ID、群号、名称或备注" aria-controls="msg-chats" maxlength="512" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search">
                  <button type="button" id="msg-search-clear" aria-label="清空搜索" title="清空搜索" hidden>×</button>
                </div>
              </div>
              <div class="msg-chats" id="msg-chats"><div class="msg-empty">正在加载会话...</div></div>
              <div class="msg-list-resizer" id="msg-list-resizer" role="separator" tabindex="0" aria-orientation="vertical"
                aria-controls="msg-chat-list-panel" aria-valuemin="220" aria-valuemax="680" aria-valuenow="273"
                aria-label="会话列表宽度" title="拖动或按左右方向键调整列表宽度"></div>
            </div>
            <div class="msg-panel msg-work">
              <div class="msg-head">
                <button class="msg-mobile-back" id="msg-mobile-back" type="button" hidden aria-label="返回会话列表" title="返回会话列表"><span aria-hidden="true">‹</span></button>
                <span class="msg-chat-avatar msg-head-avatar" id="msg-head-avatar" aria-hidden="true" hidden></span>
                <div class="msg-head-title">
                  <button class="msg-head-name" id="msg-head-name" type="button" disabled aria-haspopup="dialog" aria-expanded="false" aria-controls="msg-group-settings">选择一个会话</button>
                  <div class="msg-head-meta">
                    <svg class="msg-meta-group" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.9" aria-hidden="true">
                      <circle cx="9" cy="8" r="3.8"/><path d="M2.5 20a6.5 5.6 0 0 1 13 0M16 4a4 4 0 0 1 0 8m2 2.7a6 6 0 0 1 4 5.3"/>
                    </svg>
                    <svg class="msg-meta-user" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.9" aria-hidden="true">
                      <path d="M8 20H5a2 2 0 0 1-2-2v-7a9 8 0 1 1 9 8h-2l-2 1Z" stroke-linejoin="round"/><path d="M8 10h8m-8 4h5"/>
                    </svg>
                    <div class="msg-head-sub" id="msg-head-sub"></div>
                  </div>
                </div>
                <div class="msg-head-actions msg-head-menu">
                  <button class="msg-btn msg-recall-filter" id="msg-recall-filter" type="button" aria-pressed="false" aria-controls="msg-body" hidden>
                    <svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none" aria-hidden="true">
                      <path d="M9 4 3.5 9.5 9 15M4 9.5h10a6.5 6.5 0 0 1 6.5 6.5v3"/>
                    </svg>
                    显示撤回
                  </button>
                  <button class="msg-btn msg-head-menu-toggle" id="msg-head-menu-toggle" type="button" aria-label="会话操作" title="会话操作" aria-expanded="false" aria-controls="msg-head-menu-panel"><span aria-hidden="true">⋮</span></button>
                  <div class="msg-head-menu-panel" id="msg-head-menu-panel" role="group" aria-label="会话操作" hidden>
                  <button class="msg-btn" id="msg-reload" type="button">刷新</button>
                  <button class="msg-btn msg-clear-open" id="msg-clear-open" type="button">清理记录</button>
                  </div>
                </div>
              </div>
              <div class="msg-stream">
                <div class="msg-multi-bar" id="msg-multi-bar" hidden><span id="msg-multi-count">已选 0 条</span><button class="msg-btn primary" id="msg-multi-recall" type="button">撤回选中</button><button class="msg-btn" id="msg-multi-cancel" type="button">取消</button></div>
                <div class="msg-body-wrap" id="msg-body-wrap">
                   <div class="msg-body" id="msg-body" tabindex="-1"><div class="msg-empty msg-choose-chat">请在左侧选择会话</div></div>
                   <div class="msg-scroll-date" id="msg-scroll-date" aria-hidden="true"></div>
                   <button class="msg-new-messages" id="msg-new-messages" type="button" hidden title="回到底部" aria-label="回到底部" aria-controls="msg-body"><span class="msg-new-messages-dot" aria-hidden="true" hidden></span><span id="msg-new-messages-label">回到底部</span><span class="msg-new-messages-arrow" aria-hidden="true">↓</span></button>
                </div>
                <div class="msg-composer" id="msg-composer" hidden>
                  <div class="msg-composer-resizer" id="msg-composer-resizer" role="separator" tabindex="0" aria-orientation="horizontal"
                    aria-controls="msg-input-box" aria-valuemin="123" aria-valuemax="420" aria-valuenow="173"
                    aria-label="编辑区高度" title="拖动或按上下方向键调整编辑区高度"></div>
                  <div class="msg-draft">
                    <div class="msg-composer-mode" hidden>
                      <select id="msg-send-mode" aria-label="发送方式">
                        <option value="default">默认（全量群主动/其他被动）</option>
                        <option value="passive">被动（msg_id）</option>
                        <option value="active">主动</option>
                        <option value="custom_msg_id">自定义 msg_id</option>
                        <option value="custom_event_id">自定义事件 ID</option>
                      </select>
                      <input id="msg-custom-id" type="text" placeholder="自定义 msg_id / 事件 ID" hidden>
                    </div>
                    <div class="msg-extra" id="msg-extra" hidden></div>
                    <div class="msg-composer-tabs" id="msg-composer-tabs" hidden>
                      <button type="button" data-msg-type="text" class="active">文本</button>
                      <button type="button" data-msg-type="markdown">Markdown</button>
                      <button type="button" data-msg-type="media">媒体</button>
                      <button type="button" data-msg-type="ark">ARK模板</button>
                      <button type="button" data-msg-type="card">图文卡片</button>
                    </div>
                    <div class="msg-input-box" id="msg-input-box">
                      <div id="msg-editor" class="msg-editor" contenteditable="true" role="textbox" aria-multiline="true" aria-autocomplete="list" aria-haspopup="listbox" aria-controls="msg-mention-picker" aria-expanded="false" data-placeholder="输入消息…" enterkeyhint="send" aria-label="消息内容" aria-placeholder="输入消息"></div>
                      <div class="msg-paper-plane" aria-hidden="true">
                        <svg viewBox="0 0 166 62" fill="none">
                          <path d="M3 42c19 10 46 7 60-10 11-13-3-23-11-9-10 18 32 46 104-11" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-dasharray="4 6"/>
                          <path d="M106 6q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9Z" fill="#ffbe42"/>
                          <circle cx="34" cy="23" r="3.5" fill="currentColor"/>
                        </svg>
                      </div>
                    </div>
                    <template id="msg-quote-template">
                      <div class="msg-quote-preview msg-composer-quote" id="msg-quote-preview" data-composer-quote="1" contenteditable="false">
                        <span class="msg-quote-text" id="msg-quote-text"></span>
                        <button class="msg-action" id="msg-quote-clear" type="button" title="取消引用" aria-label="取消引用">×</button>
                      </div>
                    </template>
                    <template id="msg-media-template">
                      <div class="msg-attachment-inline" id="msg-media-inline" data-composer-attachment="1" contenteditable="false">
                        <span class="msg-attachment-icon" id="msg-media-icon" aria-hidden="true"></span>
                        <span class="msg-attachment-name" id="msg-media-name">待发送附件</span>
                        <button class="msg-img-remove" id="msg-media-clear" type="button" aria-label="移除附件">×</button>
                      </div>
                    </template>
                    <div class="msg-toolbar">
                      <div class="msg-tools" role="group" aria-label="添加附件">
                        <button class="msg-tool-btn" type="button" title="选择图片" id="msg-img-pick" aria-label="选择图片">
                          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">
                            <rect x="2.5" y="3.5" width="19" height="17" rx="4"/><circle cx="8.2" cy="9" r="2" fill="currentColor" stroke="none"/>
                            <path d="m3 17 4.7-4 3.9 3.1 5-5L21 15v1.5a4 4 0 0 1-4 4H7a4 4 0 0 1-4-3.5Z" fill="currentColor" fill-opacity=".17"/>
                          </svg>
                          <span>图片</span>
                        </button>
                        <input id="msg-img-file" type="file" accept="image/png,image/jpeg,image/gif,image/webp" hidden>
                        <button class="msg-tool-btn" type="button" title="选择视频" id="msg-video-pick" aria-label="选择视频">
                          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">
                            <rect x="2.5" y="3.5" width="19" height="17" rx="4" fill="currentColor" fill-opacity=".08"/>
                            <path d="m10 8.6 5.6 3.4-5.6 3.4Z" fill="currentColor" stroke-width="1.5"/>
                          </svg>
                          <span>视频</span>
                        </button>
                        <input id="msg-video-file" type="file" accept="video/mp4,video/*" hidden>
                        <button class="msg-tool-btn" type="button" title="选择文件" id="msg-file-pick" aria-label="选择文件">
                          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">
                            <path d="M2 10V7a3 3 0 0 1 3-3h4l2.5 2.5H19a3 3 0 0 1 3 3v1"/>
                            <path d="M2 10h20v7a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3Z" fill="currentColor" fill-opacity=".19"/>
                          </svg>
                          <span>文件</span>
                        </button>
                        <input id="msg-attachment-file" type="file" accept="*/*" hidden>
                      </div>
                      <span class="msg-key-hint"><kbd>Ctrl</kbd> + <kbd>Enter</kbd> 换行</span>
                      <button class="msg-btn primary" id="msg-send" type="button" title="Enter 发送 · Ctrl+Enter 换行" aria-keyshortcuts="Enter">
                        <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                          <path d="M2.1 9.6 20.8 2c.8-.3 1.5.3 1.3 1.2l-5.4 17.9c-.3 1-1.4 1.2-2.1.5l-4.5-4.8 1-2.7L19 5 8 12.7 2 11.4c-1-.3-1-1.4.1-1.8Z"/>
                          <path d="m8 12.7 11-7.8-8 9.3-2.4 5.5Z" opacity=".65"/>
                        </svg>
                        发送
                      </button>
                    </div>
                    <button class="msg-panel-toggle msg-composer-toggle" id="msg-composer-toggle" type="button" aria-expanded="true" aria-label="收起编辑区" title="收起编辑区" aria-controls="msg-input-box">
                      <span>展开输入框</span>
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>
                    </button>
                  </div>
                </div>
              </div>
              <aside id="msg-group-rail" aria-label="当前群的公告与成员" hidden>
                <button id="msg-rail-announces" type="button" aria-haspopup="dialog" aria-controls="msg-group-announces">
                  <span class="mgr-head">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 10v4a1 1 0 0 0 1 1h5l9 4V5L9 9H4a1 1 0 0 0-1 1ZM9 9v6m-4 0 1 5h3l-1-5m13-5v4"/></svg>
                    群公告
                    <svg width="16" height="16" viewBox="0 0 20 20" aria-hidden="true"><path d="m7 3 7 7-7 7" stroke="currentColor" stroke-width="1.5" fill="none"/></svg>
                  </span>
                  <span id="msg-rail-preview"></span>
                </button>
                <div class="mgr-head" id="msg-rail-tools">
                  <button id="msg-rail-members" type="button">群聊成员 <span id="msg-rail-count"></span></button>
                  <button id="msg-rail-find" type="button" aria-label="搜索群成员" aria-expanded="false" aria-controls="msg-rail-search"><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/></svg></button>
                </div>
                <div id="msg-rail-search" role="search" hidden>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/></svg>
                  <input id="msg-rail-keyword" type="search" maxlength="128" autocomplete="off" placeholder="搜索" aria-label="搜索群成员昵称或 OpenID" aria-controls="msg-rail-list">
                  <button type="button" id="msg-rail-reset" aria-label="清空或关闭搜索">×</button>
                </div>
                <div id="msg-rail-scroll">
                  <div id="msg-rail-list"></div>
                  <div id="msg-rail-status" role="status"></div>
                  <button type="button" id="msg-rail-more" hidden>加载更多</button>
                </div>
              </aside>
              <div class="msg-group-settings" id="msg-group-settings" hidden>
                <button class="msg-group-mask" id="msg-group-settings-mask" type="button" tabindex="-1" aria-label="关闭群聊设置"></button>
                <aside class="msg-group-drawer" role="dialog" aria-modal="true" aria-labelledby="msg-group-settings-title" tabindex="-1">
                  <div class="msg-group-drawer-head">
                    <button type="button" class="msg-group-close" id="msg-group-back" aria-label="返回群聊设置" hidden>‹</button>
                    <div><strong id="msg-group-settings-title">群聊设置</strong><small id="msg-group-settings-name"></small></div>
                    <span class="msg-admin-tag" id="msg-admin-tag" hidden>机器人是管理员</span>
                    <button class="msg-group-close" id="msg-group-settings-close" type="button" aria-label="关闭群聊设置">×</button>
                  </div>
                  <div class="msg-group-body">
                    <section class="msg-group-pane" id="msg-group-home" aria-label="群聊设置">
                      <div class="mg-card msg-group-summary" id="msg-group-summary">
                        <span class="msg-chat-avatar" id="msg-group-avatar" aria-hidden="true"></span>
                        <div><strong id="msg-group-title"></strong><small id="msg-group-openid" title="群 OpenID"></small></div>
                      </div>
                      <div class="mg-card mg-preview">
                        <button type="button" class="mg-row" data-group-page="members">群聊成员<span id="msg-group-total">查看全部成员</span></button>
                        <div id="msg-group-grid"></div>
                        <div id="msg-group-grid-status" role="status"></div>
                      </div>
                      <h4><span class="studio-item-art art-settings" aria-hidden="true"></span>资料管理</h4>
                      <div class="mg-card">
                        <button type="button" class="mg-row" data-group-page="profile">群资料设置</button>
                        <button type="button" class="mg-row" id="msg-remark" aria-haspopup="dialog" aria-controls="msg-remark-modal" disabled>群聊备注<span id="msg-group-remark-preview"></span></button>
                        <button type="button" class="mg-row" id="msg-refresh-info">刷新群信息</button>
                      </div>
                      <h4><span class="studio-item-art art-messages" aria-hidden="true"></span>群公告</h4>
                      <div class="mg-card"><button type="button" class="mg-row" id="msg-group-announces-open" aria-haspopup="dialog" aria-controls="msg-group-announces" aria-label="查看群公告"><span id="msg-group-announcement-preview">查看群公告</span></button></div>
                      <h4><span class="studio-item-art art-bot" aria-hidden="true"></span>群聊管理</h4>
                      <div class="mg-card">
                        <label class="msg-pan-account-control" id="msg-pan-account-wrap" hidden><span>网盘账号</span><select id="msg-pan-account-select" aria-label="选择当前群的网盘账号" disabled><option value="">读取中</option></select></label>
                        <label class="mg-row" for="msg-group-ad-enabled">广告拦截<span id="msg-group-ad-hint"></span><input id="msg-group-ad-enabled" type="checkbox" role="switch" disabled></label>
                        <label class="mg-row" for="msg-group-welcome-enabled">进群欢迎<span id="msg-group-welcome-hint"></span><input id="msg-group-welcome-enabled" type="checkbox" role="switch" disabled></label>
                        <button type="button" class="mg-row" data-group-page="mutes">禁言状态</button>
                        <button type="button" class="mg-row" data-group-page="blacklist">群黑名单</button>
                        <button type="button" class="mg-row" data-group-page="permissions">机器人权限</button>
                      </div>
                      <div class="msg-group-status" id="msg-group-home-status" role="status"></div>
                      <h4><span class="studio-item-art art-help" aria-hidden="true"></span>开放设置</h4>
                      <div class="mg-card"><button type="button" class="mg-row" data-group-page="approval">加群自动审批</button></div>
                      <h4><span class="studio-item-art art-novels" aria-hidden="true"></span>聊天记录</h4>
                      <div class="mg-card">
                        <button type="button" class="mg-row" id="msg-group-reload">刷新会话</button>
                        <button type="button" class="mg-row" id="msg-group-clear" aria-haspopup="dialog">删除聊天记录</button>
                      </div>
                    </section>
                    <section class="msg-group-pane" id="msg-group-profile" aria-label="群资料设置" hidden>
                      <div class="msg-group-profile" aria-label="群资料">
                        <strong class="msg-group-profile-title">群资料</strong>
                        <dl><dt>群简介</dt><dd class="msg-group-profile-memo" id="msg-group-profile-memo">未设置</dd><dt>群分类</dt><dd id="msg-group-profile-class">未设置</dd><dt>群标签</dt><dd class="msg-group-profile-tags" id="msg-group-profile-tags"><span class="msg-group-profile-empty">暂无标签</span></dd>
                          <dt>群主 OpenID</dt><dd id="msg-group-profile-owner">未知</dd><dt>群主 UnionOpenID</dt><dd id="msg-group-profile-owner-union">未知</dd>
                        </dl>
                      </div>
                    </section>
                    <section class="msg-group-pane" id="msg-group-permissions" aria-label="机器人权限" hidden>
                      <div class="msg-group-profile msg-group-bot-state" aria-label="机器人群内状态">
                        <strong class="msg-group-profile-title">机器人群内状态</strong>
                        <dl>
                          <dt>群内身份</dt><dd id="msg-group-bot-role">未知</dd>
                          <dt>主动推送</dt><dd id="msg-group-bot-proactive">未知</dd>
                          <dt>接收消息</dt><dd id="msg-group-bot-recv">未知</dd>
                          <dt>移除成员</dt><dd id="msg-group-bot-remove_member">未知</dd>
                          <dt>撤回他人消息</dt><dd id="msg-group-bot-recall_others_message">未知</dd>
                          <dt>@全体成员</dt><dd id="msg-group-bot-at_all_members">未知</dd>
                        </dl>
                      </div>
                    </section>
                    <section class="msg-group-pane" id="msg-group-mutes" aria-label="禁言状态" hidden>
                      <div class="msg-group-tools"><span>当前群聊的禁言状态</span><button class="msg-btn" id="msg-group-mutes-refresh" type="button">刷新</button></div>
                      <div class="msg-group-status" id="msg-group-mutes-status" role="status">尚未查询</div>
                      <div class="msg-group-mute-card"><h4>全员禁言</h4><strong id="msg-group-mutes-mode">未知状态</strong><small id="msg-group-mutes-checked"></small></div>
                      <div class="msg-group-mute-card"><h4>定时禁言</h4><div id="msg-group-mutes-schedules"><span class="msg-group-profile-empty">尚未查询</span></div></div>
                      <div class="msg-group-mute-card"><h4>周期禁言 <small>北京时间</small></h4><div id="msg-group-mutes-recurring"><span class="msg-group-profile-empty">尚未查询</span></div></div>
                      <div class="msg-group-mute-card"><h4>禁言成员 <small id="msg-group-mutes-count"></small></h4><div id="msg-group-mutes-members"><span class="msg-group-profile-empty">尚未查询</span></div></div>
                    </section>
                    <section class="msg-group-pane" id="msg-group-members" aria-label="群聊成员" hidden>
                      <div class="mg-roster">
                        <div class="mg-search">
                          <svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/></svg>
                          <input type="search" id="msg-group-members-search" aria-label="搜索群成员昵称或 OpenID" placeholder="搜索" autocomplete="off" maxlength="128">
                          <button id="msg-group-members-clear" type="button" aria-label="清空搜索" hidden>×</button>
                        </div>
                        <div class="mg-roster-tools">
                          <span class="mg-current">当前群聊</span>
                          <label class="mg-pick-all"><input type="checkbox" id="msg-group-members-all">全选</label>
                          <button type="button" id="msg-group-members-refresh">刷新</button>
                          <button type="button" id="msg-group-members-pick" disabled>移出</button>
                        </div>
                        <div class="msg-group-status" id="msg-group-members-status" role="status"></div>
                        <div class="mg-roster-scroll">
                          <div id="msg-group-members-list"></div>
                          <button type="button" id="msg-group-members-next" hidden>加载更多</button>
                        </div>
                      </div>
                      <div class="mg-chosen" aria-label="已选群成员">
                        <div id="msg-group-members-count" aria-live="polite">已选 0 / 20 人</div>
                        <div id="msg-group-members-chosen"></div>
                        <label class="mg-also-block"><input id="msg-group-remove-blacklist" type="checkbox">同时加入本群黑名单</label>
                        <div class="mg-pick-actions">
                          <button id="msg-group-members-remove" type="button" disabled>确定</button>
                          <button id="msg-group-members-cancel" type="button">取消</button>
                        </div>
                      </div>
                    </section>
                    <section id="msg-group-approval" class="msg-group-pane" aria-label="加群自动审批" hidden>
                      <div class="msg-group-tools"><span>本群审批策略</span><button class="msg-btn" id="msg-group-approval-refresh" type="button">刷新</button></div>
                      <p class="msg-approval-hint">机器人须为本群管理员，启用的策略才能生效。白名单人数为估算值。</p>
                      <div id="msg-group-approval-status" class="msg-group-status" role="status"></div>
                      <div class="msg-approval-card msg-approval-create">
                        <label>策略备注<input type="text" id="msg-group-approval-remark" placeholder="选填，最多 255 字" autocomplete="off" disabled></label>
                        <button class="msg-btn primary" id="msg-group-approval-create" type="button" data-approval-action="create" disabled>新建策略</button>
                      </div>
                      <div id="msg-group-approval-list"></div>
                    </section>
                    <section class="msg-group-pane" id="msg-group-blacklist" aria-label="群黑名单" hidden>
                      <div class="msg-group-status" id="msg-group-blacklist-status" role="status"></div><p class="msg-group-status">手动添加仅限已离群用户；在群成员可在移除时同时加入黑名单。</p>
                      <div class="msg-group-blacklist-add"><input id="msg-group-blacklist-openid" type="text" maxlength="128" placeholder="输入已离群成员的 OpenID" aria-label="黑名单成员 OpenID" disabled><button class="msg-btn" id="msg-group-blacklist-add" type="button" disabled>添加</button></div>
                      <div class="msg-group-tools"><label class="msg-group-select-all"><input id="msg-group-blacklist-all" type="checkbox">本页</label><span id="msg-group-blacklist-count">已选 0 / 20</span><button class="msg-btn" id="msg-group-blacklist-refresh" type="button">刷新</button></div><div id="msg-group-blacklist-list"></div>
                      <div class="msg-group-pagination"><button class="msg-btn" id="msg-group-blacklist-prev" type="button" disabled>上一页</button><span id="msg-group-blacklist-page">第 1 页 · 每页 20 人</span><button class="msg-btn" id="msg-group-blacklist-next" type="button" disabled>下一页</button></div>
                      <div class="msg-group-batch"><button class="msg-btn" id="msg-group-blacklist-remove" type="button" disabled>解除选中的黑名单</button></div>
                    </section>
                  </div>
                  <div class="msg-group-member-detail" id="msg-group-member-detail" role="region" aria-label="成员资料" hidden></div>
                </aside>
              </div>
            </div>
          </div>
          <div id="msg-group-announces" hidden>
            <section class="msg-announce-dialog" role="dialog" aria-modal="true" aria-labelledby="msg-announces-title msg-announces-name">
              <div class="msg-announce-head">
                <div><small id="msg-announces-title">群公告 · 北京时间</small><strong id="msg-announces-name"></strong></div>
                <button class="msg-btn" id="msg-group-announces-refresh" type="button">刷新</button>
                <button class="msg-group-close" id="msg-group-announces-close" type="button" aria-label="关闭群公告">×</button>
              </div>
              <div class="msg-group-body">
                <div class="msg-group-status" id="msg-group-announces-status" role="status"></div>
                <div id="msg-group-announces-list"></div>
                <button class="msg-btn" id="msg-group-announces-more" type="button" hidden>加载更多</button>
              </div>
            </section>
          </div>
          <div class="msg-clear-modal" id="msg-kick-modal" hidden>
            <div class="msg-clear-box" role="dialog" aria-modal="true" aria-labelledby="msg-kick-title" aria-describedby="msg-kick-question msg-kick-details">
              <div class="msg-clear-head"><h3 id="msg-kick-title">移出群成员</h3></div>
              <p class="msg-clear-target" id="msg-kick-question"></p>
              <p class="msg-clear-description" id="msg-kick-details">移出成功后，机器人会尝试撤回每位被移出成员在本群最近的 40 条消息。<strong id="msg-kick-blacklist" hidden>同时将所选成员加入本群黑名单。</strong></p>
              <div class="msg-clear-actions">
                <span></span><button class="msg-btn" id="msg-kick-cancel" type="button">取消</button>
                <button class="msg-btn msg-clear-confirm" id="msg-kick-confirm" type="button">确认移出</button>
              </div>
            </div>
          </div>
          <div class="msg-clear-modal" id="msg-clear-modal" hidden>
            <div class="msg-clear-box" role="dialog" aria-modal="true" aria-labelledby="msg-clear-title" aria-describedby="msg-clear-description" tabindex="-1">
              <div class="msg-clear-head">
                <svg class="msg-clear-symbol" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 0 1-8 8H8l-5 3 1.5-5.5A8.5 8.5 0 0 1 3 11a8 8 0 0 1 8-8h1a8 8 0 0 1 8 8Z"/><path d="M8 11h7"/></svg>
                <h3 id="msg-clear-title">清理聊天记录</h3>
                <button class="msg-clear-close" id="msg-clear-close" type="button" aria-label="关闭清理记录">×</button>
              </div>
              <p id="msg-clear-description" class="msg-clear-description">只清理本机保存的聊天记录，QQ 消息和网盘文件不受影响。预览后收到的新消息会保留。</p>
              <label class="msg-clear-field" for="msg-clear-scope">清理范围
                <select id="msg-clear-scope" aria-describedby="msg-clear-target">
                  <option value="chat">当前会话</option>
                  <option value="bot">当前机器人的全部会话</option>
                </select>
              </label>
              <p class="msg-clear-target" id="msg-clear-target"></p>
              <div class="msg-clear-preview" id="msg-clear-preview" role="status" aria-live="polite" aria-atomic="true">正在统计记录…</div>
              <div class="msg-clear-actions">
                <button class="msg-btn" id="msg-clear-preview-button" type="button">重新统计</button>
                <span></span>
                <button class="msg-btn" id="msg-clear-cancel" type="button">取消</button>
                <button class="msg-btn msg-clear-confirm" id="msg-clear-confirm" type="button" aria-describedby="msg-clear-preview" disabled>确认删除</button>
              </div>
            </div>
          </div>
          <div class="msg-clear-modal" id="msg-link-modal" hidden>
            <div class="msg-clear-box" role="dialog" aria-modal="true" aria-labelledby="msg-link-title" aria-describedby="msg-link-status">
              <div class="msg-clear-head">
                <h3 id="msg-link-title">打开外部链接</h3>
                <button class="msg-clear-close" id="msg-link-close" type="button" aria-label="关闭链接窗口">×</button>
              </div>
              <label id="msg-link-host" for="msg-link-url" dir="ltr"></label>
              <textarea id="msg-link-url" rows="3" dir="ltr" readonly spellcheck="false" aria-label="完整链接"></textarea>
              <p id="msg-link-status" role="status"></p>
              <button class="msg-btn primary" id="msg-link-copy" type="button">复制链接</button>
            </div>
          </div>
          <div class="msg-raw-modal" id="msg-raw-modal" hidden><div class="msg-raw-box" role="dialog" aria-modal="true" aria-labelledby="msg-raw-title" tabindex="-1"><div class="msg-raw-head"><strong id="msg-raw-title">消息原始数据</strong><div class="msg-raw-actions"><button class="msg-raw-copy" id="msg-raw-copy" type="button">复制</button><button id="msg-raw-close" type="button" aria-label="关闭原始数据">×</button></div></div><div class="msg-raw-content" id="msg-raw-content"></div></div></div>
          <div class="msg-remark-modal" id="msg-remark-modal" hidden><div class="msg-remark-box" role="dialog" aria-modal="true" aria-labelledby="msg-remark-title" tabindex="-1"><h3 id="msg-remark-title">群备注</h3><label for="msg-remark-name" style="display:block;font-size:11px;color:#999;margin-bottom:4px">备注名（显示在会话列表）</label><input id="msg-remark-name" maxlength="200" type="text" placeholder="输入群备注名" style="width:100%;height:34px;padding:0 9px;border:1px solid #e0e1e5;border-radius:8px;font-size:12px;margin-bottom:10px"><label for="msg-remark-qq" style="display:block;font-size:11px;color:#999;margin-bottom:4px">群号（用于显示群头像，可留空）</label><input id="msg-remark-qq" maxlength="12" inputmode="numeric" type="text" placeholder="输入群号" style="width:100%;height:34px;padding:0 9px;border:1px solid #e0e1e5;border-radius:8px;font-size:12px"><div class="msg-mute-actions"><button class="msg-btn" id="msg-remark-delete" type="button" style="color:#e64340;border-color:#f5c2c1;margin-right:auto">删除备注</button><button class="msg-btn" id="msg-remark-cancel" type="button">取消</button><button class="msg-btn primary" id="msg-remark-save" type="button">保存</button></div></div></div>
          <div class="msg-mute-modal" id="msg-mute-modal" hidden><div class="msg-mute-box" role="dialog" aria-modal="true" aria-labelledby="msg-mute-title" tabindex="-1"><h3 id="msg-mute-title">禁言成员</h3><div class="msg-mute-presets" id="msg-mute-presets"><button type="button" data-mute-min="10">10分钟</button><button type="button" data-mute-min="30" class="active">30分钟</button><button type="button" data-mute-min="60">1小时</button><button type="button" data-mute-min="1440">1天</button></div><input id="msg-mute-custom" type="number" min="1" max="30" step="1" placeholder="自定义天数（最多30天）" aria-label="自定义禁言天数，最多30天" style="width:100%;height:32px;padding:0 9px;border:1px solid var(--line);border-radius:8px;font-size:12px"><div class="msg-mute-actions"><button class="msg-btn" id="msg-mute-cancel" type="button">取消</button><button class="msg-btn primary" id="msg-mute-confirm" type="button">确认禁言</button></div></div></div>
        </section>
      </div>
    </main>
    <div class="msg-ctx" id="msg-ctx" hidden></div>
    <div class="msg-mention-picker" id="msg-mention-picker" role="listbox" aria-label="选择提及对象" hidden></div>
    <div class="msg-lightbox" id="msg-lightbox" role="dialog" aria-label="图片预览" aria-modal="true" hidden>
      <div class="msg-lightbox-inner">
        <img id="msg-lightbox-img" alt="图片预览" referrerpolicy="no-referrer">
        <div class="msg-lightbox-hint">点击图片或按 Esc 关闭 · 右键可复制/保存图片</div>
      </div>
      <button class="msg-lightbox-close" id="msg-lightbox-close" type="button" title="关闭">&times;</button>
    </div>
  </div>
  <div id="toast" class="toast" role="status"></div>
"""
脚本标签前缀 = """
  <script>"""
脚本标签后缀 = """</script>
</body>
</html>
"""
_控制台页面缓存: str | None = None


def 渲染控制台页面() -> str:
    global _控制台页面缓存
    if _控制台页面缓存 is None:
        _控制台页面缓存 = (
            页面头部前缀
            + 控制台样式
            + 新版外观样式
            + 工作台样式
            + 总览外观
            + 业务样式
            + 系统样式
            + 消息记录皮肤
            + 页面头部后缀
            + 页面主体
            + 脚本标签前缀
            + 系统脚本
            + 控制台脚本
            + 业务脚本
            + 脚本标签后缀
        )
    return _控制台页面缓存
