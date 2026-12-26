"""机器人、小说服务与网盘配置的工作台样式。"""

业务样式 = """
    .studio-service-page {
      --service-gap: clamp(14px, 2vw, 22px);
      --service-inset: clamp(1rem, 2vw, 1.5rem);
      min-width: 0;
      color: var(--studio-ink);
    }
    .studio-service-page .studio-card { min-width: 0; }
    .studio-service-head {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 14px;
      margin-bottom: 16px;
    }
    .studio-service-head > div { min-width: 0; }
    .studio-service-page h2,
    .studio-service-page h3 {
      margin: 0;
      color: var(--studio-ink);
      line-height: 1.35;
    }
    .studio-service-page h2 { font-size: 1.1875rem; }
    .studio-service-page h3 { font-size: 1rem; }
    .studio-service-page .studio-kicker + h2 { margin-top: 5px; }
    .studio-service-head p {
      margin: 6px 0 0;
      color: var(--studio-muted);
      font-size: 0.8125rem;
      line-height: 1.6;
    }

    /* 机器人档案。身份卡位于人物前方，配置入口和平台封面直接排在场景上。 */
    .treasure {
      display:inline-block; flex:none; width:var(--treasure-size,56px); aspect-ratio:1;
      background:url("./treasures.webp") var(--tx,0) var(--ty,0)/400% 200% no-repeat;
    }
    .treasure.photo, .treasure.quark { --tx:33.3333%; }
    .treasure.globe, .treasure.baidu { --tx:66.6667%; }
    .treasure.key, .treasure.db { --tx:100%; }
    .treasure:is(.uc,.quark,.baidu,.db) { --ty:100%; }
    .studio-bot-workspace {
      --bot-action:var(--accent-fill); --bot-action-hover:var(--accent-hover);
      display:grid; grid-template-columns:minmax(0,1fr); align-content:start;
      margin:auto; width:100%; gap:var(--card-gap); padding:6px 0 10px;
    }
    .studio-bot-panel, .studio-bot-index { min-width:0; }
    .studio-bot-workspace:not(.is-archive) .studio-bot-identity,
    .studio-bot-workspace:not(.is-archive) .album-heading,
    .is-archive #bot-tab-basic { display:none; }
    .shell:has(#page-bot:not([hidden]) .is-archive) {
      --portrait:url("./archive.webp"); --paper:229 240 255;
    }
    :root[data-theme="dark"] .shell:has(#page-bot:not([hidden]) .is-archive) {
      --portrait:url("./archive-night.webp"); --paper:10 21 53;
    }
    .shell:has(#page-bot:not([hidden]) .is-archive)::before {
      background:
        linear-gradient(90deg,transparent 26%,rgb(var(--paper)/.38) 35%,rgb(var(--paper)/.72) 43%,rgb(var(--paper)/.49) 79%,rgb(var(--paper)) 98%),
        var(--portrait) min(0px,max(100%,36% - 9vw)) 32%/cover no-repeat, var(--sky-start);
    }
    body:not(.messages-workspace) .main:has(#page-bot:not([hidden])) {
      padding-block:0; display:grid; grid-template-columns:minmax(0,1fr); grid-template-rows:auto;
    }
    body:not(.messages-workspace) .main:has(#page-bot:not([hidden]) .is-archive) #console-workspace {
      display:grid; align-content:safe center; width:100%;
    }
    .studio-bot-workspace.is-archive {
      width:100%; display:grid; grid-template-columns:minmax(0,33fr) minmax(0,67fr);
      grid-template-rows:auto auto; gap:clamp(18px,3.4vh,38px) clamp(20px,3vw,64px);
      align-content:center; padding-block:10px 16px;
    }
    .is-archive .studio-bot-identity {
      grid-area:1 / 1 / 3 / 2; align-self:end; justify-self:center; margin-bottom:4%;
      position:relative; isolation:isolate; max-width:100%; padding:15px 48px 15px 19px;
      color:white; display:grid; gap:5px; min-width:min(20.625rem,94%);
      background:var(--glass-navy);
      box-shadow:0 8px 26px #09194547; border:1px solid #ffedb1bd;
      border-radius:30px 8px 30px 8px; -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
    }
    .studio-bot-identity::after {
      content:""; position:absolute; right:0; top:-12px; width:22px; height:28px;
      background:linear-gradient(#fff6b9,#ffb12e); clip-path:polygon(50% 0,65% 35%,100% 50%,65% 65%,50% 100%,35% 65%,0 50%,35% 35%);
    }
    .studio-bot-badge { display:flex; align-items:center; gap:14px; }
    .studio-bot-badge .bot-avatar {
      --bot-avatar-size:3.5rem; flex:0 0 var(--bot-avatar-size); width:var(--bot-avatar-size);
      height:var(--bot-avatar-size); border-radius:50%; border:2px solid #ffe4a0; background:white; color:#21468c;
    }
    .studio-bot-identity .avatar-face { font-size:1.125rem; color:#254b95; }
    .studio-bot-copy { display:flex; align-items:center; gap:12px; flex-wrap:wrap; min-width:0; }
    #overview .studio-bot-copy h2 {
      color:white; font-size:clamp(1.375rem,2vw,2rem); font-weight:750; overflow-wrap:anywhere; letter-spacing:.025em;
    }
    .studio-bot-copy .bot-profile-status { font-size:0.75rem; font-weight:650; color:#ffe7bf; }
    .studio-bot-copy .bot-profile-status.online { color:#8affdf; }
    .studio-bot-copy .online::before { content:""; display:inline-block; width:7px; height:7px; border-radius:50%; margin-right:5px; background:currentColor; }
    .studio-bot-facts { margin:-7px 0 0 70px; color:#e2efff; font-size:0.8125rem; display:flex; align-items:center; gap:8px; }
    .studio-bot-facts dd { margin:0; font-variant-numeric:tabular-nums; font-weight:600; overflow-wrap:anywhere; }
    .album-heading {
      display:flex; align-items:center; gap:14px; margin:0 0 clamp(12px,1.8vh,20px);
    }
    .album-heading::before,.album-heading::after { content:""; }
    .album-heading::before {
      background:#ffc246; border:2px solid var(--panel); width:12px; height:12px;
      transform:rotate(45deg); margin:0 0 0 3px; box-shadow:0 0 0 1px #ef9c2c;
    }
    .album-heading::after {
      flex:1; height:1px; background:linear-gradient(90deg,color-mix(in srgb,var(--muted) 42%,transparent),transparent);
    }
    #page-bot .album-heading h2 {
      font-size:clamp(1.45rem,2.12vw,1.95rem); line-height:1.25; font-weight:800; letter-spacing:.055em;
      text-shadow:0 1px 4px rgb(var(--paper));
    }
    #archive-time { order:2; font-size:0.75rem; color:var(--ink); }
    #basic-config-editor {
      min-width:0; display:grid; grid-template-columns:repeat(6,minmax(0,1fr));
      gap:clamp(10px,1.1vw,19px); align-items:stretch;
    }
    #basic-config-editor > .empty { grid-column:1 / -1; background:var(--panel); border-radius:18px; }
    .archive-entry {
      --tone:#f9b868; --treasure-size:clamp(3rem,5.3vw,5.2rem); --shelf-size:var(--treasure-size);
      position:relative; isolation:isolate; overflow:hidden;
      display:flex; align-items:center; gap:clamp(10px,1.05vw,16px);
      padding:14px clamp(12px,1.15vw,22px); grid-column:span 2; text-align:left;
      min-width:0; min-height:clamp(5.65rem,13.9dvh,9.5rem); border:1px solid var(--glass-edge); border-radius:23px 9px 23px 9px;
      color:var(--ink); --muted:var(--glass-muted); box-shadow:var(--glass-shadow);
      background:linear-gradient(118deg,color-mix(in srgb,var(--tone) 25%,transparent),transparent 74%),var(--glass);
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
    }
    .entry-media { --tone:#52d7bf; }
    .entry-dream { --tone:#bd98ff; }
    .entry-api { --tone:#6bc3ff; grid-column:span 3; }
    .entry-auth { --tone:#eea4d2; grid-column:span 3; }
    .entry-other { grid-column:1 / -1; }
    .archive-entry::after {
      content:""; position:absolute; inset:0; z-index:-1; border-radius:inherit;
      background:radial-gradient(circle at 103% 115%,
        transparent 24%,color-mix(in srgb,var(--tone) 24%,transparent) 24.5%,
        color-mix(in srgb,var(--tone) 12%,transparent) 25%,transparent 29%);
    }
    .archive-entry :is(.treasure,.shelf-icon) { filter:drop-shadow(0 4px 4px #16296930); }
    .entry-copy { display:grid; min-width:0; gap:5px; }
    .entry-copy strong { font-size:clamp(1.035rem,1.55vw,1.52rem); font-weight:750; text-wrap:balance; }
    .entry-copy small {
      font-size:clamp(.78rem,1.07vw,1.08rem); font-weight:550; color:var(--muted);
      overflow:hidden; white-space:nowrap; text-overflow:ellipsis; font-variant-numeric:tabular-nums;
    }
    .entry-arrow { margin-left:auto; width:8px; height:8px; border-top:2px solid; border-right:2px solid; transform:rotate(45deg); color:var(--muted); flex:none; }
    .studio-bot-tabs { display:grid; gap:8px; grid-template-columns:repeat(7,minmax(0,1fr)); min-width:0; }
    .studio-bot-tabs button {
      display:flex; gap:9px; justify-content:center; align-items:center; border:1px solid var(--glass-edge); color:var(--ink);
      background:var(--glass); padding:9px 8px; font-size:0.875rem; font-weight:680; min-height:52px; border-radius:14px;
      box-shadow:var(--studio-shadow); min-width:0;
    }
    #bot-tab-basic span { font-size:1.5rem; font-weight:500; line-height:1; }
    .is-archive .studio-bot-tabs { grid-template-columns:repeat(3,minmax(0,1fr)); gap:clamp(10px,1.1vw,19px); }
    .is-archive .studio-bot-tabs button {
      --crop-x:.7%; --crop-y:.35%; --shelf-size:clamp(1.75rem,2.7vw,3rem);
      aspect-ratio:2.36; position:relative; overflow:hidden; isolation:isolate; padding:0 0 0 clamp(10px,1.2vw,21px);
      display:flex; flex-direction:column; align-items:flex-start; justify-content:center; gap:5px;
      border:2px solid var(--glass-edge); border-radius:21px 10px 21px 10px; box-shadow:var(--glass-shadow);
      color:white; font-size:clamp(1.125rem,1.5vw,1.625rem); font-weight:750; text-shadow:0 2px 4px #0e1f5c;
      background:#203c72;
    }
    .is-archive .studio-bot-tabs button::before, .is-archive .studio-bot-tabs button::after {
      content:""; position:absolute; inset:0; z-index:-1;
    }
    .is-archive .studio-bot-tabs button::before {
      background:url("./chapters.webp") var(--crop-x) var(--crop-y) / 203% 305% no-repeat;
    }
    .is-archive .studio-bot-tabs button::after {
      background:linear-gradient(132deg,#ffffff24,transparent 55%),linear-gradient(92deg,#081739d9,#12265788 33%,transparent 72%);
      box-shadow:inset 0 1px 0 #ffffff70;
    }
    .is-archive .studio-bot-tabs .shelf-icon { filter:drop-shadow(0 2px 3px #10204466); }
    .is-archive #bot-tab-jinjiang { --crop-x:99.3%; }
    .is-archive #bot-tab-zlibrary { --crop-y:50%; }
    .is-archive #bot-tab-qidian { --crop-x:99.3%; --crop-y:50%; }
    .is-archive #bot-tab-zhihu { --crop-y:99.65%; }
    .is-archive #bot-tab-stv { --crop-x:99.3%; --crop-y:99.65%; }
    .studio-bot-workspace :is(.archive-entry,.studio-bot-tabs button):hover { border-color:#ffd26a; box-shadow:0 0 0 2px #ffd26a,0 8px 24px #1c427338; }
    .studio-bot-workspace :is(.archive-entry,.studio-bot-tabs button):focus-visible {
      outline:3px solid var(--primary); outline-offset:4px; box-shadow:0 0 0 4px white;
    }
    @media (prefers-reduced-motion:no-preference) {
      .archive-entry, .studio-bot-tabs button, .studio-bot-tabs button::before { transition:transform .22s ease,box-shadow .22s ease,border-color .22s ease; }
      .archive-entry:hover { transform:translateY(-3px); }
      .is-archive .studio-bot-tabs button:hover::before { transform:scale(1.06); }
    }

    @media (min-width:901px) and (min-aspect-ratio:6/5) {
      .shell:has(#page-bot:not([hidden]) .is-archive)::before { background-position:center,min(0px,max(100%,36% - 9vw)) 20%; }
    }
    @media (max-width:1210px) {
      .shell:has(#page-bot:not([hidden]) .is-archive)::before { background-position:center,min(0px,max(100%,24% - 7.3vw)) 32%; }
      .studio-bot-workspace.is-archive { grid-template-columns:minmax(0,37fr) minmax(0,63fr); gap:20px 17px; }
      .archive-entry { --treasure-size:43px; padding:12px; min-height:83px; }
      .entry-arrow { display:none; }
      .studio-bot-tabs button { font-size:0.8125rem; gap:7px; --shelf-size:25px; padding-inline:4px; }
    }
    @media (max-width:1000px) {
      .studio-bot-tabs button { flex-direction:column; gap:3px; }
      .studio-bot-workspace.is-archive { grid-template-columns:minmax(0,33fr) minmax(0,67fr); }
      .studio-bot-workspace.is-archive .studio-bot-tabs { gap:9px; }
      .archive-entry { --treasure-size:38px; gap:8px; padding-inline:10px; }
      .entry-copy strong { font-size:0.875rem; }
    }
    @media (max-width:900px), (max-aspect-ratio:1/1) {
      .shell:has(#page-bot:not([hidden]) .is-archive)::before {
        --portrait-height:max(445px,64vw);
        background:linear-gradient(180deg,transparent 26%,rgb(var(--paper)/.1) 51%,rgb(var(--paper)) 100%) center top/100% var(--portrait-height) no-repeat,
          var(--portrait) 23% 0/auto var(--portrait-height) no-repeat,rgb(var(--paper));
      }
      .studio-bot-workspace.is-archive {
        grid-template-columns:minmax(0,1fr); grid-template-rows:auto; gap:20px;
        align-content:start; max-width:775px; padding:4px 0 14px;
      }
      .is-archive .studio-bot-identity {
        grid-area:auto; justify-self:end; min-width:0; align-self:center; margin:0; margin-top:5px;
        padding:12px 16px; max-width:55%; border-radius:22px 6px 22px 6px;
      }
      .studio-bot-badge { gap:9px; }
      .is-archive .studio-bot-identity .bot-avatar { --bot-avatar-size:42px; }
      .studio-bot-copy { gap:3px 7px; }
      #overview .studio-bot-copy h2 { font-size:1.1875rem; }
      .studio-bot-facts { margin:3px 0 0 51px; }
      .is-archive #config { margin-top:clamp(50px,calc(21vw - 55px),143px); }
      .archive-entry { --treasure-size:clamp(40px,6vw,54px); gap:11px; padding:14px; }
      .entry-copy strong { font-size:1rem; }
      .album-heading { gap:10px; border-radius:14px; width:fit-content; background:var(--glass); padding:7px 14px; }
      #page-bot .album-heading h2 { font-size:1.125rem; }
      .album-heading::before { width:9px; height:9px; }
      .album-heading::after { display:none; }
      body:not(.messages-workspace) .main:has(#page-bot:not([hidden]) .is-archive) #console-workspace { align-content:start; }
    }
    @media (max-width:650px) {
      .studio-bot-workspace.is-archive { gap:14px; }
      .is-archive .studio-bot-identity { max-width:51%; padding:11px 13px; border-radius:17px 6px 17px 6px; }
      .is-archive .studio-bot-identity .bot-avatar { --bot-avatar-size:34px; }
      .studio-bot-copy { display:grid; }
      #overview .studio-bot-copy h2 { font-size:1rem; }
      .studio-bot-copy .bot-profile-status { font-size:.75rem; }
      .studio-bot-facts { margin:2px 0 0; font-size:.75rem; }
      .is-archive #config { margin-top:19px; }
      #page-bot .is-archive .studio-bot-tabs button { aspect-ratio:2.39; }
      #page-bot #basic-config-editor { grid-template-columns:repeat(2,minmax(0,1fr)); gap:9px; }
      .archive-entry { --treasure-size:38px; gap:9px; min-height:67px; padding:10px; border-radius:17px 8px 17px 8px; }
      .entry-copy { gap:3px; }
      .entry-copy strong { font-size:0.875rem; }
      .entry-copy small { font-size:.75rem; }
      #basic-config-editor .archive-entry { grid-column:span 1; }
      #basic-config-editor .entry-api { grid-column:span 2; grid-row:3; min-height:62px; }
      .entry-api .entry-copy { display:flex; flex:1; align-items:center; justify-content:space-between; gap:10px; }
      .entry-api .entry-copy strong { white-space:nowrap; }
      .entry-api .entry-arrow { display:block; }
      .album-heading { margin-bottom:9px; padding:6px 12px; }
      #page-bot .album-heading h2 { font-size:1rem; }
      #archive-time { font-size:.75rem; }
      .is-archive .studio-bot-tabs { grid-template-columns:repeat(2,minmax(0,1fr)); gap:9px; }
      .is-archive .studio-bot-tabs button { grid-column:span 1; --shelf-size:22px; gap:3px; font-size:0.9375rem; aspect-ratio:2.25; border-radius:16px 7px 16px 7px; }
    }
    @media (max-width:365px) {
      .archive-entry { --treasure-size:30px; gap:6px; padding:9px; min-height:67px; }
      .entry-copy strong,.is-archive .studio-bot-tabs button { font-size:0.8125rem; }
      .is-archive .studio-bot-identity { max-width:50%; padding:9px; }
      .is-archive .studio-bot-identity .bot-avatar { --bot-avatar-size:28px; }
      .studio-bot-badge { gap:6px; }
      #overview .studio-bot-copy h2 { font-size:0.875rem; }
    }
    @media (min-width:901px) and (min-aspect-ratio:1/1) and (max-height:750px) {
      .archive-entry { min-height:75px; --treasure-size:47px; padding-block:10px; }
      .is-archive .studio-bot-tabs button { max-height:105px; aspect-ratio:auto; height:clamp(84px,13.2vh,105px); }
      .studio-bot-workspace.is-archive { gap:16px; }
      .album-heading { margin-bottom:10px; }
      #page-bot .album-heading h2 { font-size:1.25rem; }
    }
    /* 档案封面点开后，平台选择收成一行，内容优先。 */
    #page-bot .studio-bot-workspace:not(.is-archive) { gap:.72rem; padding-block:.8rem 1rem; }
    .studio-bot-workspace:not(.is-archive) .studio-bot-tabs {
      display:flex; align-items:center; width:100%; max-width:100%; margin:0 auto;
      border:1px solid var(--glass-edge); padding:0.3125rem; border-radius:19px; gap:0.3125rem;
      background:var(--sheet); box-shadow:var(--glass-shadow); -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    .studio-bot-workspace:not(.is-archive) .studio-bot-tabs button {
      flex:1 1 auto; min-height:2.75rem; border-radius:14px; padding:0.375rem clamp(0.5625rem,1.35vw,1.5625rem);
      border:0; background:none; box-shadow:none; white-space:nowrap;
    }
    .studio-bot-workspace:not(.is-archive) .studio-bot-tabs button:hover {
      background:var(--primary-soft); color:var(--primary-dark);
    }
    .studio-bot-workspace:not(.is-archive) .studio-bot-tabs button[aria-current="page"] {
      color:white; background:var(--accent-fill); box-shadow:0 3px 8px #11397820;
    }
    .studio-bot-workspace:not(.is-archive) #bot-tab-basic { color:var(--primary-dark); }
    @media (max-width:760px) {
      #page-bot .studio-bot-workspace:not(.is-archive) { gap:0.75rem; padding-block:0.375rem 0.875rem; }
      .studio-bot-workspace:not(.is-archive) .studio-bot-tabs {
        width:min(100%,31.875rem); padding:0.25rem; gap:0; border-radius:17px;
      }
      .studio-bot-workspace:not(.is-archive) .studio-bot-tabs button {
        --shelf-size:1.875rem; flex:1 1 0; padding:0; font-size:0; gap:0; border-radius:12px; flex-direction:row;
      }
      .studio-bot-workspace:not(.is-archive) #bot-tab-basic span { font-size:1.9375rem; }
    }
    @media (max-width:345px) {
      body:not(.messages-workspace) .main:has(#page-bot:not([hidden]) .studio-bot-workspace:not(.is-archive)) {
        padding-inline:0.25rem;
      }
      .studio-bot-workspace:not(.is-archive) .studio-bot-tabs { padding:0.0625rem; }
    }
    .shelf-icon {
      flex:0 0 auto; display:inline-block; width:var(--shelf-size,1.875rem); aspect-ratio:1;
      background:url("./shelf.webp") var(--shelf-x,0) var(--shelf-y,0)/400% 200% no-repeat;
    }
    .shelf-qq, .shelf-zhihu { --shelf-x:33.3333%; }
    .shelf-jinjiang, .shelf-stv { --shelf-x:66.6667%; }
    .shelf-zlibrary, .shelf-dream { --shelf-x:100%; }
    .shelf-qidian, .shelf-zhihu, .shelf-stv, .shelf-dream { --shelf-y:100%; }
    .studio-bot-panel:where(:not(#config)) {
      --book-tone:#71c8ff;
      --book-sky:color-mix(in srgb,var(--book-tone) 19%,var(--panel));
      --scene-x:.7%; --scene-y:.35%;
      container:platform / inline-size;
    }
    #bot-panel-jinjiang { --book-tone:#ffabc6; --scene-x:99.3%; }
    #bot-panel-zlibrary { --book-tone:#51ccdd; --scene-y:50%; }
    #bot-panel-qidian { --book-tone:#ffb177; --scene-x:99.3%; --scene-y:50%; }
    #bot-panel-zhihu { --book-tone:#8bbaff; --scene-y:99.66%; }
    #bot-panel-stv { --book-tone:#53d8ae; --scene-x:99.3%; --scene-y:99.66%; }
    .studio-bot-panel[hidden] { display:none; }
    @media (prefers-reduced-motion:no-preference) {
      .studio-bot-panel:not([hidden]) { animation:studio-bot-panel-in .18s ease-out; }
      @keyframes studio-bot-panel-in { from { opacity:.65; } to { opacity:1; } }
    }
    .studio-account-section, #bot-panel-stv, #bot-panel-jinjiang, #bot-panel-zlibrary {
      min-width:0; padding:0; border:1px solid var(--glass-edge); border-radius:18px;
      background:var(--sheet); box-shadow:var(--glass-shadow); --muted:var(--glass-muted);
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    #page-bot .account-cover {
      --art-width:clamp(304px,39cqw,410px);
      position:relative; isolation:isolate; display:flex; align-items:center;
      padding:18px calc(var(--art-width) * .9) 18px clamp(18px,3cqw,32px);
      min-height:calc(var(--art-width) / 2.52); margin:0; overflow:hidden;
      background:linear-gradient(112deg,color-mix(in srgb,var(--book-tone) 12%,transparent),color-mix(in srgb,var(--book-sky) 68%,transparent) 66%);
      border:0; border-radius:17px 17px 0 0;
    }
    #page-bot .account-cover::before {
      content:""; position:absolute; z-index:-1; width:var(--art-width); aspect-ratio:2.49;
      top:50%; right:0; transform:translateY(-50%);
      background:url("./chapters.webp") var(--scene-x) var(--scene-y)/203% 305% no-repeat;
      mask-image:linear-gradient(90deg, transparent, #000 33%);
    }
    :root[data-theme="dark"] .account-cover::before { filter:brightness(.78) saturate(.9); }
    #page-bot .account-cover h2 { font-size:clamp(1.1875rem,2.25cqw,1.5625rem); letter-spacing:-.02em; }
    #page-bot .account-cover h2::after {
      content:""; display:inline-block; width:12px; height:16px; margin:0 0 7px 7px;
      clip-path:polygon(50% 0,65% 35%,100% 50%,65% 65%,50% 100%,35% 65%,0 50%,35% 35%);
      background:#efad2d;
    }
    #page-bot .account-cover p { margin:7px 0 0; font-size:0.8125rem; color:var(--ink); text-wrap:pretty; }
    .studio-panel-body { min-width:0; padding:var(--service-inset); }
    @container platform (max-width:660px) {
      #page-bot .account-cover {
        --art-width:260px; padding:12px 190px 12px 18px;
      }
      #page-bot .account-cover::before { mask-image:linear-gradient(90deg,transparent 22%,#000 53%); }
      #page-bot .account-cover p { font-size:0.75rem; }
    }
    @container platform (max-width:415px) {
      #page-bot .account-cover { --art-width:248px; padding:10px 133px 10px 15px; }
      #page-bot .account-cover::before { mask-image:linear-gradient(90deg,transparent 43%,#000 61%); }
      #page-bot .account-cover h2 { font-size:1.0625rem; }
      #page-bot .account-cover h2::after { display:none; }
      #page-bot .account-cover p { margin-top:4px; line-height:1.48; }
      .studio-panel-body { padding:14px; }
    }
    @container platform (max-width:300px) {
      #page-bot .account-cover { padding-right:116px; }
      #page-bot .account-cover::before { right:-12px; }
      #page-bot .account-cover h2 { font-size:1rem; }
    }
    /* 点开某一项才创建表单。登录和导入的保存入口分开显示。 */
    #robot-settings-dialog { width:min(38rem,100vw - 1.5rem); }
    .settings-dialog .settings-dialog-head {
      display:flex; align-items:center; gap:0.875rem; padding:1.125rem 1.25rem; --shelf-size:3.5rem;
      background:linear-gradient(115deg,color-mix(in srgb,var(--sky-end) 55%,transparent),transparent),var(--glass-inset);
    }
    .settings-dialog-head small { color:var(--primary-dark); font-weight:620; font-size:0.75rem; }
    .settings-dialog-head h3 { color:var(--ink); font-size:1.3125rem; margin:0.1875rem 0 0; }
    .settings-dialog-head .qq-reader-modal-close { margin-left:auto; }
    #robot-settings-note { margin:0 0 1.0625rem; color:var(--muted); font-size:0.8125rem; line-height:1.6; }
    #robot-settings-dialog .config-fields { grid-template-columns:minmax(0,1fr); gap:1rem; }
    #robot-settings-dialog.form-api .config-fields { grid-template-columns:minmax(0,1.8fr) minmax(95px,1fr); }
    .form-api .config-field:first-child { grid-column:1 / -1; }
    .settings-dialog .config-field { gap:0.5rem; }
    #robot-settings-dialog .config-field label { font-size:.91rem; color:var(--ink); }
    .settings-dialog .config-message:empty,.settings-dialog .config-field small:empty { display:none; }
    .settings-dialog .config-message { font-size:0.8125rem; overflow-wrap:anywhere; }
    .settings-dialog .settings-commit {
      display:flex; flex-wrap:wrap; align-items:center; justify-content:flex-end; padding-top:1.0625rem;
      margin-top:1.125rem; gap:0.625rem; border-top:1px solid var(--line);
    }
    .settings-commit .config-message { margin-right:auto; flex-basis:100%; }
    .settings-dialog.form-dream:not(:has(.shaoniandream-import[open])) .settings-commit { display:none; }
    .settings-dialog .shaoniandream-login .config-actions { margin-top:0.75rem; }
    .settings-dialog .shaoniandream-import { padding-top:0.8125rem; margin-top:1rem; }
    .settings-dialog summary { display:list-item; padding-block:0.4375rem; color:var(--primary); font-size:0.875rem; }
    .settings-dialog .shaoniandream-session-status { margin-top:0.25rem; }
    .config-input-wrap:not(:has(.config-secret-toggle)) input { padding-right:0.75rem; }
    .settings-dialog .config-field :is(input,button) { scroll-margin-block:15px; }
    .admin-list-heading { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:0.3125rem; }
    .admin-list-value[hidden] { display:none !important; }
    .admin-list-count { color:var(--muted); font-size:0.75rem; font-variant-numeric:tabular-nums; }
    .admin-list-roster {
      display:flex; flex-wrap:wrap; align-items:center; gap:0.375rem; max-height:10.375rem; overflow-y:auto;
      margin:0; padding:0.0625rem; list-style:none; scrollbar-width:thin;
    }
    .admin-list-item {
      display:flex; align-items:center; gap:0.375rem; padding-left:0.75rem; min-width:0;
      max-width:100%; color:var(--primary); background:var(--primary-soft); border-radius:14px;
    }
    .admin-list-member { display:flex; flex:none; }
    .admin-list-member svg,.admin-list-remove svg { width:1rem; height:1rem; }
    .admin-list-item code {
      min-width:0; overflow-wrap:anywhere; color:var(--ink); font:.87rem/1.6 ui-monospace,Consolas,monospace;
    }
    .admin-list-remove {
      flex:0 0 auto; display:grid; place-items:center; width:2.75rem; height:2.75rem;
      padding:0; border:none; border-radius:inherit; background:transparent; color:var(--muted); cursor:pointer;
    }
    .admin-list-remove:hover:not(:disabled) { background:var(--danger-bg); color:var(--danger); }
    .admin-list-remove:disabled { opacity:.5; cursor:default; }
    .admin-list-remove:focus-visible { outline:2px solid var(--primary); outline-offset:-3px; }
    .admin-list-empty { color:var(--muted); font-size:0.75rem; padding:0.1875rem 0; }
    .admin-list-add { display:flex; align-items:stretch; gap:0.5rem; margin-top:0.1875rem; min-width:0; }
    .admin-list-add input { flex:1; min-width:0; }
    .admin-list-add .outline-button {
      flex:none; min-height:2.75rem; padding-inline:1rem; white-space:nowrap; border:0;
      color:var(--primary-dark); background:var(--primary-soft); border-radius:11px;
    }
    .admin-list-add .outline-button::before { content:"+"; margin-right:0.3125rem; font-size:1rem; }
    .admin-list-feedback { margin:0; }
    .admin-list-feedback.is-error { color:var(--danger); }
    @media (max-width:410px) {
      .admin-list-add { flex-direction:column; }
      .admin-list-member { display:none; }
      .settings-dialog .settings-dialog-head { --shelf-size:2.625rem; --treasure-size:2.625rem; padding:0.8125rem 0.9375rem; gap:0.625rem; }
      #robot-settings-dialog.form-api .config-fields { grid-template-columns:minmax(0,1fr); }
    }
    #reader-api-open { margin-top:.55rem; }
    #reader-api-status { color:var(--muted); font-size:.78rem; font-weight:550; }
    #reader-api-status.enabled { color:var(--mint-ink); }
    @container platform (max-width:28rem) {
      #reader-api-status { display:none; }
    }
    #reader-api-dialog {
      --service-inset:1.3rem; width:min(38rem,calc(100vw - 1.4rem)); max-width:none;
      max-height:calc(100dvh - 2rem); margin:auto; padding:0; background:var(--sheet);
      border:1px solid var(--glass-edge); border-radius:1.2rem; box-shadow:var(--glass-shadow); color:var(--ink);
      --muted:var(--glass-muted);
    }
    #reader-api-dialog[open] { display:flex; flex-direction:column; }
    .reader-api-cover {
      --treasure-size:4.25rem; display:flex; align-items:center; padding:.8rem var(--service-inset);
      color:#fff; gap:.88rem; flex:none; background:
        radial-gradient(ellipse at 100% 70%,#5377da 0, transparent 55%),
        linear-gradient(124deg,#283a76,#352966);
    }
    #reader-api-dialog .reader-api-cover h3 { color:#fff; font-size:1.27rem; }
    .reader-api-cover p { color:#e4efff; margin:.24rem 0 0; font-size:.81rem; }
    #reader-api-close { margin-left:auto; background:#ffffff1a; border-radius:50%; color:white; }
    #reader-api-close:hover { background:#ffffff40; }
    #reader-api-close:focus-visible { outline-color:#fff; }
    #qq-reader-api-config-editor { min-height:0; margin:0; overflow:auto; overscroll-behavior:contain; display:block; }
    .qq-api-card { font-size:.9rem; }
    .qq-api-card h4 { margin:0; font-size:1.03rem; color:var(--ink); }
    .qq-api-card .config-message:empty { display:none; }
    .qq-api-header {
      display:flex; align-items:center; justify-content:space-between; gap:.85rem;
      padding:1.1rem var(--service-inset); border-bottom:1px solid var(--line); background:var(--raised);
    }
    .qq-api-header p { margin:.4rem 0 0; color:var(--muted); font-size:.83rem; }
    .qq-api-toggle {
      display:flex; position:relative; align-items:center; min-height:2.75rem; flex-shrink:0;
      font-size:.89rem; font-weight:680; gap:.65rem; color:var(--ink); cursor:pointer;
    }
    .qq-api-toggle input { position:absolute; inset:0; width:100%; height:100%; margin:0; opacity:0; cursor:pointer; }
    .qq-api-toggle-track {
      display:grid; align-items:center; width:2.8rem; height:1.58rem; padding-inline:.21rem;
      border-radius:1.58rem; background:var(--muted);
    }
    .qq-api-toggle-track::after { content:""; width:1.16rem; height:1.16rem; border-radius:50%; background:white; }
    .qq-api-toggle input:checked + .qq-api-toggle-track { background:var(--accent-fill); }
    .qq-api-toggle input:checked + .qq-api-toggle-track::after { transform:translateX(1.22rem); }
    .qq-api-toggle input:focus-visible + .qq-api-toggle-track { outline:2px solid var(--primary); outline-offset:3px; }
    .qq-api-toggle:has(input:disabled) { opacity:.55; cursor:default; }
    .qq-api-keys { display:grid; gap:.85rem; padding:1rem var(--service-inset) .45rem; min-width:0; }
    .qq-api-toolbar { display:flex; align-items:center; justify-content:space-between; gap:.75rem; }
    .qq-api-toolbar > div { display:flex; flex-wrap:wrap; align-items:center; gap:.35rem .65rem; }
    .qq-api-toolbar small { color:var(--primary); font-size:.78rem; background:var(--primary-soft); border-radius:1rem; padding:.2rem .58rem; }
    .qq-api-card .outline-button, .qq-api-card [data-config-save] {
      min-height:2.75rem; padding:.45rem 1rem; border-radius:.67rem; white-space:nowrap; font-size:.88rem;
    }
    .qq-api-card [data-api-key-generate] { background:var(--primary-soft); border-color:transparent; color:var(--primary); }
    .qq-api-card [data-api-key-generate]:hover:not(:disabled) { border-color:var(--primary); }
    .qq-api-key-list {
      display:grid; gap:.46rem; list-style:none; padding:0; margin:0; min-width:0;
    }
    .qq-api-key-row {
      display:flex; align-items:center; gap:.82rem; padding:.23rem .84rem;
      border:1px solid var(--line); border-radius:.74rem; background:var(--panel);
    }
    .qq-api-key-row .key-label { font-size:.8rem; color:var(--muted); flex:none; }
    .qq-api-key-row code { overflow-wrap:anywhere; font-size:.9rem; font-variant-numeric:tabular-nums; }
    .qq-api-revoke {
      min-width:2.75rem; flex:none; margin-left:auto; min-height:2.75rem; padding:0;
      border:0; background:transparent; color:var(--danger); font:inherit; font-size:.83rem; cursor:pointer;
    }
    .qq-api-revoke:hover:not(:disabled) { text-decoration:underline; }
    .qq-api-revoke:disabled { opacity:.5; cursor:default; }
    .qq-api-empty {
      display:flex; gap:.75rem; align-items:center; color:var(--muted); background:var(--raised); line-height:1.55;
      padding:.55rem 1rem; border-radius:.9rem; font-size:.86rem; --pet-size:4.4rem;
    }
    .qq-api-created { padding: 0.875rem; border: 1px solid var(--studio-accent); border-radius: 9px; background: var(--studio-accent-soft); }
    .qq-api-created[hidden] { display: none; }
    .qq-api-created strong { color: var(--studio-accent); font-size: 0.8125rem; }
    .qq-api-created p { margin: 0.3125rem 0 0.625rem; color: var(--studio-muted); font-size: 0.75rem; }
    .qq-api-copy { display: flex; align-items: stretch; gap: 0.5rem; }
    .qq-api-card input[data-api-key-created],
    .qq-api-import textarea { min-width: 0; width: 100%; padding: 0.625rem 0.75rem; border: 1px solid var(--studio-border); border-radius: 8px; background: var(--studio-card); color: var(--studio-ink); font-family: ui-monospace, monospace; font-size: 0.75rem; }
    .qq-api-card input[data-api-key-created] { flex: 1; }
    .qq-api-import { border-top: 1px solid var(--studio-border); }
    .qq-api-import summary { width:fit-content; min-height:2.75rem; padding-block:.76rem; font-size:.84rem; color:var(--primary); cursor:pointer; }
    .qq-api-import > div { display:grid; gap:.6rem; padding-bottom:.65rem; }
    .qq-api-import label { color:var(--muted); font-size:.82rem; line-height:1.6; }
    .qq-api-import textarea { resize:vertical; min-height:5.75rem; }
    .qq-api-footer {
      display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:.5rem;
      padding:.85rem var(--service-inset); border-top:1px solid var(--line);
    }
    .qq-api-footer small { color:var(--muted); font-size:.83rem; }
    .qq-api-footer > div { display:flex; align-items:center; flex-wrap:wrap; gap:.75rem; margin-left:auto; }
    @media (max-width:600px) {
      #reader-api-dialog { --service-inset:1rem; }
      #reader-api-dialog .reader-api-cover h3 { font-size:1.05rem; }
      .reader-api-cover { --treasure-size:2.85rem; gap:.45rem; }
      .reader-api-cover p { font-size:.76rem; }
      .qq-api-header { align-items:stretch; flex-direction:column; gap:.55rem; padding-block:.85rem .5rem; }
      .qq-api-toggle { justify-content:space-between; }
      .qq-api-toolbar > div { flex-direction:column; align-items:flex-start; }
      .qq-api-key-row { padding-inline:.58rem; gap:.5rem; }
      .qq-api-footer > div, .qq-api-card [data-config-save] { width:100%; }
      .qq-api-card input[data-api-key-created],.qq-api-import textarea { font-size:1rem; }
    }
    /* 读者卡的票根保留状态与开关，主体展示身份、有效期和详情入口。 */
    #page-bot .qq-reader-toolbar { flex-wrap:wrap; margin:0 0 1rem; gap:0.625rem; font-size:0.8125rem; }
    #page-bot .qq-reader-toolbar :is(.outline-button,.primary-button) {
      min-height:2.625rem; border-radius:11px; padding-inline:1rem; font-size:0.8125rem;
    }
    #page-bot .qq-reader-toolbar :is(.qq-auth-actions,.stv-page-actions) { margin-left:auto; gap:0.5rem; }
    #page-bot .qq-reader-toolbar :is(#qq-reader-add,#jinjiang-add,#qidian-edit,#zhihu-login-open,#stv-add) {
      margin-left:auto; background:var(--accent-fill); color:#fff; border-color:transparent;
    }
    #page-bot .qq-reader-toolbar :is(#qq-reader-add,#jinjiang-add,#qidian-edit,#zhihu-login-open,#stv-add):hover:not(:disabled) {
      background:var(--accent-hover);
    }
    .account-guide {
      display:grid; grid-column:1 / -1; grid-template-columns:repeat(auto-fit,minmax(min(100%,13.5rem),1fr));
      border-radius:14px; border:1px solid var(--glass-edge); background:var(--glass-inset); padding:1.25rem; gap:1.25rem;
    }
    .account-guide > div { min-width:0; display:flex; align-items:flex-start; gap:0.6875rem; }
    .account-guide svg { color:var(--primary); flex:none; }
    .account-guide strong { display:block; font-size:0.875rem; color:var(--ink); }
    .account-guide p { margin:0.375rem 0 0; font-size:0.8125rem; line-height:1.7; color:var(--muted); text-wrap:pretty; }
    #page-bot .qq-reader-accounts {
      display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr)); gap:1rem;
    }
    #page-bot .qq-reader-account {
      --seal:color-mix(in srgb,var(--book-tone) 17%,var(--panel));
      position:relative; container:reader-card / inline-size;
      display:grid; align-content:stretch; align-items:stretch; padding:0;
      grid-template-columns:clamp(6.5rem,23%,9.4rem) minmax(0,1fr);
      grid-template-rows:auto minmax(3.625rem,auto);
      grid-template-areas:"status profile" "status membership"; gap:0;
      min-height:10.4rem; background:var(--glass-inset); border:1px solid var(--glass-edge);
      border-radius:1.15rem; box-shadow:0 .26rem .72rem #142e520b; min-width:0;
    }
    #page-bot .qq-reader-account.is-current {
      --seal:color-mix(in srgb,var(--book-tone) 34%,var(--panel));
      border-color:color-mix(in srgb,var(--book-tone) 71%,var(--line));
    }
    #page-bot .qq-reader-account.is-disabled {
      --seal:var(--raised); opacity:1; border-color:var(--line);
    }
    #page-bot .qq-reader-account:is(:focus-within,:hover) { border-color:var(--primary); }
    #page-bot .qq-reader-account-top {
      grid-area:status; display:flex; align-items:center; justify-content:center; flex-direction:column; gap:.27rem;
      background:radial-gradient(ellipse at 40% 10%,#ffffff2e,transparent 66%),var(--seal);
      border-radius:1.08rem 0 0 1.08rem; padding:.6rem .4rem; min-width:0; position:relative;
    }
    #page-bot .qq-reader-account-top::after {
      content:""; display:block; position:absolute; right:-1px; width:.43rem; height:100%; top:0;
      background:radial-gradient(circle at 100% 50%,var(--panel) .29rem,transparent .31rem) 0 0 / 100% .94rem repeat-y;
    }
    .qq-reader-account-top .book-pet { width:min(100%,5.4rem); }
    #page-bot .qq-reader-account-top .tag { display:inline-flex; align-items:center; gap:0; font-size:.8rem; background:none; padding:0; color:var(--ink); border:0; }
    #page-bot .qq-reader-account-top .tag.ok::before {
      content:""; width:.46rem; height:.46rem; display:inline-block; margin-right:.29rem; border-radius:50%; background:#009773;
    }
    #page-bot .qq-reader-account-top button { position:relative; z-index:2; }
    #page-bot .qq-reader-account-switch { height:1.45rem; width:2.7rem; flex:none; }
    #page-bot .qq-reader-account-switch span { width:1.09rem; height:1.09rem; left:.18rem; top:.18rem; }
    #page-bot .qq-reader-account-switch.on span { transform:translateX(1.25rem); }
    #page-bot .qq-reader-account-switch::after {
      content:""; position:absolute; width:100%; min-width:44px; height:max(44px,100%);
      left:50%; top:50%; transform:translate(-50%,-50%);
    }
    #qidian-account .qq-reader-account-top .outline-button {
      min-height:2.45rem; margin-top:.18rem; padding:.26rem .55rem; border-radius:.66rem; font-size:.81rem;
    }
    #page-bot .qq-reader-account-open {
      grid-area:profile; margin:0; padding:.9rem 1.2rem; display:grid; align-items:center;
      grid-template-columns:auto minmax(0,1fr) auto; gap:.88rem; min-width:0; outline-offset:-4px;
    }
    #page-bot .qq-reader-account-open::after {
      position:absolute; inset:0; content:""; border-radius:1.1rem; z-index:1;
    }
    #page-bot .qq-reader-account-open .qq-reader-avatar {
      width:3.65rem; height:3.65rem; border-radius:50%; background:var(--seal);
      color:var(--ink); font-size:1.29rem; border:2px solid var(--panel);
      box-shadow:0 0 0 1px var(--book-tone), 0 .18rem .6rem #15345c17;
    }
    #page-bot .qq-reader-account-open strong { font-size:1.16rem; color:var(--ink); }
    #page-bot .qq-reader-account-open small { font-size:.85rem; letter-spacing:.01em; }
    #page-bot .qq-reader-account-open:hover strong { color:var(--primary); }
    #page-bot .qq-reader-arrow {
      color:var(--primary); display:inline-flex; align-items:center; gap:.28rem; white-space:nowrap;
      font-size:.83rem; font-weight:650; line-height:1.4;
    }
    #page-bot .qq-reader-arrow b { font-size:1.32rem; line-height:1; }
    #page-bot .qq-reader-account-vip {
      display:flex; flex-wrap:wrap; gap:.42rem .74rem; align-items:center; color:var(--muted);
      grid-area:membership; min-width:0; margin:0 1.2rem; padding:.68rem 0; border-top:1px dashed var(--edge);
      overflow-wrap:anywhere; font-size:.9rem;
    }
    #page-bot .qq-reader-account-vip .is-vip {
      color:var(--peach-ink); background:var(--peach); border-radius:.5rem;
      padding:.25rem .54rem; font-size:.85rem; font-weight:720;
    }
    #page-bot .qq-reader-account-vip .is-vip::before { content:"✦ "; }
    #page-bot .qq-reader-account-vip .reader-expired { color:var(--danger); }
    #page-bot .qq-reader-account-vip small { font-size:.84rem; }
    #page-bot .qq-reader-account-vip button { position:relative; z-index:2; margin-left:auto; }
    #page-bot .qq-reader-empty { padding:1.5rem 1rem; background:var(--studio-soft); }
    @container reader-card (max-width:29rem) {
      #page-bot .qq-reader-account-open { padding:.65rem .78rem; gap:.28rem .65rem; grid-template-columns:auto minmax(0,1fr); }
      #page-bot .qq-reader-account-open .qq-reader-avatar { grid-row:1 / 3; width:2.73rem; height:2.73rem; }
      #page-bot .qq-reader-account-open strong { font-size:1.03rem; }
      #page-bot .qq-reader-account-open small { font-size:.78rem; }
      #page-bot .qq-reader-arrow { grid-column:2; }
      #page-bot .qq-reader-account-vip { margin-inline:.8rem; gap:.36rem .6rem; }
    }
    @container reader-card (max-width:21rem) {
      #page-bot .qq-reader-account-open { padding:.68rem .54rem; gap:.32rem .46rem; }
      #page-bot .qq-reader-account-open .qq-reader-avatar { width:2rem; height:2rem; font-size:.94rem; }
      #page-bot .qq-reader-account-open small { white-space:normal; overflow-wrap:anywhere; }
      #page-bot .qq-reader-account-vip { font-size:.82rem; }
      #page-bot .qq-reader-account-vip small { font-size:.79rem; }
    }
    @container platform (max-width:720px) {
      #page-bot .qq-reader-accounts { gap:.75rem; }
      #page-bot .qq-reader-toolbar { margin-bottom:.75rem; }
      #page-bot .qq-reader-toolbar :is(.outline-button,.primary-button) { min-height:2.75rem; padding-inline:.6875rem; }
      #page-bot .qq-reader-toolbar :is(.qq-auth-actions,.stv-page-actions) { margin-left:0; }
      .account-guide { padding:.94rem .875rem; gap:1rem; }
      .account-guide p { font-size:.8rem; }
    }
    /* 单账号平台左侧展示封面，右侧集中资料、权益和登录操作。 */
    @media (min-width:861px) {
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian) .studio-account-section,
      #page-bot #bot-panel-stv:not([hidden]) {
        display:grid; grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);
        min-height:clamp(18rem,59dvh,26rem); border-radius:23px; box-shadow:var(--glass-shadow);
      }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian,#bot-panel-stv) .account-cover {
        flex-direction:column; align-items:stretch; justify-content:flex-end; gap:0;
        padding:0; border-radius:22px 0 0 22px; min-height:0;
        background:linear-gradient(0deg,color-mix(in srgb,var(--book-sky) 76%,transparent),transparent);
      }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian,#bot-panel-stv) .account-cover::before {
        position:relative; flex:1 0 auto; width:100%; top:auto; right:auto; transform:none;
        mask-image:linear-gradient(0deg,transparent,#000 22%);
        aspect-ratio:2.48; max-height:36vw; background-size:auto 305%;
      }
      /* 知乎位于图集左半边，裁切时让画面右缘始终对准人物。 */
      #page-bot #bot-panel-zhihu .account-cover::before { background-position-x:calc(50% + 20.9cqw); }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian,#bot-panel-stv) .account-cover > div {
        order:1; padding:1rem 1.28rem 1.48rem;
      }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian,#bot-panel-stv) .studio-panel-body {
        display:flex; flex-direction:column; justify-content:center; gap:1.12rem; padding:1.52rem;
      }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian,#bot-panel-stv) .qq-reader-toolbar { margin:0; }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian) .qq-reader-account {
        grid-template-columns:clamp(6.8rem,26%,10rem) minmax(0,1fr);
        min-height:clamp(12rem,38dvh,16rem); grid-template-rows:1.25fr minmax(5rem,1fr);
      }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian) .qq-reader-account-top .book-pet { width:min(90%,7.42rem); }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian) .qq-reader-account-vip { align-content:center; }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian) .qq-reader-account-open strong { font-size:1.22rem; }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian) .qq-reader-account-top { gap:.58rem; }
      #page-bot :is(#bot-panel-zhihu,#bot-panel-qidian,#bot-panel-stv) .account-guide {
        grid-template-columns:minmax(0,1fr); gap:14px;
      }
    }
    @media (min-width:761px) {
      #page-bot .studio-bot-workspace:not(.is-archive) .studio-bot-tabs button { font-size:.93rem; }
      #page-bot :is(#bot-panel-qq,#bot-panel-jinjiang) .account-cover {
        --art-width:clamp(20rem,45cqw,33rem); min-height:clamp(7.1875rem,15.5cqw,9.625rem);
      }
    }

    /* ZLibrary 的工具和筛选跨页共用，账号信息随各自的借阅证排版。 */
    .book-pet {
      --px:0%; --py:0%; display:inline-block; flex:none; width:var(--pet-size,5rem); aspect-ratio:1.125;
      background:url("./companions.webp") var(--px) var(--py)/400% 300% no-repeat;
      filter:drop-shadow(0 .12rem .14rem #2a205b25);
      mask-image:linear-gradient(90deg, transparent,black 8% 92%,transparent),linear-gradient(transparent,black 6% 94%,transparent);
      mask-composite:intersect;
    }
    :is(.pet-1,.pet-5,.pet-9) { --px:33.3333%; }
    :is(.pet-2,.pet-6,.pet-10) { --px:66.6667%; }
    :is(.pet-3,.pet-7,.pet-11) { --px:100%; }
    :is(.pet-4,.pet-5,.pet-6,.pet-7) { --py:50%; }
    :is(.pet-8,.pet-9,.pet-10,.pet-11) { --py:100%; }
    .library-heading { display:flex; align-items:center; gap:1rem; margin-right:1.2rem; }
    #page-bot .library-heading h2 { font-size:1.32rem; font-weight:800; line-height:1.2; }
    .library-heading h2::after { content:"✦"; margin-left:.18rem; color:#e69f24; font-size:.8em; vertical-align:top; }
    .zlibrary-manager-tools {
      margin:-1rem calc(0px - var(--service-inset)) 0; padding:.85rem var(--service-inset); border-radius:17px 17px 0 0;
      background:linear-gradient(110deg,color-mix(in srgb,var(--book-sky) 72%,transparent),var(--glass-field));
    }
    .library-setup {
      --treasure-size:1.72rem; display:inline-flex; align-items:center; justify-content:center; gap:.45rem;
      padding:.38rem .96rem .38rem .55rem; border-radius:3rem; color:var(--ink); font-weight:700;
      border:1px solid var(--line); box-shadow:0 .14rem .6rem #28496717; font-size:.9rem;
      min-height:max(44px,2.65rem); background:var(--panel);
    }
    .library-setup:hover { border-color:var(--primary); color:var(--primary); }
    #zlibrary-account-editor {
      display:grid; grid-template-columns:max-content minmax(0,1fr);
      padding:1rem var(--service-inset); gap:.75rem; font-size:.84rem;
    }
    .zlibrary-manager-tools, .zlibrary-footer, .zlibrary-toolbar, .zlibrary-bulk, .zlibrary-pagination,
    .zlibrary-bulk label, .pass-marker, .pass-actions {
      display:flex; align-items:center; gap:.52rem; min-width:0;
    }
    .zlibrary-manager-tools, .library-passes, .zlibrary-footer { grid-column:1 / -1; }
    .zlibrary-action, .zlibrary-tab, #zlibrary-account-editor :is(select, input[type="search"]) {
      font:inherit; color:var(--ink); border:1px solid var(--line); border-radius:.64rem;
      background:var(--panel); min-height:max(44px,2.55rem); padding:.4rem .8rem;
      font-size:.84rem; line-height:1.42; min-width:0;
    }
    .zlibrary-action, .zlibrary-tab { font-weight:660; }
    .zlibrary-action:hover:not(:disabled), .zlibrary-tab:hover:not(:disabled) {
      background:var(--primary-soft); color:var(--primary); border-color:var(--primary);
    }
    .zlibrary-action:disabled { opacity:.55; cursor:default; }
    .zlibrary-action.is-delete { color:var(--danger); }
    .zlibrary-action:focus-visible, .zlibrary-tab:focus-visible { outline:2px solid var(--primary); outline-offset:2px; }
    .zlibrary-search { margin-left:auto; width:min(28%,21rem); position:relative; min-width:0; }
    .zlibrary-search::before, .zlibrary-search::after {
      content:""; position:absolute; left:.82rem; pointer-events:none; top:50%; color:var(--muted);
    }
    .zlibrary-search::before {
      transform:translateY(-60%); width:.75rem; height:.75rem; border:.11rem solid; border-radius:50%;
    }
    .zlibrary-search::after {
      width:.42rem; border-bottom:.11rem solid; transform:translate(.75rem,.42rem) rotate(45deg);
    }
    #zlibrary-account-editor input[type="search"] {
      width:100%; padding-inline-start:2.37rem; background:var(--glass-field); font-size:.9rem;
    }
    #zlibrary-account-editor input[type="search"]::placeholder { color:var(--muted); opacity:1; }
    #zlibrary-account-editor select { width:8.25rem; max-width:100%; padding-right:.35rem; }
    .zlibrary-tabs {
      display:flex; background:var(--glass-inset); border-radius:.7rem; padding:.18rem; gap:.16rem;
    }
    .zlibrary-tab {
      padding:.32rem .8rem; border-radius:.52rem; min-height:max(42px,2.2rem);
      border:1px solid transparent; color:var(--muted); background:transparent;
    }
    .zlibrary-tab.is-active {
      background:var(--panel); color:var(--primary); box-shadow:0 .08rem .28rem #17356321;
    }
    .zlibrary-bulk { justify-content:flex-end; gap:.65rem; color:var(--muted); font-variant-numeric:tabular-nums; }
    .zlibrary-bulk label { cursor:pointer; color:var(--ink); min-height:44px; gap:.42rem; }
    .zlibrary-bulk .zlibrary-action { padding:.26rem; border-color:transparent; background:transparent; color:var(--primary); }
    .zlibrary-bulk strong { color:var(--ink); }
    .zlibrary-bulk input[type="checkbox"], .pass-check input {
      width:1.12rem; height:1.12rem; margin:0; accent-color:var(--accent-fill); cursor:pointer;
    }
    .library-results { display:contents; }
    .library-passes {
      display:grid; gap:1rem; grid-template-columns:repeat(3,minmax(0,1fr)); padding-top:.25rem;
    }
    .library-pass {
      --cover-start:#2458ac; --cover-end:#49a6cf;
      display:flex; flex-direction:column; min-width:0; position:relative;
      background:var(--glass-inset); border:1px solid var(--glass-edge);
      border-radius:1rem; box-shadow:var(--glass-rim),0 .28rem .85rem #1d355412;
      font-variant-numeric:tabular-nums; overflow-wrap:anywhere;
    }
    .library-pass:is(:hover,:focus-within) { box-shadow:0 .43rem 1rem #132a551c; }
    .library-pass.is-selected { border-color:var(--primary); box-shadow:0 0 0 2px var(--primary); }
    .library-pass[data-status="ok"] { --cover-start:#096167; --cover-end:#28b6a3; }
    .library-pass[data-status="limited"] { --cover-start:#92421e; --cover-end:#efa74f; }
    .library-pass[data-status="error"] { --cover-start:#922d47; --cover-end:#fa8887; }
    .library-pass[data-status="off"] { --cover-start:#49477d; --cover-end:#948ac8; }
    .pass-jacket {
      display:flex; align-items:flex-start; flex-direction:column; position:relative; isolation:isolate;
      min-height:6.4rem; padding:.25rem .9rem .77rem; border-radius:.93rem .93rem 0 0; color:white;
      background:
        radial-gradient(circle at 91% 86%,#ffffff25 0 19%,transparent 19.4% 21%,#ffffff42 21.1% 21.4%,transparent 21.6%),
        linear-gradient(122deg,var(--cover-start) 0 33%,var(--cover-end));
    }
    .pass-marker { gap:.24rem; margin-left:-.56rem; }
    .pass-check { display:grid; place-items:center; width:max(44px,2.25rem); height:max(44px,2.25rem); cursor:pointer; }
    .pass-check input { color-scheme:light; accent-color:var(--cover-start); outline:2px solid white; outline-offset:-1px; border-radius:3px; }
    .pass-check input:focus-visible { outline:3px solid #ffdf77; outline-offset:3px; }
    .pass-status {
      display:inline-flex; align-items:center; gap:.33rem; font-weight:780; font-size:.78rem;
      background:#fff; color:var(--cover-start); border-radius:2rem; padding:.16rem .58rem;
    }
    .pass-status::before { content:""; width:.37rem; height:.37rem; border-radius:50%; background:currentColor; }
    .pass-jacket .book-pet { position:absolute; right:.24rem; top:50%; transform:translateY(-50%); width:min(35%,7.35rem); z-index:-1; }
    .pass-title {
      display:grid; gap:.18rem; line-height:1.38; padding:0; width:66%; text-align:left;
      color:white; border:0; background:none; font:inherit; overflow-wrap:anywhere; text-shadow:0 1px 2px #0e153434;
    }
    .pass-title:hover { text-decoration:underline; }
    .pass-title:focus-visible { outline-color:#fff; }
    .pass-title strong { font-size:1.18rem; font-weight:800; }
    .pass-title span { font-size:.84rem; font-weight:500; }
    .pass-info { display:flex; flex-direction:column; flex:1; gap:.5rem; padding:.8rem 1rem .68rem; }
    .pass-class, .pass-balance, .pass-dates > div {
      display:flex; justify-content:space-between; align-items:center; gap:.4rem;
    }
    .pass-class { color:var(--muted); font-size:.82rem; }
    .pass-class span { text-align:right; }
    .pass-class b { flex:none; color:var(--ink); }
    .pass-class b.is-vip { background:#fff0ca; color:#835000; padding:.12rem .52rem; border-radius:.32rem; }
    .pass-class b.is-vip::before { content:"✦"; margin-right:.2rem; }
    .pass-balance { align-items:baseline; font-weight:600; }
    .pass-balance span + span { color:var(--muted); font-weight:500; }
    .pass-balance strong { margin-left:.22rem; font-size:1.52rem; line-height:1.18; color:var(--primary); }
    .library-pass[data-status="limited"] .pass-balance strong { color:var(--danger); }
    .pass-info progress {
      width:100%; height:.48rem; overflow:hidden; background:var(--line);
      border:none; border-radius:2rem; appearance:none;
    }
    .pass-info progress::-webkit-progress-bar { background:transparent; }
    .pass-info progress::-webkit-progress-value { border-radius:2rem; background:linear-gradient(90deg,var(--cover-start),var(--cover-end)); }
    .pass-info progress::-moz-progress-bar { border-radius:2rem; background:linear-gradient(90deg,var(--cover-start),var(--cover-end)); }
    .pass-dates { margin:auto 0 0; display:grid; gap:.24rem; color:var(--muted); font-size:.79rem; padding-top:.18rem; }
    .pass-dates dd { text-align:right; margin:0; }
    .pass-dates dt { flex:none; }
    .pass-actions { position:relative; padding:.75rem 1rem; border-top:1px dashed var(--edge); }
    .pass-actions::before, .pass-actions::after {
      content:""; position:absolute; top:-.42rem; width:.45rem; height:.84rem;
      background:var(--raised); border:1px solid var(--line);
    }
    .pass-actions::before { left:-1px; border-left:0; border-radius:0 1rem 1rem 0; }
    .pass-actions::after { right:-1px; border-right:0; border-radius:1rem 0 0 1rem; }
    .pass-actions .zlibrary-action:first-child { flex:1.6; color:var(--primary); background:var(--primary-soft); border-color:transparent; }
    .pass-actions .zlibrary-action:last-child { flex:1; }
    .pass-actions .zlibrary-action:hover:not(:disabled) { border-color:var(--primary); }
    .pass-empty {
      --pet-size:7rem; grid-column:1/-1; display:grid; justify-items:center; background:var(--glass-inset);
      gap:.45rem; padding:1.25rem; text-align:center; color:var(--muted); border-radius:.9rem;
    }
    .pass-empty p { margin:0; }
    .zlibrary-footer { justify-content:space-between; color:var(--muted); font-size:.8rem; flex-wrap:wrap; }
    .zlibrary-pagination { gap:.8rem; }
    @container platform (max-width:68rem) {
      .library-heading { margin-right:0; gap:.57rem; }
      #page-bot .library-heading h2 { font-size:1.1rem; }
      .zlibrary-manager-tools .zlibrary-action { padding-inline:.5rem; }
      .zlibrary-manager-tools .wide-action { display:none; }
    }
    @container platform (max-width:56rem) {
      #zlibrary-account-editor { grid-template-columns:minmax(0,1fr); }
      .zlibrary-toolbar { justify-content:space-between; }
      .zlibrary-bulk { gap:.75rem; justify-content:flex-start; flex-wrap:wrap; }
      #zlibrary-account-editor .zlibrary-bulk select { margin-left:auto; }
    }
    @container platform (max-width:51rem) {
      .zlibrary-manager-tools { display:grid; grid-template-columns:repeat(4,auto) minmax(0,1fr); }
      .library-heading { grid-column:1 / -1; justify-content:space-between; }
      #page-bot .library-heading h2 { font-size:1.22rem; }
      .zlibrary-manager-tools .wide-action { display:inline; }
      .library-passes { grid-template-columns:repeat(2,minmax(0,1fr)); }
      .zlibrary-search { width:auto; flex:1; }
    }
    @container platform (max-width:46rem) {
      .library-setup { --treasure-size:1.32rem; padding:.25rem .68rem .25rem .4rem; font-size:.85rem; }
      #zlibrary-account-editor { --service-inset:.81rem; padding:1rem .81rem .81rem; gap:.6rem; }
      .zlibrary-manager-tools { grid-template-columns:1.7fr repeat(3,1fr); gap:.4rem; padding-block:.55rem; }
      #page-bot .library-heading h2 { font-size:1.13rem; }
      .zlibrary-manager-tools .zlibrary-action { padding-inline:0; font-size:.83rem; }
      .zlibrary-manager-tools .wide-action { display:none; }
      .zlibrary-search { grid-column:1 / -1; width:100%; }
      #zlibrary-account-editor select { width:7.7rem; max-width:100%; padding-inline:.32rem; }
      .zlibrary-tabs { flex:1; }
      .zlibrary-tab { flex:auto; padding-inline:.28rem; }
      .zlibrary-bulk { gap:.44rem; }
      .zlibrary-pagination { flex:1; justify-content:flex-end; white-space:nowrap; }
    }
    @container platform (max-width:36rem) {
      .library-passes { grid-template-columns:minmax(0,1fr); gap:.85rem; }
      .zlibrary-bulk {
        display:grid; grid-template-columns:repeat(2,minmax(0,1fr)) 6.8rem; row-gap:0;
        border-block:1px solid var(--line); padding:.25rem 0;
      }
      .zlibrary-bulk label { gap:.3rem; white-space:nowrap; }
      .zlibrary-bulk > span { text-align:center; }
      #zlibrary-account-editor .zlibrary-bulk select { grid-area:1 / 3; width:100%; }
      .zlibrary-bulk .zlibrary-action { padding:0; }
      .zlibrary-bulk [data-zlibrary-select-all] { grid-column:1 / 3; justify-self:start; }
      .zlibrary-pagination { flex-basis:100%; justify-content:space-between; }
      .pass-jacket { padding-bottom:.9rem; }
      .pass-title { gap:.22rem; }
      .pass-title strong { font-size:1.25rem; }
      .pass-title span { font-size:.9rem; }
      .pass-info { font-size:.93rem; }
      .pass-class,.pass-dates { font-size:.87rem; }
      .pass-actions .zlibrary-action { font-size:.93rem; padding-inline:.4rem; }
    }
    @container platform (max-width:29rem) {
      #zlibrary-account-editor { grid-template-columns:1.65fr repeat(3,1fr); gap:.45rem; padding-top:.65rem; }
      .zlibrary-manager-tools, .zlibrary-toolbar { display:contents; }
      .library-heading { background:var(--book-sky); margin:-.65rem -.81rem .23rem; padding:.45rem .8rem; border-radius:17px 17px 0 0; }
      .zlibrary-toolbar select { grid-area:3 / 3 / 4 / 5; }
      .zlibrary-manager-tools .zlibrary-search { grid-column:1 / 3; }
      #zlibrary-account-editor .zlibrary-search input { font-size:1rem; padding-left:.6rem; }
      .zlibrary-search::before, .zlibrary-search::after { display:none; }
      .zlibrary-tabs,.zlibrary-bulk { grid-column:1 / -1; }
      #zlibrary-account-editor :is(.zlibrary-action,select,.zlibrary-bulk) { font-size:.8rem; }
      #zlibrary-account-editor .zlibrary-toolbar select { width:100%; }
      .zlibrary-bulk { grid-template-columns:auto 1fr 6.5rem; }
    }
    @container platform (max-width:20rem) {
      #page-bot .library-heading h2 { font-size:.97rem; }
      .library-heading h2::after { display:none; }
      #zlibrary-account-editor { --service-inset:.65rem; padding:.65rem; grid-template-columns:1.7fr repeat(3,1fr); }
      .library-heading { margin-inline:-.65rem; }
      .zlibrary-tab { font-size:.78rem; }
      .zlibrary-bulk { grid-template-columns:repeat(2,minmax(0,1fr)); gap:0; }
      .zlibrary-bulk [data-zlibrary-select-all] { grid-column:1; }
      #zlibrary-account-editor .zlibrary-bulk select { grid-area:3 / 1 / 4 / 3; }
      .zlibrary-bulk > span { text-align:right; }
      .pass-class,.pass-dates,.pass-balance { font-size:.8rem; }
      .pass-title span { font-size:.83rem; }
    }
    #zlibrary-registration-dialog { width:min(32rem,calc(100% - 1.35rem)); }
    .library-setup-note { font-size:.84rem; color:var(--muted); line-height:1.7; }
    .library-setup-note strong { display:block; color:var(--primary); font-size:.93rem; }
    #zlibrary-registration-config-editor { margin-top:1rem; gap:1.1rem; }
    #zlibrary-registration-config-editor :is(.config-group,.config-fields,.config-actions) {
      grid-template-columns:minmax(0,1fr); gap:1rem; border:none; padding:0;
      background:transparent; box-shadow:none; border-radius:0; margin:0; max-width:none;
    }
    #zlibrary-registration-config-editor .config-field label { margin:0 0 .4rem; font-size:.92rem; color:var(--ink); }
    #zlibrary-registration-config-editor .config-field small { font-size:.8rem; color:var(--muted); }
    #zlibrary-registration-config-editor .config-actions { display:grid; gap:.4rem; }
    #zlibrary-registration-config-editor [data-config-save] { min-height:2.9rem; font-size:.93rem; }
    #zlibrary-registration-config-editor .config-message:empty, .zlibrary-dialog-message:empty { display:none; }
    body:not(.messages-workspace) :is(.zlibrary-dialog, .qq-reader-modal) {
      --panel: var(--studio-card);
      --line: var(--studio-border);
      --ink: var(--studio-ink);
      --muted:var(--glass-muted);
      --raised: var(--studio-soft);
      --primary: var(--studio-accent);
      --primary-soft: var(--studio-accent-soft);
      border-radius: 19px;
      background:var(--sheet); border-color:var(--glass-edge);
      box-shadow:var(--glass-shadow);
    }
    body:not(.messages-workspace) .zlibrary-dialog .zlibrary-action.is-primary,
    #page-bot .zlibrary-action.is-primary {
      background: var(--accent-fill);
      border-color: var(--accent-fill);
      color: #fff;
    }
    body:not(.messages-workspace) .zlibrary-dialog .zlibrary-action.is-primary:hover:not(:disabled),
    #page-bot .zlibrary-action.is-primary:hover:not(:disabled) {
      background: var(--accent-hover);
      border-color: var(--accent-hover);
    }


    /* 平台的插画、色调在账号详情和登录窗口中保持一致。 */
    #qq-reader-account-dialog { --stamp:33.33% 0; --cover-color:#68c3ff; }
    #jinjiang-account-dialog { --stamp:66.67% 0; --cover-color:#ffb1cb; --page-x:99.3%; }
    #qidian-account-dialog { --stamp:0 100%; --cover-color:#ffb772; --page-x:99.3%; --page-y:50%; }
    :is(#zhihu-login-dialog,#zhihu-account-dialog) { --stamp:33.33% 100%; --cover-color:#81b8ff; --page-y:99.7%; }
    #stv-account-dialog { --stamp:66.67% 100%; --cover-color:#4ce1ae; --page-x:99.3%; --page-y:99.7%; }
    .reader-dialog[open] {
      --sky:color-mix(in srgb,var(--cover-color) 20%,var(--panel));
      width:min(43rem,calc(100vw - 1.7rem)); max-height:calc(100dvh - 1.6rem);
      font-size:.92rem;
    }
    .reader-dialog[open]:has(.qq-reader-detail:not([hidden])) { width:min(47rem,calc(100vw - 1.7rem)); }
    .reader-dialog .qq-reader-modal-head h3 {
      display:flex; align-items:center; gap:.63rem; font-size:1.25rem; line-height:1.35; min-width:0;
      overflow-wrap:anywhere; text-wrap:pretty;
    }
    .reader-dialog .qq-reader-modal-head h3::before {
      content:""; display:block; flex:0 0 2.6rem; height:2.6rem;
      background:url("./shelf.webp") var(--stamp,0 0)/400% 200% no-repeat;
    }
    body:not(.messages-workspace) .reader-dialog .qq-reader-modal-head {
      position:relative; isolation:isolate; min-height:5.8rem; overflow:hidden;
      background:linear-gradient(112deg,transparent,color-mix(in srgb,var(--sky) 75%,transparent) 66%),var(--glass-inset);
      padding:.78rem 1.1rem .78rem 1.3rem; border-color:var(--line); gap:.75rem;
    }
    .reader-dialog .qq-reader-modal-head::after {
      content:""; position:absolute; z-index:-1; width:17rem; aspect-ratio:2.48;
      top:51%; right:2.05rem; transform:translateY(-50%); pointer-events:none;
      background:url("./chapters.webp") var(--page-x,.7%) var(--page-y,.35%)/203% 305% no-repeat;
      mask-image:linear-gradient(90deg,transparent,#000 38% 84%,transparent);
    }
    :root[data-theme="dark"] .reader-dialog .qq-reader-modal-head::after { filter:brightness(.76); }
    .reader-dialog .qq-reader-modal-head > :first-child { max-width:62%; }
    .reader-dialog .qq-reader-modal-close {
      align-self:flex-start; border-radius:50%; background:var(--panel); color:var(--ink); box-shadow:0 .1rem .6rem #18315020;
      width:max(44px,2.3rem); height:max(44px,2.3rem); flex:0 0 max(44px,2.3rem); font-size:1.52rem;
    }
    .reader-dialog .qq-reader-modal-close:hover { color:var(--primary); background:var(--primary-soft); }
    .reader-dialog .qq-reader-modal-body { padding:1.3rem 1.45rem 1.4rem; }
    .reader-dialog .qq-reader-detail, .reader-dialog .qq-reader-add-panel { gap:1rem; }
    .reader-dialog .qq-reader-detail-head .qq-reader-avatar {
      flex:0 0 3.6rem; width:3.6rem; height:3.6rem; background:var(--sky); font-size:1.38rem; color:var(--ink);
    }
    .reader-dialog .qq-reader-detail-head .outline-button { min-height:2.75rem; font-size:.86rem; }
    .reader-dialog .qq-reader-detail-copy strong { font-size:1.1rem; line-height:1.4; }
    .reader-dialog .qq-reader-detail-copy small, .reader-dialog .qq-reader-field-hint { color:var(--muted); font-size:.84rem; line-height:1.65; }
    .reader-dialog .qq-reader-field-hint { text-wrap:pretty; }
    .reader-dialog .qq-reader-profile {
      grid-template-columns:repeat(2,minmax(0,1fr)); gap:0 .92rem; padding:0;
      border:0; background:transparent; border-radius:0;
    }
    .reader-dialog .qq-reader-profile > div { padding:.61rem .2rem; align-content:center; }
    .reader-dialog .qq-reader-profile > div:nth-child(n+3) { border-top:1px dashed var(--edge); }
    .reader-dialog .qq-reader-profile dt { font-size:.8rem; margin-bottom:.28rem; }
    .reader-dialog .qq-reader-profile dd { font-size:.91rem; font-weight:670; line-height:1.5; }
    .reader-dialog .qq-reader-profile .qidian-offer { background:var(--sky); padding:.54rem .75rem; border-radius:.65rem; }
    .reader-dialog .qq-reader-profile .qidian-offer dt { display:none; }
    .reader-dialog .qq-reader-profile .qidian-offer dd { color:var(--ink); }
    .reader-dialog .qq-reader-detail > .qq-auth-actions {
      border-top:1px solid var(--line); padding-top:.9rem; gap:.58rem; align-items:center;
    }
    .reader-dialog .qq-reader-detail > .config-message:empty { display:none; }
    .reader-dialog .qq-auth-row input { min-width:0; width:100%; }
    .reader-dialog .qq-reader-new-key { display:flex; align-items:center; }
    .reader-dialog .qq-reader-new-key .text-button { position:absolute; inset-inline-end:.24rem; min-width:2.9rem; min-height:2.75rem; font-size:.82rem; }
    .reader-dialog .qq-reader-new-key input { padding-inline-end:3.5rem; }
    .reader-dialog .qq-reader-key-row > div, .reader-dialog .qq-auth-row { gap:.7rem; }
    .reader-dialog .qq-reader-key-row { gap:.48rem; }
    .reader-dialog .qq-auth-row label { margin-bottom:.4rem; }
    .reader-dialog .qq-auth-row > div { min-width:0; }
    .reader-dialog .qq-reader-field-label,.reader-dialog .qq-reader-key-row label,#stv-login-form label,.reader-dialog .zhihu-login-form label {
      font-size:.87rem; font-weight:660; color:var(--ink);
    }
    @media (min-width:710px) {
      .reader-dialog .qq-reader-detail {
        grid-template-columns:minmax(10rem,29%) minmax(0,1fr); gap:1.05rem 1.35rem;
      }
      .reader-dialog .qq-reader-detail > :not(.qq-reader-detail-head,.qq-reader-profile) { grid-column:1 / -1; }
      .reader-dialog .qq-reader-detail-head {
        flex-direction:column; text-align:center; justify-content:center; gap:.66rem;
        background:linear-gradient(150deg,var(--sky),var(--raised)); border-radius:.96rem; padding:1.1rem .72rem;
      }
      .reader-dialog .qq-reader-detail-head .qq-reader-avatar {
        flex-basis:4.4rem; width:4.4rem; height:4.4rem; border:.18rem solid var(--panel);
        background:var(--panel); box-shadow:0 .15rem .9rem #17315718;
      }
      .reader-dialog .qq-reader-detail-head .qq-reader-detail-copy { flex:none; max-width:100%; }
      .reader-dialog .qq-reader-detail-head .outline-button { background:var(--panel); border-radius:2rem; }
    }
    @media (max-width:709px), (max-height:620px) {
      .reader-dialog[open], .reader-dialog[open]:has(.qq-reader-detail:not([hidden])) {
        width:min(39rem,calc(100vw - 1rem)); max-height:calc(100dvh - 1rem);
      }
      body:not(.messages-workspace) .reader-dialog .qq-reader-modal-head {
        min-height:4.6rem; padding:.55rem .7rem .55rem .98rem; gap:.65rem;
      }
      .reader-dialog .qq-reader-modal-head::after {
        width:14rem; right:1.52rem; mask-image:linear-gradient(90deg,transparent 40%,#000 64% 85%,transparent);
      }
      .reader-dialog .qq-reader-modal-head h3 { font-size:1.04rem; gap:.4rem; }
      .reader-dialog .qq-reader-modal-head h3::before { height:1.89rem; flex-basis:1.89rem; }
      .reader-dialog .qq-reader-modal-body { padding:.94rem 1rem; }
      .reader-dialog .qq-reader-detail-head {
        display:flex; flex-wrap:wrap; background:var(--raised); padding:.84rem; border-radius:.76rem; gap:.7rem;
      }
      .reader-dialog .qq-reader-detail-head .qq-reader-avatar { flex-basis:2.78rem; width:2.78rem; height:2.78rem; }
      .reader-dialog .qq-reader-detail-head .outline-button { padding-inline:.62rem; font-size:.81rem; }
      .reader-dialog .qq-reader-detail-copy { min-width:min(100%,5rem); }
      .reader-dialog .qq-reader-detail-copy strong { font-size:1rem; }
      .reader-dialog .qq-reader-profile { gap:0 .72rem; }
      .reader-dialog .qq-reader-detail { gap:.74rem; }
      .reader-dialog .qq-reader-new-key input { min-height:44px; }
    }
    @media (max-width:400px) {
      .reader-dialog .qq-reader-modal-head::after { right:1.6rem; mask-image:linear-gradient(90deg,transparent 51%,#000 65% 85%,transparent); }
      .reader-dialog .qq-reader-modal-head h3::before { display:none; }
      .reader-dialog .qq-reader-modal-head > :first-child { max-width:53%; }
      .reader-dialog .qq-reader-detail-head .outline-button { max-width:100%; }
      .reader-dialog .qq-reader-detail > .qq-auth-actions button { flex:1 1 auto; padding-inline:.47rem; }
    }
    .qq-reader-modal .qq-auth-tabs, .stv-modal .stv-detail-tabs {
      display:grid; grid-auto-flow:column; grid-auto-columns:minmax(0,1fr);
      padding:0.25rem; border:1px solid var(--line); background:var(--input); gap:0.25rem; border-radius:14px;
    }
    .qq-reader-modal .qq-auth-tab, .stv-modal .stv-detail-tabs [role="tab"] {
      min-height:2.75rem; padding:0.375rem 0.25rem; border-radius:10px; font-size:0.8125rem; color:var(--muted);
      border:0; background:transparent;
    }
    .qq-reader-modal .qq-auth-tab.active, .stv-modal .stv-detail-tabs [role="tab"][aria-selected="true"] {
      color:var(--primary); box-shadow:0 2px 8px #142d5b13; background:var(--panel);
    }
    .qq-reader-modal .qq-auth-tab:hover { color:var(--primary); }
    .qq-reader-modal .qq-reader-scan-panel {
      min-width:0; text-align:center; justify-items:center; align-content:center; min-height:9.4375rem;
      background:var(--input); border:1px dashed var(--edge); padding:1.25rem 1rem; border-radius:15px;
    }
    .qq-reader-modal .qq-reader-scan-panel .qq-reader-qr-image { order:-1; width:min(100%,13.5rem); background:white; }
    .qq-reader-modal .qq-reader-scan-panel .text-button { min-width:5.25rem; min-height:2.75rem; margin:0; }
    .qq-reader-modal :is(.outline-button,.primary-button,.qq-reader-delete),.zlibrary-dialog .zlibrary-action {
      min-height:2.75rem; padding-inline:0.9375rem; border-radius:11px; font-size:0.8125rem;
    }
    .qq-reader-modal :is(#stv-login,#qidian-scan-start,#jinjiang-scan-start,#qq-reader-scan-start):not(:disabled) {
      color:#fff; background:var(--accent-fill); border-color:transparent;
    }
    .qq-reader-modal :is(#stv-login,#qidian-scan-start,#jinjiang-scan-start,#qq-reader-scan-start):hover:not(:disabled) {
      background:var(--accent-hover);
    }
    .qq-reader-modal .qq-reader-modal-body :is(input:not([type="checkbox"],[type="radio"]),textarea),
    .zlibrary-dialog .zlibrary-dialog-body :is(input,textarea) {
      background:var(--glass-field); min-height:2.75rem; color:var(--ink); border-radius:11px; font-size:0.875rem;
    }
    .qq-reader-modal .qq-reader-modal-body textarea { min-height:6.125rem; }
    .qq-reader-modal .qq-reader-modal-body :is(input,textarea):focus, .zlibrary-dialog .zlibrary-dialog-body :is(input,textarea):focus {
      outline:2px solid var(--primary); outline-offset:2px; box-shadow:none; background:var(--panel);
    }
    #qidian-device-panel { border-top:1px solid var(--line); padding-top:0.9375rem; gap:0.5625rem; }
    #qidian-cookie-panel:not([hidden]) { display:grid; gap:0.5625rem; }
    #stv-login-form { grid-template-columns:repeat(2,minmax(0,1fr)); gap:0.875rem; }
    #stv-login-form > :first-child,#stv-login-form .config-actions { grid-column:1 / -1; }
    #stv-login-form .config-actions { margin-top:0.3125rem; justify-content:flex-end; }
    .qq-reader-modal .qq-reader-add-panel .qq-auth-actions, .zhihu-login-form > .config-actions {
      justify-content:flex-end; padding-top:0.1875rem;
    }
    .zlibrary-dialog {
      width:min(37rem,calc(100vw - 1.35rem)); max-height:calc(100dvh - 2rem);
      overflow:auto; overscroll-behavior:contain; padding:0; border:1px solid var(--line);
      color:var(--ink); font-size:.88rem;
    }
    .zlibrary-dialog header {
      --pet-size:5.4rem; display:flex; align-items:center; gap:.82rem;
      padding:.55rem 1.35rem .55rem 1rem; border-bottom:1px solid var(--line);
      background:linear-gradient(115deg,#4dbbfb45,transparent 62%),var(--glass-inset);
    }
    .zlibrary-dialog header h2 { margin:0; font-size:1.27rem; line-height:1.38; }
    .zlibrary-dialog .zlibrary-detail-email { color:var(--ink); margin:.22rem 0 0; font-size:.9rem; overflow-wrap:anywhere; }
    .zlibrary-dialog header [data-z-close] { margin-left:auto; border-radius:50%; background:var(--panel); color:var(--ink); }
    .zlibrary-dialog-body { padding:1.3rem 1.45rem; }
    .zlibrary-dialog-body > p,.zlibrary-help p { line-height:1.75; color:var(--muted); margin:0 0 .84rem; }
    .zlibrary-dialog-body label { display:flex; flex-direction:column; gap:.5rem; font-weight:650; margin:1rem 0; }
    .zlibrary-dialog-body :is(input,textarea) {
      width:100%; box-sizing:border-box; background:var(--glass-field); border:1px solid var(--line);
      border-radius:.65rem; padding:.64rem .85rem; color:var(--ink); font:inherit; font-weight:450;
    }
    .zlibrary-dialog input[type=file] { background:transparent; cursor:pointer; }
    .zlibrary-dialog input::file-selector-button {
      font:inherit; padding:.38rem .7rem; margin-right:.6rem; background:var(--primary-soft); border:0;
      border-radius:.43rem; color:var(--primary); cursor:pointer;
    }
    .zlibrary-dialog-body textarea { resize:vertical; line-height:1.55; }
    .zlibrary-dialog-actions { display:flex; gap:.6rem; flex-wrap:wrap; margin-top:1.4rem; }
    .zlibrary-dialog-actions .is-delete { margin-right:auto; }
    .zlibrary-dialog .library-naming { display:grid; grid-template-columns:2fr 3fr; gap:.9rem; }
    .zlibrary-dialog .library-naming label { margin:0; min-width:0; }
    .zlibrary-detail-grid {
      display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); margin:0 0 1.14rem;
      border-radius:.86rem; padding:.5rem 1.15rem; background:var(--input); gap:0 .9rem;
    }
    .zlibrary-detail-grid > div { padding:.78rem 0; }
    .zlibrary-detail-grid > div:nth-child(n+3) { border-top:1px dashed var(--edge); }
    .zlibrary-detail-grid dt { color:var(--muted); font-size:.8rem; }
    .zlibrary-detail-grid dd { margin:.26rem 0 0; font-weight:660; overflow-wrap:anywhere; }
    .zlibrary-dialog-message { margin:0; padding:0 1.45rem 1rem; color:var(--muted); overflow-wrap:anywhere; }
    .zlibrary-import-result { white-space:pre-wrap; overflow-wrap:anywhere; font:inherit; line-height:1.8; max-height:12rem; overflow:auto; }
    .zlibrary-import-result:empty { margin:0; }
    .zlibrary-help { padding:0; margin:0; list-style:none; counter-reset:guide; }
    .zlibrary-help li { padding-left:2.2rem; position:relative; counter-increment:guide; }
    .zlibrary-help li::before {
      content:counter(guide); display:grid; place-items:center; position:absolute; left:0; top:0;
      border-radius:50%; width:1.6rem; height:1.6rem; background:var(--primary-soft); color:var(--primary); font-weight:760;
    }
    .zlibrary-help li strong { display:block; font-size:.94rem; margin-bottom:.3rem; line-height:1.65; }
    @media(max-width:580px) {
      .zlibrary-dialog { max-height:calc(100dvh - 1rem); }
      .zlibrary-dialog header { --pet-size:3.5rem; gap:.4rem; padding:.6rem .7rem; }
      .zlibrary-dialog header h2 { font-size:1.08rem; }
      .zlibrary-dialog .zlibrary-detail-email { font-size:.82rem; }
      .zlibrary-dialog-body { padding:1rem; }
      .zlibrary-dialog .library-naming { grid-template-columns:minmax(0,1fr); }
      .zlibrary-detail-grid { padding:.32rem .8rem; font-size:.84rem; }
      .zlibrary-dialog .zlibrary-dialog-actions { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.55rem; }
      .zlibrary-dialog .zlibrary-dialog-actions button { padding-inline:.25rem; margin:0; }
      .zlibrary-dialog .zlibrary-dialog-actions .is-primary { grid-column:1/-1; }
    }
    @media (min-width:1120px) and (min-aspect-ratio:3/2) {
      #zlibrary-account-editor { gap:.47rem; }
      .pass-info { gap:.4rem; padding-block:.6rem; }
      .pass-actions { padding-block:.54rem; }
      .zlibrary-manager-tools { padding-block:.64rem; }
    }
    #account-delete-dialog .qq-reader-modal-head { color:var(--danger); }
    #account-delete-dialog #account-delete-confirm { background:var(--danger); color:var(--panel); }
    @media (max-width:760px) {
      body:not(.messages-workspace) .qq-reader-modal .qq-reader-modal-body :is(input:not([type="checkbox"],[type="radio"]),textarea),
      #page-bot .studio-bot-panel :is(textarea,input:not([type="checkbox"],[type="radio"])),
      .zlibrary-dialog .zlibrary-dialog-body :is(input,textarea),
      #database-config-editor .config-field :is(input,select) { font-size:1rem; }
    }
    @media (max-width:520px) {
      #qq-reader-account-dialog .qq-auth-tabs {
        grid-template-columns:repeat(2,minmax(0,1fr)); grid-auto-flow:row;
      }
      .qq-reader-modal .qq-reader-scan-panel { padding:0.9375rem; min-height:8.25rem; }
      #stv-login-form { grid-template-columns:minmax(0,1fr); }
      #stv-login-form .config-actions button,.qq-reader-modal .qq-reader-add-panel .qq-auth-actions > button:only-child {
        flex:1;
      }
      .qq-reader-modal .qq-reader-code-row { flex-wrap:wrap; }
      .qq-reader-modal .qq-reader-code-row input { flex:1 1 135px; }
    }


    /* 小说图鉴。平台按后台顺序平分到两页，窄屏连续阅读。 */
    #console-workspace:has(#page-novels:not([hidden])) > .page-heading {
      position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%);
    }
    body:not(.messages-workspace) .main:has(#page-novels:not([hidden])) {
      padding-block:5px 10px; display:grid; align-items:safe center;
    }
    .studio-novel-grid {
      --leaf:#fffdf7; --paper-shade:#eadbb9; --hairline:#ddc9a1; --foil:#edc070; --spine:#223d78;
      --stamp-size:clamp(39px,5.4vh,65px);
      --shelf-size:calc(var(--stamp-size) * .91);
      width:100%; margin:auto; padding:5px 10px 14px;
      display:grid; gap:clamp(14px,2.45vh,30px);
    }
    :root[data-theme="dark"] .studio-novel-grid {
      --leaf:#142348; --paper-shade:#263656; --hairline:#384973; --foil:#ca9d57; --spine:#091431;
    }
    .novel-masthead {
      display:grid; grid-template-columns:1.18fr 1fr 1fr; align-items:center;
      background:var(--glass-navy);
      color:white; padding:11px 18px; border:1px solid #fbd88f; border-radius:25px 8px;
      box-shadow:var(--glass-rim),var(--stage-shadow); -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    .novel-inscription,.studio-novel-control { display:flex; gap:16px; align-items:center; min-width:0; }
    .novel-inscription { --stamp-size:clamp(55px,7.7vh,89px); }
    #page-novels .novel-inscription h2 { margin:0 0 2px; font-size:clamp(1.25rem,1.65vw,1.75rem); color:white; letter-spacing:.07em; }
    #novel-enabled-count { color:#ffdb90; font-size:0.875rem; font-weight:620; font-variant-numeric:tabular-nums; }
    .studio-novel-control {
      justify-content:space-between; padding:3px clamp(14px,2vw,34px); border-left:1px solid #e5ecff40;
    }
    #page-novels .studio-novel-control h3 { color:white; font-size:1rem; }
    .studio-novel-control p { margin:4px 0 0; color:#d2e5ff; font-size:0.75rem; line-height:1.5; }
    .studio-novel-control .switch { outline:1px solid #f9dc9680; outline-offset:3px; flex-shrink:0; }
    .studio-novel-control .switch:focus-visible { outline:3px solid #fff1a4; outline-offset:4px; }
    .novel-album {
      position:relative; isolation:isolate; border-radius:24px 24px 19px 19px; margin:0;
      background:var(--glass-warm); border:2px solid var(--foil);
      --muted:var(--glass-muted);
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
      box-shadow:var(--glass-rim),0 4px 0 var(--paper-shade),0 6px 0 var(--hairline),0 9px 0 var(--leaf),0 4px 0 8px var(--spine),0 6px 0 9px var(--foil),0 18px 26px #06173955;
    }
    .novel-album::before {
      content:""; position:absolute; z-index:-1; inset:-2px 0; border-radius:inherit;
      background:linear-gradient(90deg,var(--paper-shade),transparent 2%,transparent 45%,color-mix(in srgb,var(--paper-shade) 52%,transparent) 49%,#75532a4a 49.85%,#422f2a6e 50%,#916a343a 50.3%,color-mix(in srgb,var(--paper-shade) 45%,transparent) 51%,transparent 55%,transparent 98%,var(--paper-shade));
    }
    .novel-album::after {
      content:""; position:absolute; left:50%; top:-8px; transform:translateX(-50%); width:28px; height:51px;
      background:linear-gradient(90deg,#9c3047,#ed5465 50%,#b42e44);
      clip-path:polygon(0 0,100% 0,100% 100%,50% 76%,0 100%);
    }
    #novel-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); }
    .novel-leaf {
      display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); padding:18px 5% 8px; align-content:start;
      gap:0 clamp(9px,1.1vw,26px);
    }
    .novel-leaf:first-child { padding-right:6%; }
    .novel-leaf:last-child { padding-left:6%; }
    .novel-item {
      position:relative; isolation:isolate; display:flex; flex-direction:column; align-items:center; justify-content:center;
      gap:4px; padding:5px 0; min-width:0; min-height:clamp(77px,10.9vh,128px);
      border:0; border-bottom:1px dashed var(--hairline); background:transparent; color:var(--ink);
    }
    .novel-item::before {
      content:""; position:absolute; z-index:-1; inset:4px 0; border-radius:16px; opacity:0; background:var(--primary-soft);
    }
    .novel-item:hover::before,.novel-item:focus-visible::before { opacity:.82; }
    .novel-item:focus-visible { outline:2px solid var(--primary); outline-offset:1px; border-radius:14px; }
    .novel-item strong { font-size:clamp(0.875rem,1.14vw,1.15rem); font-weight:660; line-height:1.35; overflow-wrap:anywhere; }
    .novel-symbol {
      width:var(--stamp-size,44px); aspect-ratio:1; display:inline-block; flex:none;
      background:var(--icons) var(--icon-x,0) var(--icon-y,0)/400% 300% no-repeat;
    }
    .symbol-a { --icons:url("./novel-a.webp"); }
    .symbol-b { --icons:url("./novel-b.webp"); }
    .col-1 { --icon-x:33.333%; } .col-2 { --icon-x:66.6667%; } .col-3 { --icon-x:100%; }
    .row-1 { --icon-y:50%; } .row-2 { --icon-y:100%; }
    .novel-item :is(.novel-symbol,.shelf-icon) { filter:drop-shadow(0 3px 2px #47290420); }
    .novel-check {
      position:absolute; right:calc(50% - var(--stamp-size)/2 - 13px); top:calc(50% - 7px);
      display:grid; place-items:center; height:19px; width:19px; border-radius:50%;
      border:2px solid var(--leaf); box-shadow:0 1px 3px #47360d26; background:#137d62; color:white;
    }
    .novel-check::before { content:""; width:7px; height:4px; border-left:2px solid; border-bottom:2px solid; transform:translateY(-1px) rotate(-45deg); }
    .novel-item[aria-pressed="false"] { color:var(--muted); }
    .novel-item[aria-pressed="false"] :is(.novel-symbol,.shelf-icon) { filter:grayscale(.94); opacity:.56; }
    .novel-item[aria-pressed="false"] .novel-check { background:#68768e; }
    .novel-item[aria-pressed="false"] .novel-check::before { transform:none; height:0; border-left:0; }

    #novel-grid[data-sortable=true] .novel-item:not(:disabled) {
      cursor:grab; touch-action:manipulation; user-select:none; -webkit-user-select:none; -webkit-touch-callout:none;
    }
    #novel-grid[data-sortable=true] .novel-item :is(.novel-symbol,.shelf-icon,.novel-check) {
      touch-action:none; pointer-events:auto;
    }
    #novel-grid.sorting .novel-item { cursor:grabbing; }
    #novel-grid.sorting .novel-item.moving { opacity:.32; }
    #novel-grid.sorting .novel-item:is(.insert-before,.insert-after)::before {
      opacity:1; background:var(--primary-soft); outline:2px dashed var(--primary);
    }
    #novel-grid.sorting .novel-item:is(.insert-before,.insert-after)::after {
      content:""; position:absolute; top:12%; bottom:12%; width:4px; border-radius:3px; background:var(--primary);
    }
    #novel-grid .insert-before::after { left:-2px; }
    #novel-grid .insert-after::after { right:-2px; }
    #novel-grid.sorting .wrong-group { cursor:not-allowed; }
    #novel-grid.sorting .wrong-group::before { opacity:1; background:var(--danger-bg); outline:1px dashed var(--danger); }
    #novels .novel-drag-ghost {
      position:fixed; z-index:1000; top:0; left:0; margin:0; min-height:0; max-width:none; pointer-events:none;
      border-radius:14px; border:1px solid var(--foil); box-shadow:0 5px 15px #101e4740;
      background:var(--leaf); color:var(--ink); opacity:.94; transition:none; user-select:none;
    }
    #novels .novel-drag-ghost * { pointer-events:none; }
    #novels[aria-busy=true] #novel-order-hint { color:var(--primary); }
    .novel-album footer { align-items:center; gap:10px; }
    .novel-album footer span { padding-inline:6px; }
    @media(max-width:760px) {
      .novel-desktop-hint { display:none; }
      .novel-album footer { font-size:.74rem; }
    }
    .novel-description { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
    .novel-album footer { display:grid; grid-template-columns:1fr 1fr; color:var(--muted); font-size:0.75rem; padding-bottom:14px; text-align:center; }
    @media (prefers-reduced-motion:no-preference) {
      .novel-item :is(.novel-symbol,.shelf-icon) { transition:transform .2s ease; }
      .novel-item:hover:not(:disabled) :is(.novel-symbol,.shelf-icon) { transform:translateY(-3px) rotate(-6deg) scale(1.07); }
    }
    @media (max-height:780px) and (min-width:761px) {
      .studio-novel-grid { --stamp-size:38px; gap:12px; }
      .novel-inscription { --stamp-size:50px; }
      .novel-masthead { padding:9px 16px; }
      .novel-leaf { padding-top:10px; }
      .novel-item { min-height:clamp(66px,10.6vh,81px); gap:2px; }
      .novel-item strong { font-size:0.8125rem; }
      .novel-album footer { padding-bottom:9px; }
    }
    @media (max-width:1000px) {
      .novel-masthead { grid-template-columns:1fr 1fr 1.05fr; padding:11px 12px; }
      .studio-novel-control { gap:8px; padding-inline:11px; }
      #page-novels .studio-novel-control h3 { font-size:0.875rem; }
      .novel-inscription { gap:9px; }
      .novel-leaf { gap:0 7px; }
    }
    @media (min-width:761px) and (max-width:1000px) {
      .novel-masthead { grid-template-columns:1.08fr .92fr 1.1fr; }
      .novel-inscription { --stamp-size:clamp(38px,5.6vw,52px); }
      #page-novels .novel-inscription h2 { font-size:1rem; letter-spacing:.02em; }
      .novel-leaf { gap:0 4px; padding-inline:3%; }
      .novel-item strong { font-size:clamp(12.5px,1.62vw,15px); }
    }
    @media (max-width:760px) {
      .studio-novel-grid { padding:2px 3px 11px; --stamp-size:44px; }
      .novel-masthead { grid-template-columns:repeat(2,minmax(0,1fr)); padding:9px 14px 13px; gap:10px; border-radius:20px 8px; }
      .novel-inscription { grid-column:1 / -1; --stamp-size:47px; padding-bottom:8px; border-bottom:1px solid #e5ecff3b; }
      .novel-inscription div { flex:1; display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:5px; }
      #page-novels .novel-inscription h2 { font-size:1.1875rem; }
      #novel-enabled-count { font-size:0.75rem; }
      .studio-novel-control { border:none; padding:0 5px 0 0; }
      .studio-novel-control p { font-size:.75rem; }
      .novel-album { border-radius:17px; box-shadow:var(--glass-rim),0 3px 0 var(--paper-shade),0 2px 0 5px var(--spine),0 3px 0 6px var(--foil),0 8px 20px #06173933; }
      .novel-album::before { background:linear-gradient(90deg,var(--paper-shade),transparent 2%,transparent 98%,var(--paper-shade)); }
      .novel-album::after { width:14px; height:31px; top:-3px; left:94%; }
      #novel-grid { grid-template-columns:repeat(3,minmax(0,1fr)); padding:10px; gap:0 4px; }
      .novel-leaf { display:contents; }
      .novel-item { min-height:84px; }
      .novel-album footer { display:flex; gap:4px 14px; padding:4px 12px 13px; flex-wrap:wrap; justify-content:center; }
    }
    @media (max-width:485px) {
      .studio-novel-control { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:5px; }
      #page-novels .studio-novel-control h3 { font-size:0.8125rem; }
      .studio-novel-control p { margin:2px 0 0; }
      .novel-masthead { gap:8px; padding-inline:12px; }
      .novel-item strong { font-size:0.75rem; }
    }
    @media (max-width:380px) {
      .novel-masthead { grid-template-columns:minmax(0,1fr); }
      .studio-novel-control div { display:flex; flex-wrap:wrap; gap:0 8px; }
      .studio-novel-control { min-height:38px; }
      .novel-inscription { --stamp-size:39px; }
    }

    /* 三个网盘直接在云端场景下选择，列表和详情共享同一组账号节点。 */
    #page-pans .pan-page { width:100%; min-width:0; margin:0 auto; }
    #page-pans .studio-pan-accounts { display:grid; gap:clamp(20px,3vh,38px); min-width:0; }
    #page-pans .pan-tabs {
      width:100%; margin-inline:auto; display:grid; grid-template-columns:repeat(3,minmax(0,1fr));
      align-items:end; gap:clamp(14px,2.5vw,35px); overflow:visible; padding:14px 0; border:0; background:none;
    }
    #page-pans .pan-tab {
      position:relative; isolation:isolate; display:flex; align-items:center; justify-content:center; flex-direction:column;
      min-width:0; gap:0; padding:0; overflow:visible; background:transparent; border:0; box-shadow:none; text-align:center;
      --treasure-size:clamp(112px,17vh,200px); border-radius:21px;
    }
    #page-pans .pan-tab .treasure {
      position:relative; z-index:1; margin-bottom:-34px; filter:drop-shadow(0 8px 8px #142d6740); transform:scale(.9);
    }
    #page-pans .pan-tab-copy {
      position:relative; min-width:0; width:100%; gap:4px; text-align:center; padding:35px 10px 15px;
      background:var(--glass); border:2px solid var(--glass-edge); color:var(--ink);
      border-radius:21px 21px 27px 27px; box-shadow:var(--glass-shadow); --muted:var(--glass-muted); -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
    }
    #page-pans .pan-tab-copy > span { font-size:clamp(1.0625rem,1.5vw,1.4375rem); letter-spacing:.025em; font-weight:760; }
    #page-pans .pan-tab-copy small { font-size:0.8125rem; line-height:1.55; color:var(--muted); white-space:normal; }
    #page-pans .pan-tab.active .pan-tab-copy {
      background:linear-gradient(110deg,#103981ec,#1857bdc7); color:white; border-color:#ffe9a7;
      box-shadow:inset 0 0 0 3px #ffffff2b,0 8px 30px #0826594d;
    }
    #page-pans .pan-tab.active .pan-tab-copy small { color:#f6fbff; }
    #page-pans .pan-tab.active .treasure { transform:translateY(-5px); filter:drop-shadow(0 0 14px #fff2a9); }
    #page-pans .pan-tab.active::after {
      content:""; position:absolute; left:50%; bottom:-10px; width:16px; height:16px; transform:translateX(-50%) rotate(45deg);
      background:#ffe299; border:3px solid var(--panel); box-shadow:0 4px 9px #17285236;
    }
    #page-pans .pan-tab:is(:hover,:focus-visible) .pan-tab-copy { border-color:#ffe299; }
    #page-pans .pan-tab:focus-visible { outline:3px solid var(--primary); outline-offset:4px; }
    @media (prefers-reduced-motion:no-preference) {
      #page-pans .pan-tab .treasure { transition:transform .24s ease; }
      #page-pans .pan-tab:hover .treasure { transform:translateY(-6px) rotate(-4deg); }
    }
    #page-pans .pan-grid {
      min-width:0; display:grid; grid-template-columns:minmax(0,1fr); padding:clamp(18px,2.1vw,32px);
      background:var(--glass); --muted:var(--glass-muted); border:1px solid var(--glass-edge); box-shadow:var(--glass-shadow); border-radius:26px;
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter); container:vault / inline-size;
    }
    #page-pans .pan-account-toolbar {
      align-items:center; justify-content:space-between; border:0; padding:0 0 18px; gap:12px;
    }
    #page-pans .pan-account-toolbar h2 { font-size:1.3125rem; }
    .pan-destination { display:grid; gap:5px; min-width:0; flex:1 1 240px; }
    .pan-destination small { display:flex; align-items:center; gap:.4rem; color:var(--muted); font-size:.8125rem; min-width:0; white-space:nowrap; }
    .pan-destination small span { overflow:hidden; text-overflow:ellipsis; }
    .pan-destination small svg { flex:none; }
    #page-pans .pan-account-toolbar-actions { flex-wrap:wrap; gap:12px 23px; }
    #page-pans .pan-platform-switch { font-size:0.8125rem; gap:12px; }
    #page-pans .pan-add-account, #page-pans :is(.pan-directory,.pan-object-form) .outline-button {
      display:inline-flex; align-items:center; justify-content:center; gap:7px; min-height:max(44px,2.6rem); padding-inline:.95rem; font-size:.88rem;
      border-color:transparent; background:var(--accent-fill); color:white; border-radius:12px; box-shadow:var(--button-shadow);
    }
    #page-pans .pan-add-account::before { content:"＋"; font-size:1.0625rem; line-height:1; }
    #page-pans .pan-add-account:hover:not(:disabled), #page-pans :is(.pan-directory,.pan-object-form) .outline-button:hover:not(:disabled) {
      background:var(--accent-hover);
    }
    #page-pans [data-pan-card="夸克"] { --cloud:#a18aff; }
    #page-pans [data-pan-card="UC"] { --cloud:#ffb451; }
    #page-pans [data-pan-card="百度"] { --cloud:#57beff; }
    #page-pans .pan-workspace {
      --cloud-tint:color-mix(in srgb,var(--cloud) 17%,transparent);
      --cloud-card:linear-gradient(125deg,var(--cloud-tint),transparent 68%),var(--glass-inset);
    }
    #page-pans .pan-object-grid {
      grid-template-columns:repeat(auto-fit,minmax(min(100%,16.6rem),1fr)); gap:.85rem; padding:0; margin:0;
    }
    #page-pans .pan-account-object {
      position:relative; max-width:none; padding:1rem 1rem .65rem; border-radius:1rem; border:1px solid var(--glass-edge);
      background:var(--cloud-card); box-shadow:var(--glass-rim);
    }
    #page-pans .pan-account-object:has(.pan-account-default-tag) { border-color:color-mix(in srgb,var(--cloud) 68%,var(--line)); }
    #page-pans .pan-account-object:hover { border-color:var(--primary); }
    #page-pans .pan-account-object-main {
      display:grid; grid-template-columns:auto minmax(0,1fr) auto; gap:.9rem .7rem; align-items:center;
      width:100%; margin:0; padding:0 0 .95rem;
    }
    #page-pans .pan-object-copy { gap:.14rem; grid-template-columns:minmax(0,1fr); }
    #page-pans .pan-object-copy strong { font-size:1.06rem; line-height:1.55; font-weight:750; }
    #page-pans .pan-object-copy small { font-size:.8rem; line-height:1.55; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
    #page-pans .pan-object-arrow {
      display:grid; place-items:center; width:1.7rem; height:1.7rem; color:var(--primary);
      background:color-mix(in srgb,var(--primary) 10%,transparent); border-radius:50%;
    }
    #page-pans .pan-account-object-main:is(:hover,:focus-visible) .pan-object-arrow { color:white; background:var(--accent-fill); }
    #page-pans .pan-account-meta {
      display:flex; flex-wrap:wrap; grid-column:1/-1; align-items:center; justify-content:space-between; gap:.44rem .25rem;
      font-size:.8rem; font-weight:500; color:var(--muted); line-height:1.5; font-variant-numeric:tabular-nums;
    }
    #page-pans .pan-volume { margin-left:auto; }
    #page-pans .pan-account-meta b { color:var(--ink); font-size:.87rem; }
    #page-pans .pan-account-meta:not(:has(progress)) { padding-bottom:.84rem; }
    #page-pans .pan-account-meta .pan-usage { height:.4rem; }
    .pan-usage {
      display:block; flex:none; appearance:none; width:100%; height:.5rem; border-radius:99px; overflow:hidden;
      border:none; margin:0; background:var(--edge); color:var(--primary);
    }
    .pan-usage::-webkit-progress-bar { background:var(--edge); }
    .pan-usage::-webkit-progress-value { border-radius:99px; background:linear-gradient(95deg,#36c9b0,#367bfe); }
    .pan-usage::-moz-progress-bar { border-radius:99px; background:linear-gradient(95deg,#36c9b0,#367bfe); }
    #page-pans .pan-account-avatar {
      width:3rem; height:3rem; background:color-mix(in srgb,var(--cloud) 15%,var(--panel)); border:2px solid var(--glass-edge);
      border-radius:50%; color:var(--primary); font-size:1.47rem; box-shadow:0 2px 10px #1d376d18;
    }
    #page-pans .pan-account-object.is-disabled { background:var(--glass-inset); }
    #page-pans .pan-account-card-actions {
      grid-template-columns:minmax(0,1fr) auto auto; column-gap:.6rem;
      padding:.65rem 0 0; border-top:1px solid var(--edge);
    }
    #page-pans .pan-account-card-actions > :is(.pan-account-default,.pan-account-default-tag) {
      grid-column:1; justify-self:start; min-height:44px; box-sizing:border-box; white-space:nowrap; padding-inline:.65rem;
    }
    #page-pans .pan-account-card-actions > .pan-account-default-tag {
      background:color-mix(in srgb,#f5ad21 15%,transparent); color:#925309;
    }
    :root[data-theme="dark"] #page-pans .pan-account-card-actions > .pan-account-default-tag { color:#ffd478; }
    #page-pans .pan-account-card-actions > .tag:is(.off,.ok) {
      grid-column:2; background:transparent; padding:0; color:var(--muted); gap:.38rem; font-weight:500;
    }
    #page-pans .pan-account-card-actions > .tag::before {
      content:""; width:.42rem; height:.42rem; border-radius:50%; background:currentColor;
    }
    #page-pans .pan-account-card-actions > .tag.ok::before { background:#21bf96; }
    #page-pans :is(.pan-account-card-actions,.pan-permissions) :is(.tag,.pan-account-default,.pan-account-default-tag) {
      display:inline-flex; align-items:center; gap:.23rem; font-size:.8rem; width:auto; padding:.35rem .52rem;
      border-radius:.5rem; line-height:1.3; font-weight:650;
    }
    #page-pans .pan-account-default { color:var(--primary); border-color:var(--edge); background:var(--panel); min-height:max(44px,2.12rem); }
    #page-pans .pan-account-default-tag { background:#ffefc8; color:#935210; }
    #page-pans .pan-account-default:hover:not(:disabled) { background:var(--primary-soft); color:var(--primary); }
    #page-pans .switch { background:var(--switch-track); width:2.55rem; flex:0 0 2.55rem; height:1.42rem; }
    #page-pans .switch span { width:1.06rem; height:1.06rem; top:.18rem; left:.18rem; background:white; }
    #page-pans .switch.on { background:var(--accent-fill); }
    #page-pans .switch.on span { transform:translateX(1.13rem); }
    #page-pans .switch.on:hover:not(:disabled) { background:var(--accent-hover); }
    #page-pans .switch::after { content:""; position:absolute; inset:-11px 0; }
    #page-pans .pan-object-empty { margin:0; padding:18px 8px; border-color:var(--edge); border-radius:17px; font-size:.9rem; }
    #page-pans .pan-object-empty::before {
      content:""; display:block; height:6rem; background:url("./bun.webp") center/contain no-repeat; margin:0 auto 8px;
    }
    #page-pans .pan-object-detail { padding:0; }
    #page-pans .pan-object-detail-head { display:flex; flex-wrap:wrap; width:100%; max-width:none; padding:0 0 .86rem; gap:.9rem; border:0; }
    #page-pans .pan-detail-heading { gap:3px; }
    #page-pans .pan-detail-heading small { font-size:.8rem; }
    #page-pans .pan-detail-heading h2 { font-size:1.18rem; }
    #page-pans .pan-back-button {
      min-height:max(44px,2.52rem); padding-inline:.8rem; border-radius:12px; color:var(--primary); background:var(--panel); font-size:.85rem;
    }
    #page-pans .pan-back-button > span { font-size:1.2rem; }
    #page-pans .pan-object-pane {
      width:100%; max-width:none; margin:0; padding:1.15rem; min-width:0; color:var(--ink);
      background:var(--glass-inset); border:1px solid var(--glass-edge); border-radius:1rem; box-shadow:var(--glass-rim);
      display:grid; grid-template-columns:minmax(0,44fr) minmax(0,56fr); gap:1.5rem;
    }
    .pan-permissions,.pan-storage { display:grid; align-content:center; min-width:0; gap:1rem; }
    .pan-permissions { background:var(--cloud-card); border:1px solid var(--line); border-radius:.87rem; padding:1rem; }
    #page-pans .pan-object-account-detail { display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:.92rem; padding:0; border:0; }
    #page-pans .pan-object-account-copy h3 { font-size:1.18rem; margin:0 0 .3rem; overflow-wrap:anywhere; }
    #page-pans .pan-account-stats { grid-column:1/-1; gap:.94rem; grid-template-columns:minmax(0,1fr) minmax(0,.65fr); max-width:none; padding-top:.8rem; margin:0; }
    #page-pans .pan-account-stats > div { display:grid; grid-template-columns:minmax(0,1fr); align-content:start; gap:.3rem; padding:0; border:0; }
    #page-pans .pan-account-stats small { font-size:.8rem; }
    #page-pans .pan-account-stats strong { font-size:.95rem; margin:0; }
    #page-pans .pan-object-detail-actions { padding:.8rem 0 0; margin:0; gap:.52rem; border:0; border-top:1px solid var(--line); font-size:.81rem; }
    #page-pans .pan-account-delete { color:var(--danger); padding-inline:.65rem; min-height:max(44px,2.12rem); border-radius:.52rem; font-size:.8rem; }
    #page-pans .pan-detail-section { min-width:0; border:0; padding:0; gap:.48rem; margin:0; }
    #page-pans .pan-detail-section-head h3,#page-pans .pan-detail-section label,#page-pans .pan-field-label {
      color:var(--ink); font-size:.97rem; font-weight:650;
    }
    #page-pans .pan-storage input,#page-pans .pan-object-form input {
      min-height:max(46px,2.86rem); min-width:0; font-size:.95rem; border-color:var(--line); background:var(--input); border-radius:.62rem;
    }
    #page-pans .pan-directory { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:.55rem; margin:0; }
    #page-pans .pan-storage small { color:var(--muted); font-size:.8rem; line-height:1.6; }
    #page-pans .pan-object-pane:has(.pan-intro) { grid-template-columns:minmax(0,29fr) minmax(0,71fr); }
    .pan-intro { display:grid; align-content:center; justify-items:center; gap:.34rem; border-radius:1rem; background:var(--cloud-card); font-size:1.25rem; }
    .pan-intro .book-pet { --pet-size:min(10rem,88%); }
    #page-pans .pan-object-form { margin:0; min-width:0; display:grid; gap:1rem; padding:.6rem 0; }
    #page-pans .pan-object-form > section { min-width:0; }
    #page-pans .pan-add-method { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); width:100%; padding:4px; border-radius:15px; background:var(--input); }
    #page-pans .pan-add-method button { min-height:max(44px,2.6rem); border-radius:11px; font-size:.95rem; }
    #page-pans .pan-add-method button[aria-pressed="true"] { background:var(--panel); color:var(--primary); box-shadow:var(--studio-shadow); }
    #page-pans .pan-object-pane .pan-security-note,#page-pans .pan-quark-scan-status { font-size:.82rem; line-height:1.65; }
    #page-pans .pan-quark-scan { justify-items:center; background:var(--raised); border-radius:16px; padding:18px; }
    #page-pans .pan-account-add { margin-top:.5rem; }
    @container vault (min-width:44rem) {
      #page-pans .pan-account-object:only-child {
        display:grid; grid-template-columns:minmax(0,1fr) minmax(15rem,37%); gap:1.7rem; align-items:center; padding:1.3rem;
      }
      #page-pans .pan-account-object:only-child .pan-account-object-main { padding:0; }
      #page-pans .pan-account-object:only-child .pan-account-card-actions { margin:0; padding:0; border:0; }
    }
    @container vault (max-width:44rem) {
      #page-pans .pan-object-pane,#page-pans .pan-object-pane:has(.pan-intro) { grid-template-columns:minmax(0,1fr); gap:.9rem; }
      #page-pans .pan-object-pane,#page-pans .pan-permissions { padding:.88rem; }
      .pan-intro { display:flex; gap:.7rem; padding:.35rem; align-items:center; }
      .pan-intro .book-pet { --pet-size:4.6rem; }
      #page-pans .pan-account-toolbar-actions { flex:1 0 100%; justify-content:space-between; }
      #page-pans .pan-storage input,#page-pans .pan-object-form input { font-size:1rem; }
    }
    @container vault (max-width:490px) {
      #page-pans .pan-directory,#page-pans .pan-account-add { grid-template-columns:minmax(0,1fr); }
      #page-pans .pan-object-grid { gap:11px; }
      #page-pans .pan-account-object { padding:14px; }
      #page-pans .pan-account-toolbar-actions { gap:10px; }
      #page-pans .pan-detail-heading { order:-1; flex-basis:100%; display:flex; align-items:center; gap:.55rem; }
      #page-pans .pan-object-detail-head { justify-content:space-between; gap:.6rem; }
      #page-pans .pan-back-button { padding-inline:.5rem; font-size:.78rem; gap:.15rem; }
      #page-pans .pan-add-account { padding-inline:11px; gap:3px; }
      #page-pans .pan-object-account-detail { gap:8px; }
      #page-pans .pan-account-stats { grid-template-columns:minmax(0,1fr); }
      #page-pans .pan-account-stats > div { grid-template-columns:1fr auto; align-items:center; }
      #page-pans .pan-account-stats .pan-usage { grid-column:1/-1; }
    }
    @media (max-width:760px) {
      #page-pans .pan-tabs { gap:8px; padding-bottom:7px; }
      #page-pans .pan-tab { --treasure-size:clamp(60px,18vw,93px); }
      #page-pans .pan-tab .treasure { margin-bottom:-17px; }
      #page-pans .pan-tab-copy { padding:23px 1px 11px; border-radius:15px; }
      #page-pans .pan-tab-copy > span { font-size:0.875rem; }
      #page-pans .pan-tab-copy small { font-size:.75rem; }
      #page-pans .pan-tab.active::after { width:12px; height:12px; }
      #page-pans .pan-grid { padding:15px; border-radius:20px; }
      #page-pans .pan-account-toolbar h2 { font-size:1.125rem; }
      #page-pans .pan-account-toolbar { gap:10px; padding-bottom:12px; }
    }
    @media (max-width:365px) {
      #page-pans .pan-grid { padding:12px; }
      #page-pans .pan-tab-copy > span { font-size:0.8125rem; }
      #page-pans .pan-tab-copy small { font-size:0.625rem; white-space:normal; padding-inline:6px; text-wrap:balance; }
      #page-pans .pan-account-object { padding:12px; }
      #page-pans .pan-platform-switch { gap:7px; font-size:0.75rem; }
    }
    /* STV 账号卡片与账号详情弹窗。 */
    #bot-panel-stv .stv-page-actions { display: flex; flex-wrap: wrap; gap: 8px; }
    #bot-panel-stv .outline-button,
    .stv-modal .outline-button { min-height: 44px; padding: 9px 14px; font-size: 0.8125rem; }
    #stv-summary { margin:0; color:var(--muted); font-size: 0.8125rem; line-height: 1.6; }
    .stv-accounts { display:grid; grid-template-columns:minmax(0,1fr); gap:16px; }
    .stv-account-card {
      border:1px solid var(--edge); border-radius:1.12rem; min-width:0; overflow:hidden;
      background:linear-gradient(110deg,color-mix(in srgb,var(--book-sky) 74%,transparent),var(--glass-field) 80%);
      display:grid; align-items:center; padding:1.06rem 1.16rem; gap:.8rem;
      grid-template-columns:minmax(0,1fr); box-shadow:0 .25rem .8rem #1329490f;
    }
    .stv-card-open {
      display:flex; align-items:center; gap:.82rem; padding:0; width:100%; text-align:left;
      --pet-size:5.9rem; font:inherit; color:var(--ink); background:transparent; border:0; border-radius:.8rem;
    }
    .stv-card-open:hover :is(.stv-card-name,.stv-card-arrow) { color:var(--primary); }
    .stv-card-copy { display:grid; gap:.27rem; min-width:0; flex:1; }
    .stv-card-name { font-weight:760; font-size:1.21rem; color:var(--ink); overflow-wrap:anywhere; }
    .stv-card-meta { font-size:.86rem; color:var(--muted); overflow-wrap:anywhere; }
    .stv-card-arrow { display:flex; align-items:center; font-size:.85rem; font-weight:680; color:var(--primary); gap:.43rem; }
    .stv-card-arrow b { font-size:1.35rem; }
    .stv-card-state { display:flex; align-items:center; gap:.52rem; margin:0; font-size:.86rem; color:var(--ink); }
    .stv-card-state::before {
      content:""; width:.5rem; height:.5rem; border-radius:50%; background:var(--muted); flex:none;
    }
    .stv-card-state.is-running::before { background:#09ad87; }
    .stv-card-state.is-error { color:var(--danger); }
    .stv-card-state.is-error::before { background:var(--danger); }
    .stv-shortcuts { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.7rem; }
    .stv-shortcuts button {
      --treasure-size:2rem; --shelf-size:2rem; min-height:3.18rem; display:flex; align-items:center; justify-content:center;
      gap:.5rem; border-radius:.77rem; background:var(--panel); color:var(--ink);
      font-size:.91rem; font-weight:700; border:1px solid var(--line); box-shadow:0 .1rem .32rem #142e5210;
    }
    .stv-shortcuts button:hover { color:var(--primary); border-color:var(--primary); }
    @container platform (max-width:25rem) {
      .stv-account-card { padding:.84rem; gap:.84rem; }
      .stv-card-open { --pet-size:4.4rem; gap:.54rem; }
      .stv-card-name { font-size:1.03rem; }
      .stv-card-meta,.stv-card-arrow,.stv-card-state { font-size:.8rem; }
      .stv-shortcuts button { --treasure-size:1.5rem; --shelf-size:1.5rem; font-size:.82rem; gap:.33rem; padding:.25rem; }
    }
    #bot-panel-stv .stv-page-actions:has(#stv-add) { margin-left:auto; }
    .stv-modal-heading { min-width: 0; }
    .stv-modal-heading h3 { overflow-wrap: anywhere; }
    #stv-modal-subtitle { margin: 5px 0 0; color:var(--muted); font-size: 0.75rem; line-height: 1.5; overflow-wrap: anywhere; }
    #stv-modal-subtitle:empty { display: none; }
    .stv-modal .qq-reader-modal-close svg { width:1.2rem; height:1.2rem; }
    .stv-modal .stv-modal-body { padding:1rem 1.24rem 1.25rem; }
    .stv-modal [hidden] { display: none !important; }
    #stv-login-panel { padding-top: 20px; }
    #stv-login-form { display: grid; gap: 16px; }
    .stv-modal .config-field label { color:var(--muted); font-size: 0.75rem; font-weight: 550; }
    .stv-modal .config-field input { min-height: 44px; border-radius: 9px; font-size: 0.875rem; }
    .stv-modal .config-actions { flex-wrap: wrap; gap: 8px; }
    .stv-detail-tabs button { min-width:0; font-weight:600; }
    .stv-detail-tabs button:hover { color: var(--studio-ink); background: var(--studio-soft); }
    .stv-detail-tabs button[aria-selected="true"] { border-bottom-color: var(--studio-accent); color: var(--studio-accent); font-weight: 650; }
    .stv-detail-pane:not([hidden]) { display:grid; gap:1rem; padding-top:1rem; }
    .stv-section-result { color:var(--ink); font-size:.88rem; line-height:1.65; overflow-wrap:anywhere; }
    .stv-section-result:empty { display:none; }
    .stv-section-result .empty {
      display:flex; flex-direction:column; justify-content:center; align-items:center; gap:.55rem;
      min-height:9rem; margin:0; padding:.7rem; font-size:.9rem; color:var(--muted);
      background:var(--raised); border-radius:.9rem; border:none;
    }
    .stv-section-result .empty::before {
      content:""; width:5.8rem; aspect-ratio:1.125;
      background:url("./companions.webp") 33.33% 100%/400% 300% no-repeat;
      mask-image:radial-gradient(ellipse 67% 63%,#000 63%,transparent);
    }
    .stv-profile-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.76rem 1rem; margin:0; }
    .stv-profile-grid > div {
      min-width:0; padding:.63rem .75rem; border-radius:.75rem; background:var(--raised);
    }
    .stv-profile-grid > div:nth-child(-n+2) {
      background:linear-gradient(108deg,var(--sky),var(--raised));
      border:1px solid color-mix(in srgb,#28c18e 26%,var(--line));
    }
    .stv-profile-grid dt { margin:0 0 .16rem; color:var(--muted); font-size:.79rem; }
    .stv-profile-grid dd { margin:0; color:var(--ink); font-size:.96rem; font-weight:650; overflow-wrap:anywhere; }
    .stv-profile-grid > div:nth-child(-n+2) dd { font-size:1.1rem; color:var(--mint-ink); }
    .stv-modal .stv-logout { margin-left:auto; color:var(--danger); }
    #stv-inventory-result:not(:empty) { display:grid; gap:.85rem; }
    .stv-inventory-help { color:var(--muted); font-size:.84rem; margin-right:auto; }
    .stv-item-group {
      display:grid; align-items:start; grid-template-columns:minmax(3rem,4.65rem) minmax(0,1fr);
      padding:.86rem 1rem; border:1px solid var(--line); border-radius:.94rem; gap:.54rem;
    }
    .stv-item-group h4 { display:flex; align-items:center; margin:0; color:var(--ink); font-size:.92rem; font-weight:700; min-height:3.32rem; }
    .stv-item-row { display:flex; flex-wrap:wrap; gap:.5rem; }
    .stv-item-open {
      --slot-size:max(48px,3.32rem); display:grid; place-items:center; width:var(--slot-size); height:var(--slot-size);
      padding:0; border:0; border-radius:.59rem; background:transparent; color:var(--ink);
    }
    .stv-item-picture {
      position:relative; display:grid; place-items:center; width:100%; height:100%; overflow:hidden;
      border:2px solid var(--edge); background:var(--raised); border-radius:.59rem;
    }
    .stv-item-picture img { display:block; width:100%; height:100%; object-fit:contain; }
    .stv-item-picture[data-level="2"] { border-color:#20bc75; }
    .stv-item-picture[data-level="3"] { border-color:#229aea; }
    .stv-item-picture[data-level="4"] { border-color:#ab5be1; }
    .stv-item-open:hover .stv-item-picture { box-shadow:0 .2rem .56rem #17375d3b; }
    .stv-item-count {
      position:absolute; right:0; bottom:0; max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;
      font-size:.78rem; color:#fff; background:#152445d9; padding:.11rem .27rem; border-top-left-radius:.42rem;
      font-variant-numeric:tabular-nums; line-height:1.15; font-weight:670;
    }
    .stv-item-tooltip { position: fixed; z-index: 2; box-sizing: border-box; width: max-content; max-width: min(270px, calc(100vw - 16px)); max-height: calc(100vh - 16px); max-height: calc(100dvh - 16px); overflow: hidden; overflow-wrap: anywhere; padding: 6px 9px; border: 1px solid #222; border-radius: 8px; background: #303030f2; color: #fff; font-size: 0.8125rem; line-height: 1.45; pointer-events: none; }
    .stv-item-tooltip strong { display: block; font-weight: 700; }
    .stv-item-tooltip p { margin: 2px 0 0; }
    .stv-item-dialog { width: min(520px, calc(100vw - 20px)); }
    .stv-item-dialog .qq-reader-modal-head { padding: 6px 12px; background: var(--studio-soft); }
    .stv-item-dialog .qq-reader-modal-close { border-radius: 7px; }
    .stv-item-dialog-body { display: grid; gap: 12px; padding: 14px 16px 16px; }
    #stv-item-result { text-align: center; font-size: 0.9375rem; line-height: 1.6; }
    #stv-item-result strong { display: block; font-size: 1rem; }
    #stv-item-result p { margin: 4px 0 0; }
    #stv-item-result .stv-item-level { margin-top: 0; }
    #stv-item-choice { display: grid; gap: 5px; margin: 0; color: var(--studio-muted); font-size: 0.8125rem; }
    .stv-item-instance { box-sizing: border-box; width: 100%; min-height: 44px; padding: 8px; border: 1px solid var(--studio-border); border-radius: 8px; background: var(--studio-card); color: var(--studio-ink); font: inherit; }
    #stv-item-message:empty { display: none; }
    .stv-item-actions { justify-content: flex-end; }
    #stv-use { min-width: 74px; min-height: 44px; padding: 8px 16px; border: 1px solid transparent; border-radius: 8px; background: #247b20; color: #fff; font-size: 0.875rem; font-weight: 700; }
    #stv-use:not(:disabled):hover { background: #1c6719; }
    #stv-use:disabled { background: var(--studio-soft); color: var(--studio-muted); border-color: var(--studio-border); cursor: default; }
    .stv-item-instance:focus-visible { outline: 2px solid var(--studio-accent); outline-offset: 2px; }
    .stv-reading-status {
      --pet-size:4.88rem; display:grid; grid-template-columns:auto minmax(0,.8fr) minmax(0,1.25fr);
      align-items:center; gap:.74rem; padding:.82rem 1.06rem; border-radius:.94rem;
      background:linear-gradient(125deg,var(--sky),var(--raised));
    }
    .stv-reading-status > div { display:grid; gap:.27rem; min-width:0; }
    .stv-reading-status > div span { color:var(--muted); font-size:.8rem; }
    .stv-reading-status strong { color:var(--ink); font-size:.93rem; font-weight:670; line-height:1.52; overflow-wrap:anywhere; }
    .stv-reading-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.74rem; }
    .stv-switch-row {
      display:flex; align-items:center; justify-content:space-between; gap:.45rem; padding:.4rem .96rem;
      border:1px solid var(--line); border-radius:.8rem; color:var(--ink); font-size:.9rem; font-weight:660;
    }
    @media(max-width:540px) {
      .stv-item-group { grid-template-columns:minmax(0,1fr); padding:.68rem .75rem; }
      .stv-item-group h4 { min-height:0; }
      .stv-reading-status { --pet-size:4.25rem; grid-template-columns:auto minmax(0,1fr); }
      .stv-reading-status > div:last-child { grid-column:1/-1; border-top:1px dashed var(--edge); padding-top:.6rem; }
      .stv-reading-controls { grid-template-columns:minmax(0,1fr); }
    }
    #stv-account-dialog .stv-switch-row .switch { position: relative; box-sizing: border-box; width: 48px; min-width: 48px; height: 44px; min-height: 44px; flex: 0 0 48px; margin: 0; padding: 0; border: 0; background: transparent; }
    #stv-account-dialog .stv-switch-row .switch::before { content: ""; position: absolute; inset: auto; top: 50%; left: 0; width: 48px; height: 24px; transform: translateY(-50%); border-radius: 999px; background: var(--studio-border); pointer-events: none; }
    #stv-account-dialog .stv-switch-row .switch.on::before { background: var(--studio-accent); }
    #stv-account-dialog .stv-switch-row .switch span { position: absolute; top: 50%; left: 3px; width: 18px; height: 18px; margin: 0; transform: translateY(-50%); background: var(--studio-card); pointer-events: none; }
    #stv-account-dialog .stv-switch-row .switch.on span { transform: translate(24px, -50%); }
    .stv-log-section { min-width: 0; }
    .stv-log-section h4 { margin:0 0 .23rem; color:var(--ink); font-size:1rem; font-weight:750; }
    .stv-log-section h4::before { content:"✦"; margin-right:.38rem; color:#d9921d; }
    .stv-log-row:last-child { border-bottom-color:transparent; }
    .stv-reward-logs { list-style: none; margin: 0; padding: 0; }
    .stv-log-row { display:grid; grid-template-columns:11rem minmax(0,1fr); gap:.72rem; padding-block:.68rem; border-bottom:1px solid var(--line); font-size:.84rem; line-height: 1.6; }
    .stv-log-row time { color: var(--studio-muted); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
    .stv-log-copy { color: var(--studio-ink); overflow-wrap: anywhere; }
    .stv-log-row.is-error .stv-log-copy { color: var(--danger); }
    .stv-log-empty { padding: 16px 0; color: var(--studio-muted); font-size: 0.8125rem; line-height: 1.6; }
    #stv-result { margin-top: 16px; font-size: 0.8125rem; overflow-wrap: anywhere; }
    #stv-result:empty { display: none; }
    #bot-panel-stv button:focus-visible,
    .stv-modal :is(button, input, [role="tabpanel"]):focus-visible { outline: 2px solid var(--studio-accent); outline-offset: 3px; }
    #bot-panel-stv .stv-card-open:focus-visible { outline-offset: -3px; }
    @media (max-width: 520px) {
      .stv-accounts { grid-template-columns: minmax(0, 1fr); }
      .stv-modal { width: calc(100vw - 20px); }
      .stv-modal .qq-reader-modal-head { padding: 12px 14px; }
      .stv-modal .stv-modal-body { padding:.8rem 1rem 1rem; }
      .stv-detail-pane:not([hidden]) { gap: 18px; padding-top: 18px; }
      .stv-profile-grid { gap: 12px; }
      .stv-reading-status { gap: 12px; padding: 13px; }
      .stv-log-row { grid-template-columns: minmax(0, 1fr); gap: 3px; }
      .stv-modal .stv-logout { margin-left: 0; }
    }
"""
