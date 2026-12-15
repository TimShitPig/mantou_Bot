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
                  <div><h3 id="qidian-section-title">起点账号</h3><p>支持起点 App 扫码和 Cookie 登录。每个机器人可保存一个账号。</p></div>
                </header>
                <div class="studio-panel-body">
                  <div class="qq-reader-toolbar">
                    <span id="qidian-summary"></span>
                    <div class="qq-auth-actions">
                      <button id="qidian-reload" class="outline-button" type="button">刷新列表</button>
                      <button id="qidian-edit" class="outline-button" type="button" aria-haspopup="dialog" aria-controls="qidian-account-dialog" disabled>添加账号</button>
                    </div>
                  </div>
                  <div id="qidian-account" class="qq-reader-accounts"><div class="empty qq-reader-empty">正在读取起点账号…</div></div>
                  <p id="qidian-account-status" class="config-message" role="status"></p>
                </div>
              </section>
              <dialog id="qidian-account-dialog" class="qq-reader-modal" aria-labelledby="qidian-detail-title">
                <header class="qq-reader-modal-head">
                  <h3 id="qidian-detail-title">起点账号详情</h3>
                  <button id="qidian-detail-close" class="qq-reader-modal-close" type="button" aria-label="关闭">×</button>
                </header>
                <div class="qq-reader-modal-body">
                  <section id="qidian-detail" class="qq-reader-detail" hidden></section>
                  <section id="qidian-cookie-form" class="qq-reader-add-panel" hidden>
                    <p id="qidian-replace-hint" class="qq-reader-field-hint" hidden>登录成功后，将替换当前机器人的起点账号。</p>
                    <div class="qq-auth-tabs" id="qidian-auth-tabs" role="group" aria-label="起点登录方式"><button id="qidian-method-scan" class="qq-auth-tab active" type="button" aria-pressed="true">扫码登录</button><button id="qidian-method-cookie" class="qq-auth-tab" type="button" aria-pressed="false">粘贴 Cookie</button></div>
                    <div id="qidian-scan-panel" class="qq-reader-scan-panel">
                      <button class="outline-button" id="qidian-scan-start" type="button">获取二维码</button>
                      <img class="qq-reader-qr-image" id="qidian-qr-image" alt="起点登录二维码" hidden>
                      <p id="qidian-qr-message" class="qq-reader-field-hint" aria-live="polite">打开起点 App，用「扫一扫」扫描二维码并在手机上确认登录。</p>
                      <button class="text-button" id="qidian-scan-cancel" type="button" hidden>取消扫码</button>
                    </div>
                    <div id="qidian-cookie-panel" hidden>
                      <label class="qq-reader-field-label" for="qidian-cookie">起点完整 Cookie</label>
                      <textarea id="qidian-cookie" class="qq-reader-cookie" rows="4" autocomplete="off" spellcheck="false" maxlength="8192" placeholder="粘贴起点 App 的完整 Cookie"></textarea>
                      <p class="qq-reader-field-hint">Cookie 仅保存到数据库，不回显、不写入日志。</p>
                    </div>
                    <div id="qidian-device-panel">
                      <label class="qq-reader-field-label" for="qidian-device">设备标识（可选）</label>
                      <input id="qidian-device" type="text" autocomplete="off" spellcheck="false" maxlength="64" placeholder="填写该账号登录设备的 36 位 qimei，留空使用默认设备">
                      <p class="qq-reader-field-hint">不同账号可设置各自登录设备的 36 位 qimei（android_id），否则可能没有该账号的下载权益。Cookie 登录留空时优先使用 Cookie 里的设备标识；修改设备留空则恢复默认设备。</p>
                    </div>
                    <div class="qq-auth-actions">
                      <button id="qidian-save" class="primary-button" type="button" hidden>保存账号</button>
                      <button id="qidian-cancel" class="outline-button" type="button">取消</button>
                    </div>
                  </section>
                  <p id="qidian-modal-status" class="config-message" role="status"></p>
                </div>
              </dialog>
            </section>
