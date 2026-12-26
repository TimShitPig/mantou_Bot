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
      content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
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
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
    }
    .theme-toggle-button { width:2.875rem; color:var(--primary); }
    .topbar .theme-toggle-button svg { width:1.12rem; height:1.12rem; }
    .topbar :is(.theme-toggle-button,.admin-chip):hover,.topbar .admin-chip[aria-expanded="true"] {
      background:var(--hover); border-color:var(--edge); color:var(--primary);
    }
    .topbar .admin-menu { position:relative; }
    .admin-menu:has(.admin-chip[aria-expanded="true"]) { z-index:22; }
    .topbar .admin-chip { padding:0.25rem 1.0625rem 0.25rem 0.3125rem; font-weight:600; }
    .topbar .admin-avatar {
      width:2.125rem; height:2.125rem; display:grid; place-items:center; border-radius:50%;
      flex:none; line-height:1; color:white; background:#3966cf; font-size:.875rem; font-weight:650;
    }
    #admin-name { max-width:min(8.125rem,12vw); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .admin-chevron {
      width:0.4375rem; height:0.4375rem; border:solid var(--muted); border-width:0 1.6px 1.6px 0;
      margin:0 0 0.1875rem 0.1875rem; transform:rotate(45deg);
    }
    [aria-expanded="true"] .admin-chevron { transform:translateY(3px) rotate(225deg); }
    /* 账号菜单与侧栏使用相同的头像，菜单字号在插件窗口缩放时保持稳定。 */
    .admin-popover {
      position:absolute; z-index:5; top:calc(100% + 9px); right:0;
      width:clamp(246px,17.7vw,320px); max-width:calc(100vw - 28px);
      max-height:calc(100dvh - var(--top-height) - 12px); overflow:auto; overscroll-behavior:contain;
      padding:7px; border:1px solid var(--glass-edge); border-radius:17px;
      color:var(--ink); background:var(--sheet);
      box-shadow:var(--glass-shadow); --muted:var(--glass-muted);
      -webkit-backdrop-filter:var(--glass-overlay-filter); backdrop-filter:var(--glass-overlay-filter);
      font-size:clamp(14px,1.01vw,18px); line-height:1.45;
    }
    .admin-menu [hidden] { display:none; }
    .admin-summary {
      display:flex; align-items:center; gap:.78em; padding:.68em .26em 1em;
      border-bottom:1px solid var(--line); margin:0 .48em .42em;
    }
    .admin-summary .admin-avatar { width:2.35em; height:2.35em; font-size:1.24em; }
    .admin-identity { min-width:0; display:grid; gap:.16em; }
    #admin-popover-name {
      font-weight:670; font-size:1.19em; line-height:1.35; overflow-wrap:anywhere;
      display:-webkit-box; -webkit-box-orient:vertical; -webkit-line-clamp:2; overflow:hidden;
    }
    .admin-role { display:flex; align-items:center; gap:.32em; color:var(--muted); font-size:.88em; }
    .admin-role svg { width:1.15em; height:1.15em; color:var(--primary); flex:none; }
    .admin-action {
      width:100%; min-height:max(44px,2.8em); display:flex; align-items:center; gap:.7em;
      padding:.58em .74em; text-align:left; background:none; border:none; color:var(--ink);
      border-radius:10px; font-weight:520; font-size:inherit;
    }
    .admin-action:focus-visible { outline-offset:-2px; }
    .admin-action:is(:hover,:focus-visible) { background:var(--raised); }
    .admin-action svg { width:1.28em; height:1.28em; flex:none; }
    #admin-roster svg { color:var(--muted); }
    #admin-roster svg:last-child { width:1.06em; height:1.06em; margin-left:-.44em; }
    #admin-popover-scope {
      margin-left:auto; padding:.12em .55em; white-space:nowrap; font-variant-numeric:tabular-nums;
      border-radius:7px; color:var(--primary-dark); background:var(--primary-soft); font-size:.88em; font-weight:620;
    }
    .admin-action.popover-logout { color:var(--danger); }
    .admin-action.popover-logout:is(:hover,:focus-visible) { background:var(--danger-bg); }
    @media (max-height:365px) {
      .admin-summary { padding-block:.3em .55em; margin-bottom:.2em; }
      #admin-popover-name { -webkit-line-clamp:1; }
      .admin-summary .admin-avatar { font-size:1.07em; }
    }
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
      border:1px solid var(--glass-edge);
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
      background:var(--sheet); color:var(--ink); box-shadow:var(--glass-shadow);
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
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
    /* 在遮罩层取样，避免改变对话框内悬浮提示的固定定位基准。 */
    dialog::backdrop {
      background:#071c4247;
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
    }
    :root[data-theme="dark"] dialog::backdrop { background:#02091a66; }
    @media (prefers-reduced-motion:no-preference) {
      .studio-nav a,.studio-exit,.theme-toggle-button,.admin-chip,.outline-button,.primary-button {
        transition:background-color .16s,border-color .16s,color .16s;
      }
      .studio-nav .studio-item-art { transition:transform .14s ease-out; }
      @media (max-width:760px) and (hover:hover) {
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
      inset:50% auto auto 50%; transform:translate(-50%,-50%); width:max(100vw,183dvh); height:max(100dvh,54.5vw);
      --landscape:url("./horizons.webp");
      background:linear-gradient(var(--veil),var(--veil)),var(--landscape) center top/100% auto no-repeat,
        var(--scene-base,transparent);
    }
    :root[data-theme="dark"] .shell:has(#page-pans:not([hidden]))::before { --veil:#0b215962; filter:brightness(.72) saturate(.94); }
    .shell:has(:is(#page-help,#page-settings):not([hidden]))::before { --landscape:url("./atelier.webp"); }
    /* 工坊插画未就绪时仍给两块玻璃提供窗光和暖色底景。 */
    .shell:has(#page-settings:not([hidden]))::before {
      --scene-base:radial-gradient(ellipse 52% 70% at 55% 18%,#9ce2ff,#c4e1f8a1 50%,transparent),
        radial-gradient(ellipse 65% 51% at 38% 95%,#e2ad72,#ffe0aeca 46%,transparent),
        linear-gradient(120deg,#789cc5,#ffdc9d 46%,#8ea5d8);
    }
    .shell:has(#page-help:not([hidden]))::before { --veil:#2c160d09; background-position:center bottom; }
    :root[data-theme="dark"] .shell:has(:is(#page-help,#page-settings):not([hidden]))::before {
      --veil:#0b184472; filter:brightness(.72) saturate(.91);
    }
    .shell:has(#page-runtime:not([hidden]))::before { --veil:#09153629; background-position:center bottom; }
    :root[data-theme="dark"] .shell:has(#page-runtime:not([hidden]))::before { --veil:#000b284a; }
    body:not(.messages-workspace) .main:has(:is(#page-pans,.studio-system):not([hidden])) {
      display:grid; align-items:safe center; padding-block:0.375rem 0.875rem;
    }
    /* 侧栏底板独立模糊，不影响浮层定位和正文宽度。 */
    .topbar { --tab-fill:linear-gradient(112deg,#ffffff59,#ffffffc4); --tab-rim:#ffffff78; }
    :root[data-theme="dark"] .topbar { --tab-fill:linear-gradient(115deg,#a4c8ff15,#adcfff34); --tab-rim:#d5e6ff26; }
    @media (prefers-reduced-transparency:reduce), (prefers-contrast:more), (forced-colors:active) {
      .shell:not(.bot-picker-open) > .topbar::after { display:none; }
    }
    @media (min-width:761px) {
      body { --top-height:clamp(76px,4.1rem,144px); --dock-space:0px; --studio-space:clamp(12px,1.4vw,54px); }
      html { scroll-padding-block:1rem; }
      .shell:not(.bot-picker-open) {
        --top-height:0px; --sidebar-width:clamp(76px,5.6vw,106px); --rail-pad:clamp(9px,.78vw,14px);
        --icon-column:calc(var(--sidebar-width) - 2 * var(--rail-pad));
        --dock-step:clamp(44px,7.2dvh,84px); --dock-gap:clamp(6px,.86dvh,10px);
        --dock-open:clamp(180px,13.5vw,242px);
        --dock-ease:.2s cubic-bezier(.22,.68,.25,1);
        grid-template-areas:"top main"; grid-template-columns:var(--sidebar-width) minmax(0,1fr);
        grid-template-rows:minmax(0,1fr); overflow:hidden;
      }
      .shell:not(.bot-picker-open) > .topbar {
        width:var(--sidebar-width); display:grid; grid-template-columns:minmax(0,1fr); grid-template-rows:auto minmax(0,1fr) auto;
        min-height:0; align-items:stretch; justify-self:start; gap:0; padding:0 var(--rail-pad); --muted:var(--glass-muted);
      }
      .shell:not(.bot-picker-open) > .topbar.rail-open { width:calc(var(--dock-open) + var(--rail-pad) * 2); }
      .shell:not(.bot-picker-open) > .topbar::before {
        content:""; position:absolute; inset:0; z-index:-1; pointer-events:none;
        background:var(--glass); border-right:1px solid var(--glass-edge);
        box-shadow:4px 0 20px #142e5412,inset -1px 0 #ffffff24;
        -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
      }
      .shell:not(.bot-picker-open) > .topbar.rail-open::before {
        background:var(--sheet); box-shadow:var(--glass-shadow);
        -webkit-backdrop-filter:var(--glass-overlay-filter); backdrop-filter:var(--glass-overlay-filter);
      }
      .topbar.rail-open::after {
        content:""; position:absolute; pointer-events:none; z-index:-2; inset:0 auto 0 100%; width:clamp(124px,14vw,235px);
        background:#061a3b21; backdrop-filter:blur(4px); -webkit-backdrop-filter:blur(4px);
        mask-image:linear-gradient(90deg,black,transparent); -webkit-mask-image:linear-gradient(90deg,black,transparent);
      }
      .shell:not(.bot-picker-open) .studio-brand {
        display:grid; grid-template-columns:var(--icon-column) minmax(0,1fr); align-content:center;
        gap:2px 0; padding:0; height:clamp(72px,9.5dvh,108px); overflow:hidden;
        background:none; box-shadow:none; -webkit-backdrop-filter:none; backdrop-filter:none; border:0; border-bottom:1px solid var(--line); border-radius:0;
      }
      .shell:not(.bot-picker-open) .mantou-brand { display:contents; }
      .shell:not(.bot-picker-open) .topbar .mantou-mark { width:clamp(36px,3.15vw,54px); justify-self:center; }
      .shell:not(.bot-picker-open) .mantou-brand strong,.shell:not(.bot-picker-open) #admin-name,
      .shell:not(.bot-picker-open) .admin-chevron,.shell:not(.bot-picker-open) .studio-exit span { display:none; }
      .shell:not(.bot-picker-open) .version-badge {
        grid-column:1; justify-self:center; font-size:clamp(11px,.77vw,15px); line-height:1.35;
        border:0; padding:0; background:none; color:var(--muted);
      }
      .shell:not(.bot-picker-open) .rail-open .mantou-mark { grid-row:1 / 3; }
      .shell:not(.bot-picker-open) .rail-open .mantou-brand strong { display:block; font-size:clamp(18px,1.42vw,25px); }
      .shell:not(.bot-picker-open) .rail-open .version-badge { grid-column:2; justify-self:start; }
      .shell:not(.bot-picker-open) .studio-nav {
        position:static; z-index:0; transform:none; min-height:0; flex-direction:column;
        align-items:flex-start; justify-content:safe center;
        gap:0; margin-inline:calc(-1 * var(--rail-pad)); padding:12px var(--rail-pad); overflow:auto;
        overscroll-behavior:contain; scroll-padding:10px; scrollbar-width:none; background:none;
        box-shadow:none; border:0; border-radius:0; -webkit-backdrop-filter:none; backdrop-filter:none;
      }
      .studio-nav::-webkit-scrollbar { display:none; }
      .studio-nav a {
        --dock-icon:min(calc(var(--dock-step) * .60),calc(var(--sidebar-width) * .48));
        flex:none; display:grid; grid-template-columns:var(--icon-column) minmax(0,1fr);
        align-items:center; justify-content:start; text-align:left;
        width:100%; height:var(--dock-step); min-height:0; gap:0; padding:0;
        border-radius:14px; outline-offset:-3px; font-size:clamp(16px,1.16vw,22px);
        font-weight:600; color:var(--ink);
      }
      .studio-nav a:is(:hover,[aria-current="page"]) { background:none; color:var(--primary-dark); }
      .studio-nav a::before {
        content:""; position:absolute; inset:calc(var(--dock-gap) / 2) 0; z-index:-1;
        border-radius:clamp(11px,1vw,17px); border:1px solid transparent; pointer-events:none;
      }
      .studio-nav a.is-nearest::before {
        background:var(--tab-fill); border-color:var(--tab-rim); box-shadow:0 2px 7px #152b5e0a;
      }
      .studio-nav a[aria-current="page"] {
        color:white; font-weight:650;
      }
      .studio-nav a[aria-current="page"]::before {
        background:linear-gradient(112deg,#4279f5ed,#294fd4e0);
        border-color:#ffffff63; box-shadow:0 4px 12px #244fa729,inset 0 1px #ffffff55;
      }
      .studio-nav a[aria-current="page"]::after { display:none; }
      .studio-nav .studio-item-art {
        justify-self:center; margin:0; pointer-events:none; filter:drop-shadow(0 2px 2px #11326320);
      }
      .studio-nav a[aria-current="page"] .studio-item-art { transform:none; }
      .studio-nav .studio-nav-label { min-width:0; opacity:0; overflow:hidden; pointer-events:none; }
      .rail-open .studio-nav .studio-nav-label { opacity:1; }
      .rail-open .studio-nav a.is-neighbor .studio-item-art { transform:scale(1.02); }
      .rail-open .studio-nav a.is-nearest .studio-item-art { transform:scale(1.05); }
      .rail-open .studio-nav a.is-nearest:not([aria-current="page"])::after {
        content:""; position:absolute; top:50%; right:1.2em; transform:translateY(-50%) rotate(-45deg);
        width:.4em; height:.4em; border:solid currentColor; border-width:0 1.7px 1.7px 0;
      }
      @media (prefers-reduced-motion:no-preference) {
        .shell:not(.bot-picker-open) > .topbar { transition:width var(--dock-ease); }
        .studio-nav-label { transition:opacity .13s ease-out; }
      }
      .shell:not(.bot-picker-open) .top-actions {
        flex-direction:column; align-items:stretch; gap:clamp(3px,.55dvh,9px);
        padding:clamp(7px,1.24dvh,22px) 0; border-top:1px solid var(--line); min-width:0;
      }
      .shell:not(.bot-picker-open) .studio-robot { display:contents; }
      .shell:not(.bot-picker-open) .studio-robot-name {
        justify-items:center; width:100%; max-width:none; height:clamp(38px,2.9vw,54px); align-content:center; gap:2px;
      }
      .shell:not(.bot-picker-open) .studio-robot strong { max-width:100%; min-width:0; font-size:clamp(12px,.82vw,16px); }
      .shell:not(.bot-picker-open) .studio-robot small { font-size:clamp(11px,.71vw,14px); gap:5px; padding:0; }
      .shell:not(.bot-picker-open) .studio-robot small::before { width:6px; height:6px; }
      .shell:not(.bot-picker-open) .studio-bot-avatar { display:none; }
      .shell:not(.bot-picker-open) .top-actions :is(.admin-chip,.theme-toggle-button,.studio-exit) {
        display:grid; grid-template-columns:var(--icon-column) minmax(0,1fr); justify-content:start;
        width:100%; height:clamp(42px,3vw,56px); padding:0; gap:0; color:var(--ink);
        text-align:left; white-space:nowrap; overflow:hidden; font-size:clamp(14px,1vw,19px);
        font-weight:550; border:0; box-shadow:none; -webkit-backdrop-filter:none; backdrop-filter:none; border-radius:13px; background:none;
      }
      .shell:not(.bot-picker-open) .top-actions :is(.studio-exit,.theme-toggle-button) svg {
        width:1.5em; height:1.5em; color:var(--muted); justify-self:center;
      }
      .shell:not(.bot-picker-open) .top-actions .theme-toggle-button svg { color:var(--primary); }
      .shell:not(.bot-picker-open) .admin-chip .admin-avatar {
        justify-self:center; width:clamp(32px,2.32vw,42px); height:clamp(32px,2.32vw,42px); font-size:1.06em;
      }
      .shell:not(.bot-picker-open) .admin-popover {
        inset:auto auto 0 calc(100% + var(--rail-pad) + 10px); max-height:calc(100dvh - 42px);
      }
      .shell:not(.bot-picker-open) .top-actions :is(.studio-exit:hover,.admin-chip:hover,.admin-chip[aria-expanded="true"],.theme-toggle-button:hover) {
        background:var(--primary-soft); color:var(--primary-dark);
      }
      .shell:not(.bot-picker-open) .admin-chip[aria-expanded="true"] .admin-avatar {
        box-shadow:0 0 0 2px var(--panel),0 0 0 4px var(--primary);
      }
      .shell:not(.bot-picker-open) .rail-open .studio-robot {
        display:grid; grid-template-columns:var(--icon-column) minmax(0,1fr);
        width:100%; height:auto; gap:inherit; column-gap:0; padding:0; overflow:hidden;
        border:0; background:none; box-shadow:none; border-radius:0; -webkit-backdrop-filter:none; backdrop-filter:none;
      }
      .shell:not(.bot-picker-open) .rail-open .studio-robot-name { justify-items:start; }
      .shell:not(.bot-picker-open) .rail-open .studio-robot strong { font-size:clamp(14px,1vw,19px); }
      .shell:not(.bot-picker-open) .rail-open .studio-bot-avatar {
        display:grid; width:clamp(32px,2.32vw,42px); height:clamp(32px,2.32vw,42px); justify-self:center;
      }
      .shell:not(.bot-picker-open) .rail-open .studio-exit { grid-column:1/-1; }
      .shell:not(.bot-picker-open) .rail-open .studio-exit span,
      .shell:not(.bot-picker-open) .rail-open #admin-name { display:block; min-width:0; max-width:none; }
      .rail-open .theme-toggle-button::after { content:"切换主题"; }
      body:not(.msg-mobile-chat-view):has(#console-dock:not([hidden])) > #toast { bottom:1.4rem; }
      body.messages-workspace .main { padding:.5rem var(--studio-space) .6rem; }
      /* 远景图上下各半为日景、夜景，宽度至少覆盖单幅高度，防止接缝进入视口。 */
      body.messages-workspace .shell::before {
        background:linear-gradient(#eff6ff33,#e9f4ff21),url("./horizons.webp") center top/max(100%,184dvh) auto no-repeat,var(--sky-start);
      }
      :root[data-theme="dark"] body.messages-workspace .shell::before {
        background:linear-gradient(#09173940,#05153142),url("./horizons.webp") center bottom/max(100%,184dvh) auto no-repeat,var(--sky-start);
      }
      :root body.messages-workspace .msg-shell {
        --msg-pane-gap:clamp(12px,.78vw,20px);
        overflow:visible; gap:var(--msg-pane-gap); background:transparent;
      }
      :root body.messages-workspace .msg-panel {
        border:1px solid var(--glass-edge); border-radius:var(--card-radius); box-shadow:var(--glass-shadow);
      }
      .messages-workspace .msg-chats { border-radius:0 0 var(--card-radius) var(--card-radius); }
      .messages-workspace .msg-work { overflow:hidden; }
      .messages-workspace .msg-list-resizer { right:calc(-1 * var(--msg-pane-gap)); width:var(--msg-pane-gap); }
      .messages-workspace .msg-list-resizer::before { left:50%; width:3px; }
    }
    /* 无鼠标的平板保留可读标签，键盘操作仍可展开。 */
    @media (min-width:761px) and (any-hover:none) {
      .topbar:not(.rail-open) .studio-nav a {
        --dock-icon:clamp(25px,3.8dvh,36px); display:flex; justify-content:center; font-size:clamp(12px,.75vw,15px);
        height:auto; min-height:max(51px,var(--dock-step)); gap:1px; flex-direction:column;
      }
      .topbar:not(.rail-open) .studio-nav .studio-nav-label { opacity:1; }
    }
    @media (min-width:761px) and (max-height:660px) {
      .shell:not(.bot-picker-open) .studio-brand { height:56px; gap:1px; }
      .shell:not(.bot-picker-open) .topbar .mantou-mark { width:31px; }
      .shell:not(.bot-picker-open) .studio-nav { padding-block:5px; }
      .shell:not(.bot-picker-open) .top-actions { padding-block:6px; gap:2px; }
      .shell:not(.bot-picker-open) .top-actions :is(.studio-exit,.theme-toggle-button) { height:36px; }
    }
    @media (min-width:761px) and (max-height:545px) {
      .shell:not(.bot-picker-open) .studio-brand { height:44px; }
      .shell:not(.bot-picker-open) .topbar:not(.rail-open) .mantou-mark { display:none; }
      .shell:not(.bot-picker-open) .top-actions { display:grid; grid-template-columns:1fr 1fr; }
      .shell:not(.bot-picker-open) .topbar .studio-robot { display:contents; }
      .shell:not(.bot-picker-open) .topbar .studio-bot-avatar { display:none; }
      .shell:not(.bot-picker-open) :is(.admin-menu,.studio-robot-name) { grid-column:1/-1; }
      .shell:not(.bot-picker-open) .rail-open .studio-robot-name { justify-items:center; }
      .shell:not(.bot-picker-open) .topbar .top-actions :is(.studio-exit,.theme-toggle-button) {
        grid-column:auto; display:flex; justify-content:center;
      }
      .shell:not(.bot-picker-open) .topbar .studio-exit span,.rail-open .theme-toggle-button::after { display:none; }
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
      .topbar .admin-chip .admin-avatar { font-size:0.9375rem; }
      .admin-popover { font-size:15px; width:254px; }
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
        box-shadow:var(--glass-shadow),0 -4px 24px #19479712;
      }
      /* 底栏和“更多”各自取样背景，避免上方菜单隔着父级模糊层透出文字。 */
      .studio-nav::before {
        content:""; position:absolute; inset:0; z-index:-1; pointer-events:none;
        background:var(--glass); border-radius:inherit;
        -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
      }
      .studio-nav a,.studio-menu { flex:1; min-width:0; font-size:0.75rem; gap:0.1875rem; padding:0.1875rem; border-radius:18px; }
      .studio-menu { display:flex; }
      .studio-menu svg { width:var(--dock-icon); height:var(--dock-icon); padding:0.3125rem; }
      .studio-nav .studio-item-art { margin-top:0; }
      .studio-nav a[aria-current="page"] .studio-item-art { transform:translateY(-2px) scale(1.05); }
      .studio-nav a[aria-current="page"]::after { bottom:-3px; }
      .studio-more {
        display:none; position:absolute; bottom:calc(100% + 10px); left:0; right:0;
        border-radius:23px; padding:0.5rem; background:var(--sheet); border:1px solid var(--glass-edge);
        -webkit-backdrop-filter:var(--glass-overlay-filter); backdrop-filter:var(--glass-overlay-filter);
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
