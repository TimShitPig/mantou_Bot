"""知乎账号的控制台分区；凭据仅进入受保护的登录请求。"""

知乎账号页签 = r"""
              <button id="bot-tab-zhihu" type="button" role="tab" aria-selected="false" aria-controls="bot-panel-zhihu" tabindex="-1">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="M4 5h7M7 3v7m-4 0h9M7 10c0 6-1 8-4 10m4-7 5 5m3-13h6v14h-6z"/></svg>知乎
              </button>
"""

知乎账号分区 = r"""
            <section id="bot-panel-zhihu" class="studio-bot-panel" role="tabpanel" aria-labelledby="bot-tab-zhihu" tabindex="0" hidden>
              <header class="section-heading"><div><h3>知乎账号</h3><p>登录并确认 VIP 后使用知乎 App 通道；非 VIP 继续使用原有盐言 / 知乎流程。</p></div>
                <div class="config-actions"><button id="zhihu-refresh" class="outline-button" type="button">刷新会员状态</button><button id="zhihu-login-open" class="outline-button" type="button">登录账号</button></div>
              </header>
              <p id="zhihu-summary" class="config-message" role="status" aria-live="polite">选择知乎分区后读取账号。</p>
              <div id="zhihu-account" class="zhihu-account"></div>
              <dialog id="zhihu-login-dialog" class="qq-reader-modal zhihu-modal" aria-labelledby="zhihu-login-title" aria-modal="true" tabindex="-1">
                <header class="qq-reader-modal-head"><h3 id="zhihu-login-title">登录知乎账号</h3><button id="zhihu-login-close" class="qq-reader-modal-close" type="button" aria-label="关闭知乎登录窗口">×</button></header>
                <div class="qq-reader-modal-body">
                  <div class="qq-auth-tabs" role="group" aria-label="知乎登录方式"><button id="zhihu-method-sms" class="qq-auth-tab active" type="button" aria-pressed="true">手机验证码</button><button id="zhihu-method-password" class="qq-auth-tab" type="button" aria-pressed="false">账号密码</button></div>
                  <form id="zhihu-login-form" class="zhihu-login-form">
                    <div id="zhihu-sms-fields"><label for="zhihu-phone">国内手机号</label><div class="zhihu-code-row"><input id="zhihu-phone" type="tel" inputmode="tel" autocomplete="tel-national" maxlength="11" required><button id="zhihu-send-code" class="outline-button" type="button">发送验证码</button></div><label for="zhihu-code">短信验证码</label><input id="zhihu-code" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="16" required></div>
                    <div id="zhihu-password-fields" hidden><label for="zhihu-username">账号</label><input id="zhihu-username" type="text" autocomplete="username" maxlength="128" disabled><label for="zhihu-password">密码</label><input id="zhihu-password" type="password" autocomplete="current-password" maxlength="4096" disabled></div>
                    <p class="qq-reader-field-hint">密码和短信验证码不保存、不回显。若官方要求额外安全验证，请先在官方 App 完成后重试。</p>
                    <p id="zhihu-login-status" class="config-message" role="status" aria-live="polite"></p>
                    <div class="config-actions"><button id="zhihu-login-submit" class="primary-button" type="submit">登录并保存</button><button id="zhihu-login-cancel" class="outline-button" type="button">取消</button></div>
                  </form>
                </div>
              </dialog>
            </section>
"""

知乎账号样式 = r"""
    .zhihu-account { max-width:560px; }
    .zhihu-account .qq-reader-account { padding:18px; }
    .zhihu-account-title { display:flex; align-items:center; justify-content:space-between; gap:12px; }
    .zhihu-account-title strong { overflow-wrap:anywhere; }
    .zhihu-login-form { display:grid; gap:14px; margin-top:18px; }
    .zhihu-login-form label { display:block; margin:10px 0 6px; color:var(--ink); font-size:13px; }
    .zhihu-login-form input { box-sizing:border-box; width:100%; min-width:0; min-height:44px; padding:10px 12px; border:1px solid var(--line); border-radius:8px; background:var(--panel); color:var(--ink); font:inherit; }
    .zhihu-login-form input:focus-visible { outline:2px solid var(--primary); outline-offset:2px; }
    .zhihu-code-row { display:flex; gap:10px; align-items:stretch; }
    .zhihu-code-row input { flex:1; }
    .zhihu-code-row button { flex:0 0 auto; }
    .zhihu-modal .qq-auth-tab,.zhihu-modal button { min-height:44px; }
    .zhihu-modal [hidden] { display:none!important; }
    #bot-panel-zhihu .section-heading { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:flex-start; gap:12px; }
    #bot-panel-zhihu .section-heading p { color:var(--muted); font-size:13px; line-height:1.7; }
    @media(max-width:380px) { .zhihu-code-row { flex-wrap:wrap; }.zhihu-code-row button { width:100%; } }
"""

