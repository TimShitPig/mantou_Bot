"""知乎账号的控制台分区；凭据仅进入受保护的登录请求。"""

知乎账号页签 = r"""
              <button id="bot-tab-zhihu" type="button" role="tab" aria-selected="false" aria-controls="bot-panel-zhihu" tabindex="-1">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="M4 5h7M7 3v7m-4 0h9M7 10c0 6-1 8-4 10m4-7 5 5m3-13h6v14h-6z"/></svg>知乎
              </button>
"""

知乎账号分区 = r"""
            <section id="bot-panel-zhihu" class="studio-bot-panel" role="tabpanel" aria-labelledby="bot-tab-zhihu" tabindex="0" hidden>
              <section class="studio-account-section" aria-labelledby="zhihu-section-title">
                <header class="studio-service-head"><div><h3 id="zhihu-section-title">知乎账号</h3><p>支持手机号验证码和账号密码登录。</p></div></header>
                <div class="studio-panel-body">
                  <div class="qq-reader-toolbar"><span id="zhihu-summary" role="status" aria-live="polite">选择知乎分区后读取账号。</span><button id="zhihu-login-open" class="outline-button" type="button">添加账号</button></div>
                  <div id="zhihu-account" class="qq-reader-accounts zhihu-account"></div>
                  <p id="zhihu-account-status" class="config-message" role="status" aria-live="polite"></p>
                </div>
              </section>
              <dialog id="zhihu-account-dialog" class="qq-reader-modal zhihu-profile-modal" aria-labelledby="zhihu-account-title" aria-modal="true" tabindex="-1">
                <header class="qq-reader-modal-head"><h3 id="zhihu-account-title">知乎账号详情</h3><button id="zhihu-account-close" class="qq-reader-modal-close" type="button" aria-label="关闭知乎账号详情">×</button></header>
                <div class="qq-reader-modal-body"><section id="zhihu-account-detail" class="qq-reader-detail"></section></div>
              </dialog>
              <dialog id="zhihu-login-dialog" class="qq-reader-modal zhihu-modal" aria-labelledby="zhihu-login-title" aria-modal="true" tabindex="-1">
                <header class="qq-reader-modal-head"><h3 id="zhihu-login-title">登录知乎账号</h3><button id="zhihu-login-close" class="qq-reader-modal-close" type="button" aria-label="关闭知乎登录窗口">×</button></header>
                <div class="qq-reader-modal-body">
                  <p id="zhihu-relogin-target" class="qq-reader-field-hint" hidden></p>
                  <div class="qq-auth-tabs" role="group" aria-label="知乎登录方式"><button id="zhihu-method-sms" class="qq-auth-tab active" type="button" aria-pressed="true">手机验证码</button><button id="zhihu-method-password" class="qq-auth-tab" type="button" aria-pressed="false">账号密码</button></div>
                  <form id="zhihu-login-form" class="zhihu-login-form">
                    <div id="zhihu-sms-fields"><label for="zhihu-phone">国内手机号</label><div class="zhihu-code-row"><input id="zhihu-phone" type="tel" inputmode="tel" autocomplete="tel-national" maxlength="11" required><button id="zhihu-send-code" class="outline-button" type="button">发送验证码</button></div><label for="zhihu-code">短信验证码</label><input id="zhihu-code" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="16" required></div>
                    <div id="zhihu-password-fields" hidden><label for="zhihu-username">账号</label><input id="zhihu-username" type="text" autocomplete="username" maxlength="128" disabled><label for="zhihu-password">密码</label><input id="zhihu-password" type="password" autocomplete="current-password" maxlength="4096" disabled></div>
                    <fieldset id="zhihu-captcha-fields" class="zhihu-captcha-fields" hidden>
                      <legend>图形验证码</legend>
                      <p id="zhihu-captcha-hint" class="qq-reader-field-hint">请手动输入知乎图片中的文字。验证通过后，再次点击发送验证码或登录；不会自动提交。</p>
                      <img id="zhihu-captcha-image" class="zhihu-captcha-image" width="320" height="120" alt="知乎图形验证码，请输入图片中的文字" hidden>
                      <p id="zhihu-captcha-empty" class="qq-reader-field-hint">验证图片未加载，请按下方提示操作。</p>
                      <label for="zhihu-captcha-answer">图中文字</label>
                      <input id="zhihu-captcha-answer" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="128" aria-describedby="zhihu-captcha-hint zhihu-captcha-status" aria-invalid="false" disabled>
                      <div class="config-actions"><button id="zhihu-captcha-refresh" class="outline-button" type="button">刷新图片</button><button id="zhihu-captcha-verify" class="outline-button" type="button">验证图形验证码</button></div>
                      <p id="zhihu-captcha-status" class="config-message" role="status" aria-live="polite"></p>
                    </fieldset>
                    <p class="qq-reader-field-hint">密码、短信验证码和图形验证码答案不保存、不回显。官方要求图形验证码时，可在当前窗口手动完成。</p>
                    <p id="zhihu-login-status" class="config-message" role="status" aria-live="polite"></p>
                    <div class="config-actions"><button id="zhihu-login-submit" class="primary-button" type="submit">登录并保存</button><button id="zhihu-login-cancel" class="outline-button" type="button">取消</button></div>
                  </form>
                </div>
              </dialog>
            </section>
"""

