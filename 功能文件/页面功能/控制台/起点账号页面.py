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
                  <div id="qidian-account" class="qidian-account"><div class="empty">正在读取起点账号…</div></div>
                  <p id="qidian-account-status" class="config-message" role="status" aria-live="polite"></p>
                  <div id="qidian-cookie-form" class="qidian-cookie-form" hidden>
                    <label class="qq-reader-field-label" for="qidian-cookie">起点完整 Cookie</label>
                    <textarea id="qidian-cookie" class="qq-reader-cookie" rows="4" autocomplete="off" spellcheck="false" placeholder="从起点 App 复制整段 Cookie，例如 qid=…; QDInfo=…; cmfuToken=…"></textarea>
                    <p class="qq-reader-field-hint">会从中自动解析设备标识、账号 UID、登录令牌与 ywguid/ywkey。Cookie 只写入数据库，不回显、不写日志。</p>
                    <label class="qq-reader-field-label" for="qidian-install">起点 App 安装时间（可选，用于显示新人限免剩余天数）</label>
                    <input id="qidian-install" class="qq-reader-input" type="datetime-local" step="1" autocomplete="off">
                    <p class="qq-reader-field-hint">填起点 App 在这台设备上的首次安装时间。留空则不显示限免倒计时，其余功能不受影响。</p>
                    <div class="qq-auth-actions">
                      <button id="qidian-save" class="primary-button" type="button">保存账号</button>
                      <button id="qidian-cancel" class="outline-button" type="button">取消</button>
                    </div>
                  </div>
                </div>
              </section>
            </section>
"""

起点账号样式 = r"""
    #qidian-account-status:empty { display:none; }
    .qidian-account { display:grid; gap:10px; }
    .qidian-cookie-form[hidden] { display:none!important; }
    .qidian-cookie-form { display:grid; gap:10px; margin-top:14px; padding-top:14px; border-top:1px solid var(--line); }
    .qidian-cookie-form .qq-reader-cookie { min-height:96px; }
    .qidian-account .qq-reader-profile { border-bottom:0; }
    .qq-reader-account-open.is-static { cursor:default; }
    .qq-reader-account-open.is-static:hover { background:transparent; }
    .qidian-account-meta { padding-top:8px; border-top:1px dashed var(--line); }
    .qidian-account-meta small { color:var(--muted); font-size:12px; }
    .qidian-account .qq-reader-account-vip small { color:var(--muted); }
    .qidian-account .qq-reader-account-top #qidian-refresh { margin-left:auto; }
    @media (max-width:540px) { .qidian-cookie-form .qq-auth-actions button { width:100%; } }
