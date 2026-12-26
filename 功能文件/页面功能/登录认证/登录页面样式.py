"""登录页布局。横屏让出右侧主视觉，竖屏表单随视口滚动。"""

登录页样式 = """
    .login-page {
      --login-shadow:#214f9329; --muted:var(--glass-muted);
      --login-tint:#cfe8ff; --login-label:#12387c;
      min-height:100vh; min-height:100svh;
      display:grid; grid-template-columns:minmax(0,1fr); grid-template-rows:auto 1fr; isolation:isolate;
      background:var(--sky-start);
    }
    :root[data-theme="dark"] .login-page {
      --login-shadow:#01091b55;
      --login-tint:#0d1528; --login-label:#f0f6ff;
    }
    .login-page::before {
      content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
      background:linear-gradient(100deg,color-mix(in srgb,var(--login-tint) 48%,transparent),transparent 56%),
                 var(--cover) 64% 36%/cover no-repeat;
    }
    .login-topbar {
      display:flex; align-items:center; justify-content:space-between; gap:0.875rem;
      padding:clamp(1rem,3.4vh,2.375rem) clamp(1.25rem,4vw,5rem);
    }
    .login-topbar .mantou-brand { color:var(--login-label); background:var(--glass); border:1px solid var(--glass-edge); border-radius:999px; padding:0.375rem 1.125rem 0.375rem 0.5625rem; }
    .login-theme-control {
      display:flex; align-items:center; position:relative; background:var(--glass);
      border:1px solid var(--glass-edge); color:var(--ink); border-radius:999px;
    }
    .login-topbar .mantou-brand,.login-theme-control {
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      box-shadow:var(--glass-shadow);
    }
    .login-theme-control .theme-symbol { pointer-events:none; position:absolute; left:15px; width:1.125rem; color:var(--primary); }
    .login-theme-control::after {
      content:""; position:absolute; right:16px; top:16px; width:0.375rem; height:0.375rem;
      border:solid currentColor; border-width:0 1.5px 1.5px 0; transform:rotate(45deg); pointer-events:none;
    }
    .login-theme-control select {
      border:none; appearance:none; padding:0 2.125rem 0 2.625rem; min-height:2.625rem; background:transparent;
      color:inherit; border-radius:inherit; font-size:0.8125rem; font-weight:600;
    }
    .login-theme-control option { background:var(--panel); color:var(--ink); }
    .login-stage {
      display:flex; align-items:center; padding:1.125rem 6vw clamp(2.375rem,12vh,8.75rem) clamp(2.625rem,9vw,16.25rem);
    }
    .login-panel {
      position:relative; width:clamp(23rem,36vw,28rem); max-width:100%; min-width:0;
      padding:clamp(1.75rem,3.1vw,2.875rem); border:1px solid var(--glass-edge);
      background:var(--sheet); border-radius:28px;
      box-shadow:0 22px 70px var(--login-shadow),var(--glass-rim);
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    .login-intro { margin:0 0 clamp(1.25rem,3.3vh,2rem); }
    .login-intro p { font-size:0.875rem; margin:0; color:var(--muted); }
    .login-intro .login-kicker {
      display:flex; align-items:center; gap:0.5625rem; color:var(--primary);
      font-weight:750; font-size:0.6875rem; letter-spacing:.15em;
    }
    .login-kicker::before { content:""; width:1.375rem; height:0.1875rem; border-radius:2px; background:currentColor; }
    .login-intro h1 { margin:0.625rem 0 0.5rem; font-size:clamp(1.875rem,2.6vw,2.375rem); line-height:1.3; letter-spacing:.035em; }
    .login-intro .sky-stars { margin-left:0.5625rem; width:.78em; height:.78em; }
    .login-form { display:grid; gap:1.1875rem; }
    .login-field { min-width:0; }
    .login-field label { display:block; margin-bottom:0.4375rem; font-size:0.875rem; font-weight:600; }
    .login-field-control {
      display:flex; align-items:center; gap:0.75rem; min-height:3.125rem; padding:0 0.875rem;
      background:var(--glass-field); border:1px solid var(--glass-edge); border-radius:13px;
      color:var(--muted);
    }
    .login-field-control:focus-within {
      color:var(--primary); border-color:var(--primary); background:var(--panel);
      box-shadow:0 0 0 4px color-mix(in srgb,var(--primary) 11%,transparent);
    }
    .login-field-control input {
      flex:1; width:0; min-width:0; min-height:2.9375rem; background:transparent;
      color:var(--ink); border:0; outline:none; font-size:0.9375rem; padding:0;
    }
    .login-field-control input::placeholder { color:var(--muted); opacity:.86; font-size:0.875rem; }
    .login-form svg,.login-note svg {
      width:1.25rem; height:1.25rem; flex:none; stroke:currentColor; stroke-width:1.7;
      stroke-linecap:round; stroke-linejoin:round; fill:none;
    }
    .login-password-toggle {
      display:grid; place-items:center; width:2.75rem; height:2.75rem; padding:0; border:none;
      margin-right:-10px; border-radius:10px; color:var(--muted); background:transparent;
    }
    .login-password-toggle:hover,.login-password-toggle[aria-pressed="true"] { color:var(--primary); background:var(--primary-soft); }
    .login-password-toggle[aria-pressed="true"]::before { content:""; position:absolute; width:1.3125rem; height:0.125rem; transform:rotate(43deg); background:currentColor; }
    .login-button {
      display:flex; justify-content:center; align-items:center; gap:0.75rem;
      min-height:3.1875rem; border:0; border-radius:13px; margin-top:0.375rem; padding:0.625rem 1rem;
      background:linear-gradient(110deg,#3d76f2,#385be1); box-shadow:var(--button-shadow);
      font-size:1rem; letter-spacing:.045em; font-weight:650; color:white;
    }
    .login-button:hover { background:var(--accent-hover); }
    .login-button:disabled { opacity:.72; cursor:progress; }
    .login-message { margin:0.875rem 0 0; color:var(--danger); font-size:0.8125rem; }
    .login-message:empty { display:none; }
    .login-note { text-wrap:balance; display:flex; align-items:flex-start; justify-content:center; gap:0.375rem; font-size:0.75rem; margin-top:1.375rem; color:var(--muted); }
    .login-note svg { width:1rem; height:1rem; margin-top:0.0625rem; }
    @media (prefers-reduced-motion:no-preference) {
      .login-field-control,.login-button,.login-password-toggle { transition:box-shadow .18s,background-color .18s,transform .18s; }
      .login-button:active { transform:translateY(1px); }
    }
    @media (max-width:1000px) {
      .login-stage { padding-left:5vw; }
      .login-page::before { background-position:center,65% 36%; }
    }
    @media (max-height:690px) and (min-width:761px) {
      .login-topbar { padding-block:0.875rem; }
      .login-stage { padding-block:0.5rem 1.875rem; }
      .login-panel { padding-block:1.5rem; }
      .login-form { gap:0.8125rem; }
      .login-note { margin-top:1.0625rem; }
    }
    @media (max-width:760px),(max-aspect-ratio:4/5) {
      .login-page { background:var(--portrait-wash); }
      .login-page::before {
        position:absolute; height:clamp(16.375rem,43svh,28.75rem);
        mask-image:linear-gradient(to top,transparent,#000 20%);
        background:linear-gradient(0deg,var(--bg),transparent 40%),var(--cover) 71% 27%/cover no-repeat;
      }
      .login-topbar { padding:1rem 1.25rem; }
      .login-topbar .mantou-brand {
        gap:0.3125rem; padding:0.375rem 0.8125rem 0.375rem 0.5rem;
      }
      .login-topbar .mantou-mark { width:2.125rem; }
      .login-topbar .mantou-brand strong { font-size:1rem; }
      .login-theme-control select { width:2.75rem; height:2.75rem; color:transparent; padding:0; }
      .login-theme-control .theme-symbol { left:12px; width:1.25rem; }
      .login-theme-control::after { display:none; }
      .login-stage { padding:clamp(6.875rem,calc(29svh - 5rem),13.4375rem) 1rem 1.5rem; justify-content:center; align-items:flex-start; }
      .login-panel { width:26.75rem; padding:clamp(1.375rem,6.5vw,2.125rem); border-radius:22px; box-shadow:var(--glass-shadow); }
      .login-field-control input { font-size:1rem; }
      .login-intro { margin-bottom:1.3125rem; }
      .login-form { gap:1rem; }
      .login-note { margin-top:1.125rem; }
    }
    @media (max-height:510px) and (orientation:landscape) {
      .login-page::before { position:fixed; height:100%; mask-image:none; background-position:center,65% center; }
      .login-topbar { padding-block:0.5625rem; }
      .login-stage { padding:0.375rem 1rem 1.5rem; justify-content:flex-start; }
      .login-panel { padding:1.25rem 1.5rem; width:22.8125rem; }
      .login-intro h1 { margin:0.25rem 0; font-size:1.5rem; }
      .login-intro,.login-note { margin-block:0.5rem; }
      .login-form { gap:0.625rem; }
    }
"""
