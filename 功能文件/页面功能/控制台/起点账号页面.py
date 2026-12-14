"""起点账号的控制台分区；Cookie 只经受保护接口写入数据库，不回显。"""

起点账号页签 = r"""
              <button id="bot-tab-qidian" type="button" role="tab" aria-selected="false" aria-controls="bot-panel-qidian" tabindex="-1">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 3.5 14.6 9l6 .9-4.3 4.2 1 6-5.3-2.8-5.3 2.8 1-6L3.4 9.9 9.4 9z"/></svg>
                起点
              </button>
"""

起点账号分区 = r"""
            <section id="bot-panel-qidian" class="studio-bot-panel" role="tabpanel" aria-labelledby="bot-tab-qidian" tabindex="0" hidden>
              <section class="studio-account-section" aria-labelledby="qidian-section-title">
                <header class="studio-service-head">
                  <div><h3 id="qidian-section-title">起点账号</h3><p>粘贴一次完整 Cookie 即可，保存后立即生效，无需重载插件。</p></div>
                </header>
                <div class="studio-panel-body">
                  <div id="qidian-account" class="qq-reader-accounts qidian-account"><div class="empty">正在读取起点账号…</div></div>
                  <p id="qidian-account-status" class="config-message" role="status" aria-live="polite"></p>
                  <div id="qidian-cookie-form" class="qidian-cookie-form" hidden>
                    <div class="qq-auth-tabs" role="group" aria-label="起点登录方式"><button id="qidian-method-scan" class="qq-auth-tab active" type="button" aria-pressed="true">扫码登录</button><button id="qidian-method-cookie" class="qq-auth-tab" type="button" aria-pressed="false">粘贴 Cookie</button></div>
                    <div id="qidian-scan-panel" class="qq-reader-scan-panel">
                      <button class="outline-button" id="qidian-scan-start" type="button">获取二维码</button>
                      <img class="qq-reader-qr-image" id="qidian-qr-image" alt="起点登录二维码" hidden>
                      <p id="qidian-qr-message" class="qq-reader-field-hint" aria-live="polite">打开起点 App，用「扫一扫」扫描二维码并在手机上确认登录。</p>
                      <button class="text-button" id="qidian-scan-cancel" type="button" hidden>取消扫码</button>
                    </div>
                    <div id="qidian-cookie-panel" hidden>
                    <label class="qq-reader-field-label" for="qidian-cookie">起点完整 Cookie</label>
                    <textarea id="qidian-cookie" class="qq-reader-cookie" rows="4" autocomplete="off" spellcheck="false" placeholder="从起点 App 复制整段 Cookie，例如 qid=…; QDInfo=…; cmfuToken=…"></textarea>
                    <p class="qq-reader-field-hint">会从中自动解析设备标识、账号 UID、登录令牌与 ywguid/ywkey。Cookie 只写入数据库，不回显、不写日志。</p>
                    <div class="qq-auth-actions">
                      <button id="qidian-save" class="primary-button" type="button">保存账号</button>
                    </div>
                    </div>
                    <div class="qq-auth-actions">
                      <button id="qidian-cancel" class="outline-button" type="button">取消</button>
                    </div>
                  </div>
                </div>
              </section>
              <dialog id="qidian-account-dialog" class="qq-reader-modal qidian-modal" aria-labelledby="qidian-detail-title" aria-modal="true" tabindex="-1">
                <header class="qq-reader-modal-head"><h3 id="qidian-detail-title">起点账号详情</h3><button id="qidian-detail-close" class="qq-reader-modal-close" type="button" aria-label="关闭起点账号详情">×</button></header>
                <div class="qq-reader-modal-body"><section id="qidian-detail" class="qq-reader-detail"></section></div>
              </dialog>
            </section>
"""