"""

起点账号脚本 = r"""
      const qidianState = {generation:0, request:0, auth:null, pending:false, editing:false, message:''};
      const qidianActive = () => Boolean(consoleAppid && activeView === 'bot' && !$('bot-panel-qidian')?.hidden);
      const qidianCurrent = (appid, scope, generation) => qidianActive() && appid === consoleAppid && scope === consoleGeneration && generation === qidianState.generation;
      const qidianEditable = () => Boolean(qidianState.auth && qidianState.auth.editable);
      const qidianMessage = (text) => { if ($('qidian-account-status')) $('qidian-account-status').textContent = text; };
      const clearQidianCookie = () => { if ($('qidian-cookie')) $('qidian-cookie').value = ''; };
      const setQidianEditing = (editing) => {
        qidianState.editing = Boolean(editing);
        if (!qidianState.editing) clearQidianCookie();
        if ($('qidian-cookie-form')) $('qidian-cookie-form').hidden = !qidianState.editing;
        renderQidianAccount();
        if (qidianState.editing) $('qidian-cookie')?.focus({preventScroll:true});
      };
      const renderQidianAccount = () => {
        const host = $('qidian-account');
        if (!host) return;
        const auth = qidianState.auth, account = auth?.account, editable = qidianEditable() && !qidianState.pending;
        const 头像 = (account) => {
          const 名称 = String(account?.nickname || account?.uid || '起');
          const 原图 = safeMediaUrl(String(account?.avatar_url || ''));
          const 代理 = 原图 ? botApiUrl(`message/media?src=${encodeURIComponent(原图)}&mode=image`) : '';
          return `<span class="qq-reader-avatar" aria-hidden="true"><span>${esc(名称.trim().slice(0,1) || '起')}</span>${代理 ? `<img src="${esc(代理)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>`;
        };
        const 会员行 = (account) => {
          if (account.is_member) {
            return `<span class="is-vip">${esc(account.member_title || '起点会员')}</span><small>到期 ${esc(account.member_expire_text || '—')}</small>`;
          }
          return `<span>非会员</span><small>${account.member_expire_text ? '到期 ' + esc(account.member_expire_text) : '未开通'}</small>`;
        };
        const 限免行 = (account) => {
          const f = account.limit_free || {};
          if (!f.status && f.status !== 0) return '';
          if (f.active) {
            return `<span class="is-vip">新人限免中</span><small>剩余 ${esc(String(f.days_left ?? 0))} 天${f.end_text ? ' · 到期 ' + esc(f.end_text) : ''}</small>`;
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
        const card = !account
          ? '<div class="empty qq-reader-empty">还没有保存起点账号。粘贴一份完整 Cookie 即可开始使用起点书源。</div>'
          : `<article class="qq-reader-account ${auth.configured ? 'is-current' : ''}"><div class="qq-reader-account-top"><span class="tag ${auth.configured ? 'ok' : 'off'}">${auth.configured ? '当前使用' : '未配置'}</span>${account.nickname ? `<button class="outline-button" type="button" id="qidian-refresh" ${editable ? '' : 'disabled'}>刷新资料</button>` : ''}</div><div class="qq-reader-account-open is-static">${头像(account)}<span><strong>${esc(account.nickname || ('UID ' + account.uid))}</strong><small>${account.nickname ? 'UID ' + esc(account.uid) : '设备 ' + esc(account.device)}</small></span></div>${限免行(account) ? `<div class="qq-reader-account-vip">${限免行(account)}</div>` : ''}<div class="qq-reader-account-vip">${会员行(account)}${余额行(account) ? `<small>${esc(余额行(account))}</small>` : ''}</div><div class="qidian-account-meta"><small>${account.has_token ? '含登录令牌' : '仅设备身份'} · ${account.has_yuewen ? '含悦文授权' : '无悦文授权'}${account.level_name ? ' · ' + esc(account.level_name) : ''}${account.updated_at ? ' · 更新 ' + esc(qqReaderDate(account.updated_at)) : ''}</small></div></article>`;
        host.innerHTML = `<div class="qq-reader-toolbar"><span>${account ? '已保存 1 个起点账号' : '尚未保存起点账号'}</span><div class="qq-auth-actions">${qidianState.editing ? '' : `<button id="qidian-edit" class="outline-button" type="button" ${editable ? '' : 'disabled'}>${account ? '更换 Cookie' : '添加账号'}</button>`}${account ? `<button id="qidian-delete" class="qq-reader-delete" type="button" ${editable ? '' : 'disabled'}>清除账号</button>` : ''}</div></div>${card}`;
        if (auth && auth.editable === false) qidianMessage('数据库未配置，起点账号无法保存。');
        $('qidian-edit')?.addEventListener('click', () => setQidianEditing(true));
        $('qidian-delete')?.addEventListener('click', () => { if (confirm('清除已保存的起点账号？清除后起点书源将不可用。')) void deleteQidianAccount(); });
        $('qidian-refresh')?.addEventListener('click', () => void refreshQidianProfile());
        if ($('qidian-cookie-form')) $('qidian-cookie-form').hidden = !qidianState.editing;
        // 编辑时把已保存的安装时间回填到输入框。
        const 安装框 = $('qidian-install');
        if (安装框 && qidianState.editing && account?.install_time && !安装框.value) {
          const d = new Date(Number(account.install_time));
          const pad = (n) => String(n).padStart(2, '0');
          安装框.value = `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
        }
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
        // 安装时间可选：datetime-local 的值按本地时区解析成毫秒时间戳。
        const 安装输入 = $('qidian-install')?.value || '';
        let 安装时间 = 0;
        if (安装输入) {
          const 毫秒 = new Date(安装输入).getTime();
          if (Number.isFinite(毫秒) && 毫秒 > 0) 安装时间 = 毫秒;
        }
        const appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        qidianState.pending = true; qidianMessage('正在保存…');
        try {
          const data = await api('qidian-auth', {method:'POST', body:JSON.stringify({cookie, install_time:安装时间}), botAppid:appid});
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
        clearQidianCookie(); qidianMessage('');
        if ($('qidian-account')) $('qidian-account').innerHTML = '<div class="empty">正在读取起点账号…</div>';
        if ($('qidian-cookie-form')) $('qidian-cookie-form').hidden = true;
      };
      const syncQidianTab = () => { if (qidianActive()) void loadQidianAccount(); else leaveQidian(); };
      $('qidian-save')?.addEventListener('click', () => void saveQidianAccount());
      $('qidian-cancel')?.addEventListener('click', () => { setQidianEditing(false); qidianMessage(''); });
      $('qidian-cookie')?.addEventListener('keydown', (event) => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); void saveQidianAccount(); } });
      botTabs?.addEventListener('click', () => queueMicrotask(syncQidianTab));
      botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) queueMicrotask(syncQidianTab); });
      document.addEventListener('visibilitychange', () => { if (document.hidden) clearQidianCookie(); });
      window.addEventListener('pagehide', () => clearQidianCookie());
"""