"""

起点账号样式 = r"""
    #qidian-account-status:empty, #qidian-modal-status:empty { display:none; }
    #qidian-account-dialog [hidden] { display:none!important; }
    #qidian-detail .qq-reader-profile > .qidian-offer { grid-column:1 / -1; }
    #qidian-cookie-panel { display:grid; gap:9px; min-width:0; }
    #qidian-device-panel { display:grid; gap:6px; min-width:0; }
    #qidian-device { width:100%; min-width:0; min-height:38px; padding:8px 10px; border:1px solid var(--line); border-radius:7px; background:var(--panel); color:var(--ink); font-size:12px; outline:none; }
    #qidian-device:focus { border-color:var(--primary); box-shadow:0 0 0 3px var(--primary-soft); }
    #qidian-account-dialog .qq-reader-field-hint { margin:0; }
    body:has(#qidian-account-dialog[open]) { overflow:hidden; }
"""

起点账号脚本 = r"""
      const qidianDialog = $('qidian-account-dialog');
      const qidianState = {generation:0, request:0, auth:null, pending:false, editing:false, focusId:'',
        method:'scan', deviceOnly:false, scanId:'', image:'', scanMessage:'', scanTimer:null, scanGeneration:0, scanStarting:false, scanCancel:null, resumeScan:null};
      const qidianActive = () => Boolean(consoleAppid && activeView === 'bot' && !$('bot-panel-qidian')?.hidden);
      const qidianCurrent = (appid, scope, generation) => qidianActive() && appid === consoleAppid && scope === consoleGeneration && generation === qidianState.generation;
      const qidianEditable = () => qidianState.auth?.editable === true && !qidianState.pending;
      const qidianMessage = (text) => {
        $('qidian-account-status').textContent = qidianDialog.open ? '' : text;
        $('qidian-modal-status').textContent = qidianDialog.open ? text : '';
      };
      const clearQidianCookie = () => { $('qidian-cookie').value = ''; };
      const clearQidianInputs = () => { $('qidian-cookie').value = ''; $('qidian-device').value = ''; };
      const qidianAvatarHtml = (account) => {
        const name = String(account?.nickname || '起');
        const raw = safeMediaUrl(String(account?.avatar_url || ''));
        let source = '';
        if (raw) {
          const url = new URL(raw);
          // QQ 媒体代理不接收起点域名。官方头像仅直连固定尺寸的 HTTPS 图片，失败保留首字。
          if (url.hostname === 'me.qidian.com' && !url.port && !url.username && !url.password
              && !url.search && !url.hash && /\/(?:100x100|200x200)\//.test(url.pathname)) {
            url.protocol = 'https:';
            source = url.href;
          } else if (/(^|\.)(qlogo|qpic)\.cn$/.test(url.hostname)) {
            source = botApiUrl(`message/media?src=${encodeURIComponent(raw)}&mode=image`);
          }
        }
        return `<span class="qq-reader-avatar" aria-hidden="true"><span>${esc(name.trim().slice(0,1) || '起')}</span>${source ? `<img src="${esc(source)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>`;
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
        if (!qidianState.editing || !qidianEditable()) return;
        qidianState.method = method === 'cookie' ? 'cookie' : 'scan';
        $('qidian-save').hidden = qidianState.method !== 'cookie';
        $('qidian-save').textContent = '保存账号';
        qidianMessage('');
        for (const name of ['scan', 'cookie']) {
          const tab = $(`qidian-method-${name}`);
          if (tab) { const on = qidianState.method === name; tab.classList.toggle('active', on); tab.setAttribute('aria-pressed', String(on)); }
          const panel = $(`qidian-${name}-panel`);
          if (panel) panel.hidden = qidianState.method !== name;
        }
        if (qidianState.method !== 'scan') void stopQidianScan();
        else clearQidianCookie();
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
        qidianState.resumeScan = null;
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
        if (!qidianEditable() || qidianState.scanStarting || qidianState.scanCancel) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        const active = () => qidianCurrent(appid, scope, generation) && qidianDialog.open
          && qidianState.editing && qidianState.method === 'scan';
        const cleanup = stopQidianScan();
        const scanGeneration = qidianState.scanGeneration;
        await cleanup;
        if (!active() || scanGeneration !== qidianState.scanGeneration) return;
        const device = $('qidian-device').value.trim();
        if (device && !/^[0-9a-fA-F]{16,64}$/.test(device)) {
          qidianState.scanMessage = '设备标识应为 16～64 位十六进制字符。';
          updateQidianScan(); return;
        }
        qidianState.scanStarting = true;
        qidianState.scanMessage = '正在生成二维码…';
        updateQidianScan();
        try {
          const result = await api('qidian-auth/scan', {method:'POST', botAppid:appid, body:JSON.stringify({device})});
          if (scanGeneration !== qidianState.scanGeneration || !active()) {
            if (result.scan_id) { try { await api('qidian-auth/scan', {method:'DELETE', body:JSON.stringify({scan_id:String(result.scan_id)}), botAppid:appid, scopeCleanup:true}); } catch (_) {} }
            return;
          }
          if (!result.scan_id || !/^data:image\/png;base64,[A-Za-z0-9+/=\r\n]+$/.test(String(result.qr_image || ''))) {
            qidianState.scanId = String(result.scan_id || '');
            qidianState.scanMessage = '二维码获取失败，请重试。';
            await stopQidianScan(false); return;
          }
          qidianState.scanStarting = false;
          qidianState.scanId = String(result.scan_id);
          qidianState.image = result.qr_image;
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
              qidianState.scanMessage = state.message || '正在等待扫码。';
              updateQidianScan();
              if (state.status === 'saving') return;
              if (['scanned', 'waiting'].includes(state.status) && Date.now() < expires) return;
              if (['scanned', 'waiting'].includes(state.status)) qidianState.scanMessage = '二维码已过期，请重新获取。';
              if (state.status === 'success') {
                // 直接切换到已确认的新账号，不等资料补查或旧二维码清理结束。
                qidianState.request += 1;
                qidianState.auth = state.account?.uid ? {...qidianState.auth, configured:true, account:state.account} : null;
                closeQidianDialog(); renderQidianAccount();
                toast('起点账号已扫码登录');
                void loadQidianAccount();
              } else { await stopQidianScan(false); }
            } catch (error) {
              if (!current()) return;
              if (error.status === 401) { closeQidianDialog(false); showAuthError(error); return; }
              if (error.status === 404) { qidianState.scanMessage = '扫码已结束，请重新获取二维码。'; await stopQidianScan(false); return; }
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
          qidianState.resumeScan = () => schedule(0);
          schedule(1200);
        } catch (error) {
          if (!active() || scanGeneration !== qidianState.scanGeneration) return;
          qidianState.scanStarting = false;
          if (error.status === 401) { closeQidianDialog(false); showAuthError(error); return; }
          qidianState.scanMessage = error.message || '二维码获取失败，请重试。';
          updateQidianScan();
        }
      };
      const qidianMembership = (account) => ({
        label:account.is_member === true ? account.member_title || '起点会员' : account.is_member === false ? '非VIP' : '会员状态待查询',
        expires:account.member_expire_text || (account.is_member === false ? '—' : '未返回')
      });
      const qidianOffer = (offer) => {
        if (offer?.active) {
          const days = Number.isInteger(offer.days_left) ? ` · 剩余 ${offer.days_left} 天` : '';
          return `${offer.title || '新人限免'} · 截止 ${offer.end_date || offer.end_text || '未返回'}${days}`;
        }
        if (offer?.status === 2) return '新人限免已过期';
        return offer?.status === 0 ? '新人限免未领取' : '';
      };
      const renderQidianDetail = (account) => {
        const vip = qidianMembership(account);
        const fields = [
          ['阅文账号', account.yw_guid || '未返回'],
          ['设备标识', account.device || '默认设备'],
          ['会员状态', vip.label], ['会员到期', vip.expires],
          ['等级', [account.level_name, account.level].filter(Boolean).join(' · ') || '未返回'],
          ['账号保存', account.updated_at ? qqReaderDate(account.updated_at) : '未记录'],
          ['资料更新', account.profile_updated_at ? qqReaderDate(account.profile_updated_at) : '待查询'],
          ['新人限免', qidianOffer(account.limit_free) || '未返回', 'qidian-offer']
        ];
        const disabled = qidianEditable() ? '' : 'disabled';
        $('qidian-detail').innerHTML = `
          <div class="qq-reader-detail-head">${qidianAvatarHtml(account)}
            <div class="qq-reader-detail-copy"><strong>${esc(account.nickname || '起点书友')}</strong><small>UID ${esc(account.uid)}</small></div>
            <button class="outline-button" id="qidian-detail-refresh" type="button" ${disabled}>刷新资料</button>
          </div>
          <dl class="qq-reader-profile">${fields.map(([label,value,style = '']) => `<div class="${style}"><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
          <div class="qq-auth-actions" id="qidian-detail-actions">
            <button id="qidian-device-edit" class="outline-button" type="button" ${disabled}>修改设备</button>
            <button id="qidian-replace" class="outline-button" type="button" ${disabled}>更换账号</button>
            <button id="qidian-detail-delete" class="qq-reader-delete" type="button" ${disabled}>清除账号</button>
          </div>
          <div id="qidian-delete-panel" role="group" aria-labelledby="qidian-delete-hint" hidden>
            <p id="qidian-delete-hint">确定清除当前机器人的起点账号（UID ${esc(account.uid)}）？清除后需要重新登录。</p>
            <div class="qq-auth-actions">
              <button id="qidian-delete-cancel" class="outline-button" type="button">取消</button>
              <button id="qidian-delete-confirm" class="qq-reader-delete" type="button">确认清除</button>
            </div>
          </div>`;
        $('qidian-detail-refresh').onclick = () => void updateQidianAccount('refresh');
        $('qidian-replace').onclick = () => openQidianDialog(true);
        $('qidian-device-edit').onclick = () => openQidianDialog(true, true);
        // AstrBot 内嵌页可能禁用浏览器确认框，确认操作留在本次详情中。
        const confirmDelete = (show) => {
          if (!qidianEditable() || !qidianDialog.open || qidianState.auth.account !== account) return;
          $('qidian-detail-actions').hidden = show;
          $('qidian-detail-refresh').disabled = show;
          $('qidian-device-edit').disabled = show;
          $('qidian-delete-panel').hidden = !show;
          qidianMessage('');
          $(show ? 'qidian-delete-cancel' : 'qidian-detail-delete').focus();
        };
        $('qidian-detail-delete').onclick = () => confirmDelete(true);
        $('qidian-delete-cancel').onclick = () => confirmDelete(false);
        $('qidian-delete-confirm').onclick = () => {
          if (qidianDialog.open && !$('qidian-delete-panel').hidden && qidianState.auth?.account === account) {
            void updateQidianAccount('delete');
          }
        };
      };
      const closeQidianDialog = (restore = true) => {
        qidianState.editing = false;
        qidianState.deviceOnly = false;
        clearQidianInputs(); void stopQidianScan();
        if (qidianDialog.open) qidianDialog.close();
        $('qidian-detail').replaceChildren();
        $('qidian-cookie-form').hidden = true;
        $('qidian-modal-status').textContent = '';
        const trigger = qidianState.focusId ? $(qidianState.focusId) : null;
        trigger?.setAttribute('aria-expanded', 'false');
        qidianState.focusId = '';
        if (restore && qidianActive()) (trigger && !trigger.disabled ? trigger : $('qidian-edit')).focus({preventScroll:true});
      };
      const openQidianDialog = (editing, deviceOnly = false) => {
        const account = qidianState.auth?.account;
        if (!qidianActive() || qidianState.pending || (editing ? !qidianEditable() : !account)) return;
        if (!qidianDialog.open) {
          // 已显示的账号是本次操作的目标，忽略之前发出的列表请求。
          qidianState.request += 1; $('qidian-reload').disabled = false;
          qidianState.focusId = editing ? 'qidian-edit' : 'qidian-open';
          $(qidianState.focusId).setAttribute('aria-expanded', 'true');
        }
        qidianState.editing = editing;
        qidianState.deviceOnly = editing && deviceOnly;
        $('qidian-detail-title').textContent = !editing ? '起点账号详情' : qidianState.deviceOnly ? '修改起点设备' : account ? '更换起点账号' : '添加起点账号';
        $('qidian-detail').hidden = editing;
        $('qidian-cookie-form').hidden = !editing;
        $('qidian-replace-hint').hidden = !account || qidianState.deviceOnly;
        $('qidian-auth-tabs').hidden = qidianState.deviceOnly;
        $('qidian-device').value = '';
        if (editing) {
          if (qidianState.deviceOnly) {
            $('qidian-scan-panel').hidden = true;
            $('qidian-cookie-panel').hidden = true;
            $('qidian-save').hidden = false;
            $('qidian-save').textContent = '保存设备';
            $('qidian-device').value = account?.device_value || '';
          } else setQidianMethod('scan');
        } else renderQidianDetail(account);
        if (!qidianDialog.open) qidianDialog.showModal();
        qidianMessage('');
        qidianDialog.querySelector('.qq-reader-modal-body').scrollTop = 0;
        $(editing ? (qidianState.deviceOnly ? 'qidian-device' : 'qidian-scan-start') : 'qidian-detail-close').focus({preventScroll:true});
      };
      const renderQidianAccount = () => {
        const auth = qidianState.auth, account = auth?.account;
        const host = $('qidian-account');
        const focus = document.activeElement?.id;
        const editable = qidianEditable();
        $('qidian-summary').textContent = !auth ? '' : account ? '1 个账号 · 当前使用' : '0 个账号';
        $('qidian-reload').disabled = Boolean(qidianState.pending);
        $('qidian-edit').textContent = account ? '更换账号' : '添加账号';
        $('qidian-edit').disabled = !editable;
        if (!account) {
          if (qidianDialog.open && !qidianState.editing) closeQidianDialog();
          host.innerHTML = `<div class="empty qq-reader-empty">${auth ? '还没有起点账号，请添加账号。' : '正在读取起点账号…'}</div>`;
        } else {
          const vip = qidianMembership(account), offer = qidianOffer(account.limit_free);
          host.innerHTML = `<article class="qq-reader-account is-current">
            <div class="qq-reader-account-top"><span class="tag ok">当前使用</span>
              <button class="outline-button" type="button" id="qidian-refresh" ${editable ? '' : 'disabled'}>刷新资料</button>
            </div>
            <button class="qq-reader-account-open" type="button" id="qidian-open" aria-haspopup="dialog" aria-controls="qidian-account-dialog" aria-expanded="${qidianDialog.open && qidianState.focusId === 'qidian-open'}">
              ${qidianAvatarHtml(account)}<span><strong>${esc(account.nickname || '起点书友')}</strong><small>UID ${esc(account.uid)}</small></span><span class="qq-reader-arrow" aria-hidden="true">›</span>
            </button>
            <div class="qq-reader-account-vip"><span class="${account.is_member ? 'is-vip' : ''}">${esc(vip.label)}</span><small>到期 ${esc(vip.expires)}</small>${offer ? `<small>${esc(offer)}</small>` : ''}</div>
          </article>`;
          $('qidian-open').onclick = () => openQidianDialog(false);
          $('qidian-refresh').onclick = () => void updateQidianAccount('refresh');
          if (qidianDialog.open && !qidianState.editing) renderQidianDetail(account);
        }
        if (auth?.editable === false) qidianMessage('数据库未配置，起点账号无法保存。');
        if (focus?.startsWith('qidian-') && $(focus) && document.activeElement === document.body) $(focus).focus({preventScroll:true});
      };
      const loadQidianAccount = async () => {
        if (!qidianActive() || qidianState.pending || qidianDialog.open) return;
        const request = ++qidianState.request, appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        const current = () => request === qidianState.request && qidianCurrent(appid, scope, generation);
        $('qidian-reload').disabled = true;
        qidianMessage('');
        try {
          const data = await api('qidian-auth', {botAppid:appid});
          if (!current()) return;
          qidianState.auth = data; renderQidianAccount();
        } catch (error) {
          if (!current() || error.name === 'AbortError') return;
          if (error.status === 401) { showAuthError(error); return; }
          if (!qidianState.auth) $('qidian-account').replaceChildren();
          qidianMessage('起点账号暂时无法读取，请点击“刷新列表”重试。');
        } finally { if (current()) $('qidian-reload').disabled = false; }
      };
      const setQidianPending = (pending) => {
        qidianState.pending = pending;
        for (const id of ['qidian-reload','qidian-edit','qidian-refresh','qidian-open','qidian-detail-refresh',
          'qidian-replace','qidian-detail-delete','qidian-delete-cancel','qidian-delete-confirm',
          'qidian-method-scan','qidian-method-cookie','qidian-save','qidian-device-edit']) {
          if ($(id)) $(id).disabled = pending;
        }
        $('qidian-cookie').readOnly = pending;
        $('qidian-device').readOnly = pending;
      };
      const updateQidianAccount = async (action) => {
        if (!qidianActive() || !qidianEditable() || !['save', 'refresh', 'delete'].includes(action)) return;
        const saving = action === 'save', refresh = action === 'refresh';
        const deviceOnly = saving && qidianState.deviceOnly;
        if (saving && (!qidianState.editing || (!deviceOnly && qidianState.method !== 'cookie'))) return;
        const revision = qidianState.auth.account?.revision || '';
        const device = saving ? $('qidian-device').value.trim() : '';
        const cookie = saving && !deviceOnly ? $('qidian-cookie').value.trim() : '';
        if (saving && !deviceOnly && !cookie) return qidianMessage('请先粘贴起点完整 Cookie。');
        if (saving && device && !/^[0-9a-fA-F]{16,64}$/.test(device)) return qidianMessage('设备标识应为 16～64 位十六进制字符。');
        const appid = consoleAppid, scope = consoleGeneration, generation = qidianState.generation;
        const current = () => qidianCurrent(appid, scope, generation);
        const focused = document.activeElement?.id;
        qidianState.request += 1; setQidianPending(true);
        qidianMessage(saving ? '正在保存…' : refresh ? '正在刷新资料…' : '正在清除…');
        let success = false;
        try {
          const data = await api(refresh ? 'qidian-auth/refresh' : deviceOnly ? 'qidian-auth/device' : 'qidian-auth', {
            method:action === 'delete' ? 'DELETE' : 'POST', botAppid:appid,
            ...(refresh ? {} : {body:JSON.stringify(action === 'delete' ? {revision} : deviceOnly ? {device, revision} : {cookie, device, revision})})
          });
          if (!current()) return;
          qidianState.auth = data; success = true;
          qidianMessage(data.message || '操作完成');
        } catch (error) {
          if (!current() || error.name === 'AbortError') return;
          if (error.status === 401) { closeQidianDialog(false); showAuthError(error); return; }
          qidianMessage(error.message || '起点账号操作失败，请稍后重试。');
        } finally {
          if (current()) {
            setQidianPending(false);
            renderQidianAccount();
            if (success && !refresh) {
              closeQidianDialog();
              toast(saving ? (deviceOnly ? '起点设备已保存' : '起点账号已保存') : '起点账号已清除');
              void loadQidianAccount();
            } else if (action === 'delete' && qidianDialog.open) {
              $('qidian-detail-delete')?.focus({preventScroll:true});
            } else if (focused && (qidianDialog.open || document.activeElement === document.body)) $(focused)?.focus({preventScroll:true});
          }
        }
      };
      const leaveQidian = () => {
        qidianState.generation += 1; qidianState.request += 1; qidianState.auth = null; setQidianPending(false);
        closeQidianDialog(false); qidianMessage(''); renderQidianAccount();
      };
      const syncQidianTab = () => { if (qidianActive()) void loadQidianAccount(); else leaveQidian(); };
      $('qidian-edit').onclick = () => openQidianDialog(true);
      $('qidian-reload').onclick = () => void loadQidianAccount();
      $('qidian-save').onclick = () => void updateQidianAccount('save');
      $('qidian-cancel').onclick = () => closeQidianDialog();
      $('qidian-method-scan').onclick = () => setQidianMethod('scan');
      $('qidian-method-cookie').onclick = () => setQidianMethod('cookie');
      $('qidian-scan-start').onclick = () => void startQidianScan();
      $('qidian-scan-cancel').onclick = () => { void stopQidianScan(); qidianMessage('扫码已取消。'); };
      $('qidian-detail-close').onclick = () => closeQidianDialog();
      qidianDialog.addEventListener('cancel', (event) => { event.preventDefault(); closeQidianDialog(); });
      qidianDialog.addEventListener('click', (event) => { if (event.target === qidianDialog) closeQidianDialog(); });
      $('qidian-cookie').addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); void updateQidianAccount('save'); }
      });
      botTabs?.addEventListener('click', () => queueMicrotask(syncQidianTab));
      botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) queueMicrotask(syncQidianTab); });
      document.addEventListener('visibilitychange', () => {
        if (document.hidden) {
          clearQidianInputs(); clearTimeout(qidianState.scanTimer); qidianState.scanTimer = null;
        } else qidianState.resumeScan?.();
      });
      window.addEventListener('pagehide', () => closeQidianDialog(false));
"""
