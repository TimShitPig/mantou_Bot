"""机器人选择与全景总览。场景随主题切换，统计信息复用实际服务数据。"""

总览外观 = """
    /* 选择页占满顶栏以外的空间，只有超出可用高度的机器人清单滚动。 */
    .shell.bot-picker-open::before {
      background:var(--cover) 61% 35% / cover no-repeat,var(--portrait-wash);
    }
    body .shell.bot-picker-open > .main {
      display:flex; padding-block:clamp(4px,.7dvh,12px) max(var(--studio-space),env(safe-area-inset-bottom));
    }
    .studio-picker {
      --muted:var(--glass-muted); --picker-pad:clamp(14px,1.55vw,1.55rem);
      display:flex; flex:1; flex-direction:column; min-height:0; min-width:0;
      border-radius:clamp(22px,2.25vw,36px); padding:var(--picker-pad); border:1px solid var(--glass-edge);
      box-shadow:var(--glass-shadow); background:var(--glass); -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    .studio-picker-banner {
      display:flex; align-items:center; justify-content:space-between; gap:.5rem;
      margin:0 0 min(2dvh,.85rem); flex:none;
    }
    .studio-picker-banner .studio-kicker { font-size:.7rem; font-weight:750; letter-spacing:.18em; }
    .studio-picker-banner h1 {
      display:flex; align-items:center; gap:.36rem; margin:.12rem 0 0;
      font-size:clamp(1.625rem,2.65vw,2.15rem); letter-spacing:.025em; line-height:1.32;
    }
    .studio-picker-banner .sky-stars { align-self:flex-start; width:.8em; height:.8em; }
    .studio-picker-actions { display:flex; align-items:center; gap:.75rem; flex:none; }
    .studio-picker-actions svg { width:1.0625rem; height:1.0625rem; stroke-width:2; }
    .studio-picker-count { color:var(--muted); font-size:.8rem; font-variant-numeric:tabular-nums; }
    .bot-profile-list {
      flex:1; min-width:0; min-height:0; display:grid;
      grid-template-columns:repeat(auto-fit,minmax(min(100%,max(10rem,22%)),1fr));
      grid-auto-rows:minmax(max-content,1fr); gap:clamp(.58rem,1.2vw,1rem);
      overflow:auto; overscroll-behavior:contain;
      scrollbar-color:color-mix(in srgb,var(--primary) 50%,transparent) transparent;
      margin:-7px; padding:7px; scroll-padding-block:7px;
    }
    .bot-selector-item,.bot-selector-empty {
      border:1px solid var(--glass-edge); border-radius:clamp(14px,1.3vw,22px); color:var(--ink);
      padding:.58rem .76rem; background:var(--glass-inset); box-shadow:var(--glass-rim);
    }
    .bot-selector-item {
      position:relative; display:grid; grid-template-columns:minmax(0,1fr); align-content:center; container-type:inline-size;
      align-items:center; justify-items:center; min-width:0; row-gap:.45rem; text-align:center;
    }
    .bot-selector-item:focus-visible { outline:2px solid var(--primary); outline-offset:2px; }
    .bot-selector-item:disabled { cursor:progress; opacity:.75; }
    .bot-selector-item[data-bot-unavailable="true"] { cursor:not-allowed; }
    .bot-selector-item:not(:disabled):hover {
      background:var(--hover); border-color:var(--primary); box-shadow:var(--button-shadow);
    }
    .bot-selector-avatar {
      position:relative; display:grid; place-items:center; overflow:hidden;
      width:clamp(2.4rem,min(26cqw,8.5dvh),4rem); aspect-ratio:1;
      background:var(--primary-soft); color:var(--primary); font-weight:700; border-radius:50%; font-size:1.1875rem;
    }
    .bot-selector-avatar img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }
    .bot-selector-copy { display:grid; gap:.12rem; min-width:0; width:100%; }
    .bot-selector-title { display:flex; align-items:center; justify-content:center; gap:.5rem; min-width:0; }
    .bot-selector-title strong { font-size:1.02rem; line-height:1.4; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .bot-selector-status { flex:none; gap:.28rem; }
    .bot-selector-id { color:var(--muted); font-size:.75rem; line-height:1.35; overflow-wrap:anywhere; }
    .bot-selector-arrow {
      position:absolute; top:.65rem; right:.65rem; display:grid; place-items:center;
      width:1.55rem; height:1.55rem; border-radius:50%; background:var(--raised); color:var(--primary);
    }
    .bot-selector-arrow svg { width:1rem; height:1rem; }
    .bot-selector-item:not(:disabled):hover .bot-selector-arrow { color:white; background:var(--accent-fill); }
    .bot-selector-stats {
      display:grid; width:min(100%,19rem); grid-template-columns:repeat(2,minmax(0,1fr)); align-items:center;
      font-variant-numeric:tabular-nums; min-width:0; margin-top:.14rem; padding-top:.54rem; border-top:1px solid var(--line);
    }
    .bot-selector-stat {
      display:flex; flex-wrap:wrap; align-items:center; justify-content:center; gap:0 .32rem;
      color:var(--muted); font-size:.75rem; white-space:nowrap;
    }
    .bot-selector-stat + .bot-selector-stat { border-left:1px solid var(--line); }
    .bot-selector-stat > span { display:flex; align-items:center; gap:.32rem; }
    .bot-selector-stat svg { flex:none; width:.94rem; height:.94rem; }
    .bot-selector-stat strong { font-size:.84rem; font-weight:650; color:var(--ink); white-space:normal; overflow-wrap:anywhere; }
    /* 单行时放大资料区，避免少量账号在宽卡中显得分散。 */
    .bot-profile-list:not(:has(> :nth-child(5))) .bot-selector-item { container-name:picker-feature; }
    @container picker-feature (min-width:18rem) {
      .bot-selector-avatar { width:clamp(3rem,min(25cqw,15dvh),6.5rem); font-size:1.65rem; }
      .bot-selector-title strong { font-size:1.2rem; }
      .bot-selector-title,.bot-selector-stats { margin-top:.45rem; }
      .bot-selector-id,.bot-selector-status,.bot-selector-stat { font-size:.84rem; }
      .bot-selector-stat strong { font-size:.96rem; }
    }
    .bot-selector-empty { display:grid; place-items:center; grid-column:1 / -1; text-align:center; color:var(--muted); }
    .bot-picker-error:not([hidden]) {
      max-height:30%; flex:none; overflow:auto; overflow-wrap:anywhere;
      color:var(--danger); background:var(--danger-bg); margin:0 0 .62rem; padding:.5rem .75rem; border-radius:14px;
    }
    @media (max-aspect-ratio:9/10), (max-width:599px) {
      .shell.bot-picker-open::before { background-position:82% top; }
      .bot-profile-list { grid-template-columns:repeat(auto-fit,minmax(min(100%,max(8rem,34%)),1fr)); }
    }
    @media (min-width:600px) and (max-width:760px) and (min-aspect-ratio:1/1) {
      .bot-profile-list { grid-template-columns:repeat(auto-fit,minmax(22%,1fr)); }
    }
    @media (max-width:760px) {
      .shell.bot-picker-open { --studio-space:10px; }
      .studio-picker { --picker-pad:12px; }
      .studio-picker-banner h1 { font-size:1.5rem; }
      .studio-picker-actions { gap:.35rem; }
      .bot-selector-item { padding:.56rem .48rem; row-gap:.3rem; }
      .bot-selector-avatar { width:2.65rem; }
      .bot-selector-title { gap:.3rem; }
      .bot-selector-title strong { font-size:.94rem; }
      .bot-selector-id,.bot-selector-status { font-size:.72rem; }
      .bot-selector-arrow { top:.42rem; right:.4rem; width:1.3rem; height:1.3rem; }
      .bot-selector-stats { margin-top:.12rem; padding-top:.42rem; }
      .bot-selector-stat,.bot-selector-stat > span { gap:.2rem; }
      .bot-selector-stat svg { width:.82rem; height:.82rem; }
    }
    @container (max-width:8.5rem) {
      .bot-selector-stat svg { display:none; }
      .bot-selector-title strong { font-size:.86rem; }
      .bot-selector-stat { font-size:.7rem; }
      .bot-selector-stat strong { font-size:.78rem; }
    }
    @media (max-width:440px) {
      .studio-picker-count { display:none; }
      #bot-picker-refresh { padding-inline:.56rem; }
    }
    @media (max-width:760px) and (max-height:780px) {
      .studio-picker { padding-block:10px; }
      .bot-selector-item { padding-block:.4rem; row-gap:.2rem; }
      .bot-selector-avatar { width:2.24rem; }
      .bot-selector-stats { margin-top:0; padding-top:.28rem; }
    }
    @media (max-width:340px) {
      .bot-selector-item { padding-block:.29rem; }
      .studio-picker-banner .studio-kicker { display:none; }
      .studio-picker-banner h1 { font-size:1.32rem; margin:0; }
      #bot-picker-refresh { padding-inline:.38rem; }
    }
    @media (max-width:319px) {
      .bot-picker-open .topbar .mantou-mark { display:none; }
    }
    @media (max-height:560px) {
      .shell.bot-picker-open { --top-height:clamp(58px,3.35rem,88px); }
      body .shell.bot-picker-open > .main { padding-bottom:max(8px,env(safe-area-inset-bottom)); }
      .studio-picker { padding-block:10px; }
      .bot-profile-list { container:compact-picker / inline-size; }
      .studio-picker-banner { margin-bottom:9px; }
      .studio-picker-banner .studio-kicker { display:none; }
      .studio-picker-banner h1 { margin:0; font-size:1.42rem; }
    }

    /* 窗口很矮或桌面列表超过两排时，卡片改为左右排列，保留完整统计。 */
    @media (min-width:761px) {
      .bot-profile-list:has(> :nth-child(9)) { container:compact-picker / inline-size; }
    }
    @container compact-picker (min-width:37.5rem) {
      .bot-selector-item { grid-template-columns:auto minmax(0,1fr); gap:.3rem .42rem; padding-inline:.55rem; text-align:left; }
      .bot-selector-avatar { width:2.18rem; }
      .bot-selector-arrow { display:none; }
      .bot-selector-title { justify-content:flex-start; flex-wrap:wrap; row-gap:0; margin-top:0; }
      .bot-selector-stats { grid-column:1/-1; margin-top:0; padding-top:.34rem; }
    }

    /* 桌面中央留给书与人物，左边是快捷操作，右边是服务清单。 */
    .shell:has(#page-dashboard:not([hidden])):not(.bot-picker-open)::before {
      background:
        radial-gradient(ellipse 42% 65% at 0 46%,var(--sky-start) 6%,color-mix(in srgb,var(--sky-start) 87%,transparent) 45%,transparent),
        linear-gradient(100deg,color-mix(in srgb,var(--sky-start) 65%,transparent),transparent 30%),
        var(--scene) center 23% / cover no-repeat, var(--sky-start);
    }
    .shell .studio-brand {
      padding:0.3125rem 1rem 0.3125rem 0.5rem; background:var(--glass); border:1px solid var(--glass-edge);
      box-shadow:var(--glass-shadow); border-radius:32px; -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
    }
    .shell .mantou-mark { width:2.625rem; }
    body:not(.messages-workspace) .shell:not(.bot-picker-open) .main:has(#page-dashboard:not([hidden])) { padding-top:0; }
    body:not(.messages-workspace) #console-workspace:has(#page-dashboard:not([hidden])) { width:100%; }
    .studio-dashboard:not([hidden]) {
      display:grid; align-items:center; grid-template-columns:minmax(0,1fr) clamp(18.625rem,28vw,25.5rem);
      min-height:calc(100vh - var(--top-height) - var(--dock-space));
      min-height:calc(100dvh - var(--top-height) - var(--dock-space)); padding:24px 0;
    }
    .dash-welcome { margin-left:1.2vw; width:max-content; max-width:31vw; }
    .dash-date,.dash-actions,.dash-guide,.dash-uptime,.dash-snap h3,.dash-report > h2 { display:flex; align-items:center; }
    .dash-date { gap:8px; color:var(--primary-dark); font-size:clamp(0.8125rem,1.06vw,1.0625rem); font-weight:650; }
    .dash-date svg,.dash-guide svg { width:18px; height:18px; }
    .dash-welcome h1 {
      position:relative; display:grid; margin:.37em 0 .2em;
      font-size:clamp(2.6875rem,4.3vw,4.875rem); line-height:1.21; letter-spacing:.02em;
      text-shadow:1px 2px 14px var(--sky-start);
    }
    .dash-welcome h1 span { font-size:.72em; line-height:1.55; font-weight:700; }
    .dash-welcome h1 strong {
      color:var(--primary-dark); font-weight:800; overflow:hidden; white-space:nowrap; text-overflow:ellipsis;
    }
    .dash-welcome h1 .sky-stars { position:absolute; width:.86em; height:.86em; left:2.2em; top:0; }
    .dash-welcome p { margin:0; font-size:clamp(1rem,1.45vw,1.375rem); font-weight:500; letter-spacing:.05em; }
    .dash-actions { gap:12px; margin:clamp(26px,4vh,52px) 0 12px; }
    .dash-actions a {
      display:inline-flex; align-items:center; justify-content:center; gap:9px;
      height:clamp(48px,3.9vw,60px); padding:0 clamp(19px,1.65vw,32px);
      border-radius:30px; font-size:clamp(0.9375rem,1.15vw,1.1875rem); font-weight:700; white-space:nowrap;
      color:white; background:linear-gradient(120deg,#385add,#2876ea); text-decoration:none;
      border:1px solid #ffffff66; box-shadow:0 7px 22px #225be83d,inset 0 1px 0 #ffffff50;
    }
    .dash-actions a + a {
      color:var(--primary-dark); background:var(--glass); border-color:var(--glass-edge); box-shadow:var(--glass-shadow);
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
    }
    .dash-actions a svg { width:1.35em; height:1.35em; stroke-width:1.8; }
    .dash-actions a:first-child:hover { background:var(--accent-hover); }
    .dash-actions a + a:hover { background:var(--panel); }
    .dash-guide {
      width:fit-content; line-height:44px; gap:8px; font-size:0.875rem; font-weight:600;
      color:var(--ink); text-decoration:none;
    }
    .dash-guide svg:last-child { margin-left:2px; }
    .dash-guide:hover { color:var(--primary-dark); text-decoration:underline; }
    .dash-report {
      --muted:var(--glass-muted); --report-pad:clamp(15px,1.4vw,1.5rem); min-width:0; padding:var(--report-pad);
      border:1px solid var(--glass-edge); background:var(--glass); box-shadow:var(--glass-shadow);
      border-radius:26px; -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    .dash-report > h2 {
      gap:8px; margin:0 0 9px; padding:0 3px; font-size:clamp(1.1875rem,1.55vw,1.5rem);
      line-height:1.55; letter-spacing:.025em;
    }
    .dash-report > h2::after { content:""; flex:1; margin-left:7px; height:1px; background:linear-gradient(90deg,var(--edge),transparent); }
    .dash-service {
      display:grid; align-items:center; min-height:clamp(3.25rem,7.9vh,4.7rem);
      grid-template-columns:auto minmax(0,1fr) auto auto; gap:9px; padding:8px 4px;
      line-height:1.45; border-radius:14px; color:var(--ink); text-decoration:none;
    }
    .dash-service .studio-item-art { --dock-icon:clamp(30px,2.25vw,40px); margin-right:3px; }
    .dash-service > span:nth-child(2) { font-weight:650; font-size:0.9375rem; }
    .dash-service small { display:block; margin-top:1px; font-size:0.75rem; color:var(--muted); font-weight:400; overflow-wrap:anywhere; }
    .dash-service strong {
      color:var(--primary-dark); font-size:0.875rem; font-weight:650; max-width:7.8em;
      text-align:right; overflow-wrap:anywhere; font-variant-numeric:tabular-nums;
    }
    .dash-service > svg,.dash-snap h3 svg:last-child { width:15px; height:15px; color:var(--muted); }
    .dash-service:hover { background:var(--hover); }
    .dash-snap {
      display:block; margin-top:13px; text-decoration:none; color:var(--ink);
      border:1px solid var(--glass-edge); border-radius:18px; padding:15px; background:var(--glass-inset); box-shadow:var(--glass-rim);
    }
    .dash-snap:hover { border-color:var(--edge); }
    .dash-snap h3 { margin:0; font-size:0.9375rem; font-weight:650; gap:8px; }
    .dash-snap h3 svg:first-child { width:19px; height:19px; color:var(--primary); stroke-width:2; }
    .dash-snap h3 svg:last-child { margin-left:auto; }
    .dash-resources { display:grid; gap:10px; margin:13px 0; }
    .dash-resources > div { display:grid; grid-template-columns:1fr auto; gap:5px; align-items:center; color:var(--muted); font-size:0.8125rem; }
    .dash-resources strong,.dash-uptime strong { font-weight:650; color:var(--ink); font-variant-numeric:tabular-nums; overflow-wrap:anywhere; }
    .dash-resources div progress:not([hidden]) { height:6px; background:var(--edge); }
    .dash-uptime { border-top:1px solid var(--edge); padding-top:11px; gap:6px; font-size:0.75rem; color:var(--muted); }
    .dash-uptime svg { width:15px; height:15px; flex:none; }
    .dash-uptime strong { margin-left:auto; text-align:right; }
    @media (prefers-reduced-motion:no-preference) {
      .bot-selector-item,.dash-actions a,.dash-service,.dash-snap { transition:transform .2s,background-color .2s,border-color .2s; }
      @media (hover:hover) {
        .bot-selector-item:not(:disabled):hover,.dash-actions a:hover { transform:translateY(-3px); }
        .dash-service:hover { transform:translateX(-3px); }
      }
    }
    @media (min-width:981px) and (max-height:790px) {
      .studio-dashboard:not([hidden]) { padding:10px 0; }
      .dash-report { --report-pad:16px; }
      .dash-service { min-height:50px; padding-block:6px; }
      .dash-snap { padding:12px; margin-top:10px; }
      .dash-resources { gap:9px; margin:10px 0; }
      .dash-uptime { padding-top:8px; }
    }
    @media (min-width:981px) and (max-width:1170px) {
      .dash-actions { gap:9px; }
      .dash-actions a { padding:0 15px; }
      .dash-welcome { margin-left:0; }
    }

    /* 竖屏在人物下方展开清单，窄屏不把正文叠在脸上。 */
    @media (max-aspect-ratio:6/5),(max-width:599px) {
      .shell:has(#page-dashboard:not([hidden])):not(.bot-picker-open)::before {
        position:absolute; inset:0 0 auto; height:var(--portrait-height); mask-image:linear-gradient(to top,transparent,#000 20%);
        background:linear-gradient(to top,var(--bg),transparent 37%),var(--scene) center top / cover no-repeat,var(--sky-start);
      }
      @media (max-width:760px) {
        body:not(.messages-workspace) .shell:has(#page-dashboard:not([hidden])):not(.bot-picker-open) {
          height:auto; min-height:100dvh; grid-template-rows:var(--top-height) 1fr var(--dock-space);
        }
        body:not(.messages-workspace) .shell:has(#page-dashboard:not([hidden])):not(.bot-picker-open) .main { overflow:visible; }
      }
      .shell:has(#page-dashboard:not([hidden])) {
        position:relative; background:var(--portrait-wash); --portrait-height:clamp(460px,62vw,680px);
      }
      .studio-dashboard:not([hidden]) {
        display:flex; flex-direction:column; align-items:stretch; min-height:0; gap:20px; padding:0;
        max-width:790px; margin:auto;
      }
      .dash-welcome {
        margin:calc(var(--portrait-height) - var(--top-height) - 130px) 0 0;
        max-width:none; width:auto; display:grid; grid-template-columns:minmax(0,1fr) auto; gap:5px;
        align-items:center; padding:16px 20px; background:var(--glass); -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
        border:1px solid var(--glass-edge); box-shadow:var(--glass-shadow); border-radius:24px;
      }
      .dash-date { font-size:0.8125rem; }
      .dash-welcome h1 { min-width:0; grid-row:2; margin:0; font-size:1.625rem; display:flex; line-height:1.45; }
      .dash-welcome h1 span { font-size:1em; white-space:nowrap; line-height:inherit; }
      .dash-welcome h1 .sky-stars { position:static; }
      .dash-welcome p { display:none; }
      .dash-actions { grid-area:1 / 2 / 3 / 3; margin:0; }
      .dash-actions a { padding:0 17px; font-size:0.875rem; height:45px; }
      .dash-guide { grid-area:3 / 1 / auto / -1; }
      .dash-report { background:var(--sheet); padding:20px; }
      .dash-services { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); column-gap:22px; }
      .dash-resources { grid-template-columns:repeat(2,minmax(0,1fr)); gap:20px; }
    }
    @media (max-width:690px) and (max-aspect-ratio:6/5),(max-width:599px) {
      .shell:has(#page-dashboard:not([hidden])) { --portrait-height:clamp(312px,min(96vw,50svh),470px); }
      .shell .studio-brand {
        padding:4px 10px 4px 5px; border-radius:22px;
      }
      .shell .mantou-mark { width:34px; }
      .studio-dashboard:not([hidden]) { gap:14px; }
      .dash-welcome {
        padding:16px; border-radius:21px;
        margin-top:calc(var(--portrait-height) - var(--top-height) - 92px);
      }
      .dash-date { font-size:0.75rem; gap:6px; }
      .dash-date svg { width:15px; height:15px; }
      .dash-welcome h1 { grid-column:1 / -1; font-size:1.5rem; }
      .dash-welcome h1 .sky-stars { width:.9em; height:.9em; }
      .dash-welcome .dash-guide { grid-area:1 / 2; font-size:0.75rem; line-height:1.3; gap:4px; color:var(--primary); position:relative; }
      .dash-guide::before { content:""; position:absolute; inset:-14px 0; }
      .dash-guide svg { width:15px; height:15px; }
      .dash-guide svg:first-child { display:none; }
      .dash-actions { grid-area:3 / 1 / 4 / -1; margin-top:8px; gap:10px; }
      .dash-actions a { flex:1; padding:0 10px; gap:7px; font-size:0.875rem; }
      .dash-actions a + a { background:var(--primary-soft); box-shadow:none; -webkit-backdrop-filter:none; backdrop-filter:none; }
      .dash-report { padding:var(--card-pad); background:var(--glass); border-radius:21px; }
      .dash-report > h2 { margin-bottom:7px; font-size:1.125rem; }
      .dash-services { grid-template-columns:1fr; }
      .dash-service { padding:9px 3px; }
      .dash-service + .dash-service { border-top:1px solid var(--line); border-radius:0; }
      .dash-service small { font-size:0.75rem; }
      .dash-resources { gap:13px; }
      .dash-uptime { padding-top:10px; }
    }
    @media (max-width:375px) {
      .shell:not(.bot-picker-open) .studio-brand { padding:4px 9px; }
      .dash-welcome { padding:14px; }
      .dash-welcome h1 { font-size:1.375rem; }
      .dash-service { gap:6px; }
      .dash-service strong { font-size:0.8125rem; }
      .dash-snap { padding:12px; }
      .dash-resources { grid-template-columns:1fr; }
    }
    /* 横屏手机和缩短的嵌入窗口依旧在首屏提供常用操作。 */
    @media (min-width:600px) and (max-height:689px) and (aspect-ratio > 6/5),
           (min-width:761px) and (max-width:980px) and (aspect-ratio > 6/5) {
      @media (max-width:760px) {
        .shell:has(#page-dashboard:not([hidden])):not(.bot-picker-open) {
          --top-height:60px; --dock-icon:34px; --dock-space:81px; --dock-bottom:8px;
        }
      }
      .studio-dashboard:not([hidden]) { padding:6px 0; grid-template-columns:minmax(0,1fr) clamp(224px,30vw,318px); }
      .dash-welcome { margin:0; max-width:33vw; }
      .dash-welcome h1 { font-size:clamp(1.6875rem,4vw,2.6875rem); margin:.19em 0; }
      .dash-date { font-size:0.75rem; gap:5px; }
      .dash-welcome p { font-size:0.875rem; }
      .dash-actions { margin:18px 0 0; gap:8px; }
      .dash-actions a { padding-inline:12px; gap:5px; font-size:0.8125rem; height:44px; }
      .dash-guide { font-size:0.75rem; }
      .dash-report { padding:13px; border-radius:18px; }
      .dash-report > h2 { font-size:1rem; margin:0 0 4px; }
      .dash-service { padding:4px 0; min-height:44px; gap:5px; }
      .dash-service .studio-item-art { --dock-icon:25px; }
      .dash-service > span:nth-child(2),.dash-service strong { font-size:0.8125rem; }
      .dash-service small { font-size:0.6875rem; }
      .dash-snap { padding:9px 10px; margin-top:7px; border-radius:12px; }
      .dash-snap h3 { font-size:0.8125rem; }
      .dash-resources { margin:8px 0; gap:7px; }
      .dash-uptime { padding-top:7px; flex-wrap:wrap; }
      .dash-resources > div,.dash-uptime { font-size:0.75rem; }
    }
    @media (min-width:600px) and (max-height:485px) and (aspect-ratio > 6/5) {
      @media (max-width:760px) {
        .shell:has(#page-dashboard:not([hidden])):not(.bot-picker-open) {
          --top-height:57px; --dock-space:74px; --dock-icon:29px;
        }
      }
      .shell:has(#page-dashboard:not([hidden])):not(.bot-picker-open)::before {
        background-position:center,center,center 18%;
      }
      .studio-dashboard:not([hidden]) { align-items:start; padding-block:4px; }
      .dash-service .studio-item-art { --dock-icon:22px; margin:0; }
      .dash-service small { letter-spacing:-.01em; }
      .dash-report { max-height:calc(100dvh - var(--top-height) - var(--dock-space) - 8px); overflow:auto; padding:10px; }
      .dash-welcome { align-self:center; }
      .dash-welcome p { display:none; }
      .dash-actions { margin-top:10px; }
      .dash-actions a { padding:0 12px; }
      .dash-actions svg { display:none; }
      .dash-service > svg { width:11px; }
    }
"""
