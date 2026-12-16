"""登录和工作台共用的主题色、字体、标记和本地插画。"""

新版外观样式 = """
    :root {
      /* 以当前 AstrBot 插件视口为准。窄屏采用浏览器字号，桌面随可用宽度增大。 */
      font-size:clamp(100%,calc(62.5% + .89vw),240%);
      color-scheme:light;
      --brand-sans:"Segoe UI","PingFang SC","Microsoft YaHei UI","Microsoft YaHei","Noto Sans CJK SC",system-ui,sans-serif;
      --studio-canvas:#f2f6fd;
      --studio-card:#fff;
      --studio-ink:#19294a;
      --studio-muted:#556986;
      --studio-border:#dfe7f3;
      --studio-accent:#315dcc;
      --studio-accent-strong:#224ab4;
      --studio-button-fill:#3464e8;
      --studio-button-hover:#2350d3;
      --studio-accent-soft:#e9f0ff;
      --studio-soft:#f5f8fd;
      --studio-wash:#edf4ff;
      --studio-hover:#edf3ff;
      --studio-peach:#fff1db;
      --studio-peach-ink:#a4560a;
      --studio-mint:#ddf7f0;
      --studio-mint-ink:#087660;
      --iris-bg:#f1ecff;
      --iris-ink:#7650ca;
      --danger:#be3854;
      --danger-bg:#fff0f3;
      --danger-line:#f6c6d0;
      --edge:#c7d4e9;
      --ok-dot:#10b98b;
      --switch-track:#bac8dc;
      --studio-shadow:0 3px 12px #224a9008,0 1px 3px #224a9005;
      --studio-float-shadow:0 14px 42px #1c41921a,0 3px 9px #1c41920a;
      --button-shadow:0 5px 14px #235cf32b;
      --cover:url("./day.webp");
      --scene:url("./sunrise.webp");
      --library:url("./library.webp");
      --glass:#f9fcfff0; --glass-edge:#ffffffd9; --sheet:#f5f9fff5;
      --sky-start:#e6f4ff;
      --sky-end:#c9e4ff;
    }
    :root[data-theme="dark"] {
      color-scheme:dark;
      --studio-canvas:#0d1528;
      --studio-card:#16223a;
      --studio-ink:#eff5ff;
      --studio-muted:#a3b5d2;
      --studio-border:#2a3b58;
      --studio-accent:#93b9ff;
      --studio-accent-strong:#b7d3ff;
      --studio-button-fill:#3b65dd;
      --studio-button-hover:#345ccf;
      --studio-accent-soft:#233963;
      --studio-soft:#1a2945;
      --studio-wash:#1c3054;
      --studio-hover:#213453;
      --studio-peach:#412f26;
      --studio-peach-ink:#ffc773;
      --studio-mint:#143e42;
      --studio-mint-ink:#72e1c5;
      --iris-bg:#312e55;
      --iris-ink:#c1acff;
      --danger:#ff93aa;
      --danger-bg:#44273a;
      --danger-line:#754054;
      --edge:#3a5073;
      --ok-dot:#47dcb2;
      --switch-track:#465c80;
      --studio-shadow:0 4px 16px #00071817;
      --studio-float-shadow:0 16px 48px #01061566,0 3px 9px #01061533;
      --button-shadow:0 5px 15px #09112d5c;
      --cover:url("./night.webp");
      --scene:url("./moonrise.webp");
      --library:url("./starlight.webp");
      --glass:#111e3be8; --glass-edge:#adcfff50; --sheet:#101d37f5;
      --sky-start:#182e56;
      --sky-end:#233971;
    }
    /* 业务组件和对话框沿用同一套语义色，切换主题时无需重建节点。 */
    body {
      --bg:var(--studio-canvas); --panel:var(--studio-card); --line:var(--studio-border);
      --ink:var(--studio-ink); --muted:var(--studio-muted); --soft:var(--studio-muted);
      --raised:var(--studio-soft); --input:var(--studio-soft); --hover:var(--studio-hover);
      --primary:var(--studio-accent); --primary-dark:var(--studio-accent-strong);
      --primary-soft:var(--studio-accent-soft); --accent-fill:var(--studio-button-fill);
      --accent-hover:var(--studio-button-hover); --shadow:var(--studio-shadow);
      --mint:var(--studio-mint); --mint-ink:var(--studio-mint-ink); --peach:var(--studio-peach);
      --peach-ink:var(--studio-peach-ink); --yellow:var(--peach); --yellow-ink:var(--peach-ink);
      --pink:var(--danger-bg); --pink-ink:var(--danger);
      margin:0; color:var(--ink); background:var(--bg);
      font:0.875rem/1.55 var(--brand-sans);
      -webkit-font-smoothing:antialiased;
    }
    *,*::before,*::after { box-sizing:border-box; }
    button,input,select,textarea { font:inherit; }
    button,select { cursor:pointer; }
    button:disabled { cursor:not-allowed; }
    button,a,input,select,textarea { -webkit-tap-highlight-color:transparent; }
    :focus-visible { outline:3px solid var(--primary); outline-offset:3px; }
    ::selection { color:var(--ink); background:var(--primary-soft); }
    input,textarea,[contenteditable="true"] { caret-color:var(--primary); }
    .mantou-mark {
      display:block; width:47px; aspect-ratio:60/52; flex:none;
      background:url("./mantou.svg") center/contain no-repeat;
    }
    .mantou-brand { display:flex; align-items:center; gap:10px; min-width:0; }
    .mantou-brand strong { display:block; font-size:1.3125rem; line-height:1.25; letter-spacing:.01em; white-space:nowrap; }
    .mantou-brand b { font-weight:800; color:var(--primary); }
    .theme-symbol { width:20px; height:20px; flex:none; }
    :root[data-theme="light"] .sun-icon,:root[data-theme="dark"] .moon-icon { display:none; }
    .sky-stars { width:1em; height:1em; color:#ffb72b; vertical-align:top; flex:none; }
    :root[data-theme="dark"] .sky-stars { color:#ffda83; }
    /* 只合成整页主题快照；聊天媒体和滚动容器继续复用原节点。 */
    html.theme-updating *,html.theme-updating *::before,html.theme-updating *::after { transition:none !important; }
    html.theme-updating::view-transition { pointer-events:none; }
    html.theme-updating::view-transition-group(root) { animation:none; }
    html.theme-updating::view-transition-image-pair(root) { isolation:isolate; }
    html.theme-updating::view-transition-old(root) { animation:none; opacity:1; mix-blend-mode:normal; }
    html.theme-updating::view-transition-new(root) { animation:mantou-theme-fade .32s cubic-bezier(.4,0,.2,1) both; mix-blend-mode:normal; }
    @keyframes mantou-theme-fade { from { opacity:0; } to { opacity:1; } }
    @media (prefers-reduced-motion:reduce) {
      html::view-transition-group(root),html::view-transition-old(root),html::view-transition-new(root) { animation:none !important; }
    }
    @media (prefers-reduced-motion:reduce) {
      html { scroll-behavior:auto; }
    }
"""
