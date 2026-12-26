"""控制台全局框架、自适应导航和共用控件。"""

工作台样式 = """
    body {
      --studio-space:clamp(22px,3vw,64px);
      --top-height:clamp(86px,5rem,9.8dvh);
      --dock-space:clamp(116px,6.7rem,14dvh);
      --dock-bottom:clamp(14px,2.7vh,32px);
      --dock-icon:clamp(48px,3rem,6.1dvh);
      --card-pad:clamp(18px,1.7vw,26px);
      --card-gap:clamp(14px,1.4vw,22px);
      --card-radius:21px;
      --stage-shadow:0 10px 34px #16387920,0 3px 9px #16387912;
    }
    :root[data-theme="dark"] body { --stage-shadow:0 12px 40px #01071e59,0 2px 10px #04092033; }
    * { scrollbar-width:thin; scrollbar-color:var(--edge) transparent; }
    html { scroll-padding-block:20px 118px; }
    #console-dock[hidden],#console-workspace[hidden],#bot-picker[hidden],.bot-picker-open .studio-robot { display:none !important; }
    .shell {
      display:grid; grid-template-areas:"top" "main" "dock"; grid-template-columns:minmax(0,1fr);
      grid-template-rows:var(--top-height) 1fr var(--dock-space);
      min-height:100vh; min-height:100dvh; isolation:isolate;
    }
    .shell::before {
      content:""; position:fixed; inset:0 0 0 var(--sidebar-width,0px); z-index:-1; pointer-events:none;
      background:linear-gradient(var(--library-haze),var(--library-haze)),var(--library) center/cover no-repeat,var(--sky-start);
      --library-haze:#e4f0ff3d;
    }
    :root[data-theme="dark"] .shell::before { --library-haze:#020b2e30; }
    /* 内嵌选择页在列表以外也不把滚动传给 AstrBot 宿主。 */
    html:has(body > .shell.bot-picker-open),body:has(> .shell.bot-picker-open) { overscroll-behavior:contain; }
    .shell.bot-picker-open {
      height:100vh; height:100dvh; min-height:0; overflow:clip;
      grid-template-rows:var(--top-height) minmax(0,1fr); grid-template-areas:"top" "main";
    }
    .shell > .topbar {
      grid-area:top; display:flex; align-items:center; justify-content:space-between;
      min-width:0; gap:1rem; padding:0 var(--studio-space); position:relative; z-index:21;
    }
    .studio-brand,.top-actions,.theme-control,.admin-chip,.version-badge:not([hidden]) { display:flex; align-items:center; }
    .studio-brand { gap:0.75rem; }
    .topbar .mantou-mark { width:3rem; }
    .topbar .mantou-brand { gap:0.4375rem; }
    .topbar .version-badge {
      font-size:0.75rem; font-weight:650; color:var(--primary); line-height:1.5;
      padding:0.125rem 0.5625rem; border-radius:20px; font-variant-numeric:tabular-nums;
      background:var(--primary-soft); border:1px solid var(--glass-edge);
    }
    .topbar .top-actions { gap:0.75rem; }
    .topbar .theme-control { border:0; padding:0; }
    .theme-toggle-button,.admin-chip,.studio-robot {
      display:flex; align-items:center; justify-content:center; height:2.875rem;
      border:1px solid var(--glass-edge); border-radius:30px; background:var(--glass);
      color:var(--ink); font-size:0.875rem; padding:0; gap:0.5625rem; box-shadow:var(--stage-shadow);
      backdrop-filter:blur(15px);
    }
    .theme-toggle-button { width:2.875rem; color:var(--primary); }
    .topbar .theme-toggle-button svg { width:1.12rem; height:1.12rem; }
    .topbar :is(.theme-toggle-button,.admin-chip):hover,.topbar .admin-chip[aria-expanded="true"] {
      background:var(--hover); border-color:var(--edge); color:var(--primary);
    }
    .topbar .admin-menu { position:relative; }
    .topbar .admin-chip { padding:0.25rem 1.0625rem 0.25rem 0.3125rem; font-weight:600; }
    .topbar .admin-avatar {
      width:2.125rem; height:2.125rem; display:grid; place-items:center; border-radius:50%;
      background:var(--primary-soft); color:var(--primary); font-size:0.875rem; font-weight:700;
    }
    #admin-name { max-width:min(8.125rem,12vw); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .admin-chevron {
      width:0.4375rem; height:0.4375rem; border:solid var(--muted); border-width:0 1.6px 1.6px 0;
      margin:0 0 0.1875rem 0.1875rem; transform:rotate(45deg);
    }
    [aria-expanded="true"] .admin-chevron { transform:translateY(3px) rotate(225deg); }
    .admin-menu .admin-popover {
      padding:1.0625rem; border-radius:18px; border-color:var(--line); max-width:calc(100vw - 1.5rem);
      box-shadow:var(--studio-float-shadow); overflow-wrap:anywhere;
    }
    .admin-popover small { font-size:0.75rem; }
    .admin-popover .popover-logout { background:var(--danger-bg); border:0; border-radius:10px; min-height:2.75rem; }
    .admin-popover .popover-logout:hover { box-shadow:inset 0 0 0 1px var(--danger-line); }
    .studio-robot { min-width:0; padding-inline:0.3125rem 0.375rem; }
    .studio-robot-name { display:grid; min-width:0; max-width:min(14vw,10rem); line-height:1.35; gap:0.0625rem; }
    .bot-avatar { position:relative; overflow:hidden; display:grid; place-items:center; border-radius:50%; }
    .studio-bot-avatar { width:2.125rem; height:2.125rem; background:var(--primary-soft); color:var(--primary); }
    .bot-avatar .avatar-face { display:grid; place-items:center; width:100%; height:100%; color:var(--primary); font-size:0.875rem; }
    .bot-avatar.has-image .avatar-face { display:none; }
    .bot-avatar-image { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }
    .studio-robot strong { font-size:0.875rem; font-weight:700; overflow:hidden; white-space:nowrap; text-overflow:ellipsis; }
    .studio-robot small,.bot-selector-status {
      display:inline-flex; align-items:center; gap:0.375rem; font-size:0.75rem; font-weight:500; color:var(--muted);
    }
    .studio-robot small { font-size:.75rem; padding-left:0.125rem; white-space:nowrap; }
    .studio-robot small::before,.bot-selector-status::before {
      content:""; flex:none; width:0.4375rem; height:0.4375rem; background:var(--switch-track); border-radius:50%;
    }
    .studio-robot small.online,.bot-selector-status.is-running { color:var(--mint-ink); }
    .studio-robot small.online::before,.bot-selector-status.is-running::before {
      background:var(--ok-dot); box-shadow:0 0 0 3px color-mix(in srgb,var(--ok-dot) 12%,transparent);
    }
    .studio-exit {
      display:flex; align-items:center; justify-content:center; gap:0.375rem; height:2.125rem; padding:0 0.625rem;
      font-size:0.75rem; font-weight:600; color:var(--muted); background:var(--raised); border-radius:24px; border:none;
    }
    .studio-exit svg { width:1.0625rem; height:1.0625rem; }
    .studio-exit:hover { background:var(--primary-soft); color:var(--primary); }

    /* 所有入口只有一个链接。窄屏的后四项在同一导航内向上展开。 */
    .studio-nav {
      display:flex; align-items:center;
      position:fixed; z-index:20; left:50%; transform:translateX(-50%); bottom:var(--dock-bottom);
      padding:0.375rem 0.625rem; border-radius:28px; gap:0.1875rem;
      border:1px solid var(--glass-edge); background:var(--glass); box-shadow:var(--stage-shadow);
      backdrop-filter:blur(22px) saturate(1.28);
    }
    .studio-more { display:contents; }
    .studio-nav a,.studio-menu {
      color:var(--ink); position:relative; display:flex; flex-direction:column; align-items:center;
      justify-content:center; gap:0.1875rem; min-height:3rem; border-radius:21px;
      padding:0 0.25rem 0.3125rem; width:clamp(4.875rem,8.4vw,7.875rem);
      text-decoration:none; font-weight:650; font-size:0.875rem; line-height:1.4; white-space:nowrap;
    }
    .studio-nav a:hover,.studio-menu:hover { background:var(--hover); color:var(--primary); }
    .studio-nav a[aria-current="page"],.studio-menu[aria-expanded="true"] {
      background:linear-gradient(to top,var(--primary-soft),transparent);
      color:var(--primary-dark); font-weight:750;
    }
    .studio-nav a[aria-current="page"]::after {
      content:""; position:absolute; left:32%; right:32%; height:0.1875rem; bottom:-5px;
      background:var(--primary); border-radius:4px;
    }
    .studio-menu { display:none; border:0; background:none; }
    .studio-item-art {
      display:block; flex:none; width:var(--dock-icon); height:var(--dock-icon);
      background-image:url("./dock.webp"); background-repeat:no-repeat; background-size:400% 200%;
      background-position:var(--item-x,0%) var(--item-y,0%);
    }
    .art-messages,.art-runtime { --item-x:33.333%; }
    .art-bot,.art-settings { --item-x:66.667%; }
    .art-novels,.art-help { --item-x:100%; }
    .art-pans,.art-runtime,.art-settings,.art-help { --item-y:100%; }
    .studio-nav .studio-item-art { margin-top:-12px; filter:drop-shadow(0 4px 3px #091c4928); }
    .studio-nav a[aria-current="page"] .studio-item-art { transform:translateY(-4px) scale(1.12); }
    .main { grid-area:main; min-width:0; min-height:0; }
    body:not(.messages-workspace) .main { padding:0.625rem var(--studio-space) 0; }
    body:not(.messages-workspace) #console-workspace { width:100%; padding:0; margin:0 auto; }

    #console-workspace > .page-heading {
      position:absolute; width:0.0625rem; height:0.0625rem; overflow:hidden; clip-path:inset(50%);
    }
    body:not(.msg-mobile-chat-view):has(#console-dock:not([hidden])) > #toast {
      bottom:var(--dock-space); max-width:calc(100% - 2.125rem);
      color:var(--ink); background:var(--panel); border:1px solid var(--line); box-shadow:var(--stage-shadow);
    }
    .notice.show { margin:0 0 var(--card-gap); border-color:var(--peach); border-radius:11px; color:var(--peach-ink); background:var(--peach); }
    .dash-resources progress:not([hidden]) {
      --fill:#4b82f6;
      display:block; grid-column:1 / -1; appearance:none; background:var(--primary-soft);
      width:100%; height:0.5rem; border:none; border-radius:999px; overflow:hidden; color:var(--fill);
    }
    .dash-resources div + div progress:not([hidden]) { --fill:#1fc0ac; background:var(--mint); }
    .dash-resources progress::-webkit-progress-bar { background:transparent; }
    .dash-resources progress::-webkit-progress-value { background:var(--fill); border-radius:999px; }
    .dash-resources progress::-moz-progress-bar { background:var(--fill); border-radius:999px; }
    .studio-card {
      min-width:0; padding:var(--card-pad); border:1px solid var(--line); border-radius:var(--card-radius);
      background:var(--panel); color:var(--ink); box-shadow:var(--studio-shadow);
    }
    .studio-kicker {
      display:inline-flex; gap:0.4375rem; align-items:center; margin:0;
      font-size:0.75rem; font-weight:650; line-height:1.5; color:var(--primary);
    }
    :root body:not(.messages-workspace) :is(.primary-button,.outline-button,.text-button) {
      display:inline-flex; align-items:center; justify-content:center; gap:0.375rem; min-height:2.375rem;
      padding:0.5rem 0.9375rem; border-radius:11px; line-height:1.5; font-size:0.8125rem; font-weight:600;
      border:1px solid var(--line); color:var(--primary); background:var(--panel); box-shadow:none;
    }
    :root body:not(.messages-workspace) .text-button { border-color:transparent; background:transparent; }
    :root body:not(.messages-workspace) :is(.text-button,.outline-button):hover:not(:disabled) {
      background:var(--hover); border-color:var(--edge); color:var(--primary-dark);
    }
    :root body:not(.messages-workspace) .primary-button { background:var(--accent-fill); color:white; border-color:transparent; }
    :root body:not(.messages-workspace) .primary-button:hover:not(:disabled) { background:var(--accent-hover); }
    :root body:not(.messages-workspace) :is(.outline-button,.text-button,.primary-button)[hidden] { display:none; }
    :root body:not(.messages-workspace) .switch { background:var(--switch-track); }
    :root body:not(.messages-workspace) .switch.on { background:var(--accent-fill); }
    :root body:not(.messages-workspace) :is(.outline-button,.text-button,.primary-button,.switch):focus-visible {
      outline:2px solid var(--primary); outline-offset:3px;
    }
    :root body:not(.messages-workspace) :is(input,textarea,select):not([type="checkbox"],[type="radio"]):focus-visible {
      border-color:var(--primary); outline:none; box-shadow:0 0 0 3px color-mix(in srgb,var(--primary) 14%,transparent);
    }
    .studio-service-page dialog::backdrop { background:#06183966; backdrop-filter:blur(4px); }
    @media (prefers-reduced-motion:no-preference) {
      .studio-nav a,.studio-exit,.theme-toggle-button,.admin-chip,.outline-button,.primary-button {
        transition:background-color .16s,border-color .16s,color .16s;
      }
      .studio-nav .studio-item-art { transition:transform .22s cubic-bezier(.15,.8,.3,1.6); }
      @media (hover:hover) {
        .studio-nav a:hover .studio-item-art { transform:translateY(-6px) rotate(-6deg) scale(1.1); }
      }
      body:not(.messages-workspace) .page-view:not([hidden]) { animation:open-section .2s ease-out; }
      @keyframes open-section { from { opacity:.4; } }
    }
    /* 独立滚动内容，固定导航不覆盖开关、保存键或输入框。 */
    .shell:not(.bot-picker-open) {
      height:100vh; height:100dvh; min-height:0; grid-template-rows:var(--top-height) minmax(0,1fr) var(--dock-space);
    }
    body:not(.messages-workspace) .shell:not(.bot-picker-open) .main {
      overflow:auto; overscroll-behavior:contain; scroll-padding-block:14px;
    }

    .shell:has(:is(#page-pans,.studio-system):not([hidden]))::before {
      --veil:#f0faff12;
      inset:50% auto auto calc(50% + var(--sidebar-width,0px) / 2); transform:translate(-50%,-50%);
      width:max(100vw - var(--sidebar-width,0px),183dvh); height:max(100dvh,(100vw - var(--sidebar-width,0px)) * .545);
      --landscape:url("./horizons.webp");
      background:linear-gradient(var(--veil),var(--veil)),var(--landscape) center top/100% auto no-repeat;
    }
    :root[data-theme="dark"] .shell:has(#page-pans:not([hidden]))::before { --veil:#0b215962; filter:brightness(.72) saturate(.94); }
    .shell:has(:is(#page-help,#page-settings):not([hidden]))::before { --landscape:url("./atelier.webp"); }
    .shell:has(#page-help:not([hidden]))::before { --veil:#2c160d09; background-position:center bottom; }
    :root[data-theme="dark"] .shell:has(:is(#page-help,#page-settings):not([hidden]))::before {
      --veil:#0b184472; filter:brightness(.72) saturate(.91);
    }
    .shell:has(#page-runtime:not([hidden]))::before { --veil:#09153629; background-position:center bottom; }
    :root[data-theme="dark"] .shell:has(#page-runtime:not([hidden]))::before { --veil:#000b284a; }
    body:not(.messages-workspace) .main:has(:is(#page-pans,.studio-system):not([hidden])) {
      display:grid; align-items:safe center; padding-block:0.375rem 0.875rem;
    }
    /* 桌面侧栏与工作区分列。品牌、机器人和账号操作固定，短窗口只滚动中间的导航。 */
    @media (min-width:761px) {
      body { --top-height:clamp(76px,4.1rem,144px); --dock-space:0px; --studio-space:clamp(15px,1.4vw,54px); }
      html { scroll-padding-block:1rem; }
      .shell:not(.bot-picker-open) {
        --top-height:0px; --sidebar-width:clamp(174px,13.5vw,274px);
        --rail-pad:clamp(10px,.92vw,22px); --rail-text:clamp(15px,1.17vw,23px);
        grid-template-areas:"top main"; grid-template-columns:var(--sidebar-width) minmax(0,1fr);
        grid-template-rows:minmax(0,1fr); overflow:hidden;
      }
      .shell:not(.bot-picker-open) > .topbar {
        display:grid; grid-template-columns:minmax(0,1fr); grid-template-rows:auto minmax(0,1fr) auto;
        min-height:0; align-items:stretch; gap:0; padding:0 var(--rail-pad);
        background:color-mix(in srgb,var(--panel) 96%,transparent); border-right:1px solid var(--glass-edge);
        box-shadow:4px 0 21px #142e5414; backdrop-filter:blur(22px) saturate(120%);
      }
      .shell:not(.bot-picker-open) .studio-brand {
        display:grid; justify-content:start; align-content:center; grid-template-columns:auto minmax(0,1fr);
        padding:clamp(14px,2.2dvh,32px) .45vw; gap:1px clamp(7px,.63vw,14px);
        background:none; box-shadow:none; backdrop-filter:none; border:0; border-bottom:1px solid var(--line); border-radius:0;
      }
      .shell:not(.bot-picker-open) .mantou-brand { display:contents; }
      .shell:not(.bot-picker-open) .topbar .mantou-mark { grid-row:1 / 3; width:clamp(37px,3.12vw,64px); }
      .shell:not(.bot-picker-open) .mantou-brand strong { font-size:clamp(18px,1.37vw,27px); white-space:nowrap; }
      .shell:not(.bot-picker-open) .version-badge {
        grid-column:2; font-size:clamp(12px,.86vw,17px); line-height:1.4; border:0; padding:0; background:none; color:var(--muted);
      }
      .shell:not(.bot-picker-open) .studio-nav {
        position:static; z-index:0; transform:none; min-height:0; align-items:stretch; flex-direction:column;
        gap:clamp(4px,.75dvh,11px); padding:clamp(12px,1.9dvh,32px) 0; overflow:auto;
        overscroll-behavior:contain; scroll-padding:8px; background:none; box-shadow:none;
        border:0; border-radius:0; backdrop-filter:none;
      }
      .studio-nav a {
        flex:none; flex-direction:row; justify-content:flex-start; width:100%; gap:clamp(11px,1vw,22px);
        min-height:clamp(45px,6.65dvh,82px); padding:4px clamp(12px,1.14vw,27px);
        --dock-icon:clamp(30px,min(2.65vw,4.8dvh),56px); font-size:var(--rail-text);
        border-radius:clamp(12px,.98vw,20px); outline-offset:-3px;
      }
      .studio-nav a[aria-current="page"] { color:var(--primary-dark); background:var(--primary-soft); }
      .studio-nav a[aria-current="page"]::after {
        inset:25% auto 25% 0; width:clamp(3px,.25vw,5px); height:auto; border-radius:0 8px 8px 0;
      }
      .studio-nav .studio-item-art { margin:0; filter:drop-shadow(0 2px 3px #1132631c); }
      .studio-nav a[aria-current="page"] .studio-item-art { transform:scale(1.05); }
      .shell:not(.bot-picker-open) .top-actions {
        display:grid; grid-template-columns:minmax(0,1fr) auto; gap:clamp(6px,1dvh,14px) 2px;
        padding:clamp(10px,1.65dvh,25px) 0; border-top:1px solid var(--line); min-width:0;
      }
      .shell:not(.bot-picker-open) :is(.admin-chip,.theme-toggle-button,.studio-robot) {
        height:clamp(44px,3.15vw,64px); border:0; box-shadow:none; backdrop-filter:none;
        border-radius:12px; background:none; font-size:clamp(14px,1.02vw,20px);
      }
      .shell:not(.bot-picker-open) .studio-robot {
        grid-column:1 / -1; justify-content:flex-start; padding:0 0 0 5px; gap:clamp(6px,.56vw,13px);
      }
      .shell:not(.bot-picker-open) .studio-robot-name { flex:1; max-width:none; }
      .shell:not(.bot-picker-open) .studio-robot strong { font-size:inherit; }
      .shell:not(.bot-picker-open) .studio-robot small { font-size:clamp(12px,.84vw,17px); gap:.45em; }
      .shell:not(.bot-picker-open) .studio-robot small::before { height:.54em; width:.54em; }
      .shell:not(.bot-picker-open) .studio-exit {
        height:100%; width:clamp(36px,2.9vw,55px); padding:0; border-radius:12px; background:none; flex:none;
      }
      .shell:not(.bot-picker-open) .studio-exit span {
        position:absolute; width:1px; height:1px; padding:0; overflow:hidden; clip-path:inset(50%); white-space:nowrap;
      }
      .shell:not(.bot-picker-open) .top-actions :is(.studio-exit,.theme-toggle-button) svg { width:1.4em; height:1.4em; }
      .shell:not(.bot-picker-open) .studio-bot-avatar,.shell:not(.bot-picker-open) .admin-avatar {
        flex:none; width:clamp(32px,2.35vw,46px); height:clamp(32px,2.35vw,46px); font-size:inherit;
      }
      .shell:not(.bot-picker-open) .theme-control { grid-area:2 / 2; }
      .shell:not(.bot-picker-open) .theme-toggle-button { width:clamp(44px,3.15vw,64px); }
      .shell:not(.bot-picker-open) .admin-menu { grid-area:2 / 1; min-width:0; }
      .shell:not(.bot-picker-open) .admin-chip {
        justify-content:flex-start; width:100%; min-width:0; padding:0 5px; gap:clamp(6px,.56vw,13px);
      }
      .shell:not(.bot-picker-open) #admin-name { min-width:0; max-width:none; }
      .shell:not(.bot-picker-open) .admin-chevron { flex:none; width:.47em; height:.47em; margin:3px 0 0 auto; transform:rotate(225deg); }
      .shell:not(.bot-picker-open) [aria-expanded="true"] .admin-chevron { transform:rotate(45deg); margin:0 0 3px auto; }
      .shell:not(.bot-picker-open) .admin-popover {
        top:auto; left:0; right:auto; bottom:calc(100% + 8px); width:max(235px,11.5rem);
        max-height:calc(100dvh - 96px); overflow:auto; overscroll-behavior:contain;
      }
      .shell:not(.bot-picker-open) .top-actions :is(.studio-exit:hover,.admin-chip:hover,.admin-chip[aria-expanded="true"],.theme-toggle-button:hover) {
        background:var(--primary-soft); color:var(--primary-dark);
      }
      body:not(.msg-mobile-chat-view):has(#console-dock:not([hidden])) > #toast { bottom:1.4rem; }
      body.messages-workspace .main { padding:.5rem var(--studio-space) .6rem; }
      /* 消息区已有完整插画，外围只留天空色，分栏间隙给列表缩放手柄。 */
      body.messages-workspace .shell::before {
        background:linear-gradient(135deg,var(--primary-soft),var(--raised) 55%,var(--primary-soft));
      }
      :root body.messages-workspace .msg-shell {
        --msg-pane-gap:clamp(12px,.78vw,20px);
        overflow:visible; gap:var(--msg-pane-gap); background:transparent;
      }
      :root body.messages-workspace .msg-panel {
        border:1px solid var(--line); border-radius:var(--card-radius); box-shadow:var(--studio-shadow);
      }
      .messages-workspace .msg-chats { border-radius:0 0 var(--card-radius) var(--card-radius); }
      .messages-workspace .msg-work { overflow:hidden; }
      .messages-workspace .msg-list-resizer { right:calc(-1 * var(--msg-pane-gap)); width:var(--msg-pane-gap); }
      .messages-workspace .msg-list-resizer::before { left:50%; width:3px; }
    }
    @media (min-width:761px) and (max-width:1099px) {
      .shell:not(.bot-picker-open) { --sidebar-width:90px; --rail-pad:6px; --rail-text:13px; --studio-space:12px; }
      .shell:not(.bot-picker-open) .studio-brand { display:flex; flex-direction:column; padding:10px 0; gap:2px; }
      .shell:not(.bot-picker-open) .mantou-brand strong { font-size:14px; }
      .shell:not(.bot-picker-open) .topbar .mantou-mark { width:34px; }
      .shell:not(.bot-picker-open) .topbar .version-badge { font-size:11px; }
      .shell:not(.bot-picker-open) .studio-nav { gap:4px; padding:10px 0; }
      .studio-nav a {
        --dock-icon:clamp(24px,3.5dvh,35px); flex-direction:column; justify-content:center;
        padding:3px 0; min-height:clamp(51px,7dvh,74px); gap:2px;
      }
      .shell:not(.bot-picker-open) .top-actions {
        grid-template-columns:1fr 1fr; gap:4px 0; padding:8px 0;
      }
      .shell:not(.bot-picker-open) .studio-robot { flex-direction:column; gap:0; height:auto; padding:0; }
      .shell:not(.bot-picker-open) .studio-robot-name { justify-items:center; width:100%; gap:2px; }
      .shell:not(.bot-picker-open) .studio-robot strong { max-width:100%; min-width:0; font-size:12px; }
      .shell:not(.bot-picker-open) .studio-exit { width:100%; height:36px; }
      .shell:not(.bot-picker-open) .studio-bot-avatar,.shell:not(.bot-picker-open) .admin-chevron { display:none; }
      .shell:not(.bot-picker-open) .admin-chip,.shell:not(.bot-picker-open) .theme-toggle-button {
        width:100%; padding:0; justify-content:center; gap:0;
      }
      .shell:not(.bot-picker-open) #admin-name {
        position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%);
      }
    }
    @media (min-width:761px) and (max-height:640px) {
      .shell:not(.bot-picker-open) .studio-brand,.shell:not(.bot-picker-open) .studio-nav { padding-block:7px; }
      .shell:not(.bot-picker-open) .top-actions { padding-block:6px; row-gap:1px; }
      .shell:not(.bot-picker-open) .studio-nav { gap:2px; }
      .studio-nav a { min-height:42px; --dock-icon:28px; }
    }
    @media (min-width:761px) and (max-width:1099px) and (max-height:699px) {
      .shell:not(.bot-picker-open) .studio-nav { gap:4px; }
      .studio-nav a { flex-direction:row; min-height:42px; --dock-icon:22px; gap:4px; }
    }
    @media (min-width:761px) and (max-width:1099px) and (max-height:585px) {
      .shell:not(.bot-picker-open) .topbar .mantou-mark { display:none; }
      .shell:not(.bot-picker-open) .studio-nav { gap:2px; }
      .studio-nav a { min-height:40px; }
    }
    @media (max-width:760px) {
      body {
        --studio-space:16px; --top-height:68px; --card-gap:14px; --card-pad:17px; --card-radius:18px;
        --dock-icon:2.125rem; --dock-bottom:max(9px,env(safe-area-inset-bottom)); --dock-space:calc(81px + var(--dock-bottom));
      }
      html { scroll-padding-bottom:102px; }
      .shell > .topbar { padding-inline:var(--studio-space); gap:0.5625rem; }
      .topbar .studio-brand,.topbar .mantou-brand { gap:0.3125rem; }
      .topbar .mantou-mark { width:2.375rem; }
      .topbar .mantou-brand strong { font-size:1.0625rem; }
      .topbar .version-badge { font-size:0.6875rem; padding-inline:0.375rem; }
      .topbar .top-actions { min-width:0; gap:0.375rem; }
      .topbar .theme-toggle-button,.topbar .admin-chip,.studio-exit { width:2.75rem; height:2.75rem; padding:0; }
      .topbar .admin-avatar { font-size:0.9375rem; }
      .studio-robot { height:2.875rem; flex:1; padding:0 0 0 0.3125rem; gap:0.4375rem; justify-content:flex-start; }
      .studio-robot-name { min-width:0; max-width:8.75rem; }
      .studio-robot strong { font-size:0.8125rem; }
      .studio-bot-avatar { flex:none; width:2.0625rem; height:2.0625rem; }
      .studio-exit { flex:none; margin-left:-5px; background:none; }
      .studio-exit svg { width:1.1875rem; height:1.1875rem; }
      .studio-exit span,.topbar #admin-name,.topbar .admin-chevron {
        position:absolute; width:0.0625rem; height:0.0625rem; overflow:hidden; clip-path:inset(50%);
      }
      .studio-nav {
        width:min(94vw,31.875rem); padding:0.3125rem 0.25rem; gap:0; border-radius:24px;
        box-shadow:var(--stage-shadow),0 -4px 24px #19479712;
      }
      .studio-nav a,.studio-menu { flex:1; min-width:0; font-size:0.75rem; gap:0.1875rem; padding:0.1875rem; border-radius:18px; }
      .studio-menu { display:flex; }
      .studio-menu svg { width:var(--dock-icon); height:var(--dock-icon); padding:0.3125rem; }
      .studio-nav .studio-item-art { margin-top:0; }
      .studio-nav a[aria-current="page"] .studio-item-art { transform:translateY(-2px) scale(1.05); }
      .studio-nav a[aria-current="page"]::after { bottom:-3px; }
      .studio-more {
        display:none; position:absolute; bottom:calc(100% + 10px); left:0; right:0;
        border-radius:23px; padding:0.5rem; background:var(--panel); border:1px solid var(--line);
        box-shadow:var(--stage-shadow); overflow:auto; max-height:calc(100dvh - 6.5625rem);
      }
      .studio-menu[aria-expanded="true"] + .studio-more { display:flex; align-items:center; }
      .studio-nav:has(.studio-more [aria-current="page"]) .studio-menu { color:var(--primary); background:var(--primary-soft); }
      :root body.messages-workspace.msg-mobile-chat-view :is(.topbar,.studio-nav) { display:none; }
      body:not(.messages-workspace) .main { padding-top:0.3125rem; }
      .heading-actions:has(.updated-label) { display:none; }
    }
    @media (max-width:570px) {
      .shell:not(.bot-picker-open) .studio-brand {
        display:grid; grid-template-columns:auto auto; gap:0 0.25rem; align-items:center;
      }
      .shell:not(.bot-picker-open) .mantou-brand { display:contents; }
      .shell:not(.bot-picker-open) .mantou-mark { grid-row:1 / 3; width:2.0625rem; }
      .shell:not(.bot-picker-open) .mantou-brand strong { font-size:0.875rem; }
      .shell:not(.bot-picker-open) .version-badge {
        font-size:0.6875rem; color:var(--muted); background:none; border:0; padding:0;
      }
      .topbar .top-actions { gap:0.3125rem; }
      .studio-robot-name { max-width:6.5rem; }
      .studio-robot { min-width:0; }
    }
    @media (max-width:420px) {
      .studio-bot-avatar { display:none; }
      .studio-robot { padding-left:0.8125rem; gap:0.125rem; }
      .studio-exit { margin-left:0; }
    }
    @media (max-width:375px) {
      body { --studio-space:10px; --card-pad:14px; }
      .shell:not(.bot-picker-open) .mantou-mark { display:none; }
      .shell:not(.bot-picker-open) .version-badge { grid-column:1; }
      .topbar .top-actions { gap:0.1875rem; }
    }
"""