知乎账号脚本 = r"""
      const zhihuState = {generation:0, request:0, abort:null, auth:null, loadedAppid:'', method:'sms', attempt:'', operation:'', operationAppid:'', pending:false, focus:null};
      const zhihuActive = () => Boolean(consoleAppid && activeView === 'bot' && !$('bot-panel-zhihu')?.hidden);
      const zhihuCurrent = (appid, scope, generation) => zhihuActive() && appid === consoleAppid && scope === consoleGeneration && generation === zhihuState.generation;
      const clearZhihuSecrets = () => { for (const id of ['zhihu-password','zhihu-code']) if ($(id)) $(id).value = ''; };
      const zhihuMessage = (text) => { if ($('zhihu-login-status')) $('zhihu-login-status').textContent = text; };
      const renderZhihuAccount = (auth = zhihuState.auth || {}) => {
        const editable = auth.editable === true, logged = auth.logged_in === true;
        const vip = auth.is_vip === true ? '已确认 VIP' : auth.is_vip === false ? '非 VIP' : '待确认';
        $('zhihu-summary').textContent = logged ? `登录状态：${auth.auth_status === 'valid' ? '已验证' : auth.auth_status === 'invalid' ? '已失效' : '待验证'} · 会员状态：${vip}` : '未登录，继续使用原有盐言 / 知乎流程。';
        $('zhihu-login-open').disabled = !editable || zhihuState.pending;
        $('zhihu-refresh').disabled = !editable || !logged || zhihuState.pending;
        $('zhihu-account').innerHTML = logged ? `<article class="qq-reader-account"><div class="zhihu-account-title"><strong>${esc(auth.username || '知乎账号')}</strong><span class="tag ${auth.is_vip === true ? 'ok' : ''}">${esc(vip)}</span></div><dl class="qq-reader-profile"><div><dt>账号编号</dt><dd>${esc(auth.user_id || auth.uid || '待确认')}</dd></div><div><dt>当前通道</dt><dd>${auth.is_vip === true && auth.auth_status === 'valid' ? '知乎 App（使用前复核）' : '原有盐言 / 知乎'}</dd></div></dl><div class="config-actions"><button id="zhihu-account-delete" class="outline-button" type="button" ${editable && !zhihuState.pending ? '' : 'disabled'}>退出账号</button></div></article>` : '<div class="empty">还没有知乎账号。登录后会单独检查会员资格。</div>';
        $('zhihu-account-delete')?.addEventListener('click', () => { if (confirm('退出当前知乎账号？后续下载继续使用原有流程。')) void mutateZhihu('delete'); });
      };
      const setZhihuMethod = (method) => {
        zhihuState.method = method; clearZhihuSecrets();
        for (const name of ['sms','password']) { const active = name === method; $(`zhihu-${name}-fields`).hidden = !active; $(`zhihu-method-${name}`).setAttribute('aria-pressed', String(active)); $(`zhihu-method-${name}`).classList.toggle('active', active); }
        for (const id of ['zhihu-phone','zhihu-code']) { $(id).disabled = method !== 'sms'; $(id).required = method === 'sms'; }
        for (const id of ['zhihu-username','zhihu-password']) { $(id).disabled = method !== 'password'; $(id).required = method === 'password'; }
      };
      const updateZhihuBusy = (busy) => {
        zhihuState.pending = busy; $('zhihu-login-form')?.setAttribute('aria-busy', String(busy));
        for (const id of ['zhihu-send-code','zhihu-login-submit','zhihu-method-sms','zhihu-method-password']) if ($(id)) $(id).disabled = busy;
        if ($('zhihu-login-submit')) $('zhihu-login-submit').textContent = busy ? '正在处理…' : '登录并保存';
        renderZhihuAccount();
      };
      const cancelZhihuOperation = (keepalive = false) => {
        const operation = zhihuState.operation, attempt = zhihuState.attempt, appid = zhihuState.operationAppid;
        zhihuState.operation = ''; zhihuState.operationAppid = ''; zhihuState.attempt = '';
        if (!operation || !appid) return;
        const body = JSON.stringify({operation_id:operation, attempt_id:attempt});
        if (keepalive) { const url = new URL('/api/zhihu-auth/login', location.origin); url.searchParams.set('appid', appid); void fetch(url, {method:'DELETE', body, credentials:'same-origin', keepalive:true, headers:{'Content-Type':'application/json'}}).catch(() => {}); }
        else void api('zhihu-auth/login', {method:'DELETE', body, botAppid:appid, scopeCleanup:true}).catch(() => {});
      };
      const closeZhihuLogin = (restore = true, keepalive = false) => {
        cancelZhihuOperation(keepalive); ++zhihuState.generation; ++zhihuState.request; zhihuState.abort?.abort(); zhihuState.abort = null;
        clearZhihuSecrets(); for (const id of ['zhihu-phone','zhihu-username']) if ($(id)) $(id).value = '';
        const modal = $('zhihu-login-dialog'); if (modal?.open) modal.close(); zhihuMessage(''); updateZhihuBusy(false);
        const focus = zhihuState.focus; zhihuState.focus = null; if (restore && focus?.isConnected) focus.focus({preventScroll:true});
      };
      const leaveZhihu = () => { closeZhihuLogin(false); zhihuState.auth = null; zhihuState.loadedAppid = ''; if ($('zhihu-account')) $('zhihu-account').replaceChildren(); if ($('zhihu-summary')) $('zhihu-summary').textContent = '选择知乎分区后读取账号。'; };
      const newZhihuOperation = () => {
        try {
          const bytes = new Uint8Array(16); crypto.getRandomValues(bytes);
          const operation = Array.from(bytes, (value) => value.toString(16).padStart(2, '0')).join('');
          cancelZhihuOperation(); zhihuState.operation = operation; zhihuState.operationAppid = consoleAppid;
          return operation;
        } catch (_) { zhihuMessage('当前浏览器无法准备登录，请更新浏览器后重试。'); return ''; }
      };
      const loadZhihuAccount = async () => {
        if (!zhihuActive() || zhihuState.pending || zhihuState.loadedAppid === consoleAppid) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = zhihuState.generation, request = ++zhihuState.request;
        try { const data = await api('zhihu-auth', {botAppid:appid}); if (!zhihuCurrent(appid,scope,generation) || request !== zhihuState.request) return; zhihuState.auth = data; zhihuState.loadedAppid = appid; renderZhihuAccount(data); }
        catch (_) { if (zhihuCurrent(appid,scope,generation)) $('zhihu-summary').textContent = '账号状态读取失败，请稍后重新进入知乎分区。'; }
      };
      const zhihuAuthErrorMessage = (error, sms = false) => {
        const messages = {
          session_required:'请先登录控制台。',
          stale_operation:'登录或机器人状态已变化，请重新操作。',
          invalid_input:'账号或操作参数无效，请检查后重试。',
          database_required:'数据库不可用，知乎账号未保存。',
          database_unavailable:'数据库不可用，知乎账号未保存。',
          captcha_required:'请先在官方知乎 App 完成安全验证后重试。',
          verification_required:'请先在官方知乎 App 完成安全验证后重试。',
          login_required:'知乎登录已失效，请重新登录。',
          access_token_expired:'知乎登录已失效，请重新登录。',
          credential_invalid:'知乎登录已失效，请重新登录。',
          sms_cooldown:'验证码发送间隔至少60秒，请稍后重试。',
          rate_limited:'知乎请求较多，请稍后重试。',
          session_initialization_failed:sms ? '登录初始化未完成，验证码尚未发送，请稍后重试。' : '登录初始化未完成，请稍后重试。',
          network_error:'连接知乎失败，操作结果未确认，请稍后重试。',
          service_rejected:'知乎暂未接受本次请求，请稍后重试。',
          invalid_response:'知乎返回格式异常，本次操作未完成。',
          save_conflict:'账号状态已更新，请刷新后重试。',
          attempt_expired:'验证码登录已过期，请重新发送。',
          not_logged_in:'请先登录知乎账号。',
          identity_mismatch:'账号身份未确认，请重新登录。',
          state_invalid:'账号状态无效，请重新登录。',
        };
        const reason = error?.data?.reason;
        return typeof reason === 'string' && Object.prototype.hasOwnProperty.call(messages, reason) ? messages[reason] : sms ? '验证码发送未完成，请稍后重试。' : '登录未完成，请稍后重试。';
      };
      const sendZhihuCode = async () => {
        if (!zhihuActive() || zhihuState.pending || !zhihuState.auth?.editable) return;
        const phone = $('zhihu-phone').value.trim(); if (!/^[0-9]{11}$/.test(phone)) return zhihuMessage('请输入国内 11 位手机号。');
        const operation = newZhihuOperation(); if (!operation) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = zhihuState.generation;
        const controller = new AbortController(); zhihuState.abort = controller; updateZhihuBusy(true); zhihuMessage('正在发送验证码，请勿重复点击。');
        try { const data = await api('zhihu-auth/sms', {method:'POST', body:JSON.stringify({phone,operation_id:operation}), botAppid:appid, signal:controller.signal}); if (!zhihuCurrent(appid,scope,generation) || operation !== zhihuState.operation) return; zhihuState.attempt = String(data.attempt_id || ''); zhihuMessage('验证码已发送，请填写后登录。'); }
        catch (error) { if (zhihuCurrent(appid,scope,generation) && error.name !== 'AbortError') zhihuMessage(zhihuAuthErrorMessage(error, true)); }
        finally { if (zhihuCurrent(appid,scope,generation)) { zhihuState.abort = null; updateZhihuBusy(false); } }
      };
      const submitZhihuLogin = async (event) => {
        event.preventDefault(); if (!zhihuActive() || zhihuState.pending || !zhihuState.auth?.editable) return;
        const method = zhihuState.method, username = method === 'sms' ? $('zhihu-phone').value.trim() : $('zhihu-username').value.trim();
        const password = method === 'password' ? $('zhihu-password').value : '', code = method === 'sms' ? $('zhihu-code').value.trim() : '';
        if (method === 'sms' && !zhihuState.attempt) return zhihuMessage('请先发送验证码。');
        const operation = method === 'password' ? newZhihuOperation() : zhihuState.operation, attempt = zhihuState.attempt;
        if (!operation) { clearZhihuSecrets(); return; }
        const appid = consoleAppid, scope = consoleGeneration, generation = zhihuState.generation, controller = new AbortController();
        clearZhihuSecrets(); zhihuState.abort = controller; updateZhihuBusy(true); zhihuMessage('正在登录并检查会员状态…');
        try { const data = await api('zhihu-auth/login', {method:'POST', body:JSON.stringify({method,username,password,code,attempt_id:attempt,operation_id:operation}), botAppid:appid, signal:controller.signal}); if (!zhihuCurrent(appid,scope,generation) || operation !== zhihuState.operation) return; zhihuState.auth = data; zhihuState.loadedAppid = appid; closeZhihuLogin(); renderZhihuAccount(data); toast(data.is_vip === true ? '知乎 VIP 账号已保存' : '知乎账号已保存，继续使用原有流程'); }
        catch (error) { if (zhihuCurrent(appid,scope,generation) && error.name !== 'AbortError') zhihuMessage(zhihuAuthErrorMessage(error)); }
        finally { if (zhihuCurrent(appid,scope,generation)) { zhihuState.abort = null; updateZhihuBusy(false); } }
      };
      const mutateZhihu = async (action) => {
        if (!zhihuActive() || zhihuState.pending || !zhihuState.auth?.editable) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = zhihuState.generation;
        updateZhihuBusy(true);
        try { const data = await api(action === 'delete' ? 'zhihu-auth' : 'zhihu-auth/refresh', {method:action === 'delete' ? 'DELETE' : 'POST',body:'{}',botAppid:appid}); if (!zhihuCurrent(appid,scope,generation)) return; zhihuState.auth = data; renderZhihuAccount(data); toast(action === 'delete' ? '已退出知乎账号' : '会员状态已更新'); }
        catch (_) { if (zhihuCurrent(appid,scope,generation)) $('zhihu-summary').textContent = '账号操作未完成，请稍后重新查询。'; }
        finally { if (zhihuCurrent(appid,scope,generation)) updateZhihuBusy(false); }
      };
      $('zhihu-login-open')?.addEventListener('click', (event) => { if (!zhihuState.auth?.editable) return; zhihuState.focus = event.currentTarget; setZhihuMethod('sms'); zhihuMessage(''); $('zhihu-login-dialog').showModal(); $('zhihu-phone').focus(); });
      $('zhihu-login-close')?.addEventListener('click', () => closeZhihuLogin()); $('zhihu-login-cancel')?.addEventListener('click', () => closeZhihuLogin());
      $('zhihu-login-dialog')?.addEventListener('cancel', (event) => { event.preventDefault(); closeZhihuLogin(); });
      $('zhihu-send-code')?.addEventListener('click', sendZhihuCode); $('zhihu-login-form')?.addEventListener('submit', submitZhihuLogin);
      for (const method of ['sms','password']) $(`zhihu-method-${method}`)?.addEventListener('click', () => { cancelZhihuOperation(); setZhihuMethod(method); zhihuMessage(''); });
      $('zhihu-phone')?.addEventListener('input', () => { if (zhihuState.attempt) { cancelZhihuOperation(); $('zhihu-code').value = ''; zhihuMessage('手机号已变更，请重新发送验证码。'); } });
      $('zhihu-refresh')?.addEventListener('click', () => void mutateZhihu('refresh'));
      const syncZhihuTab = () => { if (zhihuActive()) void loadZhihuAccount(); else leaveZhihu(); };
      botTabs?.addEventListener('click', () => queueMicrotask(syncZhihuTab)); botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) queueMicrotask(syncZhihuTab); });
      window.addEventListener('pagehide', () => closeZhihuLogin(false,true));
      document.addEventListener('visibilitychange', () => { if (document.hidden) clearZhihuSecrets(); });
"""