知乎账号样式 = r"""
    .zhihu-account { max-width:100%; }
    #zhihu-profile-status:empty,#zhihu-account-status:empty { display:none; }
    @media(prefers-reduced-motion:reduce) { .zhihu-account .qq-reader-account { animation:none; transition:none; }.zhihu-account .qq-reader-account:hover { transform:none; } }
    .zhihu-login-form { display:grid; gap:14px; margin-top:18px; }
    .zhihu-login-form label { display:block; margin:10px 0 6px; color:var(--ink); font-size:13px; }
    .zhihu-login-form input { box-sizing:border-box; width:100%; min-width:0; min-height:44px; padding:10px 12px; border:1px solid var(--line); border-radius:8px; background:var(--panel); color:var(--ink); font:inherit; }
    .zhihu-login-form input:focus-visible { outline:2px solid var(--primary); outline-offset:2px; }
    .zhihu-code-row { display:flex; gap:10px; align-items:stretch; }
    .zhihu-code-row input { flex:1; }
    .zhihu-code-row button { flex:0 0 auto; }
    .zhihu-modal .qq-auth-tab,.zhihu-modal button,.zhihu-modal .config-actions button { min-height:44px; }
    .zhihu-modal .qq-reader-modal-close { width:44px; flex-basis:44px; }
    .zhihu-captcha-fields { min-width:0; margin:0; padding:14px; border:1px solid var(--line); border-radius:8px; }
    .zhihu-captcha-fields legend { padding:0 6px; color:var(--ink); font-weight:600; }
    .zhihu-captcha-image { display:block; box-sizing:border-box; max-width:100%; width:320px; height:120px; object-fit:contain; margin:10px 0; border:1px solid var(--line); border-radius:6px; background:var(--panel); }
    .zhihu-captcha-fields .config-actions { display:flex; flex-wrap:wrap; gap:10px; margin-top:12px; }
    .zhihu-captcha-fields .config-message { margin-bottom:0; overflow-wrap:anywhere; }
    .zhihu-modal [hidden] { display:none!important; }
    @media(max-width:380px) { .zhihu-code-row { flex-wrap:wrap; }.zhihu-code-row button { width:100%; } }
"""