起点账号样式 = r"""
    #qidian-account-status:empty { display:none; }
    /* 卡片尺寸与 QQ阅读 对齐：复用 .qq-reader-accounts 的栅格（宽 226~280px）。
       #page-bot .qq-reader-accounts 的 ID 级规则会覆盖这里的默认值。 */
    .qidian-account { display:grid; gap:14px; grid-template-columns:repeat(auto-fill,minmax(min(100%,226px),280px)); }
    /* 工具栏是脚本注入到容器里的，必须横跨整行，否则会占掉一个卡片格子。 */
    .qidian-account > .qq-reader-toolbar { grid-column:1 / -1; }
    .qidian-cookie-form[hidden] { display:none!important; }
    .qidian-cookie-form { display:grid; gap:10px; margin-top:14px; padding-top:14px; border-top:1px solid var(--line); }
    .qidian-cookie-form .qq-reader-cookie { min-height:96px; }
    .qidian-account .qq-reader-profile { border-bottom:0; }
    .qidian-account-meta { padding-top:8px; border-top:1px dashed var(--line); }
    .qidian-account-meta small { color:var(--muted); font-size:12px; }
    .qidian-account .qq-reader-account-vip small { color:var(--muted); }
    .qidian-account .qq-reader-account-top #qidian-refresh { margin-left:auto; }
    #qidian-detail-status:empty { display:none; }
    .qidian-modal { z-index:60; }
    #qidian-scan-panel[hidden],#qidian-cookie-panel[hidden] { display:none!important; }
    @media (max-width:540px) { .qidian-cookie-form .qq-auth-actions button { width:100%; } }
"""

