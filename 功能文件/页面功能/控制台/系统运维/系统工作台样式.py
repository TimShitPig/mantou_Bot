"""运行状态、帮助指令和系统设置的样式。"""

系统样式 = """
    .studio-system { min-width:0; margin-inline:auto; color:var(--ink); }
    .studio-system h2 { margin:0; font-size:1.1875rem; line-height:1.4; }
    #page-runtime {
      --lens:clamp(156px,min(20.5vw,32dvh),20.5rem);
      --star:#ffdc91;
      width:100%; color:white; text-align:center;
      font-variant-numeric:tabular-nums;
    }
    .sky-title {
      display:grid; justify-items:center; gap:3px; text-shadow:0 2px 5px #030c39,0 1px 10px #030c39;
    }
    .sky-title h2 { font-size:clamp(1.5rem,2.15vw,2.125rem); display:flex; gap:22px; align-items:center; letter-spacing:.12em; }
    .sky-title h2::before,.sky-title h2::after {
      content:""; height:12px; width:clamp(32px,7vw,105px); background:linear-gradient(90deg,#ffe7a566,var(--star));
      clip-path:polygon(0 50%,87% 42%,94% 1%,100% 50%,94% 99%,87% 58%);
    }
    .sky-title h2::after { transform:rotate(180deg); }
    .sky-title span { font-size:0.8125rem; padding:3px 12px; border-radius:14px; background:var(--glass-navy); }
    .sky-title span, .sky-capacity {
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      box-shadow:inset 0 0 0 1px #e9f5ff36;
    }
    .sky-meters {
      position:relative; display:grid; grid-template-columns:repeat(3,minmax(0,1fr));
      margin:clamp(22px,4.5dvh,62px) auto clamp(18px,3.6dvh,50px);
    }
    .sky-meters::before {
      content:""; position:absolute; inset:calc(var(--lens)*.5) 15% auto; height:1px;
      box-shadow:0 0 5px white; background:linear-gradient(90deg,#fff6,var(--star),#fff6);
    }
    .studio-resource { --glow:#78dfff; --band:#2c80ce; position:relative; min-width:0; }
    .studio-resource:nth-child(2) { --glow:#ffe5a2; --band:#e89530; }
    .studio-resource:nth-child(3) { --glow:#92f8d6; --band:#16978b; }
    .sky-dial {
      position:relative; display:flex; flex-direction:column; align-items:center; justify-content:center;
      height:var(--lens); width:var(--lens); margin-inline:auto; border-radius:50%;
      background:radial-gradient(ellipse at 36% 8%,#94bfff46,transparent 62%),var(--glass-navy);
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      box-shadow:0 0 0 1px #ffeabb,0 0 0 5px #192958aa,0 0 0 6px #ffdf9477,0 12px 28px #000c32a1;
    }
    .sky-dial::before,.sky-dial::after {
      content:""; position:absolute; inset:2%; border-radius:inherit;
      background:repeating-conic-gradient(#fff0c9c2 0 1deg,transparent 1.1deg 6deg);
      mask:radial-gradient(closest-side,transparent 93%,black 94%);
    }
    .sky-dial::after {
      inset:7%; mask:radial-gradient(closest-side,transparent 90%,black 91%);
      background:conic-gradient(var(--band),var(--glow) var(--usage,0%),#ffffff20 var(--usage,0%));
    }
    .sky-dial:has(progress[hidden])::after { background:#afbde229; }
    .sky-dial progress { display:none; }
    .sky-dial svg {
      stroke:var(--glow); stroke-width:1.55; fill:none; stroke-linecap:round; stroke-linejoin:round;
      width:15%; aspect-ratio:1; margin-bottom:3%; filter:drop-shadow(0 0 6px var(--band));
    }
    .sky-dial h3 { font-size:clamp(0.875rem,calc(var(--lens)*.066),1.25rem); font-weight:550; margin:0; color:var(--glow); }
    .sky-dial strong { font-size:calc(var(--lens)*.158); line-height:1.36; }
    .sky-capacity {
      display:inline-block; margin-top:14px; font-weight:550; background:var(--glass-navy);
      color:#fff; border-radius:12px; padding:3px 13px; font-size:clamp(0.8125rem,1vw,1rem); overflow-wrap:anywhere;
    }
    .sky-readout {
      background:var(--glass-navy); border-radius:28px 7px;
      border:1px solid #ffe0a1; outline:1px solid #ffdc9166; outline-offset:-6px; padding:10px clamp(26px,3vw,44px);
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
      box-shadow:inset 0 1px 0 #ffffff54,0 12px 32px #0717384d;
    }
    .sky-readout dl { display:flex; margin:0; padding:clamp(14px,2dvh,24px) 0; }
    .sky-readout dl + dl { border-top:1px solid #fbe6b350; }
    .sky-readout dl > div { flex:1; min-width:0; }
    .sky-readout dl > div + div { border-left:1px solid #fbe6b350; }
    .sky-readout dt { color:#ffdfa0; font-size:0.875rem; }
    .sky-readout dd { margin:4px 0 0; font-size:clamp(1rem,1.32vw,1.3125rem); font-weight:650; overflow-wrap:anywhere; }
    .sky-readout a { display:inline-flex; align-items:center; gap:5px; color:#a8eaff; font-size:0.875rem; padding:9px 5px; margin:-10px 0 -10px 7px; }
    .sky-readout a:is(:hover,:focus-visible) { color:white; text-decoration:underline; text-underline-offset:.25em; }
    @media (max-width:760px) {
      #page-runtime { --lens:min(26vw,154px); }
      .sky-title h2 { font-size:1.375rem; }
      .sky-title span, .sky-capacity {
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      box-shadow:inset 0 0 0 1px #e9f5ff36;
    }
    .sky-meters { margin:28px auto 20px; }
      .sky-capacity { margin-top:9px; padding:3px 5px; font-size:.75rem; }
      .sky-dial { box-shadow:0 0 0 1px #ffeabb,0 0 0 3px #192958aa,0 0 0 4px #ffdf9477,0 8px 16px #000c3280; }
      .sky-dial h3 { font-size:clamp(.75rem,2.9vw,.875rem); }
      .sky-dial strong { font-size:calc(var(--lens)*.175); }
      .sky-readout { padding:14px 24px; }
      .sky-readout dl { display:block; padding:0; }
      .sky-readout dl > div:not([hidden]) {
        min-height:44px; display:flex; align-items:center; text-align:left; gap:12px; padding-block:9px;
      }
      .sky-readout dl > div + div { border-left:none; border-top:1px solid #dce7ff23; }
      .sky-readout dt { font-size:0.8125rem; flex:none; }
      .sky-readout dd { text-align:right; font-size:0.875rem; margin:0 0 0 auto; }
      .sky-readout a { min-height:44px; font-size:0.8125rem; }
    }
    @media (max-width:365px) {
      .sky-capacity { padding-inline:1px; font-size:0.625rem; }
      .sky-dial svg { display:none; }
      .sky-readout { padding:10px 16px; }
    }
    @media (min-width:761px) and (max-height:820px) {
      #page-runtime { --lens:clamp(148px,min(21vw,29dvh),246px); width:100%; }
      .sky-title h2 { font-size:1.4375rem; }
      .sky-title span, .sky-capacity {
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      box-shadow:inset 0 0 0 1px #e9f5ff36;
    }
    .sky-meters { margin:16px auto; }
      .sky-readout { padding-block:6px; }
      .sky-readout dl { padding-block:10px; }
      .sky-readout dd { font-size:1rem; }
    }
    @media (max-width:760px) and (max-height:650px) {
      .sky-title span, .sky-capacity {
      -webkit-backdrop-filter:var(--glass-soft-filter); backdrop-filter:var(--glass-soft-filter);
      box-shadow:inset 0 0 0 1px #e9f5ff36;
    }
    .sky-meters { margin:13px auto 9px; }
      .sky-readout dl > div:not([hidden]) { min-height:34px; padding-block:4px; }
      .sky-readout a { margin-block:-7px; }
      .sky-title h2 { font-size:1.1875rem; }
      .sky-capacity { margin-top:5px; }
    }

    /* 数据库偏好设置。整张清单共用一个磨砂层，三组原生折叠项只改变可见区域。 */
    #page-settings {
      --db-pad:clamp(16px,2rem,72px); --db-gap:clamp(14px,1.16rem,40px);
      --muted:var(--glass-muted); width:min(100%,46rem); padding-block:.75rem;
    }
    .db-preferences {
      min-width:0; padding:var(--db-pad); border:1px solid var(--glass-edge); border-radius:1.55rem;
      background:var(--sheet); box-shadow:var(--glass-shadow);
      -webkit-backdrop-filter:var(--glass-overlay-filter); backdrop-filter:var(--glass-overlay-filter);
    }
    .db-intro {
      display:grid; grid-template-columns:auto minmax(0,1fr) auto; align-items:center;
      column-gap:.85rem; row-gap:.25rem; margin-bottom:1.4rem;
    }
    .db-intro .db { --treasure-size:3.8rem; grid-row:1/3; filter:drop-shadow(0 3px 3px #182b5226); }
    .db-intro h2 { font-size:1.6rem; line-height:1.28; }
    .db-intro p { grid-column:2/-1; margin:0; color:var(--muted); font-size:.82rem; line-height:1.52; }
    .db-health { display:flex; align-items:center; gap:.52rem; color:var(--muted); font-size:.79rem; }
    .db-health strong {
      display:inline-flex; align-items:center; gap:.35rem; padding:.21rem .58rem; border-radius:2rem;
      color:var(--peach-ink); background:var(--peach); font-weight:650; line-height:1.5;
    }
    .db-health strong::before { content:""; width:.4rem; height:.4rem; border-radius:50%; background:currentColor; }
    .db-health .good { color:var(--mint-ink); background:var(--mint); }
    .db-health .error { color:var(--danger); background:var(--danger-bg); }
    #database-config-editor { grid-template-columns:minmax(0,1fr); gap:var(--db-gap); }
    .db-entries {
      min-width:0; border-radius:1rem; border:1px solid var(--glass-edge);
      background:var(--glass-inset); box-shadow:var(--glass-rim);
    }
    .db-entry { position:relative; min-width:0; }
    .db-entry + .db-entry::before {
      content:""; position:absolute; inset:0 1.15rem auto; height:1px;
      background:color-mix(in srgb,var(--edge) 76%,transparent);
    }
    .db-entry:first-child { border-top-left-radius:inherit; border-top-right-radius:inherit; }
    .db-entry:last-child { border-bottom-left-radius:inherit; border-bottom-right-radius:inherit; }
    .db-entry > summary {
      display:grid; grid-template-columns:auto minmax(0,1fr) minmax(0,max-content) auto;
      grid-template-areas:"icon title value arrow" "icon detail value arrow";
      column-gap:.86rem; row-gap:.14rem; align-items:center;
      min-height:5.2rem; padding:.92rem 1.18rem; border-radius:inherit;
      cursor:pointer; list-style:none; user-select:none; -webkit-tap-highlight-color:transparent;
    }
    .db-entry > summary::-webkit-details-marker { display:none; }
    .db-entry > summary::after {
      content:""; grid-area:arrow; width:.44rem; height:.44rem; margin:0 .15rem;
      border:solid var(--muted); border-width:0 2px 2px 0; transform:rotate(45deg) translate(-15%,-15%);
    }
    .db-entry[open] > summary::after { transform:rotate(225deg) translate(-15%,-15%); border-color:var(--primary); }
    .db-entry[open] .db-entry-title { color:var(--primary-dark); }
    .db-entry > summary:focus-visible { outline:2px solid var(--primary); outline-offset:-3px; }
    @media (hover:hover) {
      .db-entry > summary:hover { background:color-mix(in srgb,var(--hover) 60%,transparent); }
    }
    .db-entry svg {
      grid-area:icon; width:2.65rem; height:2.65rem; padding:.58rem; border-radius:.72rem;
      color:var(--primary); background:var(--primary-soft);
      fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round;
    }
    .db-entry[data-db-section="login"] svg { background:var(--iris-bg); color:var(--iris-ink); }
    .db-entry[data-db-section="security"] svg { background:var(--mint); color:var(--mint-ink); }
    .db-entry-title { grid-area:title; align-self:end; font-size:1.02rem; font-weight:700; }
    .db-mark {
      display:inline-block; margin-left:.42rem; font-size:.62rem; font-weight:600; vertical-align:middle;
      color:var(--primary-dark); background:var(--primary-soft); padding:.09rem .34rem; border-radius:.36rem;
    }
    .db-mark[hidden] { display:none; }
    .db-detail { grid-area:detail; align-self:start; color:var(--muted); font-size:.8rem; }
    .db-value { grid-area:value; max-width:min(16rem,28vw); font-weight:550; font-size:.91rem; color:var(--ink); }
    .db-detail,.db-value { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-variant-numeric:tabular-nums; }
    .db-inputs {
      display:grid; grid-template-columns:minmax(0,1fr) minmax(0,.7fr) minmax(0,1.45fr); align-items:start;
      padding:0 1.12rem 1.12rem; gap:.78rem .86rem;
    }
    [data-db-section="server"] .db-inputs { grid-template-columns:minmax(0,1.4fr) minmax(0,.7fr) minmax(0,1fr); row-gap:6px; }
    .db-inputs > small { grid-column:1/3; grid-row:2; line-height:1.55; }
    @media (min-width:961px) {
      [data-db-section="server"] .config-field:last-child { grid-column:3; grid-row:1/3; }
    }
    [data-db-section="login"] .db-inputs { grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr); }
    #database-config-editor .config-field label { font-size:.81rem; color:var(--ink); font-weight:600; }
    #database-config-editor .db-inputs small { color:var(--muted); font-size:.74rem; }
    #database-config-editor .config-field :is(input,select) {
      min-width:0; min-height:max(44px,2.52rem); padding-inline-start:.64rem;
      border:1px solid var(--edge); background:var(--glass-field); border-radius:.55rem; font-size:.9rem;
    }
    #database-config-editor .config-field :is(input,select):focus-visible {
      outline:2px solid var(--primary); outline-offset:1px;
    }
    #database-config-editor .config-actions {
      display:grid; grid-template-columns:minmax(0,1fr) auto auto; gap:.62rem;
    }
    #database-config-editor .config-actions button { min-width:7.2rem; min-height:max(44px,2.54rem); font-size:.88rem; }
    .db-feedback { color:var(--muted); line-height:1.55; overflow-wrap:anywhere; }
    #database-config-editor :is(.db-feedback,.config-message,.database-test-result) { font-size:.79rem; }
    .db-feedback .config-message:empty,.db-feedback .config-message:not(:empty) ~ *,
    .db-feedback .database-test-result:not([hidden]) + span { display:none; }
    #database-config-editor .database-test-result {
      margin:0; padding:0; color:var(--primary-dark); background:none; border:none;
      line-height:inherit; white-space:normal;
    }
    #database-config-editor .database-test-result.ok { color:var(--mint-ink); }
    #database-config-editor .database-test-result.error { color:var(--danger); }
    @media (min-width:761px) and (max-height:860px), (min-aspect-ratio: 5/3) and (min-width:761px) {
      #page-settings { --db-pad:1.4rem; --db-gap:.95rem; padding-block:.12rem; }
      .db-intro { margin-bottom:.95rem; }
      .db-intro .db { --treasure-size:3.28rem; }
      .db-entry > summary { min-height:4.22rem; padding-block:.6rem; }
      .db-inputs { padding-bottom:.86rem; row-gap:.62rem; }
    }
    @media (max-width:960px) {
      .db-inputs,[data-db-section="server"] .db-inputs { grid-template-columns:minmax(0,1.55fr) minmax(0,1fr); }
      .db-inputs .config-field:nth-child(n+3) { grid-column:1/-1; }
      .db-inputs > small + .config-field { margin-top:.33rem; }
    }
    @media (max-width:760px) {
      .main:has(#page-settings:not([hidden])) { --studio-space:clamp(8px,2.5vw,14px); }
      #page-settings { --db-pad:1rem; --db-gap:.76rem; padding-block:0; }
      .db-intro { gap:.32rem .55rem; margin-bottom:.78rem; }
      .db-intro .db { --treasure-size:2.74rem; grid-row:1; }
      .db-intro h2 { font-size:1.25rem; }
      .db-intro p { grid-column:1/-1; font-size:.86rem; }
      .db-entry > summary { padding:.82rem; column-gap:.65rem; min-height:4.6rem; }
      .db-entry + .db-entry::before { inset-inline:.82rem; }
      .db-entry svg { width:2.3rem; height:2.3rem; padding:.48rem; }
      .db-inputs { padding:0 .82rem .78rem; gap:.6rem; }
      #database-config-editor .config-field :is(input,select) { font-size:1rem; }
      #database-config-editor .config-field label { font-size:.9rem; }
      #database-config-editor .db-inputs small { font-size:.79rem; }
      #database-config-editor .config-actions button { font-size:.93rem; }
      #database-config-editor :is(.db-feedback,.config-message,.database-test-result) { font-size:.84rem; }
    }
    @media (max-width:550px) {
      .db-health > span { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
      .db-intro h2 { font-size:1.2rem; }
      .db-preferences { border-radius:1.24rem; }
      .db-entry > summary {
        grid-template-columns:auto minmax(0,1fr) auto auto; min-height:4.58rem;
        grid-template-areas:"icon title value arrow" "icon detail detail arrow";
        padding:.72rem .8rem; column-gap:.52rem;
      }
      .db-value { max-width:25vw; color:var(--muted); font-size:.85rem; }
      .db-entry-title { font-size:.96rem; }
      .db-intro p span { display:inline-block; }
      .db-mark { font-size:0; width:.44rem; height:.44rem; margin-left:.24rem; padding:0; background:var(--primary); }
      .db-detail { font-size:.84rem; }
      [data-db-section="server"] .db-inputs { grid-template-columns:minmax(0,1fr) 5.4rem; }
      [data-db-section="login"] .db-inputs { grid-template-columns:minmax(0,1fr); }
      #database-config-editor .config-actions { grid-template-columns:repeat(2,minmax(0,1fr)); }
      #database-config-editor .config-actions button { min-width:0; padding-inline:.3rem; }
      .db-feedback { grid-column:1/-1; }
    }
    @media (max-width:370px) {
      #page-settings { --db-pad:.82rem; }
      .db-intro h2 { font-size:1.06rem; }
      .db-intro .db { --treasure-size:2.26rem; }
      .db-entry > summary { padding-inline:.58rem; column-gap:.4rem; }
      .db-entry svg { width:2rem; height:2rem; }
      .db-value { max-width:21vw; }
      .db-inputs { padding-inline:.58rem; }
    }

    /* 书桌上的分类指令便笺。四种颜色和页首图案对应常用操作。 */
    #page-help {
      --rule:#dccdb3;
      --note-ink:#382a22;
      --pencil:#534436;
      --note-shadow:var(--glass-shadow),inset 0 0 0 1px var(--glass-edge);
      width:100%; color:var(--note-ink);
    }
    :root[data-theme="dark"] #page-help {
      --rule:#465976; --note-ink:#f2f6ff; --pencil:#d4e2f6;
    }
    .notes-heading,.command-note {
      background:linear-gradient(135deg,color-mix(in srgb,var(--panel) 14%,transparent),transparent),var(--glass-warm);
      -webkit-backdrop-filter:var(--glass-filter); backdrop-filter:var(--glass-filter);
    }
    .notes-heading {
      display:flex; gap:1.25rem; justify-content:center; align-items:center;
      padding:0.9375rem 1.6875rem; border-radius:8px; box-shadow:var(--note-shadow);
      width:fit-content; margin:0 auto 1.6875rem; outline:1px solid var(--rule); outline-offset:-5px;
    }
    .notes-heading::before {
      content:""; display:block; flex:none; width:5.85rem; height:3.9rem;
      margin:-.65rem -.85rem -.65rem -1rem; background:url("./reader.webp") center/contain no-repeat;
    }
    .notes-heading h2 {
      flex:none; font-size:1.4375rem; font-family:ui-serif,"Songti SC","Noto Serif SC","Microsoft Yahei",serif;
    }
    .notes-heading p {
      color:var(--pencil); font-size:0.875rem; margin:0; padding-left:1.125rem;
      border-left:1px solid var(--rule); text-wrap:pretty; line-height:1.6;
    }
    .notes-board { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:1.75rem; }
    .command-note {
      position:relative; padding:0.8125rem 1.5rem 0.9375rem;
      border-radius:10px 10px 20px 10px; box-shadow:var(--note-shadow);
      --label-bg:var(--primary-soft); --label-fg:var(--primary-dark); --tape:#77bcf5;
    }
    .command-note:nth-child(2) { --label-bg:var(--mint); --label-fg:var(--mint-ink); --tape:#6cd8b6; }
    .command-note:nth-child(3) { --label-bg:var(--peach); --label-fg:var(--peach-ink); --tape:#ffab5a; }
    .command-note:nth-child(4) { --label-bg:var(--iris-bg); --label-fg:var(--iris-ink); --tape:#b699ef; }
    .command-note::before {
      content:""; position:absolute; left:50%; top:-9px; width:5.25rem; height:1.25rem;
      opacity:.88; transform:translateX(-50%) rotate(4deg);
      background:repeating-linear-gradient(45deg,#fff3 0 6px,transparent 6px 12px),var(--tape);
      clip-path:polygon(0 0,100% 0,97% 30%,100% 47%,98% 65%,100% 100%,0 100%,3% 73%,0 60%,2% 26%);
    }
    .command-note:nth-child(2n)::before { transform:translateX(-50%) rotate(-4deg); }
    .command-note header { display:flex; align-items:center; gap:0.5625rem; padding-bottom:0.4375rem; min-height:3.25rem; }
    .command-note header .studio-item-art { --dock-icon:2.75rem; filter:drop-shadow(0 3px 2px #27104a1c); }
    .command-note header h2 { font-size:clamp(1.0625rem,1.35vw,1.3125rem); }
    .command-note a {
      margin-left:auto; display:inline-flex; align-items:center; min-height:2.75rem; gap:0.3125rem; font-size:0.8125rem; font-weight:650;
      color:var(--label-fg); padding-inline:0.375rem; border-radius:8px;
    }
    .command-note a:is(:hover,:focus-visible) { background:var(--label-bg); outline-color:var(--label-fg); }
    .commands { margin:0; }
    .commands > div {
      display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:0.1875rem 0.625rem; min-height:2.875rem;
      border-top:1px dashed var(--rule); padding:0.5rem 0;
    }
    .commands dt { display:flex; flex-wrap:wrap; align-items:center; gap:0.375rem; font-size:0.875rem; font-weight:600; }
    .commands dd { color:var(--pencil); font-size:0.8125rem; margin:0; line-height:1.6; }
    .commands code {
      color:var(--label-fg); background:color-mix(in srgb,var(--label-bg) 88%,transparent);
      border-radius:6px; font:inherit; font-weight:650; padding:0.25rem 0.5rem;
    }
    @media (max-width:1080px), (max-height:790px) {
      .notes-board { gap:1.5rem 1.125rem; }
      .notes-heading { padding:0.75rem 1.25rem; margin-bottom:1.375rem; }
      .notes-heading h2 { font-size:1.25rem; }
      .command-note { padding:0.75rem 1rem; }
      .command-note header .studio-item-art { --dock-icon:2.1875rem; }
      .command-note header { min-height:2.75rem; padding-bottom:0.125rem; }
      .commands > div { padding:0.375rem 0; min-height:2.4375rem; }
      .commands :is(dt,dd) { font-size:0.8125rem; }
      .commands code { padding-inline:0.375rem; }
    }
    @media (max-width:855px) {
      #page-help { width:min(100%,38.125rem); }
      .notes-board { grid-template-columns:1fr; }
      .notes-heading { display:block; margin:0 auto 1.6875rem; width:100%; padding:0.9375rem 1.25rem; }
      .notes-heading::before { float:right; width:5.5rem; height:3.75rem; margin:-.35rem -.66rem 0 .2rem; }
      .notes-heading p { border:none; margin:0.25rem 0 0; padding:0; font-size:0.8125rem; }
      .command-note header { gap:0.4375rem; }
      .command-note a { padding-inline:0; }
      .commands > div { padding:0.5625rem 0; }
    }
    @media (max-width:590px) {
      .commands > div { flex-direction:column; align-items:flex-start; gap:0.25rem; }
      .commands dt { font-size:0.875rem; }
      .command-note header h2 { font-size:1rem; }
      .command-note a { font-size:0.75rem; }
    }
    @media (max-width:360px) {
      .command-note { padding-inline:0.75rem; }
      .command-note header { gap:0.3125rem; }
      .command-note header .studio-item-art { --dock-icon:1.875rem; }
      .commands dt { font-size:0.8125rem; gap:0.25rem; }
    }
"""
