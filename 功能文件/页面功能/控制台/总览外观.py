"""工作台总览的版式补充：问候、指标、编号业务表。"""

总览外观 = """
    /* ========== 16. 工作台总览：问候 · 指标 · 编号业务表 ========== */
    /* 总览页不再重复“控制台”标题：问候语自己当主角。 */
    body:has(#page-dashboard:not([hidden])) #console-workspace > .page-heading { display: none; }

    .studio-dashboard { display: flex; flex-direction: column; gap: 14px; }
    .dash-top { display: grid; grid-template-columns: minmax(0, 1.68fr) minmax(0, 1fr); gap: 14px; }
    .dash-greet {
      display: flex;
      flex-direction: column;
      gap: 0;
      padding: clamp(20px, 2.4vw, 30px);
      border: 1px solid var(--studio-border);
      border-radius: 12px;
      background: var(--studio-wash);
      box-shadow: none;
    }
    .dash-greet-line {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 0;
      color: var(--studio-muted);
      font-size: 11.5px;
      letter-spacing: .04em;
    }
    .dash-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--studio-accent); }
    .dash-greet-title {
      margin: 14px 0 8px;
      font-family: var(--brand-serif);
      font-size: clamp(28px, 3.1vw, 40px);
      font-weight: 700;
      line-height: 1.24;
      letter-spacing: .01em;
    }
    .dash-greet-sub { margin: 0; max-width: 46ch; color: var(--studio-muted); font-size: 13px; line-height: 1.7; }
    .dash-metrics {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      margin: 20px 0 18px;
      padding-top: 16px;
      border-top: 1px solid var(--studio-border);
    }
    .dash-metric { padding-right: 16px; border-right: 1px dotted var(--studio-border); }
    .dash-metric:last-child { border-right: 0; padding-right: 0; }
    .dash-metric strong {
      display: block;
      font-family: var(--brand-serif);
      font-size: clamp(20px, 2vw, 26px);
      font-weight: 700;
      line-height: 1.25;
      letter-spacing: .01em;
    }
    .dash-metric span { display: block; margin-top: 4px; color: var(--studio-muted); font-size: 12px; letter-spacing: .1em; }
    .dash-actions { display: flex; flex-wrap: wrap; gap: 9px; margin-top: auto; }
    .dash-actions .studio-primary { margin: 0; }
    .dash-actions .outline-button {
      display: inline-flex;
      align-items: center;
      min-height: 37px;
      padding: 7px 14px;
      font-size: 12.5px;
      text-decoration: none;
    }
    .dash-snap {
      display: flex;
      flex-direction: column;
      padding: clamp(18px, 2vw, 24px);
      --snapshot-bg: #211e19;
      --snapshot-border: #2b2721;
      --snapshot-divider: #ffffff1f;
      --snapshot-heading: #d8cfbf;
      --snapshot-label: #a89f8d;
      --snapshot-value: #f4eee2;
      --snapshot-accent: #9fc0ad;
      --snapshot-positive: #b9d6c4;
      border: 1px solid var(--snapshot-border);
      border-radius: 12px;
      background: var(--snapshot-bg);
      color: var(--snapshot-value);
      box-shadow: 0 18px 40px #211e1914;
    }
    :root[data-theme="dark"] .dash-snap {
      --snapshot-bg: #100f0c;
      --snapshot-border: #3a3327;
      --snapshot-divider: #ffffff1a;
      --snapshot-heading: #d8cfbf;
      --snapshot-label: #a89f8d;
      --snapshot-value: #f4eee2;
      --snapshot-accent: #9fc0ad;
      --snapshot-positive: #b9d6c4;
      box-shadow: none;
    }
    .dash-snap-head {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 10px;
      padding-bottom: 11px;
      border-bottom: 1px solid var(--snapshot-divider);
      color: var(--snapshot-heading);
      font-size: 11.5px;
      letter-spacing: .1em;
    }
    .dash-snap-head a { display: inline-flex; align-items: center; gap: 4px; min-height: 44px; color: var(--snapshot-accent); font-size: 12px; text-decoration: none; }
    .dash-snap-head a svg { width: 13px; height: 13px; }
    .dash-snap-list { margin: 4px 0 0; }
    .dash-snap-list div {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 12px;
      padding: 12px 0;
      border-bottom: 1px dotted var(--snapshot-divider);
    }
    .dash-snap-list dt { color: var(--snapshot-label); font-size: 12px; letter-spacing: .02em; }
    .dash-snap-list dd {
      margin: 0;
      color: var(--snapshot-value);
      text-align: right;
      font-family: ui-monospace, "SFMono-Regular", Menlo, monospace;
      font-size: 15px;
      font-weight: 500;
      font-variant-numeric: tabular-nums;
    }
    .dash-snap-foot {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 10px;
      margin-top: auto;
      padding-top: 12px;
      color: var(--snapshot-label);
      font-size: 11.5px;
    }
    .dash-snap-foot strong {
      color: var(--snapshot-positive);
      font-family: ui-monospace, "SFMono-Regular", Menlo, monospace;
      font-size: 13px;
      font-weight: 500;
    }
    .dash-biz { padding: clamp(18px, 2.1vw, 26px); border-radius: 12px; }
    .dash-biz-head {
      display: flex;
      align-items: flex-end;
      justify-content: space-between;
      gap: 12px;
      padding-bottom: 12px;
    }
    .dash-biz-head h2 { margin: 0; font-family: var(--brand-serif); font-size: 19px; font-weight: 700; letter-spacing: .02em; }
    .dash-biz-head p { margin: 5px 0 0; color: var(--studio-muted); font-size: 12px; }
    .dash-biz-tag {
      padding: 4px 9px;
      border: 1px solid color-mix(in srgb, var(--studio-accent) 24%, transparent);
      border-radius: 999px;
      color: var(--studio-accent);
      font-size: 10.5px;
      letter-spacing: .06em;
      white-space: nowrap;
    }
    .dash-biz-list { border-top: 1px solid var(--studio-border); }
    .dash-biz-row {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr) minmax(0, max-content) auto;
      align-items: center;
      gap: 14px;
      padding: 13px 12px;
      border-bottom: 1px dotted var(--studio-border);
      border-radius: 8px;
      color: inherit;
      text-decoration: none;
      transition: background .16s ease;
    }
    .dash-biz-row:last-child { border-bottom-color: transparent; }
    .dash-biz-index {
      color: var(--studio-muted);
      font-family: ui-monospace, "SFMono-Regular", Menlo, monospace;
      font-size: 11px;
      letter-spacing: .06em;
    }
    .dash-greet-title, .dash-metric strong, .dash-snap-list dd, .dash-biz-copy { overflow-wrap: anywhere; }
    .dash-biz-copy h3 { margin: 0; font-size: 13.5px; font-weight: 640; letter-spacing: .01em; }
    .dash-biz-copy small { display: block; margin-top: 2px; color: var(--studio-muted); font-size: 12px; }
    .dash-biz-note { color: var(--studio-muted); font-size: 12px; text-align: right; overflow-wrap: anywhere; }
    .dash-biz-row-arrow {
      display: grid;
      place-items: center;
      width: 30px;
      height: 30px;
      border: 1px solid var(--studio-border);
      border-radius: 50%;
      background: transparent;
      color: var(--studio-muted);
    }
    .dash-biz-row-arrow svg { width: 15px; height: 15px; }
    .dash-biz-row:hover .dash-biz-row-arrow { border-color: var(--studio-accent); color: var(--studio-accent); background: var(--studio-accent-soft); }
    .dash-biz-row:focus-visible { outline: 2px solid var(--studio-accent); outline-offset: 2px; }
    .dash-guide {
      display: grid;
      grid-template-columns: 32px minmax(0, 1fr) 44px;
      align-items: center;
      gap: 12px;
      padding: 16px clamp(18px, 2vw, 24px);
      border-radius: 12px;
    }
    .dash-guide-icon {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      border: 1px solid var(--studio-border);
      border-radius: 8px;
      color: var(--studio-accent);
    }
    .dash-guide-icon svg { width: 17px; height: 17px; }
    .dash-guide h2 { margin: 0; font-family: var(--brand-serif); font-size: 15px; font-weight: 700; }
    .dash-guide p { margin: 3px 0 0; color: var(--studio-muted); font-size: 11.5px; }
    .dash-guide > a {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 44px;
      height: 44px;
      border: 1px solid var(--studio-border);
      border-radius: 6px;
      color: var(--studio-muted);
    }
    .dash-guide > a svg { width: 15px; height: 15px; }
    body:not(.messages-workspace) .studio-nav-group a { min-height: 44px; }
    body:not(.messages-workspace) .studio-exit { min-height: 44px; }
    body:not(.messages-workspace) .topbar .theme-toggle-button { width: 44px; min-height: 44px; }
    body:not(.messages-workspace) .topbar .admin-chip { min-height: 44px; }
    body:not(.messages-workspace) .dash-actions .studio-primary,
    body:not(.messages-workspace) .dash-actions .outline-button { min-height: 44px; }
    @media (max-width: 900px) {
      .dash-top { grid-template-columns: minmax(0, 1fr); }
    }
    @media (max-width: 640px) {
      .dash-greet-title { font-size: 26px; }
      .dash-metrics { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
      .dash-metric { padding-right: 10px; }
      .dash-metric strong { font-size: 18px; }
      .dash-biz-row { grid-template-columns: auto minmax(0, 1fr) auto; gap: 10px; padding-inline: 10px; }
      .dash-biz-note { display: none; }
    }

    /* ========== 17. 全站轮廓统一：细线卡片、行式列表、统一控件 ========== */
    /* 外层卡片：统一 12px 圆角 + 1px 细线，只留一层近乎不可见的投影 */
    .studio-card:not(.dash-snap) {
      border: 1px solid var(--studio-border);
      border-radius: 12px;
      background: var(--studio-card);
      box-shadow: 0 1px 0 #211e1906;
    }
    :root[data-theme="dark"] .studio-card:not(.dash-snap) { box-shadow: none; }
    /* 卡片头：衬线标题 + 统一灰色眉标，底部一条细线收边 */
    .studio-service-head { padding-bottom: 12px; border-bottom: 1px solid var(--studio-border); }
    .studio-service-head h2, .studio-bot-panel h2 {
      margin: 0;
      font-family: var(--brand-serif);
      font-size: 18px;
      font-weight: 700;
      letter-spacing: .02em;
      line-height: 1.4;
    }
    .studio-kicker, .studio-bot-kicker {
      font-size: 11px;
      letter-spacing: .12em;
      color: var(--studio-muted);
      text-transform: none;
    }
    .studio-service-head p { margin: 5px 0 0; color: var(--studio-muted); font-size: 11.5px; }

    /* 内嵌开关改成“行”，去掉卡中卡的双层边框 */
    .studio-novel-control, .studio-novel-switch-row {
      border: 0;
      border-top: 1px solid var(--studio-border);
      border-radius: 0;
      background: transparent;
      padding: 14px 0;
      margin: 0;
    }
    .studio-novel-settings .studio-novel-control:first-of-type,
    .studio-novel-settings .studio-novel-switch-row:first-of-type { border-top: 0; }

    /* 页头：衬线大标题，收窄字距 */
    .page-heading h1 { font-family: var(--brand-serif); font-size: 27px; font-weight: 700; letter-spacing: .01em; }
    .page-heading p { max-width: 62ch; }

    /* 控件：统一 8px 圆角与高度，焦点环改成竹青细环 */
    .studio-primary, .outline-button, .primary-button { border-radius: 8px; }
    .studio-primary, .primary-button { min-height: 36px; }
    .outline-button { min-height: 36px; }
    :where(a, button, input, select, textarea, [tabindex]):focus-visible {
      outline: 2px solid var(--studio-accent);
      outline-offset: 2px;
    }

    /* 侧栏：导航项统一 8px 圆角，选中态用竹青底色 */
    .studio-nav a { border-radius: 8px; }
    .studio-nav a.active { background: var(--studio-accent-soft); color: var(--studio-ink); }
    :root[data-theme="dark"] .studio-nav a.active { background: #22302a; color: var(--studio-ink); }

    /* 列表行：hover 温和染色，分隔线统一细线 */
    .dash-biz-row { transition: background .16s ease; }
    .dash-biz-row:hover { background: var(--studio-wash); }

    /* 滚动条与新外观一致 */
    :root body:not(.messages-workspace) * { scrollbar-color: #b9ad96 transparent; }
    :root[data-theme="dark"] body:not(.messages-workspace) * { scrollbar-color: #4a4438 transparent; }

    /* ========== 18. 细节过渡与内层控件统一 ========== */
    /* 深色下让“系统快照”仍保持一块更深的底，不被普通卡片吞掉 */
    :root[data-theme="dark"] .dash-snap { background: var(--snapshot-bg); border-color: var(--snapshot-border); }

    /* 视图切换轻微淡入，操作反馈更连贯（尊重 reduced-motion） */
    body:not(.messages-workspace) .page-view { animation: studioFade .22s ease both; }
    @keyframes studioFade {
      from { opacity: 0; transform: translateY(3px); }
      to { opacity: 1; transform: none; }
    }
    @media (prefers-reduced-motion: reduce) {
      body:not(.messages-workspace) .page-view { animation: none; }
    }

    /* 内层平台选择块：统一 8px 圆角与细线，选中态用竹青底 */
    .pan-tab, .novel-grid, .pan-grid { border-radius: 8px; }
    .pan-tab { border: 1px solid var(--studio-border); border-radius: 8px; background: var(--studio-wash); }
    .pan-tab:hover { border-color: #1c665040; background: var(--studio-soft); }
    .pan-tab.is-active, .pan-tab.active { border-color: var(--studio-accent); background: var(--studio-accent-soft); }
    .novel-grid { border: 1px solid var(--studio-border); overflow: hidden; }

    /* 空状态统一成细线提示块 */
    .empty { border: 1px dashed var(--studio-border); border-radius: 10px; color: var(--studio-muted); }

    /* ========== 19. 页面级结构：网盘单卡、小说统计、运行数值 ========== */
    /* 网盘页：平台切换收进卡片头，账号区整幅展开 */
    .studio-pan-page { display: block; }
    .studio-pan-head { align-items: flex-start; flex-wrap: wrap; gap: 16px; }
    .studio-pan-head .pan-tabs {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
      width: 100%;
      max-width: 560px;
      margin: 2px 0 0;
    }
    .studio-pan-head .pan-tab {
      display: flex;
      align-items: center;
      gap: 10px;
      min-height: 56px;
      padding: 10px 12px;
      text-align: left;
    }
    .studio-pan-head .pan-tab .pan-tab-copy { min-width: 0; grid-template-columns: minmax(0, 1fr); }
    .studio-pan-head .pan-tab .pan-tab-copy small {
      display: block;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .pan-grid { margin-top: 4px; }

    /* 小说页：开启数量当成主统计 */
    .novel-stat { text-align: right; }
    .novel-stat strong {
      display: block;
      font-family: var(--brand-serif);
      font-size: 22px;
      font-weight: 700;
      line-height: 1.3;
      color: var(--studio-ink);
      white-space: nowrap;
    }
    .novel-stat span { display: block; margin-top: 2px; color: var(--studio-muted); font-size: 10.5px; letter-spacing: .1em; }
    .studio-novel-metrics { flex-direction: row-reverse; align-items: center; justify-content: flex-start; gap: 12px; }
    @media (max-width: 760px) {
      .novel-stat strong { font-size: 18px; }
      .studio-pan-head { flex-direction: column; gap: 12px; }
      .studio-pan-head .pan-tabs { max-width: none; margin: 0; }
      .studio-pan-head .pan-tab { min-height: 48px; padding: 8px 10px; }
    }
    @media (max-width: 560px) {
      .studio-pan-head .pan-tabs { grid-template-columns: 1fr; }
    }

    /* 运行状态：数值当主角，单位与说明退后 */
    .studio-resource strong {
      font-family: ui-monospace, "SFMono-Regular", Menlo, monospace;
      font-size: clamp(24px, 2.6vw, 32px);
      font-weight: 500;
      letter-spacing: -.01em;
      font-variant-numeric: tabular-nums;
    }
    .studio-resource h3 { color: var(--studio-muted); font-size: 11.5px; letter-spacing: .1em; }

    /* ========== 20. 交互细节：一致的控件尺寸、焦点与主题反馈 ========== */
    body:not(.messages-workspace) {
      --studio-action-height: 40px;
      --studio-touch-height: 44px;
    }
    body:not(.messages-workspace) #console-workspace :is(.studio-primary, .primary-button, .outline-button, .studio-system-link) {
      min-height: var(--studio-action-height);
    }
    body:not(.messages-workspace) :is(a, button, input, select, textarea, [tabindex]):focus-visible {
      outline: 2px solid var(--studio-accent);
      outline-offset: 2px;
    }
    body:not(.messages-workspace) :is(input, select, textarea, [contenteditable="true"]):focus:not(:focus-visible) {
      outline: none;
      box-shadow: none;
    }
    #page-bot .studio-novel-switch-row .switch,
    #page-novels .novel-item .switch {
      box-sizing: border-box;
      width: 48px;
      min-width: 48px;
      height: 28px;
      min-height: 28px;
      transform: none;
    }
    /* 机器人设置行横排、小说卡片竖排，flex 主轴尺寸不能共用。 */
    #page-bot .studio-novel-switch-row .switch { flex: 0 0 48px; }
    #page-novels .novel-item .switch { flex: 0 0 28px; }
    #page-bot .studio-novel-switch-row .switch span,
    #page-novels .novel-item .switch span {
      top: 3px;
      left: 3px;
      width: 22px;
      height: 22px;
    }
    #page-bot .studio-novel-switch-row .switch.on span,
    #page-novels .novel-item .switch.on span { transform: translateX(20px); }
    #page-novels .novel-item:hover { border-color: var(--studio-accent); background: var(--studio-wash); }
    #page-novels .novel-item.is-enabled:hover { background: var(--studio-card); }
    @media (max-width: 760px) {
      body:not(.messages-workspace) #console-workspace :is(.studio-primary, .primary-button, .outline-button, .studio-system-link),
      body:not(.messages-workspace) #console-workspace .studio-service-page :is(button:not(.switch), .outline-button, .primary-button) {
        min-height: var(--studio-touch-height);
      }
      body:not(.messages-workspace) #console-workspace :is(input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"]), select, textarea) {
        min-height: var(--studio-touch-height);
        font-size: 16px;
      }
    }
"""