起点账号脚本 = r"""
      const qidianState = {generation:0, request:0, auth:null, pending:false, editing:false, message:'', detailFocus:null,
        method:'scan', scanId:'', image:'', scanStatus:'', scanMessage:'', scanTimer:null, scanGeneration:0, scanStarting:false, scanCancel:null};
      const qidianActive = () => Boolean(consoleAppid && activeView === 'bot' && !$('bot-panel-qidian')?.hidden);
      const qidianCurrent = (appid, scope, generation) => qidianActive() && appid === consoleAppid && scope === consoleGeneration && generation === qidianState.generation;
      const qidianEditable = () => Boolean(qidianState.auth && qidianState.auth.editable);
      const qidianMessage = (text) => { if ($('qidian-account-status')) $('qidian-account-status').textContent = text; };
      const clearQidianCookie = () => { if ($('qidian-cookie')) $('qidian-cookie').value = ''; };
      const setQidianEditing = (editing) => {
        qidianState.editing = Boolean(editing);
        if (!qidianState.editing) { clearQidianCookie(); void stopQidianScan(); }
        if ($('qidian-cookie-form')) $('qidian-cookie-form').hidden = !qidianState.editing;
        renderQidianAccount();
        if (qidianState.editing) { setQidianMethod(qidianState.method); (qidianState.method === 'cookie' ? $('qidian-cookie') : $('qidian-scan-start'))?.focus({preventScroll:true}); }
      };
      const qidianAvatarHtml = (account) => {
        const 名称 = String(account?.nickname || account?.uid || '起');
        const 原图 = safeMediaUrl(String(account?.avatar_url || ''));
        const 代理 = 原图 ? botApiUrl(`message/media?src=${encodeURIComponent(原图)}&mode=image`) : '';
        return `<span class="qq-reader-avatar" aria-hidden="true"><span>${esc(名称.trim().slice(0,1) || '起')}</span>${代理 ? `<img src="${esc(代理)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>`;
      };
      const updateQidianScan = () => {
        const image = $('qidian-qr-image');
        if (image) { if (qidianState.image) { image.src = qidianState.image; image.hidden = false; } else { image.removeAttribute('src'); image.hidden = true; } }
        if ($('qidian-qr-message')) $('qidian-qr-message').textContent = qidianState.scanMessage || '打开起点 App，用「扫一扫」扫描二维码并在手机上确认登录。';
        if ($('qidian-scan-cancel')) $('qidian-scan-cancel').hidden = !qidianState.scanId && !qidianState.scanStarting;
        if ($('qidian-scan-start')) {
          $('qidian-scan-start').disabled = !qidianEditable() || qidianState.scanStarting || Boolean(qidianState.scanCancel);
          $('qidian-scan-start').textContent = qidianState.scanStarting ? '正在获取二维码' : qidianState.scanId ? '更换二维码' : '获取二维码';
        }
      };
      const setQidianMethod = (method) => {
        qidianState.method = method === 'cookie' ? 'cookie' : 'scan';
        for (const name of ['scan', 'cookie']) {
          const tab = $(`qidian-method-${name}`);
          if (tab) { const on = qidianState.method === name; tab.classList.toggle('active', on); tab.setAttribute('aria-pressed', String(on)); }
          const panel = $(`qidian-${name}-panel`);
          if (panel) panel.hidden = qidianState.method !== name;
        }
        if (qidianState.method !== 'scan') void stopQidianScan();
        updateQidianScan();
      };
      const stopQidianScan = async (clearMessage = true) => {
        const appid = consoleAppid;
        const scanId = qidianState.scanId;
        const starting = qidianState.scanStarting;
        const previousCancel = qidianState.scanCancel;
        qidianState.scanGeneration += 1;
        qidianState.scanStarting = false;
        qidianState.scanId = '';
        qidianState.image = '';
        qidianState.scanStatus = '';
        clearTimeout(qidianState.scanTimer); qidianState.scanTimer = null;
        if (clearMessage) qidianState.scanMessage = '';
        updateQidianScan();
        if (!scanId && !starting) { if (previousCancel) await previousCancel; return; }
        const cancellation = (async () => {
          if (previousCancel) await previousCancel;
          try { await api('qidian-auth/scan', {method:'DELETE', body:JSON.stringify({scan_id:scanId}), botAppid:appid, scopeCleanup:true}); } catch (_) {}
        })();
        qidianState.scanCancel = cancellation;
        updateQidianScan();
        try { await cancellation; } finally { if (qidianState.scanCancel === cancellation) { qidianState.scanCancel = null; updateQidianScan(); } }
      };
      const startQidianScan = async () => {
        if (!qidianEditable()) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        const active = () => appid === consoleAppid && scope === consoleGeneration && generation === qidianState.generation
          && qidianState.editing && qidianState.method === 'scan' && activeView === 'bot';
        await stopQidianScan();
        if (!active()) return;
        const scanGeneration = ++qidianState.scanGeneration;
        qidianState.scanStarting = true;
        qidianState.scanMessage = '正在生成二维码…';
        updateQidianScan();
        try {
          const result = await api('qidian-auth/scan', {method:'POST', botAppid:appid});
          if (scanGeneration !== qidianState.scanGeneration || !active()) {
            if (result.scan_id) { try { await api('qidian-auth/scan', {method:'DELETE', body:JSON.stringify({scan_id:String(result.scan_id)}), botAppid:appid, scopeCleanup:true}); } catch (_) {} }
            return;
          }
          if (!result.scan_id || !/^data:image\/png;base64,[A-Za-z0-9+/=\r\n]+$/.test(String(result.qr_image || ''))) throw new Error('二维码获取失败，请重试');
          qidianState.scanStarting = false;
          qidianState.scanId = String(result.scan_id);
          qidianState.image = result.qr_image;
          qidianState.scanStatus = result.status || 'waiting';
          qidianState.scanMessage = result.message || '';
          updateQidianScan();
          const scanId = qidianState.scanId;
          const expires = Date.now() + Math.max(10, Math.min(600, Number(result.expires_in) || 300)) * 1000;
          const current = () => scanId === qidianState.scanId && scanGeneration === qidianState.scanGeneration && active();
          let failures = 0, polling = false;
          const schedule = (delay) => {
            if (!current() || polling || qidianState.scanTimer !== null || document.visibilityState === 'hidden') return;
            qidianState.scanTimer = setTimeout(() => { qidianState.scanTimer = null; void poll(); }, delay);
          };
          const poll = async () => {
            if (!current() || polling || document.visibilityState === 'hidden') return;
            polling = true;
            let nextDelay = 2000;
            try {
              const state = await api(`qidian-auth/scan?scan_id=${encodeURIComponent(scanId)}`);
              if (!current()) return;
              failures = 0;
              qidianState.scanStatus = state.status;
              qidianState.scanMessage = state.message || '正在等待扫码。';
              updateQidianScan();
              if (['scanned', 'saving'].includes(state.status)) return;
              if (state.status === 'waiting' && Date.now() < expires) return;
              if (state.status === 'waiting') qidianState.scanMessage = '二维码已过期，请重新获取。';
              const cleanup = stopQidianScan(false);
              if (state.status === 'success') {
                const resultGeneration = qidianState.scanGeneration;
                await cleanup;
                if (scope !== consoleGeneration || appid !== consoleAppid || activeView !== 'bot') return;
                setQidianEditing(false);
                await loadQidianAccount();
                if (scope === consoleGeneration && activeView === 'bot') toast('起点账号已扫码登录');
              } else { await cleanup; }
            } catch (error) {
              if (!current()) return;
              if (error.status === 401) { await stopQidianScan(); showAuthError(error); return; }
              failures += 1;
              qidianState.scanMessage = failures >= 3 ? '状态查询暂时失败，请重新获取二维码。' : '正在重试查询扫码状态…';
              updateQidianScan();
              if (failures >= 3) { await stopQidianScan(false); return; }
              nextDelay = 3000;
            } finally {
              polling = false;
              schedule(nextDelay);
            }
          };
          schedule(1200);
        } catch (error) {
          if (!active()) return;
          qidianState.scanStarting = false;
          if (error.status === 401) { showAuthError(error); return; }
          qidianState.scanMessage = error.message || '二维码获取失败，请重试。';
          updateQidianScan();
        }
      };
      const renderQidianAccount = () => {
        const host = $('qidian-account');
        if (!host) return;
        const auth = qidianState.auth, account = auth?.account, editable = qidianEditable() && !qidianState.pending;
        if (!account && $('qidian-account-dialog')?.open) closeQidianDetail(false);
        const 会员行 = (account) => {
          if (account.is_member) {
            return `<span class="is-vip">${esc(account.member_title || '起点会员')}</span><small>到期 ${esc(account.member_expire_text || '—')}</small>`;
          }
          // 与 QQ阅读 卡片一致：非会员显示「非VIP / 到期 —」。
          return `<span>非VIP</span><small>到期 ${esc(account.member_expire_text || '—')}</small>`;
        };
        const 限免行 = (account) => {
          const f = account.limit_free || {};
          if (!f.status && f.status !== 0) return '';
          if (f.active) {
            // 与 QQ阅读「体验会员 / 到期 日期」同样的两行样式。
            return `<span class="is-vip">${esc(f.title || '新人限免中')}</span><small>到期 ${esc(f.end_date || f.end_text || '—')}${f.days_left !== undefined ? ' · 剩余 ' + esc(String(f.days_left)) + ' 天' : ''}</small>`;
          }
          if (f.status === 2) return `<span>新人限免已过期</span><small>${esc(f.end_text || '')}</small>`;
          if (f.status === 0) return `<span>新人限免未领取</span><small>可在起点 App 内领取</small>`;
          return '';
        };
        const 余额行 = (account) => {
          const 项 = [];
          if (typeof account.free_balance === 'number') 项.push(`免费余额 ${account.free_balance}`);
          if (typeof account.coupon === 'number' && account.coupon) 项.push(`券 ${account.coupon}`);
          if (typeof account.month_ticket === 'number' && account.month_ticket) 项.push(`月票 ${account.month_ticket}`);
          return 项.join(' · ');
        };
        const opened = $('qidian-account-dialog')?.open === true;
        const card = !account
          ? '<div class="empty qq-reader-empty">还没有保存起点账号。粘贴一份完整 Cookie 即可开始使用起点书源。</div>'
          : `<article class="qq-reader-account ${auth.configured ? 'is-current' : ''}"><div class="qq-reader-account-top"><span class="tag ${auth.configured ? 'ok' : 'off'}">${auth.configured ? '当前使用' : '未配置'}</span>${account.nickname ? `<button class="outline-button" type="button" id="qidian-refresh" ${editable ? '' : 'disabled'}>刷新资料</button>` : ''}</div><button class="qq-reader-account-open" type="button" id="qidian-open" aria-haspopup="dialog" aria-controls="qidian-account-dialog" aria-expanded="${opened}" ${qidianState.pending ? 'disabled' : ''}>${qidianAvatarHtml(account)}<span><strong>${esc(account.nickname || ('UID ' + account.uid))}</strong><small>${account.nickname ? esc(account.yw_guid || account.uid) : '设备 ' + esc(account.device)}</small></span><span class="qq-reader-arrow" aria-hidden="true">›</span></button>${限免行(account) ? `<div class="qq-reader-account-vip">${限免行(account)}</div>` : ''}<div class="qq-reader-account-vip">${会员行(account)}</div></article>`;
        host.innerHTML = `<div class="qq-reader-toolbar"><span>${account ? '已保存 1 个起点账号' : '尚未保存起点账号'}</span><div class="qq-auth-actions">${qidianState.editing ? '' : `<button id="qidian-edit" class="outline-button" type="button" ${editable ? '' : 'disabled'}>${account ? '更换 Cookie' : '添加账号'}</button>`}${account ? `<button id="qidian-delete" class="qq-reader-delete" type="button" ${editable ? '' : 'disabled'}>清除账号</button>` : ''}</div></div>${card}`;
        if (auth && auth.editable === false) qidianMessage('数据库未配置，起点账号无法保存。');
        $('qidian-edit')?.addEventListener('click', () => setQidianEditing(true));
        $('qidian-delete')?.addEventListener('click', () => { if (confirm('清除已保存的起点账号？清除后起点书源将不可用。')) void deleteQidianAccount(); });
        $('qidian-refresh')?.addEventListener('click', () => void refreshQidianProfile());
        $('qidian-open')?.addEventListener('click', (event) => openQidianDetail(event.currentTarget));
        if (opened) renderQidianDetail();
        if ($('qidian-cookie-form')) $('qidian-cookie-form').hidden = !qidianState.editing;
      };
      const closeQidianDetail = (restore = true) => {
        const dialog = $('qidian-account-dialog'); if (dialog?.open) dialog.close();
        $('qidian-open')?.setAttribute('aria-expanded', 'false');
        const focus = qidianState.detailFocus; qidianState.detailFocus = null;
        if (restore && qidianActive()) (focus?.isConnected ? focus : $('qidian-open'))?.focus({preventScroll:true});
      };
      const renderQidianDetail = () => {
        const detail = $('qidian-detail'), auth = qidianState.auth || {}, account = auth.account || {};
        if (!detail) return;
        if (!account.uid || !qidianActive()) { closeQidianDetail(false); detail.replaceChildren(); return; }
        const editable = auth.editable === true && !qidianState.pending;
        const f = account.limit_free || {}, vip = f.active ? f : null;
        const 会员类型 = account.is_member ? (account.member_title || '起点会员') : '非VIP';
        const 会员到期 = account.is_member ? (account.member_expire_text || '未返回') : (account.member_expire_text || '—');
        detail.innerHTML = `<div class="qq-reader-detail-head">${qidianAvatarHtml(account)}<div class="qq-reader-detail-copy"><strong>${esc(account.nickname || ('UID ' + account.uid))}</strong><small>账号 ${esc(account.yw_guid || account.uid)}</small></div><button class="outline-button" id="qidian-detail-refresh" type="button" ${editable ? '' : 'disabled'}>${qidianState.pending ? '正在刷新…' : '刷新资料'}</button></div><dl class="qq-reader-profile"><div><dt>登录状态</dt><dd>${account.has_token ? '已验证' : '仅设备身份'}</dd></div><div><dt>会员状态</dt><dd>${account.is_member ? '已开通' : '未开通'}</dd></div><div><dt>会员类型</dt><dd>${esc(会员类型)}</dd></div><div><dt>到期时间</dt><dd>${esc(vip ? (f.end_date || f.end_text || '未返回') : 会员到期)}</dd></div>${vip ? `<div><dt>限免剩余</dt><dd>${esc(String(f.days_left ?? 0))} 天</dd></div>` : ''}<div><dt>悦文授权</dt><dd>${account.has_yuewen ? '已保存' : '未保存'}</dd></div><div><dt>等级</dt><dd>${esc(account.level_name || '未返回')}${account.level ? ' · ' + esc(account.level) : ''}</dd></div><div><dt>资料更新</dt><dd>${esc(account.updated_at ? qqReaderDate(account.updated_at) : '未记录')}</dd></div></dl><p class="qq-reader-field-hint">起点账号凭证仅保存在本机数据库。刷新资料会重新查询官方账号页与新人福利中心，可能略有延迟。</p><div class="qq-auth-actions"><button class="primary-button" id="qidian-detail-refresh-bottom" type="button" ${editable ? '' : 'disabled'}>刷新资料</button><button class="qq-reader-delete" id="qidian-detail-delete" type="button" ${editable ? '' : 'disabled'}>清除账号</button></div>`;
        $('qidian-detail-refresh')?.addEventListener('click', () => void refreshQidianProfile());
        $('qidian-detail-refresh-bottom')?.addEventListener('click', () => void refreshQidianProfile());
        $('qidian-detail-delete')?.addEventListener('click', () => { if (confirm('清除已保存的起点账号？清除后起点书源将不可用。')) void deleteQidianAccount(); });
      };
      const openQidianDetail = (button) => {
        if (!qidianActive() || !qidianState.auth?.account?.uid || qidianState.pending) return;
        qidianState.detailFocus = button; renderQidianDetail();
        const dialog = $('qidian-account-dialog'); if (dialog && !dialog.open) dialog.showModal();
        button?.setAttribute('aria-expanded', 'true');
        $('qidian-detail-close')?.focus({preventScroll:true});
      };
      const refreshQidianProfile = async () => {
        if (!qidianEditable() || qidianState.pending) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        qidianState.pending = true; qidianMessage('正在刷新资料…');
        try {
          const data = await api('qidian-auth/refresh', {method:'POST', botAppid:appid});
          if (!qidianCurrent(appid, scope, generation)) return;
          qidianState.auth = data; qidianMessage('资料已刷新'); renderQidianAccount(); toast('资料已刷新');
        } catch (error) {
          if (!qidianCurrent(appid, scope, generation) || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error); else qidianMessage(error.message || '资料刷新失败。');
        } finally {
          if (qidianCurrent(appid, scope, generation)) { qidianState.pending = false; renderQidianAccount(); }
        }
      };
      const loadQidianAccount = async () => {
        if (!qidianActive() || qidianState.pending) return;
        const request = ++qidianState.request, appid = consoleAppid, generation = qidianState.generation;
        try {
          const data = await api('qidian-auth', {botAppid:appid});
          if (request !== qidianState.request || !qidianCurrent(appid, consoleGeneration, generation)) return;
          qidianState.auth = data; renderQidianAccount();
        } catch (error) {
          if (request !== qidianState.request || error.name === 'AbortError') return;
          if (error.status === 401) { showAuthError(error); return; }
          const host = $('qidian-account');
          if (host) host.innerHTML = '<div class="empty">起点账号暂时无法读取。<button class="text-button" id="qidian-retry" type="button">重新读取</button></div>';
          $('qidian-retry')?.addEventListener('click', () => void loadQidianAccount());
        }
      };
      const saveQidianAccount = async () => {
        if (!qidianEditable() || qidianState.pending) return;
        const cookie = $('qidian-cookie')?.value.trim() || '';
        if (!cookie) return qidianMessage('请先粘贴起点完整 Cookie。');
        const appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        qidianState.pending = true; qidianMessage('正在保存…');
        try {
          const data = await api('qidian-auth', {method:'POST', body:JSON.stringify({cookie}), botAppid:appid});
          if (!qidianCurrent(appid, scope, generation)) return;
          qidianState.auth = data; qidianState.editing = false; clearQidianCookie();
          qidianMessage('起点账号已保存，现在可以直接搜索和下载。'); renderQidianAccount(); toast('起点账号已保存');
        } catch (error) {
          if (!qidianCurrent(appid, scope, generation) || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error); else qidianMessage(error.message || '起点账号保存失败。');
        } finally {
          if (qidianCurrent(appid, scope, generation)) { qidianState.pending = false; renderQidianAccount(); }
        }
      };
      const deleteQidianAccount = async () => {
        if (!qidianEditable() || qidianState.pending) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        qidianState.pending = true; qidianMessage('正在清除…');
        try {
          const data = await api('qidian-auth', {method:'DELETE', botAppid:appid});
          if (!qidianCurrent(appid, scope, generation)) return;
          qidianState.auth = data; qidianState.editing = false; clearQidianCookie();
          qidianMessage('起点账号已清除。'); renderQidianAccount(); toast('起点账号已清除');
        } catch (error) {
          if (!qidianCurrent(appid, scope, generation) || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error); else qidianMessage(error.message || '起点账号清除失败。');
        } finally {
          if (qidianCurrent(appid, scope, generation)) { qidianState.pending = false; renderQidianAccount(); }
        }
      };
      const leaveQidian = () => {
        qidianState.generation += 1; qidianState.request += 1; qidianState.auth = null; qidianState.pending = false; qidianState.editing = false;
        closeQidianDetail(false); qidianState.detailFocus = null;
        void stopQidianScan();
        clearQidianCookie(); qidianMessage('');
        if ($('qidian-account')) $('qidian-account').innerHTML = '<div class="empty">正在读取起点账号…</div>';
        if ($('qidian-cookie-form')) $('qidian-cookie-form').hidden = true;
      };
      const syncQidianTab = () => { if (qidianActive()) void loadQidianAccount(); else leaveQidian(); };
      $('qidian-save')?.addEventListener('click', () => void saveQidianAccount());
      $('qidian-cancel')?.addEventListener('click', () => { setQidianEditing(false); qidianMessage(''); });
      $('qidian-method-scan')?.addEventListener('click', () => { setQidianMethod('scan'); qidianMessage(''); });
      $('qidian-method-cookie')?.addEventListener('click', () => { setQidianMethod('cookie'); qidianMessage(''); });
      $('qidian-scan-start')?.addEventListener('click', () => void startQidianScan());
      $('qidian-scan-cancel')?.addEventListener('click', () => { void stopQidianScan(); qidianMessage('扫码已取消。'); });
      $('qidian-detail-close')?.addEventListener('click', () => closeQidianDetail());
      $('qidian-account-dialog')?.addEventListener('cancel', (event) => { event.preventDefault(); closeQidianDetail(); });
      $('qidian-cookie')?.addEventListener('keydown', (event) => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); void saveQidianAccount(); } });
      botTabs?.addEventListener('click', () => queueMicrotask(syncQidianTab));
      botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) queueMicrotask(syncQidianTab); });
      document.addEventListener('visibilitychange', () => { if (document.hidden) clearQidianCookie(); });
      window.addEventListener('pagehide', () => { clearQidianCookie(); void stopQidianScan(false); });
"""
