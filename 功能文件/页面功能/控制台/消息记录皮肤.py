"""消息记录的日夜主题，与会话布局和交互样式分开维护。"""

消息记录皮肤 = """
    .messages-workspace .msg-empty.msg-load-error {
      display:flex; flex-direction:column; align-items:center; justify-content:center;
      gap:12px; padding:20px 12px; color:var(--ink); font-size:14px; line-height:1.55;
    }
    .messages-workspace .msg-body .msg-load-error {
      margin:clamp(12px,5vh,52px) auto 8px; max-width:min(300px,94%); border:1px solid var(--line);
      border-radius:20px; background:var(--panel); box-shadow:0 8px 25px #173c7714;
    }
    .messages-workspace .msg-body .msg-load-error::before {
      content:""; width:56px; height:48px; background:url("./mantou.svg") center/contain no-repeat;
    }
    .messages-workspace .msg-load-retry {
      min-height:40px; padding:8px 20px; border:0; border-radius:12px; cursor:pointer;
      background:var(--msg-button-fill); color:white; font:inherit; font-weight:650;
      box-shadow:0 5px 12px -5px #1c48bf85;
    }
    .messages-workspace .msg-load-retry:not(:disabled):hover { background:var(--msg-button-hover); }
    .messages-workspace .msg-load-retry:disabled { opacity:.7; cursor:wait; }
    .messages-workspace .msg-load-retry:focus-visible { outline:2px solid var(--primary); outline-offset:3px; }
    .msg-media-save-status { display:block; margin-top:4px; color:var(--muted); font-size:11px; }
    .msg-tag.member-removed { background:var(--danger-bg); color:var(--danger); }
    /* 与后台共用表面及控件色；气泡保留独立色值，手机 QQ 配色在下方覆盖。 */
    :root body.messages-workspace {
      --rail:var(--studio-soft);
      --msg-list-bg:var(--sheet);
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
    /* 只在面板上模糊一次。虚拟会话行、聊天气泡、文件与图片沿用清晰的前景样式。 */
    :root body.messages-workspace .chat-list-panel {
      background:var(--msg-list-fill); --muted:var(--glass-muted);
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    :root body.messages-workspace:not(.msg-mobile-chat-view) .msg-shell { background:none; }
    :root body.messages-workspace .msg-head { background:var(--msg-head-bg); }
    :root body.messages-workspace .msg-bubble,
    :root body.messages-workspace .msg-file-card { box-shadow:none; }
    :root body.messages-workspace ::selection { background:var(--primary-soft); color:var(--ink); }
    :root body.messages-workspace input,
    :root body.messages-workspace textarea,
    :root body.messages-workspace .msg-editor { caret-color:var(--primary); }
    :root[data-theme] body.messages-workspace .msg-file-action { color:var(--msg-control-ink); }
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
    .messages-workspace .msg-download-info > :nth-child(odd),.messages-workspace .msg-download-for { color:var(--msg-self-muted); }
    .messages-workspace .msg-download-done { border-color:var(--msg-self-line); color:#13735d; }
    :root[data-theme="dark"] .messages-workspace .msg-download-done { color:#7be5c5; }
    :root body.messages-workspace .msg-download-bubble .msg-inline-keyboard-link {
      background:var(--msg-self-inset); border-color:var(--msg-self-line); color:var(--msg-self-link);
    }
    :root body.messages-workspace .msg-download-bubble .msg-inline-keyboard-link:hover {
      background:var(--msg-self-inset-hover); border-color:var(--msg-self-link);
    }
    :root body.messages-workspace .msg-tag.role.owner { background:var(--msg-owner-fill); color:var(--msg-owner-ink); }
    :root body.messages-workspace .msg-file-card:hover { background:var(--hover); }
    :root body.messages-workspace .msg-row.self .msg-file-card { background:var(--msg-self-inset); }
    :root body.messages-workspace .msg-row.self .msg-file-card:hover { background:var(--msg-self-inset-hover); }
    :root body.messages-workspace .msg-file-info small { color:var(--muted); }
    :root body.messages-workspace .msg-row.self .msg-file-info small { color:var(--msg-self-muted); }
    :root body.messages-workspace .msg-row.self .msg-file-action { color:var(--msg-self-link); }
    :root body.messages-workspace .msg-attachment-icon { color:var(--peach-ink); background:var(--peach); }
    :root body.messages-workspace .msg-attachment-icon.video { color:var(--iris-ink); background:var(--iris-bg); }
    :root body.messages-workspace #msg-document-fill stop:nth-child(1) { stop-color:var(--msg-document-light); }
    :root body.messages-workspace #msg-document-fill stop:nth-child(2) { stop-color:var(--msg-document-mid); }
    :root body.messages-workspace #msg-document-fill stop:nth-child(3) { stop-color:var(--msg-document-dark); }

    /* 附件和发送按钮使用同一套控件。装饰独立于可编辑正文。 */
    .messages-workspace .msg-editor, .messages-workspace .msg-editor:focus {
      background:transparent; color:var(--ink); outline:0; box-shadow:none;
      scrollbar-color:var(--msg-scroll-thumb) transparent;
    }
    .messages-workspace .msg-editor[data-empty]::before { color:var(--muted); }
    .messages-workspace .msg-paper-plane::after { background:url("./bun.webp") center/contain no-repeat; }
    .messages-workspace .msg-input-box.drag-over {
      outline:2px dashed var(--primary); outline-offset:-2px; background:var(--primary-soft);
    }
    .messages-workspace .msg-input-box.drag-over .msg-paper-plane { opacity:0; }
    .messages-workspace .msg-draft .msg-tool-btn {
      --tool-ink:var(--primary-dark); --tool-wash:var(--primary-soft);
      color:var(--tool-ink); background:color-mix(in srgb,var(--tool-wash) 76%,var(--panel));
    }
    .messages-workspace #msg-video-pick { --tool-ink:var(--iris-ink); --tool-wash:var(--iris-bg); }
    .messages-workspace #msg-file-pick { --tool-ink:var(--peach-ink); --tool-wash:var(--peach); }
    .messages-workspace .msg-draft .msg-tool-btn:hover {
      background:var(--tool-wash); box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--tool-ink) 24%,transparent);
    }
    .messages-workspace .msg-draft .msg-composer-toggle { color:var(--muted); background:var(--raised); }
    .messages-workspace .msg-composer-collapsed .msg-composer-toggle {
      background:var(--panel); box-shadow:0 2px 9px #152e5b1f; color:var(--primary-dark);
    }
    .messages-workspace .msg-draft .msg-composer-toggle:hover { color:var(--primary-dark); background:var(--primary-soft); }
    :root body.messages-workspace #msg-send {
      color:#fff; background:var(--msg-button-fill); box-shadow:0 5px 12px -5px #1c48bf85,inset 0 1px #ffffff38;
    }
    :root body.messages-workspace #msg-send:not(:disabled):hover { background:var(--msg-button-hover); }
    .messages-workspace .msg-draft button:focus-visible {
      outline:2px solid var(--primary); outline-offset:2px;
    }
    @media (prefers-reduced-motion:no-preference) {
      .messages-workspace .msg-draft, .messages-workspace .msg-input-box {
        transition:border-color .15s,box-shadow .15s;
      }
      .messages-workspace .msg-draft button { transition:background-color .15s,box-shadow .15s,transform .15s; }
      .messages-workspace .msg-draft button:active { transform:scale(.96); }
      .messages-workspace #msg-send svg { transition:transform .18s; }
      .messages-workspace #msg-send:hover svg { transform:translate(2px,-2px); }
    }
    :root body.messages-workspace .msg-new-messages,
    :root body.messages-workspace .msg-new-messages:hover { box-shadow:var(--shadow); }
    :root body.messages-workspace :is(.msg-mention-picker,.msg-ctx,.msg-head-menu-panel) {
      background:var(--sheet); border-color:var(--glass-edge); box-shadow:var(--glass-shadow);
      -webkit-backdrop-filter:var(--glass-overlay-filter); backdrop-filter:var(--glass-overlay-filter);
    }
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
    :root body.messages-workspace :is(.msg-raw-box,.msg-mute-box,.msg-remark-box,.msg-clear-box),
    #msg-group-settings .msg-group-drawer, #msg-group-announces .msg-announce-dialog {
      background:var(--sheet); --muted:var(--glass-muted); border-color:var(--glass-edge);
      -webkit-backdrop-filter:var(--glass-overlay-filter); backdrop-filter:var(--glass-overlay-filter);
      box-shadow:var(--glass-shadow);
    }
    :is(#msg-group-settings,#msg-group-announces) {
      --group-card:var(--glass-field); --group-muted:var(--glass-muted);
    }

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
      content:""; position:absolute; bottom:-13px; left:0; right:2px; height:1px; background:var(--line); opacity:.6;
    }
    :is(#msg-group-settings,#msg-group-announces) :is(.msg-group-drawer-head,.msg-announce-head) {
      background:var(--glass-inset);
    }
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
      border-block:3px solid transparent; border-radius:18px; background-clip:padding-box;
    }
    :root body.messages-workspace .msg-chat.pinned:not(.active) {
      background:color-mix(in srgb,var(--primary-soft) 54%,var(--panel)) padding-box;
    }
    :root body.messages-workspace .msg-chat.pinned:not(.active):hover { background:var(--hover) padding-box; }
    :root body.messages-workspace .msg-chat.pinned::after {
      content:""; position:absolute; left:43px; top:calc(50% + 5px); z-index:1; pointer-events:none;
      width:15px; height:15px; border-radius:50%; box-shadow:0 0 0 1.5px var(--panel);
      background:#ffce5c url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cpath fill='%23744810' transform='rotate(35 12 12)' d='M6 3h12v3h-2v5l3 3v2h-6l-1 6-1-6H5v-2l3-3V6H6z'/%3E%3C/svg%3E") center/12px no-repeat;
    }
    :root body.messages-workspace .msg-chat.active,
    :root body.messages-workspace .msg-chat.pinned.active {
      background:radial-gradient(ellipse 55% 115% at 84% -22%,#ffffff30,transparent 85%) padding-box,
        var(--msg-current-bg) padding-box;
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
        --mail-glaze:#f1f7ffad;
        --mail-empty:#eaf4ff6b;
        --msg-bubble-line:#d5e2f0;
        --msg-ink:#395171;
      }
      :root[data-theme="dark"] body.messages-workspace {
        --mail-glaze:#0c19358f;
        --mail-empty:#06133480;
        --msg-bubble-line:var(--line);
        --msg-ink:#c2d4ec;
      }
      :root body.messages-workspace { --chat-text:clamp(17px,.8rem,22px); --chat-note:clamp(14px,.68rem,17px); }
      :root body.messages-workspace .msg-work { background:transparent; }
      :root body.messages-workspace .msg-head {
        z-index:4; --muted:var(--glass-muted); background:none; border-color:var(--glass-edge);
      }
      :root body.messages-workspace .msg-head::before {
        content:""; position:absolute; inset:0; z-index:-1; pointer-events:none;
      }
      :root body.messages-workspace .msg-head::before, #msg-group-rail:not([hidden]) {
        --muted:var(--glass-muted); background:var(--sheet); border-color:var(--glass-edge);
        -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
      }
      :root body.messages-workspace .msg-head .msg-head-avatar {
        box-shadow:0 0 0 2px var(--panel),0 0 0 3.5px var(--msg-quote-line),0 3px 9px #153f9717;
      }
      .messages-workspace .msg-head-meta svg { color:var(--primary-dark); }
      .messages-workspace .msg-row .msg-avatar { box-shadow:0 0 0 2px var(--panel),0 3px 10px #041e6021; }
      :root body.messages-workspace .msg-head-name { font-size:clamp(20px,.98rem,27px); font-weight:700; }
      :root body.messages-workspace .msg-head-sub { font-size:var(--chat-note); }
      :root body.messages-workspace .msg-head-menu-toggle { color:var(--primary-dark); background:var(--raised); border-radius:13px; width:42px; height:42px; }
      :root body.messages-workspace .msg-recall-filter {
        min-height:42px; border-radius:13px; padding-inline:14px; font-size:var(--chat-note); font-weight:600;
        border-color:transparent; background:var(--raised); color:var(--muted);
      }
      :root body.messages-workspace .msg-recall-filter:hover { color:var(--primary-dark); background:var(--primary-soft); }
      :root body.messages-workspace .msg-chat { gap:10px; padding-inline:10px 8px; }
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
      :root body.messages-workspace .msg-stream::before {
        content:""; position:absolute; inset:0; z-index:-1; pointer-events:none;
        background:var(--solid-pane,var(--mail-glaze));
      }
      :root body.messages-workspace .msg-body { background:transparent; }
      :root body.messages-workspace .msg-stream:has(.msg-choose-chat:only-child)::before { background:var(--solid-pane,var(--mail-empty)); }
      :root body.messages-workspace #msg-body:has(> .msg-choose-chat:only-child) { display:grid; }
      .messages-workspace #msg-body > .msg-choose-chat:only-child {
        position:relative; transform:translateY(min(14cqh,96px)); margin:auto;
        font-size:var(--chat-text); font-weight:650; color:var(--primary-dark); padding:14px 24px;
        background:var(--sheet); box-shadow:var(--glass-shadow); border-radius:32px;
        -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      }
      .messages-workspace #msg-body > .msg-choose-chat:only-child::before {
        content:""; position:absolute; left:50%; transform:translateX(-50%); bottom:calc(100% + 12px);
        height:min(36cqh,254px); width:clamp(128px,47cqw,310px);
        background:url("./reader.webp") center bottom/contain no-repeat;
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
      :root body.messages-workspace .msg-file-info strong { font-size:clamp(15px,.72rem,19px); }
      :root body.messages-workspace .msg-file-info small { font-size:var(--chat-note); }
      :root body.messages-workspace .msg-file-card { max-width:min(100%,max(290px,15rem)); }
      /* 桌面编辑区叠在消息背景上，空草稿中的纸飞机随输入隐藏。 */
      :root body.messages-workspace {
        --paper-shadow:0 7px 23px -7px #21498431,0 1px 4px #36538d13;
        --msg-button-fill:linear-gradient(110deg,#2b64ef,#4d5ce6);
        --msg-button-hover:linear-gradient(110deg,#1e50cf,#3743c4);
      }
      :root[data-theme="dark"] body.messages-workspace {
        --paper-shadow:0 8px 28px -6px #040e225c;
        --msg-button-fill:linear-gradient(110deg,#2e5fd7,#5a58d8);
        --msg-button-hover:linear-gradient(110deg,#3264db,#6460df);
      }
      .messages-workspace .msg-draft {
        --muted:var(--glass-muted);
        background:var(--sheet); border-color:var(--glass-edge); box-shadow:var(--glass-rim),var(--paper-shadow);
        -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      }
      .messages-workspace .msg-draft:has(.msg-editor:focus,.drag-over) {
        border-color:var(--primary);
        box-shadow:0 0 0 3px color-mix(in srgb,var(--primary) 15%,transparent),var(--paper-shadow);
      }
      .messages-workspace .msg-composer-collapsed .msg-draft { background:transparent; box-shadow:none; -webkit-backdrop-filter:none; backdrop-filter:none; }
      :root body.messages-workspace .msg-composer-resizer:is(:focus-visible,:hover)::before,
      :root body.messages-workspace .msg-composer:focus-within .msg-composer-resizer::before { background:var(--primary); }
      .messages-workspace .msg-key-hint { color:var(--muted); }
      .messages-workspace .msg-key-hint kbd { background:var(--raised); border-color:var(--line); }
      .messages-workspace .msg-paper-plane { color:color-mix(in srgb,var(--primary) 48%,transparent); }
      .messages-workspace .msg-draft .msg-editor { font-size:var(--chat-text); }
      @media (max-height:550px) {
        :root body.messages-workspace .msg-head-name { font-size:18px; }
        :root body.messages-workspace .msg-head-sub { font-size:13px; }
        .messages-workspace .msg-head-meta { margin-top:0; }
      }
      :root body.messages-workspace .msg-editor :is(.msg-attachment-inline,.msg-composer-quote) {
        font-size:clamp(13px,.62rem,16px); background:var(--raised);
      }
      :root body.messages-workspace .msg-composer-quote .msg-quote-name { color:var(--primary-dark); font-weight:650; }
      #msg-group-rail #msg-rail-announces {
        margin:15px 14px 3px; padding:14px 15px; border:1px solid var(--msg-notice-line);
        border-radius:17px; background:
          radial-gradient(ellipse 80px 64px at 78% 0%,#ffffff24,transparent),
          var(--glass-inset);
      }
      #msg-rail-announces .mgr-head > svg:first-child {
        width:28px; height:28px; padding:5px; color:#fff; border-radius:9px;
        background:var(--msg-current-bg); box-shadow:0 2px 6px #18387320;
      }
      #msg-group-rail #msg-rail-find { background:var(--raised); color:var(--primary-dark); }
      #msg-group-rail #msg-rail-find:hover { background:var(--primary-soft); }
      #msg-group-rail #msg-rail-tools { border-top:1px solid var(--line); height:44px; padding-top:9px; }
      #msg-group-rail #msg-rail-announces:hover { border-color:var(--msg-action-line); }
      #msg-group-rail #msg-rail-announces .mgr-head { justify-content:flex-start; color:var(--primary-dark); font-size:var(--chat-note); font-weight:700; }
      #msg-rail-announces .mgr-head > svg:last-child { margin-left:auto; }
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
        border-bottom:0; background:linear-gradient(118deg,var(--glass-field),var(--msg-head-bg));
        box-shadow:inset 0 -1px var(--glass-edge);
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
      .messages-workspace .msg-composer {
        background:linear-gradient(132deg,var(--glass-field),var(--msg-composer-bg)); box-shadow:0 -1px var(--line);
        -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      }
      .messages-workspace .msg-draft .msg-input-box {
        background:var(--msg-mobile-input); box-shadow:0 1px 4px #07153208,inset 0 0 0 1px var(--msg-file-line);
      }
      .messages-workspace .msg-draft .msg-input-box:focus-within {
        box-shadow:inset 0 0 0 1.5px var(--msg-button-fill),0 0 0 3px #0872df14;
      }
      .messages-workspace .msg-draft :is(.msg-tool-btn,.msg-composer-toggle) { background:transparent; }
      .messages-workspace .msg-composer-collapsed .msg-composer-toggle { background:var(--msg-mobile-input); }
      :root body.messages-workspace #msg-send { box-shadow:0 3px 8px #0872df26; }
    }
"""