知乎账号脚本 = r"""
      const zhihuState = {generation:0, request:0, abort:null, auth:null, loadedAppid:'', method:'sms', attempt:'', operation:'', operationAppid:'', identity:null, challenge:null, smsReady:false, pending:false, focus:null, detailFocus:null, detailMessage:'', reloginUid:''};
      const zhihuActive = () => Boolean(consoleAppid && activeView === 'bot' && !$('bot-panel-zhihu')?.hidden);
      const zhihuCurrent = (appid, scope, generation) => zhihuActive() && appid === consoleAppid && scope === consoleGeneration && generation === zhihuState.generation;
      const clearZhihuSecrets = () => { for (const id of ['zhihu-password','zhihu-code','zhihu-captcha-answer']) if ($(id)) $(id).value = ''; };
      const zhihuMessage = (text) => { if ($('zhihu-login-status')) $('zhihu-login-status').textContent = text; };
      const zhihuIdentity = () => ({method:zhihuState.method, username:$(zhihuState.method === 'sms' ? 'zhihu-phone' : 'zhihu-username').value.trim()});
      const zhihuSameIdentity = (identity) => { const current = zhihuIdentity(); return Boolean(identity && identity.method === current.method && identity.username === current.username); };
      const zhihuAttemptId = (value) => typeof value === 'string' && /^[A-Za-z0-9_-]{1,128}$/.test(value);
      const zhihuCaptchaImage = (value) => typeof value === 'string' && value.length <= 1400000 && /^data:image\/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/]+={0,2}$/.test(value) ? value : '';
      const renderZhihuCaptcha = () => {
        const challenge = zhihuState.challenge, visible = Boolean(challenge && !challenge.verified);
        $('zhihu-captcha-fields').hidden = !visible;
        const image = visible ? zhihuCaptchaImage(challenge.image) : '';
        const element = $('zhihu-captcha-image');
        if (image) {
          const context = zhihuContext();
          element.onerror = () => {
            if (!zhihuContextCurrent(context) || zhihuState.challenge !== challenge || challenge.image !== image || element.getAttribute('src') !== image) return;
            challenge.image = ''; $('zhihu-captcha-answer').value = ''; renderZhihuCaptcha();
            const message = '验证图片加载失败，请手动刷新图片后重试。';
            $('zhihu-captcha-status').textContent = message; zhihuMessage(message);
            focusZhihuField('zhihu-captcha-refresh', context);
          };
          if (element.getAttribute('src') !== image) element.src = image;
        } else { element.onerror = null; element.removeAttribute('src'); }
        element.hidden = !image; $('zhihu-captcha-empty').hidden = Boolean(image);
        $('zhihu-captcha-answer').disabled = zhihuState.pending || !visible || !image;
        $('zhihu-captcha-answer').required = false;
        $('zhihu-captcha-refresh').disabled = zhihuState.pending || !visible;
        $('zhihu-captcha-verify').disabled = zhihuState.pending || !visible || !image;
      };
      const clearZhihuCaptcha = () => {
        zhihuState.challenge = null; $('zhihu-captcha-answer').value = '';
        $('zhihu-captcha-answer').setAttribute('aria-invalid','false');
        $('zhihu-captcha-status').textContent = ''; renderZhihuCaptcha();
      };
      const zhihuLoginLabel = (auth) => auth.auth_status === 'valid' ? '已验证' : auth.auth_status === 'invalid' ? '已失效，请重新登录' : '待验证';
      const zhihuHasAccount = (auth = zhihuState.auth || {}) => auth.configured === true || (auth.configured !== false && Boolean(auth.logged_in === true || auth.uid));
      const zhihuEnabled = (auth = zhihuState.auth || {}) => zhihuHasAccount(auth) && auth.enabled !== false;
      const zhihuProfileDisplay = (auth) => {
        const raw = auth?.profile_display, available = Boolean(raw && typeof raw === 'object' && raw.available === true);
        const current = available && raw.is_current === true && auth.auth_status === 'valid';
        const isVip = available && typeof raw.is_vip === 'boolean' ? raw.is_vip : null;
        const type = available && Number.isInteger(raw.vip_type) && raw.vip_type >= 0 && raw.vip_type <= 2147483647 ? raw.vip_type : null;
        const expires = available && typeof raw.vip_expires_text === 'string' && raw.vip_expires_text.length <= 512 && raw.vip_expires_text.trim() ? raw.vip_expires_text : '';
        const checkedAt = available && Number.isInteger(raw.checked_at) && raw.checked_at > 0 && raw.checked_at <= 253402300799 ? raw.checked_at : 0;
        const typeLabel = type === 1 ? '普通会员' : type === 2 ? '超级会员' : '类型待确认';
        const status = isVip === true ? '已确认 VIP' : isVip === false ? '非会员' : '会员待确认';
        return {available,current,historical:available && !current,isVip,type,typeLabel,expires,checkedAt,status,label:isVip === true ? type === 1 || type === 2 ? typeLabel : 'VIP 会员（类型待确认）' : status};
      };
      const zhihuVipLabel = (auth) => { const profile = zhihuProfileDisplay(auth); return profile.status + (profile.historical ? '（上次查询）' : ''); };
      const zhihuProfileHint = (profile) => !profile.available ? '尚未取得账号资料，请点击“刷新资料”补齐头像和会员信息。' : profile.historical ? '会员资料为上次查询结果，尚未重新核验；请点击“刷新资料”确认当前状态。' : '会员资料已查询，资料时间见上方。';
      const zhihuChannelLabel = (auth) => zhihuEnabled(auth) && auth.is_vip === true && auth.auth_status === 'valid' ? '知乎 App（使用前复核）' : '知乎小说';
      const zhihuAvatarUrl = (value) => {
        if (typeof value !== 'string' || !value || value.length > 1024 || !/^[\x21-\x7e]+$/.test(value)) return '';
        return /^https:\/\/pic(?:[1-5]|x)\.zhimg\.com(?::443)?\/(?:[0-9]{1,4}\/)?(?:da8e974dc|(?:v2-)?[0-9a-f]{16,64})(?:_[A-Za-z0-9]{1,24})?\.(?:jpe?g|png|webp|gif)(?:\?source=[0-9a-f]{8})?$/i.test(value) ? value : '';
      };
      const zhihuAvatarHtml = (auth) => {
        const name = String(auth.username || '知乎账号').trim(), avatar = zhihuAvatarUrl(auth.avatar_url);
        return `<span class="qq-reader-avatar" aria-hidden="true"><span>${esc(Array.from(name)[0] || '知')}</span>${avatar ? `<img src="${esc(avatar)}" alt="" width="40" height="40" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>`;
      };
      const closeZhihuDetail = (restore = true) => {
        const dialog = $('zhihu-account-dialog'); if (dialog?.open) dialog.close();
        $('zhihu-account-open')?.setAttribute('aria-expanded', 'false');
        const focus = zhihuState.detailFocus; zhihuState.detailFocus = null; zhihuState.detailMessage = '';
        if (restore && zhihuActive()) (focus?.isConnected ? focus : $('zhihu-account-open'))?.focus({preventScroll:true});
      };
      const renderZhihuDetail = () => {
        const auth = zhihuState.auth || {}, detail = $('zhihu-account-detail');
        if (!detail) return;
        if (!zhihuHasAccount(auth) || !zhihuActive()) { closeZhihuDetail(false); detail.replaceChildren(); return; }
        const focusedId = detail.contains(document.activeElement) ? document.activeElement.id : '';
        const editable = auth.editable === true && !zhihuState.pending, profile = zhihuProfileDisplay(auth);
        detail.innerHTML = `<div class="qq-reader-detail-head">${zhihuAvatarHtml(auth)}<div class="qq-reader-detail-copy"><strong>${esc(auth.username || '知乎账号')}</strong><small>账号 ${esc(auth.user_id || auth.uid || '待确认')}</small></div><button id="zhihu-profile-refresh" class="outline-button" type="button" ${editable ? '' : 'disabled'}>${zhihuState.pending ? '正在更新…' : '刷新资料'}</button></div><dl class="qq-reader-profile"><div><dt>账号开关</dt><dd>${zhihuEnabled(auth) ? '已启用' : '已停用'}</dd></div><div><dt>登录状态</dt><dd>${esc(zhihuLoginLabel(auth))}</dd></div><div><dt>会员状态</dt><dd>${esc(zhihuVipLabel(auth))}</dd></div><div><dt>会员类型</dt><dd>${esc(profile.typeLabel)}</dd></div><div><dt>会员到期</dt><dd>${esc(profile.expires || '未返回')}</dd></div><div><dt>当前通道</dt><dd>${esc(zhihuChannelLabel(auth))}</dd></div><div><dt>资料时间</dt><dd>${esc(profile.checkedAt ? qqReaderDate(profile.checkedAt) : '未查询')}</dd></div></dl><p class="qq-reader-field-hint">${esc(zhihuProfileHint(profile))}</p><p id="zhihu-profile-status" class="config-message" role="status" aria-live="polite">${esc(zhihuState.detailMessage)}</p><div class="qq-auth-actions"><button id="zhihu-profile-login" class="primary-button" type="button" ${editable ? '' : 'disabled'}>重新登录</button><button id="zhihu-account-delete" class="qq-reader-delete" type="button" ${editable ? '' : 'disabled'}>删除账号</button></div>`;
        $('zhihu-profile-refresh')?.addEventListener('click', () => void mutateZhihu('refresh'));
        $('zhihu-profile-login')?.addEventListener('click', () => openZhihuLogin(true, $('zhihu-account-open')));
        $('zhihu-account-delete')?.addEventListener('click', async () => {
          if (!await confirmAccountDelete('知乎', '将清除当前机器人保存的知乎登录信息和资料，不会注销知乎账号。')) return;
          if (!$('zhihu-account-dialog')?.open || auth !== zhihuState.auth) return;
          await mutateZhihu('delete');
        });
        if (focusedId && $('zhihu-account-dialog')?.open && !$(focusedId)?.disabled) $(focusedId)?.focus({preventScroll:true});
      };
      const openZhihuDetail = (button) => {
        if (!zhihuActive() || !zhihuHasAccount() || zhihuState.pending) return;
        zhihuState.detailFocus = button; zhihuState.detailMessage = ''; renderZhihuDetail();
        const dialog = $('zhihu-account-dialog'); if (dialog && !dialog.open) dialog.showModal();
        button?.setAttribute('aria-expanded', 'true');
        $('zhihu-account-close')?.focus({preventScroll:true});
      };
      const renderZhihuAccount = (auth = zhihuState.auth || {}) => {
        const editable = auth.editable === true, configured = zhihuHasAccount(auth), enabled = zhihuEnabled(auth);
        const vip = zhihuProfileDisplay(auth), opened = $('zhihu-account-dialog')?.open === true;
        $('zhihu-summary').textContent = `${configured ? 1 : 0} 个账号 · ${enabled ? 1 : 0} 个启用`;
        $('zhihu-login-open').disabled = !editable || zhihuState.pending;
        $('zhihu-login-open').textContent = configured ? '重新登录' : '添加账号';
        const selected = enabled && auth.auth_status === 'valid';
        const label = !enabled ? '已停用' : auth.auth_status === 'invalid' ? '登录已失效' : selected ? '当前使用' : '已启用';
        $('zhihu-account').innerHTML = configured ? `<article class="qq-reader-account ${selected ? 'is-current' : ''} ${enabled ? '' : 'is-disabled'}"><div class="qq-reader-account-top"><span class="tag ${selected ? 'ok' : !enabled || auth.auth_status === 'invalid' ? 'off' : ''}">${esc(label)}</span><button id="zhihu-account-enable" class="switch qq-reader-account-switch ${enabled ? 'on' : ''}" type="button" aria-label="${enabled ? '停用' : '启用'}${esc(auth.username || '知乎账号')}" aria-pressed="${enabled}" ${editable && !zhihuState.pending ? '' : 'disabled'}><span></span></button></div><button id="zhihu-account-open" class="qq-reader-account-open" type="button" aria-haspopup="dialog" aria-controls="zhihu-account-dialog" aria-expanded="${opened}" ${zhihuState.pending ? 'disabled' : ''}>${zhihuAvatarHtml(auth)}<span><strong>${esc(auth.username || '知乎账号')}</strong><small>${esc(auth.user_id || auth.uid || '待确认')}</small></span><span class="qq-reader-arrow" aria-hidden="true">›</span></button><div class="qq-reader-account-vip"><span class="${vip.current && vip.isVip === true ? 'is-vip' : ''}">${esc(vip.label + (vip.historical ? '（上次查询）' : ''))}</span><small>到期 ${esc(vip.expires || '未返回')}</small>${auth.auth_status === 'invalid' && editable ? `<button id="zhihu-card-relogin" class="outline-button" type="button" ${zhihuState.pending ? 'disabled' : ''}>重新登录</button>` : ''}</div></article>` : '<div class="empty qq-reader-empty">还没有知乎账号，请添加账号。</div>';
        $('zhihu-account-open')?.addEventListener('click', (event) => openZhihuDetail(event.currentTarget));
        $('zhihu-account-enable')?.addEventListener('click', () => void mutateZhihu('enable', !enabled));
        $('zhihu-card-relogin')?.addEventListener('click', (event) => openZhihuLogin(true, event.currentTarget));
        if (opened || !configured) renderZhihuDetail();
      };
      const updateZhihuBusy = (busy) => {
        zhihuState.pending = busy; $('zhihu-login-form')?.setAttribute('aria-busy', String(busy));
        for (const id of ['zhihu-send-code','zhihu-login-submit','zhihu-method-sms','zhihu-method-password']) if ($(id)) $(id).disabled = busy;
        if ($('zhihu-login-submit')) $('zhihu-login-submit').textContent = busy ? '正在处理…' : '登录并保存';
        renderZhihuCaptcha(); renderZhihuAccount();
      };
      const cancelZhihuOperation = (keepalive = false) => {
        const operation = zhihuState.operation, attempt = zhihuState.attempt, appid = zhihuState.operationAppid;
        zhihuState.operation = ''; zhihuState.operationAppid = ''; zhihuState.attempt = ''; zhihuState.identity = null; zhihuState.smsReady = false; clearZhihuCaptcha();
        if (!operation || !appid) return;
        const body = JSON.stringify({operation_id:operation, attempt_id:attempt});
        if (keepalive) { const url = new URL('/api/zhihu-auth/login', location.origin); url.searchParams.set('appid', appid); void fetch(url, {method:'DELETE', body, credentials:'same-origin', keepalive:true, headers:{'Content-Type':'application/json'}}).catch(() => {}); }
        else void api('zhihu-auth/login', {method:'DELETE', body, botAppid:appid, scopeCleanup:true}).catch(() => {});
      };
      const invalidateZhihuIdentity = () => {
        ++zhihuState.generation; ++zhihuState.request; zhihuState.abort?.abort(); zhihuState.abort = null;
        cancelZhihuOperation(); clearZhihuSecrets(); updateZhihuBusy(false);
      };
      const setZhihuMethod = (method) => {
        if (zhihuState.method !== method) invalidateZhihuIdentity();
        zhihuState.method = method; clearZhihuSecrets();
        for (const name of ['sms','password']) { const active = name === method; $(`zhihu-${name}-fields`).hidden = !active; $(`zhihu-method-${name}`).setAttribute('aria-pressed', String(active)); $(`zhihu-method-${name}`).classList.toggle('active', active); }
        for (const id of ['zhihu-phone','zhihu-code']) { $(id).disabled = method !== 'sms'; $(id).required = method === 'sms'; }
        for (const id of ['zhihu-username','zhihu-password']) { $(id).disabled = method !== 'password'; $(id).required = method === 'password'; }
      };
      const closeZhihuLogin = (restore = true, keepalive = false) => {
        cancelZhihuOperation(keepalive); ++zhihuState.generation; ++zhihuState.request; zhihuState.abort?.abort(); zhihuState.abort = null;
        clearZhihuSecrets(); for (const id of ['zhihu-phone','zhihu-username']) if ($(id)) $(id).value = '';
        zhihuState.reloginUid = '';
        if ($('zhihu-relogin-target')) { $('zhihu-relogin-target').textContent = ''; $('zhihu-relogin-target').hidden = true; }
        const modal = $('zhihu-login-dialog'); if (modal?.open) modal.close(); zhihuMessage(''); updateZhihuBusy(false);
        const focus = zhihuState.focus; zhihuState.focus = null;
        if (restore && zhihuActive()) (focus?.isConnected ? focus : $('zhihu-account-open') || $('zhihu-login-open'))?.focus({preventScroll:true});
      };
      const openZhihuLogin = (relogin = false, trigger = $('zhihu-login-open')) => {
        if (!zhihuActive() || !zhihuState.auth?.editable || zhihuState.pending) return;
        const auth = zhihuState.auth || {}, uid = relogin && zhihuHasAccount(auth) && typeof auth.uid === 'string' ? auth.uid : '';
        if (relogin && !uid) { toast('账号身份未确认，请刷新后重试。'); return; }
        closeZhihuDetail(false); closeZhihuLogin(false);
        zhihuState.focus = trigger; zhihuState.reloginUid = uid; setZhihuMethod('sms'); zhihuMessage('');
        $('zhihu-login-title').textContent = uid ? '重新登录知乎账号' : '添加知乎账号';
        $('zhihu-relogin-target').hidden = !uid;
        $('zhihu-relogin-target').textContent = uid ? `请使用原账号登录 · ${auth.username || '知乎账号'}（${auth.user_id || uid}）` : '';
        $('zhihu-login-dialog').showModal(); $('zhihu-phone').focus();
      };
      const leaveZhihu = () => { closeZhihuDetail(false); closeZhihuLogin(false); zhihuState.auth = null; zhihuState.loadedAppid = ''; $('zhihu-account-detail')?.replaceChildren(); if ($('zhihu-account')) $('zhihu-account').replaceChildren(); if ($('zhihu-account-status')) $('zhihu-account-status').textContent = ''; if ($('zhihu-summary')) $('zhihu-summary').textContent = '选择知乎分区后读取账号。'; };
      const newZhihuOperation = () => {
        try {
          const bytes = new Uint8Array(16); crypto.getRandomValues(bytes);
          const operation = Array.from(bytes, (value) => value.toString(16).padStart(2, '0')).join('');
          cancelZhihuOperation(); zhihuState.operation = operation; zhihuState.operationAppid = consoleAppid; zhihuState.identity = zhihuIdentity();
          return operation;
        } catch (_) { zhihuMessage('当前浏览器无法准备登录，请更新浏览器后重试。'); return ''; }
      };
      const zhihuContext = (operation = zhihuState.operation) => ({appid:consoleAppid,scope:consoleGeneration,generation:zhihuState.generation,operation,attempt:zhihuState.attempt,identity:zhihuIdentity(),reloginUid:zhihuState.reloginUid});
      const zhihuContextCurrent = (context) => zhihuCurrent(context.appid,context.scope,context.generation) && context.operation === zhihuState.operation && context.attempt === zhihuState.attempt && context.reloginUid === zhihuState.reloginUid && zhihuSameIdentity(context.identity);
      const focusZhihuField = (id, context) => queueMicrotask(() => { if (zhihuContextCurrent(context) && $('zhihu-login-dialog').open && !zhihuState.pending) $(id)?.focus({preventScroll:true}); });
      const acceptZhihuCaptcha = (data, context, action, sameAttempt = false) => {
        if (!zhihuContextCurrent(context) || data?.captcha_required !== true || data.reason === 'captcha_not_required' || !zhihuAttemptId(data.attempt_id) || (sameAttempt && data.attempt_id !== context.attempt)) return false;
        zhihuState.attempt = data.attempt_id;
        if (!sameAttempt) zhihuState.smsReady = context.identity.method === 'sms' && action === 'login' && data.sms_sent === true;
        zhihuState.challenge = {method:context.identity.method,username:context.identity.username,action,operation:context.operation,attempt:data.attempt_id,verified:false,image:zhihuCaptchaImage(data.captcha_image)};
        $('zhihu-captcha-answer').value = ''; $('zhihu-captcha-answer').setAttribute('aria-invalid','false');
        const reason = data.ok === true ? 'captcha_response_invalid' : ['captcha_get_failed','captcha_unavailable','captcha_response_invalid','network_error','service_rejected','invalid_response','ticket_invalid','ticket_lack','rate_limited','verification_required'].includes(data.reason) ? data.reason : 'captcha_get_failed';
        const message = zhihuState.challenge.image ? '请输入图片中的文字，再点击验证。' : zhihuAuthErrorMessage({data:{reason}});
        $('zhihu-captcha-status').textContent = message;
        zhihuMessage(zhihuState.challenge.image ? '知乎要求先完成图形验证码；验证通过后，请再次提交原操作。' : message); renderZhihuCaptcha();
        focusZhihuField(zhihuState.challenge.image ? 'zhihu-captcha-answer' : 'zhihu-captcha-refresh', zhihuContext());
        return true;
      };
      const loadZhihuAccount = async () => {
        if (!zhihuActive() || zhihuState.pending || zhihuState.loadedAppid === consoleAppid) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = zhihuState.generation, request = ++zhihuState.request;
        try { const data = await api('zhihu-auth', {botAppid:appid}); if (!zhihuCurrent(appid,scope,generation) || request !== zhihuState.request) return; zhihuState.auth = data; zhihuState.loadedAppid = appid; renderZhihuAccount(data); }
        catch (_) { if (zhihuCurrent(appid,scope,generation) && request === zhihuState.request) $('zhihu-summary').textContent = '账号状态读取失败，请稍后重新进入知乎分区。'; }
      };
      const zhihuAuthErrorMessage = (error, sms = false) => {
        const messages = {
          session_required:'请先登录控制台。',stale_operation:'登录或机器人状态已变化，请重新操作。',
          invalid_input:'账号或操作参数无效，请检查后重试。',database_required:'数据库不可用，知乎账号未保存。',database_unavailable:'数据库不可用，知乎账号未保存。',
          captcha_required:'请先完成当前窗口中的图形验证码。',verification_required:'请按知乎官方要求完成安全验证后重试。',
          ticket_invalid:'本次登录的图形验证票据无效，请刷新验证图并手动验证',ticket_lack:'本次登录缺少图形验证票据，请获取验证图并手动验证',ticket_needed:'本次登录需要图形验证，请获取验证图并手动验证',
          captcha_invalid:'图形验证码错误或已过期，请刷新验证图后重试',captcha_unavailable:'验证图暂未取得，请手动刷新验证图后重试',
          captcha_response_invalid:'验证图返回格式异常，请手动刷新后重试',captcha_not_verified:'请先完成本次登录的图形验证，再手动重试',
          captcha_get_failed:'验证图获取失败，请手动刷新后重试。',captcha_session_unavailable:'知乎拒绝了本次请求，且同一会话未提供文字验证图；请稍后重新发起操作。',
          login_required:'知乎登录已失效，请重新登录。',access_token_expired:'知乎登录已失效，请重新登录。',credential_invalid:'知乎登录已失效，请重新登录。',
          sms_cooldown:'验证码发送间隔至少60秒，请稍后重试。',rate_limited:'知乎请求较多，请稍后重试。',
          session_initialization_failed:sms ? '登录初始化未完成，验证码尚未发送，请稍后重试。' : '登录初始化未完成，请稍后重试。',
          network_error:'连接知乎失败，操作结果未确认，请稍后重试。',service_rejected:'知乎暂未接受本次请求，请稍后重试。',
          invalid_response:'知乎返回格式异常，本次操作未完成。',save_conflict:'账号状态已更新，请刷新后重试。',
          attempt_expired:'验证码登录已过期，请重新发送。',not_logged_in:'请先登录知乎账号。',identity_mismatch:'账号身份未确认，请重新登录。',state_invalid:'账号状态无效，请重新登录。',
        };
        const reason = error?.data?.reason;
        return typeof reason === 'string' && Object.prototype.hasOwnProperty.call(messages, reason) ? messages[reason] : sms ? '验证码发送未完成，请稍后重试。' : '登录未完成，请稍后重试。';
      };
      const resetExpiredZhihuAttempt = (error) => {
        if (!['attempt_expired','captcha_session_unavailable'].includes(error?.data?.reason)) return false;
        invalidateZhihuIdentity(); zhihuMessage(zhihuAuthErrorMessage(error));
        return true;
      };
      const sendZhihuCode = async () => {
        if (!zhihuActive() || zhihuState.pending || !zhihuState.auth?.editable) return;
        const phone = $('zhihu-phone').value.trim(); if (!/^[0-9]{11}$/.test(phone)) { zhihuMessage('请输入国内 11 位手机号。'); $('zhihu-phone').focus(); return; }
        const challenge = zhihuState.challenge, reuse = challenge && challenge.action === 'sms' && zhihuSameIdentity(challenge) && challenge.operation === zhihuState.operation && challenge.attempt === zhihuState.attempt;
        if (reuse && !challenge.verified) { zhihuMessage('请先完成图形验证码，再发送短信验证码。'); focusZhihuField(challenge.image ? 'zhihu-captcha-answer' : 'zhihu-captcha-refresh', zhihuContext()); return; }
        const operation = reuse ? zhihuState.operation : newZhihuOperation(); if (!operation) return;
        const context = zhihuContext(operation), controller = new AbortController(); zhihuState.abort = controller; updateZhihuBusy(true); zhihuMessage('正在发送验证码，请勿重复点击。');
        const body = {phone,operation_id:operation}; if (reuse) body.attempt_id = context.attempt;
        if (context.reloginUid) body.relogin_uid = context.reloginUid;
        try {
          const data = await api('zhihu-auth/sms', {method:'POST',body:JSON.stringify(body),botAppid:context.appid,signal:controller.signal});
          if (!zhihuContextCurrent(context)) return;
          if (acceptZhihuCaptcha(data,context,'sms')) return;
          if (!zhihuAttemptId(data.attempt_id)) { zhihuMessage('验证码会话返回异常，请重新操作。'); return; }
          clearZhihuCaptcha(); zhihuState.attempt = data.attempt_id; zhihuState.smsReady = true;
          zhihuMessage('验证码已发送，请填写后登录。'); focusZhihuField('zhihu-code',zhihuContext());
        } catch (error) {
          if (zhihuContextCurrent(context) && error.name !== 'AbortError') {
            if (resetExpiredZhihuAttempt(error)) return;
            if (!acceptZhihuCaptcha(error.data,context,'sms')) zhihuMessage(zhihuAuthErrorMessage(error,true));
          }
        } finally { if (zhihuCurrent(context.appid,context.scope,context.generation) && operation === zhihuState.operation) { zhihuState.abort = null; updateZhihuBusy(false); } }
      };
      const submitZhihuLogin = async (event) => {
        event.preventDefault(); if (!zhihuActive() || zhihuState.pending || !zhihuState.auth?.editable) return;
        const method = zhihuState.method, username = method === 'sms' ? $('zhihu-phone').value.trim() : $('zhihu-username').value.trim();
        const password = method === 'password' ? $('zhihu-password').value : '', code = method === 'sms' ? $('zhihu-code').value.trim() : '';
        if (method === 'sms' && !zhihuState.smsReady) return zhihuMessage('请先完成发码操作，再填写短信验证码登录。');
        if (method === 'password' && (!username || !password)) { zhihuMessage('请输入账号和密码；安全验证后需重新输入密码。'); $('zhihu-password').focus(); return; }
        const challenge = zhihuState.challenge, reuse = challenge && challenge.action === 'login' && zhihuSameIdentity(challenge) && challenge.operation === zhihuState.operation && challenge.attempt === zhihuState.attempt;
        if (reuse && !challenge.verified) { clearZhihuSecrets(); zhihuMessage('请先完成图形验证码，再重新输入登录信息。'); focusZhihuField(challenge.image ? 'zhihu-captcha-answer' : 'zhihu-captcha-refresh',zhihuContext()); return; }
        const operation = method === 'password' && !reuse ? newZhihuOperation() : zhihuState.operation;
        if (!operation) { clearZhihuSecrets(); return; }
        const context = zhihuContext(operation), controller = new AbortController();
        clearZhihuSecrets(); zhihuState.abort = controller; updateZhihuBusy(true); zhihuMessage('正在登录并检查会员状态…');
        try {
          const body = {method,username,password,code,attempt_id:context.attempt,operation_id:operation};
          if (context.reloginUid) body.relogin_uid = context.reloginUid;
          const data = await api('zhihu-auth/login', {method:'POST',body:JSON.stringify(body),botAppid:context.appid,signal:controller.signal});
          if (!zhihuContextCurrent(context)) return;
          if (acceptZhihuCaptcha(data,context,'login')) return;
          zhihuState.auth = data; zhihuState.loadedAppid = context.appid; closeZhihuLogin(); renderZhihuAccount(data); toast(context.reloginUid ? '账号已重新登录' : data.is_vip === true ? '知乎 VIP 账号已保存' : '知乎账号已保存，继续使用原有流程');
        } catch (error) {
          if (zhihuContextCurrent(context) && error.name !== 'AbortError') {
            if (resetExpiredZhihuAttempt(error)) return;
            if (!acceptZhihuCaptcha(error.data,context,'login')) zhihuMessage(zhihuAuthErrorMessage(error));
          }
        } finally { if (zhihuCurrent(context.appid,context.scope,context.generation) && operation === zhihuState.operation) { zhihuState.abort = null; updateZhihuBusy(false); } }
      };
      const mutateZhihuCaptcha = async (verify = false) => {
        const challenge = zhihuState.challenge;
        if (!zhihuActive() || zhihuState.pending || !challenge || challenge.verified || !zhihuSameIdentity(challenge) || challenge.operation !== zhihuState.operation || challenge.attempt !== zhihuState.attempt) return;
        const input = $('zhihu-captcha-answer').value;
        if (verify && (!input.trim() || input.length > 128)) { $('zhihu-captcha-status').textContent = '请输入图片中的验证码。'; $('zhihu-captcha-answer').setAttribute('aria-invalid','true'); $('zhihu-captcha-answer').focus(); return; }
        const context = zhihuContext(), controller = new AbortController(), body = {attempt_id:context.attempt,operation_id:context.operation};
        if (verify) body.input_text = input;
        $('zhihu-captcha-answer').value = ''; $('zhihu-captcha-answer').setAttribute('aria-invalid','false');
        if (!verify) { challenge.verified = false; challenge.image = ''; }
        zhihuState.abort = controller; updateZhihuBusy(true); $('zhihu-captcha-status').textContent = verify ? '正在验证图形验证码…' : '正在刷新图片…';
        try {
          const data = await api(verify ? 'zhihu-auth/captcha/verify' : 'zhihu-auth/captcha', {method:'POST',body:JSON.stringify(body),botAppid:context.appid,signal:controller.signal});
          if (!zhihuContextCurrent(context) || data.attempt_id !== context.attempt || zhihuState.challenge !== challenge) return;
          if (verify && data.ok === true && data.verified === true) {
            challenge.verified = true; challenge.image = ''; renderZhihuCaptcha();
            zhihuMessage(challenge.action === 'sms' ? '图形验证通过。请等待发码间隔后，再次点击“发送验证码”。' : methodZhihuRetryMessage(challenge.method));
            focusZhihuField(challenge.action === 'sms' ? 'zhihu-send-code' : challenge.method === 'password' ? 'zhihu-password' : 'zhihu-code',context);
          } else if (verify) {
            $('zhihu-captcha-answer').setAttribute('aria-invalid','true'); $('zhihu-captcha-status').textContent = '图形验证码未通过，请重新输入或刷新图片。'; focusZhihuField('zhihu-captcha-answer',context);
          } else {
            challenge.image = data.ok === true && data.captcha_required === true ? zhihuCaptchaImage(data.captcha_image) : ''; renderZhihuCaptcha();
            const message = challenge.image ? '图片已刷新，请输入图中文字。' : zhihuAuthErrorMessage({data:{reason:'captcha_response_invalid'}});
            $('zhihu-captcha-status').textContent = message; if (!challenge.image) zhihuMessage(message);
            focusZhihuField(challenge.image ? 'zhihu-captcha-answer' : 'zhihu-captcha-refresh',context);
          }
        } catch (error) {
          if (zhihuContextCurrent(context) && zhihuState.challenge === challenge && error.name !== 'AbortError') {
            if (resetExpiredZhihuAttempt(error)) return;
            if (error?.data?.reason === 'captcha_not_required') { clearZhihuCaptcha(); zhihuMessage(zhihuAuthErrorMessage(error)); }
            else if (!acceptZhihuCaptcha(error.data,context,challenge.action,true)) $('zhihu-captcha-status').textContent = zhihuAuthErrorMessage(error);
          }
        } finally { if (zhihuCurrent(context.appid,context.scope,context.generation) && context.operation === zhihuState.operation) { zhihuState.abort = null; updateZhihuBusy(false); } }
      };
      const methodZhihuRetryMessage = (method) => method === 'password' ? '图形验证通过。请重新输入密码，再次点击“登录并保存”。' : '图形验证通过。请重新输入短信验证码，再次点击“登录并保存”。';
      const mutateZhihu = async (action, enabled) => {
        if (!zhihuActive() || zhihuState.pending || !zhihuState.auth?.editable) return;
        if (action === 'enable' && (typeof enabled !== 'boolean' || !zhihuHasAccount())) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = zhihuState.generation;
        const detailOpened = $('zhihu-account-dialog')?.open === true;
        const detailFocusedId = detailOpened ? document.activeElement?.id : '';
        const focusedId = document.activeElement?.id;
        ++zhihuState.request;
        zhihuState.detailMessage = ''; $('zhihu-account-status').textContent = ''; updateZhihuBusy(true);
        try {
          const body = action === 'delete' ? {revision:zhihuState.auth.revision} : action === 'enable' ? {enabled} : {};
          const data = await api(action === 'refresh' ? 'zhihu-auth/refresh' : 'zhihu-auth', {method:action === 'delete' ? 'DELETE' : action === 'enable' ? 'PATCH' : 'POST',body:JSON.stringify(body),botAppid:appid});
          if (!zhihuCurrent(appid,scope,generation)) return;
          zhihuState.auth = data; renderZhihuAccount(data);
          toast(action === 'delete' ? '知乎账号已删除' : action === 'enable' ? enabled ? '账号已启用' : '账号已停用' : '账号资料和会员状态已更新');
        }
        catch (error) {
          if (!zhihuCurrent(appid,scope,generation) || error.name === 'AbortError') return;
          if (error.status === 401) { showAuthError(error); return; }
          const reason = error.data?.reason;
          let message = error.data?.error || (action === 'delete' ? '未能确认删除结果，请重新打开知乎分区核对。' : '账号操作未完成，请重新查询。');
          if (action === 'delete' && (reason === 'save_conflict' || !error.status || error.status >= 500)) {
            // 只读取当前账号。响应丢失时不得重复发送删除请求。
            zhihuState.loadedAppid = '';
            try {
              const latest = await api('zhihu-auth', {botAppid:appid});
              if (!zhihuCurrent(appid,scope,generation)) return;
              zhihuState.auth = latest; zhihuState.loadedAppid = appid;
              message = !zhihuHasAccount(latest) ? '当前机器人已没有知乎账号。'
                : reason === 'save_conflict' ? '账号已变化，请核对当前账号后重新确认。' : '当前仍有知乎账号，请核对后再操作。';
            } catch (_) { message = '暂时无法核对删除结果，请重新打开知乎分区查看。'; }
          }
          if (!zhihuCurrent(appid,scope,generation)) return;
          zhihuState.detailMessage = message; $('zhihu-account-status').textContent = message;
        }
        finally {
          if (zhihuCurrent(appid,scope,generation)) {
            updateZhihuBusy(false);
            if (detailOpened) {
              const target = $('zhihu-account-dialog')?.open ? $(detailFocusedId) : $(zhihuHasAccount() ? 'zhihu-account-open' : 'zhihu-login-open');
              if (target?.isConnected && !target.disabled) target.focus({preventScroll:true});
            } else if (focusedId && $(focusedId)?.isConnected && !$(focusedId).disabled) $(focusedId).focus({preventScroll:true});
          }
        }
      };
      $('zhihu-login-open')?.addEventListener('click', (event) => openZhihuLogin(zhihuHasAccount(), event.currentTarget));
      $('zhihu-account-close')?.addEventListener('click', () => closeZhihuDetail());
      $('zhihu-account-dialog')?.addEventListener('cancel', (event) => { event.preventDefault(); closeZhihuDetail(); });
      $('zhihu-login-close')?.addEventListener('click', () => closeZhihuLogin()); $('zhihu-login-cancel')?.addEventListener('click', () => closeZhihuLogin());
      $('zhihu-login-dialog')?.addEventListener('cancel', (event) => { event.preventDefault(); closeZhihuLogin(); });
      $('zhihu-send-code')?.addEventListener('click', sendZhihuCode); $('zhihu-login-form')?.addEventListener('submit', submitZhihuLogin);
      for (const method of ['sms','password']) $(`zhihu-method-${method}`)?.addEventListener('click', () => { setZhihuMethod(method); zhihuMessage(''); });
      for (const id of ['zhihu-phone','zhihu-username']) $(id)?.addEventListener('input', () => {
        if (zhihuState.identity && !zhihuSameIdentity(zhihuState.identity)) { invalidateZhihuIdentity(); zhihuMessage(zhihuState.method === 'sms' ? '手机号已变更，请重新发送验证码。' : '账号已变更，请重新登录。'); }
      });
      $('zhihu-captcha-refresh')?.addEventListener('click', () => void mutateZhihuCaptcha(false));
      $('zhihu-captcha-verify')?.addEventListener('click', () => void mutateZhihuCaptcha(true));
      $('zhihu-captcha-answer')?.addEventListener('input', () => $('zhihu-captcha-answer').setAttribute('aria-invalid','false'));
      $('zhihu-captcha-answer')?.addEventListener('keydown', (event) => { if (event.key === 'Enter') { event.preventDefault(); event.stopPropagation(); void mutateZhihuCaptcha(true); } });
      const syncZhihuTab = () => { if (zhihuActive()) void loadZhihuAccount(); else leaveZhihu(); };
      botTabs?.addEventListener('click', () => queueMicrotask(syncZhihuTab)); botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) queueMicrotask(syncZhihuTab); });
      window.addEventListener('pagehide', () => { closeZhihuDetail(false); closeZhihuLogin(false,true); });
      document.addEventListener('visibilitychange', () => { if (document.hidden) clearZhihuSecrets(); });

"""
