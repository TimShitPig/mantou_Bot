"""消息记录的日夜主题，与会话布局和交互样式分开维护。"""

消息记录皮肤 = """
    .msg-media-save-status { display:block; margin-top:4px; color:var(--muted); font-size:11px; }
    .msg-tag.member-removed { background:var(--danger-bg); color:var(--danger); }
    /* 与后台共用表面及控件色；气泡保留独立色值，手机 QQ 配色在下方覆盖。 */
    :root body.messages-workspace {
      --rail:var(--studio-soft);
      --msg-list-bg:var(--panel);
      --msg-list-fill:var(--msg-list-bg);
      --msg-head-bg:var(--panel);
      --msg-composer-bg:var(--panel);
      --msg-chat-active-bg:var(--primary-soft);
      --msg-surface:var(--raised);
      --msg-incoming-fill:var(--panel);
      --msg-bubble-line:var(--line);
      --msg-file-fill:var(--panel);
      --msg-file-line:var(--line);
      --msg-self-fill:#dceaff;
      --msg-self-bg:var(--msg-self-fill);
      --msg-self-ink:#172f5c;
      --msg-self-line:#bfd6fc;
      --msg-self-inset:#f1f6ff;
      --msg-self-inset-hover:#c8dfff;
      --msg-self-muted:#3b5681;
      --msg-self-link:var(--primary-dark);
      --msg-link-color:var(--primary-dark);
      --msg-link-hover:var(--primary);
      --msg-action-ink:var(--primary-dark);
      --msg-action-line:color-mix(in srgb,var(--primary) 34%,var(--line));
      --msg-scroll-track:var(--studio-soft);
      --msg-scroll-thumb:#b2c5e4;
      --msg-scroll-thumb-hover:#829bc1;
      --msg-control-ink:var(--muted);
      --msg-quote-line:color-mix(in srgb,var(--primary) 45%,var(--line));
      --msg-quote-fill:var(--raised);
      --msg-button-fill:var(--accent-fill);
      --msg-button-hover:var(--accent-hover);
      --msg-owner-fill:var(--studio-peach);
      --msg-owner-ink:var(--peach-ink);
      --msg-overlay:#16244066;
      --msg-document-light:#70c6ff;
      --msg-document-mid:#4486fa;
      --msg-document-dark:#345fe0;
      --msg-document-fold:#2549b7;
      --msg-document-lines:#ffffff;
      --shadow:var(--studio-float-shadow);
      background-color:var(--bg);
    }
    :root[data-theme="dark"] body.messages-workspace {
      --msg-self-fill:#26437a;
      --msg-self-ink:#eaf4ff;
      --msg-self-line:#365796;
      --msg-self-inset:#2d508b;
      --msg-self-inset-hover:#355e9c;
      --msg-self-muted:#bbd5fb;
      --msg-self-link:#c4e4ff;
      --msg-scroll-thumb:#445f87;
      --msg-scroll-thumb-hover:#829bc1;
      --msg-overlay:#070e20ad;
      --msg-document-light:#86c4ff;
      --msg-document-mid:#5293f8;
      --msg-document-dark:#4075ef;
      --msg-document-fold:#274bad;
      --msg-document-lines:#eff5ff;
    }

    /* 仅覆盖硬编码的旧色值；布局尺寸、字体和可见性由消息工作区样式负责。 */
    :root body.messages-workspace .chat-list-panel { background:var(--msg-list-fill); }
    :root body.messages-workspace .msg-head { background:var(--msg-head-bg); }
    :root body.messages-workspace .msg-composer { background:var(--msg-composer-bg); }
    :root body.messages-workspace .msg-bubble,
    :root body.messages-workspace .msg-file-card { box-shadow:none; }
    :root body.messages-workspace ::selection { background:var(--primary-soft); color:var(--ink); }
    :root body.messages-workspace input,
    :root body.messages-workspace textarea,
    :root body.messages-workspace .msg-editor { caret-color:var(--primary); }
    :root[data-theme] body.messages-workspace .msg-tool-btn,
    :root[data-theme] body.messages-workspace .msg-file-action { color:var(--msg-control-ink); }
    :root[data-theme] body.messages-workspace .msg-tool-btn:hover,
    :root[data-theme] body.messages-workspace .msg-file-action:hover { color:var(--primary-dark); }
    :root body.messages-workspace .msg-chat-avatar,
    :root body.messages-workspace .msg-avatar { background:var(--letter-bg,var(--primary-soft)); color:var(--letter-ink,var(--primary-dark)); }
    :root body.messages-workspace .msg-chat-avatar .avatar-letter,
    :root body.messages-workspace .msg-avatar .avatar-letter { color:var(--letter-ink,var(--primary-dark)); }
    :root body.messages-workspace .msg-chat.removed .msg-chat-sub { color:var(--danger); }
    :root body.messages-workspace .msg-chats { scrollbar-color:var(--msg-scroll-thumb) var(--msg-scroll-track); }
    :root body.messages-workspace .msg-list-resizer::before,
    :root body.messages-workspace .msg-composer-resizer::before { background:var(--msg-scroll-thumb); }

    :root body.messages-workspace .msg-bubble-quote {
      border-left-color:var(--msg-quote-line);
      background:var(--msg-quote-fill);
      color:var(--muted);
    }
    :root body.messages-workspace .msg-quote-jump:hover { background:var(--hover); }
    :root body.messages-workspace .msg-row.self .msg-bubble .msg-quote-jump:hover { background:var(--msg-self-inset-hover); }
    :root body.messages-workspace .msg-mention-chip,
    :root body.messages-workspace .msg-group-role {
      background:var(--primary-soft);
      color:var(--primary-dark);
    }
    :root body.messages-workspace .msg-mention-marker,
    :root body.messages-workspace .composer-mention { color:var(--primary-dark); }
    :root body.messages-workspace .msg-row.self .msg-mention-chip { background:var(--msg-self-inset); color:var(--msg-self-link); }
    :root body.messages-workspace .msg-row.self .msg-mention-marker { color:var(--msg-self-link); }
    :root body.messages-workspace .msg-tag.role.owner { background:var(--msg-owner-fill); color:var(--msg-owner-ink); }
    :root body.messages-workspace .msg-file-card:hover { background:var(--hover); }
    :root body.messages-workspace .msg-row.self .msg-file-card { background:var(--msg-self-inset); }
    :root body.messages-workspace .msg-row.self .msg-file-card:hover { background:var(--msg-self-inset-hover); }
    :root body.messages-workspace .msg-file-info small { color:var(--muted); }
    :root body.messages-workspace .msg-row.self .msg-file-info small { color:var(--msg-self-muted); }
    :root body.messages-workspace .msg-row.self .msg-file-action { color:var(--msg-self-link); }
    :root body.messages-workspace .msg-attachment-icon { background:var(--primary-soft); color:var(--primary-dark); }
    :root body.messages-workspace #msg-document-fill stop:nth-child(1) { stop-color:var(--msg-document-light); }
    :root body.messages-workspace #msg-document-fill stop:nth-child(2) { stop-color:var(--msg-document-mid); }
    :root body.messages-workspace #msg-document-fill stop:nth-child(3) { stop-color:var(--msg-document-dark); }

    :root body.messages-workspace #msg-send {
      background:var(--msg-button-fill);
      border-color:var(--accent-fill);
      color:#fff;
      box-shadow:none;
    }
    :root body.messages-workspace #msg-send:not(:disabled):hover { background:var(--msg-button-hover); border-color:var(--accent-hover); }
    :root body.messages-workspace .msg-new-messages,
    :root body.messages-workspace .msg-new-messages:hover,
    :root body.messages-workspace .msg-mention-picker,
    :root body.messages-workspace .msg-ctx,
    :root body.messages-workspace .msg-head-menu-panel { box-shadow:var(--shadow); }
    :root body.messages-workspace .msg-group-member-detail { border-color:var(--line); }
    :root body.messages-workspace .msg-ctx-sep { background:var(--line); }
    :root body.messages-workspace .msg-composer-tabs button.active,
    :root body.messages-workspace .msg-mute-presets button.active { border-color:var(--primary); }
    :root body.messages-workspace .msg-multi-bar { border-bottom-color:var(--line); }
    :root body.messages-workspace .msg-btn.primary { background:var(--accent-fill); }
    :root body.messages-workspace .msg-panel,
    :root body.messages-workspace .msg-list-head,
    :root body.messages-workspace .msg-head { border-color:var(--line); }
    :root body.messages-workspace .msg-ctx-item.danger:hover { background:var(--danger-bg); }
    :root body.messages-workspace .msg-raw-modal,
    :root body.messages-workspace .msg-mute-modal,
    :root body.messages-workspace .msg-remark-modal,
    :root body.messages-workspace .msg-clear-modal,
    :root body.messages-workspace .msg-group-mask { background:var(--msg-overlay); }
    :root body.messages-workspace .msg-raw-box,
    :root body.messages-workspace .msg-mute-box,
    :root body.messages-workspace .msg-remark-box,
    :root body.messages-workspace .msg-clear-box,
    :root body.messages-workspace .msg-group-drawer { box-shadow:var(--shadow); }

    /* 联系人和群成员共用首字占位色，头像加载后覆盖占位。 */
    .messages-workspace :is(.msg-chat-avatar,.msg-avatar):has(.avatar-letter[data-tone="1"]) {
      --letter-bg:var(--peach); --letter-ink:var(--peach-ink);
    }
    .messages-workspace :is(.msg-chat-avatar,.msg-avatar):has(.avatar-letter[data-tone="2"]) {
      --letter-bg:var(--mint); --letter-ink:var(--mint-ink);
    }
    .messages-workspace :is(.msg-chat-avatar,.msg-avatar):has(.avatar-letter[data-tone="3"]) {
      --letter-bg:var(--iris-bg); --letter-ink:var(--iris-ink);
    }
    .messages-workspace .msg-chat:not(.active,.pinned,.removed) .msg-chat-main { position:relative; }
    .messages-workspace .msg-chat:not(.active,.pinned,.removed) .msg-chat-main::after {
      content:""; position:absolute; bottom:-9px; left:0; right:2px; height:1px; background:var(--line); opacity:.6;
    }
    .messages-workspace .msg-group-drawer-head,.messages-workspace .msg-announce-head { background:var(--panel); }
    .messages-workspace #msg-group-settings .msg-group-summary {
      position:relative; padding:20px 16px; gap:14px; margin-bottom:14px; border:none;
      background:linear-gradient(103deg,#14356fe6,#164ba4c4 65%,#3461ad70),
        url("./horizons.webp") center 14%/100% auto; color:#fff; border-radius:18px;
    }
    #msg-group-settings #msg-group-home .msg-group-summary strong { color:#fff; font-size:18px; font-weight:650; }
    #msg-group-settings #msg-group-home .msg-group-summary small { color:#f2f7ff; background:#061b4d88; padding:3px 7px; }
    #msg-group-settings .msg-group-summary .msg-chat-avatar { width:56px; height:56px; box-shadow:0 0 0 2px #ffffff85; }
    #msg-group-settings .msg-group-summary .msg-chat-avatar .avatar-letter { font-size:20px; }
    #msg-group-settings .msg-group-drawer .mg-card { border-radius:16px; }
    #msg-group-home #msg-group-grid .msg-avatar { background:var(--letter-bg,var(--primary-soft)); }
    #msg-group-home button.mg-row:hover { color:var(--primary-dark); }
    #msg-group-home .mg-row#msg-group-clear { color:var(--danger); }
    #msg-group-settings .msg-group-close:is(:hover,:focus-visible) { color:var(--primary-dark); background:var(--primary-soft); }
    #msg-group-settings .msg-group-drawer-head .msg-group-close { min-width:36px; min-height:36px; }
    /* 会话头像、选中行和通知在窄屏与桌面保持一致。 */
    :root body.messages-workspace {
      --msg-current-bg:linear-gradient(114deg,#2657d9,#3c64e8 72%,#5369df);
      --msg-notice-fill:color-mix(in srgb,var(--panel) 93%,transparent);
      --msg-notice-ink:var(--ink);
      --msg-notice-line:color-mix(in srgb,var(--primary) 16%,var(--panel));
    }
    :root[data-theme="dark"] body.messages-workspace {
      --msg-current-bg:linear-gradient(114deg,#254899,#3353b3 72%,#4655af);
      --msg-notice-fill:color-mix(in srgb,var(--raised) 94%,transparent);
      --msg-notice-line:color-mix(in srgb,var(--primary) 24%,var(--panel));
    }
    :root body.messages-workspace .msg-chat {
      border-block:2px solid transparent; border-radius:15px; background-clip:padding-box;
    }
    :root body.messages-workspace .msg-chat.pinned:not(.active) {
      background:color-mix(in srgb,var(--primary-soft) 54%,var(--panel)) padding-box;
    }
    :root body.messages-workspace .msg-chat.pinned:not(.active):hover { background:var(--hover) padding-box; }
    :root body.messages-workspace .msg-chat.pinned::after {
      content:""; position:absolute; left:43px; top:36px; z-index:1; pointer-events:none;
      width:15px; height:15px; border-radius:50%; box-shadow:0 0 0 1.5px var(--panel);
      background:#ffce5c url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='%23744810' transform='rotate(35 12 12)' d='M6 3h12v3h-2v5l3 3v2h-6l-1 6-1-6H5v-2l3-3V6H6z'/%3E%3C/svg%3E") center/12px no-repeat;
    }
    :root body.messages-workspace .msg-chat.active,
    :root body.messages-workspace .msg-chat.pinned.active {
      background:var(--msg-current-bg) padding-box;
      box-shadow:0 4px 10px -5px #173d9775;
    }
    :root body.messages-workspace .msg-chat.active .msg-chat-top strong { color:white !important; }
    :root body.messages-workspace .msg-chat.active :is(.msg-chat-top small,.msg-chat-sub) { color:#f3f7ff; }
    :root body.messages-workspace .msg-chat.active .msg-chat-avatar { box-shadow:0 0 0 2px #ffffffa1; }
    :root body.messages-workspace .msg-chat-badge { min-width:19px; height:19px; line-height:19px; background:#ed3f5b; font-variant-numeric:tabular-nums; }
    :root body.messages-workspace .msg-chat-top small { font-variant-numeric:tabular-nums; }
    .messages-workspace :is(.msg-list-collapse,.msg-composer-toggle)[aria-expanded="false"] svg { transform:rotate(180deg); }
    :root body.messages-workspace .msg-head-avatar { box-shadow:0 0 0 2px var(--panel),0 0 0 3px var(--line); }
    :root body.messages-workspace .msg-head-name:not(:disabled)::after {
      content:""; display:inline-block; width:.32em; height:.32em; vertical-align:.19em;
      margin-inline:.48em .2em; border:solid var(--muted); border-width:0 1.8px 1.8px 0; transform:rotate(-45deg);
    }
    :root body.messages-workspace .msg-system-notice {
      background:var(--msg-notice-fill); color:var(--msg-notice-ink);
      border:1px solid var(--msg-notice-line); box-shadow:0 2px 6px #193a7409;
      font-size:var(--chat-note,14px);
    }
    :root body.messages-workspace .msg-system-icon { color:var(--muted); background:var(--raised); }
    :root body.messages-workspace .msg-system-icon.joined { color:var(--primary-dark); background:var(--primary-soft); }
    :root body.messages-workspace .msg-system-time {
      font-size:.91em; color:var(--muted); border-left:1px solid var(--line); line-height:1.35;
    }
    :root body.messages-workspace .msg-system-name { font-weight:650; color:var(--primary-dark); margin-right:.28em; }
    :root body.messages-workspace .msg-day { color:var(--muted); font-size:13px; font-weight:550; font-variant-numeric:tabular-nums; }
    :root body.messages-workspace .msg-day > span { display:inline-block; padding:4px 13px; border-radius:16px; background:var(--msg-notice-fill); }
    @media (min-width:761px) {
      :root body.messages-workspace {
        --mail-glaze:#edf5ffdb;
        --mail-empty:#eaf4ff6b;
        --msg-bubble-line:#d5e2f0;
        --msg-ink:#395171;
      }
      :root[data-theme="dark"] body.messages-workspace {
        --mail-glaze:#0d1b35d9;
        --mail-empty:#06133480;
        --msg-bubble-line:var(--line);
        --msg-ink:#c2d4ec;
      }
      :root body.messages-workspace { --chat-text:clamp(17px,.8rem,22px); --chat-note:clamp(14px,.68rem,17px); }
      :root body.messages-workspace .msg-head {
        background:linear-gradient(112deg,var(--msg-head-bg) 25%,color-mix(in srgb,var(--primary-soft) 52%,var(--panel)),var(--panel));
      }
      :root body.messages-workspace .msg-head-name { font-size:clamp(20px,.98rem,27px); font-weight:700; }
      :root body.messages-workspace .msg-head-sub { font-size:var(--chat-note); }
      :root body.messages-workspace .msg-head-menu-toggle { color:var(--primary-dark); background:var(--raised); border-radius:13px; width:42px; height:42px; }
      :root body.messages-workspace .msg-recall-filter {
        min-height:42px; border-radius:13px; padding-inline:14px; font-size:var(--chat-note); font-weight:600;
      }
      :root body.messages-workspace .msg-chat { gap:9px; padding-inline:9px 7px; }
      :root body.messages-workspace .msg-chat-top { gap:4px; }
      :root body.messages-workspace .msg-chat-top strong { font-size:clamp(16px,.74rem,18px); font-weight:650; }
      :root body.messages-workspace .msg-chat-top small { font-size:13px; }
      :root body.messages-workspace .msg-chat-sub { font-size:clamp(14px,.65rem,15px); }
      :root body.messages-workspace .msg-chat-avatar .avatar-letter { font-size:16px; }
      :root body.messages-workspace .msg-filter { background:var(--raised); border-radius:14px; }
      :root body.messages-workspace .msg-filter button { font-weight:600; min-height:34px; }
      :root body.messages-workspace .msg-filter button.active { color:#fff; background:var(--msg-current-bg); box-shadow:0 3px 6px #264eac25; }
      :root body.messages-workspace .msg-list-collapse { opacity:1; color:var(--muted); }
      :root body.messages-workspace .msg-body-wrap { container-type:size; }
      :root body.messages-workspace .msg-body {
        --glaze:var(--mail-glaze);
        background:linear-gradient(var(--glaze),var(--glaze)),url("./horizons.webp") center top/max(100%,184cqh) auto no-repeat,var(--msg-surface);
      }
      :root[data-theme="dark"] body.messages-workspace .msg-body { background-position:center bottom; }
      :root body.messages-workspace #msg-body:has(> .msg-choose-chat:only-child) {
        --glaze:var(--mail-empty); display:grid;
      }
      .messages-workspace #msg-body > .msg-choose-chat:only-child {
        position:relative; transform:translateY(min(14cqh,96px)); margin:auto;
        font-size:var(--chat-text); font-weight:650; color:var(--primary-dark); padding:14px 24px;
        background:var(--glass); box-shadow:0 6px 26px #19377427; border-radius:32px;
      }
      .messages-workspace #msg-body > .msg-choose-chat:only-child::before {
        content:""; position:absolute; left:50%; transform:translateX(-50%); bottom:calc(100% + 12px);
        height:min(36cqh,254px); width:clamp(128px,47cqw,310px);
        background:url("./bun.webp") center bottom/contain no-repeat;
        filter:drop-shadow(0 12px 11px #18376c52);
      }
      :root body.messages-workspace .msg-bubble {
        padding:.6em .88em; border-radius:6px 18px 18px 18px; font-size:var(--chat-text); line-height:1.55; font-weight:450;
      }
      :root body.messages-workspace .msg-row.self .msg-bubble:where(:not(:has(> .msg-file-card))) {
        border-radius:18px 6px 18px 18px; background:linear-gradient(115deg,var(--msg-self-fill),color-mix(in srgb,var(--msg-self-fill) 78%,var(--sky-end)));
      }
      :root body.messages-workspace :is(.msg-bubble:not(:has(> .msg-file-card)),.msg-file-card) { box-shadow:0 2px 6px #1330590e; }
      :root body.messages-workspace .msg-bubble > .msg-file-card { border-radius:16px; }
      :root body.messages-workspace .msg-bubble-name { color:var(--msg-ink); font-size:var(--chat-note); font-weight:550; }
      :root body.messages-workspace #msg-editor { font-size:var(--chat-text); }
      :root body.messages-workspace .msg-file-info strong { font-size:clamp(15px,.72rem,19px); }
      :root body.messages-workspace .msg-file-info small { font-size:var(--chat-note); }
      :root body.messages-workspace .msg-file-card { max-width:min(100%,max(290px,15rem)); }
      :root body.messages-workspace .msg-composer:focus-within { border-top-color:var(--msg-action-line); }
      :root body.messages-workspace .msg-shell:not(.msg-composer-compact) .msg-tool-btn {
        width:33px; height:32px; border-radius:10px; color:var(--primary-dark); background:var(--raised);
      }
      :root body.messages-workspace .msg-shell:not(.msg-composer-compact) .msg-tool-btn:hover { background:var(--primary-soft); }
      :root body.messages-workspace .msg-composer-toggle { opacity:1; color:var(--muted); }
      :root body.messages-workspace #msg-send {
        min-width:100px; border-radius:12px; display:inline-flex; justify-content:center; gap:8px;
        align-items:center; font-size:clamp(15px,.73rem,19px);
      }
      :root body.messages-workspace #msg-send:not(:disabled) {
        background:var(--msg-current-bg); border:0; box-shadow:0 4px 10px -4px #2357c657;
      }
      :root body.messages-workspace #msg-send:not(:disabled):hover { background:var(--msg-button-hover); }
      :root body.messages-workspace #msg-send::before {
        content:""; width:17px; height:16px; background:currentColor;
        clip-path:polygon(0 39%,100% 0,74% 100%,45% 66%,33% 87%,33% 60%,78% 20%,25% 53%);
      }
      #msg-group-rail:not([hidden]) { background:var(--panel); }
      #msg-group-rail #msg-rail-announces {
        margin:14px 13px 2px; padding:14px; border:1px solid var(--msg-notice-line);
        background:linear-gradient(135deg,var(--primary-soft),color-mix(in srgb,var(--sky-end) 55%,var(--panel))); border-radius:17px;
      }
      #msg-group-rail #msg-rail-announces:hover { border-color:var(--msg-action-line); }
      #msg-group-rail #msg-rail-announces .mgr-head { justify-content:flex-start; color:var(--primary-dark); font-size:var(--chat-note); font-weight:700; }
      #msg-group-rail .mgr-head svg:last-child { margin-left:auto; }
      #msg-group-rail #msg-rail-preview { margin-top:8px; color:var(--ink); font-size:var(--chat-note); line-height:1.65; }
      #msg-rail-tools { margin:11px 14px 7px 18px; font-size:var(--chat-note); font-weight:650; }
      #msg-group-rail #msg-rail-count { border-radius:8px; padding:2px 8px; color:var(--primary-dark); background:var(--primary-soft); font-size:12px; }
      #msg-group-rail #msg-rail-list .mg-person { padding:6px 10px; gap:9px; font-size:var(--chat-note); color:var(--ink); }
      #msg-group-rail .mg-person .msg-avatar { width:32px; height:32px; }
      #msg-group-rail :is(.mg-rank,.mg-bot),#msg-group-members :is(.mg-rank,.mg-bot) { font-size:clamp(12px,.56rem,14px); }
      :root body.messages-workspace .msg-avatar .avatar-letter { font-size:14px; }
      :root body.messages-workspace .msg-tag { font-size:clamp(12px,.56rem,14px); line-height:1.45; }
    }
    @media (max-width:760px) {
      #msg-group-settings .msg-group-drawer-head .msg-group-close { width:44px; height:44px; }
      :root body.messages-workspace .msg-list-collapse {
        opacity:1; background:var(--raised); border-radius:12px; color:var(--primary-dark);
      }
      :root body.messages-workspace .msg-list-head { padding:8px 12px; }
      :root body.messages-workspace .msg-filter button { min-height:44px; }
      :root body.messages-workspace #msg-chat-list-panel { border-radius:18px; }
    }

    /* 手机聊天采用 QQ 紧凑顶栏、输入行与底部附件工具。 */
    @media (max-width:760px) {
      :root body.messages-workspace.msg-mobile-chat-view {
        --msg-head-bg:#f1f1f3;
        --msg-surface:#f1f1f3;
        --msg-composer-bg:#f7f7f8;
        --msg-incoming-fill:#ffffff;
        --msg-bubble-line:transparent;
        --msg-self-fill:#ffffff;
        --msg-self-bg:#ffffff;
        --msg-self-ink:#25262b;
        --msg-self-line:transparent;
        --msg-self-inset:#f2f3f6;
        --msg-self-inset-hover:#e8edf4;
        --msg-self-muted:#686c74;
        --msg-self-link:#245889;
        --msg-file-fill:#ffffff;
        --msg-file-line:#e5e6e9;
        --msg-control-ink:#3e4148;
        --msg-button-fill:#0872df;
        --msg-button-hover:#0063cb;
        --msg-link-color:#245889;
        --msg-link-hover:#164d80;
        --msg-action-ink:#245889;
        --msg-action-line:#86abc9;
        --msg-mobile-input:#ffffff;
      }
      :root[data-theme="dark"] body.messages-workspace.msg-mobile-chat-view {
        --msg-head-bg:#202125;
        --msg-surface:#18191d;
        --msg-composer-bg:#202125;
        --msg-incoming-fill:#2b2c32;
        --msg-self-fill:#29394d;
        --msg-self-bg:#29394d;
        --msg-self-ink:#f0f2f5;
        --msg-self-inset:#263344;
        --msg-self-inset-hover:#33455a;
        --msg-self-muted:#b8c6d9;
        --msg-self-link:#a8d1ff;
        --msg-file-fill:#2b2c32;
        --msg-file-line:#3d3f47;
        --msg-control-ink:#d0d2da;
        --msg-button-fill:#0872df;
        --msg-button-hover:#0063cb;
        --msg-link-color:#9bc8ff;
        --msg-link-hover:#c1ddff;
        --msg-action-ink:#9bc8ff;
        --msg-action-line:#607c9a;
        --msg-mobile-input:#2b2c32;
      }
      :root body.messages-workspace .msg-head {
        min-height:56px; height:56px; padding:4px 10px 4px 4px; gap:4px;
        border-bottom:0;
      }
      :root body.messages-workspace .msg-head-name { font-size:17px; line-height:1.35; }
      :root body.messages-workspace .msg-head-name:not(:disabled)::after { display:none; }
      :root body.messages-workspace .msg-chat-top strong { font-size:16px; font-weight:600; }
      :root body.messages-workspace .msg-head-sub { font-size:12px; line-height:1.35; }
      :root body.messages-workspace .msg-mobile-back,
      :root body.messages-workspace .msg-head-menu-toggle { width:44px; height:44px; min-width:44px; color:var(--ink); }
      :root body.messages-workspace .msg-mobile-back { font-size:34px; }
      :root body.messages-workspace .msg-system-notice { border-color:var(--line); background:var(--msg-incoming-fill); font-size:13px; }
      :root body.messages-workspace .msg-system-time { font-size:12px; }
      :root body.messages-workspace .msg-day > span { background:transparent; }
      :root body.messages-workspace .msg-chat-sub { font-size:14px; }
      :root body.messages-workspace .msg-recall-filter { font-size:12px; padding-inline:7px; }
      :root body.messages-workspace .msg-tag { font-size:11px; }
      :root body.messages-workspace .msg-head-menu-toggle:not([aria-haspopup="dialog"]) span {
        position:relative; width:20px; height:16px; border-block:2px solid currentColor; font-size:0;
      }
      :root body.messages-workspace .msg-head-menu-toggle:not([aria-haspopup="dialog"]) span::before {
        position:absolute; top:5px; left:0; width:100%; height:2px; background:currentColor; content:"";
      }
      :root body.messages-workspace .msg-body { padding:16px 12px 8px; }
      :root body.messages-workspace .msg-bubble { font-size:16px; font-weight:400; line-height:1.5; border-radius:12px; }
      :root body.messages-workspace .msg-row.self .msg-bubble { border-radius:12px; }
      :root body.messages-workspace .msg-bubble-name { font-size:12px; line-height:1.4; }
      :root body.messages-workspace .msg-composer,
      :root body.messages-workspace .msg-shell.msg-composer-compact .msg-composer {
        display:grid; grid-template-columns:minmax(0,1fr) 68px;
        grid-template-rows:auto minmax(44px,auto) 44px; gap:6px 10px;
        height:auto !important; min-height:112px; max-height:52%;
        padding:8px 12px max(8px,env(safe-area-inset-bottom)); border-top:0; overflow:auto;
      }
      :root body.messages-workspace .msg-composer > .msg-extra { grid-column:1 / -1; grid-row:1; }
      :root body.messages-workspace .msg-input-box,
      :root body.messages-workspace .msg-shell.msg-composer-compact .msg-input-box {
        grid-column:1; grid-row:2; align-self:end; min-height:44px; max-height:24dvh;
        border:0; border-radius:12px; background:var(--msg-mobile-input); overflow:auto;
      }
      :root body.messages-workspace .msg-editor,
      :root body.messages-workspace .msg-editor:focus,
      :root body.messages-workspace .msg-shell.msg-composer-compact .msg-editor {
        min-height:44px; padding:10px 12px; font-size:16px; line-height:1.5; background:transparent;
      }
      :root body.messages-workspace .msg-composer-topbar,
      :root body.messages-workspace .msg-shell.msg-composer-compact .msg-composer-topbar {
        grid-column:1 / -1; grid-row:3; top:0; min-height:44px; margin:0; gap:12px; justify-content:space-between;
      }
      :root body.messages-workspace .msg-tool-btn,
      :root body.messages-workspace .msg-shell.msg-composer-compact .msg-tool-btn {
        width:44px; height:44px; padding:8px; border-radius:10px;
      }
      :root body.messages-workspace .msg-tool-btn svg,
      :root body.messages-workspace .msg-shell.msg-composer-compact .msg-tool-btn svg { width:26px; height:26px; }
      :root body.messages-workspace .msg-composer-toggle { width:44px; height:44px; margin:0; opacity:1; }
      :root body.messages-workspace .msg-toolbar,
      :root body.messages-workspace .msg-shell.msg-composer-compact .msg-toolbar { display:contents; }
      :root body.messages-workspace #msg-send,
      :root body.messages-workspace .msg-shell.msg-composer-compact #msg-send {
        grid-column:2; grid-row:2; align-self:end; min-width:68px; min-height:44px;
        padding:8px 12px; border:0; border-radius:12px; font-size:16px; font-weight:500;
      }
      :root body.messages-workspace .msg-shell.msg-composer-collapsed .msg-composer {
        display:flex; min-height:52px; max-height:52px; padding:4px 12px;
      }
      :root body.messages-workspace .msg-shell.msg-composer-collapsed .msg-composer-topbar { min-height:44px; }
    }
"""
