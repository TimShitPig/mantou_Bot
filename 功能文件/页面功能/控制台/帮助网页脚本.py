"""馒头控制台的浏览器交互脚本。"""

控制台脚本 = r"""
    (() => {
      const initialParams = new URLSearchParams(location.search);
      const pageOrigin = window.__MANTOU_PAGE_ORIGIN__ || new URL(location.href).origin;
      if (initialParams.has('token')) { initialParams.delete('token'); const cleanQuery = initialParams.toString(); history.replaceState({}, '', `${location.pathname}${cleanQuery ? `?${cleanQuery}` : ''}${location.hash}`); }
      const $ = (id) => document.getElementById(id);
      const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
      const readThemePreference = () => {
        const bridgeStored = window.__MANTOU_THEME_PREFERENCE__;
        if (bridgeStored === 'dark' || bridgeStored === 'light') return bridgeStored;
        return window.__MANTOU_HOST_THEME__ === 'dark' ? 'dark' : 'light';
      };
      let themeSaveQueue = Promise.resolve();
      const saveThemePreference = (theme) => {
        window.__MANTOU_THEME_PREFERENCE__ = theme;
        if (typeof window.__MANTOU_SAVE_THEME__ === 'function') {
          themeSaveQueue = themeSaveQueue.catch(() => {}).then(() => window.__MANTOU_SAVE_THEME__(theme)).catch(() => {});
        }
      };
      const updateThemeMeta = (theme) => { const meta = document.querySelector('meta[name="theme-color"]'); const color = theme === 'dark' ? '#0d1528' : '#f2f6fd'; if (meta && meta.getAttribute('content') !== color) meta.setAttribute('content', color); };
      const updateThemeControl = (theme) => {
        const dark = theme === 'dark';
        const label = dark ? '切换到浅色模式' : '切换到深色模式';
        const toggle = $('theme-toggle');
        if (!toggle) return;
        toggle.setAttribute('aria-pressed', String(dark));
        toggle.setAttribute('aria-label', label);
        toggle.title = label;
      };
      const commitTheme = (next) => {
        const root = document.documentElement;
        if (root.dataset.theme !== next) root.dataset.theme = next;
        updateThemeMeta(next);
      };
      let requestedTheme = readThemePreference();
      let themeTransition = null;
      let themeGeneration = 0;
      let themeFrame = 0;
      const themeMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)');
      const clearThemeUpdate = () => {
        if (themeFrame) cancelAnimationFrame(themeFrame);
        themeFrame = 0;
        document.documentElement.classList.remove('theme-updating');
      };
      const finishThemeUpdate = () => {
        if (themeFrame) cancelAnimationFrame(themeFrame);
        if (document.hidden) { clearThemeUpdate(); return; }
        themeFrame = requestAnimationFrame(() => { themeFrame = requestAnimationFrame(clearThemeUpdate); });
      };
      const animateTheme = () => {
        if (themeTransition) return;
        const root = document.documentElement;
        if (root.dataset.theme === requestedTheme) { finishThemeUpdate(); return; }
        if (themeFrame) cancelAnimationFrame(themeFrame);
        themeFrame = 0;
        root.classList.add('theme-updating');
        if (document.hidden || themeMotion?.matches || typeof document.startViewTransition !== 'function') {
          commitTheme(requestedTheme);
          finishThemeUpdate();
          return;
        }
        const generation = ++themeGeneration;
        let transition;
        try {
          transition = document.startViewTransition(() => {
            // 快照准备期间的新点击合并到本次；旧回调不得覆盖取消后的主题。
            if (generation === themeGeneration) commitTheme(requestedTheme);
          });
        } catch (_) {
          commitTheme(requestedTheme);
          finishThemeUpdate();
          return;
        }
        themeTransition = transition;
        // 截图不可用或页面隐藏会拒绝 ready；finished 仍负责收尾。
        transition.ready.catch(() => {});
        transition.updateCallbackDone.catch(() => {});
        transition.finished.then(() => {
          if (themeTransition !== transition || generation !== themeGeneration) return;
          themeTransition = null;
          // 动画中只记最后一次意图，完成后最多衔接一次反向渐变。
          animateTheme();
        }, () => {
          if (themeTransition !== transition || generation !== themeGeneration) return;
          themeTransition = null;
          commitTheme(requestedTheme);
          finishThemeUpdate();
        });
      };
      const stopThemeUpdate = () => {
        ++themeGeneration;
        const previous = themeTransition;
        themeTransition = null;
        previous?.skipTransition();
        document.documentElement.classList.add('theme-updating');
        commitTheme(requestedTheme);
        finishThemeUpdate();
      };
      const applyTheme = (preference = readThemePreference(), persist = true) => {
        const next = preference === 'dark' ? 'dark' : 'light';
        requestedTheme = next;
        if (document.documentElement.dataset.themePreference !== next) document.documentElement.dataset.themePreference = next;
        updateThemeControl(next);
        if (persist) saveThemePreference(next);
        if (!persist) { commitTheme(next); clearThemeUpdate(); return; }
        if (document.hidden || themeMotion?.matches) { stopThemeUpdate(); return; }
        animateTheme();
      };
      window.addEventListener('mantou-host-theme-change', () => applyTheme(readThemePreference(), false));
      document.addEventListener('visibilitychange', () => { if (document.hidden) stopThemeUpdate(); });
      window.addEventListener('pagehide', stopThemeUpdate);
      themeMotion?.addEventListener?.('change', (event) => { if (event.matches) stopThemeUpdate(); });
      applyTheme(readThemePreference(), false);
      $('theme-toggle')?.addEventListener('click', () => { window.__MANTOU_THEME_OVERRIDE__ = true; applyTheme(requestedTheme === 'dark' ? 'light' : 'dark'); });
      const views = {
        dashboard: ['工作台总览', '查看共用的业务设置和服务器状态'],
        bot: ['机器人与账号', '所有机器人共用账号和设置，聊天记录分开保存'],
        novels: ['小说服务', '小说总开关、平台开关和测试模式对所有机器人生效'],
        pans: ['网盘与分享', '所有机器人共用网盘开关、账号、默认网盘和上传目录'],
        runtime: ['运行状态', '服务器资源每秒刷新，数据库与网盘状态每 30 秒刷新'],
        help: ['帮助指令', '查询找书、下载、群聊和管理指令'],
         settings: ['系统设置', '查看 MySQL 状态并编辑连接参数'],
        messages: ['消息记录', '查看群聊和私聊消息，回复、发送和撤回消息'],
      };
      let snapshot = null;
      let activeView = null;
      let consoleAppid = '';
      let consoleGeneration = 0;
      let consoleEntering = false;
      const consoleRequests = new Set();
      const botStorageKey = (key) => `${key}:${consoleAppid}`;
      const botApiUrl = (path, appid = consoleAppid) => {
        const raw = String(path || '');
        const isTutorial = raw.startsWith('/tutorial-images/');
        const url = new URL(isTutorial ? raw : `/api/${raw}`, pageOrigin);
        if (!isTutorial && appid) url.searchParams.set('appid', String(appid));
        const isMedia = isTutorial || url.pathname === '/api/message/media'
          || url.pathname.startsWith('/api/message/local-media/');
        if (!isMedia) return url.pathname + url.search;
        const base = String(window.__MANTOU_MEDIA_BASE__ || '').trim();
        const token = String(window.__MANTOU_MEDIA_TOKEN__ || '').trim();
        const mediaUrl = new URL(url.pathname + url.search, base || pageOrigin);
        if (!isTutorial && token) mediaUrl.searchParams.set('view_token', token);
        return mediaUrl.href;
      };
      let activePanTab = null;
      let activePanObject = null;
      let quarkWebScanId = '';
      let quarkWebScanTimer = null;
      let quarkWebScanGeneration = 0;
      let toastTimer = null;
      const databaseTestState = {generation:0, abort:null};
      const msgClearState = {generation:0, previewAbort:null, token:'', target:null, expiresAt:0, expiryTimer:null, previewing:false};
      const msgClearInFlight = new Set();
      const msgHistoryClearBoundaries = new Map();
      let msgLinkGeneration = 0;
      const msgModalIds = ['msg-link-modal', 'msg-raw-modal', 'msg-remark-modal', 'msg-mute-modal', 'msg-clear-modal', 'msg-kick-modal', 'msg-group-announces', 'msg-lightbox'];
      let resolveMsgKick = null;
      const msgModalFocus = new Map();
      let msgModalOverflow = null;
      const activeMsgModal = () => msgModalIds.map($).findLast((node) => node && !node.hidden);
      const modalFocusable = (node) => [...node.querySelectorAll('button,input,select,textarea,a[href],[tabindex]')].filter((item) => !item.disabled && item.tabIndex >= 0 && item.getClientRects().length);
      const msgFocusReturnTarget = (node = document.activeElement) => node?.closest?.('#msg-head-menu-panel') ? $('msg-head-menu-toggle') : node;
      const compactMessageViewport = window.matchMedia('(max-width:760px)');
      const adminChip = $('admin-chip'), adminPopover = $('admin-popover'), adminRoster = $('admin-roster');
      const closeAdminPopover = () => {
        if (adminPopover.hidden) return;
        adminChip.setAttribute('aria-expanded', 'false');
        adminPopover.hidden = true;
      };
      const renderAdminProfile = (auth) => {
        const name = String(auth.username || '管理员');
        const first = Array.from(name.trim())[0] || '管';
        const initial = /^[a-z]$/.test(first) ? first.toUpperCase() : first;
        $('admin-name').textContent = $('admin-popover-name').textContent = name;
        $('admin-avatar').textContent = $('admin-profile-avatar').textContent = initial;
        $('admin-popover-role').textContent = auth.role || '控制台管理员';
        adminChip.title = $('admin-popover-name').title = name;
        adminChip.setAttribute('aria-label', '账号菜单，' + name);
      };
      const closeMsgHeadMenu = (restoreFocus = false) => {
        const panel = $('msg-head-menu-panel');
        if (!panel || panel.hidden) return;
        const hadFocus = panel.contains(document.activeElement);
        panel.hidden = true;
        $('msg-head-menu-toggle')?.setAttribute('aria-expanded', 'false');
        if (restoreFocus && hadFocus) $('msg-head-menu-toggle')?.focus({preventScroll:true});
      };
      const syncMsgHeadAction = (group) => {
        const toggle = $('msg-head-menu-toggle');
        toggle.setAttribute('aria-controls', group ? 'msg-group-settings' : 'msg-head-menu-panel');
        if (group) toggle.setAttribute('aria-haspopup', 'dialog');
        else toggle.removeAttribute('aria-haspopup');
        toggle.title = group ? '群聊设置' : '会话操作';
        toggle.setAttribute('aria-label', toggle.title);
      };
      const openMsgHeadMenu = (focus = '') => {
        if (activeView !== 'messages') return;
        closeAdminPopover();
        if (msgState.chatId && msgState.chatType === 'group' && !msgState.chatRemoved) {
          if ($('msg-group-settings').hidden) void openGroupSettings();
          else closeGroupSettings();
          return;
        }
        const panel = $('msg-head-menu-panel');
        if (!panel) return;
        panel.hidden = false;
        $('msg-head-menu-toggle')?.setAttribute('aria-expanded', 'true');
        const controls = modalFocusable(panel);
        if (focus) (focus === 'last' ? controls.at(-1) : controls[0])?.focus({preventScroll:true});
      };



      // 整列只展开一次。同一个入口内移动鼠标时不重算尺寸或更新 DOM。
      const dock = $('console-dock');
      const dockRail = dock.closest('.topbar');
      const dockLinks = [...dock.querySelectorAll('a[data-view]')];
      let dockActive = null;
      const highlightDock = link => {
        if (link === dockActive) return;
        dockActive = link;
        const index = dockLinks.indexOf(link);
        dockLinks.forEach((item,i) => {
          item.classList.toggle('is-nearest', i === index);
          item.classList.toggle('is-neighbor', index >= 0 && Math.abs(i - index) === 1);
        });
      };
      const resetDock = () => {
        dockRail.classList.remove('rail-open');
        highlightDock(null);
      };
      const expandDock = target => {
        if (compactMessageViewport.matches || dock.hidden) return;
        dockRail.classList.add('rail-open');
        highlightDock(target.closest('a[data-view]'));
      };
      dockRail.addEventListener('pointerover', event => {
        if (event.pointerType !== 'touch') expandDock(event.target);
      });
      dockRail.addEventListener('pointerleave', () => {
        if (adminPopover.hidden) resetDock();
      });
      dockRail.addEventListener('focusin', event => {
        if (event.target.matches(':focus-visible')) expandDock(event.target);
      });
      dockRail.addEventListener('focusout', event => {
        if (!dockRail.contains(event.relatedTarget) && !dockRail.matches(':hover')) resetDock();
      });
      dockRail.addEventListener('pointercancel', resetDock);
      window.addEventListener('blur', resetDock);
      window.addEventListener('resize', resetDock);
      document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && adminPopover.hidden) resetDock();
      });

      // 窄屏保留四个常用入口，更多菜单复用桌面链接。
      const menuButton = $('studio-menu');
      const closeMobileMenu = (restoreFocus = false) => {
        if (menuButton.getAttribute('aria-expanded') !== 'true') return;
        menuButton.setAttribute('aria-expanded', 'false');
        if (restoreFocus) menuButton.focus({preventScroll:true});
      };
      menuButton.addEventListener('click', () => {
        closeAdminPopover(); closeMsgHeadMenu();
        const open = menuButton.getAttribute('aria-expanded') !== 'true';
        menuButton.setAttribute('aria-expanded', String(open));
      });
      compactMessageViewport.addEventListener?.('change', () => closeMobileMenu());
      document.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape' || menuButton.getAttribute('aria-expanded') !== 'true') return;
        event.preventDefault();
        closeMobileMenu(true);
      });
      document.addEventListener('click', (event) => {
        if (!$('console-dock').contains(event.target)) closeMobileMenu();
      }, true);
      document.addEventListener('focusin', (event) => {
        if (!menuButton.contains(event.target) && !$('studio-more').contains(event.target)) closeMobileMenu();
      });
      const setMessagesWorkspace = (enabled) => {
        const active = document.body.classList.contains('messages-workspace');
        if (active === enabled) return;
        closeMsgHeadMenu(); closeAdminPopover();
        document.body.classList.toggle('messages-workspace', enabled);
      };
      const setMsgModal = (id, open, restoreFocus = true) => {
        const node = $(id);
        if (id === 'msg-clear-modal' && !open) { invalidateMsgClearPreview(); msgClearState.target = null; }
        if (!node || node.hidden === !open) return;
        if (open) {
          closeMsgHeadMenu(true); closeAdminPopover();
          msgModalFocus.set(id, msgFocusReturnTarget());
          if (!activeMsgModal()) { msgModalOverflow = document.body.style.overflow; document.body.style.overflow = 'hidden'; }
          node.hidden = false;
          const preferred = id === 'msg-remark-modal' ? $('msg-remark-name')
            : id === 'msg-group-announces' ? $('msg-group-announces-close') : modalFocusable(node)[0];
          (preferred || node).focus({preventScroll:true});
        } else {
          node.hidden = true;
          if (id === 'msg-kick-modal') {
            resolveMsgKick?.(false);
            resolveMsgKick = null;
            $('msg-kick-question').textContent = '';
            $('msg-kick-blacklist').hidden = true;
          }
          if (id === 'msg-link-modal') {
            ++msgLinkGeneration;
            $('msg-link-url').value = '';
            $('msg-link-host').textContent = '';
            $('msg-link-status').textContent = '';
            $('msg-link-copy').disabled = false;
          }
          if (id === 'msg-lightbox') $('msg-lightbox-img').removeAttribute('src');
          if (id === 'msg-group-announces') {
            groupSettingsState.announcementSession = null;
            syncGroupAnnouncementCards(false);
            $('msg-group-announces-list').replaceChildren();
            $('msg-announces-name').textContent = '';
          }
          if (!activeMsgModal() && msgModalOverflow !== null) { document.body.style.overflow = msgModalOverflow; msgModalOverflow = null; }
          const previous = msgModalFocus.get(id); msgModalFocus.delete(id);
          if (restoreFocus && previous?.isConnected && !previous.disabled && previous.getClientRects().length) previous.focus({preventScroll:true});
          else if (restoreFocus && id === 'msg-group-announces') $('msg-head-menu-toggle').focus({preventScroll:true});
        }
      };
      msgModalIds.forEach((id) => { const node = $(id); if (node) { node.tabIndex = -1; document.body.appendChild(node); } });
      document.addEventListener('keydown', (event) => {
        const node = activeMsgModal();
        if (!node) return;
        if (event.key === 'Escape') {
          event.preventDefault(); event.stopImmediatePropagation();
          if (node.id !== 'msg-remark-modal' || !groupSettingsState.mutating) setMsgModal(node.id, false);
          return;
        }
        if (event.key !== 'Tab') return;
        const nodes = modalFocusable(node), first = nodes[0], last = nodes[nodes.length - 1];
        if (!nodes.length) { event.preventDefault(); node.focus(); }
        else if (event.shiftKey && (document.activeElement === first || !node.contains(document.activeElement))) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && (document.activeElement === last || !node.contains(document.activeElement))) { event.preventDefault(); first.focus(); }
        event.stopImmediatePropagation();
      }, true);
      document.addEventListener('focusin', (event) => { const node = activeMsgModal(); if (node && !node.contains(event.target)) (modalFocusable(node)[0] || node).focus({preventScroll:true}); });
      const showNotice = (message) => { const node = $('notice'); node.textContent = message; node.classList.toggle('show', Boolean(message)); };
      const toast = (message, duration = 2200) => {
        if (message === '机器人已切换') return;
        const node = $('toast');
        // 原生 dialog 位于浏览器顶层；提示跟随当前对话框，关闭后回到页面。
        const host = document.querySelector('dialog[open]') || document.body;
        if (node.parentElement !== host) host.appendChild(node);
        node.textContent = message; node.classList.add('show'); clearTimeout(toastTimer);
        toastTimer = setTimeout(() => { node.classList.remove('show'); if (node.parentElement !== document.body) document.body.appendChild(node); }, duration);
      };
      // AstrBot 的内嵌页面可能禁用 window.confirm，使用页面自身的顶层对话框。
      const confirmAccountDelete = (platform, message) => new Promise((resolve) => {
        if ($('account-delete-dialog') || !consoleAppid) return resolve(false);
        const appid = consoleAppid, generation = consoleGeneration, view = activeView;
        const dialog = document.createElement('dialog');
        dialog.id = 'account-delete-dialog'; dialog.className = 'qq-reader-modal';
        dialog.setAttribute('aria-labelledby', 'account-delete-title');
        dialog.setAttribute('aria-describedby', 'account-delete-message');
        dialog.innerHTML = `<header class="qq-reader-modal-head"><h3 id="account-delete-title">删除${esc(platform)}账号？</h3></header>
          <div class="qq-reader-modal-body qq-reader-detail"><div id="account-delete-message">${esc(message)}</div>
            <div class="qq-auth-actions"><button type="button" class="outline-button" id="account-delete-cancel" autofocus>取消</button>
              <button type="button" class="qq-reader-delete" id="account-delete-confirm">确认删除</button></div></div>`;
        document.body.append(dialog);
        const finish = (confirmed) => {
          dialog.onclose = null;
          dialog.close(); dialog.remove();
          resolve(confirmed && appid === consoleAppid && generation === consoleGeneration && view === activeView);
        };
        $('account-delete-cancel').onclick = () => finish(false);
        $('account-delete-confirm').onclick = () => finish(true);
        dialog.oncancel = (event) => { event.preventDefault(); finish(false); };
        dialog.onclose = () => finish(false);
        dialog.showModal();
      });
      window.addEventListener('pagehide', () => $('account-delete-dialog')?.close());
      const api = async (path, options = {}) => {
        let requestStarted = false;
        const markRequestState = (error, started) => {
          if (error && (typeof error === 'object' || typeof error === 'function')) {
            try { error.requestStarted = started; if (error.requestStarted === started) return error; } catch (_) {}
            const tagged = new Error(String(error.message || '请求失败'));
            tagged.name = String(error.name || 'Error');
            tagged.requestStarted = started;
            if (Number.isInteger(error.status)) tagged.status = error.status;
            if (error.data && typeof error.data === 'object') tagged.data = error.data;
            return tagged;
          }
          return error;
        };
        const {botAppid, scopeCleanup, ...fetchOptions} = options;
        const requestOptions = { cache:'no-store', credentials:'same-origin', ...fetchOptions };
        const url = new URL(`/api/${path}`, pageOrigin);
        const endpoint = url.pathname.slice('/api/'.length);
        const scoped = !['bot-profile','login','logout'].includes(endpoint);
        const requestGeneration = consoleGeneration;
        const requestAppid = String(botAppid || consoleAppid || '').trim();
        // 清理旧机器人的扫码会话也固定原 AppID，不借用切换后的账号。
        const cleanup = scopeCleanup === true && requestOptions.method === 'DELETE';
        if (scoped) {
          if (!/^\d{4,32}$/.test(requestAppid)) throw markRequestState(new Error('请先选择机器人'), false);
          if ((url.searchParams.has('appid') && url.searchParams.get('appid') !== requestAppid)
            || (!cleanup && requestAppid !== consoleAppid)) throw markRequestState(new DOMException('机器人已切换', 'AbortError'), false);
          url.searchParams.set('appid', requestAppid);
        }
        const scopedMessage = endpoint.startsWith('message/') && endpoint !== 'message/layout'
          && !['GET','HEAD'].includes(String(requestOptions.method || 'GET').toUpperCase());
        if (scopedMessage) {
          const form = requestOptions.body instanceof FormData;
          let payload;
          try { payload = form ? requestOptions.body : JSON.parse(requestOptions.body || '{}'); }
          catch (error) { throw markRequestState(error, false); }
          const read = (key) => form ? payload.get(key) : payload[key];
          const write = (key, value) => { if (form) payload.set(key, value); else payload[key] = value; };
          const appid = String(read('appid') || requestAppid).trim();
          if (appid !== requestAppid) throw markRequestState(new DOMException('机器人已切换', 'AbortError'), false);
          write('appid', appid);
          if (read('chat_id') && !read('chat_type')) {
            const chat = msgState.chats.find((item) => item.chat_id === String(read('chat_id')) && item.appid === appid);
            write('chat_type', path.startsWith('message/group') ? 'group' : (String(read('chat_id')) === msgState.chatId ? msgState.chatType : chat?.chat_type || 'group'));
          }
          requestOptions.body = form ? payload : JSON.stringify(payload);
        }
        const requestHeaders = {...(options.headers || {})};
        if (!(requestOptions.body instanceof FormData) && !Object.keys(requestHeaders).some((key) => key.toLowerCase() === 'content-type')) requestHeaders['Content-Type'] = 'application/json';
        requestOptions.headers = requestHeaders;
        const controller = scoped && !cleanup ? new AbortController() : null;
        const cancel = () => controller?.abort();
        if (controller) {
          if (fetchOptions.signal?.aborted) controller.abort();
          else fetchOptions.signal?.addEventListener('abort', cancel, {once:true});
          requestOptions.signal = controller.signal;
          consoleRequests.add(controller);
        }
        try {
          requestStarted = true;
          const readMessages = endpoint === 'message/chats' || endpoint === 'message/history';
          const request = readMessages && typeof window.__MANTOU_MESSAGE_JSON__ === 'function'
            ? window.__MANTOU_MESSAGE_JSON__ : window.fetch;
          const response = await request(url.pathname + url.search, requestOptions);
          const data = await response.json().catch(() => ({ok:false,error:'服务器返回格式错误'}));
          if (scoped && !cleanup && (requestGeneration !== consoleGeneration || requestAppid !== consoleAppid)) throw new DOMException('机器人已切换', 'AbortError');
          if (scoped && data.appid && String(data.appid) !== requestAppid) throw new Error('机器人资料不匹配，请重新进入');
          if (!response.ok || !data.ok) { const error = new Error(data.message || data.error || '请求失败'); error.status = response.status; error.data = data; throw error; }
          return data;
        } catch (error) {
          if (scoped && !cleanup && (requestGeneration !== consoleGeneration || requestAppid !== consoleAppid)) {
            throw markRequestState(new DOMException('机器人已切换', 'AbortError'), requestStarted);
          }
          throw markRequestState(error, requestStarted);
        } finally {
          if (controller) consoleRequests.delete(controller);
          fetchOptions.signal?.removeEventListener('abort', cancel);
        }
      };
      const stopQuarkWebScan = async () => {
        const appid = consoleAppid;
        const scopeGeneration = consoleGeneration;
        const scanId = quarkWebScanId;
        quarkWebScanId = '';
        quarkWebScanGeneration += 1;
        clearTimeout(quarkWebScanTimer);
        quarkWebScanTimer = null;
        if (appid) {
          const path = `pan-accounts/${encodeURIComponent('夸克')}/scan${scanId ? '/' + encodeURIComponent(scanId) : ''}`;
          try { await api(path, {method:'DELETE', botAppid:appid, scopeCleanup:true}); } catch (_) {}
        }
        if (scopeGeneration !== consoleGeneration) return;
        const card = document.querySelector(`[data-pan-card="${CSS.escape('夸克')}"]`);
        const image = card?.querySelector('[data-quark-scan-image]');
        if (image) { image.removeAttribute('src'); image.hidden = true; }
        const status = card?.querySelector('[data-quark-scan-status]');
        if (status) status.textContent = '获取二维码后使用夸克 App 扫描。';
        const cancel = card?.querySelector('[data-quark-scan-cancel]');
        if (cancel) cancel.hidden = true;
        const start = card?.querySelector('[data-quark-scan-start]');
        if (start) { start.disabled = false; start.textContent = '获取二维码'; }
      };
      window.addEventListener('pagehide', () => {
        if (!consoleAppid) return;
        const path = `pan-accounts/${encodeURIComponent('夸克')}/scan${quarkWebScanId ? '/' + encodeURIComponent(quarkWebScanId) : ''}`;
        fetch(botApiUrl(path), {method:'DELETE', credentials:'same-origin', keepalive:true}).catch(() => {});
      });
      const viewFromUrl = () => { const current = new URLSearchParams(location.search).get('view'); return views[current] ? current : 'dashboard'; };
      const setView = (view, push = true, resetScroll = (view !== activeView)) => {
        if (!consoleAppid || consoleEntering) return;
        const next = views[view] ? view : 'dashboard';
        if (groupSettingsState.mutating && next !== activeView) return toast('正在更新本群设置，请稍候');
        if (next !== 'messages' && activeView === 'messages') { hideMsgCtx(); msgModalIds.forEach((id) => setMsgModal(id, false, false)); closeMsgLightbox(); closeComposerMentionPicker(); closeGroupSettings(true); closeGroupRail(); stopMsgGroupSnapshots(); }
        if (push || next !== activeView) closeMobileMenu($('studio-more').contains(document.activeElement));
        const previousView = activeView;
        if (next !== 'novels') cancelNovelDrag();
        if (next !== previousView) { closeMsgHeadMenu(); closeAdminPopover(); clearSavedCredential(); }
        setMessagesWorkspace(next === 'messages');
        if (previousView === 'pans' && next !== 'pans') void stopQuarkWebScan();
        if (previousView === 'bot' && next !== 'bot') { closeRobotDialog(); clearShaoniandreamLogin(); leaveQQReader(); leaveJinjiang(); leaveSTV(); leaveZhihu(); leaveQidian(); stopZLibraryAccount(); }
        activeView = next;
        if (next === 'bot') { void loadZLibraryAccount(); syncJinjiangTab(); syncSTVTab(); syncZhihuTab(); syncQidianTab(); }
        if (push) { const nextParams = new URLSearchParams(location.search); nextParams.set('view', next); nextParams.set('appid', consoleAppid); history.pushState({view:next,appid:consoleAppid}, '', `${location.pathname}?${nextParams.toString()}`); }
        const meta = views[next];
        $('page-title').textContent = meta[0]; $('page-subtitle').textContent = meta[1];
        document.querySelectorAll('[data-page]').forEach((node) => { node.hidden = node.dataset.page !== next; });
        syncRuntimePolling();
        dockLinks.forEach(node => {
          const active = node.dataset.view === next;
          node.classList.toggle('active', active);
          node.setAttribute('aria-current', active ? 'page' : 'false');
        });
        // 快捷入口、浏览器前进后退也要在短侧栏中露出当前页。
        if (!compactMessageViewport.matches && previousView !== next && dock.scrollHeight > dock.clientHeight) {
          dock.querySelector('[aria-current="page"]')?.scrollIntoView({block:'nearest'});
        }
        $('page-eyebrow').textContent = `${window.msgBotProfile?.username || '机器人'} / ${next === 'dashboard' ? '管理台' : '功能页面'}`;
        if (next !== 'messages' && previousView === 'messages') setMsgMobileChatOpen(false);
        if (next === 'messages') {
          connectMsgEvents(); syncGroupRail();
          if (previousView !== 'messages') {
            // 离开消息页期间可能错过另一浏览器的清理广播；重新进入时使用新的服务端快照。
            msgState.historyCache.clear(); msgState.realtimeChats.clear();
            dropMsgListBase();
            msgState.chatListTopPending = true;
            const chatList = $('msg-chats');
            if (chatList) chatList.scrollTop = 0;
            // 首次进入已经加载列表和当前历史，避免轮询器在五秒内重复校准。
            msgLastPollAt = Date.now();
            void loadMsgChats();
          }
          if (previousView !== 'messages' && msgState.chatId) {
            msgState.initialScrollChatId = msgState.chatId;
            msgState.bottomFollowPaused = false;
            void loadMsgHistory(false, false, true, true);
          }
        }
        else if (previousView === 'messages' || msgState.eventSource || msgState.eventSocket || msgState.eventReconnect) closeMsgEvents();
        syncMsgNewMessagesDisplay();
        if (resetScroll) {
          const scrollContainer = document.querySelector('.main');
          if (scrollContainer) scrollContainer.scrollTop = 0;
          window.scrollTo({top:0, behavior:'auto'});
        }
        if (next === 'pans') void refreshQuarkProfilesSilently();
        if (next === 'bot' && previousView !== 'bot' && qqReader.auth) void loadQQReaderAccounts().catch((error) => { if (error.status === 401) showAuthError(error); });
      };

      const novelArt = new Map([
        ['QQ阅读','shelf-icon shelf-qq'],['盐言','shelf-icon shelf-zhihu'],['晋江','shelf-icon shelf-jinjiang'],
        ['ZLibrary','shelf-icon shelf-zlibrary'],['起点','shelf-icon shelf-qidian'],['STV','shelf-icon shelf-stv'],
        ['少年梦','shelf-icon shelf-dream']
      ]);
      for (const [sheet, names] of [
        ['a', ['番茄','七猫','书旗','追书','QQ浏览器','得间','点众','塔读','百度','小米','宜搜','米读']],
        ['b', ['猫眼','酷我','酷匠','连城','西瓜免费小说','疯读','菠萝包','话本','疯狂追书','梧桐','书耽']]
      ]) {
        names.forEach((name,i) => novelArt.set(name, `novel-symbol symbol-${sheet} col-${i % 4} row-${Math.floor(i / 4)}`));
      }
      const categoryOrder = ['basic_settings', 'help_web_settings'];
      const safeFieldValue = (field) => {
        if (field.kind === 'admin_list') return Array.isArray(field.value) ? field.value.join('\n') : '';
        if (field.kind === 'boolean') return Boolean(field.value);
        return field.secret ? '' : String(field.value ?? '');
      };
      let savedCredentialView = null;
      let readerApiKeyGeneration = 0;
      const configSaves = new WeakSet();
      const shaoniandreamLoginState = {generation:0, abort:null, busy:false};
      const clearShaoniandreamLogin = () => {
        const state = shaoniandreamLoginState;
        state.generation += 1; state.abort?.abort(); state.abort = null; state.busy = false;
        document.querySelectorAll('[data-shaoniandream-phone], [data-shaoniandream-password]').forEach((input) => { input.value = ''; input.disabled = false; });
        document.querySelectorAll('[data-shaoniandream-submit]').forEach((button) => { button.disabled = false; button.textContent = '登录并保存'; });
        document.querySelectorAll('[data-shaoniandream-message]').forEach((message) => { message.textContent = ''; message.className = 'config-message'; });
      };
      const renderShaoniandreamLogin = (editable, configured = false) => editable ? `
        <details class="shaoniandream-login" data-shaoniandream-login open>
          <summary>手机号登录</summary>
          <div class="shaoniandream-session-status"><span class="shaoniandream-status ${configured ? 'configured' : ''}" data-shaoniandream-status>${configured ? '已保存会话' : '未保存会话'}</span><small>会话是否有效以实际请求为准</small></div>
          <p class="shaoniandream-login-hint">使用少年梦 App 账号登录。成功后会自动保存会话，密码不会保存。</p>
          <div class="config-fields">
            <div class="config-field"><label for="shaoniandream-phone">手机号</label><input id="shaoniandream-phone" data-shaoniandream-phone type="tel" inputmode="numeric" maxlength="11" autocomplete="off" placeholder="请输入手机号"></div>
            <div class="config-field"><label for="shaoniandream-password">密码</label><input id="shaoniandream-password" data-shaoniandream-password type="password" autocomplete="off" placeholder="请输入少年梦 App 密码"></div>
          </div>
          <div class="config-actions"><button class="primary-button" type="button" data-shaoniandream-submit>登录并保存</button><span class="config-message" data-shaoniandream-message role="status" aria-live="polite"></span></div>
        </details>` : '';
      const submitShaoniandreamLogin = async (panel) => {
        const state = shaoniandreamLoginState;
        const phoneInput = panel.querySelector('[data-shaoniandream-phone]');
        const passwordInput = panel.querySelector('[data-shaoniandream-password]');
        const button = panel.querySelector('[data-shaoniandream-submit]');
        const message = panel.querySelector('[data-shaoniandream-message]');
        if (state.busy || !button || button.disabled || !panel.isConnected || !panel.open || activeView !== 'bot' || $('config')?.hidden || !consoleAppid) return;
        const phone = phoneInput.value.trim(), password = passwordInput.value;
        if (!/^1\d{10}$/.test(phone)) { message.textContent = '请输入正确的手机号'; message.className = 'config-message error'; return; }
        if (!password) { message.textContent = '请输入密码'; message.className = 'config-message error'; return; }
        const generation = ++state.generation, scope = consoleGeneration, appid = consoleAppid;
        const controller = new AbortController(); state.abort = controller; state.busy = true;
        button.disabled = true; button.textContent = '登录中…'; phoneInput.disabled = true; passwordInput.disabled = true;
        passwordInput.value = ''; message.textContent = ''; message.className = 'config-message';
        const isCurrent = () => generation === state.generation && scope === consoleGeneration && appid === consoleAppid && activeView === 'bot' && !$('config')?.hidden && panel.isConnected && panel.open;
        try {
          await api('shaoniandream/login', {method:'POST', body:JSON.stringify({phone, password}), botAppid:appid, signal:controller.signal});
          if (!isCurrent()) return;
          phoneInput.value = ''; passwordInput.value = '';
          const field = snapshot?.config?.fields?.find((item) => item.key === 'shaoniandream_session');
          if (field) field.configured = true;
          const badge = document.querySelector('.entry-dream .entry-copy small');
          if (badge) { badge.textContent = '已保存会话'; badge.title = badge.textContent; }
          const savedInput = $('cfg-shaoniandream_session');
          if (savedInput) { savedInput.value = ''; savedInput.placeholder = '粘贴包含 id 和 logintoken 的 JSON'; }
          const status = panel.querySelector('[data-shaoniandream-status]');
          if (status) { status.textContent = '已保存会话'; status.className = 'shaoniandream-status configured'; }
          message.textContent = '登录成功，所有机器人均可使用'; message.className = 'config-message ok';
        } catch (error) {
          if (!isCurrent()) return;
          if (error.status === 401) showAuthError(error);
          message.textContent = '登录失败，请稍后重试'; message.className = 'config-message error';
        } finally {
          if (generation === state.generation) { state.abort = null; state.busy = false; }
          if (isCurrent()) { button.disabled = false; button.textContent = '登录并保存'; phoneInput.disabled = false; passwordInput.disabled = false; passwordInput.value = ''; }
        }
      };
      const bindShaoniandreamLogin = (editor) => {
        const panel = editor.querySelector('[data-shaoniandream-login]');
        if (!panel) return;
        panel.querySelector('[data-shaoniandream-submit]').addEventListener('click', () => void submitShaoniandreamLogin(panel));
        panel.addEventListener('toggle', () => { if (!panel.open) clearShaoniandreamLogin(); });
        panel.querySelectorAll('[data-shaoniandream-phone], [data-shaoniandream-password]').forEach((input) => input.addEventListener('keydown', (event) => { if (event.key === 'Enter') { event.preventDefault(); void submitShaoniandreamLogin(panel); } }));
      };
      window.addEventListener('pagehide', clearShaoniandreamLogin);

      const updateCredentialToggle = (button, visible) => {
        button.textContent = visible ? '隐藏' : '显示';
        button.setAttribute('aria-label', (visible ? '隐藏' : '显示') + button.dataset.configSecretLabel);
        button.setAttribute('aria-pressed', String(visible));
      };

      const updatePasswordToggle = (button, input, saved) => {
        button.disabled = !saved && (input.disabled || !input.value);
        updateCredentialToggle(button, input.type === 'text' || Boolean(saved && !saved.hidden));
      };

      const clearSavedCredential = () => {
        ++readerApiKeyGeneration;
        document.querySelectorAll('[data-api-key-created]').forEach((input) => { input.value = ''; });
        document.querySelectorAll('[data-api-key-result]').forEach((node) => { node.hidden = true; });
        if (!savedCredentialView) return;
        const {input, request, placeholder, reset} = savedCredentialView;
        savedCredentialView = null;
        request.abort();
        input.value = '';
        input.placeholder = placeholder;
        reset();
      };

      const showSavedCredential = async (button, input, payload, reset) => {
        const request = new AbortController();
        const current = {button, input, request, placeholder:input.placeholder, reset};
        savedCredentialView = current;
        input.placeholder = '正在读取…';
        updateCredentialToggle(button, true);
        try {
          const body = JSON.stringify(payload);
          const data = await api('config/saved-password', {method:'POST', body, signal:request.signal});
          if (savedCredentialView !== current) return;
          if (typeof data.value !== 'string' || !data.value) throw new Error('没有已保存的值');
          input.value = data.value;
          input.placeholder = '';
        } catch (error) {
          if (savedCredentialView !== current) return;
          clearSavedCredential();
          if (error.status === 401) showAuthError(error);
          else if (error.name !== 'AbortError') toast(error.message || '无法查看已保存的值，请重试');
        }
      };
      const toggleConfigPassword = (button, input, saved) => {
        const wasOpen = savedCredentialView?.button === button;
        clearSavedCredential();
        if (wasOpen) return;
        if (input.value && !input.disabled) {
          input.type = input.type === 'text' ? 'password' : 'text';
          updatePasswordToggle(button, input, saved);
          return;
        }
        if (!saved) return;
        input.type = 'password';
        input.hidden = true;
        saved.hidden = false;
        void showSavedCredential(button, saved, {field:input.dataset.configField}, () => {
          saved.hidden = true;
          input.hidden = false;
          updatePasswordToggle(button, input, saved);
        });
      };
      document.addEventListener('visibilitychange', () => { if (document.hidden) clearSavedCredential(); });
      window.addEventListener('pagehide', clearSavedCredential);
      const botTabs = document.querySelector('.studio-bot-tabs');
      botTabs?.addEventListener('click', clearSavedCredential);
      botTabs?.addEventListener('click', clearShaoniandreamLogin);
      botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) clearShaoniandreamLogin(); });
      botTabs?.addEventListener('keydown', (event) => {
        if (['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) clearSavedCredential();
      });

      const adminListValues = (value) => [...new Set(String(value || '').split(/[\s,，]+/).filter(Boolean))];
      const renderAdminListField = (field, editable) => {
        const inputId = `cfg-${field.key}`;
        const values = adminListValues(safeFieldValue(field));
        return `<div class="config-field full admin-list-editor" data-admin-list-editor>
          <div class="admin-list-heading">
            <label for="${inputId}-draft">${esc(field.label || field.key)}</label>
            <span class="admin-list-count" data-admin-list-count>${values.length} 位管理员</span>
          </div>
          <textarea id="${inputId}" class="admin-list-value" data-config-field="${esc(field.key)}" hidden ${editable ? '' : 'disabled'}>${esc(values.join('\n'))}</textarea>
          <ul class="admin-list-roster" data-admin-list-roster aria-label="已添加的管理员"></ul>
          <div class="admin-list-add">
            <input id="${inputId}-draft" data-admin-draft type="text" autocomplete="off" spellcheck="false" aria-describedby="${inputId}-hint" placeholder="输入 QQ 号或 OpenID" ${editable ? '' : 'disabled'}>
            <button class="outline-button" data-admin-add type="button" ${editable ? '' : 'disabled'}>添加管理员</button>
          </div>
          <small id="${inputId}-hint">支持批量粘贴，用空格、逗号或换行分隔。保存配置后生效。</small>
          <small class="admin-list-feedback" data-admin-feedback role="status" aria-live="polite"></small>
        </div>`;
      };
      const bindAdminListEditor = (node, editable) => {
        node.querySelectorAll('[data-admin-list-editor]').forEach((editor) => {
          const value = editor.querySelector('[data-config-field]');
          const roster = editor.querySelector('[data-admin-list-roster]');
          const draft = editor.querySelector('[data-admin-draft]');
          const feedback = editor.querySelector('[data-admin-feedback]');
          const setFeedback = (text, error = false) => { feedback.textContent = text; feedback.classList.toggle('is-error', error); };
          const update = (values) => {
            value.value = values.join('\n');
            editor.querySelector('[data-admin-list-count]').textContent = `${values.length} 位管理员`;
            roster.innerHTML = values.length ? values.map((item, index) => `<li class="admin-list-item"><span class="admin-list-member" aria-hidden="true"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 7 0 0 1 16 0"/></svg></span><code>${esc(item)}</code><button class="admin-list-remove" type="button" data-admin-remove="${index}" aria-label="移除管理员 ${esc(item)}" ${editable ? '' : 'disabled'} title="移除管理员"><svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M3 3l10 10M13 3 3 13"/></svg></button></li>`).join('') : '<li class="admin-list-empty">尚未添加管理员</li>';
          };
          update(adminListValues(value.value));
          const add = () => {
            if (!editable) return;
            const entries = adminListValues(draft.value), existing = adminListValues(value.value);
            if (!entries.length) { setFeedback('请先填写 QQ 号或 OpenID。', true); draft.focus(); return; }
            if (entries.some((entry) => entry.length > 128)) { setFeedback('单个管理员标识最多 128 个字符。', true); draft.focus(); return; }
            const merged = [...new Set([...existing, ...entries])];
            if (merged.length > 200) { setFeedback('最多添加 200 位管理员。', true); draft.focus(); return; }
            update(merged);
            setFeedback(merged.length === existing.length ? '这些管理员已在名单中。' : `已添加 ${merged.length - existing.length} 位，保存后生效。`);
            draft.value = ''; draft.focus();
          };
          editor.querySelector('[data-admin-add]').addEventListener('click', add);
          draft.addEventListener('keydown', (event) => { if (event.key === 'Enter' && !event.isComposing && event.keyCode !== 229) { event.preventDefault(); add(); } });
          draft.addEventListener('paste', (event) => {
            const text = event.clipboardData?.getData('text');
            if (!text || !/[\r\n]/.test(text)) return;
            event.preventDefault();
            draft.setRangeText(text.replace(/[\r\n]+/g, ' '), draft.selectionStart, draft.selectionEnd, 'end');
          });
          roster.addEventListener('click', (event) => {
            const button = event.target.closest('[data-admin-remove]');
            if (!button || !editable) return;
            const entries = adminListValues(value.value), index = Number(button.dataset.adminRemove);
            if (!Number.isInteger(index) || index < 0 || index >= entries.length) return;
            entries.splice(index, 1); update(entries);
            setFeedback('已移除，保存后生效。');
            const next = roster.querySelectorAll('[data-admin-remove]');
            (next[Math.min(index, next.length - 1)] || draft).focus();
          });
        });
      };

      const readerApiDialog = $('reader-api-dialog');
      const closeReaderApiDialog = () => {
        if (!readerApiDialog.open) return;
        clearSavedCredential();
        const toggle = $('cfg-qq_reader_api_enabled'), keys = $('cfg-qq_reader_api_keys');
        if (toggle) toggle.checked = toggle.defaultChecked;
        if (keys) keys.value = '';
        readerApiDialog.querySelectorAll('details').forEach(el => { el.open = false; });
        readerApiDialog.querySelectorAll('.config-message').forEach(el => { el.textContent = ''; });
        if ($('toast')?.parentElement === readerApiDialog) document.body.appendChild($('toast'));
        readerApiDialog.close();
      };
      $('reader-api-open').addEventListener('click', () => {
        if (!readerApiDialog.open) {
          readerApiDialog.showModal();
          $('qq-reader-api-config-editor').scrollTop = 0;
        }
      });
      $('reader-api-close').addEventListener('click', closeReaderApiDialog);
      readerApiDialog.addEventListener('cancel', event => { event.preventDefault(); closeReaderApiDialog(); });
      readerApiDialog.addEventListener('click', event => {
        if (event.target !== readerApiDialog) return;
        const box = readerApiDialog.getBoundingClientRect();
        if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) closeReaderApiDialog();
      });
      const readerApiKeyRows = (keys, editable) => keys.length
        ? keys.map((item) => `<li class="qq-api-key-row">
            <span class="key-label">Key 标识</span><code>${esc(item.id)}</code>
            <button class="qq-api-revoke" type="button" data-api-key-delete="${esc(item.id)}" aria-label="撤销 Key ${esc(item.id)}" ${editable ? '' : 'disabled'}>撤销</button>
          </li>`).join('')
        : '<li class="qq-api-empty"><span class="book-pet pet-11" aria-hidden="true"></span>暂无 Key。生成并保存好新 Key，开启接口后即可使用。</li>';

      const renderReaderApiConfig = (fields, editable) => {
        const enabled = fields.find((field) => field.key === 'qq_reader_api_enabled');
        const keyField = fields.find((field) => field.key === 'qq_reader_api_keys');
        const keys = Array.isArray(keyField?.keys) ? keyField.keys : [];
        $('reader-api-status').textContent = enabled ? (enabled.value ? '已开启' : '已关闭') : '';
        $('reader-api-status').classList.toggle('enabled', Boolean(enabled?.value));
        return `<section class="qq-api-card" data-config-category="qq_reader_api_settings">
          <header class="qq-api-header">
            <div>
              <h4>接口访问</h4>
              <p>凭 API Key 下载整本 TXT 或读取章节 JSON，无需 AppID。</p>
            </div>
            <label class="qq-api-toggle">
              <span>开启接口</span>
              <input id="cfg-qq_reader_api_enabled" type="checkbox" role="switch" aria-label="开启 QQ 阅读开放接口" data-config-field="qq_reader_api_enabled" ${enabled?.value ? 'checked' : ''} ${editable && enabled ? '' : 'disabled'}>
              <span class="qq-api-toggle-track" aria-hidden="true"></span>
            </label>
          </header>
          <div class="qq-api-keys" data-api-key-manager>
            <div class="qq-api-toolbar">
              <div><h4>API Key</h4><small data-api-key-summary>已配置 ${keys.length} 个 Key</small></div>
              <button class="outline-button" type="button" data-api-key-generate ${editable && keyField ? '' : 'disabled'}>生成 Key</button>
            </div>
            <div class="qq-api-created" data-api-key-result hidden role="status" aria-live="polite">
              <strong>新 Key 已生成</strong><p>仅显示这一次，请复制保存。</p>
              <div class="qq-api-copy">
                <input type="text" data-api-key-created readonly autocomplete="off" aria-label="本次新生成的 API Key">
                <button type="button" class="outline-button" data-api-key-copy>复制</button>
              </div>
            </div>
            <ul class="qq-api-key-list" data-api-key-list aria-label="已配置的 API Key 标识">${readerApiKeyRows(keys, editable)}</ul>
            <span class="config-message" data-api-key-message role="status" aria-live="polite"></span>
            <details class="qq-api-import">
              <summary>批量替换 Key</summary>
              <div>
                <label for="cfg-qq_reader_api_keys">每行一个 Key，保存后替换全部。留空保留原列表。</label>
                <textarea id="cfg-qq_reader_api_keys" rows="3" data-config-field="qq_reader_api_keys" data-config-secret autocomplete="off" spellcheck="false" ${editable && keyField ? '' : 'disabled'} placeholder="粘贴要保留的全部 Key"></textarea>
              </div>
            </details>
          </div>
          <footer class="qq-api-footer">
            <small>修改开关或批量替换后请保存。</small>
            <div>
              <span class="config-message" data-config-message role="status" aria-live="polite"></span>
              <button class="primary-button" type="button" data-config-save ${editable ? '' : 'disabled'}>保存设置</button>
            </div>
          </footer>
        </section>`;
      };

      const clearRobotDialog = (dialog) => {
        if (dialog.contains(savedCredentialView?.input)) clearSavedCredential();
        clearShaoniandreamLogin();
        if ($('toast')?.parentElement === dialog) document.body.appendChild($('toast'));
      };
      const closeRobotDialog = () => {
        const dialog = $('robot-settings-dialog');
        if (!dialog) return;
        clearRobotDialog(dialog);
        dialog.close();
        dialog.remove();
      };
      const renderConfigEditor = (targetId, fields, editable, filter) => {
        const node = $(targetId);
        if (!node) return;
        if (targetId === 'basic-config-editor') closeRobotDialog();
        if (savedCredentialView && node.contains(savedCredentialView.input)) clearSavedCredential();
        const selected = (fields || []).filter((field) => {
          if (filter && !filter(field)) return false;
          return true;
        });
        const groups = [];
        categoryOrder.forEach((category) => {
          const groupFields = selected.filter((field) => field.category === category);
          if (groupFields.length) groups.push([category, groupFields]);
        });
        selected.filter((field) => !categoryOrder.includes(field.category)).forEach((field) => {
          let group = groups.find((item) => item[0] === field.category);
          if (!group) { group = [field.category, []]; groups.push(group); }
          group[1].push(field);
        });
        if (!groups.length) { node.innerHTML = '<div class="empty">暂无可编辑配置</div>'; return; }
        const renderField = (field) => {
          const inputId = `cfg-${field.key}`;
          const label = esc(field.label || field.key) + (field.scope ? `<span class="config-scope-label">所有机器人共用</span>` : '');
          const hint = field.secret ? (field.configured ? '已配置，留空表示不修改' : (field.hint || '敏感值只写入，不在页面回显')) : String(field.hint || '');
          if (field.key === 'shaoniandream_session') return `<details class="shaoniandream-import"><summary>高级选项 · 导入已有会话 JSON</summary><p>使用手机号登录时无需导入。</p><div class="config-field"><label for="${inputId}">${label}</label><input id="${inputId}" type="password" data-config-field="shaoniandream_session" data-config-secret autocomplete="off" spellcheck="false" ${editable ? '' : 'disabled'} value="" placeholder="粘贴包含 id 和 logintoken 的 JSON"><small>留空保留原会话，导入后请点击“保存导入会话”。</small></div></details>`;
          if (field.kind === 'admin_list') return renderAdminListField(field, editable);
          if (field.kind === 'boolean') return `<div class="config-field"><label for="${inputId}">${label}</label><select id="${inputId}" data-config-field="${esc(field.key)}" ${editable ? '' : 'disabled'}><option value="false" ${field.value ? '' : 'selected'}>关闭</option><option value="true" ${field.value ? 'selected' : ''}>开启</option></select><small>${esc(hint)}</small></div>`;
          if (field.kind === 'select') {
            const rawOptions = field.options || field.choices || [];
            const options = Array.isArray(rawOptions) ? rawOptions : Object.entries(rawOptions).map(([value, label]) => ({value, label}));
            return `<div class="config-field"><label for="${inputId}">${label}</label><select id="${inputId}" data-config-field="${esc(field.key)}" ${editable ? '' : 'disabled'}>${options.map((option) => { const value = typeof option === 'object' && option !== null ? option.value : option; const text = typeof option === 'object' && option !== null ? option.label ?? value : option; return `<option value="${esc(value)}" ${String(value) === String(field.value ?? '') ? 'selected' : ''}>${esc(text)}</option>`; }).join('')}</select><small>${esc(hint)}</small></div>`;
          }
          const type = field.secret ? 'password' : (field.kind === 'number' ? 'number' : 'text');
          const placeholder = field.placeholder || (field.secret && field.configured ? '填写新密码可替换' : (field.secret ? '留空不修改' : ''));
          const revealableField = ['help_web_admin_password', 'database_password', 'zlibrary_mail_api_key'].includes(field.key);
          const fieldLabel = esc(field.label || field.key);
          const secretAttr = field.secret ? ' data-config-secret autocomplete="new-password"' : '';
          const input = `<input id="${inputId}" type="${type}" data-config-field="${esc(field.key)}"${secretAttr} ${editable ? '' : 'disabled'} value="${esc(safeFieldValue(field))}" placeholder="${esc(placeholder)}">`;
          const savedValueId = `saved-${inputId}`;
          const canReveal = revealableField && field.configured;
          // 已保存的值仅使用同位置的只读输入，不参与配置提交或连接测试。
          const savedValue = canReveal ? `<input id="${savedValueId}" class="config-saved-value" type="text" readonly hidden autocomplete="off" aria-label="${fieldLabel}（已保存）">` : '';
          const controls = canReveal ? `${inputId} ${savedValueId}` : inputId;
          const toggle = revealableField ? `<button class="config-secret-toggle" type="button" data-config-secret-toggle="${inputId}" data-config-secret-label="${fieldLabel}" ${canReveal ? '' : 'disabled'} aria-controls="${controls}" aria-label="显示${fieldLabel}" aria-pressed="false">显示</button>` : '';
          return `<div class="config-field"><label for="${inputId}">${label}</label><div class="config-input-wrap">${input}${savedValue}${toggle}</div><small>${esc(hint)}</small></div>`;
        };
        if (targetId === 'basic-config-editor') {
          renderRobotArchive(node, selected, editable, renderField, renderShaoniandreamLogin,
            (dialog) => bindConfigEditor(dialog, editable), esc, clearRobotDialog);
          return;
        }
        if (targetId === 'qq-reader-api-config-editor') {
          node.innerHTML = renderReaderApiConfig(selected, editable);
          bindConfigEditor(node, editable);
          return;
        }
        const content = groups.map(([category, groupFields]) => `<section class="config-group" data-config-category="${esc(category)}"><h3>${esc(groupFields[0].category_name || category)}</h3><div class="config-fields">${groupFields.map(renderField).join('')}</div></section>`).join('');
        node.innerHTML = content + `<div class="config-actions"><button class="primary-button" type="button" data-config-save ${editable ? '' : 'disabled'}>${targetId === 'zlibrary-registration-config-editor' ? '保存注册设置' : '保存配置'}</button>${targetId === 'database-config-editor' ? `<button class="outline-button" type="button" data-database-test ${editable ? '' : 'disabled'}>测试当前连接</button>` : ''}<span class="config-message" data-config-message role="status" aria-live="polite"></span></div>${targetId === 'database-config-editor' ? '<div class="database-test-result" data-database-test-result role="status" aria-live="polite" hidden></div>' : ''}`;
        bindConfigEditor(node, editable);
      };
      const bindConfigEditor = (node, editable) => {
        const targetId = node.id;
        bindAdminListEditor(node, editable);
        bindShaoniandreamLogin(node);
        if (targetId === 'database-config-editor') 整理数据库连接表单(node);
        node.querySelectorAll('[data-api-key-generate], [data-api-key-delete]').forEach((button) => {
          button.addEventListener('click', () => manageReaderApiKey(node, button));
        });
        node.querySelectorAll('[data-api-key-copy]').forEach((button) => button.addEventListener('click', async () => {
          const input = button.closest('[data-api-key-result]')?.querySelector('[data-api-key-created]');
          if (!input?.value) return;
          try { await navigator.clipboard.writeText(input.value); toast('Key 已复制'); }
          catch (_) { input.focus(); input.select(); toast('请手动复制选中的 Key'); }
        }));
        node.querySelector('[data-config-save]')?.addEventListener('click', () => saveConfig(node));
        if (targetId === 'database-config-editor') {
          databaseTestState.generation += 1; databaseTestState.abort?.abort(); databaseTestState.abort = null;
          node.querySelector('[data-database-test]')?.addEventListener('click', () => testDatabaseConnection(node));
          node.querySelectorAll('[data-config-field]').forEach((input) => input.addEventListener('input', () => {
            databaseTestState.generation += 1; databaseTestState.abort?.abort(); databaseTestState.abort = null;
            更新数据库改动标记(input);
            const failedSave = node.querySelector('[data-config-message].error');
            if (failedSave) failedSave.textContent = '';
            const button = node.querySelector('[data-database-test]'); if (button) { button.disabled = !editable; button.textContent = '测试当前连接'; }
            const result = node.querySelector('[data-database-test-result]');
            if (result) {
              result.hidden = !node.querySelector('.db-mark:not([hidden])');
              result.className = 'database-test-result';
              result.textContent = result.hidden ? '' : '参数已更改，尚未测试。';
            }
          }));
        }
        node.querySelectorAll('[data-config-secret-toggle]').forEach((button) => {
          const input = $(button.dataset.configSecretToggle);
          const saved = $(`saved-${input.id}`);
          input.addEventListener('input', () => {
            if (!input.value) input.type = 'password';
            updatePasswordToggle(button, input, saved);
          });
          button.addEventListener('click', () => void toggleConfigPassword(button, input, saved));
          const dbSection = button.closest('[data-db-section="login"]');
          dbSection?.addEventListener('toggle', () => {
            if (dbSection.open) return;
            if (savedCredentialView?.button === button) clearSavedCredential();
            input.type = 'password';
            updatePasswordToggle(button, input, saved);
          });
          updatePasswordToggle(button, input, saved);
        });
      };
       const manageReaderApiKey = async (editor, button) => {
        const manager = button.closest('[data-api-key-manager]');
        if (!manager || button.disabled) return;
        const scopeGeneration = consoleGeneration, appid = consoleAppid, keyGeneration = readerApiKeyGeneration;
        const isCurrent = () => scopeGeneration === consoleGeneration && appid === consoleAppid && keyGeneration === readerApiKeyGeneration && manager.isConnected;
        const message = manager.querySelector('[data-api-key-message]');
        const buttons = [...manager.querySelectorAll('[data-api-key-generate], [data-api-key-delete]')];
        buttons.forEach((item) => { item.disabled = true; });
        const action = button.hasAttribute('data-api-key-generate') ? 'generate' : 'delete';
        // 新操作开始时清空上一次仅显示的密钥，不将其写入存储或通知。
        const resultNode = manager.querySelector('[data-api-key-result]');
        const created = manager.querySelector('[data-api-key-created]');
        created.value = ''; resultNode.hidden = true;
        try {
          const result = await api('qq-reader-api/keys', {method:'POST', body:JSON.stringify({action, ...(action === 'delete' ? {id:button.dataset.apiKeyDelete} : {})})});
          if (!isCurrent()) return;
          if (action === 'delete') { await load(); toast('Key 已撤销'); return; }
          created.value = String(result.key || ''); resultNode.hidden = !created.value;
          message.textContent = result.message || 'Key 已添加'; message.className = 'config-message ok';
          // 只更新当前 Key 管理区的摘要，避免刷新配置丢掉仅显示一次的新 Key。
          const keys = Array.isArray(result.keys) ? result.keys : [];
          manager.querySelector('[data-api-key-summary]').textContent = `已配置 ${keys.length} 个 Key`;
          const list = manager.querySelector('[data-api-key-list]');
          list.innerHTML = readerApiKeyRows(keys, true);
          list.querySelectorAll('[data-api-key-delete]').forEach((revoke) => {
            revoke.addEventListener('click', () => manageReaderApiKey(editor, revoke));
          });
          created.focus(); created.select();
        } catch (error) {
          if (!isCurrent()) return;
          if (error.status === 401) showAuthError(error);
          message.textContent = '密钥操作未完成，请刷新摘要后再试'; message.className = 'config-message error';
        } finally {
          if (manager.isConnected) manager.querySelectorAll('[data-api-key-generate], [data-api-key-delete]').forEach((item) => { item.disabled = false; });
        }
      };
      // 分组标题只展示已保存的配置，输入草稿和连接测试不写回摘要。
      const renderDatabaseStatus = (database = {}, configFields = []) => {
        const status = database.status || '—';
        const statusNode = $('settings-db-status');
        statusNode.textContent = status;
        statusNode.classList.toggle('good', status === '正常');
        statusNode.classList.toggle('error', status === '异常');
        if (!$('settings-db-name')) return;
        const tls = configFields.find((field) => field.key === 'database_ssl_mode');
        const timeout = configFields.find((field) => field.key === 'database_connect_timeout')?.value;
        const host = String(database.address || '').trim();
        const ipv6 = host.indexOf(':') !== host.lastIndexOf(':') && !host.startsWith('[');
        const address = ipv6 ? '[' + host + ']' : host;
        const port = database.port && !/^(?:[^:]+|\[[^\]]+\]):\d+$/.test(address) ? ':' + database.port : '';
        $('settings-db-server').textContent = !host ? '未填写服务器地址'
          : /[\s/@?#]/.test(host) ? '自定义地址' : address + port;
        $('settings-db-name').textContent = database.name || (database.username ? '同用户名' : '未设置');
        $('settings-db-user').textContent = database.username || '未设置';
        $('settings-db-password').textContent = database.password_configured ? '已设置密码' : '未设置密码';
        $('settings-db-tls').textContent = tls?.options?.find((item) => item.value === tls.value)?.label || '—';
        $('settings-db-timeout').textContent = timeout ? `连接超时 ${timeout} 秒` : '未设置超时';
      };
      const collectConfigFields = (editor) => {
        const fields = {};
        editor.querySelectorAll('[data-config-field]').forEach((input) => {
          const value = input.type === 'checkbox' ? input.checked : input.value;
          if (input.hasAttribute('data-config-secret') && (input.hidden || !value.trim())) return;
           if (input.dataset.configField === 'group_file_cleanup_admin_qq') {
             fields[input.dataset.configField] = value.split(/[\s,，]+/).filter(Boolean);
          } else fields[input.dataset.configField] = value;
        });
        return fields;
      };
      const testDatabaseConnection = async (editor) => {
        const button = editor.querySelector('[data-database-test]');
        const output = editor.querySelector('[data-database-test-result]');
        if (!button || !output || button.disabled || !consoleAppid) return;
        const failedSave = editor.querySelector('[data-config-message].error');
        if (failedSave) failedSave.textContent = '';
        const appid = consoleAppid, scopeGeneration = consoleGeneration;
        const generation = ++databaseTestState.generation;
        databaseTestState.abort?.abort();
        const controller = new AbortController(); databaseTestState.abort = controller;
        button.disabled = true; button.textContent = '测试中…';
        output.hidden = false; output.className = 'database-test-result'; output.textContent = '正在测试当前填写的连接参数…';
        const isCurrent = () => generation === databaseTestState.generation && scopeGeneration === consoleGeneration && appid === consoleAppid && button.isConnected;
        try {
          const result = await api('database/test', {method:'POST', body:JSON.stringify({fields:collectConfigFields(editor), appid}), signal:controller.signal});
          if (!isCurrent()) return;
          const connected = result.connected === true;
          const details = [String(result.message || (connected ? '数据库连接成功。' : '数据库连接失败，请检查连接参数。')), '本次仅测试，未保存配置。'];
          if (connected && /^\d+(?:\.\d+){1,3}(?:[-.][A-Za-z0-9_.-]{1,64})?$/.test(String(result.version || ''))) details.push(`MySQL 版本：${result.version}`);
          if (!connected && Number.isInteger(result.mysql_code)) details.push(`MySQL 错误码：${result.mysql_code}`);
          output.className = `database-test-result ${connected ? 'ok' : 'error'}`; output.textContent = details.join(String.fromCharCode(10));
        } catch (error) {
          if (!isCurrent() || error.name === 'AbortError') return;
          output.className = 'database-test-result error'; output.textContent = '连接测试请求未完成，请稍后重试。';
          if (error.status === 401) showAuthError(error);
        } finally {
          if (isCurrent()) { button.disabled = false; button.textContent = '测试当前连接'; databaseTestState.abort = null; }
        }
      };
       const saveConfig = async (editor) => {
        const button = editor.querySelector('[data-config-save]');
        if (!button || button.disabled || configSaves.has(editor)) return;
        for (const adminEditor of editor.querySelectorAll('[data-admin-list-editor]')) {
          const draft = adminEditor.querySelector('[data-admin-draft]');
          if (draft?.value.trim()) {
            adminEditor.querySelector('[data-admin-add]').click();
            if (draft.value.trim()) return;
          }
        }
        const fields = collectConfigFields(editor);
        const message = editor.querySelector('[data-config-message]');
        if (editor.id === 'robot-settings-dialog' && !Object.keys(fields).length) {
          if (message) message.textContent = '未填写新值，已保留原配置。';
          return;
        }
        const appid = consoleAppid, generation = consoleGeneration, label = button.textContent;
        const isCurrent = () => appid === consoleAppid && generation === consoleGeneration && editor.isConnected && editor.querySelector('[data-config-save]') === button;
        configSaves.add(editor); button.disabled = true; button.textContent = '正在保存…'; button.setAttribute('aria-busy', 'true');
        if (message) { message.textContent = '正在保存当前设置…'; message.className = 'config-message'; }
        try {
          const result = await api('config', {method:'POST', body:JSON.stringify({fields})});
          if (!isCurrent()) return;
          if (message) { message.textContent = result.message || '配置已保存'; message.className = 'config-message ok'; }
          toast(result.message || '配置已保存');
          if (editor.id === 'database-config-editor' && result.auth_changed) {
            if (message) message.textContent = '数据库配置已保存。当前登录已结束，请稍候重新登录；重载插件后新连接参数生效。';
            window.setTimeout(() => { if (appid === consoleAppid && generation === consoleGeneration && editor.isConnected) location.reload(); }, 1800);
            return;
          }
          if (editor.id === 'zlibrary-registration-config-editor') closeZLibraryDialog();
          if (editor.id === 'qq-reader-api-config-editor') closeReaderApiDialog();
          const focusTarget = editor.id === 'robot-settings-dialog' ? editor.closest('#basic-config-editor')?.querySelector('[data-settings-open][aria-expanded="true"]')?.dataset.settingsOpen : '';
          await load();
          // 保存时已关掉弹窗并移到别处的用户，应保留当前焦点和已打开的菜单。
          if (focusTarget && appid === consoleAppid && generation === consoleGeneration && activeView === 'bot'
              && document.activeElement === document.body && menuButton.getAttribute('aria-expanded') !== 'true') {
            document.querySelector(`[data-settings-open="${focusTarget}"]`)?.focus({preventScroll:true});
          }
        }
        catch (error) {
          if (!isCurrent() || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error);
          if (message) { message.textContent = error.message; message.className = 'config-message error'; } else toast(error.message);
        } finally {
          configSaves.delete(editor);
          if (isCurrent()) { button.disabled = false; button.textContent = label; button.removeAttribute('aria-busy'); }
        }
      };
      const panAccountRows = (item, editable) => {
         const accounts = Array.isArray(item.account_summary) ? item.account_summary : [];
         if (!accounts.length) return '<div class="empty pan-object-empty">暂无登录账号，点击「添加账号」开始配置。</div>';
         return accounts.map((account, position) => {
           const index = Number(account?.index) > 0 ? Number(account.index) : position + 1;
           const profileName = account?.name && account.name !== '未命名账号' ? account.name : '';
           const name = profileName || '未命名账号';
           const enabled = account?.enabled !== false;
           const isDefault = index === Number(item.default_account || item.selected_account || 0);
           const avatar = panAccountAvatarHtml(account, name);
           const quark = item.key === '夸克';
           const usage = quark ? panUsagePercent(account) : '';
           const subtitle = quark ? `权益 · ${esc(account.membership || '未获取')}` : `${esc(item.name)} · 账号 ${esc(index)}`;
           return `<article class="pan-object-card pan-account-object ${enabled ? '' : 'is-disabled'}">
             <button class="pan-object-open pan-account-object-main" type="button" data-pan-object-open="${esc(item.key)}" data-pan-object-type="account" data-index="${esc(index)}" aria-label="打开${esc(item.name)}账号${esc(index)}，${esc(name)}，账号设置"${usage ? ` aria-description="已用 ${esc(usage)}，${esc(panAccountSpaceText(account))}"` : ''}>
               ${avatar}
               <span class="pan-object-copy"><strong title="${esc(name)}">${esc(name)}</strong><small>${subtitle}</small></span>
               <span class="pan-object-arrow" aria-hidden="true" title="账号设置"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg></span>
               ${quark ? panAccountMetaHtml(account, usage) : ''}
             </button>
             <div class="pan-account-card-actions">
               ${panDefaultControl(item.key, index, enabled, isDefault, editable)}
               <span class="tag ${enabled ? 'ok' : 'off'}">${enabled ? '运行中' : '已停用'}</span>
               ${panAccountSwitch(item, index, enabled, editable)}
             </div>
           </article>`;
         }).join('');
       };
       const panDefaultControl = (platform, index, enabled, isDefault, editable) => {
         if (isDefault) return '<span class="pan-account-default-tag"><span aria-hidden="true">★</span> 默认账号</span>';
         return enabled ? `<button class="pan-account-default" type="button" data-pan-account-default="${esc(platform)}" data-index="${esc(index)}" ${editable ? '' : 'disabled'}>设为默认</button>` : '';
       };
       const panAccountSwitch = (item, index, enabled, editable) => `<button class="switch pan-account-switch ${enabled ? 'on' : ''}" type="button" data-pan-account-enable="${esc(item.key)}" data-index="${esc(index)}" data-enabled="${enabled}" ${editable ? '' : 'disabled'} aria-label="${enabled ? '停用' : '启用'}${esc(item.name)}账号${esc(index)}" aria-pressed="${enabled}"><span></span></button>`;
       const panAccountAvatarHtml = (account, name) => {
         const raw = safeMediaUrl(String(account?.avatar_url || '').trim());
         let avatar = '';
         try {
           const url = new URL(raw, location.href);
           if (url.protocol === 'https:' && url.hostname === 'image.quark.cn') avatar = url.href;
         } catch (_) {}
         const initial = Array.from(String(name || '未命名账号').trim())[0] || '?';
         return `<span class="pan-account-avatar" aria-hidden="true"><span>${esc(initial)}</span>${avatar ? `<img src="${esc(avatar)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>`;
       };
       const formatPanBytes = (value) => {
         if (value === null || value === undefined || value === '') return '未获取';
         let bytes = Number(value);
         if (!Number.isFinite(bytes) || bytes < 0) return '未获取';
         const units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB'];
         let unit = 0;
         while (bytes >= 1024 && unit < units.length - 1) { bytes /= 1024; unit += 1; }
         return `${unit === 0 || bytes >= 10 ? bytes.toFixed(0) : bytes.toFixed(1)} ${units[unit]}`;
       };
       const panAccountSpaceText = (account) => `${formatPanBytes(account?.space_used_bytes)} / ${formatPanBytes(account?.space_total_bytes)}`;
       const panUsagePercent = (account) => {
         const used = account?.space_used_bytes, total = account?.space_total_bytes;
         if (!Number.isFinite(used) || used < 0 || !Number.isFinite(total) || total <= 0 || used > total) return '';
         const percent = used / total * 100;
         if (used > 0 && percent < .01) return '<0.01%';
         if (used < total && percent > 99.99) return '>99.99%';
         return `${Number(percent.toFixed(2))}%`;
       };
       const panUsage = (account, percent = panUsagePercent(account)) => percent
         ? `<progress class="pan-usage" aria-hidden="true" max="${account.space_total_bytes}" value="${account.space_used_bytes}"></progress>` : '';
       const panAccountMetaHtml = (account, percent) => {
         if (!percent) return '<span class="pan-account-meta"><span>空间用量</span><span>暂未获取</span></span>';
         return `<span class="pan-account-meta"><span>已用 ${esc(percent)}</span>
           <span class="pan-volume"><b>${esc(formatPanBytes(account?.space_used_bytes))}</b> / ${esc(formatPanBytes(account?.space_total_bytes))}</span>
           ${panUsage(account, percent)}</span>`;
       };
       const panAccountStatsHtml = (account) => `<div class="pan-account-stats"><div><small>空间用量</small><strong>${esc(panAccountSpaceText(account))}</strong>${panUsage(account)}</div><div><small>账号权益</small><strong>${esc(account?.membership || '未获取')}</strong></div></div>`;
       const panSwitchHtml = (key, enabled, editable, name) => `<button class="switch pan-enable-switch ${enabled ? 'on' : ''}" data-pan-enable="${esc(key)}" data-enabled="${enabled}" ${editable ? '' : 'disabled'} aria-label="${esc(enabled ? '关闭' : '开启')}${esc(name)}" aria-pressed="${enabled}"><span></span></button>`;
       const renderPanCard = (item, pansEditable, configEditable) => {
         const enabled = item.enabled !== false;
         return `<article id="pan-card-${esc(item.key)}" class="pan-card pan-workspace" data-pan-card="${esc(item.key)}" role="tabpanel" aria-labelledby="pan-tab-${esc(item.key)}">
           <div class="pan-object-browser" data-pan-browser="${esc(item.key)}">
             <header class="pan-account-toolbar"><div class="pan-destination"><h2>${esc(item.name)}账号</h2><small title="${esc(item.directory || '未设置')}"><svg aria-hidden="true" width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><path d="M3 10h18"/></svg>上传目录 <span>${esc(item.directory || '未设置')}</span></small></div><div class="pan-account-toolbar-actions"><div class="pan-platform-switch"><span>${enabled ? '网盘已开启' : '网盘已关闭'}</span>${panSwitchHtml(item.key, enabled, pansEditable, item.name)}</div><button class="outline-button pan-add-account" type="button" data-pan-object-open="${esc(item.key)}" data-pan-object-type="add">添加账号</button></div></header>
             <div class="pan-object-grid">${panAccountRows(item, pansEditable)}</div>
           </div>
           <div class="pan-card-content">
             <section class="pan-object-detail" data-pan-object-detail="${esc(item.key)}" hidden>
               <div class="pan-object-detail-head"><button class="pan-back-button" type="button" data-pan-object-back="${esc(item.key)}" aria-label="返回${esc(item.name)}账号列表"><span aria-hidden="true">←</span>返回账号列表</button><div class="pan-detail-heading"><small>${esc(item.name)}</small><h2 data-pan-object-title="${esc(item.key)}"></h2></div><div class="pan-platform-switch"><span>${enabled ? '网盘已开启' : '网盘已关闭'}</span>${panSwitchHtml(item.key, enabled, pansEditable, item.name)}</div></div>
               <div class="pan-object-pane" data-pan-object-pane="${esc(item.key)}"></div>
             </section>
           </div>
         </article>`;
       };
       const renderPanObjectContent = (item, type, index, pansEditable, configEditable) => {
         const accounts = Array.isArray(item.account_summary) ? item.account_summary : [];
         const directoryField = ({UC:'uc_pan_upload_dir','夸克':'quark_pan_upload_dir','百度':'baidu_pan_upload_dir'})[item.key] || '';
         if (type === 'account') {
           const account = accounts.find((entry, position) => Number(entry?.index) === index || (!entry?.index && position + 1 === index));
           if (!account) return '';
           const enabled = account.enabled !== false;
           const isDefault = index === Number(item.default_account || item.selected_account || 0);
           const profileName = account.name && account.name !== '未命名账号' ? account.name : '未命名账号';
           const avatar = panAccountAvatarHtml(account, profileName);
           const accountMetadata = item.key === '夸克' ? panAccountStatsHtml(account) : '';
           const cookieInputId = `pan-saved-cookie-${esc(item.key)}`;
           const cookieLabel = `${esc(item.name)} Cookie`;
           const cookieField = account.credential_ref ? `
             <section class="pan-detail-section config-field">
               <label for="${cookieInputId}">${cookieLabel}</label>
               <div class="config-input-wrap">
                 <input id="${cookieInputId}" data-pan-saved-cookie type="password" readonly autocomplete="off" spellcheck="false" placeholder="已保存 Cookie">
                 <button class="config-secret-toggle" type="button" data-pan-cookie-toggle data-index="${esc(index)}" data-credential-ref="${esc(account.credential_ref)}" data-config-secret-label="${cookieLabel}" aria-label="显示${cookieLabel}" aria-controls="${cookieInputId}" aria-pressed="false">显示</button>
               </div>
             </section>` : '';
           return `<div class="pan-permissions">
             <div class="pan-object-account-detail">
               ${avatar}
               <div class="pan-object-account-copy">
                 <h3>${esc(profileName)}</h3>
                 <span class="tag ${enabled ? 'ok' : 'off'}">${enabled ? '运行中' : '已停用'}</span>
               </div>
               ${accountMetadata}
             </div>
             <div class="pan-object-detail-actions">
               <span>账号状态</span>${panAccountSwitch(item, index, enabled, pansEditable)}
               ${panDefaultControl(item.key, index, enabled, isDefault, pansEditable)}
               <button class="pan-account-delete" type="button" data-pan-delete="${esc(item.key)}" data-index="${esc(index)}" data-credential-ref="${esc(account.credential_ref || '')}" ${pansEditable && account.credential_ref ? '' : 'disabled'}>删除账号</button>
             </div>
           </div>
           <div class="pan-storage">${cookieField}
             <section class="pan-detail-section">
               <div class="pan-detail-section-head"><h3>上传目录</h3></div>
               <div class="pan-directory">
                 <input id="pan-dir-${esc(item.key)}" type="text" data-pan-dir="${esc(item.key)}" data-pan-dir-field="${esc(directoryField)}" value="${esc(item.directory || '')}" placeholder="/小说机器人" ${configEditable ? '' : 'disabled'} aria-label="${esc(item.name)}上传目录">
                 <button class="outline-button" type="button" data-pan-dir-save="${esc(item.key)}" ${configEditable ? '' : 'disabled'}>保存目录</button>
               </div>
               <small>所有机器人在此网盘共用上传目录，按日期建立子目录。</small>
             </section>
           </div>`;
         }
         if (type === 'add') {
           const isQuark = item.key === '夸克';
           const pet = isQuark ? 5 : item.key === 'UC' ? 11 : 7;
           return `<div class="pan-intro"><span class="book-pet pet-${pet}" aria-hidden="true"></span><strong>${esc(item.name)}</strong></div>
             <div class="pan-object-form">${isQuark ? `<div class="pan-add-method" role="group" aria-label="选择夸克账号添加方式"><button type="button" data-quark-mode="cookie" aria-pressed="true">Cookie</button><button type="button" data-quark-mode="scan" aria-pressed="false">扫码</button></div>` : ''}<section data-quark-cookie-panel><label class="pan-field-label" for="pan-cookie-${esc(item.key)}">${esc(item.name)} Cookie</label><div class="account-add pan-account-add"><input id="pan-cookie-${esc(item.key)}" type="password" data-pan-cookie="${esc(item.key)}" placeholder="粘贴 Cookie" autocomplete="off" ${pansEditable ? '' : 'disabled'} aria-label="添加${esc(item.name)}账号 Cookie"><button class="outline-button" type="button" data-pan-add="${esc(item.key)}" ${pansEditable ? '' : 'disabled'}>添加账号</button></div><p class="pan-security-note">保存后可在对应账号详情查看。</p></section>${isQuark ? `<section class="pan-quark-scan" data-quark-scan-panel hidden><p class="pan-security-note">使用夸克 App 扫描网页二维码，确认后自动保存账号。</p><button class="outline-button" type="button" data-quark-scan-start ${pansEditable ? '' : 'disabled'}>获取二维码</button><img class="pan-quark-scan-image" data-quark-scan-image alt="夸克登录二维码" hidden><p class="pan-quark-scan-status" data-quark-scan-status aria-live="polite">获取二维码后使用夸克 App 扫描。</p><button class="pan-account-delete" type="button" data-quark-scan-cancel hidden>取消扫码</button></section>` : ''}</div>`;
         }
         return '';
       };
       const panObjectTitle = (type) => type === 'account' ? '账号设置' : '添加账号';
       const bindPanObjectControls = (platform) => {
         const card = document.querySelector(`[data-pan-card="${CSS.escape(platform)}"]`);
         const pane = card?.querySelector('[data-pan-object-pane]');
         if (!pane) return;
         pane.querySelector('[data-pan-cookie-toggle]')?.addEventListener('click', (event) => {
           const button = event.currentTarget;
           const wasOpen = savedCredentialView?.button === button;
           clearSavedCredential();
           if (wasOpen) return;
           const input = pane.querySelector('[data-pan-saved-cookie]');
           const payload = {field:'pan_cookie', platform, index:Number(button.dataset.index), credential_ref:button.dataset.credentialRef};
           input.type = 'text';
           void showSavedCredential(button, input, payload, () => {
             input.type = 'password';
             updateCredentialToggle(button, false);
           });
         });
         pane.querySelectorAll('[data-pan-add]').forEach((node) => node.addEventListener('click', () => addPanAccount(node.dataset.panAdd)));
         pane.querySelectorAll('[data-quark-mode]').forEach((node) => node.addEventListener('click', async () => {
           await stopQuarkWebScan();
           const scanMode = node.dataset.quarkMode === 'scan';
           pane.querySelector('[data-quark-cookie-panel]')?.toggleAttribute('hidden', scanMode);
           pane.querySelector('[data-quark-scan-panel]')?.toggleAttribute('hidden', !scanMode);
           pane.querySelectorAll('[data-quark-mode]').forEach((button) => button.setAttribute('aria-pressed', String(button === node)));
         }));
         pane.querySelector('[data-quark-scan-start]')?.addEventListener('click', (event) => startQuarkWebScan(event.currentTarget));
         pane.querySelector('[data-quark-scan-cancel]')?.addEventListener('click', async () => {
           await stopQuarkWebScan();
           toast('扫码已取消');
         });
         pane.querySelectorAll('[data-pan-delete]').forEach((node) => node.addEventListener('click', () => deletePanAccount(node.dataset.panDelete, node.dataset.index, node)));
         pane.querySelectorAll('[data-pan-account-enable]').forEach((node) => node.addEventListener('click', () => changePanAccountEnabled(node.dataset.panAccountEnable, node.dataset.index, node)));
         pane.querySelectorAll('[data-pan-account-default]').forEach((node) => node.addEventListener('click', () => changePanAccountDefault(node.dataset.panAccountDefault, node.dataset.index, node)));
         pane.querySelectorAll('[data-pan-dir-save]').forEach((node) => node.addEventListener('click', () => savePanDirectory(node.dataset.panDirSave, node)));
         card.querySelector('[data-pan-object-detail] .pan-object-detail-head [data-pan-enable]')?.addEventListener('click', (event) => changePanEnabled(event.currentTarget.dataset.panEnable, event.currentTarget));
       };
       const showPanObject = (restoreFocus = false) => {
         const object = activePanObject;
         if (!object) return;
         const card = document.querySelector(`[data-pan-card="${CSS.escape(object.platform)}"]`);
         const item = (snapshot?.pans?.items || []).find((entry) => entry.key === object.platform);
         if (!card || !item) return;
         if (object.type === 'account') {
           const accounts = Array.isArray(item.account_summary) ? item.account_summary : [];
           const exists = accounts.some((entry, position) => Number(entry?.index) === object.index || (!entry?.index && position + 1 === object.index));
           if (!exists) { activePanObject = null; return; }
         }
         const browser = card.querySelector('[data-pan-browser]');
         const detail = card.querySelector('[data-pan-object-detail]');
         const title = card.querySelector('[data-pan-object-title]');
         const pane = card.querySelector('[data-pan-object-pane]');
         if (pane.contains(savedCredentialView?.input)) clearSavedCredential();
         browser.hidden = true;
         detail.hidden = false;
         title.textContent = panObjectTitle(object.type);
         pane.innerHTML = renderPanObjectContent(item, object.type, object.index, snapshot.pans.editable, snapshot.pans.config_editable);
         bindPanObjectControls(object.platform);
         if (restoreFocus) {
           card.querySelector('[data-pan-object-back]')?.focus({preventScroll:true});
           detail.scrollIntoView({block:'nearest', behavior:'smooth'});
         }
       };
       const openPanObject = (platform, type, index) => {
         activePanObject = {platform, type, index: Number(index) || 0};
         showPanObject(true);
       };
       const closePanObject = (platform) => {
         const previous = activePanObject;
         if (!previous || previous.platform !== platform) return;
         if (savedCredentialView?.input.matches('[data-pan-saved-cookie]')) clearSavedCredential();
         if (previous.type === 'add') void stopQuarkWebScan();
         activePanObject = null;
         if (platform === '夸克') renderQuarkAccountCards();
         const card = document.querySelector(`[data-pan-card="${CSS.escape(platform)}"]`);
         if (!card) return;
         card.querySelector('[data-pan-object-pane]').innerHTML = '';
         card.querySelector('[data-pan-object-detail]').hidden = true;
         card.querySelector('[data-pan-browser]').hidden = false;
         const controls = Array.from(card.querySelectorAll('[data-pan-object-open]'));
         controls.find((node) => node.dataset.panObjectType === previous.type && Number(node.dataset.index || 0) === previous.index)?.focus({preventScroll:true});
         card.querySelector('[data-pan-browser]')?.scrollIntoView({block:'nearest', behavior:'smooth'});
       };
       const applyPanTab = (key) => {
         const cards = document.querySelectorAll('[data-pan-card]');
         const tabs = document.querySelectorAll('[data-pan-tab]');
         const available = Array.from(cards).map((node) => node.dataset.panCard);
         const selected = available.includes(key) ? key : (available[0] || '');
         activePanTab = selected || null;
         try { if (selected) sessionStorage.setItem(botStorageKey('mantou-pan-tab'), selected); } catch (_) {}
         tabs.forEach((node) => { const isActive = node.dataset.panTab === selected; node.classList.toggle('active', isActive); node.setAttribute('aria-selected', String(isActive)); node.tabIndex = isActive ? 0 : -1; });
         cards.forEach((node) => { const isActive = node.dataset.panCard === selected; node.hidden = !isActive; node.setAttribute('aria-hidden', String(!isActive)); });
       };
       const choosePanTab = (key) => {
         if (activePanTab === key) return;
         if (activePanObject) closePanObject(activePanObject.platform);
         activePanObject = null;
         applyPanTab(key);
         void refreshQuarkProfilesSilently();
       };
       const bindPanWorkspaceControls = () => {
         const grid = $('pan-grid');
         if (!grid) return;
         grid.querySelectorAll('[data-pan-object-open]').forEach((node) => node.addEventListener('click', () => openPanObject(node.dataset.panObjectOpen, node.dataset.panObjectType, node.dataset.index)));
         grid.querySelectorAll('[data-pan-object-back]').forEach((node) => node.addEventListener('click', () => closePanObject(node.dataset.panObjectBack)));
         grid.querySelectorAll('[data-pan-account-enable]').forEach((node) => node.addEventListener('click', () => changePanAccountEnabled(node.dataset.panAccountEnable, node.dataset.index, node)));
         grid.querySelectorAll('[data-pan-account-default]').forEach((node) => node.addEventListener('click', () => changePanAccountDefault(node.dataset.panAccountDefault, node.dataset.index, node)));
         grid.querySelectorAll('[data-pan-enable]').forEach((node) => node.addEventListener('click', () => changePanEnabled(node.dataset.panEnable, node)));
       };
       document.querySelectorAll('[data-pan-tab]').forEach((node) => {
         node.addEventListener('click', () => choosePanTab(node.dataset.panTab));
         node.addEventListener('keydown', (event) => {
           const tabs = Array.from(document.querySelectorAll('[data-pan-tab]'));
           const current = tabs.indexOf(node);
           let next = current;
           if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (current + 1) % tabs.length;
           else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (current - 1 + tabs.length) % tabs.length;
           else if (event.key === 'Home') next = 0;
           else if (event.key === 'End') next = tabs.length - 1;
           else return;
           event.preventDefault();
           tabs[next]?.focus();
           choosePanTab(tabs[next]?.dataset.panTab);
         });
       });
      // 只投影本次采样。容量沿用状态功能的 G/M 单位，不用缺失值补零。
      const renderUsage = (id, value) => {
        const bar = $(id);
        bar.hidden = !(Number.isFinite(value) && value >= 0 && value <= 100);
        if (bar.hidden) bar.removeAttribute('value');
        else bar.value = value;
        const resource = bar.closest('.studio-resource');
        if (resource) {
          const label = resource.querySelector('[data-usage-value]');
          if (label) label.textContent = bar.hidden ? '—' : Number(value.toFixed(1)) + '%';
          if (bar.hidden) resource.style.removeProperty('--usage');
          else resource.style.setProperty('--usage', value + '%');
        }
      };
      const capacityPercent = (value) => {
        const pair = /^(\d+(?:\.\d+)?)(G|M)\/(\d+(?:\.\d+)?)(G|M)$/.exec(value);
        if (!pair) return null;
        const mb = (size, unit) => Number(size) * (unit === 'G' ? 1024 : 1);
        return 100 * mb(pair[1], pair[2]) / mb(pair[3], pair[4]);
      };
      const renderResourceMeters = (page, server) => {
        $(page + '-cpu').textContent = server.cpu || '--';
        $(page + '-memory').textContent = server.memory || '--';
        $(page + '-runtime').textContent = server.runtime || '--';
        const cpu = /^(\d+(?:\.\d+)?)%$/.exec(server.cpu);
        renderUsage(page + '-cpu-usage', cpu && Number(cpu[1]));
        renderUsage(page + '-memory-usage', capacityPercent(server.memory));
      };
      const renderRuntimeResources = ({server = {}, version, updated_at:timestamp}) => {
        renderResourceMeters('runtime', server);
        $('runtime-disk').textContent = server.disk || '--';
        renderUsage('runtime-disk-usage', capacityPercent(server.disk));
        $('runtime-os').textContent = server.os || '--';
        $('runtime-version').textContent = version ? 'v' + version : '--';
        const date = new Date(timestamp * 1000);
        const status = $('runtime-sampled');
        status.dataset.lastSample = Number.isSafeInteger(timestamp) && timestamp > 0 && Number.isFinite(date.getTime())
          ? '更新于 ' + date.toLocaleTimeString('zh-CN', {hour:'2-digit', minute:'2-digit', second:'2-digit', hour12:false})
          : '采样时间未知';
        status.textContent = status.dataset.lastSample;
      };
      const renderRuntimeServices = (database, available, preferred) => {
        $('runtime-db').textContent = database || '暂时不可用';
        $('runtime-pan').textContent = Array.isArray(available) ? available.join('、') || '暂无可用网盘' : '暂时不可用';
        $('runtime-pan-preference-row').hidden = !preferred;
        $('runtime-pan-preference').textContent = preferred || '';
      };
      const renderServerSnapshot = (server, timestamp) => {
        renderResourceMeters('dashboard', server);
        const date = new Date(timestamp * 1000);
        const valid = Number.isSafeInteger(timestamp) && timestamp > 0 && Number.isFinite(date.getTime());
        $('dashboard-date').textContent = valid
          ? date.toLocaleDateString('zh-CN', {year:'numeric', month:'long', day:'numeric'}) + '  ' + date.toLocaleDateString('zh-CN', {weekday:'long'})
          : '工作台总览';
        $('updated').textContent = valid
          ? '更新于 ' + date.toLocaleTimeString('zh-CN', {hour:'2-digit', minute:'2-digit', hour12:false})
          : '刚刚更新';
        if ($('archive-time')) $('archive-time').textContent = $('updated').textContent;
      };
      // 两组请求各自串行。数据库变慢时资源表盘仍可刷新，也不重绘账号和编辑表单。
      let runtimeSession = null;
      const runtimeVisible = () => activeView === 'runtime' && consoleAppid && !consoleEntering
        && !document.hidden && !$('page-runtime').hidden && !$('console-workspace').hidden;
      const stopRuntimePolling = () => {
        runtimeSession?.abort();
        runtimeSession = null;
      };
      const syncRuntimePolling = () => {
        if (!runtimeVisible()) return stopRuntimePolling();
        if (runtimeSession) return;
        const session = runtimeSession = new AbortController();
        const generation = consoleGeneration;
        const current = () => runtimeSession === session && generation === consoleGeneration && runtimeVisible();
        const start = (services, interval) => {
          let timer, request, failures = 0;
          session.signal.addEventListener('abort', () => {
            clearTimeout(timer);
            request?.abort();
          }, {once:true});
          const refresh = async () => {
            if (!current()) return;
            const started = performance.now();
            request = new AbortController();
            const timeout = setTimeout(() => request.abort(), services ? 20000 : 5000);
            try {
              const data = await api(services ? 'runtime?services=1' : 'runtime', {signal:request.signal});
              if (!current()) return;
              if (services) renderRuntimeServices(data.database, data.pans?.available, data.pans?.preferred);
              else renderRuntimeResources(data);
              failures = 0;
            } catch (error) {
              if (!current()) return;
              if (error.status === 401 || error.status === 409) {
                stopRuntimePolling();
                if (error.status === 401) showAuthError(error);
                else exitBotConsole();
                return;
              }
              failures = Math.min(4, failures + 1);
              if (services) renderRuntimeServices();
              else if (failures === 1) {
                const status = $('runtime-sampled');
                status.textContent = (status.dataset.lastSample || '暂未采样') + ' · 重试中';
              }
            } finally {
              clearTimeout(timeout);
              request = null;
              if (current()) {
                const delay = failures ? Math.max(interval, 1000 * 2 ** failures) : Math.max(250, interval - (performance.now() - started));
                timer = setTimeout(refresh, delay);
              }
            }
          };
          void refresh();
        };
        start(false, 1000);
        start(true, 30000);
      };
      document.addEventListener('visibilitychange', syncRuntimePolling);
      window.addEventListener('pagehide', stopRuntimePolling);
      window.addEventListener('pageshow', syncRuntimePolling);
      const render = (data) => {
        if (!consoleAppid || (data.appid && String(data.appid) !== consoleAppid)) return;
        snapshot = data;
        const auth = data.auth || {}; const novels = data.novels || {}; const pans = data.pans || {}; const server = data.server || {}; const database = data.database || {};
        renderAdminProfile(auth);
        $('admin-popover-scope').textContent = Number.isSafeInteger(auth.admin_count) && auth.admin_count >= 0
          ? auth.admin_count.toLocaleString('zh-CN') + ' 人' : '查看';
        $('metric-global').textContent = novels.global_enabled ? '已开启' : '已关闭'; $('metric-global-meta').textContent = novels.test_mode ? '测试模式已开启' : '测试模式未开启';
        const panItems = Array.isArray(pans.items) ? pans.items : [];
        const availablePans = panItems.filter((item) => item.enabled === true
          && Array.isArray(item.account_summary) && item.account_summary.some((account) => account.enabled === true));
        const availablePanNames = availablePans.map((item) => item.key).join('、') || '暂无可用网盘';
        const preferredPan = availablePans.find((item) => item.key === pans.active);
        $('metric-pan').textContent = availablePanNames;
        $('metric-pan-meta').textContent = preferredPan
          ? `主分享偏好：${preferredPan.key}`
          : (availablePans.length ? '已开启且有启用账号' : '开启网盘并启用账号后可用');
        renderRuntimeServices(database.status, availablePans.map((item) => item.key), preferredPan?.key);
        $('metric-db').textContent = database.status || '--'; $('metric-db-meta').textContent = database.configured ? '已配置数据库' : '未配置数据库'; $('metric-version').textContent = `v${data.version || '--'}`;
        $('console-version').textContent = data.version ? `v${data.version}` : '';
        $('console-version').hidden = !data.version; $('metric-version-meta').textContent = '当前加载版本';
        renderServerSnapshot(server, data.updated_at);
        renderNovelControls(novels);
        panItems.forEach((item) => {
          const accounts = Array.isArray(item.account_summary) ? item.account_summary : [];
          const enabled = accounts.filter((account) => account?.enabled !== false).length;
          const meta = document.querySelector(`[data-pan-tab-meta="${CSS.escape(item.key)}"]`);
          if (meta) meta.textContent = `${accounts.length} 个账号 · ${enabled} 启用`;
        });
        const panGrid = $('pan-grid');
        if (panGrid?.contains(savedCredentialView?.input)) clearSavedCredential();
        if (panGrid) panGrid.innerHTML = panItems.map((item) => renderPanCard(item, pans.editable, pans.config_editable)).join('') || '<div class="empty">没有网盘数据</div>';
        bindPanWorkspaceControls();
        let savedPanTab = activePanTab;
        if (!savedPanTab) { try { savedPanTab = sessionStorage.getItem(botStorageKey('mantou-pan-tab')); } catch (_) {} }
        applyPanTab(savedPanTab || panItems.find((item) => item.active)?.key || panItems[0]?.key || '');
        if (activePanObject) showPanObject(false);
        renderRuntimeResources(data);
        const configList = $('config-list'); if (configList) configList.innerHTML = `<div class="config-item"><span>监听地址</span><strong>${esc(server.listen || '--')}</strong></div><div class="config-item"><span>访问地址</span><strong title="${esc(server.address)}">${esc(server.address || '--')}</strong></div><div class="config-item"><span>域名模式</span><strong>${data.config && data.config.custom_domain ? '自定义域名' : '自动服务器 IP'}</strong></div><div class="config-item"><span>登录方式</span><strong>${esc(data.config && data.config.auth_mode || '账号密码会话')}</strong></div>`;
        const configFields = data.config && data.config.fields || [];
        renderConfigEditor('basic-config-editor', configFields, Boolean(data.config && data.config.editable), (field) => ['basic_settings', 'help_web_settings', 'shaoniandream_settings'].includes(field.category));
        adminRoster.hidden = !$('basic-config-editor').querySelector('[data-settings-open="admins"]');
        renderConfigEditor('qq-reader-api-config-editor', configFields, Boolean(data.config && data.config.editable), (field) => field.category === 'qq_reader_api_settings');
        renderConfigEditor('database-config-editor', configFields, Boolean(data.config && data.config.editable), (field) => field.category === 'database_settings');
        renderDatabaseStatus(database, configFields);
        renderQQAuthEditor(data.qq_reader || {});
      };
      const zlibraryAccountState = {request:0, abort:null, appid:'', data:null, loadedAt:0, loading:false, page:0, busy:new Set(), rowErrors:new Set(), filter:'all', search:'', group:'', selected:new Set(), mutating:false, modal:null};
      const closeZLibraryDialog = () => {
        const state = zlibraryAccountState, modal = state.modal; if (!modal) return;
        if (modal.node.contains(savedCredentialView?.input)) clearSavedCredential();
        state.modal = null; modal.node.querySelectorAll('textarea,input[type=password]').forEach((el) => { el.value = ''; });
        if ($('toast')?.parentElement === modal.node) document.body.appendChild($('toast'));
        const appid=state.appid,detailId=modal.focus?.dataset.zlibraryDetail, kind=modal.focus?.dataset.zlibraryOpen;
        modal.node.close(); modal.node.remove();
        queueMicrotask(() => {
          if (activeView !== 'bot' || consoleAppid !== appid) return;
          const selector = detailId ? '[data-zlibrary-detail="' + CSS.escape(detailId) + '"]'
            : kind ? '[data-zlibrary-open="' + CSS.escape(kind) + '"]' : '[data-zlibrary-bulk]';
          const target = modal.focus?.isConnected ? modal.focus : $('zlibrary-account-editor')?.querySelector(selector);
          const fallback = $('zlibrary-account-editor')?.querySelector('[data-zlibrary-search]');
          (target && !target.disabled ? target : fallback)?.focus({preventScroll:true});
        });
      };
      const stopZLibraryAccount = (clear = false) => {
        const state = zlibraryAccountState;
        state.request += 1; state.abort?.abort(); state.abort = null; state.loading = false; state.busy.clear(); state.mutating = false; closeZLibraryDialog();
        if (clear) { state.appid = ''; state.data = null; state.loadedAt = 0; state.page = 0; state.filter = 'all'; state.search = ''; state.group = ''; state.selected.clear(); state.rowErrors.clear(); $('zlibrary-account-editor')?.replaceChildren(); }
      };
      const zlibraryPaused = (account) => { const p=account.profile || {}; return (p.available === true && p.downloads_remaining === 0) || (account.quota_paused && !(p.available === true && p.downloads_remaining > 0)); };
      const zlibraryFilteredAccounts = () => {
        const state=zlibraryAccountState, query=state.search.trim().toLocaleLowerCase();
        return (state.data?.accounts || []).filter((a) => (state.filter==='all' || (state.filter==='paused' ? zlibraryPaused(a) : state.filter==='disabled' ? a.enabled===false : a.status==='logged_in' && a.enabled!==false && !zlibraryPaused(a))) && (!state.group || a.group===state.group) && (!query || [a.email,a.name,a.note,a.group,a.profile?.name].some((x)=>String(x || '').toLocaleLowerCase().includes(query))));
      };
      const zlibraryVisibleAccounts = () => zlibraryFilteredAccounts().slice(zlibraryAccountState.page*10,(zlibraryAccountState.page+1)*10);
      const zlibraryNumber = (n) => Number.isSafeInteger(n) && n>=0 ? n.toLocaleString('zh-CN') : '未知';
      const zlibraryStatus = (a) => a.enabled===false ? '手动停用' : a.status!=='logged_in' ? '待完成' : zlibraryPaused(a) ? '限流' : a.profile?.available===false ? (['connection_timeout','network_timeout'].includes(a.profile.failure_category)?'连接超时':['connection_error','dns_error'].includes(a.profile.failure_category)?'连接失败':'查询失败') : a.profile?.available ? '正常' : '待查询';
      // 同一账号在筛选、翻页及打开详情时保持相同的装饰插图。
      const zlibraryArt = (id) => Array.from(String(id)).reduce((v, ch) => (v * 31 + ch.codePointAt(0)) % 12, 6);
      const zlibraryMembership = (profile) => typeof profile.is_vip === 'boolean'
        ? (profile.is_vip ? 'VIP / Premium' : '普通账号') : '会员未知';
      const zlibraryUpdatedAt = (profile) => profile.checked_at
        ? (profile.stale ? '上次成功 ' : '') + qqReaderDate(profile.checked_at)
        : profile.last_attempt_at ? '本次未成功' : '尚未查询';
      const zlibraryPass = (account, selected, busy, disabled) => {
        const p = account.profile || {}, paused = zlibraryPaused(account);
        const name = account.note || account.name || '未设置备注';
        const id = esc(account.id), email = esc(account.email);
        const remaining = p.downloads_remaining, limit = p.downloads_limit;
        const hasLimit = Number.isSafeInteger(remaining) && remaining >= 0
          && Number.isSafeInteger(limit) && limit > 0 && remaining <= limit;
        const member = zlibraryMembership(p), updated = zlibraryUpdatedAt(p);
        const status = account.enabled === false ? 'off' : paused ? 'limited'
          : p.available === false ? 'error' : p.available && account.status === 'logged_in' ? 'ok' : 'idle';
        const art = zlibraryArt(account.id);
        return `<article data-zlibrary-account="${id}" class="library-pass ${selected ? 'is-selected' : ''}" data-status="${status}" aria-label="${email}">
          <div class="pass-jacket">
            <div class="pass-marker">
              <label class="pass-check"><input type="checkbox" data-zlibrary-check="${id}" aria-label="选择 ${email}" ${selected ? 'checked' : ''} ${disabled ? 'disabled' : ''}></label>
              <span class="pass-status">${busy ? '查询中' : zlibraryStatus(account)}</span>
            </div>
            <span class="book-pet pet-${art}" aria-hidden="true"></span>
            <button class="pass-title" type="button" data-zlibrary-detail="${id}" aria-haspopup="dialog">
              <strong>${esc(name)}</strong><span>${email}</span>
            </button>
          </div>
          <div class="pass-info">
            <div class="pass-class"><b class="${p.is_vip === true ? 'is-vip' : ''}">${member}</b><span>${esc(account.group || '未分组')}</span></div>
            <div class="pass-balance">
              <span>今日剩余 <strong>${esc(zlibraryNumber(remaining))}</strong></span>
              <span>已用 ${esc(zlibraryNumber(p.downloads_today))} / ${esc(zlibraryNumber(limit))}</span>
            </div>
            ${hasLimit ? `<progress max="${limit}" value="${remaining}" aria-label="今日剩余下载额度"></progress>` : ''}
            <dl class="pass-dates">
              <div><dt>创建</dt><dd>${esc(qqReaderDate(account.created_at))}</dd></div>
              <div><dt>更新</dt><dd>${esc(updated)}</dd></div>
            </dl>
          </div>
          <div class="pass-actions">
            <button class="zlibrary-action" data-zlibrary-detail="${id}" type="button" aria-haspopup="dialog">查看 / 编辑</button>
            <button class="zlibrary-action" data-zlibrary-row="${id}" type="button" ${account.status !== 'logged_in' || busy || disabled ? 'disabled' : ''}>${busy ? '查询中…' : '刷新'}</button>
          </div>
        </article>`;
      };
      const renderZLibraryAccount = () => {
        const host = $('zlibrary-account-editor');
        if (!host) return;
        const s = zlibraryAccountState, accounts = s.data?.accounts || [];
        const focus = host.contains(document.activeElement) ? document.activeElement : null;
        const focusAttr = focus?.getAttributeNames().find((key) => key.startsWith('data-zlibrary-'));
        const focusValue = focusAttr && focus.getAttribute(focusAttr);
        const filtered = zlibraryFilteredAccounts(), pageCount = Math.max(1,Math.ceil(filtered.length / 10));
        s.page = Math.min(s.page, pageCount - 1);
        const visible = zlibraryVisibleAccounts(), count = s.selected.size, disabled = s.mutating || s.loading;
        const inPage = visible.filter(a => s.selected.has(a.id)).length;
        const passes = visible.map(a => zlibraryPass(a,s.selected.has(a.id),s.busy.has(a.id),disabled)).join('');
        const empty = s.data?.message || (s.loading ? '正在读取账号…' : accounts.length ? '没有匹配的账号' : '暂无账号，点击添加导入现有账号');
        // 保留搜索框本身，更新额度或过滤列表时不中断中文输入法组词。
        if (!host.querySelector('.library-results')) host.innerHTML = `<header class="zlibrary-manager-tools">
          <div class="library-heading">
            <h2>ZLibrary 借阅证</h2>
            <button class="library-setup" type="button" id="zlibrary-registration-open" data-zlibrary-open="registration" aria-haspopup="dialog">
              <span aria-hidden="true" class="treasure key"></span>注册设置
            </button>
          </div>
          <button class="zlibrary-action is-primary" data-zlibrary-open="import" type="button" aria-haspopup="dialog" aria-label="添加 / 批量导入">添加 / <span class="wide-action">批量</span>导入</button>
          <button class="zlibrary-action" data-zlibrary-export type="button" aria-label="导出列表">导出<span class="wide-action">列表</span></button>
          <button class="zlibrary-action" data-zlibrary-open="help" type="button" aria-label="使用帮助" aria-haspopup="dialog"><span class="wide-action">使用</span>帮助</button>
          <button class="zlibrary-action" data-zlibrary-refresh type="button"></button>
          <label class="zlibrary-search"><input type="search" data-zlibrary-search aria-label="搜索账号、邮箱、备注或分组" placeholder="搜索账号" value="${esc(s.search)}"></label>
        </header><div class="library-results"></div>`;
        host.querySelector('[data-zlibrary-open="import"]').disabled = disabled;
        const refresh = host.querySelector('[data-zlibrary-refresh]');
        refresh.disabled = disabled;
        refresh.setAttribute('aria-label', s.loading ? '读取中' : '刷新列表');
        refresh.innerHTML = s.loading ? '读取中' : '刷新<span class="wide-action">列表</span>';
        host.querySelector('.library-results').innerHTML = `<div class="zlibrary-toolbar">
          <div class="zlibrary-tabs" role="group" aria-label="筛选账号">
            ${[['all','全部'],['available','可选'],['paused','限流'],['disabled','手动停用']].map(([key,label]) =>
              `<button class="zlibrary-tab ${s.filter === key ? 'is-active' : ''}" data-zlibrary-filter="${key}" type="button" aria-pressed="${s.filter === key}">${label}</button>`).join('')}
          </div>
          <select data-zlibrary-group aria-label="筛选分组"><option value="">全部分组</option>
            ${(s.data?.groups || []).map((g)=>`<option ${s.group === g ? 'selected' : ''}>${esc(g)}</option>`).join('')}
          </select>
        </div>
        <div class="zlibrary-bulk">
          <label><input type="checkbox" data-zlibrary-page-check aria-label="选择本页账号" ${visible.length && inPage === visible.length ? 'checked' : ''} ${disabled || !visible.length ? 'disabled' : ''}>本页全选</label>
          <span>已选 <strong>${count}</strong> / ${accounts.length}</span>
          <button class="zlibrary-action" data-zlibrary-select-all type="button">选择筛选结果</button>
          <button class="zlibrary-action" data-zlibrary-clear type="button">清空选择</button>
          <select data-zlibrary-bulk aria-label="批量操作" ${!count || disabled ? 'disabled' : ''}>
            <option value="">批量操作…</option><option value="refresh">刷新资料</option>
            <option value="enable">启用账号</option><option value="disable">停用账号</option>
            <option value="group">设置分组</option><option value="delete">移除本地账号</option>
          </select>
        </div>
        <section class="library-passes" aria-label="ZLibrary 账号列表">
          ${passes || `<div class="pass-empty"><span class="book-pet pet-3" aria-hidden="true"></span><p>${esc(empty)}</p></div>`}
        </section>
        <div class="zlibrary-footer">
          <span role="status">共 ${accounts.length} 个账号 · 自动轮询，限流时跳过，恢复后继续使用</span>
          <div class="zlibrary-pagination">
            <button class="zlibrary-action" data-zlibrary-page="-1" type="button" aria-label="上一页账号" ${s.page <= 0 ? 'disabled' : ''}>上一页</button>
            <span>${s.page+1} / ${pageCount}</span>
            <button class="zlibrary-action" data-zlibrary-page="1" type="button" aria-label="下一页账号" ${s.page + 1 >= pageCount ? 'disabled' : ''}>下一页</button>
          </div>
        </div>`;
        host.querySelector('[data-zlibrary-page-check]').indeterminate = inPage > 0 && inPage < visible.length;
        if (focusAttr && !focus.isConnected) {
          const next = Array.from(host.querySelectorAll('[' + focusAttr + ']')).find((el) => el.getAttribute(focusAttr) === focusValue);
          next?.focus({preventScroll:true});
        }

        host.querySelectorAll('[data-zlibrary-check]').forEach(n=>n.onchange=()=>{n.checked?s.selected.add(n.dataset.zlibraryCheck):s.selected.delete(n.dataset.zlibraryCheck);renderZLibraryAccount();});
        host.querySelector('[data-zlibrary-page-check]').onchange=(e)=>{visible.forEach(a=>e.target.checked?s.selected.add(a.id):s.selected.delete(a.id));renderZLibraryAccount();};
        host.querySelector('[data-zlibrary-select-all]').onclick=()=>{zlibraryFilteredAccounts().forEach(a=>s.selected.add(a.id));renderZLibraryAccount();};
        host.querySelector('[data-zlibrary-clear]').onclick=()=>{s.selected.clear();renderZLibraryAccount();};
        host.querySelector('[data-zlibrary-bulk]').onchange=(e)=>{const action=e.target.value;e.target.value='';if(action==='group')openZLibraryDialog('group');else if(action)void mutateZLibrary(action,[...s.selected]);};
        host.querySelectorAll('[data-zlibrary-filter]').forEach(n=>n.onclick=()=>{s.filter=n.dataset.zlibraryFilter;s.page=0;renderZLibraryAccount();void loadZLibraryVisibleProfiles(false);});
        host.querySelector('[data-zlibrary-group]').onchange=(e)=>{s.group=e.target.value;s.page=0;renderZLibraryAccount();void loadZLibraryVisibleProfiles(false);};
        host.querySelector('[data-zlibrary-search]').oninput=(e)=>{s.search=e.target.value;s.page=0;renderZLibraryAccount();void loadZLibraryVisibleProfiles(false);};
        host.querySelectorAll('[data-zlibrary-page]').forEach(button => {
          button.onclick = () => {
            s.page += Number(button.dataset.zlibraryPage);
            renderZLibraryAccount();
            const first = host.querySelector('.pass-title');
            first?.focus({preventScroll:true});
            host.querySelector('.library-passes')?.scrollIntoView({block:'start'});
            void loadZLibraryVisibleProfiles(false);
          };
        });
        host.querySelectorAll('[data-zlibrary-detail]').forEach(n=>n.onclick=()=>openZLibraryDialog('detail',n.dataset.zlibraryDetail));
        host.querySelectorAll('[data-zlibrary-open]').forEach(n=>n.onclick=()=>openZLibraryDialog(n.dataset.zlibraryOpen));
        host.querySelector('[data-zlibrary-refresh]').onclick=()=>{void loadZLibraryAccount(true);};
        host.querySelectorAll('[data-zlibrary-row]').forEach(n=>n.onclick=()=>{void refreshZLibraryRow(n.dataset.zlibraryRow,true);});
        host.querySelector('[data-zlibrary-export]').onclick=()=>{const chosen=count?accounts.filter(a=>s.selected.has(a.id)):accounts;const blob=new Blob([JSON.stringify(chosen.map(a=>({email:a.email,name:a.name,group:a.group||'',note:a.note||'',enabled:a.enabled!==false,status:zlibraryStatus(a),profile:a.profile||null})),null,2)],{type:'application/json'});const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='ZLibrary账号列表.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),0);};
      };
      const openZLibraryDialog = (kind,id='') => {
        closeZLibraryDialog();const s=zlibraryAccountState,a=s.data?.accounts?.find(x=>x.id===id),p=a?.profile||{},node=document.createElement('dialog'),focus=document.activeElement;
        node.className='zlibrary-dialog';node.setAttribute('aria-labelledby','zlibrary-dialog-title');
        const titles={detail:'借阅证详情',import:'添加 / 批量导入',group:'设置分组',help:'使用帮助',registration:'ZLibrary 注册设置'};
        node.dataset.kind = kind;
        let body='';
        if (kind === 'registration') {
          node.id = 'zlibrary-registration-dialog';
          body = '<div class="library-setup-note"><strong>所有机器人共用</strong>只在注册新账号时使用，导入已有账号无需设置。</div><div id="zlibrary-registration-config-editor" class="config-editor"></div>';
        }
        if (kind === 'detail' && a) {
          const info = [
            ['当前状态', zlibraryStatus(a)],
            ['每日额度', `剩余 ${zlibraryNumber(p.downloads_remaining)} / ${zlibraryNumber(p.downloads_limit)} · 已用 ${zlibraryNumber(p.downloads_today)}`],
            ['会员', zlibraryMembership(p)],
            ['邮箱验证', typeof p.email_confirmed === 'boolean' ? (p.email_confirmed ? '已验证' : '未验证') : '未知'],
            ['详细权限', '接口未返回'],
            ['资料更新', zlibraryUpdatedAt(p)],
          ];
          body = `<dl class="zlibrary-detail-grid">
              ${info.map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')}
            </dl>
            <div class="library-naming">
              <label>分组<input name="group" maxlength="40" value="${esc(a.group||'')}" placeholder="未分组"></label>
              <label>备注<input name="note" maxlength="200" value="${esc(a.note||'')}" placeholder="添加便于辨认的备注"></label>
            </div>
            <div class="zlibrary-dialog-actions">
              <button class="zlibrary-action is-delete" data-z-action="delete" type="button">移除本地账号</button>
              <button class="zlibrary-action" data-z-action="${a.enabled===false?'enable':'disable'}" type="button">${a.enabled===false?'启用账号':'停用账号'}</button>
              <button class="zlibrary-action is-primary" data-z-save type="button">保存资料</button>
            </div>`;
        }
        if(kind==='import')body='<p>导入已有账号，验证登录和额度后保存。相同邮箱更新原账号，不重复添加。</p><label>账号内容（每次最多 50 个）<textarea name="accounts" rows="7" spellcheck="false" autocomplete="off" placeholder="邮箱----密码（每行一个）\n或 JSON 数组：[{&quot;email&quot;:&quot;…&quot;,&quot;password&quot;:&quot;…&quot;}]"></textarea></label><label>从本地文件读取<input type="file" name="file" accept=".txt,.json,text/plain,application/json"></label><p>密码仅用于登录验证和后端保存，不回显。此入口不注册新账号。</p><button class="zlibrary-action is-primary" data-z-import type="button">验证并导入</button><pre class="zlibrary-import-result" aria-live="polite"></pre>';
        if(kind==='group')body=`<p>将已选 ${s.selected.size} 个账号移入分组，留空即移出分组。可输入新分组名。</p><label>分组名称<input name="group" maxlength="40" list="zlibrary-groups"></label><datalist id="zlibrary-groups">${(s.data?.groups||[]).map(g=>`<option value="${esc(g)}">`).join('')}</datalist><button class="zlibrary-action is-primary" data-z-group type="button">保存分组</button>`;
        if(kind==='help')body='<ol class="zlibrary-help"><li><strong>添加账号</strong><p>导入已有邮箱和密码，逐个验证成功才保存；也可由管理员发送“测试账号”新建账号并保留。</p></li><li><strong>自动账号池</strong><p>无需设置当前账号。搜索和下载自动轮询已启用的可用账号，下载前核实官方剩余额度；限流账号自动跳过。</p></li><li><strong>额度与恢复</strong><p>额度为零显示“限流”，自动跳过，不删除账号。后续使用时按冷却或跨日重新查询，官方确认额度恢复后复用。所有账号限流就等待，不因额度耗尽自动注册。</p></li><li><strong>批量管理</strong><p>勾选本页或全部筛选结果，批量刷新、启停、分组或移除；一次写操作最多 100 个。手动停用的账号不会随额度恢复而启用。</p></li><li><strong>登录与安全</strong><p>查询时使用保存的邮箱密码登录取得 Cookie，不假设固定失效时间。操作中的下载保持已绑定账号。移除只删除本插件保存记录；导出仅含列表资料，不含密码，不能作为登录备份。</p></li></ol>';
        const art = a ? zlibraryArt(a.id) : {registration:11,import:5,group:8,help:3}[kind];
        node.innerHTML = `<header>
            <span class="book-pet pet-${art}" aria-hidden="true"></span>
            <div><h2 id="zlibrary-dialog-title">${titles[kind]}</h2>${a ? `<p class="zlibrary-detail-email">${esc(a.email)}</p>` : ''}</div>
            <button class="qq-reader-modal-close" data-z-close type="button" aria-label="关闭账号窗口">×</button>
          </header>
          <div class="zlibrary-dialog-body">${body}</div>
          <p class="zlibrary-dialog-message" role="status"></p>`;
        document.body.append(node);
        if (kind === 'registration') {
          const config = snapshot?.config;
          renderConfigEditor('zlibrary-registration-config-editor', config?.fields, Boolean(config?.editable), field => field.category === 'zlibrary_account_settings');
          node.querySelector('.config-group h3')?.remove();
          for (const label of node.querySelectorAll('.config-field label')) {
            label.querySelector('.config-scope-label')?.remove();
            label.textContent = label.textContent.replace(/^ZLibrary\s*/i, '');
          }
        }
        s.modal = {node,focus};
        node.showModal();
        node.querySelector('[data-z-close]').onclick = closeZLibraryDialog;
        node.addEventListener('cancel',(e)=>{e.preventDefault();closeZLibraryDialog();});node.addEventListener('click',e=>{if(e.target===node){const r=node.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)closeZLibraryDialog();}});
        node.querySelector('[data-z-save]')?.addEventListener('click',()=>{void mutateZLibrary('edit',[id],{group:node.querySelector('[name=group]').value,note:node.querySelector('[name=note]').value});});
        node.querySelectorAll('[data-z-action]').forEach(n=>n.onclick=()=>{void mutateZLibrary(n.dataset.zAction,[id]);});
        node.querySelector('[data-z-group]')?.addEventListener('click',()=>{void mutateZLibrary('group',[...s.selected],{group:node.querySelector('[name=group]').value});});
        node.querySelector('[name=file]')?.addEventListener('change',async(e)=>{const file=e.target.files[0];if(!file)return;if(file.size>100000){node.querySelector('.zlibrary-dialog-message').textContent='文件过大，请限制在 100 KB 内';return;}const text=await file.text();if(s.modal?.node===node)node.querySelector('[name=accounts]').value=text;});
        node.querySelector('[data-z-import]')?.addEventListener('click',()=>{
          const input=node.querySelector('[name=accounts]');let accounts;try{const text=input.value.trim();accounts=text.startsWith('[')?JSON.parse(text):text.split(/\r?\n/).filter(x=>x.trim()).map(line=>{const i=line.indexOf('----');if(i<1)throw Error();return {email:line.slice(0,i).trim(),password:line.slice(i+4)};});if(!Array.isArray(accounts)||!accounts.length||accounts.length>50)throw Error();}catch(_){node.querySelector('.zlibrary-dialog-message').textContent='请输入有效 JSON 数组或每行“邮箱----密码”，最多 50 个';return;}void mutateZLibrary('import',[],{accounts});
        });
      };
      const mutateZLibrary = async (action,ids,extra={}) => {
        const s=zlibraryAccountState;if(s.mutating)return;
        if(action!=='import'&&(!ids.length||ids.length>100))return toast('每次请选择 1～100 个账号');
        if (action === 'delete') {
          const request = s.request, modal = s.modal;
          if (!await confirmAccountDelete('ZLibrary', `将从所有机器人移除所选的 ${ids.length} 个账号和本地备注，不会注销站点账号。`)) return;
          if (s.mutating || s.request !== request || s.modal !== modal || s.appid !== consoleAppid) return;
          if (!ids.every(id => s.data?.accounts?.some(row => row.id === id) && (modal || s.selected.has(id)))) return;
        }
        if(action==='refresh'){const queue=[...ids],request=s.request,appid=s.appid;await Promise.all([0,1].map(async()=>{while(queue.length&&request===s.request&&appid===s.appid)await refreshZLibraryRow(queue.shift(),true);}));return;}
        s.request+=1;s.abort?.abort();s.abort=new AbortController();s.busy.clear();
        const request=s.request,appid=s.appid,generation=consoleGeneration,modal=s.modal?.node;s.mutating=true;renderZLibraryAccount();modal?.querySelectorAll('button,input,textarea').forEach(n=>{n.disabled=true;});
        if(modal)modal.querySelector('.zlibrary-dialog-message').textContent=action==='import'?'正在验证账号，请稍候…':'正在保存…';
        try{const data=await api(`zlibrary-accounts/${action==='import'?'import':'manage'}`,{method:'POST',body:JSON.stringify(action==='import'?extra:{action,ids,...extra}),signal:s.abort?.signal,botAppid:appid});if(!zlibraryRequestCurrent(request,appid,generation))return;
          s.data=data;s.loadedAt=Date.now();s.selected=new Set([...s.selected].filter(id=>data.accounts.some(a=>a.id===id)));toast(data.message||'已保存');
          if(action==='import'&&s.modal?.node===modal){modal.querySelector('[name=accounts]').value='';modal.querySelector('[name=file]').value='';modal.querySelector('.zlibrary-import-result').textContent=(data.results||[]).map(r=>`${r.success?'✓':'×'} ${r.email}：${r.message}`).join('\n');modal.querySelector('.zlibrary-dialog-message').textContent=data.message||'导入结束';}
          else closeZLibraryDialog();
        }catch(error){if(!zlibraryRequestCurrent(request,appid,generation)||error.name==='AbortError')return;if(error.status===401)showAuthError(error);else if(modal&&s.modal?.node===modal)modal.querySelector('.zlibrary-dialog-message').textContent=error.message;else toast(error.message);}
        finally{if(zlibraryRequestCurrent(request,appid,generation)){s.mutating=false;renderZLibraryAccount();if(modal&&s.modal?.node===modal)modal.querySelectorAll('button,input,textarea').forEach(n=>{n.disabled=false;});}}
      };
      const zlibraryRequestCurrent = (request, appid, generation) => request === zlibraryAccountState.request && appid === consoleAppid && generation === consoleGeneration && activeView === 'bot' && document.visibilityState !== 'hidden';
      const refreshZLibraryRow = async (id, force = false) => {
        const state = zlibraryAccountState, account = state.data?.accounts?.find((row) => row.id === id);
        if (!account || account.status !== 'logged_in' || state.busy.has(id) || !state.abort || !zlibraryRequestCurrent(state.request, state.appid, consoleGeneration)) return;
        if (!force && account.profile && Date.now()/1000 - (account.profile.last_attempt_at || account.profile.checked_at || 0) < 300) return;
        const request = state.request, appid = state.appid, generation = consoleGeneration;
        state.busy.add(id); state.rowErrors.delete(id); renderZLibraryAccount();
        try {
          const path = force ? 'zlibrary-account/refresh' : 'zlibrary-account';
          const data = await api(`${path}?account_id=${encodeURIComponent(id)}`, {method:force ? 'POST' : 'GET', signal:state.abort.signal, botAppid:appid});
          if (!zlibraryRequestCurrent(request, appid, generation)) return;
          if (data.account?.id === id && data.profile) {
            account.profile = data.profile; account.quota_paused = data.account.quota_paused === true;
          }
          else state.rowErrors.add(id);
        } catch (error) {
          if (!zlibraryRequestCurrent(request, appid, generation) || error.name === 'AbortError') return;
          account.profile = null; state.rowErrors.add(id);
          if (error.status === 401) showAuthError(error);
        } finally {
          if (zlibraryRequestCurrent(request, appid, generation)) { state.busy.delete(id); renderZLibraryAccount(); }
        }
      };
      const loadZLibraryVisibleProfiles = async (force) => {
        const state = zlibraryAccountState, request = state.request;
        const queue = zlibraryVisibleAccounts().filter((account) => account.status === 'logged_in' && (force || !account.profile)).map((account) => account.id);
        const worker = async () => { while (queue.length && request === state.request) await refreshZLibraryRow(queue.shift(), force); };
        await Promise.all([worker(), worker()]);
      };
      const loadZLibraryAccount = async (force = false) => {
        if (!consoleAppid || activeView !== 'bot' || document.visibilityState === 'hidden') return;
        const state = zlibraryAccountState;
        if (state.modal || state.mutating || (state.loading && !force)) return;
        if (!force && state.appid === consoleAppid && state.data && Date.now() - state.loadedAt < 60000) {
          if (!state.abort) state.abort = new AbortController(); renderZLibraryAccount(); void loadZLibraryVisibleProfiles(false); return;
        }
        stopZLibraryAccount(); state.abort = new AbortController();
        const request = state.request, appid = consoleAppid, generation = consoleGeneration;
        if (state.appid !== appid) { state.data = null; state.page = 0; state.loadedAt = 0; state.selected.clear(); state.group = ''; }
        state.appid = appid; state.loading = true; state.rowErrors.clear(); renderZLibraryAccount();
        try {
          const data = await api('zlibrary-accounts', {signal:state.abort.signal, botAppid:appid});
          if (!zlibraryRequestCurrent(request, appid, generation)) return;
          state.data = data; state.selected = new Set([...state.selected].filter(id => data.accounts.some(a => a.id === id))); state.loadedAt = Date.now(); state.page = Math.min(state.page, Math.max(0, Math.ceil(zlibraryFilteredAccounts().length / 10) - 1));
        } catch (error) {
          if (!zlibraryRequestCurrent(request, appid, generation) || error.name === 'AbortError') return;
          state.data = {accounts:[], message:'账号列表暂不可用，请稍后刷新'};
          if (error.status === 401) showAuthError(error);
        } finally {
          if (zlibraryRequestCurrent(request, appid, generation)) { state.loading = false; renderZLibraryAccount(); void loadZLibraryVisibleProfiles(force); }
        }
      };
      const qqReader = {auth:null, detailId:'', adding:false, method:'cookie', scanId:'', image:'', scanMessage:'', scanStatus:'', scanTimer:null, scanSchedule:null, scanGeneration:0, scanIntent:0, scanStarting:false, scanCancel:null, keyRequest:0, keyShown:false, request:0, mutation:false, modalFocus:null, modalGeneration:0, modalOverflow:null, modalRestoreFocus:true, appOperation:'', appAppid:'', appGeneration:0, appBusy:false, appStatus:'', appMessage:'', appRetryAt:0, appExpiresAt:0, appTimer:null, appCaptcha:null, appCaptchaLoading:false, appCancel:null};
      const qqReaderMethods = ['cookie', 'scan', 'phone', 'password'];
      const qqReaderAccount = (id = qqReader.detailId) => (qqReader.auth?.accounts || []).find((account) => String(account.id) === String(id));
      const qqReaderEditable = () => Boolean(qqReader.auth?.editable);
      const qqReaderDate = (value) => {
        if (value === null || value === undefined || value === '') return '未返回';
        const numeric = Number(value);
        const date = new Date(Number.isFinite(numeric) && numeric > 0 ? (numeric < 100000000000 ? numeric * 1000 : numeric) : value);
        return Number.isNaN(date.getTime()) ? '未返回' : date.toLocaleString('zh-CN', {hour12:false});
      };
      const qqReaderVip = (account) => {
        if (account?.auth_status === 'invalid') return {label:'登录已失效，请重新登录', active:false, expires:'—'};
        const vip = account?.vip || {};
        return {label:vip.available === false || typeof vip.is_vip !== 'boolean' ? '会员状态待查询' : vip.is_vip ? String(vip.vip_type || 'VIP会员') : '非VIP', active:vip.available !== false && vip.is_vip === true, expires:vip.vip_expire_text || (vip.vip_expire_at ? qqReaderDate(vip.vip_expire_at) : vip.is_vip === false ? '—' : '未返回')};
      };
      const readerAccountCard = (account, service, editable, expanded) => {
        const qq = service === 'qq-reader', active = account.enabled !== false;
        const name = account.nickname || (qq ? '书友用户' : '晋江读者');
        const ident = qq ? '账号 ' + (account.ywguid || '待查询') : '读者 ' + (account.readerId || '待查询');
        const portrait = qq ? qqReaderAvatarHtml(account) : `<span class="qq-reader-avatar" aria-hidden="true">${esc(Array.from(name)[0] || '晋')}</span>`;
        const state = account.selected ? '当前使用' : active ? '已启用' : '已停用';
        const vip = qq && qqReaderVip(account);
        const membership = qq
          ? `<span class="${vip.active ? 'is-vip' : ''}">${esc(vip.label)}</span><small>到期 ${esc(vip.expires)}</small>
             ${account.auth_status === 'invalid' && qqReaderEditable() ? `<button class="outline-button" type="button" data-qq-reader-relogin="${esc(account.id)}" ${qqReader.mutation ? 'disabled' : ''}>重新登录</button>` : ''}`
          : `<span class="${account.auth_status === 'invalid' ? 'reader-expired' : ''}">${esc(jinjiangLoginLabel(account))}</span>`;
        return `<article class="qq-reader-account ${account.selected ? 'is-current' : ''} ${!active ? 'is-disabled' : ''}">
          <div class="qq-reader-account-top">
            <span class="book-pet pet-${qq ? 4 : 8}" aria-hidden="true"></span>
            <span class="tag ${account.selected ? 'ok' : !active ? 'off' : ''}">${state}</span>
            <button class="switch qq-reader-account-switch ${active ? 'on' : ''}" type="button" data-${service}-enable="${esc(account.id)}"
              aria-label="${active ? '停用' : '启用'}${esc(name)}" aria-pressed="${active}" ${editable ? '' : 'disabled'}><span></span></button>
          </div>
          <button class="qq-reader-account-open" type="button" data-${service}-open="${esc(account.id)}" aria-haspopup="dialog" aria-expanded="${expanded}">
            ${portrait}<span><strong>${esc(name)}</strong><small>${esc(ident)}</small></span>
            <span class="qq-reader-arrow">详情 <b aria-hidden="true">›</b></span>
          </button>
          <div class="qq-reader-account-vip">${membership}</div>
        </article>`;
      };
      const qqReaderAvatarHtml = (account) => {
        const name = String(account?.nickname || '书友');
        const raw = safeMediaUrl(String(account?.avatar_url || ''));
        const source = raw ? botApiUrl(`message/media?src=${encodeURIComponent(raw)}&mode=image`) : '';
        return `<span class="qq-reader-avatar" aria-hidden="true"><span>${esc(Array.from(name.trim())[0] || '阅')}</span>${source ? `<img src="${esc(source)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">` : ''}</span>`;
      };
      const hideQQReaderKey = () => {
        qqReader.keyRequest += 1;
        qqReader.keyShown = false;
        const input = $('qq-reader-key');
        if (input) { input.value = ''; input.type = 'password'; }
        const button = $('qq-reader-key-toggle');
        if (button) { button.disabled = false; button.textContent = '显示密钥'; button.setAttribute('aria-pressed', 'false'); }
      };
      const updateQQReaderScan = () => {
        const image = $('qq-reader-qr-image');
        if (image) { if (qqReader.image) { image.src = qqReader.image; image.hidden = false; } else { image.removeAttribute('src'); image.hidden = true; } }
        if ($('qq-reader-qr-message')) $('qq-reader-qr-message').textContent = qqReader.scanMessage || '使用 QQ、微信或 QQ阅读扫码，并在手机上确认登录。';
        if ($('qq-reader-scan-cancel')) $('qq-reader-scan-cancel').hidden = !qqReader.scanId && !qqReader.scanStarting;
        if ($('qq-reader-scan-start')) { $('qq-reader-scan-start').disabled = !qqReaderEditable() || qqReader.scanStarting || Boolean(qqReader.scanCancel); $('qq-reader-scan-start').textContent = qqReader.scanStarting ? '正在获取二维码' : qqReader.scanId ? '更换二维码' : '获取二维码'; }
      };
      const pauseQQReaderScanPoll = () => {
        clearTimeout(qqReader.scanTimer);
        qqReader.scanTimer = null;
      };
      const stopQQReaderScan = async (clearMessage = true) => {
        const appid = consoleAppid;
        const scanId = qqReader.scanId;
        const starting = qqReader.scanStarting;
        const previousCancel = qqReader.scanCancel;
        qqReader.scanIntent += 1;
        qqReader.scanGeneration += 1;
        qqReader.scanStarting = false;
        qqReader.scanId = '';
        qqReader.image = '';
        qqReader.scanStatus = '';
        qqReader.scanSchedule = null;
        pauseQQReaderScanPoll();
        if (clearMessage) qqReader.scanMessage = '';
        updateQQReaderScan();
        if (scanId || starting) {
          const cancellation = (async () => {
            if (previousCancel) await previousCancel;
            try { await api('qq-reader-auth/scan', {method:'DELETE', body:JSON.stringify({scan_id:scanId}), botAppid:appid, scopeCleanup:true}); } catch (_) {}
          })();
          qqReader.scanCancel = cancellation;
          updateQQReaderScan();
          try { await cancellation; } finally { if (qqReader.scanCancel === cancellation) { qqReader.scanCancel = null; updateQQReaderScan(); } }
        } else if (previousCancel) {
          await previousCancel;
        }
      };
      const clearQQReaderAppInputs = () => {
        ['qq-reader-phone', 'qq-reader-phone-code', 'qq-reader-app-account', 'qq-reader-app-password'].forEach((id) => { if ($(id)) $(id).value = ''; });
      };
      const destroyQQReaderAppCaptcha = () => {
        try { qqReader.appCaptcha?.destroy(); } catch (_) {}
        qqReader.appCaptcha = null;
        const container = $('qq-reader-app-captcha');
        if (container) { container.replaceChildren(); container.hidden = true; }
      };
      const updateQQReaderApp = () => {
        clearTimeout(qqReader.appTimer); qqReader.appTimer = null;
        const appMethod = ['phone', 'password'].includes(qqReader.method);
        const remaining = Math.max(0, Math.ceil((qqReader.appRetryAt - Date.now()) / 1000));
        const disabled = !qqReaderEditable() || qqReader.mutation || qqReader.appBusy || Boolean(qqReader.appCancel);
        if ($('qq-reader-app-status')) { $('qq-reader-app-status').hidden = !appMethod; $('qq-reader-app-status').textContent = qqReader.appMessage; }
        if ($('qq-reader-phone')) $('qq-reader-phone').disabled = disabled || Boolean(qqReader.appOperation);
        if ($('qq-reader-phone-code')) $('qq-reader-phone-code').disabled = disabled || qqReader.appStatus !== 'sent';
        if ($('qq-reader-send-code')) { $('qq-reader-send-code').disabled = disabled || remaining > 0 || qqReader.appStatus === 'challenge'; $('qq-reader-send-code').textContent = remaining ? `${remaining} 秒后可重发` : '发送验证码'; }
        if ($('qq-reader-phone-login')) $('qq-reader-phone-login').disabled = disabled || qqReader.appStatus !== 'sent';
        if ($('qq-reader-password-login')) $('qq-reader-password-login').disabled = disabled || Boolean(qqReader.appOperation);
        for (const id of ['qq-reader-app-account', 'qq-reader-app-password']) if ($(id)) $(id).disabled = disabled || Boolean(qqReader.appOperation);
        if ($('qq-reader-app-verify')) { $('qq-reader-app-verify').hidden = !appMethod || qqReader.appStatus !== 'challenge'; $('qq-reader-app-verify').disabled = disabled || qqReader.appCaptchaLoading; }
        if ($('qq-reader-app-cancel')) { $('qq-reader-app-cancel').hidden = !appMethod || !qqReader.appOperation; $('qq-reader-app-cancel').disabled = Boolean(qqReader.appCancel); }
        if (qqReader.appOperation && appMethod) {
          if (qqReader.appExpiresAt && Date.now() >= qqReader.appExpiresAt && !qqReader.appBusy) {
            qqReader.appMessage = '登录过程已过期，请重新开始。'; void stopQQReaderApp(false); return;
          }
          qqReader.appTimer = setTimeout(updateQQReaderApp, 1000);
        }
      };
      const stopQQReaderApp = async (clearMessage = true, clearInputs = true, keepalive = false) => {
        const operationId = qqReader.appOperation;
        const appid = qqReader.appAppid || consoleAppid;
        const previous = qqReader.appCancel;
        qqReader.appGeneration += 1;
        qqReader.appOperation = ''; qqReader.appAppid = ''; qqReader.appBusy = false;
        qqReader.appStatus = ''; qqReader.appRetryAt = 0; qqReader.appExpiresAt = 0; qqReader.appCaptchaLoading = false;
        clearTimeout(qqReader.appTimer); qqReader.appTimer = null;
        destroyQQReaderAppCaptcha();
        if (clearInputs) clearQQReaderAppInputs();
        if (clearMessage) qqReader.appMessage = '';
        if (operationId) {
          const cancellation = (async () => {
            if (previous) await previous;
            try {
              const options = {method:'DELETE', headers:{'Content-Type':'application/json'}, body:JSON.stringify({operation_id:operationId})};
              if (keepalive) await fetch(botApiUrl('qq-reader-auth/app-login', appid), {...options, credentials:'same-origin', cache:'no-store', keepalive:true});
              else await api('qq-reader-auth/app-login', {...options, botAppid:appid, scopeCleanup:true});
            } catch (_) {}
          })();
          qqReader.appCancel = cancellation;
          updateQQReaderApp();
          try { await cancellation; } finally { if (qqReader.appCancel === cancellation) { qqReader.appCancel = null; updateQQReaderApp(); } }
        } else { updateQQReaderApp(); if (previous) await previous; }
      };
      let qqReaderCaptchaScript = null;
      const loadQQReaderCaptcha = () => {
        if (typeof window.TencentCaptcha === 'function') return Promise.resolve();
        if (!qqReaderCaptchaScript) {
          qqReaderCaptchaScript = new Promise((resolve, reject) => {
            const script = document.createElement('script');
            const timer = setTimeout(() => { script.remove(); reject(new Error('官方验证组件加载失败，请稍后重试')); }, 12000);
            script.src = 'https://turing.captcha.qcloud.com/TCaptcha.js'; script.async = true; script.referrerPolicy = 'no-referrer';
            script.onload = () => { clearTimeout(timer); if (typeof window.TencentCaptcha === 'function') resolve(); else { script.remove(); reject(new Error('官方验证组件暂不可用')); } };
            script.onerror = () => { clearTimeout(timer); script.remove(); reject(new Error('官方验证组件加载失败，请稍后重试')); };
            document.head.appendChild(script);
          }).catch((error) => { qqReaderCaptchaScript = null; throw error; });
        }
        return qqReaderCaptchaScript;
      };
      let qqReaderOperationTime = 0;
      const newQQReaderAppOperation = () => {
        const bytes = new Uint8Array(16); crypto.getRandomValues(bytes);
        qqReaderOperationTime = Math.max(Date.now(), qqReaderOperationTime + 1);
        return `${qqReaderOperationTime}_${Array.from(bytes, (value) => value.toString(16).padStart(2, '0')).join('')}`;
      };
      const submitQQReaderApp = async (action, payload = {}) => {
        if (!qqReaderEditable() || !qqReader.adding || qqReader.mutation || qqReader.appBusy || qqReader.appCancel) return;
        const starting = ['send-code', 'password'].includes(action);
        if (starting && qqReader.appOperation) return;
        if (!starting && !qqReader.appOperation) return;
        const appid = consoleAppid, scope = consoleGeneration, accountId = qqReader.detailId;
        const method = qqReader.method, modalGeneration = qqReader.modalGeneration;
        if (starting) { qqReader.appOperation = newQQReaderAppOperation(); qqReader.appAppid = appid; qqReader.appExpiresAt = Date.now() + 300000; }
        const operationId = qqReader.appOperation, generation = ++qqReader.appGeneration;
        const current = () => operationId === qqReader.appOperation && generation === qqReader.appGeneration
          && appid === consoleAppid && scope === consoleGeneration && accountId === qqReader.detailId
          && method === qqReader.method && modalGeneration === qqReader.modalGeneration && qqReader.adding && activeView === 'bot';
        qqReader.appBusy = true;
        qqReader.appMessage = action === 'send-code' ? '正在申请短信验证码…' : action === 'challenge' ? '正在提交官方安全验证…' : '正在登录并保存账号…';
        updateQQReaderApp();
        payload.operation_id = operationId;
        if (starting && accountId) payload.account_id = accountId;
        try {
          const request = api(`qq-reader-auth/app-login/${action}`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
          for (const name of Object.keys(payload)) delete payload[name];
          const result = await request;
          if (!current()) {
            try { await api('qq-reader-auth/app-login', {method:'DELETE', headers:{'Content-Type':'application/json'}, body:JSON.stringify({operation_id:operationId}), botAppid:appid, scopeCleanup:true}); } catch (_) {}
            return;
          }
          if (result.operation_id !== operationId) throw new Error('登录状态已更新，请重新开始');
          if (result.status === 'success') {
            const cleanup = stopQQReaderApp();
            const completedGeneration = qqReader.appGeneration;
            await cleanup;
            if (completedGeneration !== qqReader.appGeneration || !qqReader.adding || method !== qqReader.method || scope !== consoleGeneration || appid !== consoleAppid || accountId !== qqReader.detailId || modalGeneration !== qqReader.modalGeneration || activeView !== 'bot') return;
            qqReader.adding = false; qqReader.detailId = ''; syncQQReaderModal();
            await loadQQReaderAccounts();
            if (scope === consoleGeneration && appid === consoleAppid && activeView === 'bot') toast(accountId ? '账号已重新登录' : 'QQ阅读账号已添加并切换');
            return;
          }
          qqReader.appExpiresAt = Date.now() + Math.max(0, Math.min(300, Number(result.expires_in) || 0)) * 1000;
          if (result.status === 'sent') {
            qqReader.appStatus = 'sent'; qqReader.appRetryAt = Date.now() + Math.max(1, Math.min(300, Number(result.retry_after) || 60)) * 1000;
            qqReader.appMessage = '短信验证码已发送，请在有效期内填写。';
          } else if (result.status === 'challenge' && result.captcha_app_id === '1600000770') {
            qqReader.appStatus = 'challenge'; qqReader.appMessage = '请完成下方官方安全验证，验证成功后继续当前登录步骤。';
          } else throw new Error('当前验证步骤暂不支持，请在官方QQ阅读App完成验证后重试');
        } catch (error) {
          for (const name of Object.keys(payload)) delete payload[name];
          if (!current()) return;
          qqReader.appMessage = error.status ? error.message : '登录结果未确认，请稍后重新开始，勿连续重复提交。';
          await stopQQReaderApp(false);
          if (error.status === 401) showAuthError(error);
        } finally {
          if (current()) {
            qqReader.appBusy = false; updateQQReaderApp();
            if (qqReader.appStatus === 'sent') $('qq-reader-phone-code')?.focus({preventScroll:true});
            if (qqReader.appStatus === 'challenge') void showQQReaderAppCaptcha();
          }
        }
      };
      const showQQReaderAppCaptcha = async () => {
        if (qqReader.appStatus !== 'challenge' || qqReader.appBusy || qqReader.appCaptchaLoading || !qqReader.adding) return;
        const generation = qqReader.appGeneration, operationId = qqReader.appOperation;
        const appid = consoleAppid, method = qqReader.method;
        const current = () => generation === qqReader.appGeneration && operationId === qqReader.appOperation
          && appid === consoleAppid && method === qqReader.method && qqReader.adding && qqReader.appStatus === 'challenge' && activeView === 'bot';
        qqReader.appCaptchaLoading = true; updateQQReaderApp();
        try {
          await loadQQReaderCaptcha();
          if (!current()) return;
          destroyQQReaderAppCaptcha();
          $('qq-reader-app-captcha').hidden = false;
          qqReader.appCaptcha = new window.TencentCaptcha($('qq-reader-app-captcha'), '1600000770', (result) => {
            if (!current()) return;
            if (result?.ret !== 0 || typeof result.ticket !== 'string' || !result.ticket || result.ticket.length > 4096 || typeof result.randstr !== 'string' || !result.randstr || result.randstr.length > 256) {
              qqReader.appMessage = '官方安全验证未完成，可点击按钮重新验证。'; updateQQReaderApp(); return;
            }
            destroyQQReaderAppCaptcha();
            void submitQQReaderApp('challenge', {ticket:result.ticket, randstr:result.randstr});
          }, {type:'embed', bizState:''});
          qqReader.appCaptcha.show();
        } catch (_) {
          if (current()) { qqReader.appMessage = '官方验证组件加载失败，请重试，或在官方QQ阅读App完成验证后登录。'; updateQQReaderApp(); }
        } finally { if (current()) { qqReader.appCaptchaLoading = false; updateQQReaderApp(); } }
      };
      const sendQQReaderPhoneCode = async () => {
        if (qqReader.appBusy || qqReader.appCancel || qqReader.appRetryAt > Date.now()) return;
        const phone = $('qq-reader-phone')?.value.trim() || '';
        if (!/^1[0-9]{10}$/.test(phone)) return toast('请填写国内11位手机号');
        const scope = consoleGeneration, appid = consoleAppid, modalGeneration = qqReader.modalGeneration;
        await stopQQReaderApp(false, false);
        if (scope !== consoleGeneration || appid !== consoleAppid || modalGeneration !== qqReader.modalGeneration || qqReader.method !== 'phone' || !qqReader.adding) return;
        void submitQQReaderApp('send-code', {phone});
      };
      const loginQQReaderPhone = (event) => {
        event.preventDefault();
        const code = $('qq-reader-phone-code')?.value.trim() || '';
        if (!code || code.length > 16) return toast('请填写收到的短信验证码');
        if ($('qq-reader-phone-code')) $('qq-reader-phone-code').value = '';
        void submitQQReaderApp('phone', {code});
      };
      const loginQQReaderPassword = (event) => {
        event.preventDefault();
        const input = $('qq-reader-app-password');
        const account = $('qq-reader-app-account')?.value.trim() || '';
        const password = input?.value || '';
        if (input) input.value = '';
        if (!account || !password) return toast('请填写账号和密码');
        void submitQQReaderApp('password', {account, password});
      };

      const rememberQQReaderFocus = (target) => {
        qqReader.modalFocus = {node:target, id:target?.id || '', accountId:target?.dataset?.qqReaderOpen || target?.dataset?.qqReaderRelogin || ''};
        qqReader.modalRestoreFocus = true;
      };
      const qqReaderModalFocusable = () => [...($('qq-reader-account-dialog')?.querySelectorAll('button,input,select,textarea,a[href],iframe,[tabindex]') || [])].filter((node) => !node.disabled && node.tabIndex >= 0 && node.getClientRects().length);
      const qqReaderModalKeydown = (event) => {
        if ($('account-delete-dialog')?.open) return;
        const modal = $('qq-reader-account-dialog');
        if (!modal?.open) return;
        if (event.key === 'Escape') { event.preventDefault(); event.stopImmediatePropagation(); backQQReaderList(); return; }
        if (event.key !== 'Tab') return;
        event.stopPropagation();
        const nodes = qqReaderModalFocusable();
        if (!nodes.length) { event.preventDefault(); modal.focus({preventScroll:true}); return; }
        const current = nodes.indexOf(document.activeElement);
        if (event.shiftKey && current <= 0) { event.preventDefault(); nodes.at(-1).focus(); }
        else if (!event.shiftKey && (current < 0 || current === nodes.length - 1)) { event.preventDefault(); nodes[0].focus(); }
      };
      const syncQQReaderModal = () => {
        const modal = $('qq-reader-account-dialog');
        if (!modal) return;
        const wanted = (qqReader.adding || Boolean(qqReaderAccount())) && activeView === 'bot';
        if ($('qq-reader-modal-title')) {
          $('qq-reader-modal-title').textContent = !qqReader.adding ? 'QQ阅读账号详情'
            : qqReader.detailId ? '重新登录QQ阅读账号' : '添加QQ阅读账号';
        }
        if (wanted && !modal.open) {
          qqReader.modalGeneration += 1;
          qqReader.modalOverflow = document.body.style.overflow;
          document.body.style.overflow = 'hidden';
          modal.showModal();
          document.addEventListener('keydown', qqReaderModalKeydown, true);
        } else if (!wanted && (modal.open || qqReader.modalOverflow !== null)) {
          const generation = ++qqReader.modalGeneration;
          const previous = qqReader.modalFocus;
          const restore = qqReader.modalRestoreFocus;
          qqReader.modalFocus = null;
          if ($('toast')?.parentElement === modal) document.body.appendChild($('toast'));
          if (modal.open) modal.close();
          if (qqReader.modalOverflow !== null) document.body.style.overflow = qqReader.modalOverflow;
          qqReader.modalOverflow = null;
          document.removeEventListener('keydown', qqReaderModalKeydown, true);
          if (restore) queueMicrotask(() => {
            if (generation !== qqReader.modalGeneration || modal.open || activeView !== 'bot' || document.visibilityState === 'hidden') return;
            const target = previous?.accountId ? document.querySelector(`[data-qq-reader-open="${CSS.escape(previous.accountId)}"]`) : previous?.id ? $(previous.id) : previous?.node;
            (target?.isConnected && !target.disabled ? target : $('qq-reader-add'))?.focus({preventScroll:true});
          });
        }
      };
      const renderQQReaderDetail = () => {
        const detail = $('qq-reader-detail');
        if (!detail) return;
        const focusedId = detail.contains(document.activeElement) ? document.activeElement.id : '';
        hideQQReaderKey();
        const account = qqReaderAccount();
        detail.hidden = !account || qqReader.adding;
        if (detail.hidden) { detail.innerHTML = ''; return; }
        const vip = qqReaderVip(account);
        detail.innerHTML = `<div class="qq-reader-detail-head">${qqReaderAvatarHtml(account)}<div class="qq-reader-detail-copy"><strong>${esc(account.nickname || '书友用户')}</strong><small>账号 ${esc(account.ywguid || '')}</small></div><button class="outline-button" id="qq-reader-profile-refresh" type="button" ${qqReaderEditable() ? '' : 'disabled'}>刷新资料</button></div><dl class="qq-reader-profile"><div><dt>登录状态</dt><dd>${account.auth_status === 'invalid' ? '已失效，请重新登录' : account.auth_status === 'valid' ? '已验证' : '待验证'}</dd></div><div><dt>自动续期</dt><dd>${account.renewal_available ? '已保存长期会话' : '未取得长期会话，暂不支持自动续期'}</dd></div><div><dt>会员状态</dt><dd>${vip.active ? '已开通' : account.vip?.available !== false && account.vip?.is_vip === false ? '未开通' : '待查询'}</dd></div><div><dt>会员类型</dt><dd>${esc(vip.label)}</dd></div><div><dt>到期时间</dt><dd>${esc(vip.expires)}</dd></div><div><dt>资料更新</dt><dd>${esc(qqReaderDate(account.profile_updated_at))}</dd></div></dl><p class="qq-reader-field-hint">${account.renewal_available ? '已保存官方续期凭据，是否续期成功仍以官方结果为准。' : '登录验证只检查当前凭据。自动续期需要官方返回长期会话，可重新登录尝试获取；官方未返回时无法开启。'}</p><div class="qq-reader-key-row"><label for="qq-reader-key">ywkey / usid</label><div><input id="qq-reader-key" type="password" readonly autocomplete="off" placeholder="点击显示密钥" aria-label="已保存的QQ阅读密钥"><button class="outline-button" id="qq-reader-key-toggle" type="button" aria-pressed="false" ${qqReaderEditable() ? '' : 'disabled'}>显示密钥</button></div></div><div class="qq-auth-actions">${(account.auth_status === 'invalid' || !account.renewal_available) && qqReaderEditable() ? '<button class="primary-button" type="button" id="qq-reader-relogin">重新登录</button>' : ''}<button class="outline-button" type="button" id="qq-reader-select" ${!qqReaderEditable() || account.enabled === false || account.selected ? 'disabled' : ''}>${account.selected ? '当前使用账号' : '切换到此账号'}</button><button class="qq-reader-delete" type="button" id="qq-reader-delete" ${qqReaderEditable() ? '' : 'disabled'}>删除账号</button></div>`;
        $('qq-reader-relogin')?.addEventListener('click', () => openQQReaderLogin(account.id));
        $('qq-reader-profile-refresh')?.addEventListener('click', (event) => mutateQQReader('refresh', account.id, {}, event.currentTarget, '账号资料已刷新'));
        $('qq-reader-key-toggle')?.addEventListener('click', showQQReaderKey);
        $('qq-reader-select')?.addEventListener('click', (event) => mutateQQReader('select', account.id, {}, event.currentTarget, '当前账号已切换'));
        $('qq-reader-delete')?.addEventListener('click', (event) => deleteQQReaderAccount(account.id, event.currentTarget));
        if (focusedId && $('qq-reader-account-dialog')?.open) $(focusedId)?.focus({preventScroll:true});
      };
      const renderQQAuthEditor = (auth) => {
        const node = $('qq-auth-editor');
        if (!node || !auth || !Array.isArray(auth.accounts)) return;
        qqReader.auth = {...auth, accounts:auth.accounts.map((account) => ({...account, selected:String(account.id) === String(auth.selected_id || '')}))};
        if (!qqReader.adding && qqReader.detailId && !qqReaderAccount()) qqReader.detailId = '';
        if (!$('qq-reader-accounts')) {
          node.innerHTML = `<div id="qq-reader-list"><div class="qq-reader-toolbar"><span id="qq-reader-summary"></span><button class="outline-button" id="qq-reader-add" type="button">添加账号</button></div><div id="qq-reader-accounts" class="qq-reader-accounts"></div></div><dialog id="qq-reader-account-dialog" class="qq-reader-modal reader-dialog" aria-labelledby="qq-reader-modal-title" aria-modal="true" tabindex="-1"><div class="qq-reader-modal-head"><h3 id="qq-reader-modal-title">QQ阅读账号详情</h3><button class="qq-reader-modal-close" id="qq-reader-modal-close" type="button" aria-label="关闭账号窗口">×</button></div><div class="qq-reader-modal-body"><section id="qq-reader-detail" class="qq-reader-detail" hidden></section><section id="qq-reader-add-panel" class="qq-reader-add-panel" hidden><p id="qq-reader-relogin-target" class="qq-reader-field-hint" hidden></p><div class="qq-auth-tabs" role="group" aria-label="选择QQ阅读登录方式"><button class="qq-auth-tab active" id="qq-reader-method-cookie" type="button" aria-pressed="true">手动配置</button><button class="qq-auth-tab" id="qq-reader-method-scan" type="button" aria-pressed="false">扫码登录</button><button class="qq-auth-tab" id="qq-reader-method-phone" type="button" aria-pressed="false">手机验证码</button><button class="qq-auth-tab" id="qq-reader-method-password" type="button" aria-pressed="false">账号密码</button></div><div id="qq-reader-manual-panel"><label class="qq-reader-field-label" for="qq-reader-cookie">Cookie</label><textarea id="qq-reader-cookie" class="qq-reader-cookie" rows="3" autocomplete="off" spellcheck="false" placeholder="粘贴含 ywguid / ywkey 的 Cookie"></textarea><p class="qq-reader-field-hint">也可以跳过 Cookie，直接填写下方账号 ID 和密钥。</p><div class="qq-auth-row"><div><label for="qq-ywguid" class="qq-reader-field-label">账号 ID</label><input type="text" id="qq-ywguid" placeholder="ywguid / uid" autocomplete="off" aria-label="QQ阅读账号ID"></div><div><label for="qq-ywkey" class="qq-reader-field-label">账号密钥</label><div class="qq-reader-new-key"><input type="password" id="qq-ywkey" placeholder="ywkey / usid" autocomplete="off" aria-label="QQ阅读密钥"><button class="text-button" id="qq-reader-new-key-toggle" type="button" aria-pressed="false">显示</button></div></div></div><div class="qq-auth-actions"><button class="primary-button" id="qq-auth-save" type="button">添加并使用</button></div></div><div id="qq-reader-scan-panel" class="qq-reader-scan-panel" hidden><button class="outline-button" id="qq-reader-scan-start" type="button">获取二维码</button><img class="qq-reader-qr-image" id="qq-reader-qr-image" alt="QQ阅读登录二维码" hidden><p id="qq-reader-qr-message" class="qq-reader-field-hint" aria-live="polite"></p><button class="text-button" id="qq-reader-scan-cancel" type="button" hidden>取消扫码</button></div><form id="qq-reader-phone-panel" class="qq-reader-app-panel" hidden><label class="qq-reader-field-label" for="qq-reader-phone">国内手机号</label><div class="qq-reader-code-row"><input class="qq-reader-app-input" id="qq-reader-phone" type="tel" inputmode="tel" autocomplete="tel-national" maxlength="11" placeholder="11位手机号" required><button class="outline-button" id="qq-reader-send-code" type="button">发送验证码</button></div><p class="qq-reader-field-hint">未注册为阅文通行证的手机号，登录时将自动注册。</p><label class="qq-reader-field-label" for="qq-reader-phone-code">短信验证码</label><input class="qq-reader-app-input" id="qq-reader-phone-code" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="16" placeholder="填写收到的验证码" required><div class="qq-auth-actions"><button class="primary-button" id="qq-reader-phone-login" type="submit">登录并保存</button></div></form><form id="qq-reader-password-panel" class="qq-reader-app-panel" hidden><label class="qq-reader-field-label" for="qq-reader-app-account">账号</label><input class="qq-reader-app-input" id="qq-reader-app-account" type="text" autocomplete="username" maxlength="128" placeholder="官方QQ阅读App支持的账号" required><label class="qq-reader-field-label" for="qq-reader-app-password">密码</label><input class="qq-reader-app-input" id="qq-reader-app-password" type="password" autocomplete="current-password" maxlength="1024" required><p class="qq-reader-field-hint">密码提交后立即清空，不保存明文；如需额外验证，请按官方提示完成。</p><div class="qq-auth-actions"><button class="primary-button" id="qq-reader-password-login" type="submit">登录并保存</button></div></form><p id="qq-reader-app-status" class="qq-reader-field-hint" role="status" aria-live="polite" hidden></p><div id="qq-reader-app-captcha" class="qq-reader-app-captcha" hidden></div><div class="qq-auth-actions"><button class="outline-button" id="qq-reader-app-verify" type="button" hidden>进行官方安全验证</button><button class="text-button" id="qq-reader-app-cancel" type="button" hidden>取消本次登录</button></div></section></div></dialog>`;
          const modal = $('qq-reader-account-dialog'); document.body.appendChild(modal);
          let backdropDown = false;
          const outside = (event) => { const rect = modal.getBoundingClientRect(); return event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom; };
          modal.addEventListener('pointerdown', (event) => { backdropDown = event.target === modal && outside(event); });
          modal.addEventListener('click', (event) => { if (event.target === modal && backdropDown && outside(event)) backQQReaderList(); backdropDown = false; });
          modal.addEventListener('cancel', (event) => { event.preventDefault(); backQQReaderList(); });
          modal.addEventListener('close', () => { if (!modal.open && (qqReader.adding || qqReader.detailId || qqReader.modalOverflow !== null)) backQQReaderList(); });
          $('qq-reader-add').addEventListener('click', (event) => openQQReaderLogin('', event.currentTarget));
          $('qq-reader-modal-close').addEventListener('click', () => backQQReaderList());
          $('qq-reader-method-cookie').addEventListener('click', () => setQQReaderMethod('cookie'));
          $('qq-reader-method-scan').addEventListener('click', () => setQQReaderMethod('scan'));
          $('qq-reader-method-phone').addEventListener('click', () => setQQReaderMethod('phone'));
          $('qq-reader-method-password').addEventListener('click', () => setQQReaderMethod('password'));
          $('qq-reader-send-code').addEventListener('click', sendQQReaderPhoneCode);
          $('qq-reader-phone-panel').addEventListener('submit', loginQQReaderPhone);
          $('qq-reader-password-panel').addEventListener('submit', loginQQReaderPassword);
          $('qq-reader-app-verify').addEventListener('click', () => void showQQReaderAppCaptcha());
          $('qq-reader-app-cancel').addEventListener('click', () => void stopQQReaderApp());
          $('qq-reader-new-key-toggle').addEventListener('click', (event) => { const input = $('qq-ywkey'); const shown = input.type === 'password'; input.type = shown ? 'text' : 'password'; event.currentTarget.textContent = shown ? '隐藏' : '显示'; event.currentTarget.setAttribute('aria-pressed', String(shown)); });
          $('qq-auth-save').addEventListener('click', saveQQAuth);
          $('qq-reader-scan-start').addEventListener('click', startQQReaderScan);
          $('qq-reader-scan-cancel').addEventListener('click', () => stopQQReaderScan());
        }
        const accounts = qqReader.auth.accounts;
        $('qq-reader-summary').textContent = `${accounts.length} 个账号 · ${accounts.filter((account) => account.enabled !== false).length} 个启用${auth.configured ? '' : ' · 当前未登录'}`;
        $('qq-reader-add').disabled = !qqReaderEditable() || qqReader.mutation;
        $('qq-reader-accounts').innerHTML = accounts.map(account => readerAccountCard(account, 'qq-reader',
          qqReaderEditable() && !qqReader.mutation, !qqReader.adding && String(account.id) === qqReader.detailId)
        ).join('') || accountGuide('qq');
        $('qq-reader-accounts').querySelectorAll('[data-qq-reader-open]').forEach((button) => button.addEventListener('click', () => { rememberQQReaderFocus(button); void stopQQReaderScan(); void stopQQReaderApp(); qqReader.adding = false; qqReader.detailId = button.dataset.qqReaderOpen; clearQQReaderManual(); renderQQAuthEditor(qqReader.auth); }));
        $('qq-reader-accounts').querySelectorAll('[data-qq-reader-relogin]').forEach((button) => {
          button.addEventListener('click', () => openQQReaderLogin(button.dataset.qqReaderRelogin, button));
        });
        $('qq-reader-accounts').querySelectorAll('[data-qq-reader-enable]').forEach((button) => button.addEventListener('click', () => { const account = qqReaderAccount(button.dataset.qqReaderEnable); if (account) void mutateQQReader('enable', account.id, {enabled:account.enabled === false}, button, account.enabled === false ? '账号已启用' : '账号已停用'); }));
        $('qq-reader-list').hidden = false;
        $('qq-reader-add-panel').hidden = !qqReader.adding;
        const relogin = qqReader.adding && Boolean(qqReader.detailId);
        const loginTarget = $('qq-reader-relogin-target');
        const account = relogin ? qqReaderAccount() : null;
        loginTarget.hidden = !relogin;
        loginTarget.textContent = !relogin ? '' : account
          ? `请使用原账号登录 · ${account.nickname || '书友用户'}（${account.ywguid}）`
          : '请使用原账号登录';
        $('qq-auth-save').textContent = relogin ? '更新登录状态' : '添加并使用';
        $('qq-auth-save').disabled = !qqReaderEditable() || qqReader.mutation;
        qqReaderMethods.forEach((method) => { $(`qq-reader-method-${method}`).disabled = qqReader.mutation; });
        renderQQReaderDetail();
        updateQQReaderScan();
        updateQQReaderApp();
        syncQQReaderModal();
      };
      const maskQQReaderManualKey = () => {
        if ($('qq-ywkey')) $('qq-ywkey').type = 'password';
        if ($('qq-reader-new-key-toggle')) {
          $('qq-reader-new-key-toggle').textContent = '显示';
          $('qq-reader-new-key-toggle').setAttribute('aria-pressed', 'false');
        }
      };
      const clearQQReaderManual = () => {
        ['qq-reader-cookie', 'qq-ywguid', 'qq-ywkey'].forEach((id) => { if ($(id)) $(id).value = ''; });
        maskQQReaderManualKey();
      };
      const backQQReaderList = (restoreFocus = true) => {
        closeReaderApiDialog();
        hideQQReaderKey(); void stopQQReaderScan(); void stopQQReaderApp(); clearQQReaderManual(); qqReader.adding = false; qqReader.detailId = ''; qqReader.modalRestoreFocus = restoreFocus !== false;
        if (qqReader.auth) renderQQAuthEditor(qqReader.auth); else syncQQReaderModal();
      };
      const setQQReaderMethod = (method) => {
        if (qqReader.mutation) return;
        const next = qqReaderMethods.includes(method) ? method : 'cookie';
        if (next !== qqReader.method) { if (next !== 'scan') void stopQQReaderScan(); void stopQQReaderApp(); clearQQReaderManual(); }
        qqReader.method = next;
        qqReaderMethods.forEach((value) => { const button = $(`qq-reader-method-${value}`); button?.classList.toggle('active', next === value); button?.setAttribute('aria-pressed', String(next === value)); });
        if ($('qq-reader-manual-panel')) $('qq-reader-manual-panel').hidden = next !== 'cookie';
        if ($('qq-reader-scan-panel')) $('qq-reader-scan-panel').hidden = next !== 'scan';
        if ($('qq-reader-phone-panel')) $('qq-reader-phone-panel').hidden = next !== 'phone';
        if ($('qq-reader-password-panel')) $('qq-reader-password-panel').hidden = next !== 'password';
        updateQQReaderApp();
      };
      const openQQReaderLogin = (accountId, trigger) => {
        if (!qqReaderEditable() || qqReader.mutation) return;
        const targetAccount = accountId ? qqReaderAccount(accountId) : null;
        if (accountId && (!targetAccount || (targetAccount.auth_status !== 'invalid' && targetAccount.renewal_available))) return;
        if (trigger) rememberQQReaderFocus(trigger);
        hideQQReaderKey();
        void stopQQReaderScan();
        void stopQQReaderApp();
        clearQQReaderManual();
        qqReader.detailId = String(accountId || '');
        qqReader.adding = true;
        if (accountId) setQQReaderMethod('scan');
        renderQQAuthEditor(qqReader.auth);
        if (!trigger) $('qq-reader-scan-start')?.focus({preventScroll:true});
      };
      const loadQQReaderAccounts = async () => {
        const request = ++qqReader.request;
        const data = await api('qq-reader-auth');
        if (request !== qqReader.request) return;
        renderQQAuthEditor(data);
      };
      const mutateQQReader = async (action, id, extra, button, message) => {
        if (qqReader.mutation) return;
        qqReader.mutation = true;
        qqReader.request += 1;
        if (button) button.disabled = true;
        hideQQReaderKey();
        try { await api(`qq-reader-auth/${action}`, {method:'POST', body:JSON.stringify({account_id:id, ...extra})}); await loadQQReaderAccounts(); toast(message); }
        catch (error) { if (error.status === 401) showAuthError(error); else toast(error.message); }
        finally { qqReader.mutation = false; if (qqReader.auth) renderQQAuthEditor(qqReader.auth); }
      };
      const showQQReaderKey = async () => {
        if (qqReader.keyShown) { hideQQReaderKey(); return; }
        const account = qqReaderAccount();
        const button = $('qq-reader-key-toggle');
        if (!account || !button || button.disabled) return;
        button.disabled = true;
        const request = ++qqReader.keyRequest;
        const id = qqReader.detailId;
        try {
          const data = await api('qq-reader-auth/credential', {method:'POST', body:JSON.stringify({account_id:account.id})});
          if (request !== qqReader.keyRequest || id !== qqReader.detailId || activeView !== 'bot' || document.visibilityState === 'hidden' || qqReader.adding) return;
          const input = $('qq-reader-key');
          if (input) { input.value = String(data.ywkey || ''); input.type = 'text'; qqReader.keyShown = true; button.textContent = '隐藏密钥'; button.setAttribute('aria-pressed', 'true'); }
        } catch (error) { if (error.status === 401) showAuthError(error); else toast(error.message); }
        finally { if (request === qqReader.keyRequest && button.isConnected) button.disabled = false; }
      };
      const saveQQAuth = async () => {
        const cookie = $('qq-reader-cookie')?.value.trim();
        const ywguid = $('qq-ywguid')?.value.trim();
        const ywkey = $('qq-ywkey')?.value.trim();
        if (!cookie && (!ywguid || !ywkey)) return toast('请粘贴 Cookie，或填写 ywguid 和 ywkey');
        if (!qqReaderEditable() || !qqReader.adding || qqReader.mutation) return;
        const accountId = qqReader.detailId;
        const scope = consoleGeneration;
        const modalGeneration = qqReader.modalGeneration;
        const current = () => scope === consoleGeneration && modalGeneration === qqReader.modalGeneration
          && qqReader.adding && accountId === qqReader.detailId && activeView === 'bot';
        const payload = cookie ? {cookie} : {ywguid, ywkey};
        if (accountId) payload.account_id = accountId;
        else payload.select = true;
        qqReader.mutation = true;
        qqReader.request += 1;
        $('qq-auth-save').disabled = true;
        qqReaderMethods.forEach((method) => { $(`qq-reader-method-${method}`).disabled = true; });
        try {
          await api('qq-reader-auth', {method:'POST', body:JSON.stringify(payload)});
          if (!current()) return;
          clearQQReaderManual();
          qqReader.adding = false;
          qqReader.detailId = '';
          await loadQQReaderAccounts();
          if (scope === consoleGeneration && activeView === 'bot') toast(accountId ? '账号已重新登录' : 'QQ阅读账号已添加并切换');
        } catch (error) {
          if (error.status === 401) showAuthError(error);
          else if (current()) toast(error.message);
        } finally {
          if (scope === consoleGeneration) {
            qqReader.mutation = false;
            if (qqReader.auth) renderQQAuthEditor(qqReader.auth);
          }
        }
      };
      const deleteQQReaderAccount = async (id, button) => {
        if (qqReader.mutation || !qqReaderEditable()) return;
        const scope = consoleGeneration;
        if (!await confirmAccountDelete('QQ 阅读', '将从所有机器人移除此账号及其登录信息，不会注销 QQ 阅读账号。')) return;
        if (qqReader.mutation || !$('qq-reader-account-dialog')?.open || qqReaderAccount()?.id !== id || !button.isConnected) return;
        qqReader.mutation = true;
        qqReader.request += 1;
        if (button) button.disabled = true;
        hideQQReaderKey();
        try {
          await api('qq-reader-auth', {method:'DELETE', body:JSON.stringify({account_id:id})});
          if (scope !== consoleGeneration) return;
          qqReader.detailId = '';
          await loadQQReaderAccounts();
          if (scope === consoleGeneration) toast('账号已删除');
        } catch (error) {
          if (scope !== consoleGeneration || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error); else toast(error.message);
        } finally {
          if (scope === consoleGeneration) {
            qqReader.mutation = false;
            if (qqReader.auth) renderQQAuthEditor(qqReader.auth);
          }
        }
      };
      const startQQReaderScan = async () => {
        if (!qqReaderEditable()) return;
        const appid = consoleAppid;
        const scope = consoleGeneration;
        const accountId = qqReader.detailId;
        const active = () => appid === consoleAppid && scope === consoleGeneration
          && qqReader.adding && accountId === qqReader.detailId && qqReader.method === 'scan' && activeView === 'bot';
        const cancellation = stopQQReaderScan();
        const intent = qqReader.scanIntent;
        await cancellation;
        if (intent !== qqReader.scanIntent || !active()) return;
        const generation = ++qqReader.scanGeneration;
        qqReader.scanStarting = true;
        qqReader.scanMessage = '正在生成二维码…'; updateQQReaderScan();
        try {
          const result = await api('qq-reader-auth/scan', {method:'POST', body:JSON.stringify(accountId ? {account_id:accountId} : {})});
          if (generation !== qqReader.scanGeneration || !active()) {
            if (result.scan_id && String(result.scan_id) !== qqReader.scanId) {
              try { await api('qq-reader-auth/scan', {method:'DELETE', body:JSON.stringify({scan_id:String(result.scan_id)}), botAppid:appid, scopeCleanup:true}); } catch (_) {}
            }
            return;
          }
          if (!result.scan_id || !/^data:image\/png;base64,[A-Za-z0-9+/=\r\n]+$/.test(String(result.qr_image || ''))) throw new Error('二维码获取失败，请重试');
          qqReader.scanStarting = false;
          qqReader.scanId = String(result.scan_id); qqReader.image = result.qr_image; qqReader.scanStatus = result.status || 'waiting'; qqReader.scanMessage = result.message || '请使用 QQ、微信或 QQ阅读扫码确认。'; updateQQReaderScan();
          const scanId = qqReader.scanId;
          const expires = Date.now() + Math.max(10, Math.min(600, Number(result.expires_in) || 120)) * 1000;
          const current = () => scanId === qqReader.scanId && generation === qqReader.scanGeneration && active();
          let failures = 0;
          let polling = false;
          const schedule = (delay) => {
            if (!current() || polling || qqReader.scanTimer !== null || document.visibilityState === 'hidden') return;
            qqReader.scanTimer = setTimeout(() => {
              qqReader.scanTimer = null;
              void poll();
            }, delay);
          };
          const poll = async () => {
            if (!current() || polling || document.visibilityState === 'hidden') return;
            polling = true;
            let nextDelay = 2000;
            try {
              const state = await api(`qq-reader-auth/scan?scan_id=${encodeURIComponent(scanId)}`);
              if (!current()) return;
              failures = 0; qqReader.scanStatus = state.status; qqReader.scanMessage = state.message || '正在等待扫码。'; updateQQReaderScan();
              // 恢复可见后先读取服务端状态，二维码到期时账号可能正在保存。
              if (['scanned', 'saving'].includes(state.status)) return;
              if (state.status === 'waiting' && Date.now() < expires) return;
              if (state.status === 'waiting') qqReader.scanMessage = '二维码已过期，请重新获取。';
              const cleanup = stopQQReaderScan(false);
              if (state.status === 'success') {
                const resultGeneration = qqReader.scanGeneration;
                qqReader.detailId = ''; qqReader.adding = false; syncQQReaderModal();
                await cleanup;
                if (scope !== consoleGeneration || appid !== consoleAppid || resultGeneration !== qqReader.scanGeneration || activeView !== 'bot') return;
                await loadQQReaderAccounts();
                if (scope === consoleGeneration && activeView === 'bot') toast(accountId ? '账号已重新登录' : 'QQ阅读账号已扫码登录');
              } else {
                await cleanup;
              }
            } catch (error) {
              if (!current()) return;
              if (error.status === 401) { await stopQQReaderScan(); showAuthError(error); return; }
              failures += 1;
              qqReader.scanMessage = failures >= 3 ? '状态查询暂时失败，请重新获取二维码。' : '正在重试查询扫码状态…'; updateQQReaderScan();
              if (failures >= 3) { await stopQQReaderScan(false); return; }
              nextDelay = 3000;
            } finally {
              polling = false;
              schedule(nextDelay);
            }
          };
          qqReader.scanSchedule = schedule;
          schedule(1500);
        } catch (error) {
          if (generation !== qqReader.scanGeneration) return;
          qqReader.scanMessage = error.message || '二维码获取失败。'; updateQQReaderScan();
          if (error.status === 401) showAuthError(error);
        } finally { if (generation === qqReader.scanGeneration) { qqReader.scanStarting = false; updateQQReaderScan(); } }
      };
      const jinjiang = {auth:null, request:0, loading:false, mutation:false, generation:0, adding:false, detailId:'', method:'scan', modalFocus:null, modalGeneration:0, modalOverflow:null, restoreFocus:true, scanId:'', scanAppid:'', image:'', scanMessage:'', scanStatus:'', scanTimer:null, scanGeneration:0, scanIntent:0, scanStarting:false, scanCancel:null};
      const jinjiangAccount = (id = jinjiang.detailId) => (jinjiang.auth?.accounts || []).find((account) => String(account.id) === String(id));
      const jinjiangEditable = () => Boolean(jinjiang.auth?.editable);
      const jinjiangTabVisible = () => Boolean(consoleAppid && activeView === 'bot' && !$('bot-panel-jinjiang')?.hidden && document.visibilityState !== 'hidden');
      const jinjiangScopeCurrent = (appid, generation) => appid === consoleAppid && generation === consoleGeneration;
      const jinjiangLoginLabel = (account) => account.auth_status === 'invalid' ? '登录已失效，请重新登录' : account.auth_status === 'valid' ? '登录已验证' : '登录状态待验证';
      const clearJinjiangManual = () => {
        for (const id of ['jinjiang-token', 'jinjiang-reader-id']) if ($(id)) $(id).value = '';
      };
      const updateJinjiangScan = () => {
        const image = $('jinjiang-qr-image');
        if (image) {
          if (jinjiang.image) { image.src = jinjiang.image; image.hidden = false; }
          else { image.removeAttribute('src'); image.hidden = true; }
        }
        if ($('jinjiang-qr-message')) $('jinjiang-qr-message').textContent = jinjiang.scanMessage || '使用晋江小说阅读 App 扫码，并在手机上确认登录。';
        if ($('jinjiang-scan-cancel')) $('jinjiang-scan-cancel').hidden = !jinjiang.scanId && !jinjiang.scanStarting;
        const button = $('jinjiang-scan-start');
        if (button) {
          button.disabled = !jinjiangEditable() || jinjiang.scanStarting || Boolean(jinjiang.scanCancel) || jinjiang.mutation;
          button.textContent = jinjiang.scanStarting ? '正在获取二维码' : jinjiang.scanId ? '更换二维码' : '获取二维码';
        }
      };
      const cancelJinjiangScan = async (scanId, appid, keepalive = false) => {
        if (!appid) return;
        const options = {method:'DELETE', body:JSON.stringify({scan_id:scanId})};
        try {
          if (keepalive) await fetch(botApiUrl('jinjiang-auth/scan', appid), {...options, credentials:'same-origin', keepalive:true, headers:{'Content-Type':'application/json'}});
          else await api('jinjiang-auth/scan', {...options, botAppid:appid, scopeCleanup:true});
        } catch (_) {}
      };
      const stopJinjiangScan = async (clearMessage = true, keepalive = false) => {
        const appid = jinjiang.scanAppid || consoleAppid, scanId = jinjiang.scanId, starting = jinjiang.scanStarting, previous = jinjiang.scanCancel;
        jinjiang.scanIntent += 1; jinjiang.scanGeneration += 1;
        jinjiang.scanStarting = false; jinjiang.scanId = ''; jinjiang.scanAppid = ''; jinjiang.image = ''; jinjiang.scanStatus = '';
        clearTimeout(jinjiang.scanTimer); jinjiang.scanTimer = null;
        if (clearMessage) jinjiang.scanMessage = '';
        updateJinjiangScan();
        if (scanId || starting) {
          const cancellation = (async () => { if (previous) await previous; await cancelJinjiangScan(scanId, appid, keepalive); })();
          jinjiang.scanCancel = cancellation; updateJinjiangScan();
          try { await cancellation; }
          finally { if (jinjiang.scanCancel === cancellation) { jinjiang.scanCancel = null; updateJinjiangScan(); } }
        } else if (previous) await previous;
      };
      const jinjiangModalFocusable = () => [...($('jinjiang-account-dialog')?.querySelectorAll('button,input,textarea,a[href],[tabindex]') || [])].filter((node) => !node.disabled && node.tabIndex >= 0 && node.getClientRects().length);
      const jinjiangModalKeydown = (event) => {
        if ($('account-delete-dialog')?.open) return;
        const modal = $('jinjiang-account-dialog'); if (!modal?.open) return;
        if (event.key === 'Escape') { event.preventDefault(); event.stopImmediatePropagation(); leaveJinjiang(true); return; }
        if (event.key !== 'Tab') return;
        event.stopPropagation();
        const nodes = jinjiangModalFocusable(), index = nodes.indexOf(document.activeElement);
        if (!nodes.length) { event.preventDefault(); modal.focus({preventScroll:true}); }
        else if (event.shiftKey && index <= 0) { event.preventDefault(); nodes.at(-1).focus(); }
        else if (!event.shiftKey && (index < 0 || index === nodes.length - 1)) { event.preventDefault(); nodes[0].focus(); }
      };
      const syncJinjiangModal = () => {
        const modal = $('jinjiang-account-dialog'); if (!modal) return;
        const wanted = jinjiangTabVisible() && (jinjiang.adding || Boolean(jinjiangAccount()));
        if ($('jinjiang-modal-title')) $('jinjiang-modal-title').textContent = jinjiang.adding ? '添加晋江账号' : '晋江账号详情';
        if (wanted && !modal.open) {
          jinjiang.modalGeneration += 1; jinjiang.modalOverflow = document.body.style.overflow; document.body.style.overflow = 'hidden';
          modal.showModal(); document.addEventListener('keydown', jinjiangModalKeydown, true);
        } else if (!wanted && (modal.open || jinjiang.modalOverflow !== null)) {
          const generation = ++jinjiang.modalGeneration, focus = jinjiang.modalFocus, restore = jinjiang.restoreFocus;
          jinjiang.modalFocus = null;
          if ($('toast')?.parentElement === modal) document.body.appendChild($('toast'));
          if (modal.open) modal.close();
          if (jinjiang.modalOverflow !== null) document.body.style.overflow = jinjiang.modalOverflow;
          jinjiang.modalOverflow = null; document.removeEventListener('keydown', jinjiangModalKeydown, true);
          if (restore) queueMicrotask(() => {
            if (generation !== jinjiang.modalGeneration || modal.open || !jinjiangTabVisible()) return;
            const target = focus?.accountId ? $('jinjiang-accounts')?.querySelector(`[data-jinjiang-open="${CSS.escape(focus.accountId)}"]`) : focus?.node;
            (target?.isConnected && !target.disabled ? target : $('jinjiang-add'))?.focus({preventScroll:true});
          });
        }
      };
      const leaveJinjiang = (restoreFocus = false, keepalive = false) => {
        jinjiang.request += 1; jinjiang.generation += 1; jinjiang.loading = false; jinjiang.mutation = false;
        jinjiang.adding = false; jinjiang.detailId = ''; jinjiang.restoreFocus = restoreFocus;
        clearJinjiangManual(); void stopJinjiangScan(true, keepalive); syncJinjiangModal();
      };
      const setJinjiangMethod = (method) => {
        const next = method === 'token' ? 'token' : 'scan';
        if (next !== jinjiang.method) { clearJinjiangManual(); if (next !== 'scan') void stopJinjiangScan(); }
        jinjiang.method = next;
        for (const value of ['scan','token']) {
          const button = $(`jinjiang-method-${value}`); button?.classList.toggle('active', value === next); button?.setAttribute('aria-pressed', String(value === next));
        }
        if ($('jinjiang-scan-panel')) $('jinjiang-scan-panel').hidden = next !== 'scan';
        if ($('jinjiang-manual-panel')) $('jinjiang-manual-panel').hidden = next !== 'token';
      };
      const renderJinjiangAccounts = (auth) => {
        const node = $('jinjiang-auth-editor'); if (!node || !Array.isArray(auth?.accounts)) return;
        jinjiang.auth = {...auth, accounts:auth.accounts.map((account) => ({...account, selected:String(account.id) === String(auth.selected_id || '')}))};
        if (jinjiang.detailId && !jinjiangAccount()) jinjiang.detailId = '';
        if (!$('jinjiang-accounts')) {
          node.innerHTML = `<div class="qq-reader-toolbar"><span id="jinjiang-summary"></span><div class="qq-auth-actions"><button class="outline-button" id="jinjiang-refresh" type="button">刷新列表</button><button class="outline-button" id="jinjiang-add" type="button">添加账号</button></div></div><div id="jinjiang-accounts" class="qq-reader-accounts"></div>`;
          const modal = document.createElement('dialog'); modal.id = 'jinjiang-account-dialog'; modal.className = 'qq-reader-modal reader-dialog';
          modal.setAttribute('aria-labelledby','jinjiang-modal-title'); modal.setAttribute('aria-modal','true'); modal.tabIndex = -1;
          modal.innerHTML = `<div class="qq-reader-modal-head"><h3 id="jinjiang-modal-title">晋江账号</h3><button class="qq-reader-modal-close" id="jinjiang-modal-close" type="button" aria-label="关闭账号窗口">×</button></div><div class="qq-reader-modal-body"><section id="jinjiang-detail" class="qq-reader-detail" hidden></section><section id="jinjiang-add-panel" class="qq-reader-add-panel" hidden><div class="qq-auth-tabs" role="group" aria-label="选择晋江登录方式"><button class="qq-auth-tab active" id="jinjiang-method-scan" type="button" aria-pressed="true">App 扫码登录</button><button class="qq-auth-tab" id="jinjiang-method-token" type="button" aria-pressed="false">手动添加</button></div><div id="jinjiang-scan-panel" class="qq-reader-scan-panel"><button class="outline-button" id="jinjiang-scan-start" type="button">获取二维码</button><img id="jinjiang-qr-image" class="qq-reader-qr-image" alt="晋江 App 登录二维码" hidden><p id="jinjiang-qr-message" class="qq-reader-field-hint" aria-live="polite"></p><button class="text-button" id="jinjiang-scan-cancel" type="button" hidden>取消扫码</button></div><div id="jinjiang-manual-panel" class="jinjiang-manual-panel" hidden><label class="qq-reader-field-label" for="jinjiang-token">Token</label><input id="jinjiang-token" class="qq-reader-cookie" type="password" autocomplete="off" spellcheck="false" placeholder="填写晋江登录 Token"><label class="qq-reader-field-label" for="jinjiang-reader-id">读者编号</label><input id="jinjiang-reader-id" class="qq-reader-cookie" type="text" inputmode="numeric" autocomplete="off" placeholder="readerId"><p class="qq-reader-field-hint">登录凭据仅用于所有机器人共用的晋江账号，不会在账号列表中回显。</p><div class="qq-auth-actions"><button class="primary-button" id="jinjiang-save" type="button">添加并使用</button></div></div></section></div>`;
          document.body.appendChild(modal);
          let backdropDown = false;
          const outside = (event) => { const rect = modal.getBoundingClientRect(); return event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom; };
          modal.addEventListener('pointerdown', (event) => { backdropDown = event.target === modal && outside(event); });
          modal.addEventListener('click', (event) => { if (event.target === modal && backdropDown && outside(event)) leaveJinjiang(true); backdropDown = false; });
          modal.addEventListener('cancel', (event) => { event.preventDefault(); leaveJinjiang(true); });
          modal.addEventListener('close', () => { if (!modal.open && (jinjiang.adding || jinjiang.detailId || jinjiang.modalOverflow !== null)) leaveJinjiang(true); });
          $('jinjiang-modal-close').addEventListener('click', () => leaveJinjiang(true));
          $('jinjiang-refresh').addEventListener('click', () => void loadJinjiangAccounts());
          $('jinjiang-add').addEventListener('click', (event) => {
            leaveQQReader(); closeZLibraryDialog(); clearJinjiangManual(); jinjiang.modalFocus = {node:event.currentTarget}; jinjiang.restoreFocus = true;
            jinjiang.detailId = ''; jinjiang.adding = true; renderJinjiangAccounts(jinjiang.auth);
          });
          $('jinjiang-method-scan').addEventListener('click', () => setJinjiangMethod('scan'));
          $('jinjiang-method-token').addEventListener('click', () => setJinjiangMethod('token'));
          $('jinjiang-scan-start').addEventListener('click', () => void startJinjiangScan());
          $('jinjiang-scan-cancel').addEventListener('click', () => void stopJinjiangScan());
          $('jinjiang-save').addEventListener('click', () => void saveJinjiangAccount());
        }
        const accounts = jinjiang.auth.accounts, editable = jinjiangEditable() && !jinjiang.mutation;
        $('jinjiang-summary').textContent = `${accounts.length} 个账号 · ${accounts.filter((account) => account.enabled !== false).length} 个启用${auth.configured ? '' : ' · 当前未登录'}`;
        $('jinjiang-add').disabled = !editable; $('jinjiang-refresh').disabled = jinjiang.loading || jinjiang.mutation; $('jinjiang-save').disabled = !editable;
        $('jinjiang-accounts').innerHTML = accounts.map(account => readerAccountCard(account, 'jinjiang',
          editable, !jinjiang.adding && String(account.id) === jinjiang.detailId)
        ).join('') || accountGuide('jinjiang');
        $('jinjiang-accounts').querySelectorAll('[data-jinjiang-open]').forEach((button) => button.addEventListener('click', () => {
          leaveQQReader(); closeZLibraryDialog(); void stopJinjiangScan(); clearJinjiangManual();
          jinjiang.modalFocus = {accountId:button.dataset.jinjiangOpen}; jinjiang.restoreFocus = true; jinjiang.adding = false; jinjiang.detailId = button.dataset.jinjiangOpen;
          renderJinjiangAccounts(jinjiang.auth);
        }));
        $('jinjiang-accounts').querySelectorAll('[data-jinjiang-enable]').forEach((button) => button.addEventListener('click', () => {
          const account = jinjiangAccount(button.dataset.jinjiangEnable); if (account) void mutateJinjiangAccount('enable', account.id, {enabled:account.enabled === false});
        }));
        const detail = $('jinjiang-detail'), account = jinjiangAccount(), focused = detail.contains(document.activeElement) ? document.activeElement.id : '';
        detail.hidden = jinjiang.adding || !account;
        if (account) {
          detail.innerHTML = `<div class="qq-reader-detail-head"><span class="qq-reader-avatar" aria-hidden="true">晋</span><div class="qq-reader-detail-copy"><strong>${esc(account.nickname || '晋江读者')}</strong><small>读者 ${esc(account.readerId || '待查询')}</small></div><button class="outline-button" id="jinjiang-profile-refresh" type="button" ${editable ? '' : 'disabled'}>刷新资料</button></div><dl class="qq-reader-profile"><div><dt>登录状态</dt><dd>${esc(jinjiangLoginLabel(account))}</dd></div><div><dt>账号状态</dt><dd>${account.enabled === false ? '已停用' : '已启用'}</dd></div><div><dt>最近验证</dt><dd>${esc(['valid','invalid'].includes(account.auth_status) && Number(account.profile_updated_at) > 0 ? qqReaderDate(account.profile_updated_at) : '未验证')}</dd></div><div><dt>资料更新</dt><dd>${esc(qqReaderDate(account.profile_updated_at))}</dd></div></dl><div class="qq-auth-actions"><button class="outline-button" id="jinjiang-select" type="button" ${editable && account.enabled !== false && !account.selected ? '' : 'disabled'}>${account.selected ? '当前使用账号' : '切换到此账号'}</button><button class="qq-reader-delete" id="jinjiang-delete" type="button" ${editable ? '' : 'disabled'}>删除账号</button></div>`;
          $('jinjiang-profile-refresh').addEventListener('click', () => void mutateJinjiangAccount('refresh', account.id));
          $('jinjiang-select').addEventListener('click', () => void mutateJinjiangAccount('select', account.id));
          $('jinjiang-delete').addEventListener('click', async () => {
            if (!await confirmAccountDelete('晋江', '将从所有机器人移除此账号及其登录信息，不会注销晋江账号。')) return;
            if ($('jinjiang-account-dialog')?.open && jinjiangAccount() === account) await mutateJinjiangAccount('delete', account.id);
          });
        } else detail.replaceChildren();
        $('jinjiang-add-panel').hidden = !jinjiang.adding; setJinjiangMethod(jinjiang.method); updateJinjiangScan(); syncJinjiangModal();
        if (focused && $('jinjiang-account-dialog')?.open) $(focused)?.focus({preventScroll:true});
      };
      const loadJinjiangAccounts = async () => {
        if (!jinjiangTabVisible() || jinjiang.loading || jinjiang.mutation) return;
        const request = ++jinjiang.request, appid = consoleAppid, generation = consoleGeneration;
        jinjiang.loading = true; if ($('jinjiang-refresh')) $('jinjiang-refresh').disabled = true;
        try {
          const data = await api('jinjiang-auth', {botAppid:appid});
          if (request === jinjiang.request && jinjiangScopeCurrent(appid, generation) && jinjiangTabVisible()) renderJinjiangAccounts(data);
        } catch (error) {
          if (request !== jinjiang.request || !jinjiangScopeCurrent(appid, generation) || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error);
          else if (jinjiang.auth) toast(error.message);
          else {
            const node = $('jinjiang-auth-editor'); if (node) { node.innerHTML = '<div class="empty">晋江账号暂时无法读取。<button class="text-button" id="jinjiang-retry" type="button">重新读取</button></div>'; $('jinjiang-retry')?.addEventListener('click', () => void loadJinjiangAccounts()); }
          }
        } finally {
          if (request === jinjiang.request && jinjiangScopeCurrent(appid, generation)) { jinjiang.loading = false; if ($('jinjiang-refresh')) $('jinjiang-refresh').disabled = jinjiang.mutation; }
        }
      };
      const mutateJinjiangAccount = async (action, id, extra = {}) => {
        if (!jinjiangEditable() || jinjiang.mutation) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = jinjiang.generation;
        jinjiang.request += 1; jinjiang.loading = false; jinjiang.mutation = true; renderJinjiangAccounts(jinjiang.auth);
        try {
          const data = await api(action === 'delete' ? 'jinjiang-auth' : `jinjiang-auth/${action}`, {method:action === 'delete' ? 'DELETE' : 'POST', body:JSON.stringify({account_id:id, ...extra}), botAppid:appid});
          if (!jinjiangScopeCurrent(appid, scope) || generation !== jinjiang.generation) return;
          if (action === 'delete') jinjiang.detailId = '';
          renderJinjiangAccounts(data); toast(action === 'refresh' ? '晋江账号资料已刷新' : action === 'delete' ? '晋江账号已删除' : action === 'select' ? '晋江账号已切换' : '晋江账号状态已更新');
        } catch (error) {
          if (!jinjiangScopeCurrent(appid, scope) || generation !== jinjiang.generation || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error); else toast(error.message);
        } finally {
          if (jinjiangScopeCurrent(appid, scope) && generation === jinjiang.generation) { jinjiang.mutation = false; if (jinjiang.auth) renderJinjiangAccounts(jinjiang.auth); }
        }
      };
      const saveJinjiangAccount = async () => {
        const token = $('jinjiang-token')?.value.trim(), readerId = $('jinjiang-reader-id')?.value.trim();
        if (!token) return toast('请填写晋江登录 Token');
        if (!readerId || !/^[0-9]{1,32}$/.test(readerId) || !/[1-9]/.test(readerId)) return toast('请填写有效的读者编号（1～32位正整数）');
        if (!jinjiangEditable() || jinjiang.mutation) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = jinjiang.generation;
        jinjiang.request += 1; jinjiang.loading = false; jinjiang.mutation = true; renderJinjiangAccounts(jinjiang.auth);
        try {
          const data = await api('jinjiang-auth', {method:'POST', body:JSON.stringify({token, readerId, select:true}), botAppid:appid});
          if (!jinjiangScopeCurrent(appid, scope) || generation !== jinjiang.generation) return;
          clearJinjiangManual(); jinjiang.adding = false; jinjiang.detailId = ''; renderJinjiangAccounts(data); toast('晋江账号已添加并切换');
        } catch (error) {
          if (!jinjiangScopeCurrent(appid, scope) || generation !== jinjiang.generation || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error); else toast(error.message);
        } finally {
          if (jinjiangScopeCurrent(appid, scope) && generation === jinjiang.generation) { jinjiang.mutation = false; if (jinjiang.auth) renderJinjiangAccounts(jinjiang.auth); }
        }
      };
      const startJinjiangScan = async () => {
        if (!jinjiangEditable() || jinjiang.mutation) return;
        const appid = consoleAppid, scope = consoleGeneration, cancellation = stopJinjiangScan(), intent = jinjiang.scanIntent;
        await cancellation;
        const current = () => jinjiangScopeCurrent(appid, scope) && jinjiangTabVisible() && jinjiang.adding && jinjiang.method === 'scan';
        if (intent !== jinjiang.scanIntent || !current()) return;
        const generation = ++jinjiang.scanGeneration;
        jinjiang.scanStarting = true; jinjiang.scanAppid = appid; jinjiang.scanMessage = '正在生成二维码…'; updateJinjiangScan();
        try {
          const result = await api('jinjiang-auth/scan', {method:'POST', body:'{}', botAppid:appid});
          if (generation !== jinjiang.scanGeneration || !current()) { if (result.scan_id) await cancelJinjiangScan(String(result.scan_id), appid); return; }
          if (!result.scan_id || !/^data:image\/png;base64,[A-Za-z0-9+/=\r\n]+$/.test(String(result.qr_image || ''))) throw new Error('二维码获取失败，请重试');
          jinjiang.scanStarting = false; jinjiang.scanId = String(result.scan_id); jinjiang.image = result.qr_image;
          jinjiang.scanStatus = result.status || 'waiting'; jinjiang.scanMessage = result.message || '请使用晋江小说阅读 App 扫码确认。'; updateJinjiangScan();
          const scanId = jinjiang.scanId, expires = Date.now() + Math.max(10, Math.min(600, Number(result.expires_in) || 120)) * 1000;
          let failures = 0;
          const poll = async () => {
            if (scanId !== jinjiang.scanId || generation !== jinjiang.scanGeneration) return;
            if (!current()) { await stopJinjiangScan(); return; }
            if (Date.now() >= expires) { jinjiang.scanMessage = '二维码已过期，请重新获取。'; await stopJinjiangScan(false); return; }
            try {
              const state = await api(`jinjiang-auth/scan?scan_id=${encodeURIComponent(scanId)}`, {botAppid:appid});
              if (scanId !== jinjiang.scanId || generation !== jinjiang.scanGeneration || !current()) return;
              failures = 0; jinjiang.scanStatus = state.status; jinjiang.scanMessage = state.message || '正在等待扫码。'; updateJinjiangScan();
              if (['waiting','scanned','saving'].includes(state.status)) { jinjiang.scanTimer = setTimeout(poll, 2000); return; }
              await stopJinjiangScan(false);
              if (!current()) return;
              if (state.status === 'success') { clearJinjiangManual(); jinjiang.adding = false; jinjiang.detailId = ''; await loadJinjiangAccounts(); if (jinjiangScopeCurrent(appid, scope)) toast('晋江账号已扫码登录'); }
            } catch (error) {
              if (scanId !== jinjiang.scanId || generation !== jinjiang.scanGeneration || !current()) return;
              if (error.status === 401) { await stopJinjiangScan(); showAuthError(error); return; }
              failures += 1; jinjiang.scanMessage = failures >= 3 ? '状态查询暂时失败，请重新获取二维码。' : '正在重试查询扫码状态…'; updateJinjiangScan();
              if (failures >= 3) { await stopJinjiangScan(false); return; }
              jinjiang.scanTimer = setTimeout(poll, 3000);
            }
          };
          jinjiang.scanTimer = setTimeout(poll, 1500);
        } catch (error) {
          if (generation !== jinjiang.scanGeneration || !current() || error.name === 'AbortError') return;
          jinjiang.scanMessage = error.message || '二维码获取失败，请重试。'; updateJinjiangScan();
          await stopJinjiangScan(false);
          if (error.status === 401) showAuthError(error);
        } finally { if (generation === jinjiang.scanGeneration) { jinjiang.scanStarting = false; updateJinjiangScan(); } }
      };
      const syncJinjiangTab = () => { if (jinjiangTabVisible()) void loadJinjiangAccounts(); else leaveJinjiang(); };
      botTabs?.addEventListener('click', () => queueMicrotask(syncJinjiangTab));
      botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) queueMicrotask(syncJinjiangTab); });
      window.addEventListener('pagehide', () => leaveJinjiang(false, true));
      document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') leaveJinjiang(); else syncJinjiangTab(); });

      const stv = {auth:null, request:0, generation:0, loading:false, inFlight:null, error:'', messageSource:'', mode:'', tab:'profile', modalUid:'', modalGeneration:0, modalFocus:null, modalOverflow:null, timer:null, item:null, tooltipOwner:null};
      const stvActive = () => activeView === 'bot' && !$('bot-panel-stv')?.hidden && Boolean(consoleAppid);
      const stvVisible = () => stvActive() && document.visibilityState !== 'hidden';
      const stvScopeCurrent = (appid, scope, generation) => appid === consoleAppid && scope === consoleGeneration && generation === stv.generation && stvActive();
      const stvDetailVisible = () => stvVisible() && stv.mode === 'detail' && $('stv-account-dialog')?.open;
      const clearSTVFields = () => { for (const id of ['stv-username','stv-password','stv-repeat-password']) if ($(id)) $(id).value = ''; };
      const setSTVMessage = (text, source = 'action') => { stv.messageSource = source; if ($('stv-result')) $('stv-result').textContent = text; };
      const clearSTVMessage = (source) => { if (source && stv.messageSource !== source) return; stv.messageSource = ''; $('stv-result')?.replaceChildren(); };
      const clearSTVResults = () => { clearSTVMessage(); for (const id of ['stv-profile-result','stv-inventory-result']) { const target = $(id); if (target) { target.replaceChildren(); delete target.dataset.snapshot; } } };
      const stvTime = (value) => { const date = new Date(Number(value) * 1000); return Number(value) > 0 && Number.isFinite(date.getTime()) ? date.toLocaleString('zh-CN', {hour12:false}) : '暂无记录'; };
      const stvEventLabels = {online:'初始化阅读', online_started:'开始阅读', online_stopped:'阅读已停止', online_retry_wait:'等待恢复', online_state:'读取状态', online_error:'阅读已停止', heartbeat:'在线心跳', reading_book:'选择书籍', reading_detail:'读取书籍详情', reading_catalog:'读取目录', reading_chapter:'读取正文', reading_completed:'已完成本章阅读', reward_status:'检查奖励', reward_collect:'领取奖励', reward_collected:'奖励已领取', reward_not_collected:'未领取奖励', reward_unavailable:'暂无可领取奖励', reward_cancelled:'奖励领取已取消', credential_invalid:'登录已失效'};
      const stvErrorLabels = {timeout:'请求超时', network_error:'连接失败', network:'连接失败', dns:'域名解析失败', server_busy:'服务繁忙', credential_invalid:'登录已失效', verification_required:'需要验证', access_denied:'访问被拒绝', operation_unconfirmed:'结果未确认', cancelled:'已取消', reward_unavailable:'暂无可领取奖励', reward_expired:'奖励已失效', reward_not_found:'未拾得物品', reward_rejected:'服务未接受领取', reward_login_required:'领奖登录状态未被接受', database_error:'状态存储异常', session_closed:'连接已关闭', business_error:'服务未接受操作', invalid_response:'响应格式异常', empty_response:'响应为空', response_too_large:'响应超出限制', invalid_cookie:'登录资料无效', empty_recommendations:'暂无可阅读书籍', empty_catalog:'目录为空', empty_content:'正文为空', catalog_empty:'目录为空', chapter_empty:'正文为空', chinese_body_missing:'暂无中文正文', js_runtime_missing:'阅读组件不可用', js_decode_failed:'正文解析失败', unknown:'操作未完成'};
      const stvEventText = (row, fallback) => {
        const text = stvEventLabels[row?.event] || fallback;
        if (row?.event === 'reward_collected' && row.success === true) {
          const reward = row.reward, name = typeof reward?.name === 'string' ? reward.name.trim() : '';
          if (name) {
            const parts = [text, name];
            if (Number.isSafeInteger(reward.level) && reward.level >= 0) parts.push(`等级 ${reward.level}`);
            if (Number.isSafeInteger(reward.count) && reward.count > 0) parts.push(`数量 ${reward.count}`);
            return parts.join(' · ');
          }
        }
        if (row?.event === 'reward_not_collected' && row.success === false && !row.category) return text;
        return row?.success === false ? `${text} · ${stvErrorLabels[row.category] || '操作未完成'}` : row?.success === null ? `${text}…` : text;
      };
      const stopSTVPoll = () => { clearTimeout(stv.timer); stv.timer = null; };
      const scheduleSTVPoll = () => {
        stopSTVPoll();
        if (stvDetailVisible()) stv.timer = setTimeout(() => { stv.timer = null; if (stv.inFlight || stv.loading) scheduleSTVPoll(); else void loadSTV(); }, 5000);
      };
      const renderSTVReading = (auth) => {
        const reading = auth?.reading || {};
        if ($('stv-reading-state')) $('stv-reading-state').textContent = auth?.running ? '挂时长运行中' : '挂时长未运行';
        if ($('stv-reading-time')) $('stv-reading-time').textContent = reading.event ? `${stvEventText(reading, '阅读状态更新')} · ${stvTime(reading.time)}` : '暂无阅读记录';
        const target = $('stv-reward-logs'); if (!target) return;
        const rows = Array.isArray(auth?.reward_logs) ? auth.reward_logs.slice(-100).reverse() : [];
        const signature = JSON.stringify(rows);
        if (target.dataset.records === signature) return;
        target.dataset.records = signature; target.replaceChildren();
        if (!rows.length) { const empty = document.createElement('li'); empty.className = 'stv-log-empty'; empty.textContent = '暂无奖励记录'; target.appendChild(empty); return; }
        for (const entry of rows) {
          const row = document.createElement('li'), time = document.createElement('time'), text = document.createElement('span');
          row.className = `stv-log-row${entry.success === false ? ' is-error' : ''}`;
          time.textContent = stvTime(entry.time); text.className = 'stv-log-copy'; text.textContent = stvEventText(entry, '奖励状态更新');
          row.append(time, text); target.appendChild(row);
        }
      };
      const stvItemId = (info) => String(info?.i ?? info?.item_id ?? '');
      const stvItemActive = (info) => ['1','true'].includes(String(info?.ac).toLowerCase());
      const stvItemName = (info) => info.name || '物品';
      const stvItemDescription = (info) => {
        let text = String(info.info || '').trim();
        const name = stvItemName(info);
        if (text === name || text.startsWith(`${name} `)) text = text.slice(name.length).trimStart();
        const level = /^等级[:：]\s*(\d+)(?:\s+|$)/.exec(text);
        if (level && level[1] === String(info.level)) text = text.slice(level[0].length);
        return text;
      };
      const hideSTVItemTooltip = (owner = stv.tooltipOwner) => {
        if (!owner || owner !== stv.tooltipOwner) return;
        owner.removeAttribute('aria-describedby'); stv.tooltipOwner = null;
        $('stv-item-tooltip').hidden = true;
      };
      const showSTVItemTooltip = (button, info) => {
        const tooltip = $('stv-item-tooltip');
        if (!tooltip || $('stv-item-dialog')?.open || stv.tab !== 'inventory') return;
        hideSTVItemTooltip();
        const name = document.createElement('strong'), level = document.createElement('p'), description = document.createElement('p');
        name.textContent = stvItemName(info);
        level.textContent = info.level == null ? '' : `等级：${info.level}`;
        description.textContent = stvItemDescription(info);
        tooltip.replaceChildren(name, ...[level, description].filter((entry) => entry.textContent));
        tooltip.style.left = tooltip.style.top = '0px';
        tooltip.hidden = false;
        const anchor = button.getBoundingClientRect(), box = tooltip.getBoundingClientRect();
        const width = document.documentElement.clientWidth, height = document.documentElement.clientHeight;
        const below = anchor.bottom + 4, above = anchor.top - box.height - 4;
        tooltip.style.left = `${Math.max(8, Math.min(anchor.left, width - box.width - 8))}px`;
        tooltip.style.top = `${Math.max(8, below + box.height <= height - 8 ? below : above)}px`;
        stv.tooltipOwner = button; button.setAttribute('aria-describedby', tooltip.id);
      };
      const syncSTVItemControls = () => {
        const selected = stv.item, editable = stv.auth?.editable && stv.auth?.logged_in === true && !stv.inFlight;
        const use = $('stv-use'), choice = $('stv-item-instance');
        use.hidden = !selected || selected.active || !['1','2','3','4','5'].includes(String(selected.info.t));
        use.disabled = !editable || !selected?.verified || use.hidden;
        choice.disabled = Boolean(stv.inFlight);
      };
      const paintSTVItem = (selected, info) => {
        selected.info = info;
        const name = document.createElement('strong'), level = document.createElement('p'), description = document.createElement('p');
        name.textContent = stvItemName(info);
        level.className = 'stv-item-level'; level.textContent = info.level == null ? '' : `等级：${info.level}`;
        description.textContent = stvItemDescription(info);
        $('stv-item-result').replaceChildren(name, ...[level, description].filter((entry) => entry.textContent));
        syncSTVItemControls();
      };
      const closeSTVItem = (restoreFocus = true) => {
        const dialog = $('stv-item-dialog'), selected = stv.item;
        stv.item = null;
        if (dialog?.open) dialog.close();
        if (!selected) return;
        $('stv-item-message').replaceChildren(); $('stv-item-instance').replaceChildren();
        $('stv-item-result').replaceChildren(); syncSTVItemControls();
        if (restoreFocus) queueMicrotask(() => {
          if (stv.item || stv.tab !== 'inventory' || !$('stv-account-dialog')?.open) return;
          const target = selected.trigger;
          (target.isConnected && target.getClientRects().length ? target : $('stv-tab-inventory'))?.focus({preventScroll:true});
        });
      };
      const selectSTVItem = (id) => {
        const selected = stv.item, info = selected?.entries.get(id);
        if (!info || stv.inFlight) return;
        selected.id = id; selected.verified = false; selected.active = stvItemActive(info);
        $('stv-item-message').replaceChildren();
        paintSTVItem(selected, info);
        if (stv.auth?.editable && stv.auth?.logged_in) void mutateSTV('item', {item_id:id});
      };
      const openSTVItem = (entries, trigger) => {
        if (stv.inFlight || stv.tab !== 'inventory' || !$('stv-account-dialog')?.open) return;
        hideSTVItemTooltip();
        const dialog = $('stv-item-dialog'), select = $('stv-item-instance'), items = new Map(entries.map((entry) => [stvItemId(entry), entry]).filter(([id]) => id));
        const id = items.keys().next().value;
        if (!id || dialog.open) return;
        stv.item = {trigger, entries:items, id, active:false, verified:false, info:items.get(id)};
        select.replaceChildren(...Array.from(items.keys(), (key, index) => {
          const option = document.createElement('option'); option.value = key; option.textContent = `第 ${index + 1} 件`; return option;
        }));
        $('stv-item-choice').hidden = items.size < 2;
        dialog.showModal(); selectSTVItem(id);
      };
      const closeSTVModal = (restoreFocus = true) => {
        const modal = $('stv-account-dialog'), focus = stv.modalFocus, serial = ++stv.modalGeneration;
        hideSTVItemTooltip(); closeSTVItem(false);
        stv.mode = ''; stv.modalUid = ''; stv.modalFocus = null; stopSTVPoll(); clearSTVFields(); clearSTVResults();
        if ($('toast')?.parentElement === modal) document.body.appendChild($('toast'));
        if (modal?.open) modal.close();
        if (stv.modalOverflow !== null) document.body.style.overflow = stv.modalOverflow;
        stv.modalOverflow = null; document.removeEventListener('keydown', stvModalKeydown, true);
        $('stv-accounts')?.querySelectorAll('[data-stv-account]').forEach((button) => button.setAttribute('aria-expanded', 'false'));
        if (restoreFocus) queueMicrotask(() => {
          if (serial !== stv.modalGeneration || modal?.open || !stvVisible()) return;
          const target = focus?.uid ? $('stv-accounts')?.querySelector(`[data-stv-account="${CSS.escape(focus.uid)}"]`) : focus?.node;
          const fallback = $('stv-add')?.disabled ? $('bot-tab-stv') : $('stv-add');
          (target?.isConnected && !target.disabled && target.getClientRects().length ? target : fallback)?.focus({preventScroll:true});
        });
      };
      const renderSTV = (auth = stv.auth) => {
        stv.auth = auth;
        const busy = Boolean(stv.inFlight), editable = Boolean(auth?.editable) && !busy, loggedIn = auth?.logged_in === true;
        if (stv.mode === 'detail' && String(auth?.uid || '') !== stv.modalUid) closeSTVModal(false);
        const summary = $('stv-summary');
        if (summary) { summary.textContent = stv.error || (!auth ? '选择 STV 分区后读取账号…' : !auth.uid ? '尚未登录账号' : ''); summary.hidden = !summary.textContent; }
        const accounts = $('stv-accounts'), uid = String(auth?.uid || '');
        if (accounts) {
          let card = accounts.querySelector('.stv-account-card');
          if (!uid) {
            if (!auth || stv.error) accounts.replaceChildren();
            else if (!accounts.querySelector('.account-guide')) accounts.innerHTML = accountGuide('stv');
          } else {
            if (!card || card.dataset.uid !== uid) {
              card = document.createElement('article'); card.className = 'stv-account-card'; card.dataset.uid = uid;
              card.innerHTML = `<button class="stv-card-open" type="button" aria-haspopup="dialog" aria-controls="stv-account-dialog">
                <span class="book-pet pet-9" aria-hidden="true"></span>
                <span class="stv-card-copy"><strong class="stv-card-name"></strong><small class="stv-card-meta"></small></span>
                <span class="stv-card-arrow">个人页 <b aria-hidden="true">›</b></span>
              </button>
              <p class="stv-card-state"></p>
              <div class="stv-shortcuts">
                <button type="button" data-stv-jump="inventory" aria-haspopup="dialog" aria-controls="stv-account-dialog">
                  <span class="treasure uc" aria-hidden="true"></span>背包
                </button>
                <button type="button" data-stv-jump="reading" aria-haspopup="dialog" aria-controls="stv-account-dialog">
                  <span class="shelf-icon shelf-stv" aria-hidden="true"></span>阅读与奖励
                </button>
              </div>`;
              const button = card.querySelector('.stv-card-open'); button.dataset.stvAccount = uid;
              button.addEventListener('click', () => openSTVModal('detail', {uid}));
              card.querySelectorAll('[data-stv-jump]').forEach(link => {
                link.addEventListener('click', () => openSTVModal('detail', {node:link}, link.dataset.stvJump));
              });
              accounts.replaceChildren(card);
            }
            card.querySelector('.stv-card-name').textContent = auth.username || 'STV 用户'; card.querySelector('.stv-card-meta').textContent = `UID ${uid}`;
            const status = card.querySelector('.stv-card-state');
            status.textContent = auth.auth_status === 'invalid' ? '登录已失效，请重新登录' : loggedIn ? `已登录 · ${auth.running ? '挂时长运行中' : '挂时长未运行'}` : '需要重新登录';
            status.classList.toggle('is-running', loggedIn && auth.running === true); status.classList.toggle('is-error', auth.auth_status === 'invalid');
            card.querySelector('.stv-card-open').setAttribute('aria-expanded', String(stv.mode === 'detail' && stv.modalUid === uid));
          }
        }
        if ($('stv-add')) { $('stv-add').textContent = uid ? '重新登录' : '登录账号'; $('stv-add').disabled = !editable; }
        for (const id of ['stv-login','stv-register','stv-username','stv-password','stv-repeat-password']) if ($(id)) $(id).disabled = !editable;
        if ($('stv-delete')) $('stv-delete').disabled = !editable || !uid;
        if ($('stv-refresh')) $('stv-refresh').disabled = busy || stv.loading || !consoleAppid;
        for (const name of ['online','rewards']) {
          const button = $(`stv-${name}`), enabled = auth?.[`${name}_enabled`] === true;
          if (button) { button.disabled = !editable || !loggedIn; button.classList.toggle('on', enabled); button.setAttribute('aria-pressed', String(enabled)); }
        }
        for (const id of ['stv-cultivation','stv-breakthrough','stv-inventory']) if ($(id)) $(id).disabled = !editable || !loggedIn;
        syncSTVItemControls();
        if ($('stv-modal-title')) $('stv-modal-title').textContent = stv.mode === 'login' ? uid ? '重新登录 STV' : '登录 STV' : auth?.username || 'STV 账号';
        if ($('stv-modal-subtitle')) $('stv-modal-subtitle').textContent = stv.mode === 'login' ? '使用用户名和密码登录或注册。' : uid ? `UID ${uid} · ${loggedIn ? '已登录' : '需要重新登录'}` : '';
        if ($('stv-login-panel')) $('stv-login-panel').hidden = stv.mode !== 'login';
        if ($('stv-detail-panel')) $('stv-detail-panel').hidden = stv.mode !== 'detail';
        renderSTVReading(auth); renderSTVSavedDetails(auth);
      };
      const stvModalKeydown = (event) => {
        if ($('account-delete-dialog')?.open) return;
        const account = $('stv-account-dialog'); if (!account?.open) return;
        const item = $('stv-item-dialog'), modal = item?.open ? item : account;
        if (event.key === 'Escape') {
          event.preventDefault(); event.stopImmediatePropagation();
          if (modal === item) closeSTVItem();
          else if (stv.tooltipOwner) hideSTVItemTooltip();
          else closeSTVModal();
          return;
        }
        if (event.key !== 'Tab') return;
        const nodes = modalFocusable(modal), index = nodes.indexOf(document.activeElement);
        if (!nodes.length) { event.preventDefault(); modal.focus(); }
        else if (event.shiftKey && index <= 0) { event.preventDefault(); nodes.at(-1).focus(); }
        else if (!event.shiftKey && (index < 0 || index === nodes.length - 1)) { event.preventDefault(); nodes[0].focus(); }
      };
      const renderSTVSavedDetails = (auth = stv.auth) => {
        if (stv.mode !== 'detail' || String(auth?.uid || '') !== stv.modalUid) return;
        const details = auth?.details || {};
        for (const [field, action, id] of [['profile','cultivation','stv-profile-result'],['inventory','inventory','stv-inventory-result']]) {
          const target = $(id), result = details[field]; if (!target) continue;
          const signature = JSON.stringify(result ?? null);
          if (target.dataset.snapshot === signature) continue;
          target.dataset.snapshot = signature;
          if (result && typeof result === 'object') showSTVResult(action, result);
          else { target.replaceChildren(); const empty = document.createElement('p'); empty.className = 'empty'; empty.textContent = '等待后台更新'; target.appendChild(empty); }
        }
      };
      const setSTVTab = (tab, focus = false) => {
        if (!['profile','inventory','reading'].includes(tab)) return;
        if (tab !== 'inventory') { hideSTVItemTooltip(); closeSTVItem(false); }
        stv.tab = tab; stopSTVPoll(); clearSTVMessage();
        for (const name of ['profile','inventory','reading']) {
          const selected = name === tab, button = $(`stv-tab-${name}`), panel = $(`stv-panel-${name}`);
          button?.setAttribute('aria-selected', String(selected)); if (button) button.tabIndex = selected ? 0 : -1;
          if (panel) panel.hidden = !selected;
        }
        if (focus) $(`stv-tab-${tab}`)?.focus();
        renderSTVSavedDetails(); renderSTVReading(stv.auth); scheduleSTVPoll();
      };
      const openSTVModal = (mode, focus, tab = 'profile') => {
        if (!stvVisible() || !stv.auth || !['login','detail'].includes(mode) || (mode === 'detail' && !stv.auth.uid)) return;
        leaveQQReader(); leaveJinjiang(); closeZLibraryDialog(); closeSTVModal(false);
        const modal = $('stv-account-dialog'); if (!modal) return;
        stv.modalGeneration += 1; stv.mode = mode; stv.modalUid = String(stv.auth.uid || ''); stv.modalFocus = focus;
        stv.modalOverflow = document.body.style.overflow; document.body.style.overflow = 'hidden';
        renderSTV(); modal.showModal(); document.addEventListener('keydown', stvModalKeydown, true);
        if (mode === 'detail') {
          setSTVTab(tab);
          $(`stv-tab-${tab}`)?.focus({preventScroll:true});
        }
        else $('stv-username')?.focus({preventScroll:true});
      };
      const leaveSTV = () => {
        closeSTVModal(false); stv.generation += 1; stv.request += 1; stv.loading = false; stv.auth = null; stv.error = ''; renderSTV();
      };
      const showSTVResult = (action, result) => {
        const message = $('stv-result');
        if (!['cultivation','inventory','item'].includes(action)) stv.messageSource = 'action';
        const value = (input) => input === null || input === undefined || input === '' ? '未知' : String(input);
        const profile = (info) => {
          const target = $('stv-profile-result'); if (!target || !info || typeof info !== 'object') return;
          target.replaceChildren(); const list = document.createElement('dl'); list.className = 'stv-profile-grid';
          const rows = [['境界',info.realm],['修为',info.cultivation?.text || `${value(info.cultivation?.current)} / ${value(info.cultivation?.next)}`],['根基',info.foundation?.text || `${value(info.foundation?.current)} / ${value(info.foundation?.maximum)}`],['修炼速度',info.speed?.text],['状态',info.status],['修炼时长',info.training_minutes == null ? '未知' : `${info.training_minutes} 分钟`],['已读章节',info.read_chapters],['可否突破',info.breakthrough_available === true ? '可以' : '当前不可突破']];
          for (const [label, content] of rows) { const row = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd'); dt.textContent = label; dd.textContent = value(content); row.append(dt,dd); list.appendChild(row); }
          target.appendChild(list);
        };
        const itemIcon = (info, instances) => {
          const button = document.createElement('button'), picture = document.createElement('span');
          const counts = instances.map((entry) => entry.count);
          const count = counts.every((n) => Number.isSafeInteger(n) && n > 0) ? counts.reduce((total, n) => total + n, 0) : null;
          const stacked = Number.isSafeInteger(count) && count > 1;
          button.className = 'stv-item-open'; button.type = 'button';
          button.setAttribute('aria-haspopup', 'dialog');
          button.setAttribute('aria-label', `${stvItemName(info)}${stacked ? `，数量 ${count}` : ''}${stvItemActive(info) ? '，生效中' : ''}`);
          button.disabled = !instances.some((entry) => stvItemId(entry));
          picture.className = 'stv-item-picture'; picture.setAttribute('aria-hidden','true');
          if (String(info.t) !== '1' && [2,3,4].includes(Number(info.level))) picture.dataset.level = String(info.level);
          const icon = typeof info.icon === 'string' && /^https:\/\/sangtacviet\.com\/(?:linhthach\.jpg|danduoc\.jpg|congphap\.jpg|vuky\.jpg|asset\/(?:hoa|thuy|kim|moc|tho|phong|loi|quang|bang|am)\.jpg|game\/asset\/item\/(?:thon-thien-ma-cong-than-quyen\.png|thu-hon-dan\.png))$/.test(info.icon) ? info.icon : '';
          if (icon) {
            const image = document.createElement('img');
            image.src = icon; image.alt = ''; image.width = 44; image.height = 44; image.referrerPolicy = 'no-referrer';
            image.addEventListener('error', () => image.remove(), {once:true});
            picture.appendChild(image);
          }
          if (stacked) { const amount = document.createElement('span'); amount.className = 'stv-item-count'; amount.textContent = String(count); picture.appendChild(amount); }
          button.appendChild(picture);
          button.addEventListener('pointerenter', (event) => { if (event.pointerType === 'mouse') showSTVItemTooltip(button, info); });
          button.addEventListener('pointerleave', () => hideSTVItemTooltip(button));
          button.addEventListener('focus', () => { if (button.matches(':focus-visible')) showSTVItemTooltip(button, info); });
          button.addEventListener('blur', () => hideSTVItemTooltip(button));
          button.addEventListener('click', () => openSTVItem(instances, button));
          return button;
        };
        if (action === 'cultivation') profile(result);
        else if (action === 'breakthrough') { message.textContent = result?.success === true ? '突破成功' : '服务器未确认成功，请先查询修为'; if (result?.after) profile(result.after); else if (result?.refresh_error) message.textContent += '；资料刷新未完成，请先查询修为，勿重复提交'; }
        else if (action === 'inventory') {
          const target = $('stv-inventory-result');
          hideSTVItemTooltip(); target.replaceChildren();
          const active = Array.isArray(result?.act) ? result.act.filter(Boolean) : [];
          const activeIds = new Set(active.map(stvItemId));
          const available = Array.isArray(result?.list) ? result.list.filter((entry) => entry && !activeIds.has(stvItemId(entry))) : [];
          const categories = new Map([['3','功法'], ['4','武技'], ['2','丹药'], ['1','灵石'], ['other','其他']]);
          const rows = [...available, ...active.map((entry) => ({...entry, ac:true}))];
          for (const [type, label] of categories) {
            const groups = new Map();
            for (const entry of rows) {
              const kind = String(entry.t);
              if ((categories.has(kind) ? kind : 'other') !== type) continue;
              const key = typeof entry.group_key === 'string' && /^[a-f0-9]{64}$/.test(entry.group_key) ? `${stvItemActive(entry)}:${entry.group_key}` : Symbol();
              if (groups.has(key)) groups.get(key).push(entry); else groups.set(key, [entry]);
            }
            if (!groups.size) continue;
            const section = document.createElement('section'), heading = document.createElement('h4'), icons = document.createElement('div');
            section.className = 'stv-item-group'; heading.textContent = label; icons.className = 'stv-item-row';
            for (const entries of groups.values()) icons.appendChild(itemIcon(entries[0], entries));
            section.append(heading, icons); target.appendChild(section);
          }
          if (!target.childNodes.length) { const empty = document.createElement('p'); empty.className = 'empty'; empty.textContent = '暂无物品'; target.appendChild(empty); }
        } else if (action === 'item') {
          const selected = stv.item;
          if (!selected || stvItemId(result) !== selected.id) { $('stv-item-message').textContent = '未能确认当前物品，请查询背包'; return; }
          selected.active ||= stvItemActive(result);
          selected.verified = true;
          paintSTVItem(selected, result);
        } else if (action === 'use') {
          if (result?.used === true) {
            closeSTVItem();
            toast('使用成功，请查询背包确认最新状态');
          } else $('stv-item-message').textContent = '结果未确认，请先查询背包，勿重复提交';
        } else if (action === 'refresh') message.textContent = '账号资料已刷新';
      };
      const loadSTV = async () => {
        if (!stvVisible() || stv.loading || stv.inFlight) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = stv.generation, request = ++stv.request, modal = stv.modalGeneration, tab = stv.tab;
        stv.loading = true; stv.error = ''; renderSTV();
        try {
          const data = await api('stv-auth', {botAppid:appid});
          if (request === stv.request && stvScopeCurrent(appid, scope, generation)) {
            renderSTV(data);
            if (modal === stv.modalGeneration && tab === stv.tab) clearSTVMessage('load');
          }
        } catch (error) {
          if (request !== stv.request || !stvScopeCurrent(appid, scope, generation) || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error);
          else if (modal === stv.modalGeneration && tab === stv.tab) {
            stv.error = error.message;
            if ($('stv-account-dialog')?.open) {
              if (stv.messageSource !== 'action' || !$('stv-result')?.textContent) setSTVMessage(error.message, 'load');
            } else toast(error.message);
          }
        } finally { if (request === stv.request && stvScopeCurrent(appid, scope, generation)) { stv.loading = false; renderSTV(); scheduleSTVPoll(); } }
      };
      const mutateSTV = async (action, extra = {}) => {
        if (!stvVisible() || !stv.auth?.editable || stv.inFlight) return;
        const appid = consoleAppid, scope = consoleGeneration, generation = stv.generation, modal = stv.modalGeneration, tab = stv.tab, marker = {};
        const authAction = action === 'login' || action === 'register', tabRead = ['cultivation','inventory'].includes(action);
        const itemAction = action === 'item' || action === 'use', item = stv.item;
        const currentItem = () => item && item === stv.item && item.id === extra.item_id && $('stv-item-dialog')?.open;
        if (itemAction && !currentItem()) return;
        stv.inFlight = marker; stv.request += 1; stv.loading = false; stopSTVPoll(); stv.error = ''; renderSTV();
        if (itemAction) $('stv-item-message').textContent = action === 'item' ? '正在查询…' : '正在使用…';
        else if ($('stv-account-dialog')?.open) setSTVMessage(['cultivation','inventory','refresh'].includes(action) ? '正在查询…' : '正在处理…');
        const payload = JSON.stringify({action, ...extra}); if (authAction) clearSTVFields();
        try {
          const data = await api(action === 'delete' || authAction ? 'stv-auth' : 'stv-auth/action', {method:action === 'delete' ? 'DELETE' : 'POST', body:payload, botAppid:appid});
          if (!stvScopeCurrent(appid, scope, generation)) return;
          if (action === 'delete' && modal === stv.modalGeneration) closeSTVModal();
          renderSTV(data);
          const currentModal = modal === stv.modalGeneration && $('stv-account-dialog')?.open;
          if (itemAction) {
            if (currentItem()) { $('stv-item-message').replaceChildren(); showSTVResult(action, data.result); }
          } else if (currentModal) {
            if (!tabRead || tab === stv.tab) clearSTVMessage();
            if (['cultivation','breakthrough','inventory','refresh'].includes(action)) showSTVResult(action, data.result);
            else if (data.registered && data.registration_logged_in !== true) setSTVMessage('注册已成功，请登录新账号');
          }
          if (action === 'delete' || (authAction && (!data.registered || data.registration_logged_in === true))) {
            if (currentModal) closeSTVModal();
            toast(action === 'delete' ? 'STV 账号已退出' : 'STV 账号已登录');
          } else if (['online','rewards'].includes(action)) toast('STV 开关已保存');
        } catch (error) {
          if (!stvScopeCurrent(appid, scope, generation) || error.name === 'AbortError') return;
          if (error.status === 401) showAuthError(error);
          else if (itemAction) { if (currentItem()) $('stv-item-message').textContent = error.message; }
          else if (tabRead && (modal !== stv.modalGeneration || tab !== stv.tab || !$('stv-account-dialog')?.open)) return;
          else if (modal === stv.modalGeneration && $('stv-account-dialog')?.open) { setSTVMessage(error.message); toast(error.message); }
          else toast(error.message);
        } finally {
          if (stv.inFlight === marker) stv.inFlight = null;
          if (stvScopeCurrent(appid, scope, generation)) { renderSTV(); scheduleSTVPoll(); }
          else if (stvVisible() && !stv.inFlight) void loadSTV();
        }
      };
      const submitSTV = (register = false) => {
        if (stv.mode !== 'login' || !$('stv-login-form')?.reportValidity()) return;
        const username = $('stv-username').value.trim(), password = $('stv-password').value, repeat = $('stv-repeat-password').value;
        if (register && password !== repeat) return toast('两次密码输入不一致');
        void mutateSTV(register ? 'register' : 'login', {username, password, repeat_password:repeat});
      };
      const stvModal = $('stv-account-dialog');
      if (stvModal) {
        document.body.appendChild(stvModal); stvModal.tabIndex = -1;
        let backdropDown = false;
        const outside = (event) => { const rect = stvModal.getBoundingClientRect(); return event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom; };
        stvModal.addEventListener('pointerdown', (event) => { backdropDown = event.target === stvModal && outside(event); });
        stvModal.addEventListener('click', (event) => { if (event.target === stvModal && backdropDown && outside(event)) closeSTVModal(); backdropDown = false; });
        stvModal.addEventListener('cancel', (event) => { event.preventDefault(); closeSTVModal(); });
        stvModal.addEventListener('close', () => { if (!stvModal.open && stv.mode) closeSTVModal(); });
        stvModal.addEventListener('scroll', () => hideSTVItemTooltip(), true);
      }
      window.addEventListener('resize', () => hideSTVItemTooltip());
      const stvItemDialog = $('stv-item-dialog');
      stvItemDialog?.addEventListener('cancel', (event) => { event.preventDefault(); event.stopPropagation(); closeSTVItem(); });
      stvItemDialog?.addEventListener('close', () => { if (!stvItemDialog.open && stv.item) closeSTVItem(); });
      $('stv-item-close')?.addEventListener('click', () => closeSTVItem());
      $('stv-item-instance')?.addEventListener('change', (event) => selectSTVItem(event.target.value));
      $('stv-use')?.addEventListener('click', (event) => {
        const selected = stv.item;
        if (!selected?.verified || selected.active || stv.inFlight || event.currentTarget.disabled || !stvVisible()) return;
        selected.verified = false;
        void mutateSTV('use', {item_id:selected.id});
      });
      $('stv-modal-close')?.addEventListener('click', () => closeSTVModal());
      $('stv-add')?.addEventListener('click', (event) => openSTVModal('login', {node:event.currentTarget}));
      $('stv-detail-tabs')?.addEventListener('click', (event) => { const tab = event.target.closest('[data-stv-tab]'); if (tab) setSTVTab(tab.dataset.stvTab); });
      $('stv-detail-tabs')?.addEventListener('keydown', (event) => {
        const tabs = ['profile','inventory','reading'], index = tabs.indexOf(event.target.dataset.stvTab); if (index < 0) return;
        const next = event.key === 'ArrowRight' ? (index + 1) % 3 : event.key === 'ArrowLeft' ? (index + 2) % 3 : event.key === 'Home' ? 0 : event.key === 'End' ? 2 : -1;
        if (next >= 0) { event.preventDefault(); setSTVTab(tabs[next], true); }
      });
      $('stv-login-form')?.addEventListener('submit', (event) => { event.preventDefault(); submitSTV(false); });
      $('stv-register')?.addEventListener('click', () => submitSTV(true));
      $('stv-delete')?.addEventListener('click', async () => {
        const revision = stv.auth?.revision, modal = stv.modalGeneration;
        if (!await confirmAccountDelete('STV', '将退出所有机器人共用的 STV 账号，停止挂时长，并清除本地资料和阅读进度。')) return;
        if (modal !== stv.modalGeneration || !$('stv-account-dialog')?.open) return;
        if (!revision || revision !== stv.auth?.revision) return toast('账号已变化，请刷新后重新确认');
        await mutateSTV('delete', {revision});
      });
      $('stv-refresh')?.addEventListener('click', () => { if (stv.auth?.logged_in && stv.auth?.editable) void mutateSTV('refresh'); else void loadSTV(); });
      for (const name of ['online','rewards']) $(`stv-${name}`)?.addEventListener('click', () => void mutateSTV(name, {enabled:stv.auth?.[`${name}_enabled`] !== true}));
      for (const action of ['cultivation','inventory']) $(`stv-${action}`)?.addEventListener('click', () => void mutateSTV(action));
      $('stv-breakthrough')?.addEventListener('click', () => { if (confirm('确认提交一次突破？结果未确认时，请先查询修为，勿重复提交。')) void mutateSTV('breakthrough'); });
      const syncSTVTab = () => { if (!stvActive()) leaveSTV(); else if (stvVisible()) void loadSTV(); else stopSTVPoll(); };
      botTabs?.addEventListener('click', () => queueMicrotask(syncSTVTab));
      botTabs?.addEventListener('keydown', (event) => { if (['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) queueMicrotask(syncSTVTab); });
      window.addEventListener('pagehide', leaveSTV);
      document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') stopSTVPoll(); else syncSTVTab(); });

      const leaveQQReader = () => backQQReaderList(false);
      window.addEventListener('pagehide', () => {
        hideQQReaderKey(); clearQQReaderManual(); void stopQQReaderApp(true, true, true);
        qqReader.adding = false; qqReader.detailId = ''; qqReader.modalRestoreFocus = false; syncQQReaderModal();
        if (qqReader.scanId || qqReader.scanStarting) fetch(botApiUrl('qq-reader-auth/scan'), {method:'DELETE', credentials:'same-origin', keepalive:true, headers:{'Content-Type':'application/json'}, body:JSON.stringify({scan_id:qqReader.scanId})}).catch(() => {});
        qqReader.scanIntent += 1; qqReader.scanGeneration += 1; qqReader.scanStarting = false;
        qqReader.scanId = ''; qqReader.image = ''; qqReader.scanSchedule = null;
        pauseQQReaderScanPoll();
      });
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'hidden') {
          hideQQReaderKey();
          maskQQReaderManualKey();
          pauseQQReaderScanPoll();
          stopZLibraryAccount();
        } else {
          qqReader.scanSchedule?.(0);
          void loadZLibraryAccount();
        }
      });

       const addPanAccount = async (platform) => { const input = document.querySelector(`[data-pan-cookie="${CSS.escape(platform)}"]`); const button = document.querySelector(`[data-pan-add="${CSS.escape(platform)}"]`); const cookie = input?.value.trim(); if (!cookie) return toast('请先粘贴 Cookie'); if (button) button.disabled = true; try { await api(`pan-accounts/${encodeURIComponent(platform)}`, {method:'POST', body:JSON.stringify({cookie})}); if (input) input.value = ''; toast(`${platform}账号已保存`); await load(); } catch (error) { if (error.status === 401) showAuthError(error); else toast(error.message); } finally { if (button) button.disabled = false; } };
       const startQuarkWebScan = async (button) => {
         if (!snapshot?.pans?.editable) return toast('数据库未配置，扫码账号不能保存');
         const scopeGeneration = consoleGeneration;
         await stopQuarkWebScan();
         if (scopeGeneration !== consoleGeneration) return;
         const generation = ++quarkWebScanGeneration;
         if (button) { button.disabled = true; button.textContent = '正在获取二维码'; }
         const statusNode = document.querySelector('[data-quark-scan-status]');
         try {
           const result = await api(`pan-accounts/${encodeURIComponent('夸克')}/scan`, {method:'POST', body:'{}'});
           if (scopeGeneration !== consoleGeneration || generation !== quarkWebScanGeneration) return;
           quarkWebScanId = String(result.scan_id || '');
           const image = document.querySelector('[data-quark-scan-image]');
           if (image) { image.src = result.qr_image; image.hidden = false; }
           if (statusNode) statusNode.textContent = result.message || '请使用夸克 App 扫描二维码。';
           const cancel = document.querySelector('[data-quark-scan-cancel]');
           if (cancel) cancel.hidden = false;
           if (button) { button.disabled = false; button.textContent = '重新获取二维码'; }
           const scanId = quarkWebScanId;
           const poll = async () => {
             if (!scanId || scanId !== quarkWebScanId || generation !== quarkWebScanGeneration) return;
             try {
               const state = await api(`pan-accounts/${encodeURIComponent('夸克')}/scan/${encodeURIComponent(scanId)}`);
               if (scanId !== quarkWebScanId || generation !== quarkWebScanGeneration) return;
               const label = document.querySelector('[data-quark-scan-status]');
               if (label) label.textContent = state.message || '正在等待扫码。';
               if (state.status === 'waiting' || state.status === 'saving') {
                 quarkWebScanTimer = setTimeout(poll, 2000);
                 return;
               }
               quarkWebScanId = '';
               quarkWebScanTimer = null;
               try { await api(`pan-accounts/${encodeURIComponent('夸克')}/scan/${encodeURIComponent(scanId)}`, {method:'DELETE'}); } catch (_) {}
               if (scopeGeneration !== consoleGeneration || generation !== quarkWebScanGeneration) return;
               const qr = document.querySelector('[data-quark-scan-image]');
               if (qr) { qr.removeAttribute('src'); qr.hidden = true; }
               const cancelButton = document.querySelector('[data-quark-scan-cancel]');
               if (cancelButton) cancelButton.hidden = true;
               const startButton = document.querySelector('[data-quark-scan-start]');
               if (startButton) { startButton.disabled = false; startButton.textContent = '获取二维码'; }
               if (state.status === 'success') {
                 activePanObject = null;
                 toast(state.message || '夸克账号已添加');
                 await load();
               }
             } catch (error) {
               if (scopeGeneration !== consoleGeneration || generation !== quarkWebScanGeneration || error.name === 'AbortError') return;
               if (error.status === 401) { showAuthError(error); return; }
               const label = document.querySelector('[data-quark-scan-status]');
               if (label) label.textContent = error.message || '正在重试查询扫码状态。';
               quarkWebScanTimer = setTimeout(poll, 3000);
             }
           };
           quarkWebScanTimer = setTimeout(poll, 1500);
         } catch (error) {
           if (scopeGeneration !== consoleGeneration || generation !== quarkWebScanGeneration || error.name === 'AbortError') return;
           if (button) { button.disabled = false; button.textContent = '获取二维码'; }
           if (statusNode) statusNode.textContent = error.message || '二维码获取失败。';
           if (error.status === 401) showAuthError(error); else toast(error.message);
         }
       };
       const deletePanAccount = async (platform, index, button) => {
         const credential = button.dataset.credentialRef;
         if (!await confirmAccountDelete(platform + '网盘', `将移除所有机器人共用的${platform}网盘账号 ${index}，网盘中的文件会保留。`)) return;
         if (!button.isConnected || !credential || button.dataset.credentialRef !== credential) return toast('账号已变化，请刷新后重新确认');
         button.disabled = true;
         try {
           await api(`pan-accounts/${encodeURIComponent(platform)}`, {method:'DELETE', body:JSON.stringify({index:Number(index),credential_ref:credential})});
           toast('账号已删除'); await load();
         } catch (error) {
           if (error.name === 'AbortError') return;
           if (error.status === 401) showAuthError(error); else toast(error.message);
         } finally { button.disabled = false; }
       };
       const quarkProfileRefreshIntervalMs = 300000;
       const quarkProfileRetryIntervalMs = 60000;
       let quarkProfileRefreshAfter = 0;
       let quarkProfileRefreshPromise = null;
       const renderQuarkAccountCards = () => {
         if (activePanObject?.platform === '夸克') return;
         const quark = snapshot?.pans?.items?.find((item) => item.key === '夸克');
         if (!quark) return;
         const grid = document.querySelector('[data-pan-card="夸克"] [data-pan-browser] .pan-object-grid');
         if (!grid) return;
         grid.innerHTML = panAccountRows(quark, snapshot.pans.editable);
         grid.querySelectorAll('[data-pan-object-open]').forEach((node) => node.addEventListener('click', () => openPanObject(node.dataset.panObjectOpen, node.dataset.panObjectType, node.dataset.index)));
         grid.querySelectorAll('[data-pan-account-enable]').forEach((node) => node.addEventListener('click', () => changePanAccountEnabled(node.dataset.panAccountEnable, node.dataset.index, node)));
         grid.querySelectorAll('[data-pan-account-default]').forEach((node) => node.addEventListener('click', () => changePanAccountDefault(node.dataset.panAccountDefault, node.dataset.index, node)));
       };
       const refreshQuarkProfilesSilently = () => {
         if (document.visibilityState !== 'visible' || activeView !== 'pans' || activePanTab !== '夸克' || !snapshot) return;
         if (quarkProfileRefreshPromise) return quarkProfileRefreshPromise;
         if (Date.now() < quarkProfileRefreshAfter) return;
         const quark = snapshot.pans?.items?.find((item) => item.key === '夸克');
         const accounts = Array.isArray(quark?.account_summary) ? quark.account_summary : [];
         if (!accounts.length) return;
         const generation = consoleGeneration;
         const pending = api('pan-accounts/夸克').then((data) => {
           // 保存账号或开关时 load() 可能换过快照，旧请求不得覆盖新状态。
           if (snapshot?.pans?.items?.find((item) => item.key === '夸克') !== quark) return;
           if (!Array.isArray(data.accounts)) throw new Error('账号资料格式错误');
           quark.account_summary = data.accounts;
           quark.accounts = data.accounts.length;
           quark.configured = data.accounts.length > 0;
           if (data.default_account != null) quark.default_account = data.default_account;
           if (data.selected_account != null) quark.selected_account = data.selected_account;
           const meta = document.querySelector('[data-pan-tab-meta="夸克"]');
           if (meta) meta.textContent = `${data.accounts.length} 个账号 · ${data.accounts.filter((account) => account?.enabled !== false).length} 启用`;
           renderQuarkAccountCards();
           quarkProfileRefreshAfter = Date.now() + quarkProfileRefreshIntervalMs;
         }).catch((error) => {
           if (generation !== consoleGeneration || error.name === 'AbortError') return;
           quarkProfileRefreshAfter = Date.now() + quarkProfileRetryIntervalMs;
           if (error.status === 401) showAuthError(error);
         }).finally(() => { if (quarkProfileRefreshPromise === pending) quarkProfileRefreshPromise = null; });
         quarkProfileRefreshPromise = pending;
         return quarkProfileRefreshPromise;
       };
       const savePanDirectory = async (platform, button) => { const input = document.querySelector(`[data-pan-dir="${CSS.escape(platform)}"]`); const field = input?.dataset.panDirField; const value = input?.value.trim(); if (!field || !value) return toast('请输入上传目录'); if (button) button.disabled = true; try { const result = await api('config', {method:'POST', body:JSON.stringify({fields:{[field]:value}})}); toast(result.message || `${platform}上传目录已保存`); await load(); } catch (error) { if (error.status === 401) showAuthError(error); else toast(error.message); } finally { if (button) button.disabled = false; } };
       const changePanAccountEnabled = async (platform, index, node) => { if (!snapshot || !snapshot.pans.editable) return toast('数据库未配置，账号状态不能保存'); const enabled = node.dataset.enabled !== 'true'; node.disabled = true; try { const result = await api(`pan-accounts/${encodeURIComponent(platform)}/enable`, {method:'POST', body:JSON.stringify({index:Number(index), enabled})}); toast(result.message || `账号${enabled ? '已启用' : '已停用'}`); await load(); } catch (error) { node.disabled = false; if (error.status === 401) showAuthError(error); else toast(error.message); } };
       const changePanAccountDefault = async (platform, index, node) => { if (!snapshot || !snapshot.pans.editable) return toast('数据库未配置，默认账号不能保存'); node.disabled = true; try { const result = await api(`pan-accounts/${encodeURIComponent(platform)}/default`, {method:'POST', body:JSON.stringify({index:Number(index)})}); toast(result.message || `${platform}默认账号已更新`); await load(); } catch (error) { node.disabled = false; if (error.status === 401) showAuthError(error); else toast(error.message); } };
      const showAuthError = (error) => { if (error.name === 'AbortError') return; if (error.status === 401) { location.reload(); return; } if ($('popover-logout')) $('popover-logout').hidden = true; showNotice(error.status === 503 ? '登录服务尚未启用，请联系管理员。' : '控制台数据暂时不可用，请稍后重试。'); };
      adminChip.addEventListener('click', () => {
        if (!adminPopover.hidden) return closeAdminPopover();
        closeMsgHeadMenu();
        closeMobileMenu();
        adminPopover.hidden = false;
        adminPopover.scrollTop = 0;
        adminChip.setAttribute('aria-expanded', 'true');
      });
      const dismissAdminMenu = (event) => {
        if (adminPopover.hidden || adminChip.parentElement.contains(event.target)) return;
        closeAdminPopover();
        if (!dockRail.contains(event.target)) resetDock();
      };
      document.addEventListener('click', dismissAdminMenu);
      document.addEventListener('focusin', dismissAdminMenu);
      document.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape' || adminPopover.hidden) return;
        event.preventDefault();
        closeAdminPopover();
        adminChip.focus({preventScroll:true});
      });
      adminRoster.addEventListener('click', () => {
        if (!consoleAppid || consoleEntering || !snapshot || adminRoster.hidden || adminPopover.hidden) return;
        closeAdminPopover();
        resetDock();
        // 复用基础设置里的名单编辑器，权限、保存和取消均走原有流程。
        if (activeView !== 'bot') setView('bot');
        if (activeView !== 'bot') return;
        $('bot-tab-basic').click();
        const entry = $('basic-config-editor').querySelector('[data-settings-open="admins"]');
        if (!entry || entry.disabled) return toast('管理员名单暂时不可用');
        entry.scrollIntoView({block:'nearest'});
        entry.click();
      });

      // 切换和排序共用一个写入入口。排序成功只刷新图鉴，不重绘其他页的表单。
      let novelAction = null;
      const novelGrid = $('novel-grid');
      const novelRoot = $('novels');
      const cancelNovelDrag = bindNovelOrdering(novelRoot, moveNovel, changeNovel, toast);
      const setNovelBusy = (busy) => {
        novelRoot.setAttribute('aria-busy',String(busy));
        novelRoot.querySelectorAll('button[data-switch]').forEach(node=>{
          node.disabled = busy || !snapshot?.novels?.editable;
        });
      };
      function renderNovelControls(novels) {
        cancelNovelDrag();
        const sortable = Boolean(novels.editable && novels.order_revision);
        novelGrid.dataset.sortable = String(sortable);
        $('novel-order-hint').textContent = sortable
          ? '拖动图标调整找书顺序，已关闭的平台排在最后'
          : '点击平台切换开关，已关闭的平台排在最后';
        [['global-switch', '__global__', novels.global_enabled, '切换所有机器人的小说功能'], ['test-switch', '__test__', novels.test_mode, '切换所有机器人的管理员测试模式']].forEach(([id, key, enabled, label]) => { const node = $(id); node.className = `switch ${enabled ? 'on' : ''}`; node.dataset.switch = key; node.dataset.enabled = String(Boolean(enabled)); node.disabled = !novels.editable; node.setAttribute('aria-label', label); node.setAttribute('aria-pressed', String(Boolean(enabled))); });
        const platforms = novels.platforms || [];
        const enabledCount = platforms.filter((item) => item.enabled).length;
        const totalCount = platforms.length;
        if ($('novel-master-label')) $('novel-master-label').textContent = novels.global_enabled ? '下载入口已开启' : '下载入口已关闭';
        if ($('novel-enabled-count')) $('novel-enabled-count').textContent = `${enabledCount} / ${totalCount} 已开启`;
        if ($('novel-test-label')) $('novel-test-label').textContent = novels.test_mode ? '已开启，仅限管理员' : '测试模式未开启';

        const marks = platforms.map((item) => {
          const entryLabel = item.key === '书耽'
            ? (item.enabled ? '允许找书和分享链接下载' : '已关闭书耽找书和下载')
            : (item.enabled ? '允许识别链接并进入下载流程' : '当前不会响应此平台链接');
          const art = novelArt.get(item.key) || 'novel-symbol symbol-b col-3 row-2';
          return `<button type="button" class="novel-item" data-switch="${esc(item.key)}" data-enabled="${Boolean(item.enabled)}"
            aria-label="切换${esc(item.name)}" aria-describedby="novel-order-keys" aria-pressed="${Boolean(item.enabled)}" title="${esc(item.name)} · ${entryLabel}${sortable ? ' · 拖动排序' : ''}"
            ${novels.editable ? '' : 'disabled'}>
            <span aria-hidden="true" class="${art}"></span>
            <strong>${esc(item.name)}</strong><span class="novel-check" aria-hidden="true"></span>
            <span class="novel-description">${entryLabel}</span>
          </button>`;
        });
        const midpoint = Math.ceil(totalCount / 2);
        $('novel-grid').innerHTML = totalCount ? [marks.slice(0,midpoint),marks.slice(midpoint)]
          .map((page) => `<div class="novel-leaf">${page.join('')}</div>`).join('') : '<div class="empty">没有可用小说平台</div>';
        if (novelAction) setNovelBusy(true);
      }

      async function moveNovel(node, target, keyboard=false) {
        const before = snapshot?.novels;
        if (!before?.editable || !before.order_revision || novelAction || activeView !== 'novels') return;
        const items = [...before.platforms];
        const index = items.findIndex(item=>item.key === node.dataset.switch);
        const dest = items.findIndex(item=>item.key === target.dataset.switch);
        if (index < 0 || dest < 0 || index === dest || items[index].enabled !== items[dest].enabled) return;
        const [moved] = items.splice(index,1);
        items.splice(dest,0,moved);
        const order = items.map(item=>item.key);
        const action = novelAction = {};
        const generation = consoleGeneration;
        const current = () => action === novelAction && consoleGeneration === generation && Boolean(snapshot);
        renderNovelControls({...before,platforms:items});
        $('novel-order-hint').textContent = '正在保存找书顺序…';
        try {
          const data = await api('novel-order',{method:'POST',body:JSON.stringify({order,revision:before.order_revision})});
          if (!current()) return;
          if (!data.order_revision) throw new Error('未能确认排序结果');
          snapshot.novels = {...before,platforms:items,order_revision:data.order_revision};
          if (activeView === 'novels') toast('已保存，下一次找书按新顺序排列');
        } catch (error) {
          if (!current()) return;
          if (error.status === 401) return showAuthError(error);
          // 请求中断时只读复核，不能盲目重复写入或覆盖其他管理员的修改。
          let message = error.message || '排序未保存';
          try {
            const latest = (await api('dashboard')).novels;
            if (!current()) return;
            if (latest?.order_revision) {
              snapshot.novels = latest;
              if (latest.platforms.length === order.length && latest.platforms.every((it,i)=>it.key === order[i])) {
                message = '已确认，找书顺序已保存';
              }
            }
          } catch (checkError) {
            if (!current()) return;
            if (checkError.status === 401) return showAuthError(checkError);
            message = '无法确认排序结果，请刷新后检查';
          }
          if (activeView === 'novels') toast(message);
        } finally {
          if (current()) {
            novelAction = null;
            renderNovelControls(snapshot.novels);
            setNovelBusy(false);
            if (keyboard && activeView === 'novels') {
              const focus = [...novelGrid.querySelectorAll('.novel-item')].find(it=>it.dataset.switch === moved.key);
              focus?.focus({preventScroll:true});
              focus?.scrollIntoView({block:'nearest'});
            }
          }
        }
      }

      async function changeNovel(node) {
        if (novelAction || activeView !== 'novels' || !snapshot?.novels?.editable) return;
        const action = novelAction = {};
        const enabled = node.dataset.enabled !== 'true';
        const restoreFocus = node.matches(':focus-visible');
        setNovelBusy(true);
        try {
          await api('novel-switch',{method:'POST',body:JSON.stringify({key:node.dataset.switch,enabled})});
          if (action !== novelAction) return;
          toast('小说开关已更新，对所有机器人生效');
          await load();
        } catch (error) {
          if (action !== novelAction) return;
          if (error.status === 401) showAuthError(error);
          else toast(error.message);
        } finally {
          if (action === novelAction) {
            novelAction = null;
            setNovelBusy(false);
            if (restoreFocus && activeView === 'novels' && document.activeElement === document.body) {
              const next = [...novelRoot.querySelectorAll('button[data-switch]')].find(it=>it.dataset.switch === node.dataset.switch);
              next?.focus();
            }
          }
        }
      }
       const changePanEnabled = async (key, node) => { if (!snapshot || !snapshot.pans.editable) return toast('数据库未配置，网盘开关不能保存'); const enabled = node.dataset.enabled !== 'true'; node.disabled = true; try { const result = await api('pan-enable', {method:'POST', body:JSON.stringify({key, enabled})}); toast(result.message || `网盘${enabled ? '已开启' : '已关闭'}`); await load(); } catch (error) { node.disabled = false; if (error.status === 401) showAuthError(error); else toast(error.message); } };
      const load = async () => { if (!consoleAppid) return loadBotProfile(); try { render(await api('dashboard')); void loadBotProfile(); if ($('popover-logout')) $('popover-logout').hidden = false; setView(viewFromUrl(), false); } catch (error) { showAuthError(error); } };
      $('popover-logout').addEventListener('click', async (event) => {
        const button = event.currentTarget;
        button.disabled = true;
        button.querySelector('span').textContent = '正在退出…';
        clearShaoniandreamLogin(); leaveQQReader(); leaveJinjiang(); leaveSTV();
        try { await api('logout', {method:'POST'}); } finally { location.reload(); }
      });
      document.querySelectorAll('[data-view]').forEach((node) => node.addEventListener('click', (event) => { event.preventDefault(); setView(node.dataset.view); }));
      window.addEventListener('popstate', () => {
        const appid = String(new URLSearchParams(location.search).get('appid') || '').trim();
        if (!appid) { exitBotConsole(false); return; }
        if (appid === consoleAppid) { setView(viewFromUrl(), false); return; }
        const profile = botProfileForAppid(appid);
        if (profile.appid) { exitBotConsole(false); void enterBotConsole(profile, false); }
        else exitBotConsole(false);
      });

      // ---------- 消息记录页 ----------
      const msgHistoryPageSize = 96;
      const msgHistoryInitialPageSize = 16;
      const msgHistoryMinScrollBatch = 2;
      const msgHistoryViewportScreens = 9;
      const msgHistoryPreloadScreens = 3;
      const msgHistoryStepScreens = 2;
      const msgHistoryMaxScrollBatch = 24;
      const msgHistoryPrefetchLifetime = 30000;
      const msgHistoryPrefetchSize = 48;
      const msgHistoryPrefetch = new Map();
      const msgHistoryRetryDelays = [300, 900];
      let msgHistoryEdgeIntent = null;
      const msgReturnLatest = {scope:'', pending:false};
      const msgState = { selectedAppid:'', scopeGeneration:0, filter:'all', recalledOnly:false, search:'', chatId:'', chatType:'group', chatAppid:'', chatRemoved:false, chats:[], realtimeChats:new Map(), groupMembership:new Map(), messages:[], historyData:null, historyWindow:null, historyCache:new Map(), renderedChatId:'', messageRenderSignature:null, initialScrollChatId:'', positionToken:0, positionFrame:null, positionAbort:null, positionObserver:null, positionBody:null, positionTop:null, bottomFollowPaused:false, pendingNewMessages:0, historyRequest:0, historyOlderRequest:0, historyOlderLoading:false, historyScrollTop:0, chatListRequest:0, chatListAbort:null, chatListPromise:null, chatListKey:'', chatListRendered:false, chatListServerLoaded:false, chatListComplete:false, chatListTag:'', chatListBase:null, chatListFailed:false, chatListTopPending:false, chatListScrollActive:false, chatListPointerActive:false, chatListScrollTimer:null, chatListPendingData:null, chatListRows:[], chatListRowHeight:52, chatListWindowStart:-1, chatListWindowEnd:-1, historyAbort:null, historyOlderAbort:null, readInFlight:new Set(), chatRenderTimer:null, realtimeMessageTimer:null, realtimeMessageCount:0, realtimeToBottom:false, realtimeRenderChatId:'', quote:null, mute:{member:'',name:''}, mutes:new Map(), muteRequestAt:0, sendType:'text', sendMode:'default', muteMinutes:30, timer:null, muteTimer:null, eventSocket:null, eventSource:null, eventTransport:'', eventReconnect:null, eventRefreshTimer:null, eventKeys:new Set(), eventKeyOrder:[], eventKeyPrimaryIds:new Map(), adminByChat:new Map(), adminScanAttempted:new Set(), adminScanFailures:new Map(), adminCheckedAt:new Map(), adminRequestToken:0, lastRolesAt:0, lastRolesChatId:'', lastRolesAppid:'', botIsAdmin:false, botRole:'', panSelectionData:null, panSelectionRequest:0, panSelectionLoading:false, panSelectionSaving:false, profiles:{}, pastedImage:null, pastedImageFile:null, pastedImageSource:'', composerAttachment:null, mediaData:null, mediaFile:null, mediaName:'', mediaType:0, mediaMime:'', composerSelection:null, sending:false, optimisticSends:new Map(), optimisticSeq:0, multi:false, selected:new Set(), ctxMsg:null, ctxUser:null };
      const msgSearchInput = $('msg-search-input');
      const msgSearchToggle = $('msg-search-toggle');
      let msgSearchFrame = null;
      const cancelMsgSearch = () => {
        if (msgSearchFrame !== null) cancelAnimationFrame(msgSearchFrame);
        msgSearchFrame = null;
      };
      const setMsgSearchOpen = (open) => {
        $('msg-search').hidden = !open;
        msgSearchToggle.setAttribute('aria-expanded', String(open));
        msgSearchToggle.title = open ? '关闭搜索' : '搜索群 ID 或用户 ID';
        msgSearchToggle.setAttribute('aria-label', open ? '关闭搜索' : '搜索会话');
        if (open) { msgSearchInput.focus(); return; }
        cancelMsgSearch();
        msgSearchInput.value = '';
        $('msg-search-clear').hidden = true;
      };
      const msgScopeKey = (type, id, appid = msgState.selectedAppid) => JSON.stringify([String(appid || '').trim(), String(type || 'group'), String(id || '')]);
      const msgChatKey = (chat) => msgScopeKey(chat?.chat_type, chat?.chat_id, chat?.appid);
      const msgInSelectedBot = (source) => Boolean(msgState.selectedAppid) && String(source?.appid || '').trim() === msgState.selectedAppid;
      // 索引和当前会话列表共用行对象。机器人、会话类型和会话 ID 必须同时匹配。
      let msgChatIndex = new Map();
      const pendingMsgChatKeys = new Set();
      let nextMsgOverlaySweep = 0;
      let msgListRenderGeneration = 0;
      const msgReadAgain = new Set();
      const msgReadOverrides = new Map();
      const applyMsgReadOverride = (chat, snapshotId) => {
        if (!msgReadOverrides.size) return chat;
        const scope = msgChatKey(chat);
        const override = msgReadOverrides.get(scope);
        if (!override) return chat;
        // 已读前发出的列表可能在点击后才返回，甚至带有本地尚未显示的时间戳。
        if (snapshotId && (snapshotId <= override.throughRequest || msgState.readInFlight.has(scope))) {
          return Number(chat.unread || 0) > 0 ? {...chat, unread:0} : chat;
        }
        const lastTs = Number(chat?.last_ts || 0);
        if (Number(chat?.unread || 0) > 0 && lastTs > Number(override.lastTs || 0)) {
          msgReadOverrides.delete(scope);
          return chat;
        }
        if (lastTs > Number(override.lastTs || 0)) {
          override.lastTs = lastTs;
        }
        return Number(chat?.unread || 0) > 0 ? {...chat, unread:0} : chat;
      };
      const rememberMsgRead = (chatType, chatId, appid) => {
        const scope = msgScopeKey(chatType, chatId, appid);
        const current = msgChatIndex.get(scope);
        const overlay = msgState.realtimeChats.get(scope);
        const latest = !overlay ? current : !current ? overlay
          : Number(overlay.last_ts || 0) >= Number(current.last_ts || 0) ? overlay : current;
        msgReadOverrides.delete(scope);
        msgReadOverrides.set(scope, {
          lastTs:Number(latest?.last_ts || 0),
          throughRequest:msgState.chatListRequest,
        });
        while (msgReadOverrides.size > 2048) msgReadOverrides.delete(msgReadOverrides.keys().next().value);
      };
      const msgMatchesCurrent = (type, id, appid) => msgState.chatType === type && msgState.chatId === String(id || '')
        && Boolean(appid) && String(appid) === msgState.chatAppid && String(appid) === msgState.selectedAppid;
      let msgMemberScopeGeneration = 0;
      const msgMemberStateCache = new Map();
      const msgConfirmedRecallScopes = new Map();
      let composerImageObjectUrl = '';
      const releaseComposerImagePreview = () => {
        if (composerImageObjectUrl) URL.revokeObjectURL(composerImageObjectUrl);
        composerImageObjectUrl = '';
      };
      const composerHasImage = () => Boolean(msgState.pastedImageFile || String(msgState.pastedImage || '').trim() || String(msgState.pastedImageSource || '').trim());
      const composerHasMedia = () => Boolean((msgState.mediaFile || String(msgState.mediaData || '').trim()) && Number(msgState.mediaType || 0));
      const composerImageMarker = '\uFFFC';
      const getComposerEditor = () => $('msg-editor');
      const syncComposerImageState = () => {
        const editor = getComposerEditor();
        if (composerHasImage() && !editor?.querySelector('[data-composer-image="1"]')) {
          releaseComposerImagePreview();
          msgState.pastedImage = null;
          msgState.pastedImageFile = null;
          msgState.pastedImageSource = '';
          $('msg-input-box')?.classList.remove('has-inline-image');
        }
      };
      const composerNodeText = (node, root = false) => {
        if (!node) return '';
        if (node.nodeType === Node.TEXT_NODE) return String(node.nodeValue || '');
        if (node.nodeType !== Node.ELEMENT_NODE) return '';
        if (node.dataset?.composerQuote === '1' || node.dataset?.composerAttachment === '1') return '';
        if (node.dataset?.composerMention) {
          const id = String(node.dataset.composerMention);
          return id === 'all' || /^[A-Za-z0-9_-]{5,128}$/.test(id) ? `<@${id}>` : '';
        }
        if (node.dataset?.composerImage === '1') return composerImageMarker;
        if (node.tagName === 'BR') return '\n';
        let result = Array.from(node.childNodes || []).map((child) => composerNodeText(child)).join('');
        if (!root && ['DIV', 'P', 'LI'].includes(node.tagName) && result && !result.endsWith('\n')) result += '\n';
        return result;
      };
      const getComposerText = () => composerNodeText(getComposerEditor(), true).replace(/\u00a0/g, ' ');
      const saveComposerSelection = () => {
        const editor = getComposerEditor();
        const selection = window.getSelection?.();
        if (!editor || !selection || !selection.rangeCount) return;
        const range = selection.getRangeAt(0);
        if (editor.contains(range.commonAncestorContainer)) msgState.composerSelection = range.cloneRange();
      };
      const restoreComposerSelection = () => {
        const editor = getComposerEditor();
        const selection = window.getSelection?.();
        if (!editor || !selection) return null;
        const range = msgState.composerSelection && editor.contains(msgState.composerSelection.commonAncestorContainer)
          ? msgState.composerSelection.cloneRange() : document.createRange();
        if (!msgState.composerSelection || !editor.contains(range.commonAncestorContainer)) {
          range.selectNodeContents(editor);
          range.collapse(false);
        }
        selection.removeAllRanges();
        selection.addRange(range);
        return range;
      };
      const insertComposerText = (value) => {
        const editor = getComposerEditor();
        if (!editor || !value) return;
        editor.focus();
        const range = restoreComposerSelection();
        if (!range) return;
        range.deleteContents();
        syncComposerDraftItems();
        const text = document.createTextNode(String(value));
        range.insertNode(text);
        range.setStartAfter(text);
        range.collapse(true);
        const selection = window.getSelection?.();
        selection?.removeAllRanges();
        selection?.addRange(range);
        msgState.composerSelection = range.cloneRange();
      };
      const insertComposerImage = (source) => {
        const editor = getComposerEditor();
        if (!editor || !source) return;
        editor.querySelector('[data-composer-image="1"]')?.remove();
        editor.focus();
        const range = restoreComposerSelection();
        if (!range) return;
        range.deleteContents();
        syncComposerDraftItems();
        const wrapper = document.createElement('span');
        wrapper.className = 'composer-inline-image';
        wrapper.dataset.composerImage = '1';
        wrapper.contentEditable = 'false';
        const image = document.createElement('img');
        image.src = source;
        image.alt = '待发送图片';
        image.draggable = false;
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.textContent = '×';
        remove.setAttribute('aria-label', '移除图片');
        remove.addEventListener('click', (event) => { event.preventDefault(); event.stopPropagation(); clearMsgImage(); });
        wrapper.append(image, remove);
        range.insertNode(wrapper);
        const spacer = document.createTextNode(' ');
        wrapper.after(spacer);
        range.setStartAfter(spacer);
        range.collapse(true);
        const selection = window.getSelection?.();
        selection?.removeAllRanges();
        selection?.addRange(range);
        msgState.composerSelection = range.cloneRange();
        editor.closest('.msg-input-box')?.classList.add('has-inline-image');
      };
      const setMsgMobileChatOpen = (open) => {
        const shell = $('msg-shell');
        const back = $('msg-mobile-back');
        if (!open) resetMsgScrollDate();
        if (back && !open && document.activeElement === back) back.blur();
        if (shell) shell.classList.toggle('msg-mobile-chat-open', Boolean(open));
        document.body.classList.toggle('msg-mobile-chat-view', Boolean(open));
        if (back) {
          back.hidden = !open;
          back.tabIndex = open ? 0 : -1;
          back.removeAttribute('aria-hidden');
        }
      };
      const msgLayout = {listWidth:273, composerHeight:173, listCollapsed:false, composerCollapsed:false, loaded:false, persisted:false, revision:0, saveTimer:null};
      const normalizeMsgLayout = (value = {}) => {
        const data = value && typeof value === 'object' ? value : {};
        const width = Number.parseInt(data.list_width ?? data.listWidth, 10);
        const height = Number.parseInt(data.composer_height ?? data.composerHeight, 10);
        const bool = (item, fallback = false) => {
          if (typeof item === 'boolean') return item;
          if (['1','true','yes','on','开启'].includes(String(item ?? '').trim().toLowerCase())) return true;
          if (['0','false','no','off','关闭'].includes(String(item ?? '').trim().toLowerCase())) return false;
          return fallback;
        };
        return {
          listWidth:Number.isFinite(width) ? Math.max(220, Math.min(680, width)) : 273,
          composerHeight:Number.isFinite(height) ? Math.max(123, Math.min(420, height)) : 173,
          listCollapsed:bool(data.list_collapsed ?? data.listCollapsed),
          composerCollapsed:bool(data.composer_collapsed ?? data.composerCollapsed),
        };
      };
      const applyMsgLayout = (value = {}, persist = false) => {
        const next = normalizeMsgLayout(value);
        msgLayout.revision += 1;
        Object.assign(msgLayout, next);
        const shell = $('msg-shell');
        if (shell) {
          shell.style.setProperty('--msg-list-width', `${next.listWidth}px`);
          shell.classList.toggle('msg-list-collapsed', next.listCollapsed);
          shell.classList.toggle('msg-composer-collapsed', next.composerCollapsed);
          shell.classList.toggle('msg-composer-compact', !next.composerCollapsed && next.composerHeight < 150);
        }
        const composer = $('msg-composer');
        if (composer) composer.style.height = next.composerCollapsed ? '38px' : `${next.composerHeight}px`;
        $('msg-list-resizer').setAttribute('aria-valuenow', String(next.listWidth));
        $('msg-composer-resizer').setAttribute('aria-valuenow', String(next.composerHeight));
        const listToggle = $('msg-list-collapse');
        if (listToggle) {
          listToggle.setAttribute('aria-expanded', String(!next.listCollapsed));
          listToggle.setAttribute('aria-label', next.listCollapsed ? '展开会话列表' : '收起会话列表');
          listToggle.title = next.listCollapsed ? '展开会话列表' : '收起会话列表';
        }
        const composerToggle = $('msg-composer-toggle');
        if (composerToggle) {
          composerToggle.setAttribute('aria-expanded', String(!next.composerCollapsed));
          composerToggle.setAttribute('aria-label', next.composerCollapsed ? '展开编辑区' : '收起编辑区');
          composerToggle.title = next.composerCollapsed ? '展开编辑区' : '收起编辑区';
        }
        if (persist) queueMsgLayoutSave();
      };
      const queueMsgLayoutSave = () => {
        if (!msgLayout.loaded || !consoleAppid) return;
        if (msgLayout.saveTimer) clearTimeout(msgLayout.saveTimer);
        const appid = consoleAppid, generation = consoleGeneration, revision = msgLayout.revision;
        const layout = {list_width:msgLayout.listWidth, composer_height:msgLayout.composerHeight,
          list_collapsed:msgLayout.listCollapsed, composer_collapsed:msgLayout.composerCollapsed};
        msgLayout.saveTimer = setTimeout(async () => {
          msgLayout.saveTimer = null;
          if (appid !== consoleAppid || generation !== consoleGeneration) return;
          try {
            const data = await api('message/layout', {method:'POST', body:JSON.stringify(layout)});
            msgLayout.persisted = Boolean(data.persisted);
            if (data.layout && revision === msgLayout.revision) applyMsgLayout(data.layout, false);
          } catch (error) {
            if (error.name !== 'AbortError' && error.status !== 409 && error.status !== 401) toast('消息布局保存失败');
          }
        }, 280);
      };
      const loadMsgLayout = async () => {
        if (!consoleAppid) return;
        const appid = consoleAppid, generation = consoleGeneration;
        msgLayout.loaded = false;
        applyMsgLayout();
        try {
          const data = await api('message/layout');
          msgLayout.persisted = Boolean(data.persisted);
          applyMsgLayout(data.layout || {});
          if (appid === consoleAppid && generation === consoleGeneration) {
            msgLayout.loaded = true;
          }
        } catch (_) {}
      };
      const bindMsgLayoutControls = () => {
        const shell = $('msg-shell');
        const listResizer = $('msg-list-resizer');
        const composerResizer = $('msg-composer-resizer');
        const listToggle = $('msg-list-collapse');
        const composerToggle = $('msg-composer-toggle');
        if (!shell) return;
        listToggle?.addEventListener('click', () => { msgLayout.listCollapsed = !msgLayout.listCollapsed; applyMsgLayout(msgLayout, true); });
        composerToggle?.addEventListener('click', () => { msgLayout.composerCollapsed = !msgLayout.composerCollapsed; applyMsgLayout(msgLayout, true); });
        // 焦点在分隔条时才处理方向键，沿用拖动的范围约束和布局保存逻辑。
        const resizeByKey = (event) => {
          const list = event.currentTarget === listResizer;
          const amount = list ? {ArrowLeft:-12, ArrowRight:12} : {ArrowDown:-12, ArrowUp:12};
          const delta = amount[event.key];
          if (!delta || event.altKey || event.ctrlKey || event.metaKey) return;
          event.preventDefault();
          applyMsgLayout(list
            ? {...msgLayout, listWidth:msgLayout.listWidth + delta}
            : {...msgLayout, composerHeight:msgLayout.composerHeight + delta, composerCollapsed:false}, true);
        };
        listResizer?.addEventListener('keydown', resizeByKey);
        composerResizer?.addEventListener('keydown', resizeByKey);
        const finishPointer = (event, move, end) => {
          event.preventDefault();
          event.stopPropagation();
          const pointerId = event.pointerId;
          const target = event.currentTarget;
          try { target?.setPointerCapture?.(pointerId); } catch (_) {}
          let active = true;
          let pendingEvent = null;
          let frame = 0;
          const flush = () => {
            frame = 0;
            if (!active || !pendingEvent) return;
            const nextEvent = pendingEvent;
            pendingEvent = null;
            move(nextEvent);
          };
          const onMove = (nextEvent) => {
            if (!active || nextEvent.pointerId !== pointerId) return;
            nextEvent.preventDefault();
            pendingEvent = nextEvent;
            if (!frame) frame = window.requestAnimationFrame(flush);
          };
          const onEnd = (endEvent) => {
            if (!active || (endEvent.pointerId != null && endEvent.pointerId !== pointerId)) return;
            active = false;
            window.removeEventListener('pointermove', onMove);
            window.removeEventListener('pointerup', onEnd);
            window.removeEventListener('pointercancel', onEnd);
            if (frame) window.cancelAnimationFrame(frame);
            frame = 0;
            if (pendingEvent) move(pendingEvent);
            pendingEvent = null;
            try { target?.releasePointerCapture?.(pointerId); } catch (_) {}
            document.body.classList.remove('msg-resizing');
            end(endEvent);
          };
          window.addEventListener('pointermove', onMove, {passive:false});
          window.addEventListener('pointerup', onEnd);
          window.addEventListener('pointercancel', onEnd);
          document.body.classList.add('msg-resizing');
        };
        listResizer?.addEventListener('pointerdown', (event) => {
          if (compactMessageViewport.matches) return;
          const left = shell.getBoundingClientRect().left;
          finishPointer(event, (nextEvent) => {
            applyMsgLayout({...msgLayout, listWidth:nextEvent.clientX - left}, false);
          }, () => queueMsgLayoutSave());
        });
        composerResizer?.addEventListener('pointerdown', (event) => {
          // 移动端使用自动高度布局；禁止无效拖动改写桌面端保存值。
          if (compactMessageViewport.matches) return;
          const bottom = shell.getBoundingClientRect().bottom;
          finishPointer(event, (nextEvent) => {
            applyMsgLayout({...msgLayout, composerHeight:bottom - nextEvent.clientY, composerCollapsed:false}, false);
          }, () => queueMsgLayoutSave());
        });
      };
      const mentionIdPattern = /^[A-Za-z0-9_-]{5,128}$/;
      const isBlankMsgNickname = (value) => typeof value === 'string' && value.length > 0 && /^[\s\p{Cc}\p{Cf}\p{Z}]+$/u.test(value);
      const validMsgNickname = (value, id = '') => {
        if (isBlankMsgNickname(value)) return '';
        const name = String(value || '').trim();
        const uid = String(id || '').trim();
        if (!name || name === uid || name === '用户' + uid.slice(-6) || ['成员','新成员','未知','未知用户','机器人','我'].includes(name) || /[\x00-\x1f\x7f-\x9f]/.test(name)) return '';
        return name;
      };
      const msgNicknameState = (source, id) => {
        if (!source || typeof source !== 'object') return null;
        const live = Object.prototype.hasOwnProperty.call(source, '_private_nickname')
          || Object.prototype.hasOwnProperty.call(source, '_private_nickname_blank');
        const raw = live ? source._private_nickname : (source.nickname || source.username);
        const blank = (live ? source._private_nickname_blank : source.nickname_blank) === true || isBlankMsgNickname(raw);
        const nickname = blank ? '' : validMsgNickname(raw, id);
        if (!blank && !nickname) return null;
        const ts = Number(live ? source._private_nickname_ts : (source.nickname_ts ?? source.ts ?? 0));
        const nameSource = (live ? source._private_nickname_source : source.nickname_source) === 'profile' ? 'profile' : 'event';
        return {nickname, nickname_blank:blank, nickname_ts:Number.isFinite(ts) && ts > 0 ? ts : 0, nickname_source:nameSource};
      };
      const preferMsgNicknameState = (current, next) => {
        if (!next) return current;
        if (!current) return next;
        if (next.nickname_source !== current.nickname_source) return next.nickname_source === 'event' ? next : current;
        return next.nickname_ts > current.nickname_ts
          || (next.nickname_ts === current.nickname_ts && (!current.nickname_blank || next.nickname_blank)) ? next : current;
      };
      const pickMsgNicknameState = (id, ...sources) => sources.reduce(
        (current, source) => preferMsgNicknameState(current, msgNicknameState(source, id)), null);
      const msgPrivateContactScope = (id, source = {}) => msgState.chatType === 'user'
        && String(id || '') === String(msgState.chatId || '')
        && (!source.user_id || String(source.user_id) === String(id || ''))
        && (!source.chat_type || source.chat_type === 'user')
        && (!source.appid || String(source.appid).trim() === String(msgState.chatAppid || '').trim())
        && (!source.chat_id || String(source.chat_id) === String(msgState.chatId || ''))
        && (!source._session || String(source._session) === String(msgState.chatId || ''))
        && !source.group_id && !source.group_openid && !source.is_self && source.is_bot !== true
        && !String(source.source || '').startsWith('bot_') && source.source !== 'web_panel';
      const displayMsgNickname = (message, profile = {}, fallback = '未知用户') => {
        const id = message?.user_id || '';
        if (msgState.chatType === 'user' && String(id) === String(msgState.chatId || '')
          && !msgPrivateContactScope(id, profile)) profile = {};
        if (msgPrivateContactScope(id, message || {})) {
          const current = pickMsgNicknameState(id,
            msgPrivateContactScope(id, profile) ? profile : null,
            msgState.realtimeChats.get(msgScopeKey('user', id, msgState.chatAppid)));
          if (message?.nickname_blank === true || isBlankMsgNickname(message?.nickname) || current?.nickname_blank) return '\u00a0';
        }
        const name = validMsgNickname(message?.nickname, id)
          || validMsgNickname(profile.nickname || profile.username, id);
        return name || (message?.nickname_blank || profile.nickname_blank || isBlankMsgNickname(message?.nickname) ? '\u00a0' : fallback);
      };
      const msgLivePrivateNickname = (chat, id) => chat?._private_nickname_blank === true
        ? '\u00a0' : validMsgNickname(chat?._private_nickname, id);
      const msgGroupProfileMatches = (profile) => Boolean(profile && msgState.chatType === 'group'
        && (!profile.appid || String(profile.appid).trim() === msgState.chatAppid)
        && (!profile.group_id || String(profile.group_id) === msgState.chatId)
        && (!profile.group_openid || String(profile.group_openid) === msgState.chatId));
      const msgMemberState = (profile) => {
        if (!msgGroupProfileMatches(profile) || String(profile.appid || '').trim() !== msgState.chatAppid
          || String(profile.group_id || profile.group_openid || '') !== msgState.chatId
          || typeof profile.member_removed !== 'boolean') return null;
        const version = Number(profile.member_state_version);
        const removedAt = Number(profile.member_removed_at);
        return {appid:msgState.chatAppid, group_id:msgState.chatId, member_removed:profile.member_removed,
          member_state_version:Number.isSafeInteger(version) && version > 0 ? version : 0,
          member_removed_at:Number.isFinite(removedAt) && removedAt > 0 ? removedAt : 0};
      };
      const preferMsgMemberState = (previous, incoming) => {
        if (!previous) return incoming;
        if (!incoming) return previous;
        if (incoming.member_state_version > previous.member_state_version) return incoming;
        if (incoming.member_state_version < previous.member_state_version) return previous;
        return !previous.member_state_version && incoming.member_removed === true ? incoming : previous;
      };
      const msgMemberRemoved = (message, profile = {}) => {
        if (msgState.chatType !== 'group' || String(message?.chat_type || 'group') !== 'group'
          || (message?.appid && String(message.appid).trim() !== msgState.chatAppid)
          || String(message?.chat_id || message?._session || msgState.chatId) !== msgState.chatId) return false;
        const key = JSON.stringify([msgState.chatAppid, msgState.chatId, String(message?.user_id || '')]);
        return preferMsgMemberState(msgMemberStateCache.get(key), msgMemberState(profile))?.member_removed === true;
      };
      const mergeMsgProfileMaps = (...sources) => {
        const merged = {};
        sources.forEach((source) => {
          Object.entries(source || {}).forEach(([id, profile]) => {
            if (!profile || typeof profile !== 'object') return;
            const key = String(id || '').trim();
            if (!key) return;
            if (msgState.chatType === 'group' && !msgGroupProfileMatches(profile)) return;
            const isPrivateContact = msgState.chatType === 'user' && key === String(msgState.chatId || '');
            if (isPrivateContact && !msgPrivateContactScope(key, profile)) return;
            const next = {...(merged[key] || {})};
            const memberKey = JSON.stringify([msgState.chatAppid, msgState.chatId, key]);
            const memberState = preferMsgMemberState(
              preferMsgMemberState(msgMemberStateCache.get(memberKey), msgMemberState(next)), msgMemberState(profile));
            const nameState = isPrivateContact ? pickMsgNicknameState(key, next, profile) : null;
            Object.entries(profile).forEach(([field, value]) => {
              if (['member_removed','member_removed_at','member_state_version'].includes(field)) return;
              if (isPrivateContact && ['nickname','username','nickname_blank','nickname_ts','nickname_source'].includes(field)) return;
              if (field === 'nickname' || field === 'username') {
                const name = validMsgNickname(value, key);
                if (name) next[field] = name;
                return;
              }
              if (field === 'role') {
                const role = String(value || '').trim().toLowerCase();
                if (role) next.role = role;
                return;
              }
              if (value !== null && value !== undefined && value !== '') next[field] = value;
            });
            if (isPrivateContact && nameState) Object.assign(next, nameState, {username:nameState.nickname});
            else if (!isPrivateContact && validMsgNickname(next.nickname || next.username, key)) next.nickname_blank = false;
            if (memberState) {
              Object.assign(next, memberState);
              msgMemberStateCache.delete(memberKey); msgMemberStateCache.set(memberKey, memberState);
              while (msgMemberStateCache.size > 4096) msgMemberStateCache.delete(msgMemberStateCache.keys().next().value);
            }
            merged[key] = next;
          });
        });
        return merged;
      };
      const msgIsBot = (message, profile = {}) => {
        if (typeof message?.is_bot === 'boolean') return message.is_bot;
        if (typeof profile?.is_bot === 'boolean') return profile.is_bot;
        const source = String(message?.source || '');
        return source.startsWith('bot_') || source === 'web_panel';
      };
      const normalizeMsgMemberRole = (value) => {
        const role = String(value || '').trim().toLowerCase();
        return ({owner:'owner', '群主':'owner', admin:'admin', '管理员':'admin', '群管理员':'admin', member:'member', '普通成员':'member', '群成员':'member'})[role] || '';
      };
      const currentBotMemberRole = (message, isSelf) => {
        const appid = String(msgState.chatAppid || '').trim();
        if (!isSelf || msgState.chatType !== 'group' || !appid || String(message?.appid || '').trim() !== appid) return '';
        return normalizeMsgMemberRole(msgState.botRole) || (msgState.botIsAdmin ? 'admin' : '');
      };
      const msgMemberRole = (message, profile = {}) => {
        const appid = String(message?.appid || msgState.chatAppid || '').trim();
        if (msgState.chatAppid && appid !== String(msgState.chatAppid)) return '';
        const profileMatches = (!profile.appid || String(profile.appid).trim() === appid)
          && (!profile.group_id || String(profile.group_id).trim() === String(msgState.chatId))
          && (!profile.group_openid || String(profile.group_openid).trim() === String(msgState.chatId));
        for (const value of [message?.member_role, profileMatches ? profile.role : '', profileMatches ? profile.member_role : '']) {
          const role = normalizeMsgMemberRole(value);
          if (role) return role;
        }
        return '';
      };
      const msgMemberTagState = (message, profile, isSelf, botAuthor, memberRole) => {
        const removed = !isSelf && !botAuthor && msgMemberRemoved(message, profile);
        const group = msgState.chatType === 'group' && String(message.chat_type || 'group') === 'group';
        const role = !removed && group ? ({owner:'群主', admin:'管理员', member:'群成员'}[memberRole] || '') : '';
        const tags = [];
        if (removed) tags.push('<span class="msg-tag member-removed">已退群</span>');
        else if (role) tags.push(`<span class="msg-tag role ${memberRole}">${role}</span>`);
        else if (!isSelf && !botAuthor && group
          && (!message.appid || String(message.appid).trim() === msgState.chatAppid)
          && String(message.chat_id || message._session || msgState.chatId) === msgState.chatId
          && ['', 'qq_official'].includes(String(message.source || '').trim()) && Boolean(String(message.user_id || '').trim())) {
          tags.push('<span class="msg-tag group-member">身份待确认</span>');
        }
        return {removed, tags};
      };
      const applyMsgMemberProfiles = (data, refresh = true) => {
        if (data?.chat_type !== 'group' || !msgMatchesCurrent('group', data.chat_id, String(data.appid || ''))) return false;
        const previous = JSON.stringify(msgState.profiles || {});
        msgState.profiles = mergeMsgProfileMaps(msgState.profiles, data.member_profiles);
        const changed = previous !== JSON.stringify(msgState.profiles);
        if (msgState.historyData) msgState.historyData = {...msgState.historyData, member_profiles:msgState.profiles};
        if (changed && refresh) rerenderMsgRoleTags();
        return changed;
      };
      const mergeMsgProfiles = (profiles, messages = []) => {
        const merged = mergeMsgProfileMaps(profiles);
        (messages || []).forEach((message) => {
          const source = String(message?.source || '');
          if (message?.is_self || source.startsWith('bot_') || source === 'web_panel') return;
          const id = String(message?.user_id || '').trim();
          const isPrivateContact = msgState.chatType === 'user' && id === String(msgState.chatId || '');
          if (isPrivateContact && !msgPrivateContactScope(id, message)) return;
          const nickname = validMsgNickname(message?.nickname, id);
          const avatar = String(message?.avatar || message?.avatar_url || '').trim();
          const role = String(message?.member_role || message?.role || '').trim().toLowerCase();
          const blank = !message?.is_self && !String(message?.source || '').startsWith('bot_') && Boolean(message?.nickname_blank || isBlankMsgNickname(message?.nickname));
          const botKnown = typeof message?.is_bot === 'boolean';
          if (!id || (!nickname && !avatar && !role && !blank && !botKnown) || !mentionIdPattern.test(id)) return;
          merged[id] = mergeMsgProfileMaps({[id]:merged[id]}, {[id]: {
            ...(nickname && nickname !== '未知用户' && nickname !== '未知' ? {nickname} : {}),
            ...(avatar ? {avatar} : {}),
            ...(role ? {role} : {}),
            ...(botKnown ? {is_bot:message.is_bot} : {}),
            ...(blank ? {nickname_blank:true} : {}),
            ...(isPrivateContact ? {appid:message.appid || msgState.chatAppid, chat_type:'user', nickname_ts:Number(message.nickname_ts ?? message.ts ?? 0), nickname_source:message.nickname_source || 'event'} : {}),
          }})[id];
        });
        return merged;
      };
      const msgHistoryReferences = (messages, references) => {
        const keys = new Set();
        messages.forEach((message) => {
          if (message.reference_id) keys.add(String(message.reference_id));
          if (Array.isArray(message.reference_ids)) {
            message.reference_ids.slice(0, 8).forEach((id) => keys.add(String(id)));
          }
        });
        return Object.fromEntries([...keys].filter((id) => Object.hasOwn(references || {}, id))
          .map((id) => [id, references[id]]));
      };
      const cacheMsgHistory = (key, data) => {
        if (!key || !data || data.recalled_only === true) return;
        msgState.historyCache.delete(key);
        const messages = Array.isArray(data.messages) ? data.messages : [];
        const preview = messages.length > msgHistoryInitialPageSize
          ? sortMsgMessagesForPaging(messages).slice(-msgHistoryInitialPageSize) : messages.slice();
        msgState.historyCache.set(key, {
          ...data,
          messages:preview,
          references:msgHistoryReferences(preview, data.references),
          has_more:Boolean(data.has_more) || messages.length > msgHistoryInitialPageSize,
        });
        while (msgState.historyCache.size > 6) {
          const oldest = msgState.historyCache.keys().next().value;
          if (oldest === undefined) break;
          msgState.historyCache.delete(oldest);
        }
      };
      // 侧栏与抽屉只补充本群提及的展示名，不将整页成员混入消息作者或管理权限资料。
      const msgRosterMentions = new Map();
      let msgLatestMentionProfiles = null;
      const msgKnownMention = (id) => {
        const member = msgRosterMentions.get(id) || msgLatestMentionProfiles?.[id];
        return msgGroupProfileMatches(member) ? member : null;
      };
      const applyMsgRosterMentions = (target, members) => {
        if (target?.chat_type !== 'group' || !msgMatchesCurrent('group', target.chat_id, target.appid)) return;
        let changed = false;
        for (const member of members) {
          const id = String(member?.member_openid || '').trim();
          if (!mentionIdPattern.test(id) || !msgGroupProfileMatches(member)
            || (member.chat_id && member.chat_id !== target.chat_id) || (member.chat_type && member.chat_type !== 'group')) continue;
          const name = msgNicknameState(member, id);
          if (!name || msgRosterMentions.get(id)?.nickname === name.nickname) continue;
          msgRosterMentions.set(id, {nickname:name.nickname, nickname_blank:name.nickname_blank, appid:target.appid, group_id:target.chat_id});
          changed = true;
        }
        if (!changed) return;
        syncMsgMentionPreview();
        msgState.messageRenderSignature = null;
        rerenderMsgRoleTags();
      };
      const resolveMentionName = (openid, profiles = msgState.profiles) => {
        const id = String(openid || '').trim();
        const profile = profiles?.[id] || {};
        if (msgPrivateContactScope(id, profile) && msgNicknameState(profile, id)?.nickname_blank) return '\u00a0';
        const nickname = validMsgNickname(profile.nickname || profile.username, id);
        if (nickname) return nickname;
        if (profile.nickname_blank || isBlankMsgNickname(profile.nickname || profile.username)) return '\u00a0';
        if (profiles === msgState.profiles && msgState.chatType === 'group') {
          const member = msgKnownMention(id);
          if (member) return member.nickname_blank ? '\u00a0' : member.nickname;
        }
        return '用户';
      };
      const replaceMsgMentions = (value, profiles = msgState.profiles) => String(value || '').replace(/@+(?=<@(?:!?[A-Za-z0-9_-]{5,128}|all)>)/gi, '').replace(/<@all>/gi, '@全体成员').replace(/<@!?([A-Za-z0-9_-]{5,128})>/g, (_, openid) => `@${resolveMentionName(openid, profiles)}`);
      const decodeMsgToken = (value) => {
        const raw = String(value ?? '');
        if (!raw) return '';
        try { return decodeURIComponent(raw.replace(/\+/g, ' ')); } catch (_) { return raw; }
      };
      const msgTagAttribute = (attributes, key) => {
        const match = String(attributes || '').match(new RegExp(`(?:^|\\s)${key}\\s*=\\s*["']([^"']*)["']`, 'i'));
        return match ? match[1] : '';
      };
      const renderMsgMarkup = (value, profiles = msgState.profiles) => {
        const commandTokens = [];
        const commandToken = (kind, command, label) => {
          const index = commandTokens.push({kind, command, label}) - 1;
          return `\u0000MANTOU_CMD_${index}\u0000`;
        };
        const mentionToken = (label) => commandToken('mention', '', String(label || '用户'));
        let source = String(value || '').replace(/@+(?=<@(?:!?[A-Za-z0-9_-]{5,128}|all)>)/gi, '');
        source = source.replace(/<@all>/gi, () => mentionToken('全体成员'));
        source = source.replace(/<@!?([A-Za-z0-9_-]{5,128})>/g, (_, id) => mentionToken(resolveMentionName(id, profiles)));
        source = source.replace(/@全体成员/g, () => mentionToken('全体成员'));
        source = source.replace(/!\[[^\]\n]*\]\((\/tutorial-images\/(?:share-link\.jpg|search-command\.png|select-result\.png|open-book\.jpg))\)/g, (_, target) => commandToken('image', botApiUrl(target), '图片'));
        source = source.replace(/!\[[^\]\n]*\]\((https?:\/\/[^\s)]+)\)/gi, (_, target) => commandToken('image', target, '图片'));
        source = source.replace(/<qqbot-cmd-(input|enter)\b([^>]*)\/?\s*>/gi, (_, kind, attributes) => {
          const command = decodeMsgToken(msgTagAttribute(attributes, 'text'));
          if (!command) return '';
          const label = decodeMsgToken(msgTagAttribute(attributes, 'show')) || command;
          return commandToken(kind, command, label);
        });
        const renderInlineCommand = (target, label = '') => {
          try {
            const url = new URL(target);
            if (url.protocol.toLowerCase() !== 'mqqapi:' || url.hostname.toLowerCase() !== 'aio' || url.pathname.toLowerCase() !== '/inlinecmd') return label;
            const command = decodeMsgToken(url.searchParams.get('command') || '');
            return command ? commandToken('inlinecmd', command, label || command) : label;
          } catch (_) { return label; }
        };
        source = source.replace(/\[([^\]\n]+)\]\((mqqapi:\/\/aio\/inlinecmd\?[^)\s]+)\)/gi, (_, label, target) => renderInlineCommand(target, label));
        source = source.replace(/(\[[^\]\n]+\]\s*[^\]\n]+)\]\((mqqapi:\/\/aio\/inlinecmd\?[^)\s]+)\)/gi, (_, label, target) => renderInlineCommand(target, label));
        source = source.replace(/mqqapi:\/\/aio\/inlinecmd\?([^\s<>)]*)/gi, (whole, query) => renderInlineCommand(`mqqapi://aio/inlinecmd?${query}`));
        source = source.replace(/<qqbot-at-user\b([^>]*)\/?\s*>/gi, (_, attributes) => {
          const id = decodeMsgToken(msgTagAttribute(attributes, 'id'));
          return id ? mentionToken(resolveMentionName(id, profiles)) : '';
        });
        source = source.replace(/<qqbot-at-everyone\s*\/?\s*>/gi, () => mentionToken('全体成员'));
        let html = esc(source);
        html = html.replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/gi, '<a class="msg-inline-link" href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
        html = html.replace(/`([^`\n]+)`/g, '<code class="msg-inline-code">$1</code>');
        html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
        html = html.replace(/__([^_\n]+)__/g, '<strong>$1</strong>');
        html = html.replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,!，。！？]|$)/g, '$1<em>$2</em>');
        html = html.replace(/\n/g, '<br>');
        return html.replace(/\u0000MANTOU_CMD_(\d+)\u0000/g, (_, index) => {
          const item = commandTokens[Number(index)];
          if (!item) return '';
          if (item.kind === 'mention') return `<span class="msg-mention-chip"><span class="msg-mention-marker" aria-hidden="true">@</span><span>${esc(item.label)}</span></span>`;
          if (item.kind === 'image') return renderMessageMedia({type:'图片', src:item.command});
          return `<button type="button" class="msg-command-chip" data-msg-command="${esc(item.command)}" data-msg-command-kind="${esc(item.kind)}" aria-label="${esc(item.label)}">${esc(item.label)}</button>`;
        });
      };
      const renderMsgMessageContent = (message, content, profiles = msgState.profiles) => {
        const fallback = () => renderMsgMarkup(content, profiles);
        // 官方系统表情编号；Unicode emoji 保持原字符，不按文字名称猜表情。
        const systemImages = {"4":"104","5":"105","8":"108","9":"109","10":"110","12":"112","14":"100","16":"116","20":"120","21":"121","23":"123","24":"124","25":"125","26":"126","27":"127","28":"128","29":"129","30":"130","32":"132","33":"133","34":"134","38":"138","39":"139","41":"193","42":"190","43":"192","49":"178","53":"168","60":"160","63":"163","66":"166","74":"176","75":"175","76":"179","78":"181","79":"182","85":"191","89":"156","96":"117","97":"140","98":"141","99":"142","100":"143","101":"144","102":"145","103":"146","104":"147","106":"149","109":"152","111":"154","116":"165","118":"183","120":"185","122":"187","123":"188","124":"189","125":"195","129":"199","144":"121009","147":"121012","171":"241","173":"243","174":"244","175":"245","176":"246","179":"249","180":"250","181":"251","182":"252","183":"253","201":"271","203":"273","212":"282","214":"284","219":"289","222":"292","227":"294","232":"302","240":"310","243":"313","262":"10262","264":"10264","265":"10265","266":"10266","267":"10267","268":"10268","269":"10269","270":"10270","271":"10271","272":"10272","273":"10273","277":"10277","278":"20237","281":"10281","282":"10282","284":"10284","285":"10285","287":"10287","289":"10289","290":"20240","293":"10293","294":"10294","297":"10297","298":"10298","299":"10299","305":"10305","306":"10306","307":"10307","314":"10314","318":"10318","319":"10319","320":"10320","322":"10322","324":"10324","326":"10326"};
        let source = String(content || '');
        try {
          let raw = message?.raw_message;
          if (typeof raw === 'string' && raw.length <= 16384) raw = JSON.parse(raw);
          for (let depth = 0; raw && typeof raw === 'object' && depth < 4; depth += 1) {
            if (typeof raw.content === 'string') { source = raw.content; break; }
            raw = raw.raw_data || raw.d || raw.data || raw.payload;
          }
        } catch (_) { /* 截断或旧 repr 原文仍使用已有可读正文。 */ }
        const pattern = /<faceType=\d+,faceId="([^"\n]*)"(?:,ext="([^"\n]*)")?>|<emoji:([0-9]{1,6})>/g;
        const parts = [];
        let offset = 0;
        for (const match of source.matchAll(pattern)) {
          if (match.index > offset) parts.push({text:source.slice(offset, match.index)});
          const id = match[3] || match[1];
          let label = match[3] ? `[表情${id}]` : (id ? `[表情${id}]` : '[表情]');
          if (match[2] && match[2].length <= 4096) {
            try {
              const bytes = Uint8Array.from(atob(match[2]), character => character.charCodeAt(0));
              const extra = JSON.parse(new TextDecoder('utf-8', {fatal:true}).decode(bytes));
              if (typeof extra.text === 'string' && extra.text.trim()) label = extra.text;
            } catch (_) { /* 未知扩展不作为 URL 或 HTML。 */ }
          }
          parts.push({text:label, code:/^[0-9]{1,6}$/.test(id) && Object.hasOwn(systemImages, id) ? systemImages[id] : ''});
          offset = match.index + match[0].length;
        }
        if (!offset) return fallback();
        if (offset < source.length) parts.push({text:source.slice(offset)});
        const decoded = parts.map(part => part.text).join('');
        const normalized = value => replaceMsgMentions(value, profiles).trim();
        // 只恢复同条消息中能与当前正文完整对齐的标签，不借引用或其它消息猜测。
        if (normalized(decoded) !== normalized(content) && source.trim() !== String(content || '').trim()) return fallback();
        return parts.map(part => part.code
          ? `<img class="msg-qq-emoji" src="https://qzonestyle.gtimg.cn/qzone/em/e${part.code}.gif" alt="${esc(part.text)}" title="${esc(part.text)}" width="28" height="28" style="display:inline-block;vertical-align:middle;object-fit:contain" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.replaceWith(document.createTextNode(this.alt))">`
          : renderMsgMarkup(part.text, profiles)).join('');
      };
      const msgExternalLinkSelector = 'a.msg-inline-keyboard-link, a.msg-inline-link';
      const msgButtonUrl = (value) => {
        const raw = String(value || '').trim();
        if (!/^https?:\/\/[^/?#]/i.test(raw) || /[\\\x00-\x20\x7f]/.test(raw)) return '';
        try {
          const url = new URL(raw);
          if (!url.username && !url.password && url.hostname) return url.href;
        } catch (_) {}
        return '';
      };
      // 只折叠机器人完成通知中能与 QQ 链接按钮逐一核对的备用链接。原消息与复制内容不变。
      const renderMsgDownload = (content, keyboard, profiles) => {
        if (!content.includes('已经下载完成') || !Array.isArray(keyboard) || !keyboard.length || keyboard.length > 5) return '';
        const lines = content.replace(/\r\n?/g, '\n').split('\n').map((line) => line.trim()).filter(Boolean);
        const mention = /^@*(?:<@!?[A-Za-z0-9_-]{5,128}>|<qqbot-at-user\b[^>]+>)$/i.test(lines[0]) ? lines.shift() : '';
        if (lines[0] !== '宝宝你的' || !lines[1]?.startsWith('书名：') || !lines[2]?.startsWith('作者：')
          || lines[3] !== '已经下载完成' || keyboard.some((row) => !Array.isArray(row) || !row.length || row.length > 5)) return '';
        const buttons = keyboard.flat();
        if (lines.length !== 4 + buttons.length) return '';
        for (const [index, button] of buttons.entries()) {
          const link = /^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/i.exec(lines[4 + index]);
          const label = String(button?.label || '').trim();
          const href = button?.kind === 'link' && msgButtonUrl(button.url);
          if (!href || !label || label.length > 120 || !link || msgButtonUrl(link[2]) !== href
            || (link[1] !== label && link[1] !== '打开' + label)) return '';
        }
        return `<div class="msg-download">
          <div class="msg-download-for">${mention ? renderMsgMarkup(mention, profiles) : ''}<span>宝宝你的</span></div>
          <div class="msg-download-info"><span>书名</span><strong>${esc(lines[1].slice(3))}</strong>
            <span>作者</span><span>${esc(lines[2].slice(3))}</span></div>
          <div class="msg-download-done"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true"><circle cx="12" cy="12" r="10" fill="currentColor" opacity=".14"/><path d="m7.5 12 3 3 6-6" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.2"/></svg>已经下载完成</div>
        </div>`;
      };
      const renderMsgKeyboardButtons = (value) => {
        if (!Array.isArray(value)) return '';
        const rows = value.slice(0, 5).map((row) => (Array.isArray(row) ? row : []).slice(0, 5).map((item) => {
          const label = String(item?.label || '').trim();
          if (!label || label.length > 120) return '';
          if (item?.kind === 'link') {
            const url = msgButtonUrl(item.url);
            if (!url) return '';
            return `<a class="msg-inline-keyboard-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.07 0l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.07 0l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/><path d="M8 12h8"/></svg><span>${esc(label)}</span></a>`;
          }
          if (item?.kind === 'preview') return `<span class="msg-inline-keyboard-button" aria-disabled="true">${esc(label)}</span>`;
          return '';
        })).map((items) => items.filter(Boolean)).filter((items) => items.length);
        if (!rows.length) return '';
        return `<div class="msg-inline-keyboard" role="group" aria-label="QQ消息按钮">${rows.map((items) => `<div class="msg-inline-keyboard-row" style="--msg-keyboard-cols:${items.length}">${items.join('')}</div>`).join('')}</div>`;
      };
      const plainMsgPreview = (value, profiles = msgState.profiles) => {
        let text = replaceMsgMentions(value, profiles);
        text = text.replace(/!\[[^\]\n]*\]\((https?:\/\/[^\s)]+)\)/gi, '[图片]');
        text = text.replace(/\[([^\]\n]+)\]\(mqqapi:\/\/aio\/inlinecmd\?[^)\s]+\)/gi, '$1');
        text = text.replace(/(\[[^\]\n]+\]\s*[^\]\n]+)\]\(mqqapi:\/\/aio\/inlinecmd\?[^)\s]+\)/gi, '$1');
        text = text.replace(/mqqapi:\/\/aio\/inlinecmd\?[^\s<>)]*/gi, '');
        text = text.replace(/<qqbot-cmd-(?:input|enter)\b([^>]*)\/?\s*>/gi, (_, attributes) => decodeMsgToken(msgTagAttribute(attributes, 'show')) || decodeMsgToken(msgTagAttribute(attributes, 'text')));
        text = text.replace(/<qqbot-at-user\b([^>]*)\/?\s*>/gi, (_, attributes) => {
          const id = decodeMsgToken(msgTagAttribute(attributes, 'id'));
          return id ? `@${resolveMentionName(id, profiles)}` : '';
        }).replace(/<qqbot-at-everyone\s*\/?\s*>/gi, '@全体成员');
        return text.replace(/[*_`]/g, '').replace(/\s+/g, ' ').trim();
      };
      // 列表保留原始提及标签，只提取摘要里实际出现的 OpenID，不能借用另一个群的资料。
      const msgPreviewMentionProfiles = (chat, ...sources) => {
        const profiles = Object.create(null);
        const {chat_type:type, chat_id:chatId, appid} = chat;
        const active = msgMatchesCurrent(type, chatId, appid);
        if (type !== 'group') return active ? msgState.profiles : profiles;
        const text = String(chat.last_content || '').slice(0, 512);
        if (!appid || !chatId || !/<@!?[A-Za-z0-9_-]{5,128}>|<qqbot-at-user\b/i.test(text)) return profiles;
        if (active) sources.unshift(msgState.profiles, msgRosterMentions);
        sources.push(chat.mention_profiles, msgState.historyCache.get(msgChatKey(chat))?.member_profiles);
        for (const match of text.matchAll(/<@!?([A-Za-z0-9_-]{5,128})>|<qqbot-at-user\b([^>]*)>/gi)) {
          const id = match[1] || decodeMsgToken(msgTagAttribute(match[2], 'id'));
          if (!mentionIdPattern.test(id) || profiles[id]) continue;
          for (const source of sources) {
            const profile = source === msgRosterMentions ? source.get(id) : source?.[id];
            if (!profile || (profile.appid && String(profile.appid).trim() !== appid)
              || (profile.chat_type && profile.chat_type !== 'group')
              || [profile.group_id, profile.group_openid, profile.chat_id].some(group => group && group !== chatId)
              || (profile.member_openid && profile.member_openid !== id)) continue;
            const name = msgNicknameState(profile, id);
            if (!name) continue;
            profiles[id] = {appid, group_id:chatId, nickname:name.nickname, nickname_blank:name.nickname_blank};
            break;
          }
        }
        return profiles;
      };
      const syncMsgMentionPreview = () => {
        if (msgState.chatType !== 'group' || !msgState.chatId) return;
        const key = msgScopeKey('group', msgState.chatId, msgState.chatAppid);
        const chat = msgState.realtimeChats.get(key) || msgChatIndex.get(key);
        if (!chat || !String(chat.last_content || '').includes('<')) return;
        const profiles = msgPreviewMentionProfiles(chat);
        const serialized = JSON.stringify(profiles);
        const changed = serialized !== JSON.stringify(msgLatestMentionProfiles || {});
        if (changed) {
          msgLatestMentionProfiles = profiles;
          msgState.messageRenderSignature = null;
        }
        if (serialized !== JSON.stringify(chat.mention_profiles || {})) {
          chat.mention_profiles = profiles;
          scheduleMsgChatRender(key);
        }
        return changed;
      };
      const chatListPreview = (chat) => {
        const text = plainMsgPreview(String(chat.last_content || '').slice(0, 512), msgPreviewMentionProfiles(chat));
        return text.length > 120 ? `${text.slice(0, 120)}…` : text;
      };
      const msgRemovedMemberNames = (message) => message?.source === 'group_members_removed' && Array.isArray(message.system_members)
        ? message.system_members.slice(0, 20).filter((name) => typeof name === 'string').map((name) => name.trim()).filter(Boolean)
        : [];
      const msgIsWhitespaceOnly = (value) => typeof value === 'string' && value.length > 0 && !value.trim();
      const msgAnnouncementText = (message) => {
        if (String(message?.content || '').trim() !== '暂不能查看该消息内容') return '';
        let raw = message?.raw_message;
        if (typeof raw === 'string') {
          if (raw.length > 16384) return '';
          try { raw = JSON.parse(raw); } catch (_) { return ''; }
        }
        for (let depth = 0; raw && typeof raw === 'object' && !Array.isArray(raw) && depth < 4; depth += 1) {
          if ((raw.message_type === 3 || raw.message_type === '3') && raw.ark_data?.ark_type === 'unknown'
            && typeof raw.ark_data.prompt === 'string') {
            const match = /^\[群公告\]([^\r\n]{1,500})$/.exec(raw.ark_data.prompt);
            const text = match?.[1]?.trim() || '';
            return text && !/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/.test(text)
              ? `群公告：${text}` : '';
          }
          raw = raw.raw_data || raw.d || raw.data || raw.payload || raw.message;
        }
        return '';
      };
      const msgMessagePreview = (message) => {
        const announcement = msgAnnouncementText(message);
        if (announcement) return announcement;
        const text = String(message.content || '');
        if (text.trim()) return text;
        const media = message.media && typeof message.media === 'object' ? message.media : {};
        const first = Array.isArray(media.items) && media.items[0] && typeof media.items[0] === 'object' ? media.items[0] : {};
        const labels = {图片:'[图片]',image:'[图片]',img:'[图片]',视频:'[视频]',video:'[视频]',语音:'[语音]',音频:'[语音]',audio:'[语音]',voice:'[语音]',record:'[语音]',文件:'[文件]',file:'[文件]'};
        const label = (type) => Object.prototype.hasOwnProperty.call(labels, type) ? labels[type] : '';
        return label(String(first.type || '').trim().toLowerCase()) || label(String(media.type || '').trim().toLowerCase())
          || (msgIsWhitespaceOnly(text) ? '（空白消息）' : '');
      };
      const msgQuoteSummary = (message = {}, profiles = msgState.profiles) => {
        const id = String(message.user_id || message.userId || '').trim();
        const profile = profiles?.[id] || {};
        const own = Boolean(message.is_self) || /^(?:bot_|web_panel)/.test(String(message.source || ''));
        const previewOnly = Boolean(message.preview_only);
        const privateBlank = msgPrivateContactScope(id, message) && (message.nickname_blank === true
          || isBlankMsgNickname(message.nickname) || pickMsgNicknameState(id,
            msgPrivateContactScope(id, profile) ? profile : null,
            msgState.realtimeChats.get(msgScopeKey('user', id, msgState.chatAppid)))?.nickname_blank);
        const nickname = privateBlank ? '\u00a0' : previewOnly
          ? (validMsgNickname(message.nickname, id) || (id ? validMsgNickname(profile.nickname || profile.username, id) : ''))
          : (own
            ? (validMsgNickname(botProfileForAppid(message.appid || msgState.chatAppid).username, id) || validMsgNickname(message.nickname, id) || '机器人')
            : displayMsgNickname(message, profile));
        return {
          preview_only:previewOnly,
          // `id` is a local database row key, not a QQ message locator.
          message_id:previewOnly ? '' : String(message.message_id || '').trim(),
          refidx:previewOnly ? '' : String(message.refidx || '').trim(),
          user_id:id,
          nickname,
          nickname_blank:Boolean(message.nickname_blank || profile.nickname_blank || isBlankMsgNickname(message.nickname)) && !validMsgNickname(nickname, id),
          content:String(msgMessagePreview(message) || '（空消息）').slice(0, 1000),
          timestamp:String(message.timestamp || ''),
        };
      };
      const buildMsgReferenceIndex = (messages = [], references = {}, profiles = msgState.profiles) => {
        const index = new Map();
        const conflicts = new Set();
        const add = (id, summary) => {
          const key = String(id || '').trim();
          if (!key || conflicts.has(key)) return;
          const previous = index.get(key);
          if (previous?.message_id && summary.message_id && previous.message_id !== summary.message_id) {
            index.delete(key); conflicts.add(key); return;
          }
          index.set(key, summary);
        };
        const currentMessages = (messages || []).filter((message) => {
          if (message.source === 'group_members_removed') return false;
          if (message._session && msgState.chatId && String(message._session) !== msgState.chatId) return false;
          if (message.chat_type && msgState.chatType && String(message.chat_type) !== msgState.chatType) return false;
          return !message.appid || !msgState.chatAppid || String(message.appid) === msgState.chatAppid;
        });
        Object.entries(references || {}).forEach(([id, reference]) => {
          if (reference && typeof reference === 'object' && !reference.preview_only) add(id, msgQuoteSummary(reference, profiles));
        });
        currentMessages.forEach((message) => {
          const summary = msgQuoteSummary(message, profiles);
          [message.message_id, message.refidx].forEach((id) => add(id, summary));
        });
        // 多个明确候选必须指向同一原消息；后端冲突不可由当前页索引覆盖。
        const groups = new Map();
        currentMessages.forEach((message) => {
          const id = String(message.reference_id || '').trim();
          if (!id) return;
          if (!groups.has(id)) groups.set(id, {ids:new Set(), blocked:false});
          const group = groups.get(id);
          group.blocked ||= Boolean(message.reference_conflict);
          [id, ...(Array.isArray(message.reference_ids) ? message.reference_ids.slice(0, 8) : [])]
            .forEach((value) => { if (typeof value === 'string' && value.trim()) group.ids.add(value.trim()); });
        });
        const blocked = new Set();
        const resolved = [];
        groups.forEach((group, id) => {
          const targets = new Map();
          group.ids.forEach((value) => {
            const summary = index.get(value);
            if (conflicts.has(value)) group.blocked = true;
            if (summary?.message_id) targets.set(summary.message_id, summary);
          });
          if (group.blocked || targets.size > 1) blocked.add(id);
          else if (targets.size === 1) resolved.push([id, targets.values().next().value]);
        });
        resolved.forEach(([id, summary]) => index.set(id, summary));
        blocked.forEach((id) => index.delete(id));
        index.blocked = blocked;
        // 内嵌引用只属于当前回复；TMP 索引可能复用，不作为全局消息别名。
        return index;
      };
      const renderMsgQuote = (reference, profiles = msgState.profiles, referenceId = '', referencePreview = null, blocked = false) => {
        const selected = (!blocked && reference) || (referencePreview && typeof referencePreview === 'object' && !Array.isArray(referencePreview) ? referencePreview : null);
        const summary = selected ? msgQuoteSummary(selected, profiles) : null;
        const explicitId = String(referenceId || '').trim();
        // 预览不能制造目标身份；官方完整引用索引仍可主动请求精确定位。
        const id = blocked ? '' : summary?.preview_only
          ? (/^(?:REFIDX_|ROBOT\d)/.test(explicitId) ? explicitId : '')
          : String(summary?.message_id || summary?.refidx || explicitId).trim();
        const content = summary ? plainMsgPreview(summary.content, profiles) || '（空消息）' : '原消息暂不可用';
        const preview = `${summary?.nickname ? `<span class="msg-quote-name">${esc(summary.nickname)}</span>` : ''}<span class="msg-quote-content">${esc(content)}</span>`;
        return id
          ? `<button type="button" class="msg-bubble-quote msg-quote-jump" data-msg-jump="${esc(id)}" title="跳转到原消息" aria-label="跳转到原消息"><span class="msg-quote-jump-icon" aria-hidden="true">↗</span>${preview}</button>`
          : `<div class="msg-bubble-quote">${preview}</div>`;
      };
      const msgQuoteJump = {generation:0, abort:null, pending:false, pageAbort:null, pagePending:false, anchorAbort:null, row:null, highlightTimer:null};
      const msgQuoteJumpScope = () => JSON.stringify([msgState.chatType, msgState.chatId, String(msgState.chatAppid || '').trim(), msgState.recalledOnly]);
      const syncMsgRecallFilter = () => {
        const button = $('msg-recall-filter');
        button.hidden = !msgState.chatId;
        button.setAttribute('aria-pressed', String(msgState.recalledOnly));
      };
      const cancelMsgHistoryEdge = () => {
        clearTimeout(msgHistoryEdgeIntent?.retryTimer);
        msgHistoryEdgeIntent = null;
      };
      const canRetryMsgHistory = (error, timedOut) => timedOut
        || error instanceof TypeError || [408, 500, 502, 503, 504].includes(error.status);
      const msgScrollDateState = {inputUntil:0, fadeTimer:0, scrollbarPointerId:null};
      const hideMsgScrollDate = () => {
        clearTimeout(msgScrollDateState.fadeTimer);
        msgScrollDateState.inputUntil = 0;
        $('msg-scroll-date')?.classList.remove('is-visible', 'is-fading');
      };
      const resetMsgScrollDate = () => {
        msgScrollDateState.scrollbarPointerId = null;
        hideMsgScrollDate();
      };
      const cancelMsgQuoteJump = (clearWindow = false) => {
        cancelMsgHistoryEdge();
        resetMsgScrollDate();
        msgQuoteJump.generation += 1;
        msgQuoteJump.abort?.abort();
        msgQuoteJump.pageAbort?.abort();
        msgQuoteJump.anchorAbort?.abort();
        msgQuoteJump.anchorAbort = null;
        msgQuoteJump.abort = msgQuoteJump.pageAbort = null;
        msgQuoteJump.pending = msgQuoteJump.pagePending = false;
        if (msgQuoteJump.highlightTimer) clearTimeout(msgQuoteJump.highlightTimer);
        msgQuoteJump.highlightTimer = null;
        msgQuoteJump.row?.classList.remove('msg-jump-target');
        msgQuoteJump.row = null;
        $('msg-body')?.removeAttribute('aria-busy');
        if (clearWindow) msgState.historyWindow = null;
      };
      const findMsgReferenceRow = (referenceId, canonicalId = '') => {
        const body = $('msg-body');
        if (!body) return null;
        const id = String(referenceId || '').trim();
        const canonical = String(canonicalId || '').trim();
        const rows = [...body.querySelectorAll('.msg-row[data-msg-mid]')];
        // Opaque QQ/REFIDX identifiers contain selector punctuation; compare complete values.
        const matches = rows.filter((row) => canonical
          ? row.dataset.msgMid === canonical
          : row.dataset.msgMid === id || row.dataset.msgRefidx === id);
        return matches.length === 1 ? matches[0] : null;
      };
      const findLocatedMsgReference = (messages, data) => {
        const messageId = String(data?.located_message_id || '').trim();
        const refidx = String(data?.located_refidx || '').trim();
        const matches = messageId
          ? messages.filter((message) => String(message.message_id || '').trim() === messageId)
          : refidx
            ? messages.filter((message) => String(message.refidx || '').trim() === refidx)
            : [];
        return matches.length === 1 ? {message:matches[0], messageId, refidx} : null;
      };
      const highlightMsgReference = (row, behavior = 'smooth') => {
        const body = $('msg-body');
        if (!body || !row || !body.contains(row)) return false;
        cancelMsgBottomPosition(body, true);
        msgState.bottomFollowPaused = true;
        msgQuoteJump.anchorAbort?.abort();
        const anchor = new AbortController();
        msgQuoteJump.anchorAbort = anchor;
        msgQuoteJump.row?.classList.remove('msg-jump-target');
        if (msgQuoteJump.highlightTimer) clearTimeout(msgQuoteJump.highlightTimer);
        msgQuoteJump.row = row;
        row.classList.remove('msg-jump-target');
        void row.offsetWidth;
        row.classList.add('msg-jump-target');
        const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        const position = (mode = 'auto') => {
          if (anchor.signal.aborted || !body.contains(row)) return;
          const top = body.scrollTop + row.getBoundingClientRect().top - body.getBoundingClientRect().top
            - (body.clientHeight - Math.min(row.offsetHeight, body.clientHeight)) / 2;
          if (typeof body.scrollTo === 'function') body.scrollTo({top:Math.max(0, top), behavior:reduced ? 'auto' : mode});
          else body.scrollTop = Math.max(0, top);
        };
        position(behavior);
        body.addEventListener('load', () => {
          position();
          requestAnimationFrame(() => {
            position();
            requestAnimationFrame(() => position());
          });
        }, {capture:true, signal:anchor.signal});
        // A late image may move the target; user scrolling always takes control immediately.
        ['wheel', 'pointerdown', 'touchstart', 'keydown'].forEach((name) => {
          body.addEventListener(name, () => anchor.abort(), {once:true, passive:true, signal:anchor.signal});
        });
        msgQuoteJump.highlightTimer = setTimeout(() => {
          anchor.abort();
          if (msgQuoteJump.anchorAbort === anchor) msgQuoteJump.anchorAbort = null;
          row.classList.remove('msg-jump-target');
          if (msgQuoteJump.row === row) msgQuoteJump.row = null;
          msgQuoteJump.highlightTimer = null;
        }, 2200);
        return true;
      };
      const jumpToMsgReference = async (referenceId) => {
        const id = String(referenceId || '').trim();
        if (!id || !msgState.chatId) return;
        if (msgState.recalledOnly) {
          const row = findMsgReferenceRow(id);
          if (row) highlightMsgReference(row);
          else toast('切换到全部消息后查看引用');
          return;
        }
        cancelMsgQuoteJump();
        const generation = msgQuoteJump.generation;
        const scope = msgQuoteJumpScope();
        const current = () => generation === msgQuoteJump.generation && scope === msgQuoteJumpScope()
          && !$('page-messages')?.hidden && document.visibilityState !== 'hidden';
        msgState.historyAbort?.abort();
        msgState.historyOlderAbort?.abort();
        msgState.historyAbort = msgState.historyOlderAbort = null;
        msgState.historyRequest += 1;
        msgState.historyOlderRequest += 1;
        msgState.historyOlderLoading = false;
        discardMsgHistoryPrefetch();
        msgState.initialScrollChatId = '';
        cancelMsgBottomPosition($('msg-body'), true);
        cancelMsgRealtimeMessageRender();
        const loaded = findMsgReferenceRow(id);
        if (loaded) { highlightMsgReference(loaded); return; }
        const controller = new AbortController();
        msgQuoteJump.abort = controller;
        msgQuoteJump.pending = true;
        $('msg-body')?.setAttribute('aria-busy', 'true');
        const timer = setTimeout(() => controller.abort(), 15000);
        try {
          const data = await api('message/history', {method:'POST', signal:controller.signal, body:JSON.stringify({
            chat_id:msgState.chatId, chat_type:msgState.chatType, appid:String(msgState.chatAppid || ''),
            locate_reference_id:id, limit:msgHistoryPageSize,
          })});
          if (!current()) return;
          if (data.chat_id !== msgState.chatId || data.chat_type !== msgState.chatType
            || String(data.appid || '') !== String(msgState.chatAppid || '')) {
            toast('暂未匹配到原消息'); return;
          }
          const messages = mergeMsgRecalledStates(dedupeMsgMessages(data.messages || []));
          const located = findLocatedMsgReference(messages, data);
          if (!located
            || messages.some((message) => (message.appid && String(message.appid) !== String(msgState.chatAppid || ''))
              || (message.chat_type && String(message.chat_type) !== msgState.chatType)
              || (message._session && String(message._session) !== msgState.chatId))) {
            toast('暂未匹配到原消息'); return;
          }
          const pendingCount = Number(msgState.pendingNewMessages || 0);
          msgState.historyWindow = {
            scope,
            oldest_id:Number(data.oldest_id || 0),
            newest_id:Number(data.newest_id || 0),
            has_newer:Boolean(data.has_newer) || pendingCount > 0,
            newerEventGeneration:0,
          };
          msgState.messages = messages;
          msgState.messageRenderSignature = null;
          renderMsgMessages({...data, messages}, {preservePosition:true, previousTop:0});
          clearMsgNewMessages();
          if (pendingCount > 0) showMsgNewMessages(pendingCount);
          const targetRow = located.messageId
            ? findMsgReferenceRow('', located.messageId)
            : findMsgReferenceRow(located.refidx);
          if (!targetRow) { toast('暂未匹配到原消息'); return; }
          highlightMsgReference(targetRow, 'auto');
          if (pendingCount > 0) markMsgHistoryWindowHasNewer($('msg-body'));
        } catch (error) {
          if (!current()) return;
          if (error.status === 401) showAuthError(error);
          else toast(error.status === 404 ? '暂未匹配到原消息' : '原消息定位失败，请重试');
        } finally {
          clearTimeout(timer);
          if (msgQuoteJump.abort === controller) {
            msgQuoteJump.abort = null;
            msgQuoteJump.pending = false;
            $('msg-body')?.removeAttribute('aria-busy');
          }
        }
      };
      const msgWindowCursor = (direction) => {
        const older = direction === 'before';
        const idField = older ? 'oldest_id' : 'newest_id';
        const windowState = msgState.historyWindow;
        const messages = msgState.messages;
        const id = windowState?.[idField] || 0;
        if (id > 0) return {[direction + '_id']:id};
        if (older && windowState?.browsing && !msgState.recalledOnly) return msgOlderHistoryKey(messages[0]);
        const edge = older ? messages[0] : (windowState?.browsing ? sortMsgMessagesForPaging(messages) : messages).at(-1);
        const key = msgExplicitMessageId(edge);
        return key ? {[direction + '_message_id']:key} : null;
      };
      const updateMsgWindowCursors = (windowState, messages) => {
        if (msgState.recalledOnly) {
          const edgeId = (message) => {
            const value = Number(message?.id || 0);
            return Number.isSafeInteger(value) && value > 0 ? value : 0;
          };
          windowState.oldest_id = edgeId(messages[0]);
          windowState.newest_id = edgeId(messages.at(-1));
          return;
        }
        const ids = messages.map((message) => Number(message.id)).filter((id) => Number.isSafeInteger(id) && id > 0);
        windowState.oldest_id = ids.length ? Math.min(...ids) : 0;
        windowState.newest_id = ids.length ? Math.max(...ids) : 0;
      };
      const canPageMsgWindow = (direction) => {
        const windowState = msgState.historyWindow;
        return windowState && windowState.scope === msgQuoteJumpScope()
          && (direction === 'before' ? msgState.historyData?.has_more : windowState.has_newer);
      };
      const requestMsgWindowPage = (cursor, limit, signal) => api('message/history', {
        method:'POST', signal, body:JSON.stringify({
          chat_id:msgState.chatId, chat_type:msgState.chatType, appid:msgState.chatAppid,
          ...(cursor.before_origin ? {} : {history_window:true}),
          ...(msgState.recalledOnly ? {recalled_only:true} : {}), ...cursor, limit,
        }),
      });
      const msgHistoryEdgeSuppressesWarm = (direction) => {
        const intent = msgHistoryEdgeIntent;
        return intent?.direction === direction && (intent.retryTimer !== null || intent.exhausted)
          && msgHistoryEdgeIsCurrent(intent, $('msg-body'));
      };
      const warmMsgWindow = (direction) => {
        if (msgHistoryEdgeSuppressesWarm(direction) || !canPageMsgWindow(direction) || msgQuoteJump.pagePending || msgQuoteJump.pending
          || document.visibilityState === 'hidden' || $('page-messages')?.hidden) return;
        const cursor = msgWindowCursor(direction);
        if (!cursor) return;
        const scope = msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid);
        const windowKey = JSON.stringify(cursor);
        if (currentMsgHistoryPrefetch(direction, scope, windowKey)) return;
        startMsgHistoryPrefetch(direction, scope, windowKey,
          (signal) => requestMsgWindowPage(cursor, msgHistoryPrefetchSize, signal));
      };
      const loadMsgWindowPage = async (direction, limit = msgHistoryInitialPageSize, automatic = false) => {
        if (!canPageMsgWindow(direction) || msgQuoteJump.pending || msgQuoteJump.pagePending) return;
        const windowState = msgState.historyWindow;
        const older = direction === 'before';
        const cursor = msgWindowCursor(direction);
        if (!cursor) return;
        const {chatType, chatId, chatAppid} = msgState;
        const generation = msgQuoteJump.generation;
        const scope = msgScopeKey(chatType, chatId, chatAppid);
        const newerEventGeneration = Number(windowState.newerEventGeneration || 0);
        const prefetched = takeMsgHistoryPrefetch(direction, scope, JSON.stringify(cursor));
        const controller = prefetched?.controller || new AbortController();
        msgQuoteJump.pageAbort = controller;
        msgQuoteJump.pagePending = true;
        const current = () => msgState.historyWindow === windowState && windowState.scope === msgQuoteJumpScope()
          && generation === msgQuoteJump.generation && !$('page-messages')?.hidden;
        let timedOut = false;
        const timer = setTimeout(() => {
          timedOut = true;
          controller.abort();
        }, 15000);
        let advanced = false;
        let requesting = true;
        try {
          let data = prefetched ? await prefetched.promise : null;
          if (!current()) return;
          if (timedOut) throw new DOMException('消息加载超时', 'TimeoutError');
          if (controller.signal.aborted) return automatic ? 'retry' : undefined;
          if (!data) data = await requestMsgWindowPage(cursor, limit, controller.signal);
          requesting = false;
          if (!current() || data.chat_id !== chatId || data.chat_type !== chatType
            || String(data.appid || '') !== chatAppid || (data.recalled_only === true) !== msgState.recalledOnly) return;
          const body = $('msg-body');
          if (automatic && !msgHistoryEdgeIsCurrent(automatic, body)) {
            if (prefetched && msgHistoryEdgeScopeMatches(automatic)) rememberMsgHistoryPrefetch(direction, prefetched);
            return;
          }
          const {page, remainder} = splitMsgHistoryPage(data, direction, cursor, limit, chatType, chatId, chatAppid,
            prefetched?.local === data);
          data = page;
          const incoming = mergeMsgRecalledStates(data.messages);
          const previousTop = body.scrollTop;
          const previousHeight = body.scrollHeight;
          const existing = msgState.messages;
          const reverseDirection = older ? 'after' : 'before';
          const reverseCursor = msgWindowCursor(reverseDirection);
          const reverseHasMore = older ? windowState.has_newer : Boolean(msgState.historyData?.has_more);
          const merged = dedupeMsgMessages(older ? [...incoming, ...existing] : [...existing, ...incoming]);
          const {messages, removed} = sliceMsgHistoryViewport(body, merged, older ? 'before' : 'after', true);
          const trimmed = removed.length > 0;
          const history = msgState.historyData || {};
          const hasMore = older ? Boolean(data.has_more) && merged.length > existing.length : trimmed || Boolean(history.has_more);
          const newerEventArrivedDuringRequest = Number(windowState.newerEventGeneration || 0) > newerEventGeneration;
          windowState.has_newer = older
            ? trimmed || windowState.has_newer
            : (Boolean(data.has_newer) && merged.length > existing.length) || newerEventArrivedDuringRequest;
          updateMsgWindowCursors(windowState, messages);
          // 后续页已确认没有更多消息，且请求期间没有新事件时，历史窗口可以安全收尾。
          // 不能依赖 browsing 或 pendingNewMessages：引用跳转窗口可能没有 browsing，
          // 而 pendingNewMessages 只有退出历史窗口后才会清零，会造成状态死锁。
          const reachedLatest = !older && !windowState.has_newer && !newerEventArrivedDuringRequest;
          const followLatest = reachedLatest && msgBodyNearBottom(body);
          if (reachedLatest) msgState.historyWindow = null;
          const next = {
            ...history, ...data, messages, has_more:hasMore, has_newer:windowState.has_newer,
            member_profiles:mergeMsgProfileMaps(history.member_profiles, data.member_profiles),
          };
          renderMsgMessages(next, {
            prepend:older,
            preservePosition:!followLatest,
            preserveAnchor:!followLatest,
            toBottom:followLatest,
            viewportReady:true,
            previousTop,
            previousHeight,
          });
          if (!msgState.historyWindow) cacheMsgHistory(scope, next);
          else {
            if (remainder && merged.length > existing.length) {
              const nextCursor = msgWindowCursor(direction);
              if (nextCursor) cacheMsgHistoryRemainder(direction, JSON.stringify(nextCursor), remainder, prefetched);
            }
            if (trimmed) {
              cacheMsgHistoryReversal(reverseDirection, scope, reverseCursor, removed, history, reverseHasMore);
            }
          }
          advanced = merged.length > existing.length;
        } catch (error) {
          if (!current()) return;
          if (error.status === 401) {
            showAuthError(error);
          } else if (automatic) {
            if (error.name === 'AbortError' && !timedOut && !controller.signal.aborted) return;
            return requesting && canRetryMsgHistory(error, timedOut || controller.signal.aborted) ? 'retry' : 'failed';
          } else {
            toast('消息加载失败，请重试');
          }
        } finally {
          clearTimeout(timer);
          if (msgQuoteJump.pageAbort === controller) {
            msgQuoteJump.pageAbort = null;
            msgQuoteJump.pagePending = false;
            if (advanced) {
              if (msgState.historyWindow) {
                warmMsgWindow(direction);
                warmMsgWindow(older ? 'after' : 'before');
              } else warmMsgOlderHistory();
            }
            resumeMsgHistoryEdge();
          }
        }
      };
      const msgSummaryIsNewer = (left, right) => {
        const delta = Number(left.last_ts || 0) - Number(right.last_ts || 0);
        if (delta) return delta > 0;
        if (msgHasHistoryOrder(left) && msgHasHistoryOrder(right) && left.history_origin === right.history_origin) {
          return left.history_order > right.history_order;
        }
        return Number(right.last_record_id) > 0 && Number(left.last_record_id) > Number(right.last_record_id);
      };
      const msgRealtimeChatSummary = (payload, message, existing) => {
        // 迟到事件可以补充原消息，列表摘要则以服务端给出的最后一条记录为准。
        const eventTs = Number(payload.last_ts || message.ts || existing.last_ts || 0) || Math.floor(Date.now() / 1000);
        const source = msgHasHistoryOrder(payload) || payload.last_record_id ? payload
          : (!payload.last_message_id || payload.last_message_id === message.message_id ? message : {});
        const cursor = {
          last_ts:eventTs, last_record_id:Number(source.last_record_id || source.id || 0),
          history_origin:String(source.history_origin || ''), history_order:Number(source.history_order || 0),
        };
        if (msgSummaryIsNewer(existing, cursor)) return {};
        const preview = msgAnnouncementText(message)
          || (Object.prototype.hasOwnProperty.call(payload, 'last_content') ? String(payload.last_content || '') : msgMessagePreview(message));
        const summary = {chat_id:payload.chat_id, chat_type:payload.chat_type || message.chat_type || 'group',
          appid:payload.appid || message.appid, last_content:preview};
        return {
          ...cursor,
          last_content:preview,
          ...(summary.chat_type === 'group' ? {mention_profiles:msgPreviewMentionProfiles(summary,
            payload.mention_profiles, payload.member_profiles, existing.mention_profiles)} : {}),
          last_time:String(payload.last_time || (Number(message.ts || 0) === eventTs ? message.timestamp : '') || new Date(eventTs * 1000).toISOString()),
          last_message_id:String(payload.last_message_id || message.message_id || ''),
        };
      };
      const userAvatarUrl = (openid, appid) => {
        const id = String(openid || '').trim();
        if (!id) return '';
        const aid = String(appid || '').trim();
        // QQ 官方群成员使用 AppID 作用域 OpenID；腾讯官方 qlogo
        // 接口接受该 OpenID，不能先按 QQ 号数字格式过滤。
        return /^\d{4,32}$/.test(aid) ? `https://q.qlogo.cn/qqapp/${encodeURIComponent(aid)}/${encodeURIComponent(id)}/0` : '';
      };
      const avatarImg = (url, letter, className = '', appid = consoleAppid, defer = false) => {
        const source = mediaProxyUrl(url, 'avatar', '', appid);
        const nonce = Number(msgState.avatarRefresh?.get(String(url)) || 0);
        const refreshed = nonce && source !== url && new URL(source, location.href).pathname.endsWith('/api/message/media') ? source + '&avatar_refresh=' + nonce : source;
        const sourceAttribute = defer ? 'data-avatar-list-src' : 'src';
        // 列表需保留失败节点以复用加载状态。用局部标记，避免频繁变更 hidden 触发外层 :has() 重算。
        return `<img class="${esc(className)}" ${sourceAttribute}="${esc(refreshed)}" data-avatar-direct="${esc(url)}" alt="" loading="lazy" decoding="async" fetchpriority="low" referrerpolicy="no-referrer" onerror="if(this.dataset.avatarRetried!=='1' && this.getAttribute('src')!==this.dataset.avatarDirect){this.dataset.avatarRetried='1';this.src=this.dataset.avatarDirect;return;}const box=this.closest('.msg-chat-avatar, .msg-avatar, .msg-mention-avatar, .bot-selector-avatar, .bot-avatar');box?.classList.add('avatar-fallback');box?.classList.remove('has-image');if(this.dataset.avatarListSrc)this.toggleAttribute('data-avatar-failed',true);else this.remove();">`;
      };
      const avatarHtml = (url, letter, appid = consoleAppid, defer = false) => {
        const firstLetter = Array.from(String(letter || '?'))[0];
        if (!url) return esc(firstLetter);
        return `<span class="avatar-letter" data-tone="${firstLetter.codePointAt(0) % 4}">${esc(firstLetter)}</span>` + avatarImg(url, letter, '', appid, defer);
      };

      // 群资料和成员消息使用不同字段。群号只取当前会话的备注，不从 OpenID 猜测。
      const msgAvatarSource = (...values) => {
        for (const value of values) {
          if (typeof value !== 'string' || !/^(?:https?:)?\/\//i.test(value.trim())) continue;
          const url = safeMediaUrl(value);
          if (url) return url;
        }
        return '';
      };
      const msgGroupPhoto = (chat) => msgAvatarSource(chat?.group_avatar, chat?.group_avatar_url);
      const msgChatAvatarHtml = (chat, defer = false) => {
        const {chat_type:type, chat_id:id, appid} = chat;
        if (type === 'group') {
          const qq = String(chat.group_qq || '').trim();
          const url = msgGroupPhoto(chat) || (/^\d{5,12}$/.test(qq) ? `https://p.qlogo.cn/gh/${qq}/${qq}/100/` : '');
          return '<span class="msg-group-default"></span>' + (url ? avatarImg(url, '', 'msg-group-photo', appid, defer) : '');
        }
        const url = msgAvatarSource(chat.avatar, chat.avatar_url) || userAvatarUrl(id, appid);
        return avatarHtml(url, chat.nickname || id, appid, defer);
      };
      // 同一头像保持原节点，刷新人数、未读数、消息内容时不重新请求图片。
      const msgFixedAvatars = new WeakMap();
      const setMsgChatAvatar = (node, chat) => {
        const html = chat ? msgChatAvatarHtml(chat) : '';
        const key = chat ? msgChatKey(chat) + html : '';
        if (msgFixedAvatars.get(node) === key) return;
        msgFixedAvatars.set(node, key);
        node.classList.remove('avatar-fallback');
        node.hidden = !chat;
        node.innerHTML = html;
      };
      const botProfileForAppid = (appid) => {
        const id = String(appid || '').trim();
        return id ? (window.msgBotProfiles || []).find((profile) => profile.appid === id) || {} : {};
      };
      const resetMsgHead = () => {
        const title = $('msg-head-name'), sub = $('msg-head-sub');
        setMsgChatAvatar($('msg-head-avatar'), null);
        title.textContent = '请选择会话';
        title.dataset.chatKey = '';
        delete title.dataset.kind;
        title.classList.remove('admin');
        title.removeAttribute('title');
        title.removeAttribute('aria-label');
        title.setAttribute('aria-expanded', 'false');
        title.disabled = true;
        sub.textContent = '';
        sub.removeAttribute('title');
        $('msg-composer').hidden = $('msg-admin-tag').hidden = true;
        syncMsgHeadAction(false);
      };
      const switchMsgBotScope = (appid) => {
        const next = /^\d{4,32}$/.test(String(appid || '').trim()) ? String(appid).trim() : '';
        if (next === msgState.selectedAppid) return;
        msgChatAvatarObserver?.disconnect();
        dropMsgListIntent(); dropMsgOpeningPrefetch();
        discardMsgHistoryPrefetch();
        closeMsgHeadMenu(); closeAdminPopover();
        msgState.scopeGeneration += 1;
        msgMemberScopeGeneration += 1;
        msgMemberStateCache.clear();
        for (const key of ['historyAbort','historyOlderAbort','chatListAbort']) { msgState[key]?.abort(); msgState[key] = null; }
        msgState.historyRequest += 1; msgState.historyOlderRequest += 1; msgState.chatListRequest += 1;
        cancelMsgQuoteJump(true); stopMsgGroupSnapshots(); cancelMsgRealtimeMessageRender(); closeComposerMentionPicker();
        if (autoScanAdminTimer) { clearTimeout(autoScanAdminTimer); autoScanAdminTimer = null; }
        cancelMsgChatRender();
        msgChatIndex.clear();
        nextMsgOverlaySweep = 0;
        msgListRenderGeneration++;
        if (msgState.chatListScrollTimer) { clearTimeout(msgState.chatListScrollTimer); msgState.chatListScrollTimer = null; }
        closeGroupSettings(true); closeGroupRail();
        msgRosterMentions.clear(); msgLatestMentionProfiles = null;
        msgModalIds.forEach((id) => setMsgModal(id, false));
        hideMsgCtx();
        if (msgState.multi) exitMultiMode();
        Object.assign(msgState, {
          selectedAppid:next, filter:'all', search:'', recalledOnly:false, chatId:'', chatType:'group', chatAppid:next, chatRemoved:false, chats:[], messages:[], profiles:{},
          historyData:null, historyWindow:null, historyActiveScope:'', historyOlderLoading:false, renderedChatId:'', messageRenderSignature:null,
          initialScrollChatId:'', bottomFollowPaused:false, chatListPromise:null, chatListKey:'', chatListRendered:false, chatListServerLoaded:false, chatListComplete:false, chatListTag:'', chatListBase:null, chatListFailed:false,
          chatListTopPending:true, chatListScrollActive:false, chatListPointerActive:false, chatListPendingData:null,
          chatListRows:[], chatListWindowStart:-1, chatListWindowEnd:-1,
          adminRequestToken:msgState.adminRequestToken + 1, lastRolesAt:0, lastRolesChatId:'', lastRolesAppid:'', botIsAdmin:false, botRole:'',
          panSelectionRequest:msgState.panSelectionRequest + 1, panSelectionData:null, panSelectionSaving:false, panSelectionLoading:false,
          mute:{member:'',name:''}, mutes:new Map(), muteRequestAt:0,
        });
        for (const key of ['realtimeChats','groupMembership','adminByChat','adminScanAttempted','adminScanFailures','adminCheckedAt']) msgState[key].clear();
        msgState.readInFlight.clear(); msgReadAgain.clear(); msgReadOverrides.clear();
        clearMsgNewMessages(); resetComposer(); updateMsgPanSelector(); setMsgSearchOpen(false); syncMsgRecallFilter();
        syncMsgFilterButtons();
        const body = $('msg-body');
        if (body) { cancelMsgBottomPosition(body, true); body.innerHTML = '<div class="msg-empty msg-choose-chat">请在左侧选择会话</div>'; }
        resetMsgHead();
        $('msg-chats').innerHTML = next ? '<div class="msg-empty">正在加载会话…</div>' : '<div class="msg-empty">请先选择机器人</div>';
        msgLastPollAt = 0; msgLastListAt = 0;
        if (next && !$('page-messages')?.hidden) void loadMsgChats(true);
      };
      const showBotPicker = (message = '') => {
        resetDock();
        closeAdminPopover();
        adminRoster.hidden = true;
        closeMobileMenu();
        setMessagesWorkspace(false);
        document.querySelector('.shell')?.classList.add('bot-picker-open');
        $('console-dock').hidden = true; $('console-workspace').hidden = true; $('bot-picker').hidden = false;
        $('bot-picker-error').textContent = message; $('bot-picker-error').hidden = !message;
        document.title = '选择机器人 · 馒头控制台';
        $('updated').textContent = '--';
      };
      const setConsoleEntryBusy = (busy) => {
        if (busy) $('console-workspace').setAttribute('aria-busy', 'true');
        else $('console-workspace').removeAttribute('aria-busy');
        $('console-dock')?.toggleAttribute('inert', busy);
      };
      const exitBotConsole = (push = true) => {
        cancelNovelDrag(); novelAction = null; novelRoot.removeAttribute('aria-busy');
        stopRuntimePolling();
        $('account-delete-dialog')?.close();
        clearSavedCredential();
        clearShaoniandreamLogin();
        // 先绑定原账号发出清理，再废弃旧请求及内存；退出不退出管理员登录。
        void stopQuarkWebScan(); leaveQQReader(); leaveJinjiang(); leaveSTV(); leaveZhihu(); leaveQidian(); stopZLibraryAccount(true); closeMsgEvents();
        ++consoleGeneration;
        for (const controller of consoleRequests) controller.abort();
        consoleRequests.clear();
        consoleEntering = false; consoleAppid = '';
        setConsoleEntryBusy(false);
        databaseTestState.generation += 1; databaseTestState.abort?.abort(); databaseTestState.abort = null;
        snapshot = null; activeView = null; activePanTab = null; activePanObject = null;
        quarkProfileRefreshAfter = 0; quarkProfileRefreshPromise = null;
        qqReader.request += 1; qqReader.keyRequest += 1; qqReader.auth = null; qqReader.mutation = false;
        qqReader.detailId = ''; qqReader.adding = false; qqReader.modalRestoreFocus = false; qqReader.method = 'cookie';
        clearQQReaderManual(); syncQQReaderModal();
        jinjiang.auth = null; jinjiang.method = 'scan';
        if ($('jinjiang-accounts')) $('jinjiang-accounts').replaceChildren();
        if ($('jinjiang-summary')) $('jinjiang-summary').textContent = '正在读取账号…';
        if ($('jinjiang-detail')) $('jinjiang-detail').replaceChildren();
        switchMsgBotScope(''); setMsgMobileChatOpen(false);
        msgState.historyCache.clear(); msgState.optimisticSends.clear();
        msgState.eventKeys.clear(); msgState.eventKeyOrder = []; msgState.eventKeyPrimaryIds.clear(); msgState.sending = false;
        if (msgLayout.saveTimer) clearTimeout(msgLayout.saveTimer);
        msgLayout.saveTimer = null; msgLayout.loaded = false; msgLayout.persisted = false; applyMsgLayout();
        window.msgBotProfile = {};
        clearTimeout(toastTimer); $('toast').classList.remove('show'); $('toast').textContent = '';
        if ($('toast').parentElement !== document.body) document.body.appendChild($('toast'));
        document.querySelectorAll('#console-workspace input,#console-workspace textarea,#qq-reader-account-dialog input,#jinjiang-account-dialog input').forEach((node) => { node.value = ''; });
        closeRobotDialog();
        for (const id of ['pan-grid','basic-config-editor','qq-reader-api-config-editor','database-config-editor']) if ($(id)) $(id).replaceChildren();
        renderDatabaseStatus();
        showNotice(''); showBotPicker(); renderBotProfiles();
        document.querySelectorAll('[data-page]').forEach((node) => { node.hidden = true; });
        for (const url of browserMediaObjectUrls.values()) { try { URL.revokeObjectURL(url); } catch (_) {} }
        browserMediaObjectUrls.clear();
        if (push) {
          const params = new URLSearchParams(location.search); params.delete('appid'); params.delete('view');
          history.pushState({}, '', `${location.pathname}${params.size ? '?' + params.toString() : ''}`);
          $('bot-picker-title').focus?.({preventScroll:true});
        }
      };
      const enterBotConsole = async (profile, push = true) => {
        const appid = String(profile?.appid || '').trim();
        if (consoleEntering || !/^\d{4,32}$/.test(appid)) return;
        if (consoleAppid && consoleAppid !== appid) exitBotConsole(false);
        stopRuntimePolling();
        consoleEntering = true; consoleAppid = appid; ++consoleGeneration;
        const generation = consoleGeneration;
        const pickerUrl = location.pathname + location.search + location.hash;
        const pickerState = history.state;
        try {
          const params = new URLSearchParams(location.search); params.set('appid', appid);
          const view = push ? 'dashboard' : viewFromUrl(); params.set('view', view);
          if (push) history.pushState({appid,view}, '', `${location.pathname}?${params.toString()}`);
          else history.replaceState({appid,view}, '', `${location.pathname}?${params.toString()}`);
          // 工作台先呈现当前身份；后台数据通过作用域校验后才显示，避免露出上个机器人的内容。
          document.querySelectorAll('[data-page]').forEach((node) => { node.hidden = true; });
          document.querySelectorAll('.studio-nav [data-view]').forEach((node) => {
            node.classList.remove('active'); node.setAttribute('aria-current', 'false');
          });
          setMessagesWorkspace(false);
          applyBotProfile(profile);
          $('page-title').textContent = views[view][0];
          $('page-subtitle').textContent = views[view][1];
          $('page-eyebrow').textContent = `${window.msgBotProfile.username || '机器人'} / ${view === 'dashboard' ? '管理台' : '功能页面'}`;
          $('updated').textContent = '正在加载…';
          showNotice('');
          setConsoleEntryBusy(true);
          $('bot-picker').hidden = true; $('console-dock').hidden = false; $('console-workspace').hidden = false;
          document.querySelector('.shell')?.classList.remove('bot-picker-open');
          document.title = `${window.msgBotProfile.username || '机器人'} · 馒头控制台`;
          $('page-title').tabIndex = -1; $('page-title').focus({preventScroll:true});
          const data = await api('dashboard');
          if (generation !== consoleGeneration || appid !== consoleAppid) return;
          if (String(data.bot?.appid || data.appid || appid) !== appid) throw new Error('机器人资料不匹配，请重新选择');
          render(data);
          consoleEntering = false;
          setView(viewFromUrl(), false); void loadMsgLayout();
          if ($('popover-logout')) $('popover-logout').hidden = false;
        } catch (error) {
          if (generation !== consoleGeneration) return;
          exitBotConsole(false);
          if (push) history.replaceState(pickerState, '', pickerUrl);
          showBotPicker(error.status === 401 ? '登录已过期，请重新登录。' : (error.message || '机器人控制台暂时不可用，请重试。'));
          $('bot-picker-title').focus?.({preventScroll:true});
          if (error.status === 401) showAuthError(error);
        } finally {
          if (generation === consoleGeneration) {
            consoleEntering = false;
            setConsoleEntryBusy(false);
          }
        }
      };
      const botStatusLabel = (status) => ({running:'运行中', pending:'连接中', error:'连接异常', stopped:'已停止', disabled:'已停用'})[status] || '状态未知';
      const botStatValue = (value) => Number.isSafeInteger(value) && value >= 0 ? value.toLocaleString('zh-CN') : '—';
      const botCardTemplate = `<button type="button" class="bot-selector-item">
            <span class="bot-selector-avatar"></span>
            <span class="bot-selector-copy">
              <span class="bot-selector-title">
                <strong></strong>
                <span class="bot-selector-status"></span>
              </span>
              <span class="bot-selector-id"></span>
            </span>
            <span class="bot-selector-arrow" aria-hidden="true"><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m7 4 6 6-6 6"/></svg></span>
            <span class="bot-selector-stats">
              <span class="bot-selector-stat"><span><svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="7.5" cy="6" r="2.5"/><path d="M2.5 16v-2a5 5 0 0 1 10 0v2h-10Zm11-12a2.5 2.5 0 0 1 0 5m1 2a4 4 0 0 1 3 4v1h-2"/></svg>群聊</span><strong data-bot-stat="groups"></strong></span>
              <span class="bot-selector-stat"><span><svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="10" cy="6" r="3"/><path d="M4 17v-2a6 6 0 0 1 12 0v2"/></svg>用户</span><strong data-bot-stat="users"></strong></span>
            </span>
          </button>`;
      const renderBotProfiles = (previous = window.msgBotProfiles) => {
        const host = $('bot-profile-list');
        if (!host) return;
        const profiles = window.msgBotProfiles || [];
        const count = `共 ${profiles.length} 个`;
        if ($('bot-picker-count').textContent !== count) $('bot-picker-count').textContent = count;
        if (!profiles.length) {
          host.innerHTML = '<span class="bot-selector-empty">暂无已加载机器人</span>';
          return;
        }
        // 资料回填不能换掉正在按下的按钮。只有机器人集合或顺序变化时才重建列表。
        const reuse = host.children.length === profiles.length
          && profiles.every((profile, i) => host.children[i].dataset.botSelect === profile.key
            && previous?.[i]?.appid === profile.appid);
        const focused = !reuse && host.contains(document.activeElement) ? document.activeElement.dataset.botSelect : null;
        if (!reuse) host.innerHTML = botCardTemplate.repeat(profiles.length);
        const setText = (node, text) => { if (node.textContent !== text) node.textContent = text; };
        profiles.forEach((profile, i) => {
          const card = host.children[i];
          const name = profile.username || profile.platform_id || 'QQ官方机器人';
          const available = /^\d{4,32}$/.test(profile.appid);
          const entering = consoleEntering && profile.appid === consoleAppid;
          const status = entering ? '正在进入…' : !available ? '等待认证'
            : profile.status === 'running' ? '在线' : botStatusLabel(profile.status);
          const offline = available && !entering && ['disabled', 'stopped', 'error'].includes(profile.status);
          const groups = botStatValue(profile.stats?.group_count);
          const users = botStatValue(profile.stats?.user_count);
          const label = `${name}，${offline ? '离线（' + status + '）' : status}${available ? '，AppID ' + profile.appid : ''}，已记录群聊 ${groups}，已记录用户 ${users}`;
          if (!reuse) {
            card.dataset.botSelect = profile.key;
            card.dataset.botUnavailable = String(!available);
            const id = card.querySelector('.bot-selector-id');
            if (available) id.textContent = 'AppID ' + profile.appid;
            else id.remove();
          }
          if (card.title !== label) {
            card.setAttribute('aria-label', '进入控制台，' + label);
            card.title = label;
          }
          card.disabled = consoleEntering || !available;
          const title = card.querySelector('.bot-selector-title strong');
          if (!reuse || previous[i].avatar !== profile.avatar || title.textContent !== name) {
            const avatar = card.querySelector('.bot-selector-avatar');
            avatar.classList.remove('avatar-fallback');
            avatar.innerHTML = avatarHtml(profile.avatar, name, profile.appid);
          }
          setText(title, name);
          const state = card.querySelector('.bot-selector-status');
          state.classList.toggle('is-running', available && profile.status === 'running');
          setText(state, status);
          setText(card.querySelector('[data-bot-stat="groups"]'), groups);
          setText(card.querySelector('[data-bot-stat="users"]'), users);
        });
        if (focused) host.querySelector(`[data-bot-select="${CSS.escape(focused)}"]`)?.focus({preventScroll:true});
      };
      const applyBotProfile = (profile = {}, refreshMessages = false) => {
        const data = profile && typeof profile === 'object' ? profile : {};
        const name = String(data.username || data.name || '').trim() || '馒头助手';
        const avatar = safeMediaUrl(String(data.avatar || data.avatar_url || '').trim());
        const id = String(data.id || '').trim();
        if (!consoleAppid || String(data.appid || '') !== consoleAppid) return;
        switchMsgBotScope(consoleAppid);
        window.msgBotProfile = {...data, id, username:name, avatar};
        document.querySelectorAll('[data-bot-name]').forEach((node) => { node.textContent = name; node.title = name; });
        document.querySelectorAll('[data-bot-id]').forEach((node) => { node.textContent = id || '由适配器提供'; });
        document.querySelectorAll('[data-bot-status]').forEach((node) => {
          node.textContent = botStatusLabel(data.status);
          node.classList.toggle('online', data.status === 'running');
        });
        document.querySelectorAll('[data-bot-avatar]').forEach((node) => {
          node.classList.toggle('has-image', Boolean(avatar));
          if (!avatar) { node.innerHTML = '<span class="avatar-face">•ᴗ•</span>'; return; }
          node.innerHTML = `<span class="avatar-face">${esc(Array.from(name)[0] || '机')}</span>` + avatarImg(avatar, name, 'bot-avatar-image');
        });
        const hasMessageData = msgState.historyData
          || (Array.isArray(msgState.messages) && msgState.messages.length)
          || Number(msgState.optimisticSends?.size || 0) > 0;
        if (refreshMessages && msgState.chatId && hasMessageData && typeof renderMsgMessages === 'function') {
          const body = $('msg-body');
          renderMsgMessages(
            {...msgState.historyData, messages:msgState.messages},
            {previousTop:body?.scrollTop || 0, previousHeight:body?.scrollHeight || 0, forceRender:true},
          );
        }
      };
      let botProfileRequest = null;
      let botProfileLoadedAt = 0;
      let botProfileDetailsController = null;
      const normalizedBotProfiles = (data) => {
        const profiles = Array.isArray(data.profiles) ? data.profiles : (data.profile?.appid ? [data.profile] : []);
        return profiles.filter((profile) => profile && typeof profile === 'object').map((profile, index) => ({
          ...profile,
          appid:String(profile.appid || '').trim(),
          avatar:safeMediaUrl(String(profile.avatar || profile.avatar_url || '').trim()),
          key:String(profile.appid || profile.platform_id || `bot-${index}`),
        }));
      };
      const applyBotProfiles = (next, authoritative) => {
        const previous = window.msgBotProfiles;
        window.msgBotProfiles = next;
        renderBotProfiles(previous);
        const current = next.find((profile) => profile.appid === consoleAppid);
        if (current && consoleAppid) {
          const old = previous?.find((profile) => profile.appid === consoleAppid);
          const changed = ['id','username','avatar','status'].some((key) => current[key] !== old?.[key]);
          if (changed || window.msgBotProfile?.appid !== consoleAppid) applyBotProfile(current, changed);
          if (changed && !$('console-workspace').hidden) {
            const name = window.msgBotProfile?.username || '机器人';
            const view = activeView || viewFromUrl();
            document.title = `${name} · 馒头控制台`;
            $('page-eyebrow').textContent = `${name} / ${view === 'dashboard' ? '管理台' : '功能页面'}`;
          }
        } else if (authoritative && consoleAppid && !consoleEntering) {
          exitBotConsole(false); showBotPicker('当前机器人已停止加载，请重新选择。');
        }
      };
      const loadBotProfileDetails = async () => {
        const controller = new AbortController();
        botProfileDetailsController = controller;
        // 头像和消息统计分别到达。只更新相同 AppID 的对应字段，成员集合与在线状态以快照为准。
        const refresh = async (part) => {
          try {
            const data = await api('bot-profile?part=' + part, {signal:controller.signal});
            if (controller.signal.aborted) return;
            if (!consoleAppid && data.auth?.username) renderAdminProfile(data.auth);
            const details = new Map(normalizedBotProfiles(data).filter((profile) => profile.appid).map((profile) => [profile.appid, profile]));
            const next = (window.msgBotProfiles || []).map((profile) => {
              const detail = details.get(profile.appid);
              if (!detail) return profile;
              if (part === 'stats') return detail.stats ? {...profile, stats:detail.stats} : profile;
              if (detail.profile_status === 'unavailable') return profile;
              const {id, username, avatar, profile_status} = detail;
              return {...profile, id, username, avatar, profile_status};
            });
            applyBotProfiles(next, false);
          } catch (error) {
            if (!controller.signal.aborted && error.status === 401) {
              controller.abort();
              showAuthError(error);
            }
          }
        };
        try {
          await Promise.all([refresh('profiles'), refresh('stats')]);
        } finally {
          if (botProfileDetailsController === controller) botProfileDetailsController = null;
        }
      };
      const loadBotProfile = async (initial = null) => {
        if (botProfileRequest) return botProfileRequest;
        if (Date.now() - botProfileLoadedAt < 60000) return;
        botProfileDetailsController?.abort();
        botProfileRequest = (async () => {
          // 插件页已随登录校验返回本地快照。旧版宿主和手动刷新仍走列表接口。
          const controller = new AbortController();
          const timeout = initial ? null : setTimeout(() => controller.abort(), 8000);
          const list = $('bot-profile-list');
          list.setAttribute('aria-busy', 'true');
          try {
            const data = initial || await api('bot-profile?summary=1', {signal:controller.signal});
            if (controller.signal.aborted) throw new DOMException('读取超时', 'AbortError');
            if (!consoleAppid && data.auth?.username) renderAdminProfile(data.auth);
            applyBotProfiles(normalizedBotProfiles(data), true);
            if (!consoleAppid) {
              $('bot-picker-error').textContent = '';
              $('bot-picker-error').hidden = true;
            }
            botProfileLoadedAt = Date.now();
            if (data.version) {
              $('console-version').textContent = `v${data.version}`;
              $('console-version').hidden = false;
            }
            if ($('popover-logout')) $('popover-logout').hidden = false;
            if (window.msgBotProfiles?.length) void loadBotProfileDetails();
          } catch (error) {
            if (error.status === 401) showAuthError(error);
            else if (!consoleAppid) {
              if (!window.msgBotProfiles) list.replaceChildren();
              showBotPicker(controller.signal.aborted ? '机器人列表读取超时，请刷新列表重试。' : '机器人列表读取失败，请点击刷新列表重试。');
            }
          } finally {
            clearTimeout(timeout);
            list.removeAttribute('aria-busy');
          }
        })().finally(() => { botProfileRequest = null; });
        return botProfileRequest;
      };
      const fmtChatTime = (ts) => {
        const s = String(ts || '').trim();
        if (!s) return '';
        const d = new Date(s.replace('T', ' ').replace(/-/g, '/'));
        if (isNaN(d.getTime())) return s.slice(5, 16);
        const now = new Date();
        const pad = (n) => String(n).padStart(2, '0');
        const sameDay = d.toDateString() === now.toDateString();
        const yest = new Date(now); yest.setDate(now.getDate() - 1);
        if (sameDay) return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
        if (d.toDateString() === yest.toDateString()) return '昨天';
        if (d.getFullYear() === now.getFullYear()) return `${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
        return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
      };
      const msgKnownGroupMemberCount = (...values) => {
        for (const value of values) {
          if (typeof value !== 'number' && typeof value !== 'string') continue;
          if (typeof value === 'string' && !/^[0-9]+$/.test(value.trim())) continue;
          const count = Number(value);
          if (Number.isSafeInteger(count) && count > 0) return count;
        }
        return null;
      };
      // 只过滤展示行。搜索和类型切换都不能裁剪完整快照或丢掉未命中的实时会话。
      const msgSearchMatches = (value) => String(value || '').toLowerCase().includes(msgState.search);
      const msgChatMatchesView = (chat) => {
        if (!msgInSelectedBot(chat)) return false;
        const type = String(chat.chat_type || 'group');
        const removedOnly = msgState.filter === 'removed';
        if (removedOnly !== msgChatIsRemoved(chat)) return false;
        if (!removedOnly && msgState.filter !== 'all' && msgState.filter !== type) return false;
        return !msgState.search || msgSearchMatches(chat.chat_id) || msgSearchMatches(chat.nickname) || msgSearchMatches(chat.remark)
          || (type === 'group' && (msgSearchMatches(chat.group_qq) || msgSearchMatches(chat.group_name)));
      };
      // 这些字段只展示 QQ 返回的授权状态，不参与操作权限判定。
      const groupBotPermissions = ['remove_member','recall_others_message','at_all_members'];
      const groupBotDisplay = (source) => {
        const result = {};
        if (typeof source.bot_role === 'string') result.bot_role = normalizeMsgMemberRole(source.bot_role);
        if (typeof source.allow_proactive_msg === 'boolean' || source.allow_proactive_msg === null) result.allow_proactive_msg = source.allow_proactive_msg;
        if (typeof source.recv_msg_setting === 'string') result.recv_msg_setting = source.recv_msg_setting;
        if (Array.isArray(source.admin_permissions)) result.admin_permissions = source.admin_permissions.filter((item) => groupBotPermissions.includes(item?.permission) && typeof item.group_authorized === 'boolean');
        return result;
      };
      const readMsgGroupState = (source = {}) => {
        const explicit = String(source?.membership_status || '').trim().toLowerCase();
        const inGroup = source?.in_group ?? source?.bot_in_group;
        const status = ['active','removed','unknown'].includes(explicit) ? explicit : inGroup === false ? 'removed' : inGroup === true ? 'active' : '';
        if (!status) return null;
        const checked = Number(source?.membership_checked_at || 0);
        const revision = Number(source?.membership_revision || 0);
        const origin = String(source?.membership_source || '').trim();
        const dismiss = status === 'removed' && origin === 'GROUP_DEL_ROBOT'
          && typeof source?.membership_dismiss === 'boolean' ? source.membership_dismiss : null;
        return {
          ...(status === 'removed' ? {bot_role:'', admin_permissions:[], allow_proactive_msg:null, recv_msg_setting:''}
            : status === 'active' ? groupBotDisplay(source) : {}),
          membership_status:status,
          membership_source:origin,
          membership_dismiss:dismiss,
          membership_checked_at:Number.isFinite(checked) && checked > 0 ? checked : 0,
          membership_revision:Number.isSafeInteger(revision) && revision > 0 ? revision : (Number.isFinite(checked) && checked > 0 ? checked * 1000 : 0),
          in_group:status === 'unknown' ? null : status === 'active',
        };
      };
      const pickMsgGroupState = (current = {}, incoming = {}) => {
        const previous = readMsgGroupState(current), next = readMsgGroupState(incoming);
        if (!previous) return next || {membership_status:'unknown', membership_source:'', membership_dismiss:null, membership_checked_at:0, membership_revision:0, in_group:null};
        if (!next || next.membership_revision < previous.membership_revision) return previous;
        if (next.membership_revision === previous.membership_revision && previous.membership_status !== 'unknown') {
          return previous.membership_status === 'active' && next.membership_status === 'active' ? {...previous, ...groupBotDisplay(next)} : previous;
        }
        return next;
      };
      const syncMsgGroupState = (chatId, incoming = {}, appid = msgState.selectedAppid) => {
        chatId = String(chatId || '').trim(); appid = String(appid || '').trim();
        if (!chatId || !appid || appid !== msgState.selectedAppid) return pickMsgGroupState();
        const matches = (source) => source && (!source.chat_id || String(source.chat_id) === chatId)
          && (!source.chat_type || source.chat_type === 'group') && (!source.appid || String(source.appid).trim() === appid)
          && (!source.group_openid || String(source.group_openid) === chatId);
        const scope = msgScopeKey('group', chatId, appid);
        const previous = msgChatIndex.get(scope);
        const current = matches(previous) ? previous : null;
        const overlay = msgState.realtimeChats.get(scope);
        const viewing = msgState.chatType === 'group' && msgState.chatId === chatId && msgState.chatAppid === appid;
        let state = pickMsgGroupState(msgState.groupMembership.get(scope), current);
        if (matches(overlay)) state = pickMsgGroupState(state, overlay);
        if (viewing) state = pickMsgGroupState(state, msgState.historyData?.group_info);
        if (matches(incoming)) state = pickMsgGroupState(state, incoming);
        msgState.groupMembership.set(scope, state);
        if (current) Object.assign(current, state);
        if (matches(overlay)) msgState.realtimeChats.set(scope, {...overlay, ...state});
        if (viewing && msgState.historyData) msgState.historyData = {...msgState.historyData, group_info:{...(msgState.historyData.group_info || {}), ...state}};
        return state;
      };
      const msgChatIsRemoved = (chat) => chat?.chat_type === 'user'
        ? (chat.friend_status ? chat.friend_status === 'removed' : chat.is_friend === false)
        : (chat?.membership_status ? chat.membership_status === 'removed' : chat?.in_group === false);
      const msgChatRemovedText = (chat = {}) => {
        if (String(chat.chat_type || 'group') === 'user') return '对方已删除机器人好友';
        const state = readMsgGroupState(chat);
        if (state?.membership_status === 'removed' && state.membership_source === 'GROUP_DEL_ROBOT') {
          if (state.membership_dismiss === true) return '群已解散';
          if (state.membership_dismiss === false) return '你已被移除群聊（非群解散）';
        }
        return '你已被移除群聊';
      };
      let msgFriendEventOrder = 0;
      const pickMsgFriendState = (current = {}, incoming = {}, authoritative = false) => {
        const read = (source) => {
          const explicit = String(source?.friend_status || '').trim().toLowerCase();
          const status = ['active','removed'].includes(explicit) ? explicit : source?.is_friend === true ? 'active' : source?.is_friend === false ? 'removed' : 'unknown';
          const checked = Number(source?.friend_checked_at || 0);
          return {friend_status:status, friend_checked_at:Number.isFinite(checked) && checked > 0 ? checked : 0, is_friend:status === 'unknown' ? null : status === 'active', _friend_live_order:Number(source?._friend_live_order || 0)};
        };
        const previous = read(current), next = read(incoming);
        if (authoritative && next.friend_status !== 'unknown') next._friend_live_order = ++msgFriendEventOrder;
        // 关系更新时间独立于最后一条消息；缺失或未知资料不能抹掉已确认关系。
        if (next.friend_status === 'unknown') return previous.friend_status !== 'unknown' ? previous : next.friend_checked_at > previous.friend_checked_at ? next : previous;
        if (previous.friend_status !== 'unknown' && (next.friend_checked_at < previous.friend_checked_at || (next.friend_checked_at === previous.friend_checked_at && next._friend_live_order <= previous._friend_live_order))) return previous;
        return next;
      };
      const syncMsgFriendState = (chatId, incoming = {}, authoritative = false) => {
        chatId = String(chatId || '').trim();
        if (!chatId) return {};
        const scope = msgScopeKey('user', chatId);
        const current = msgChatIndex.get(scope);
        const overlay = msgState.realtimeChats.get(scope);
        const validOverlay = overlay?.chat_type === 'user' ? overlay : null;
        const viewing = msgState.chatId === chatId && msgState.chatType === 'user';
        const appid = String(current?.appid || validOverlay?.appid || (viewing ? msgState.chatAppid : '') || '').trim();
        const matches = (source) => source && (!source.chat_id || String(source.chat_id) === chatId)
          && (!source.chat_type || source.chat_type === 'user')
          && (!appid || !source.appid || String(source.appid).trim() === appid);
        const history = viewing && matches(msgState.historyData) ? msgState.historyData : null;
        let state = pickMsgFriendState(current, matches(validOverlay) ? validOverlay : {});
        state = pickMsgFriendState(state, history || {});
        if (matches(incoming)) state = pickMsgFriendState(state, incoming, authoritative);
        if (current && matches(current)) {
          if (current.friend_status !== state.friend_status) scheduleMsgChatRender(scope);
          Object.assign(current, state);
        }
        const base = matches(validOverlay) ? validOverlay : current;
        if (base) msgState.realtimeChats.set(scope, {...base, ...state});
        if (viewing) msgState.historyData = {...(msgState.historyData || {}), ...state};
        return state;
      };
      // 只在刷新或到达清理间隔后检查未确认的旧覆盖项，连续推送时不逐帧遍历整个集合。
      const sweepMsgChatOverlays = (force = false) => {
        const overlays = msgState.realtimeChats;
        if (overlays.size <= 256) return false;
        const now = Math.floor(Date.now() / 1000);
        if (!force && now < nextMsgOverlaySweep) return false;
        nextMsgOverlaySweep = now + 30;
        const active = msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid);
        const previousSize = overlays.size;
        for (const [key, chat] of overlays) {
          if (overlays.size <= 256) break;
          if (key === active || pendingMsgChatKeys.has(key)) continue;
          if (now - Number(chat?.last_ts || 0) > 600) overlays.delete(key);
        }
        return overlays.size !== previousSize;
      };
      // 推送只合并本帧发生变化的会话。快照仍按全量来源校对成员、未读与实时覆盖项。
      const compareMsgChats = (left, right) =>
        Number(Boolean(right.pinned)) - Number(Boolean(left.pinned)) || Number(right.last_ts || 0) - Number(left.last_ts || 0);
      const mergeMsgRealtimeChats = (serverChats, {serverSnapshot = false, snapshotId = 0, changes = null} = {}) => {
        const byId = new Map();
        for (const chat of serverChats) {
          if (!msgInSelectedBot(chat)) continue;
          const state = chat.chat_type === 'group' ? syncMsgGroupState(chat.chat_id, chat, chat.appid) : null;
          byId.set(msgChatKey(chat), state ? {...chat, ...state} : {...chat});
        }
        const mergeOverlay = (overlay, chatKey) => {
          const chatId = String(overlay.chat_id || '');
          if (!msgInSelectedBot(overlay)) return;
          const current = byId.get(chatKey);
          if (!current) {
            byId.set(chatKey, {...overlay,
              ...(overlay.chat_type === 'group' ? syncMsgGroupState(chatId, overlay, overlay.appid) : {})});
            return;
          }
          const currentAppid = String(current.appid || '').trim();
          const overlayAppid = String(overlay.appid || '').trim();
          if (String(current.chat_type || 'group') !== String(overlay.chat_type || 'group')
            || (currentAppid && overlayAppid && currentAppid !== overlayAppid)) {
            msgState.realtimeChats.delete(chatKey);
            return;
          }
          const isPrivate = String(current.chat_type || 'group') === 'user';
          const friendState = isPrivate ? pickMsgFriendState(current, overlay) : {};
          const groupState = isPrivate ? {} : syncMsgGroupState(chatId, overlay, overlayAppid || currentAppid);
          const keepFriendOverlay = isPrivate && (Number(friendState.friend_checked_at || 0) > Number(current.friend_checked_at || 0)
            || (Number(friendState.friend_checked_at || 0) === Number(current.friend_checked_at || 0) && Number(friendState._friend_live_order || 0) > Number(current._friend_live_order || 0)));
          let liveContactName = isPrivate ? msgLivePrivateNickname(overlay, chatId) : '';
          const currentContactState = isPrivate ? msgNicknameState(current, chatId) : null;
          const liveContactState = isPrivate && liveContactName ? msgNicknameState(overlay, chatId) : null;
          const serverConfirmed = currentContactState && liveContactState
            && currentContactState.nickname_blank === liveContactState.nickname_blank
            && currentContactState.nickname === liveContactState.nickname;
          // 当前作者快照按昵称时间更新；机器人最后回复的时间不代表昵称时间。
          if (serverSnapshot && liveContactState && (serverConfirmed
            || (currentContactState && preferMsgNicknameState(liveContactState, currentContactState) === currentContactState))) {
            delete overlay._private_nickname;
            delete overlay._private_nickname_blank;
            delete overlay._private_nickname_source;
            liveContactName = '';
          }
          const keepContactOverlay = Boolean(liveContactName);
          const contactState = isPrivate ? pickMsgNicknameState(chatId, overlay, current,
            keepContactOverlay ? overlay : null) : null;
          const contactName = isPrivate && contactState
            ? (contactState.nickname_blank ? '\u00a0' : contactState.nickname) : '';
          const serverNewer = msgSummaryIsNewer(current, overlay);
          const preferIncoming = !serverNewer && (!serverSnapshot || msgSummaryIsNewer(overlay, current));
          const contactAvatar = isPrivate ? String((preferIncoming && overlay.avatar)
            || current.avatar || current.avatar_url || overlay.avatar || overlay.avatar_url || '') : '';
          // 同一条摘要补齐昵称时，不让先到的实时占位覆盖服务器结果。
          const sameSummary = current.last_message_id || overlay.last_message_id
            ? current.last_message_id === overlay.last_message_id
            : (msgHasHistoryOrder(current) && msgHasHistoryOrder(overlay) && current.history_origin === overlay.history_origin
              && current.history_order === overlay.history_order) || (current.last_record_id > 0 && current.last_record_id === overlay.last_record_id);
          if (serverSnapshot && !isPrivate && sameSummary
            && (current.mention_profiles || /<@!?[A-Za-z0-9_-]{5,128}>|<qqbot-at-user\b/i.test(overlay.last_content || ''))) {
            if (current.last_content) overlay.last_content = current.last_content;
            overlay.mention_profiles = msgPreviewMentionProfiles(current, current.mention_profiles, overlay.mention_profiles);
          }
          if (serverNewer && Number(current.group_info_updated_at || 0) >= Number(overlay.group_info_updated_at || 0)
            && (isPrivate || msgKnownGroupMemberCount(current.member_num, current.group_member_num) !== null
              || msgKnownGroupMemberCount(overlay.member_num, overlay.group_member_num) === null)) {
            if (isPrivate && (keepFriendOverlay || keepContactOverlay || (!validMsgNickname(current.nickname, chatId) && contactName)
              || (!current.avatar && contactAvatar))) {
              // 机器人回复可能更新摘要时间，不能据此覆盖尚未确认的对方姓名。
              const profile = {...current, ...friendState, ...(contactState || {}), nickname:current.remark || contactName || current.nickname, avatar:contactAvatar,
                ...(keepContactOverlay ? {_private_nickname:overlay._private_nickname, _private_nickname_blank:overlay._private_nickname_blank, _private_nickname_ts:overlay._private_nickname_ts, _private_nickname_source:overlay._private_nickname_source} : {})};
              byId.set(chatKey, profile);
              msgState.realtimeChats.set(chatKey, profile);
            } else msgState.realtimeChats.delete(chatKey);
            return;
          }
          const adminKnown = msgState.adminByChat.has(chatId)
            ? Boolean(msgState.adminByChat.get(chatId))
            : Boolean(current.is_admin || overlay.is_admin);
          const groupProfile = Number(current.group_info_updated_at || 0) > Number(overlay.group_info_updated_at || 0) ? current : overlay;
          const preferServerPhoto = serverSnapshot && Number(current.group_info_updated_at || 0) === Number(overlay.group_info_updated_at || 0);
          const photo = preferServerPhoto ? current : groupProfile;
          const groupName = String(groupProfile.group_name || current.group_name || overlay.group_name || '');
          const memberNum = msgKnownGroupMemberCount(groupProfile.member_num, groupProfile.group_member_num,
            current.member_num, current.group_member_num, overlay.member_num, overlay.group_member_num);
          byId.set(chatKey, {
            ...current,
            ...(serverNewer ? {} : overlay),
            group_name:groupName,
            group_info_updated_at:Math.max(Number(current.group_info_updated_at || 0), Number(overlay.group_info_updated_at || 0)),
            member_num:memberNum,
            group_member_num:memberNum,
            ...(isPrivate && contactState ? contactState : {}),
            nickname:current.remark || (current.chat_type === 'group' && groupName) || contactName || current.nickname || overlay.nickname,
            ...(isPrivate ? {avatar:contactAvatar, ...friendState} : {...groupState,
              group_avatar:photo.group_avatar ?? photo.group_avatar_url ?? current.group_avatar ?? overlay.group_avatar ?? '',
              group_avatar_url:photo.group_avatar_url || ''}),
            remark:Object.prototype.hasOwnProperty.call(current, 'remark') ? String(current.remark || '') : String(overlay.remark || ''),
            group_qq:Object.prototype.hasOwnProperty.call(current, 'group_qq') ? String(current.group_qq || '') : String(overlay.group_qq || ''),
            pinned:Object.prototype.hasOwnProperty.call(current, 'pinned') ? Boolean(current.pinned) : Boolean(overlay.pinned),
          msg_count:Math.max(Number(current.msg_count || 0), Number(overlay.msg_count || 0)),
          is_admin:adminKnown,
          });
        };
        if (changes) {
          for (const key of changes) {
            const overlay = msgState.realtimeChats.get(key);
            if (overlay) mergeOverlay(overlay, key);
          }
        } else msgState.realtimeChats.forEach(mergeOverlay);
        if (msgReadOverrides.size) {
          for (const [key, chat] of byId) byId.set(key, applyMsgReadOverride(chat, snapshotId));
        }
        return byId;
      };
      const clearMsgChatUnread = (chatId, chatType = msgState.chatType, appid = msgState.selectedAppid) => {
        const id = String(chatId || '');
        if (!id) return false;
        const scope = msgScopeKey(chatType, id, appid);
        const current = msgChatIndex.get(scope);
        const changed = Number(current?.unread || 0) > 0;
        if (current) current.unread = 0;
        const existing = msgState.realtimeChats.get(scope) || current;
        if (existing) msgState.realtimeChats.set(scope, {...existing, unread:0});
        if (changed) $('msg-chats')?.querySelectorAll('[data-msg-chat]').forEach((node) => {
          if (node.dataset.msgKey === scope) node.querySelector('.msg-chat-badge')?.remove();
        });
        return changed;
      };
      const markMsgRead = async (chatId = msgState.chatId, force = false, chatType = msgState.chatType, appid = msgState.selectedAppid) => {
        const id = String(chatId || '');
        appid = String(appid || '').trim();
        if (!id || !appid || appid !== msgState.selectedAppid || !['group','user'].includes(chatType)) return;
        const scope = msgScopeKey(chatType, id, appid);
        rememberMsgRead(chatType, id, appid);
        const changed = clearMsgChatUnread(id, chatType, appid);
        if (!force && !changed) return;
        if (msgState.readInFlight.has(scope)) {
          msgReadAgain.add(scope);
          return;
        }
        const generation = msgState.scopeGeneration;
        const current = () => generation === msgState.scopeGeneration && appid === msgState.selectedAppid;
        msgState.readInFlight.add(scope);
        try {
          do {
            msgReadAgain.delete(scope);
            try {
              await api('message/read', {method:'POST', botAppid:appid, body:JSON.stringify({chat_id:id, chat_type:chatType, appid})});
              if (!current()) return;
              const override = msgReadOverrides.get(scope);
              if (override) override.throughRequest = msgState.chatListRequest;
            } catch (_) {
              if (!current()) return;
            }
          } while (msgReadAgain.has(scope));
        } finally {
          if (current()) { msgState.readInFlight.delete(scope); msgReadAgain.delete(scope); }
        }
      };
      const getLocalAdminGroups = () => {
        try { return new Set(JSON.parse(localStorage.getItem('mantou_bot_admin_groups:' + msgState.selectedAppid) || '[]')); }
        catch (_) { return new Set(); }
      };
      const saveLocalAdminGroups = (set) => {
        try { localStorage.setItem('mantou_bot_admin_groups:' + msgState.selectedAppid, JSON.stringify(Array.from(set))); }
        catch (_) {}
      };
      // 远端权限和禁言先返回快照；当前群有限补查不占用聊天首屏请求。
      const msgGroupSnapshotTasks = {roles:null, mutes:null};
      const msgGroupSnapshotTarget = () => {
        if (msgState.chatType !== 'group' || !msgState.chatId) return null;
        const chatId = String(msgState.chatId);
        const appid = String(msgState.chatAppid || msgState.selectedAppid || '').trim();
        if (!appid) return null;
        const chat = msgChatIndex.get(msgScopeKey('group', chatId, appid));
        return {chat_id:chatId, chat_type:'group', appid:String(chat?.appid || appid).trim()};
      };
      const msgGroupSnapshotScope = (target) => JSON.stringify([target?.chat_id || '', target?.chat_type || '', target?.appid || '']);
      const msgGroupSnapshotVisible = () => !$('page-messages')?.hidden && document.visibilityState !== 'hidden';
      const stopMsgGroupSnapshots = () => {
        Object.keys(msgGroupSnapshotTasks).forEach((kind) => {
          const task = msgGroupSnapshotTasks[kind];
          msgGroupSnapshotTasks[kind] = null;
          if (task?.timer || task?.controller) {
            if (kind === 'roles') msgState.lastRolesAt = 0;
            else msgState.muteRequestAt = 0;
          }
          if (task?.timer) clearTimeout(task.timer);
          if (task?.controller) task.controller.abort();
        });
      };
      const msgGroupSnapshotMatches = (data, target) => String(data?.chat_id || '') === target.chat_id
        && String(data?.chat_type || '') === target.chat_type
        && (!target.appid || String(data?.appid || '') === target.appid);
      const requestMsgGroupSnapshot = (kind, target, apply, force = false, retryTask = null) => {
        if (!target || !msgGroupSnapshotVisible() || msgGroupSnapshotScope(msgGroupSnapshotTarget()) !== msgGroupSnapshotScope(target)) return Promise.resolve(null);
        let task = msgGroupSnapshotTasks[kind];
        if (retryTask && task !== retryTask) return Promise.resolve(null);
        if (!retryTask && task?.scope === msgGroupSnapshotScope(target) && task.promise) {
          if (force) task.forceAfter = true;
          return task.promise;
        }
        if (!retryTask && !force && task?.scope === msgGroupSnapshotScope(target) && task.timer) return Promise.resolve(null);
        if (!retryTask) {
          if (task?.timer) clearTimeout(task.timer);
          if (task?.controller) task.controller.abort();
          task = {target, scope:msgGroupSnapshotScope(target), attempts:0, promise:null, timer:null, controller:null, forceAfter:false};
          msgGroupSnapshotTasks[kind] = task;
        }
        const isCurrent = () => msgGroupSnapshotTasks[kind] === task && msgGroupSnapshotVisible()
          && msgGroupSnapshotScope(msgGroupSnapshotTarget()) === task.scope;
        const controller = new AbortController();
        task.controller = controller;
        const timeout = setTimeout(() => controller.abort(), 10000);
        const promise = (async () => {
          try {
            const path = kind === 'roles' ? 'message/group-roles' : 'message/group-member/mutes';
            const data = await api(path, {method:'POST', signal:controller.signal, body:JSON.stringify({...target, ...(force ? {force:true} : {})})});
            if (!isCurrent() || !msgGroupSnapshotMatches(data, target)) return null;
            // pending 表示尚无权威结果；空成员数组不能覆盖已经显示的禁言。
            if (kind === 'mutes' || (!data.pending && data.has_data !== false)) apply(data);
            if (data.pending || data.refreshing) {
              const retryDelays = [1000, 1000, 2000, 3000, 5000, 5000];
              if (task.attempts < retryDelays.length) {
                const delay = Math.max(retryDelays[task.attempts], Math.min(5000, Number(data.retry_after_ms) || 1000));
                task.attempts += 1;
                task.timer = setTimeout(() => {
                  task.timer = null;
                  if (isCurrent()) void requestMsgGroupSnapshot(kind, target, apply, false, task);
                }, delay);
              } else {
                // 有限补查覆盖慢请求；队列更久时交还常规轮询，不无限追加定时器。
                if (kind === 'roles') msgState.lastRolesAt = 0;
                else { msgState.muteRequestAt = Date.now(); apply({...data, pending:false, refreshing:false, stale:Boolean(data.has_data)}); }
              }
            }
            return data;
          } catch (error) {
            if (isCurrent()) {
              if (kind === 'roles' && error.name !== 'AbortError') msgState.adminScanFailures.set(target.chat_id, Date.now());
              else if (kind === 'mutes') apply({...target, has_data:false, pending:false, refreshing:false, available:false, status:'unavailable'});
            }
            return null;
          } finally {
            clearTimeout(timeout);
            if (task.promise === promise) { task.promise = null; task.controller = null; }
            if (task.forceAfter && isCurrent()) {
              task.forceAfter = false;
              if (task.timer) clearTimeout(task.timer);
              task.timer = null;
              void requestMsgGroupSnapshot(kind, target, apply, true);
            }
          }
        })();
        task.promise = promise;
        return promise;
      };
      const msgRoleRetryMs = 5 * 60 * 1000;
      const msgMembershipRefreshMs = 30 * 60 * 1000;
      let autoScanAdminRunning = false;
      let autoScanAdminTimer = null;
      const scheduleAutoScanAdminGroups = (delay = 2500) => {
        if (autoScanAdminTimer) clearTimeout(autoScanAdminTimer);
        autoScanAdminTimer = setTimeout(() => {
          autoScanAdminTimer = null;
          void autoScanAdminGroups();
        }, delay);
      };
      const autoScanAdminGroups = async () => {
        if (autoScanAdminRunning || !msgGroupSnapshotVisible()) return;
        autoScanAdminRunning = true;
        const scanAppid = msgState.selectedAppid;
        let group;
        try {
          const now = Date.now();
          group = msgState.chats.find((c) => {
            const id = String(c.chat_id || '');
            const failedAt = Number(msgState.adminScanFailures.get(id) || 0);
            const retryDue = failedAt > 0 && now - failedAt >= msgRoleRetryMs;
            const checkedAt = Number(msgState.adminCheckedAt.get(id) || Number(c.membership_checked_at || 0) * 1000);
            const membershipDue = !checkedAt || now - checkedAt >= msgMembershipRefreshMs;
            const scanAllowed = failedAt > 0
              ? retryDue
              : (membershipDue || !msgState.adminByChat.has(id) || !msgState.adminScanAttempted.has(id));
            return c.chat_type === 'group' && id
              && c.membership_status !== 'removed' && c.in_group !== false
              && !(msgState.chatType === 'group' && String(msgState.chatId) === id)
              && scanAllowed;
          });
          if (!group) return;
          let membershipChanged = false;
          const chatId = String(group.chat_id || '');
          msgState.adminScanAttempted.add(chatId);
          msgState.adminCheckedAt.set(chatId, Date.now());
          const scanRoleToken = Number(msgState.adminRequestToken || 0);
          try {
            const target = {chat_id:chatId, chat_type:'group', appid:String(group.appid || '').trim()};
            const res = await api('message/group-roles', {method:'POST', body:JSON.stringify(target)});
            if (scanAppid !== msgState.selectedAppid || !msgGroupSnapshotVisible() || !msgGroupSnapshotMatches(res, target)) return;
            if (res.pending || res.has_data === false) return;
            const previousMembership = readMsgGroupState(group);
            const membership = syncMsgGroupState(chatId, res, target.appid);
            if ((readMsgGroupState(res)?.membership_revision || 0) < membership.membership_revision) return;
            const viewing = scanRoleToken === Number(msgState.adminRequestToken || 0) && msgMatchesCurrent('group', chatId, target.appid);
            const isAdmin = syncMsgGroupRole(chatId, target.appid, membership, group, viewing);
            if (membership.membership_status === 'removed') {
              membershipChanged = true;
              if (viewing) updateMsgHead({chat_name:group.nickname || chatId, group_info:membership});
            } else if (membership.membership_status === 'active') {
              if (isAdmin === null) throw new Error('群角色结果不完整');
              if (previousMembership?.membership_status !== 'active') membershipChanged = true;
              const btn = document.querySelector(`[data-msg-chat="${CSS.escape(chatId)}"] .msg-chat-top strong`);
              if (btn) btn.classList.toggle('admin', isAdmin);
            }
          } catch (_) {
            // 接口短暂失败时保留旧颜色，冷却后允许再次尝试，避免永久停留在黑色。
            if (scanAppid === msgState.selectedAppid) msgState.adminScanFailures.set(chatId, Date.now());
          }
          await new Promise((r) => setTimeout(r, 1000));
          if (membershipChanged && scanAppid === msgState.selectedAppid) scheduleMsgChatRender(msgChatKey(group));
        } finally {
          autoScanAdminRunning = false;
          if ((group || scanAppid !== msgState.selectedAppid) && msgGroupSnapshotVisible()) scheduleAutoScanAdminGroups(10000);
        }
      };
      const getMsgChatRowHeight = (node) => {
        const value = Number.parseFloat(window.getComputedStyle(node).getPropertyValue('--msg-chat-row-height'));
        return Number.isFinite(value) && value > 0 ? value : 52;
      };
      const msgChatAvatarObserver = typeof IntersectionObserver === 'function'
        ? new IntersectionObserver((entries, observer) => {
          for (const entry of entries) {
            const image = entry.target;
            if (!entry.isIntersecting || !image.isConnected || image.hasAttribute('src')
              || image.closest('[data-msg-appid]')?.dataset.msgAppid !== msgState.selectedAppid) continue;
            observer.unobserve(image);
            image.loading = 'eager';
            image.src = image.dataset.avatarListSrc;
          }
        }, {root:$('msg-chats'), rootMargin:'96px 0px'})
        : null;
      const renderMsgChatRow = (chat, height) => {
        const placement = `position:absolute;left:0;right:0;height:${height}px;`;
        const typeTag = chat.chat_type === 'user' ? '<span class="msg-chat-type">私聊</span>' : '<span class="msg-chat-type">群聊</span>';
        const viewing = msgMatchesCurrent(chat.chat_type, chat.chat_id, chat.appid);
        const removed = msgChatIsRemoved(chat);
        const viewingAtBottom = viewing && !msgState.recalledOnly && !$('page-messages')?.hidden && msgState.pendingNewMessages === 0 && msgBodyNearBottom($('msg-body'));
        const unread = viewingAtBottom ? 0 : Number(chat.unread || 0);
        if (viewingAtBottom && Number(chat.unread || 0) > 0) queueMicrotask(() => markMsgRead(chat.chat_id, false, chat.chat_type, chat.appid));
        const removedText = removed ? msgChatRemovedText(chat) : '';
        let preview = removed ? removedText : (chatListPreview(chat) || '（无文本内容）');
        if (msgState.search) {
          if (msgSearchMatches(chat.chat_id)) preview = `${chat.chat_type === 'group' ? '群 ID' : '用户 ID'}：${chat.chat_id}`;
          else if (chat.chat_type === 'group' && msgSearchMatches(chat.group_qq)) preview = `群号：${chat.group_qq}`;
        }
        return `<button type="button" class="msg-chat ${chat.pinned ? 'pinned' : ''} ${viewing ? 'active' : ''}${removed ? ' removed' : ''}" style="${placement}" aria-current="${viewing}" data-msg-chat="${esc(chat.chat_id)}" data-msg-type="${esc(chat.chat_type)}" data-msg-appid="${esc(chat.appid)}" data-msg-key="${esc(msgChatKey(chat))}" data-msg-list-render-key="chat:${esc(msgChatKey(chat))}" data-msg-pinned="${chat.pinned ? '1' : '0'}" data-msg-removed="${removed ? '1' : '0'}" title="${esc([chat.nickname || chat.chat_id, removed ? removedText : (chat.pinned ? '已置顶' : '')].filter(Boolean).join(' · '))}">
          <span class="msg-chat-avatar" aria-hidden="true">${msgChatAvatarHtml(chat, Boolean(msgChatAvatarObserver))}</span>
          <span class="msg-chat-main"><span class="msg-chat-top"><strong class="${chat.is_admin ? 'admin' : ''}">${esc(chat.nickname || chat.chat_id)}</strong>${typeTag}<small>${esc(fmtChatTime(chat.last_time))}</small></span>
          <span class="msg-chat-sub-row"><span class="msg-chat-sub"${msgState.search ? ` title="${esc(preview)}"` : ''}>${esc(preview)}</span>${unread > 0 ? `<span class="msg-chat-badge">${unread}</span>` : ''}</span>
          <span class="msg-chat-meta">${chat.chat_type === 'group' ? `群消息 ${chat.msg_count} 条` : `私聊消息 ${chat.msg_count} 条`}${chat.remark ? ' · 已备注' : ''}</span></span>
        </button>`;
      };
      const renderMsgChatVirtualWindow = () => {
        const node = $('msg-chats');
        const rows = msgState.chatListRows;
        if (!node || !rows.length) return;
        const rowHeight = msgState.chatListRowHeight;
        const viewport = Math.max(0, node.clientHeight);
        if (!viewport) return;
        const paddingTop = Number.parseFloat(window.getComputedStyle(node).paddingTop) || 0;
        const scrollTop = Math.max(0, node.scrollTop - paddingTop);
        // 平铺列表的行高统一，直接算可视区，无需为每条会话建立偏移表。
        const overscan = Math.max(8, Math.ceil(viewport / rowHeight));
        const firstVisible = Math.min(rows.length - 1, Math.floor(scrollTop / rowHeight));
        const lastVisible = Math.min(rows.length, Math.ceil((scrollTop + viewport) / rowHeight) + 1);
        const margin = Math.floor(overscan / 2);
        if (msgState.chatListWindowStart >= 0
          && msgState.chatListWindowStart <= Math.max(0, firstVisible - margin)
          && msgState.chatListWindowEnd >= Math.min(rows.length, lastVisible + margin)) return;
        const start = Math.max(0, firstVisible - overscan);
        const end = Math.min(rows.length, Math.max(start + 1, lastVisible + overscan));
        if (start === msgState.chatListWindowStart && end === msgState.chatListWindowEnd) return;
        let track = node.firstElementChild;
        if (!track || !track.classList.contains('msg-chat-list-track')) {
          track = document.createElement('div');
          track.className = 'msg-chat-list-track';
          node.replaceChildren(track);
        }
        const trackHeight = `${rows.length * rowHeight}px`;
        if (track.style.height !== trackHeight) track.style.height = trackHeight;
        const visibleRows = rows.slice(start, end).map((chat, index) => ({
          key:msgChatKey(chat), html:renderMsgChatRow(chat, rowHeight), top:`${(start + index) * rowHeight}px`,
        }));
        const changed = reconcileMsgRows(track, visibleRows);
        if (msgChatAvatarObserver && changed.length) {
          msgChatAvatarObserver.disconnect();
          track.querySelectorAll('img[data-avatar-list-src]:not([src])')
            .forEach((image) => msgChatAvatarObserver.observe(image));
        }
        msgState.chatListWindowStart = start;
        msgState.chatListWindowEnd = end;
      };
      // 与全量稳定排序一致。同一秒、同一置顶状态下，已有行保持原先的先后，新行排在其后。
      const placeMsgChat = (rows, previous, next, include = true) => {
        const index = previous ? rows.indexOf(previous) : -1;
        if (include && index >= 0 && !compareMsgChats(previous, next)) {
          rows[index] = next;
          return;
        }
        if (index >= 0) rows.splice(index, 1);
        if (!include) return;
        let low = 0, high = rows.length;
        while (low < high) {
          const middle = (low + high) >>> 1;
          const delta = compareMsgChats(rows[middle], next);
          if (delta < 0 || (!delta && (index === -1 || middle < index))) low = middle + 1;
          else high = middle;
        }
        rows.splice(low, 0, next);
      };
      const applyMsgChatChanges = (updates) => {
        const chats = msgState.chats;
        if (updates.size === 1) {
          const [key, next] = updates.entries().next().value;
          const previous = msgChatIndex.get(key);
          placeMsgChat(chats, previous, next);
          msgChatIndex.set(key, next);
          const visible = msgChatMatchesView(next);
          // 旧行重新进入筛选结果时，使用完整列表的同秒排序。
          if (previous && visible && !msgState.chatListRows.includes(previous)) return null;
          placeMsgChat(msgState.chatListRows, previous, next, visible);
          return msgState.chatListRows;
        }
        // 批量推送只更新有变化的对象，一次稳定排序，避免为每条消息移动数组。
        for (const [key, next] of updates) {
          const previous = msgChatIndex.get(key);
          if (previous) Object.assign(previous, next);
          else { chats.push(next); msgChatIndex.set(key, next); }
        }
        chats.sort(compareMsgChats);
        return null;
      };
      const dropMsgListBase = () => {
        msgState.chatListTag = '';
        msgState.chatListBase = null;
      };
      const expandMsgChatDelta = (data, tag) => {
        // 只引用上次真正渲染过的原始快照。界面上的已读、置顶和实时覆盖不参与编号。
        const base = msgState.chatListBase;
        if (!tag || !base || msgState.chatListTag !== tag || data.base_tag !== tag
          || !msgInSelectedBot(data) || !/^[0-9a-f]{64}$/.test(data.snapshot_tag)
          || data.has_more || data.total !== data.chat_delta.length) return null;
        const chats = [], seen = new Set();
        for (const part of data.chat_delta) {
          const chat = Number.isSafeInteger(part) && part >= 0 ? base[part] : part;
          if (!msgInSelectedBot(chat) || !chat.chat_id || !['user','group'].includes(chat.chat_type)) return null;
          const key = msgChatKey(chat);
          if (seen.has(key)) return null;
          seen.add(key);
          chats.push(chat);
        }
        return {...data, chats};
      };
      const updateMsgChatSnapshot = (data) => {
        if (data._server_snapshot) {
          msgState.chatListComplete = !data.has_more && !(Number(data.total) > data.chats.length);
          if (msgState.chatListComplete) msgState.chatListFailed = false;
        }
        const changes = data._incremental ? pendingMsgChatKeys : null;
        const source = changes ? Array.from(changes, (key) => msgChatIndex.get(key)).filter(Boolean) : data.chats;
        const updates = mergeMsgRealtimeChats(source, {
          serverSnapshot:Boolean(data._server_snapshot), snapshotId:data._snapshot_id, changes,
        });
        pendingMsgChatKeys.clear();
        let localAdmins;
        let adminsChanged = false;
        const knownChatIds = changes ? null : new Set();
        for (const c of updates.values()) {
          const id = String(c.chat_id || '');
          knownChatIds?.add(id);
          if (c.chat_type !== 'group') continue;
          if (msgState.adminByChat.has(id)) c.is_admin = Boolean(msgState.adminByChat.get(id));
          else {
            localAdmins ??= getLocalAdminGroups();
            if (!c.is_admin && !localAdmins.has(id)) continue;
            c.is_admin = true;
            if (!localAdmins.has(id)) { localAdmins.add(id); adminsChanged = true; }
            msgState.adminByChat.set(id, true);
          }
        }
        if (adminsChanged) saveLocalAdminGroups(localAdmins);
        let rows = null;
        if (changes) rows = applyMsgChatChanges(updates);
        else {
          msgChatIndex = updates;
          msgState.chats = Array.from(updates.values()).sort(compareMsgChats);
          // 只有已提交到当前机器人页面的完整快照才可用于下一次校准。
          msgState.chatListTag = data._server_snapshot && msgState.chatListComplete && /^[0-9a-f]{64}$/.test(data.snapshot_tag)
            ? data.snapshot_tag : '';
          msgState.chatListBase = msgState.chatListTag ? data.chats : null;
          [msgState.adminByChat, msgState.adminScanAttempted, msgState.adminScanFailures, msgState.adminCheckedAt]
            .forEach((map) => map.forEach((_value, key) => { if (!knownChatIds.has(String(key))) map.delete(key); }));
        }
        if (sweepMsgChatOverlays(!changes)) dropMsgListBase();
        if (msgState.chatId && (!changes || (!msgState.realtimeMessageTimer
            && updates.has(msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid))))) {
          updateMsgHead({});
          if (syncMsgMentionPreview()) rerenderMsgRoleTags();
        }
        return rows;
      };
      const renderMsgChats = (data = null) => {
        const node = $('msg-chats');
        if (!node || (data?.appid && !msgInSelectedBot(data))) return;
        if (data?._snapshot_id && data._snapshot_id !== msgState.chatListRequest) return;
        if (data && (msgState.chatListScrollActive || msgState.chatListPointerActive)) {
          // 指针释放后再把实时增量合到最新快照，避免旧的局部列表顶掉刚补齐的全量数据。
          if (data._server_snapshot || !msgState.chatListPendingData?._server_snapshot) msgState.chatListPendingData = data;
          return;
        }
        const forceListTop = !msgState.chatListServerLoaded || msgState.chatListTopPending || !msgState.chatListRendered;
        const previousTop = node.scrollTop;
        const wasAtListTop = previousTop <= 8;
        const listContentTop = () => {
          const style = window.getComputedStyle(node);
          return node.getBoundingClientRect().top + node.clientTop + (Number.parseFloat(style.paddingTop) || 0);
        };
        let anchorChatId = '';
        let anchorOffset = 0;
        if (!forceListTop && !wasAtListTop) {
          const contentTop = listContentTop();
          const anchor = Array.from(node.querySelectorAll('[data-msg-chat]'))
            .find((item) => item.getBoundingClientRect().bottom > contentTop);
          if (anchor) {
            anchorChatId = String(anchor.dataset.msgKey || '');
            anchorOffset = anchor.getBoundingClientRect().top - contentTop;
          }
        }
        const restoreListScroll = () => {
          if (forceListTop || wasAtListTop) {
            if (previousTop || forceListTop) node.scrollTop = 0;
            return;
          }
          if (anchorChatId) {
            const anchor = Array.from(node.querySelectorAll('[data-msg-chat]'))
              .find((item) => String(item.dataset.msgKey || '') === anchorChatId);
            if (anchor) {
              node.scrollTop += anchor.getBoundingClientRect().top - listContentTop() - anchorOffset;
              return;
            }
          }
          const maxTop = Math.max(0, node.scrollHeight - node.clientHeight);
          node.scrollTop = Math.min(previousTop, maxTop);
        };
        const settleListScroll = () => {
          const stillCurrent = () => generation === msgListRenderGeneration && !$('page-messages')?.hidden;
          if (wasAtListTop && !forceListTop && !previousTop) return;
          restoreListScroll();
          renderMsgChatVirtualWindow();
          if (typeof requestAnimationFrame === 'function') {
            requestAnimationFrame(() => {
              if (!stillCurrent()) return;
              restoreListScroll();
              renderMsgChatVirtualWindow();
              if (forceListTop && msgState.chatListServerLoaded) {
                requestAnimationFrame(() => {
                  if (!stillCurrent()) return;
                  restoreListScroll();
                  renderMsgChatVirtualWindow();
                  msgState.chatListTopPending = false;
                });
              }
            });
          } else if (forceListTop && msgState.chatListServerLoaded) {
            setTimeout(() => {
              if (!stillCurrent()) return;
              restoreListScroll();
              renderMsgChatVirtualWindow();
              msgState.chatListTopPending = false;
            }, 0);
          }
        };
        const rowHeight = data?._incremental && msgState.chatListRendered ? msgState.chatListRowHeight : getMsgChatRowHeight(node);
        const generation = ++msgListRenderGeneration;
        const refreshedRows = data && updateMsgChatSnapshot(data);
        const chats = msgState.chats;
        const visibleChats = refreshedRows || chats.filter(msgChatMatchesView);
        msgState.chatListRendered = true;
        if (!visibleChats.length) {
          msgChatAvatarObserver?.disconnect();
          msgState.chatListRows = [];
          msgState.chatListWindowStart = -1;
          msgState.chatListWindowEnd = -1;
          const removedOnly = msgState.filter === 'removed';
          const incomplete = !msgState.chatListComplete && (msgState.search || msgState.filter !== 'all');
          let hint = msgState.search ? '没有匹配的会话' : removedOnly ? '暂无已移除会话'
            : chats.length ? '暂无可显示的会话' : '暂无消息会话，机器人收到消息后会出现在这里';
          if (incomplete) hint = msgState.chatListFailed ? '部分会话加载失败'
            : msgState.search ? '正在搜索全部会话…' : '正在加载会话…';
          node.innerHTML = `<div class="msg-empty" role="status">${hint}</div>`;
          if (incomplete && msgState.chatListFailed) addMsgChatsRetry(node);
          settleListScroll();
          return;
        }
        msgState.chatListRowHeight = rowHeight;
        msgState.chatListRows = visibleChats;
        msgState.chatListWindowStart = -1;
        msgState.chatListWindowEnd = -1;
        if (forceListTop && previousTop) node.scrollTop = 0;
        if (!forceListTop && !wasAtListTop && anchorChatId) {
          const anchorIndex = visibleChats.indexOf(msgChatIndex.get(anchorChatId));
          if (anchorIndex >= 0) node.scrollTop = Math.max(0, anchorIndex * rowHeight - anchorOffset);
        }
        renderMsgChatVirtualWindow();
        settleListScroll();
        if (data) scheduleAutoScanAdminGroups();
        if (node.dataset.msgDelegated !== '1') {
          node.dataset.msgDelegated = '1';
          const chatRowFor = (event) => {
            const row = event.target.closest?.('[data-msg-chat]');
            return row && node.contains(row) ? row : null;
          };
          node.addEventListener('pointerover', (event) => {
            const row = chatRowFor(event);
            if (row && event.pointerType !== 'touch' && event.relatedTarget?.closest?.('[data-msg-chat]') !== row) {
              queueMsgOpeningPrefetch(row);
            }
          }, {passive:true});
          node.addEventListener('pointerout', (event) => {
            const row = chatRowFor(event);
            if (row && event.relatedTarget?.closest?.('[data-msg-chat]') !== row) stopMsgOpeningIntent(row);
          }, {passive:true});
          node.addEventListener('focusin', (event) => {
            const row = chatRowFor(event);
            if (row) queueMsgOpeningPrefetch(row);
          });
          node.addEventListener('pointerdown', (event) => {
            const row = chatRowFor(event);
            // 鼠标主键按下就读首屏，触摸仍等待停留，避免滑动列表时发起请求。
            if (row && event.isPrimary && event.button === 0) queueMsgOpeningPrefetch(row, event.pointerType !== 'touch');
          }, {passive:true});
          node.addEventListener('pointercancel', () => stopMsgOpeningIntent(), {passive:true});
          node.addEventListener('contextmenu', (e) => {
            const el = e.target.closest?.('[data-msg-chat]');
            if (!el || !node.contains(el)) return;
            e.preventDefault();
            e.stopPropagation();
            const chatId = el.dataset.msgChat; const chatType = el.dataset.msgType; const appid = el.dataset.msgAppid; const pinned = el.dataset.msgPinned === '1';
            const menuGeneration = String((Number(node.dataset.msgContextGeneration) || 0) + 1);
            node.dataset.msgContextGeneration = menuGeneration;
            const menuScopeGeneration = msgState.scopeGeneration;
            const menuContext = msgQuoteJumpScope();
            const items = [];
            items.push({label: pinned ? '取消置顶' : '置顶', action: async () => {
              try { const result = await api('message/pin', {method:'POST', body:JSON.stringify({chat_id:chatId, chat_type:chatType, appid, pinned:!pinned})}); toast(result.pinned ? '已置顶' : '已取消置顶'); await loadMsgChats(true); }
              catch (error) { toast(error.message || '操作失败'); }
            }});
            if (chatType === 'group') items.push({label:'刷新群信息', action:() => { api('message/group-info/refresh', {method:'POST', body:JSON.stringify({chat_id:chatId, chat_type:chatType, appid})}).then((data) => { applyMsgGroupInfo({...data, chat_id:chatId}); toast('已刷新'); loadMsgChats(true); }).catch((error) => toast(error.message || '刷新失败')); }});
            items.push({sep:true}, {label:'删除会话及记录', danger:true, action:() => {
              if (activeView !== 'messages' || node.dataset.msgContextGeneration !== menuGeneration
                || menuScopeGeneration !== msgState.scopeGeneration || menuContext !== msgQuoteJumpScope()
                || appid !== consoleAppid || appid !== msgState.selectedAppid) return;
              const chat = msgChatIndex.get(msgScopeKey(chatType, chatId, appid));
              if (!chat) return;
              if (!msgMatchesCurrent(chatType, chatId, appid)) {
                selectMsgChat(chat);
                if (!msgMatchesCurrent(chatType, chatId, appid)) return;
                void loadMsgHistory(false, false, false, true);
              }
              openMsgClear({chatOnly:true});
            }});
            if (items.length) showMsgCtx(e.clientX, e.clientY, items);
          });
          node.addEventListener('click', (e) => {
            const el = e.target.closest?.('[data-msg-chat]');
            if (!el || !node.contains(el)) return;
            if (msgState.multi) exitMultiMode();
            const chatId = String(el.dataset.msgChat || '');
            const chatType = String(el.dataset.msgType || 'group');
            if (msgMatchesCurrent(chatType, chatId, el.dataset.msgAppid)) {
              setMsgMobileChatOpen(true);
              scrollMsgToBottom('auto');
              return;
            }
            if (groupSettingsState.mutating) return toast('正在更新本群设置，请稍候再切换');
            const chat = msgChatIndex.get(msgScopeKey(chatType, chatId, el.dataset.msgAppid)) || {
              chat_id: chatId,
              chat_type: chatType, appid:el.dataset.msgAppid,
              nickname: chatId,
            };
            selectMsgChat(chat);
            void loadMsgHistory(false, false, false, true);
            markMsgRead(chatId, true, chatType, el.dataset.msgAppid);
          });
        }
      };
      const selectMsgChat = (chat) => {
        hideMsgCtx();
        closeMsgHeadMenu(); closeAdminPopover();
        closeComposerMentionPicker();
        const chatId = String(chat?.chat_id || '').trim();
        if (!chatId) return;
        const chatType = String(chat?.chat_type || 'group');
        if (!msgInSelectedBot(chat)) return;
        if (groupSettingsState.mutating && (msgState.chatId !== chatId || msgState.chatType !== chatType)) return toast('正在更新本群设置，请稍候再切换');
        setMsgModal('msg-kick-modal', false, false);
        if (msgState.chatId !== chatId || msgState.chatType !== chatType) { closeGroupSettings(); setMsgModal('msg-clear-modal', false); }
        cancelMsgQuoteJump(true);
        setMsgMobileChatOpen(true);
        msgState.chatRemoved = msgChatIsRemoved(chat);
        const localAdmins = getLocalAdminGroups();
        const cachedAdmin = msgState.adminByChat.has(chatId)
          ? Boolean(msgState.adminByChat.get(chatId))
          : Boolean(chat?.is_admin || localAdmins.has(chatId));
        if (cachedAdmin && !msgState.adminByChat.has(chatId)) msgState.adminByChat.set(chatId, true);
        const sameChat = msgMatchesCurrent(chatType, chatId, chat.appid);
        if (!sameChat) setMsgModal('msg-link-modal', false, false);
        msgMemberScopeGeneration += 1;
        // 每次点选会话都重新执行首屏定位，同一会话也不能沿用旧滚动位置。
        msgState.initialScrollChatId = chatId;
        msgState.bottomFollowPaused = false;
        stopMsgGroupSnapshots();
        if (!sameChat) {
          cancelMsgRealtimeMessageRender();
          msgState.panSelectionSaving = false;
          msgState.panSelectionLoading = false;
          msgState.panSelectionData = null;
          msgState.panSelectionRequest = Number(msgState.panSelectionRequest || 0) + 1;
          msgState.mutes = new Map();
          msgState.muteRequestAt = 0;
        }
        // 切换会话时立即失效旧的管理员请求，避免旧群响应把当前群标成红色。
        msgState.adminRequestToken = Number(msgState.adminRequestToken || 0) + 1;
        // 选中会话时立刻使旧历史请求失效，避免迟到响应覆盖新会话。
        // 最新消息与“加载更早消息”使用独立请求，轮询不能取消用户的上翻页。
        if (msgState.historyAbort) {
          msgState.historyAbort.abort();
          msgState.historyAbort = null;
        }
        if (msgState.historyOlderAbort) {
          msgState.historyOlderAbort.abort();
          msgState.historyOlderAbort = null;
        }
        msgState.historyRequest = Number(msgState.historyRequest || 0) + 1;
        msgState.historyOlderRequest = Number(msgState.historyOlderRequest || 0) + 1;
        discardMsgHistoryPrefetch();
        msgState.historyOlderLoading = false;
        msgState.historyScrollTop = 0;
        msgState.chatId = chatId;
        msgState.chatType = chatType;
        msgState.chatAppid = String(chat?.appid || '').trim();
        msgState.recalledOnly = false;
        syncMsgRecallFilter();
        msgState.botIsAdmin = cachedAdmin;
        msgState.botRole = '';
        msgState.profiles = {};
        msgRosterMentions.clear(); msgLatestMentionProfiles = null;
        msgState.historyData = null;
        clearMsgQuote();
        msgState.messages = [];
        msgState.renderedChatId = '';
        msgState.messageRenderSignature = null;
        clearMsgNewMessages();
        // 先更新右侧会话头和蓝色消息区域的加载占位，历史请求异步完成后再替换内容。
        updateMsgHead({
          chat_name: chat.remark || chat.group_name || chat.nickname || chatId,
          group_info: {member_num: chat.member_num || chat.group_member_num || 0},
        });
        $('msg-composer').hidden = msgState.chatRemoved;
        const body = $('msg-body');
        if (body) {
          // 新会话开始前终止旧会话的定位循环，防止旧循环提前取消新会话的隐藏状态。
          cancelMsgBottomPosition(body, true);
          body.classList.remove('msg-positioning');
          body.innerHTML = '<div class="msg-loading" role="status" aria-label="正在加载消息"><span></span><span></span><span></span></div>';
          body.scrollTop = 0;
          const cachedHistory = msgState.historyCache.get(msgScopeKey(chatType, chatId, chat.appid));
          if (cachedHistory?.messages?.length) {
            const messages = cachedHistory.messages.filter((message) =>
              String(message?.appid || '').trim() === msgState.chatAppid
              && !msgIsKnownCleared(message, chatType, chatId, msgState.chatAppid));
            msgState.messages = dedupeMsgMessages(messages.slice(-msgHistoryInitialPageSize));
            // 缓存只作为首屏预览，服务端最新页返回后替换旧快照。
            if (msgState.messages.length) renderMsgMessages({
              ...cachedHistory, messages:msgState.messages,
              has_more:Boolean(cachedHistory.has_more) || messages.length > msgHistoryInitialPageSize,
            }, {toBottom:true});
          }
        }
        const key = msgChatKey(chat);
        $('msg-chats')?.querySelectorAll('[data-msg-chat]').forEach((node) => {
          const current = node.dataset.msgKey === key;
          if (node.classList.contains('active') === current) return;
          node.classList.toggle('active', current);
          node.setAttribute('aria-current', String(current));
        });
        if (msgState.chatType !== 'group') {
          msgState.panSelectionData = null;
          msgState.panSelectionRequest = Number(msgState.panSelectionRequest || 0) + 1;
        }
        updateMsgPanSelector();
        if (chatType === 'user') queueMicrotask(() => maybeRefreshMsgPrivateProfile(chat));
      };
      $('msg-lightbox-close')?.addEventListener('click', () => closeMsgLightbox());
      $('msg-lightbox')?.addEventListener('click', (e) => { if (e.target === $('msg-lightbox') || e.target === $('msg-lightbox-img')) closeMsgLightbox(); });
      $('msg-mobile-back')?.addEventListener('click', () => {
        releaseMsgBottomFollow($('msg-body'));
        setMsgMobileChatOpen(false);
      });
      const addMsgChatsRetry = (node) => {
        const retry = document.createElement('button');
        retry.type = 'button'; retry.className = 'msg-load-retry'; retry.textContent = '重新加载';
        retry.dataset.msgChatsRetry = '';
        retry.addEventListener('click', () => {
          retry.disabled = true;
          retry.textContent = '正在加载…';
          void loadMsgChats(true);
        });
        const empty = node.querySelector('.msg-empty');
        empty.classList.add('msg-load-error');
        empty.append(retry);
      };
      // 只在即将进入消息页时预取列表首页，不预读任何会话正文。
      const msgFirstListSize = 50;
      const msgListParams = (appid) => ({appid, filter:'snapshot', page:1});
      let msgListIntent = null;
      const dropMsgListIntent = () => {
        clearTimeout(msgListIntent?.timer);
        msgListIntent?.controller.abort();
        msgListIntent = null;
      };
      const prepareMsgList = (immediate) => {
        const appid = msgState.selectedAppid;
        if (!appid || appid !== consoleAppid || consoleEntering || activeView === 'messages'
            || msgState.chatListServerLoaded || msgState.chatListPromise || document.hidden
            || navigator.connection?.saveData || msgListIntent?.promise) return;
        dropMsgListIntent();
        const entry = msgListIntent = {appid, controller:new AbortController()};
        const start = () => {
          if (entry !== msgListIntent || appid !== consoleAppid || document.hidden) return;
          const body = JSON.stringify({...msgListParams(appid), page_size:msgFirstListSize});
          entry.promise = api('message/chats', {method:'POST', botAppid:appid, body, priority:'high', signal:entry.controller.signal});
          entry.promise.catch(() => {}); // 点击后沿用列表的超时、重试和错误处理。
          entry.timer = setTimeout(dropMsgListIntent, 2500);
        };
        if (immediate) start();
        else entry.timer = setTimeout(start, 100);
      };
      document.querySelectorAll('[data-view="messages"]').forEach((tab) => {
        tab.addEventListener('pointerenter', (e) => { if (e.pointerType === 'mouse') prepareMsgList(false); });
        tab.addEventListener('pointerdown', (e) => { if (e.isPrimary && e.button === 0) prepareMsgList(true); });
        tab.addEventListener('pointerleave', (e) => { if (e.pointerType === 'mouse') dropMsgListIntent(); });
        tab.addEventListener('pointercancel', dropMsgListIntent);
        tab.addEventListener('focus', () => { if (tab.matches(':focus-visible')) prepareMsgList(false); });
        tab.addEventListener('blur', dropMsgListIntent);
      });
      const loadMsgChats = (force = false) => {
        if (!msgState.selectedAppid) return loadBotProfile().then(() => msgState.selectedAppid ? loadMsgChats(force) : undefined);
        const params = msgListParams(msgState.selectedAppid);
        const paramsKey = JSON.stringify(params);
        if (!force && msgState.chatListPromise && msgState.chatListKey === paramsKey) return msgState.chatListPromise;
        const requestId = Number(msgState.chatListRequest || 0) + 1;
        msgState.chatListRequest = requestId;
        msgState.chatListFailed = false;
        if (msgState.chatListAbort) msgState.chatListAbort.abort();
        const controller = new AbortController();
        msgState.chatListAbort = controller;
        // 仍在滚动时保留合并中的实时更新，不能被新请求的空回执吞掉。
        if (msgState.chatListPendingData?._server_snapshot) {
          msgState.chatListPendingData = pendingMsgChatKeys.size ? {_incremental:true} : null;
        }
        const current = () => !controller.signal.aborted && requestId === msgState.chatListRequest
          && params.appid === msgState.selectedAppid;
        const fetchPage = async (size, tag) => {
          const body = JSON.stringify({...params, page_size:size, ...(tag ? {snapshot_tag:tag, accept_delta:Boolean(msgState.chatListBase)} : {})});
          for (let attempt = 0; current(); attempt++) {
            const entry = !attempt && size === msgFirstListSize && !force && msgListIntent?.appid === params.appid
              && msgListIntent.promise ? msgListIntent : null;
            if (entry) {
              clearTimeout(entry.timer);
              msgListIntent = null;
            } else dropMsgListIntent();
            const fetchController = entry?.controller || new AbortController();
            // Bridge 取消后仍可能等待原请求返回，超时也要能立即结束本次等待。
            let abort;
            const interrupted = new Promise((_, reject) => {
              abort = () => {
                reject(new DOMException('消息会话加载超时，请稍后重试', current() ? 'TimeoutError' : 'AbortError'));
                fetchController.abort();
              };
            });
            controller.signal.addEventListener('abort', abort, {once:true});
            const timeout = setTimeout(abort, 18000);
            try {
              return await Promise.race([
                // 全量列表可能有数千个会话，首屏和用户点开的聊天优先占用浏览器连接。
                entry?.promise || api('message/chats', {method:'POST', botAppid:params.appid, body,
                  priority:size ? 'high' : 'low', signal:fetchController.signal}),
                interrupted,
              ]);
            } catch (error) {
              if (!current()) return;
              if (attempt || !canRetryMsgHistory(error, error.name === 'TimeoutError')) throw error;
            } finally {
              clearTimeout(timeout);
              controller.signal.removeEventListener('abort', abort);
            }
            await new Promise((resolve) => setTimeout(resolve, 400));
          }
        };
        let requestPromise;
        requestPromise = (async () => {
          try {
            // 首屏和后续全量快照与输入解耦，返回时按最新关键词筛选。
            const initial = !msgState.chatListServerLoaded;
            for (const size of initial ? [msgFirstListSize, 0] : [0]) {
              if (!size && msgOpeningRead) {
                await msgOpeningRead.catch(() => {});
                if (!current()) return;
              }
              const tag = !size && !force && msgState.chatListComplete ? msgState.chatListTag : '';
              let data = await fetchPage(size, tag);
              if (!current()) return;
              if (Array.isArray(data?.chat_delta)) {
                data = expandMsgChatDelta(data, tag) || await fetchPage(0, '');
                if (!current()) return;
              }
              if (data?.unchanged && tag && tag === msgState.chatListTag && msgInSelectedBot(data)) {
                if (sweepMsgChatOverlays(true)) dropMsgListBase();
                if (msgState.chatListRows.length) scheduleAutoScanAdminGroups();
                msgLastListAt = Date.now();
                return data;
              }
              if (!Array.isArray(data?.chats)) throw new Error('消息会话列表格式无效');
              if (!msgState.chatListServerLoaded) {
                msgState.chatListServerLoaded = true;
                msgState.chatListTopPending = true;
              }
              renderMsgChats({...data, _server_snapshot:true, _snapshot_id:requestId});
              if (!size || !(data.has_more || Number(data.total) > data.chats.length)) {
                msgLastListAt = Date.now();
                return data;
              }
            }
          }
          catch (error) {
            if (!current() || error.name === 'AbortError') return;
            if (error.status === 401) { showAuthError(error); return; }
            msgState.chatListFailed = !msgState.chatListComplete;
            if (!msgState.chats.length) {
              const node = $('msg-chats');
              node.innerHTML = `<div class="msg-empty" role="status">${esc(error.message || '消息会话加载失败')}</div>`;
              addMsgChatsRetry(node);
            } else {
              if (msgState.chatListFailed && (msgState.search || msgState.filter !== 'all')) renderMsgChats();
              toast(error.message || '消息会话加载失败');
            }
          }
          finally {
            if (msgState.chatListAbort === controller) msgState.chatListAbort = null;
            if (msgState.chatListPromise === requestPromise) msgState.chatListPromise = null;
          }
        })();
        msgState.chatListKey = paramsKey;
        msgState.chatListPromise = requestPromise;
        return requestPromise;
      };
      let msgReconnectDelay = 3000;
      const closeMsgEvents = () => {
        msgReconnectDelay = 3000;
        dropMsgListIntent(); dropMsgOpeningPrefetch();
        discardMsgHistoryPrefetch();
        cancelMsgQuoteJump(true);
        stopMsgGroupSnapshots();
        cancelMsgBottomPosition($('msg-body'), true);
        msgState.initialScrollChatId = '';
        if (msgState.eventReconnect) { clearTimeout(msgState.eventReconnect); msgState.eventReconnect = null; }
        if (autoScanAdminTimer) { clearTimeout(autoScanAdminTimer); autoScanAdminTimer = null; }
        if (msgState.eventRefreshTimer) { clearTimeout(msgState.eventRefreshTimer); msgState.eventRefreshTimer = null; }
        cancelMsgChatRender();
        if (msgState.chatListScrollTimer) { clearTimeout(msgState.chatListScrollTimer); msgState.chatListScrollTimer = null; }
        msgState.chatListScrollActive = false;
        msgState.chatListPointerActive = false;
        msgState.chatListPendingData = null;
        dropMsgListBase();
        cancelMsgRealtimeMessageRender();
        msgState.historyOlderLoading = false;
        if (msgState.chatListAbort) { msgState.chatListAbort.abort(); msgState.chatListAbort = null; }
        msgState.chatListPromise = null;
        msgState.chatListKey = '';
        if (msgState.historyAbort) { msgState.historyAbort.abort(); msgState.historyAbort = null; }
        if (msgState.historyOlderAbort) { msgState.historyOlderAbort.abort(); msgState.historyOlderAbort = null; }
        const socket = msgState.eventSocket;
        msgState.eventSocket = null;
        msgState.eventTransport = '';
        if (socket) {
          // 先解除回调，避免切换页面时 close 事件再次触发降级重连。
          socket.onopen = null; socket.onmessage = null; socket.onerror = null; socket.onclose = null;
          try { socket.close(); } catch (_) {}
        }
        if (msgState.eventSource) {
          const source = msgState.eventSource;
          msgState.eventSource = null;
          source.onopen = null; source.onmessage = null; source.onerror = null;
          try { source.close(); } catch (_) {}
        }
      };
      let msgLastListAt = 0;
      const scheduleMsgRealtimeRefresh = () => {
        // 实时增量已单独渲染，合并整表校准。隐藏时由恢复可见的轮询统一补查。
        if (msgState.eventRefreshTimer || document.hidden || $('page-messages')?.hidden) return;
        const lastListAt = msgLastListAt;
        msgState.eventRefreshTimer = setTimeout(() => {
          msgState.eventRefreshTimer = null;
          if (document.hidden || $('page-messages')?.hidden || msgLastListAt !== lastListAt) return;
          void loadMsgChats();
        }, Math.max(3000, lastListAt + 15000 - Date.now()));
      };
      const msgClearScopeMatches = (boundary, type, id, appid) => String(boundary.appid || '') === String(appid || '')
        && (boundary.scope === 'bot' || (boundary.scope === 'chat' && boundary.chat_type === type && String(boundary.chat_id || '') === String(id || '')));
      const msgIsClearedByBoundary = (message, boundary) => {
        const origin = String(message?.history_origin || ''), order = Number(message?.history_order || 0);
        if (origin && origin === String(boundary?.origin || '') && Number.isSafeInteger(order) && order > 0) return order <= Number(boundary?.cutoff_order || 0);
        const id = Number(message?.id || 0), cutoff = Number(boundary?.cutoff_id || 0);
        if (Number.isSafeInteger(id) && id > 0 && Number.isSafeInteger(cutoff) && cutoff > 0 && id <= cutoff) return true;
        return false;
      };
      const msgIsKnownCleared = (message, type, id, appid) => [...msgHistoryClearBoundaries.values()].some((boundary) =>
        msgClearScopeMatches(boundary, type, id, appid) && msgIsClearedByBoundary(message, boundary));
      const invalidateMsgClearPreview = () => {
        msgClearState.generation += 1;
        msgClearState.previewAbort?.abort(); msgClearState.previewAbort = null;
        clearTimeout(msgClearState.expiryTimer); msgClearState.expiryTimer = null;
        msgClearState.token = ''; msgClearState.expiresAt = 0; msgClearState.previewing = false;
        if ($('msg-clear-confirm')) $('msg-clear-confirm').disabled = true;
      };
      const msgClearTargetCurrent = (target) => target && msgClearState.target === target && !$('msg-clear-modal').hidden
        && target.appid === consoleAppid && target.appid === msgState.selectedAppid
        && target.consoleGeneration === consoleGeneration && target.scopeGeneration === msgState.scopeGeneration
        && target.context === msgQuoteJumpScope() && activeView === 'messages';
      const syncMsgClearControls = () => {
        const busy = msgClearInFlight.has(consoleAppid);
        $('msg-clear-scope').disabled = busy || Boolean(msgClearState.target?.chatOnly);
        $('msg-clear-preview-button').disabled = busy || msgClearState.previewing;
        $('msg-clear-confirm').disabled = busy || !msgClearState.token || msgClearState.expiresAt <= Date.now();
      };
      const previewMsgClear = async () => {
        const previous = msgClearState.target;
        if (!msgClearTargetCurrent(previous) || msgClearInFlight.has(previous.appid)) return;
        invalidateMsgClearPreview();
        const scope = !previous.chatOnly && $('msg-clear-scope').value === 'bot' ? 'bot' : 'chat';
        const target = {...previous, scope, chat_id:scope === 'chat' ? msgState.chatId : '', chat_type:scope === 'chat' ? msgState.chatType : ''};
        if (scope === 'chat' && (!target.chat_id || msgState.chatAppid !== target.appid)) return;
        msgClearState.target = target; msgClearState.previewing = true;
        const generation = msgClearState.generation;
        const controller = new AbortController(); msgClearState.previewAbort = controller;
        const started = Date.now();
        const output = $('msg-clear-preview'); output.className = 'msg-clear-preview'; output.textContent = '正在统计记录…';
        $('msg-clear-target').textContent = scope === 'chat' ? `当前会话：${target.name}` : `当前机器人：${window.msgBotProfile?.username || target.appid}，包含群聊和私聊。`;
        syncMsgClearControls();
        try {
          const result = await api('message/clear/preview', {method:'POST', body:JSON.stringify({scope, chat_id:target.chat_id, chat_type:target.chat_type, appid:target.appid}), signal:controller.signal});
          if (generation !== msgClearState.generation || !msgClearTargetCurrent(target)) return;
          const count = result.matched_count;
          const rawExpiry = result.expires_at;
          // 浏览器与服务器的时钟可能不同。按服务端有效期从发起请求起保守计时，兼容旧响应。
          const serverExpiry = Number.isFinite(Number(rawExpiry)) ? Number(rawExpiry) * (Number(rawExpiry) < 1e12 ? 1000 : 1) : Date.parse(String(rawExpiry || ''));
          const expiresAt = Number.isFinite(result.issued_at)
            ? started + Math.min(120000, serverExpiry - result.issued_at * 1000) : serverExpiry;
          if (String(result.appid || '') !== target.appid || result.scope !== scope || (scope === 'chat' && (String(result.chat_id || '') !== target.chat_id || result.chat_type !== target.chat_type))
            || !Number.isSafeInteger(count) || count < 0 || typeof result.clear_token !== 'string' || !result.clear_token
            || !Number.isFinite(expiresAt)) throw new Error('invalid_preview');
          if (expiresAt <= Date.now()) throw new Error('preview_expired');
          const canConfirm = count > 0 || scope === 'chat';
          msgClearState.token = canConfirm ? String(result.clear_token) : ''; msgClearState.expiresAt = expiresAt;
          const total = document.createElement('strong');
          total.textContent = count > 0 ? `将清理 ${count.toLocaleString('zh-CN')} 条记录`
            : scope === 'chat' ? '当前会话没有聊天记录' : '此范围没有需要清理的记录';
          const note = document.createElement('small');
          note.textContent = scope === 'chat' ? '清空后，此会话会从列表中移除。'
            : count > 0 ? '确认后将删除以上本机记录，无法恢复。' : '';
          output.replaceChildren(total, ...(note.textContent ? [note] : []));
          if (canConfirm) msgClearState.expiryTimer = setTimeout(() => {
            if (generation !== msgClearState.generation || !msgClearTargetCurrent(target)) return;
            invalidateMsgClearPreview(); output.textContent = '预览已过期，请重新统计后确认。'; syncMsgClearControls();
          }, Math.max(0, expiresAt - Date.now()));
        } catch (error) {
          if (generation !== msgClearState.generation || !msgClearTargetCurrent(target) || error.name === 'AbortError') return;
          output.className = 'msg-clear-preview error';
          output.textContent = error.message === 'preview_expired' ? '统计结果已过期，请重新统计。'
            : error.status === 401 ? '登录已过期，请重新登录后统计。'
            : error.status === 403 ? '请从馒头控制台打开清理窗口。'
            : error.status === 409 ? '记录暂时无法读取，请检查机器人和数据库连接后重新统计。'
            : '记录统计未完成，请重新统计后再确认。';
          if (error.status === 401) showAuthError(error);
        } finally {
          if (generation === msgClearState.generation && msgClearTargetCurrent(target)) { msgClearState.previewing = false; msgClearState.previewAbort = null; syncMsgClearControls(); }
        }
      };
      const openMsgClear = ({chatOnly = false} = {}) => {
        if (!consoleAppid || consoleAppid !== msgState.selectedAppid || activeView !== 'messages') return;
        closeGroupSettings(); hideMsgCtx();
        msgModalIds.filter((id) => id !== 'msg-clear-modal').forEach((id) => setMsgModal(id, false, false));
        invalidateMsgClearPreview();
        const hasChat = Boolean(msgState.chatId && msgState.chatAppid === consoleAppid);
        if (chatOnly && !hasChat) return;
        const option = $('msg-clear-scope').querySelector('option[value="chat"]'); option.hidden = !hasChat; option.disabled = !hasChat;
        $('msg-clear-scope').value = hasChat ? 'chat' : 'bot';
        msgClearState.target = {appid:consoleAppid, context:msgQuoteJumpScope(), name:$('msg-head-name').textContent || msgState.chatId,
          consoleGeneration, scopeGeneration:msgState.scopeGeneration, chatOnly};
        $('msg-clear-title').textContent = chatOnly ? '删除会话及记录' : '清理聊天记录';
        $('msg-clear-preview').className = 'msg-clear-preview';
        $('msg-clear-preview').textContent = msgClearInFlight.has(consoleAppid) ? '当前机器人的记录清理正在执行，请稍候刷新查看结果。' : '正在统计记录…';
        $('msg-clear-target').textContent = '';
        setMsgModal('msg-clear-modal', true); syncMsgClearControls();
        if (!msgClearInFlight.has(consoleAppid)) void previewMsgClear();
      };
      const applyMsgHistoryCleared = (payload) => {
        if (!consoleAppid || String(payload?.appid || '') !== consoleAppid || consoleAppid !== msgState.selectedAppid) return false;
        const scope = payload.scope;
        if (!['chat','bot'].includes(scope) || (scope === 'chat' && (!payload.chat_id || !['group','user'].includes(payload.chat_type)))) return false;
        const boundary = {...payload, appid:consoleAppid, chat_id:String(payload.chat_id || ''), chat_type:String(payload.chat_type || '')};
        const key = JSON.stringify([boundary.appid, scope, scope === 'chat' ? boundary.chat_type : '', scope === 'chat' ? boundary.chat_id : '', String(boundary.origin || '')]);
        const previous = msgHistoryClearBoundaries.get(key);
        if (previous && Number(previous.cutoff_id || 0) >= Number(boundary.cutoff_id || 0) && Number(previous.cutoff_order || 0) >= Number(boundary.cutoff_order || 0)) return false;
        dropMsgOpeningPrefetch();
        msgHistoryClearBoundaries.set(key, {...boundary, cutoff_id:Math.max(Number(previous?.cutoff_id || 0), Number(boundary.cutoff_id || 0)), cutoff_order:Math.max(Number(previous?.cutoff_order || 0), Number(boundary.cutoff_order || 0))});
        setMsgModal('msg-clear-modal', false);
        const affects = (type, id, appid) => msgClearScopeMatches(boundary, type, id, appid);
        const keepSummary = (chat) => {
          if (!affects(chat.chat_type, chat.chat_id, chat.appid)) return true;
          const record = {id:chat.last_record_id, history_origin:chat.history_origin, history_order:chat.history_order};
          return Boolean(record.id || record.history_origin) && !msgIsClearedByBoundary(record, boundary);
        };
        for (const key of msgState.historyCache.keys()) { try { const [appid, type, id] = JSON.parse(key); if (affects(type, id, appid)) msgState.historyCache.delete(key); } catch (_) {} }
        for (const [key, chat] of msgState.realtimeChats) if (!keepSummary(chat)) msgState.realtimeChats.delete(key);
        msgState.chats = msgState.chats.filter(keepSummary);
        dropMsgListBase();
        msgState.chatListRequest += 1; msgState.chatListAbort?.abort(); msgState.chatListAbort = null;
        msgState.chatListPromise = null; msgState.chatListKey = ''; msgState.chatListPendingData = null;
        msgState.chatListScrollActive = false; msgState.chatListPointerActive = false;
        cancelMsgChatRender();
        if (msgState.chatId && affects(msgState.chatType, msgState.chatId, msgState.chatAppid)) {
          msgState.historyRequest += 1; msgState.historyOlderRequest += 1;
          for (const key of ['historyAbort','historyOlderAbort']) { msgState[key]?.abort(); msgState[key] = null; }
          discardMsgHistoryPrefetch();
          msgState.historyOlderLoading = false; msgState.historyActiveScope = '';
          cancelMsgQuoteJump(true); cancelMsgRealtimeMessageRender(); closeMsgLightbox(); closeGroupSettings(); hideMsgCtx();
          msgModalIds.forEach((id) => setMsgModal(id, false));
          $('msg-raw-content').replaceChildren(); $('msg-raw-copy').textContent = '复制';
          if (msgState.multi) exitMultiMode(); clearMsgQuote(); clearMsgNewMessages();
          msgState.messages = msgState.messages.filter((message) => !msgIsKnownCleared(message, msgState.chatType, msgState.chatId, msgState.chatAppid));
          const hasLocalNewMessages = msgState.messages.length > 0 || msgState.chats.some((chat) => affects(chat.chat_type, chat.chat_id, chat.appid));
          if (scope === 'chat' && payload.conversation_removed === true && Number(payload.remaining_count) === 0 && !hasLocalNewMessages) {
            stopMsgGroupSnapshots(); closeComposerMentionPicker(); closeGroupRail(); msgRosterMentions.clear(); msgLatestMentionProfiles = null;
            Object.assign(msgState, {chatId:'', chatType:'group', chatAppid:msgState.selectedAppid, chatRemoved:false, recalledOnly:false,
              messages:[], profiles:{}, historyData:null, historyWindow:null, historyActiveScope:'', renderedChatId:'',
              messageRenderSignature:null, initialScrollChatId:'', botIsAdmin:false, botRole:'',
              adminRequestToken:msgState.adminRequestToken + 1, lastRolesAt:0, lastRolesChatId:'', lastRolesAppid:'',
              panSelectionRequest:msgState.panSelectionRequest + 1, panSelectionData:null, panSelectionSaving:false, panSelectionLoading:false,
              mutes:new Map(), muteRequestAt:0});
            resetComposer(); updateMsgPanSelector(); syncMsgRecallFilter();
            const body = $('msg-body'); cancelMsgBottomPosition(body, true); body.classList.remove('msg-positioning');
            body.innerHTML = '<div class="msg-empty msg-choose-chat">请在左侧选择会话</div>';
            resetMsgHead();
            setMsgMobileChatOpen(false);
          } else {
            msgState.historyData = {...(msgState.historyData || {}), references:{}, has_more:false, messages:msgState.messages};
            msgState.messageRenderSignature = null;
            renderMsgMessages(msgState.historyData, {forceRender:true, previousTop:$('msg-body').scrollTop, previousHeight:$('msg-body').scrollHeight});
            if (!$('page-messages').hidden && msgState.chatId) void loadMsgHistory(false, true);
          }
        }
        renderMsgChats({appid:consoleAppid, chats:msgState.chats});
        if (!$('page-messages').hidden) void loadMsgChats(true);
        return true;
      };
      const confirmMsgClear = async () => {
        const target = msgClearState.target;
        if (!msgClearTargetCurrent(target) || msgClearInFlight.has(target.appid) || !msgClearState.token) return;
        if (msgClearState.expiresAt <= Date.now()) { invalidateMsgClearPreview(); $('msg-clear-preview').textContent = '预览已过期，请重新统计后确认。'; syncMsgClearControls(); return; }
        const token = msgClearState.token;
        msgClearInFlight.add(target.appid); invalidateMsgClearPreview(); syncMsgClearControls();
        $('msg-clear-preview').textContent = '正在清理记录…';
        try {
          const result = await api('message/clear', {method:'POST', body:JSON.stringify({clear_token:token, appid:target.appid})});
          if (target.appid !== consoleAppid || target.appid !== msgState.selectedAppid
            || target.consoleGeneration !== consoleGeneration || target.scopeGeneration !== msgState.scopeGeneration) return;
          if (String(result.appid || '') !== target.appid || result.scope !== target.scope || (target.scope === 'chat' && (String(result.chat_id || '') !== target.chat_id || result.chat_type !== target.chat_type))) throw new Error('invalid_clear_result');
          applyMsgHistoryCleared(result);
          toast(Number.isSafeInteger(result.deleted_count) ? `已清理 ${result.deleted_count.toLocaleString('zh-CN')} 条本机记录` : '本机记录已清理');
        } catch (error) {
          if (error.name === 'AbortError' || !msgClearTargetCurrent(target)) return;
          $('msg-clear-preview').className = 'msg-clear-preview error';
          $('msg-clear-preview').textContent = '清理结果尚未确认，请刷新记录后重新统计。';
          if (error.status === 401) showAuthError(error);
        } finally {
          msgClearInFlight.delete(target.appid);
          if (consoleAppid === target.appid && !$('msg-clear-modal').hidden) syncMsgClearControls();
        }
      };
      const handleMsgRealtimeData = (raw) => {
        try {
          const envelope = typeof raw === 'string' ? JSON.parse(raw || '{}') : raw;
          if (envelope?.type === 'message') { applyMsgRealtimeEvent(envelope.data || {}); scheduleMsgRealtimeRefresh(); }
          else if (envelope?.type === 'group_status') applyMsgGroupStatus(envelope.data || {});
          else if (envelope?.type === 'group_info') applyMsgGroupInfo(envelope.data || {});
          else if (envelope?.type === 'member_profiles') applyMsgMemberProfiles(envelope.data || {});
          else if (envelope?.type === 'private_profile' && Number(envelope.data?.friend_checked_at) > 0) {
            applyMsgPrivateProfile(envelope.data, {friendCheckedAt:envelope.data.friend_checked_at});
          }
          else if (envelope?.type === 'history_cleared') applyMsgHistoryCleared(envelope.data || {});
        } catch (_) {}
      };
      const scheduleMsgRealtimeReconnect = () => {
        if (msgState.eventReconnect || $('page-messages')?.hidden) return;
        msgState.eventReconnect = setTimeout(() => {
          msgState.eventReconnect = null;
          if (!$('page-messages')?.hidden) connectMsgEvents();
        }, msgReconnectDelay);
        msgReconnectDelay = Math.min(30000, msgReconnectDelay * 2);
      };
      const connectMsgSse = () => {
        if (!consoleAppid || msgState.eventSource || msgState.eventSocket || $('page-messages')?.hidden) return;
        const bridge = window.__MANTOU_PLUGIN_BRIDGE__;
        if (!bridge || typeof bridge.subscribeSSE !== 'function') { scheduleMsgRealtimeReconnect(); return; }
        const appid = consoleAppid, generation = consoleGeneration;
        const source = {
          active: true,
          subscriptionId: '',
          close() {
            if (!this.active) return;
            this.active = false;
            if (this.subscriptionId) void bridge.unsubscribeSSE(this.subscriptionId).catch(() => {});
          },
        };
        msgState.eventSource = source;
        msgState.eventTransport = '';
        const current = () => source.active && msgState.eventSource === source
          && appid === consoleAppid && generation === consoleGeneration;
        const disconnected = () => {
          if (!current()) return;
          source.close();
          msgState.eventSource = null;
          msgState.eventTransport = '';
          scheduleMsgRealtimeReconnect();
        };
        bridge.subscribeSSE('console/events', {
          onOpen: () => {
            if (current()) msgState.eventTransport = 'sse';
          },
          onMessage: (event) => {
            if (!current()) return;
            const data = event?.parsed ?? event?.raw ?? event;
            if (event?.eventType === 'error') {
              if (data?.error === 'unauthorized') { source.close(); showAuthError({status:401}); }
              else disconnected();
              return;
            }
            msgReconnectDelay = 3000;
            handleMsgRealtimeData(data);
          },
          onClose: disconnected,
          onError: disconnected,
        }, {appid}).then((subscriptionId) => {
          if (!source.active || msgState.eventSource !== source) {
            if (subscriptionId) void bridge.unsubscribeSSE(subscriptionId).catch(() => {});
            return;
          }
          source.subscriptionId = subscriptionId;
          msgState.eventTransport = 'sse';
        }).catch(disconnected);
      };
      const connectMsgEvents = () => {
        connectMsgSse();
      };
      const fmtDayLabel = (ts) => {
        const s = String(ts || '').trim();
        if (!s) return '';
        const d = new Date(s.replace('T', ' ').replace(/-/g, '/'));
        if (isNaN(d.getTime())) return s.slice(0, 10);
        const now = new Date();
        const pad = (n) => String(n).padStart(2, '0');
        if (d.toDateString() === now.toDateString()) return '今天';
        const yest = new Date(now); yest.setDate(now.getDate() - 1);
        if (d.toDateString() === yest.toDateString()) return '昨天';
        if (d.getFullYear() === now.getFullYear()) return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日`;
        return s.slice(0, 10);
      };
      const fmtMsgTime = (ts) => {
        const s = String(ts || '').trim();
        if (!s) return '';
        const d = new Date(s.replace('T', ' ').replace(/-/g, '/'));
        if (isNaN(d.getTime())) return s.slice(11, 16);
        const pad = (n) => String(n).padStart(2, '0');
        return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
      };
      const updateMsgAdminTag = () => {
        const el = $('msg-admin-tag');
        const isAdmin = Boolean(msgState.chatType === 'group' && msgState.botIsAdmin);
        if (el) el.hidden = !isAdmin;
        const nameEl = $('msg-head-name');
        if (nameEl) {
          if (isAdmin) nameEl.classList.add('admin');
          else nameEl.classList.remove('admin');
        }
        const curChat = msgChatIndex.get(msgScopeKey(msgState.chatType, msgState.chatId));
        if (curChat) {
          curChat.is_admin = isAdmin;
          const chatBtn = document.querySelector(`[data-msg-chat="${CSS.escape(msgState.chatId)}"] .msg-chat-top strong`);
          if (chatBtn) {
            if (isAdmin) chatBtn.classList.add('admin');
            else chatBtn.classList.remove('admin');
          }
        }
      };
      const updateMsgPanSelector = (loading = false) => {
        const wrap = $('msg-pan-account-wrap');
        const select = $('msg-pan-account-select');
        if (!wrap || !select) return;
        const visible = msgState.chatType === 'group' && Boolean(msgState.chatId) && !msgState.chatRemoved;
        wrap.hidden = !visible;
        if (!visible) {
          if (select.childElementCount) select.replaceChildren();
          select._msgOptions = null;
          select.disabled = true;
          select.removeAttribute('title');
          return;
        }
        const data = msgState.panSelectionData;
        const pending = loading || msgState.panSelectionLoading;
        if (pending || !data) {
          const label = pending ? '读取中' : '读取失败';
          if (select._msgOptions !== label || !select.options.length) {
            select.replaceChildren(new Option(label, ''));
            select._msgOptions = label;
          }
          select.disabled = true;
          select.removeAttribute('title');
          return;
        }
        const choices = Array.isArray(data.choices) ? data.choices : [];
        const defaultLabel = data.default?.label ? `跟随共享默认账号 · ${data.default.label}` : '跟随共享默认账号 · 暂无可用账号';
        const options = [`<option value="__default__">${esc(defaultLabel)}</option>`, '<option value="__file__">关闭网盘，直接发送文件</option>', ...choices.map((choice) => `<option value="${esc(choice.value)}">${esc(choice.label)}</option>`)];
        const selectedValue = msgState.panSelectionSaving ? select.value : data.selected_value;
        const optionsHtml = options.join('');
        if (select._msgOptions !== optionsHtml) {
          select.innerHTML = optionsHtml;
          select._msgOptions = optionsHtml;
        }
        select.value = selectedValue || '__default__';
        select.disabled = !data.editable || msgState.panSelectionSaving;
        select.title = data.editable ? '本群可选直发文件、指定账号或跟随共用默认网盘' : '数据库未配置，群网盘选择不能保存';
      };
      const isMsgPanSelectionCurrent = (request, chatId, appid) => request === msgState.panSelectionRequest
        && msgState.chatId === chatId && msgState.chatType === 'group'
        && (!appid || String(msgState.chatAppid || '') === appid) && !msgState.chatRemoved;
      const loadMsgPanSelection = async () => {
        const chatId = String(msgState.chatId || '').trim();
        const appid = String(msgState.chatAppid || '');
        const request = Number(msgState.panSelectionRequest || 0) + 1;
        msgState.panSelectionRequest = request;
        msgState.panSelectionData = null;
        msgState.panSelectionLoading = false;
        msgState.panSelectionSaving = false;
        if (msgState.chatType !== 'group' || !chatId || msgState.chatRemoved) {
          updateMsgPanSelector();
          return;
        }
        msgState.panSelectionLoading = true;
        updateMsgPanSelector(true);
        try {
          const data = await api('message/group-pan', {method:'POST', body:JSON.stringify({chat_id:chatId, action:'get'})});
          if (!isMsgPanSelectionCurrent(request, chatId, appid)) return;
          msgState.panSelectionData = data;
        } catch (error) {
          if (!isMsgPanSelectionCurrent(request, chatId, appid)) return;
          if (error.status === 401) showAuthError(error);
        } finally {
          if (isMsgPanSelectionCurrent(request, chatId, appid)) {
            msgState.panSelectionLoading = false;
            updateMsgPanSelector();
          }
        }
      };
      const saveMsgPanSelection = async () => {
        const select = $('msg-pan-account-select');
        const chatId = String(msgState.chatId || '').trim();
        const appid = String(msgState.chatAppid || '');
        const value = String(select?.value || '');
        if (!select || !chatId || msgState.chatType !== 'group' || msgState.chatRemoved || !msgState.panSelectionData?.editable || msgState.panSelectionSaving || msgState.panSelectionLoading) return;
        let payload = {chat_id:chatId, action:'reset'};
        if (value === '__file__') {
          payload = {chat_id:chatId, action:'file'};
        } else if (value !== '__default__') {
          const separator = value.lastIndexOf(':');
          const platform = separator > 0 ? value.slice(0, separator) : '';
          const index = Number(value.slice(separator + 1));
          if (!['UC','夸克','百度'].includes(platform) || !Number.isInteger(index) || index < 1) return toast('网盘账号选择无效');
          payload = {chat_id:chatId, action:'set', platform, index};
        }
        const request = Number(msgState.panSelectionRequest || 0) + 1;
        msgState.panSelectionRequest = request;
        msgState.panSelectionSaving = true;
        updateMsgPanSelector();
        try {
          const result = await api('message/group-pan', {method:'POST', body:JSON.stringify(payload)});
          if (!isMsgPanSelectionCurrent(request, chatId, appid)) return;
          toast(result.message || '本群网盘账号已更新');
        } catch (error) {
          if (!isMsgPanSelectionCurrent(request, chatId, appid)) return;
          if (error.status === 401) showAuthError(error);
          else toast(error.message || '本群网盘账号保存失败');
        } finally {
          if (isMsgPanSelectionCurrent(request, chatId, appid)) {
            msgState.panSelectionSaving = false;
            await loadMsgPanSelection();
          }
        }
      };
      const currentMsgGroupInfo = (info) => msgGroupProfileMatches(info)
        && (!info.chat_id || String(info.chat_id) === msgState.chatId)
        && (!info.chat_type || info.chat_type === 'group') ? info : {};
      const syncMsgChatAvatar = (scope, name, knownInfo, contactProfile = null) => {
        // 历史页只补缺失的联系人头像，不能用群成员、系统事件或旧的历史覆盖新资料。
        const curChat = msgChatIndex.get(scope);
        const isGroup = msgState.chatType === 'group';
        const currentTime = Number(curChat?.group_info_updated_at || 0);
        const infoTime = Number(knownInfo.updated_at || 0), newerGroupInfo = infoTime > currentTime;
        const photoField = isGroup ? 'group_avatar' : 'avatar';
        const existingPhoto = isGroup ? msgGroupPhoto(curChat) : msgAvatarSource(curChat?.avatar, curChat?.avatar_url);
        let photo = existingPhoto;
        if (isGroup) {
          const infoPhoto = msgGroupPhoto(knownInfo);
          if (infoTime >= currentTime && infoPhoto && (!photo || newerGroupInfo)) photo = infoPhoto;
          else if (newerGroupInfo && knownInfo.group_avatar === '') photo = '';
        } else if (!photo && contactProfile && msgPrivateContactScope(msgState.chatId, contactProfile)) {
          photo = msgAvatarSource(contactProfile.avatar, contactProfile.avatar_url);
        }
        if (curChat && photo !== existingPhoto) {
          for (const chat of [curChat, msgState.realtimeChats.get(scope)]) {
            if (!chat || (isGroup && infoTime < Number(chat.group_info_updated_at || 0))) continue;
            chat[photoField] = photo;
            if (isGroup) {
              delete chat.group_avatar_url;
              chat.group_info_updated_at = infoTime;
            }
          }
          scheduleMsgChatRender(scope);
        }
        const avatarChat = {chat_id:msgState.chatId, chat_type:msgState.chatType, appid:msgState.chatAppid,
          nickname:curChat?.nickname || name, group_qq:curChat?.group_qq ?? knownInfo.group_qq, [photoField]:photo};
        setMsgChatAvatar($('msg-head-avatar'), msgState.chatId ? avatarChat : null);
        if (isGroup && groupSettingsCurrent(groupSettingsState.session)) setMsgChatAvatar($('msg-group-avatar'), avatarChat);
      };
      const updateMsgHead = (data) => {
        if (msgState.chatType === 'user') data = {...data, ...syncMsgFriendState(msgState.chatId, data)};
        if (msgState.chatType === 'group') data = {...data, group_info:currentMsgGroupInfo(data.group_info)};
        const scope = msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid);
        const curChat = msgChatIndex.get(scope);
        const previousGroupState = msgState.chatType === 'group' ? readMsgGroupState(curChat) : null;
        const groupState = msgState.chatType === 'group' ? syncMsgGroupState(msgState.chatId, data.group_info || {}, msgState.chatAppid) : null;
        if (previousGroupState && (previousGroupState.membership_status !== groupState?.membership_status
          || previousGroupState.membership_source !== groupState?.membership_source
          || previousGroupState.membership_dismiss !== groupState?.membership_dismiss)) scheduleMsgChatRender(scope);
        const nameEl = $('msg-head-name');
        const knownInfo = data.group_info || {};
        const infoTime = Number(knownInfo.updated_at || 0), currentTime = Number(curChat?.group_info_updated_at || 0);
        const newerGroupInfo = infoTime > currentTime;
        const groupName = newerGroupInfo ? (knownInfo.group_name || curChat?.group_name) : (curChat?.group_name || knownInfo.group_name);
        const headKey = scope;
        const liveContactName = msgState.chatType === 'user'
          ? msgLivePrivateNickname(msgState.realtimeChats.get(headKey), msgState.chatId) : '';
        const contactProfile = msgState.profiles?.[msgState.chatId];
        const contactState = msgState.chatType === 'user' ? pickMsgNicknameState(msgState.chatId,
          curChat, contactProfile && msgPrivateContactScope(msgState.chatId, contactProfile) ? contactProfile : null,
          msgState.realtimeChats.get(headKey)) : null;
        const currentContactName = contactState ? (contactState.nickname_blank ? '\u00a0' : contactState.nickname) : '';
        const knownName = curChat?.remark || (msgState.chatType === 'group' ? groupName : '')
          || currentContactName || data.chat_name || curChat?.nickname || liveContactName;
        const previousName = nameEl.dataset.chatKey === headKey ? nameEl.textContent : '';
        const blankContact = msgState.chatType === 'user' && !curChat?.remark && contactState?.nickname_blank;
        const name = blankContact ? '\u00a0' : (knownName || previousName || String(msgState.chatId || '') || '未命名会话');
        if (nameEl.textContent !== name) nameEl.textContent = name;
        if (nameEl.dataset.chatKey !== headKey) {
          nameEl.dataset.chatKey = headKey;
          nameEl.dataset.kind = msgState.chatType;
          getComposerEditor().dataset.placeholder = msgState.chatType === 'group' ? '输入消息，按 @ 提及群成员' : '输入消息…';
        }
        syncMsgChatAvatar(scope, name, knownInfo, contactProfile);
        const chatKey = String(msgState.chatId || '');
        const isAdmin = msgState.adminByChat.has(chatKey)
          ? Boolean(msgState.adminByChat.get(chatKey))
          : Boolean(data.is_admin || curChat?.is_admin || msgState.botIsAdmin);
        if (isAdmin) {
          nameEl.classList.add('admin');
        } else {
          nameEl.classList.remove('admin');
        }
        const gInfo = data.group_info || {};
        const infoCount = msgKnownGroupMemberCount(gInfo.member_num, gInfo.group_member_num);
        const currentCount = msgKnownGroupMemberCount(curChat?.member_num, curChat?.group_member_num);
        const gNum = currentTime > infoTime ? msgKnownGroupMemberCount(currentCount, infoCount)
          : msgKnownGroupMemberCount(infoCount, currentCount);
        if (msgState.chatType === 'group' && curChat && infoCount !== null && infoTime >= currentTime) {
          curChat.member_num = curChat.group_member_num = infoCount;
          if (infoTime) curChat.group_info_updated_at = infoTime;
          const overlay = msgState.realtimeChats.get(scope) || curChat;
          if (Number(overlay.group_info_updated_at || 0) <= infoTime) {
            msgState.realtimeChats.set(scope, {...overlay, member_num:infoCount,
              group_member_num:infoCount, group_info_updated_at:infoTime});
          }
        }
        const removed = msgState.chatType === 'user' ? msgChatIsRemoved({...curChat, ...data, chat_type:'user'}) : groupState?.membership_status === 'removed';
        msgState.chatRemoved = removed;
        const canOpenGroupInfo = msgState.chatType === 'group' && !removed;
        nameEl.disabled = !canOpenGroupInfo;
        nameEl.setAttribute('aria-label', canOpenGroupInfo ? `${nameEl.textContent}，查看群信息` : nameEl.textContent);
        const hasMemberCount = gNum !== null;
        const headDetails = msgState.chatType === 'group'
          ? `群聊 · ${msgState.chatId}${hasMemberCount ? ` · 群成员 ${gNum} 人` : ' · 人数未知'}${removed ? ` · ${msgChatRemovedText(groupState)}` : ''}`
          : `私聊 · ${msgState.chatId}${removed ? ' · 对方已删除机器人好友 · 保留聊天记录' : ''}`;
        const subtitle = msgState.chatType === 'group'
          ? (removed ? msgChatRemovedText(groupState) : (hasMemberCount ? `${gNum} 人` : '人数未知'))
          : (removed ? '对方已删除机器人好友' : '私聊');
        if ($('msg-head-sub').textContent !== subtitle) $('msg-head-sub').textContent = subtitle;
        $('msg-head-sub').title = headDetails; nameEl.title = canOpenGroupInfo ? '查看群信息' : headDetails;
        $('msg-composer').hidden = removed;
        syncMsgHeadAction(canOpenGroupInfo);
        $('msg-admin-tag').hidden = !canOpenGroupInfo || !isAdmin;
        if (removed) { setMsgModal('msg-kick-modal', false, false); closeGroupSettings(true); }
        updateMsgPanSelector();
        syncGroupRail(false, gNum, true);
        if (data.group_info && groupSettingsCurrent(groupSettingsState.session)) renderGroupSettingsProfile(groupSettingsState.session, data.group_info);
      };
      const openMsgLightbox = (src) => {
        if (!src) return;
        $('msg-lightbox-img').src = src;
        setMsgModal('msg-lightbox', true);
      };
      const closeMsgLightbox = () => setMsgModal('msg-lightbox', false);
      let msgCtxFocusTarget = null;
      let msgLongPress = null;
      let msgLongPressSuppress = null;
      let msgLongPressDispatching = false;
      const msgLongPressScope = () => JSON.stringify([msgState.chatAppid, msgState.chatType, msgState.chatId, msgState.scopeGeneration]);
      const cancelMsgLongPress = () => {
        if (msgLongPress) clearTimeout(msgLongPress.timer);
        msgLongPress = null;
      };
      const msgLongPressCurrent = (press) => press?.row.isConnected && press.target.isConnected
        && activeView === 'messages' && document.visibilityState !== 'hidden' && press.scope === msgLongPressScope();
      const suppressMsgLongPressEvent = (event) => {
        const press = msgLongPressSuppress;
        if (!press || press.until < Date.now() || !msgLongPressCurrent(press)) { msgLongPressSuppress = null; return false; }
        return press.row.contains(event.target);
      };
      document.addEventListener('pointerdown', (event) => {
        cancelMsgLongPress(); msgLongPressSuppress = null;
        if (event.pointerType !== 'touch' || !event.isPrimary || event.button !== 0
          || activeView !== 'messages' || document.visibilityState === 'hidden') return;
        const target = event.target;
        const row = target.closest?.('.msg-row');
        if (!row || !$('msg-body')?.contains(row)
          || target.closest('button,a,input,textarea,select,video,audio,[contenteditable="true"],[data-msg-jump]')) return;
        const press = {row, target, pointerId:event.pointerId, x:event.clientX, y:event.clientY, scope:msgLongPressScope(), timer:null};
        press.timer = setTimeout(() => {
          if (msgLongPress !== press) return;
          msgLongPress = null;
          if (!msgLongPressCurrent(press)) return;
          msgLongPressSuppress = {...press, until:Date.now() + 1200};
          msgLongPressDispatching = true;
          try {
            target.dispatchEvent(new MouseEvent('contextmenu', {bubbles:true, cancelable:true, view:window, clientX:press.x, clientY:press.y}));
          } finally { msgLongPressDispatching = false; }
        }, 550);
        msgLongPress = press;
      }, {capture:true, passive:true});
      document.addEventListener('pointermove', (event) => {
        const press = msgLongPress;
        if (press && (event.pointerId !== press.pointerId || Math.hypot(event.clientX - press.x, event.clientY - press.y) > 10)) cancelMsgLongPress();
      }, {capture:true, passive:true});
      ['pointerup', 'pointercancel'].forEach((type) => document.addEventListener(type, cancelMsgLongPress, {capture:true, passive:true}));
      document.addEventListener('contextmenu', (event) => {
        if (msgLongPressDispatching) return;
        if (suppressMsgLongPressEvent(event)) { event.preventDefault(); event.stopImmediatePropagation(); return; }
        const press = msgLongPress;
        if (press && press.row.contains(event.target) && msgLongPressCurrent(press)) msgLongPressSuppress = {...press, until:Date.now() + 1200};
        cancelMsgLongPress();
      }, true);
      document.addEventListener('click', (event) => {
        if (!suppressMsgLongPressEvent(event)) return;
        event.preventDefault(); event.stopImmediatePropagation();
      }, true);
      document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'hidden') { cancelMsgLongPress(); msgLongPressSuppress = null; }
      });
      const showMsgCtx = (x, y, items, focusTarget = null) => {
        const ctx = $('msg-ctx');
        msgCtxFocusTarget = focusTarget || document.activeElement;
        ctx.setAttribute('role', 'menu');
        ctx.innerHTML = items.map((it) => it.sep ? '<div class="msg-ctx-sep" role="separator"></div>' : `<button class="msg-ctx-item${it.danger ? ' danger' : ''}" type="button" role="menuitem">${esc(it.label)}</button>`).join('');
        ctx.hidden = false;
        const pad = 8;
        const rect = ctx.getBoundingClientRect();
        // 优先显示在鼠标右下角（QQ 风格），空间不足时翻转
        let left = x + 6;
        let top = y + 6;
        if (left + rect.width + pad > window.innerWidth) left = Math.max(pad, x - rect.width - 6);
        if (top + rect.height + pad > window.innerHeight) top = Math.max(pad, y - rect.height - 6);
        ctx.style.left = left + 'px';
        ctx.style.top = top + 'px';
        ctx.querySelectorAll('.msg-ctx-item').forEach((btn, idx) => {
          const item = items.filter((it) => !it.sep)[idx];
          btn.addEventListener('click', () => { hideMsgCtx(true); if (item && item.action) item.action(); });
        });
        ctx.querySelector('.msg-ctx-item')?.focus({preventScroll:true});
      };
      const hideMsgCtx = (restoreFocus = false) => {
        cancelMsgLongPress();
        const ctx = $('msg-ctx');
        const previous = msgCtxFocusTarget;
        msgCtxFocusTarget = null;
        ctx.hidden = true; ctx.innerHTML = '';
        if (restoreFocus && previous?.isConnected && previous.getClientRects().length) previous.focus({preventScroll:true});
      };
      document.addEventListener('click', (e) => { if (!$('msg-ctx').contains(e.target)) hideMsgCtx(); });
      document.addEventListener('contextmenu', (e) => { if (!$('msg-ctx').contains(e.target)) hideMsgCtx(); });
      document.addEventListener('keydown', (e) => {
        const ctx = $('msg-ctx');
        if (ctx.hidden) return;
        if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); hideMsgCtx(true); return; }
        if (!ctx.contains(e.target) || !['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) return;
        const buttons = [...ctx.querySelectorAll('.msg-ctx-item')];
        if (!buttons.length) return;
        e.preventDefault();
        const current = buttons.indexOf(document.activeElement);
        const next = e.key === 'Home' ? 0 : e.key === 'End' ? buttons.length - 1
          : (current + (e.key === 'ArrowDown' ? 1 : -1) + buttons.length) % buttons.length;
        buttons[next].focus({preventScroll:true});
      });
      const canRecallMsg = (mid, self, role, bot) => !msgState.chatRemoved
        && /^[\x21-\x7e]{1,512}$/.test(mid || '') && !/^(?:group|friend)-event:/.test(mid)
        && (self || (msgState.chatType === 'group' && msgState.botIsAdmin && role === 'member' && !bot));
      const canRecallMsgRow = ({dataset:d}) => d.msgRecalled !== '1'
        && !msgState.optimisticSends.get(d.msgOptimistic || '')
        && canRecallMsg(d.msgMid, d.msgSelf === '1', d.msgRole, d.msgBot === '1');
      // 成员列表批量移除使用页内确认，兼容禁用原生 confirm 的 AstrBot 隔离页。
      const confirmMsgKick = (question, blacklist = false) => {
        if (activeMsgModal() || resolveMsgKick) return false;
        $('msg-kick-question').textContent = question;
        $('msg-kick-blacklist').hidden = !blacklist;
        return new Promise((resolve) => {
          resolveMsgKick = resolve;
          setMsgModal('msg-kick-modal', true);
        });
      };
      $('msg-kick-confirm').addEventListener('click', () => {
        if (activeMsgModal() !== $('msg-kick-modal')) return;
        const accept = resolveMsgKick;
        resolveMsgKick = null;
        setMsgModal('msg-kick-modal', false);
        accept?.(true);
      });
      $('msg-kick-cancel').addEventListener('click', () => setMsgModal('msg-kick-modal', false));
      $('msg-kick-modal').addEventListener('click', (event) => {
        if (event.target === event.currentTarget) setMsgModal('msg-kick-modal', false);
      });
      const msgKickInFlight = new Set();
      const msgKickKey = (target, uid) => JSON.stringify([target.appid, target.chat_id, uid]);
      const msgMemberOperationContext = () => ({console:consoleGeneration, scope:msgMemberScopeGeneration});
      const msgActionTargetCurrent = (target, generation) => {
        return activeView === 'messages' && consoleAppid === target.appid && consoleGeneration === generation?.console
          && msgMemberScopeGeneration === generation?.scope && !msgState.chatRemoved
          && msgMatchesCurrent(target.chat_type, target.chat_id, target.appid);
      };
      const msgKickTargetCurrent = (target, generation) => target.chat_type === 'group' && msgActionTargetCurrent(target, generation);
      const msgRecallResultText = (result) => {
        if (typeof result?.recall_message === 'string' && result.recall_message) return '，' + result.recall_message;
        return result?.recall_incomplete === true ? '，消息撤回未完成，请刷新确认' : '';
      };
      const applyMsgRemovedMembersResult = (target, generation, result, requested) => {
        if (result?.member_scope_current === false || !msgKickTargetCurrent(target, generation)) return new Set();
        const allowed = new Set(requested);
        const removed = new Set([...(Array.isArray(result.removed_openids) ? result.removed_openids : []),
          ...(Array.isArray(result.removed_member_openids) ? result.removed_member_openids : [])]
          .filter((id) => typeof id === 'string' && /^[A-Za-z0-9_-]{1,128}$/.test(id) && allowed.has(id)));
        if (!removed.size) return removed;
        const profiles = {};
        removed.forEach((id) => {
          const supplied = result.member_profiles?.[id] || (removed.size === 1 ? result.member_profile : null);
          profiles[id] = supplied && typeof supplied === 'object' && typeof supplied.member_removed === 'boolean'
            ? supplied : {...(msgState.profiles[id] || {}), appid:target.appid, group_id:target.chat_id,
              member_removed:true, member_removed_at:Date.now() / 1000};
        });
        applyMsgMemberProfiles({...target, member_profiles:profiles}, false);
        const recalled = new Set((Array.isArray(result.recalled_message_ids) ? result.recalled_message_ids : [])
          .filter((id) => typeof id === 'string' && id.trim() && id.length <= 512));
        recalled.forEach((id) => markLocalMessageRecalled(id, {render:false}));
        discardMsgHistoryPrefetch();
        msgState.historyCache.delete(msgScopeKey('group', target.chat_id, target.appid));
        rerenderMsgRoleTags();
        return removed;
      };
      const msgKickMemberId = (row, target) => {
        if (!row?.isConnected || row.dataset.msgKickScope !== msgScopeKey('group', target.chat_id, target.appid)
          || row.dataset.msgSelf === '1') return '';
        const uid = row.dataset.msgUid || '';
        if (row.dataset.msgMemberRemoved === '1' || msgMemberRemoved(
          {user_id:uid, appid:target.appid, chat_id:target.chat_id, chat_type:'group'}, msgState.profiles[uid] || {})) return '';
        const protectedRoles = ['owner', 'admin', 'administrator'];
        const roles = [row.dataset.msgRole, msgState.profiles[uid]?.role, msgState.profiles[uid]?.member_role]
          .map((role) => normalizeMsgMemberRole(role) || String(role || '').trim().toLowerCase());
        if (row.dataset.msgBot === '1' || msgState.profiles[uid]?.is_bot === true
          || roles.some((role) => protectedRoles.includes(role))) return '';
        return /^[A-Za-z0-9_-]{1,128}$/.test(uid) ? uid : '';
      };
      const kickMsgMember = async (target, row, generation, uid, anchor) => {
        const key = msgKickKey(target, uid);
        if (!msgKickTargetCurrent(target, generation)) return;
        if (groupSettingsState.mutating || msgKickInFlight.has(key)) return toast('正在处理群管理操作，请稍候');
        if (msgKickMemberId(row, target) !== uid || row.dataset.msgMid !== anchor) {
          return toast('消息或成员身份已变化，请重新打开菜单');
        }
        msgKickInFlight.add(key);
        try {
          const result = await groupSettingsRequest({target}, 'message/group-members/remove', {
            member_openids:[uid], anchor_message_id:anchor,
          });
          if (!msgKickTargetCurrent(target, generation)) return;
          const removed = applyMsgRemovedMembersResult(target, generation, result, [uid]);
          if (!removed.has(uid)) {
            toast('成员移除结果未确认，请刷新成员列表');
            return;
          }
          toast('成员已移除' + msgRecallResultText(result));
          void loadMsgChats(true);
        } catch (error) {
          if (!msgKickTargetCurrent(target, generation)) return;
          if (error.status === 401) showAuthError(error);
          else toast(error.data?.message || error.data?.error || '成员移除失败，请刷新成员列表确认', 5000);
        } finally {
          msgKickInFlight.delete(key);
        }
      };
      const msgKickMenuItem = (row) => {
        const target = captureGroupTarget();
        const generation = msgMemberOperationContext();
        if (!target || !msgKickTargetCurrent(target, generation)) return null;
        const uid = msgKickMemberId(row, target);
        const anchor = row?.dataset.msgMid;
        if (!uid || !anchor) return null;
        return {label:'踢出用户', danger:true, action:() => { void kickMsgMember(target, row, generation, uid, anchor); }};
      };
      const buildMsgRowContextItems = (row) => {
        if (!row) return [];
        const mid = row.dataset.msgMid;
        const uid = row.dataset.msgUid;
        const nick = row.dataset.msgNick;
        const isSelf = row.dataset.msgSelf === '1';
        const content = row.dataset.msgContent || '';
        const refidx = row.dataset.msgRefidx || '';
        const optimistic = msgState.optimisticSends.get(row.dataset.msgOptimistic || '');
        const protectedRole = !isSelf && ['owner', 'admin'].includes(String(row.dataset.msgRole || '').toLowerCase());
        const canMute = !isSelf && msgState.chatType === 'group' && uid && msgState.botIsAdmin && row.dataset.msgRole === 'member' && row.dataset.msgBot !== '1' && !protectedRole;
        const canRecall = canRecallMsgRow(row);
        const items = [];
        if (!isSelf && msgState.chatType === 'group' && uid) items.push({label:'@' + (nick || 'TA'), action:() => atMember(uid, nick)});
        if (canMute) {
          items.push({label:'禁言', action:() => openMuteDialog(uid, nick)});
          const mute = msgState.mutes.get(uid);
          const expires = Number(mute?.mute_expire_ts || 0);
          if (mute && (!expires || expires > Date.now() / 1000)) items.push({label:'解除禁言', action:() => unmuteMember(uid, nick)});
        }
        const kick = msgKickMenuItem(row);
        if (kick) items.push(kick);
        if (items.length && !isSelf) items.push({sep:true});
        if (mid && (!optimistic || (optimistic.status || row.dataset.msgSendStatus) === 'sent')) items.push({label:'引用', action:() => setMsgQuote(mid, uid, nick, content, refidx)});
        if (content) items.push({label:'复制', action:() => copyMsgText(content, row)});
        if (canRecall) items.push({label:'撤回', danger:true, action:() => recallMessages([mid], row)});
        const rawKey = row.dataset.msgRawKey || '';
        if (rawKey && Object.prototype.hasOwnProperty.call(window._msgRaw || {}, rawKey)) items.push({label:'原始数据', action:() => {
          $('msg-raw-content').textContent = formatMsgRaw(window._msgRaw?.[rawKey]);
          $('msg-raw-copy').textContent = '复制';
          setMsgModal('msg-raw-modal', true);
        }});
        if (mid) items.push({sep:true});
        items.push({label:'多选', action:() => { enterMultiMode(); if (canRecall) toggleMsgSelect(row, mid); }});
        return items;
      };
      const atMember = (uid, nick) => {
        if (!uid) return;
        // QQ 官方群聊提及只支持 Markdown 消息，自动切换到 Markdown 类型
        if (msgState.sendType !== 'markdown' && msgState.sendType !== 'text') { toast('请先切换到文本或 Markdown 类型再 @ 成员'); return; }
        if (msgState.sendType !== 'markdown') {
          msgState.sendType = 'markdown';
          $('msg-composer-tabs').querySelectorAll('[data-msg-type]').forEach((x) => x.classList.toggle('active', x.dataset.msgType === 'markdown'));
          renderMsgExtra();
        }
        insertComposerMention(uid, nick);
        toast(`已插入 @${nick || '用户'}（将以 Markdown 发送）`);
      };
      const removeQuoteMention = () => {
        getComposerEditor()?.querySelectorAll('[data-composer-quote-mention="1"]').forEach((node) => {
          const spacer = node._composerMentionSpace;
          node.remove();
          if (spacer?.parentNode && String(spacer.nodeValue || '').startsWith('\u00a0')) {
            spacer.nodeValue = spacer.nodeValue.slice(1);
            if (!spacer.nodeValue) spacer.remove();
          }
        });
        msgState.composerSelection = null;
      };
      const insertComposerMention = (userId, nickname = '', quote = false) => {
        const id = String(userId || '').trim();
        const editor = getComposerEditor();
        if (!editor || (id !== 'all' && !mentionIdPattern.test(id))) return;
        const profile = msgState.profiles?.[id] || {};
        const name = id === 'all' ? '全体成员'
          : displayMsgNickname({user_id:id, nickname, nickname_blank:isBlankMsgNickname(nickname)}, profile, '用户');
        editor.focus();
        const range = quote ? document.createRange() : restoreComposerSelection();
        if (!range) return;
        if (quote) {
          const lastCard = msgState.composerAttachment || msgState.quote?.preview;
          if (!editor.contains(lastCard)) return;
          range.setStartAfter(lastCard);
          range.collapse(true);
        } else {
          range.deleteContents();
          syncComposerDraftItems();
        }
        const node = document.createElement('span');
        node.className = 'composer-mention';
        node.dataset.composerMention = id;
        if (quote) node.dataset.composerQuoteMention = '1';
        node.contentEditable = 'false';
        node.textContent = `@${name}`;
        range.insertNode(node);
        const spacer = document.createTextNode('\u00a0');
        node._composerMentionSpace = spacer;
        node.after(spacer);
        range.setStartAfter(spacer);
        range.collapse(true);
        const selection = window.getSelection?.();
        selection?.removeAllRanges();
        selection?.addRange(range);
        msgState.composerSelection = range.cloneRange();
      };
      const composerMentionPicker = {scope:'', signature:'', dismissed:'', items:[], index:0, composing:false, frame:null, roles:new Map()};
      const composerMentionScope = () => JSON.stringify([msgState.chatId, msgState.chatAppid]);
      const closeComposerMentionPicker = (dismiss = false) => {
        if (dismiss) composerMentionPicker.dismissed = composerMentionPicker.signature;
        composerMentionPicker.scope = '';
        composerMentionPicker.signature = '';
        composerMentionPicker.items = [];
        const menu = $('msg-mention-picker');
        if (menu) { menu.hidden = true; menu.replaceChildren(); }
        const editor = getComposerEditor();
        editor?.setAttribute('aria-expanded', 'false');
        editor?.removeAttribute('aria-activedescendant');
      };
      const composerMentionContext = () => {
        const editor = getComposerEditor();
        if (composerMentionPicker.composing || !editor || document.activeElement !== editor
          || msgState.chatType !== 'group' || !msgState.chatId || msgState.chatRemoved
          || composerHasMedia() || !['text','markdown'].includes(msgState.sendType)
          || activeView !== 'messages' || document.visibilityState === 'hidden') return null;
        const selection = window.getSelection?.();
        if (!selection?.rangeCount || !selection.isCollapsed) return null;
        const caret = selection.getRangeAt(0);
        let node = caret.startContainer, offset = caret.startOffset;
        if (node.nodeType === Node.ELEMENT_NODE) {
          node = node.childNodes[offset - 1];
          if (!node || node.nodeType !== Node.TEXT_NODE) return null;
          offset = String(node.nodeValue || '').length;
        }
        if (node.nodeType !== Node.TEXT_NODE || !editor.contains(node)
          || node.parentElement?.closest('[data-composer-mention],[data-composer-image]')) return null;
        const before = String(node.nodeValue || '').slice(0, offset);
        const match = /@([^\s@<>]{0,64})$/.exec(before);
        if (!match || before[match.index - 1] === '<') return null;
        const range = document.createRange();
        range.setStart(node, match.index);
        range.setEnd(node, offset);
        const scope = composerMentionScope();
        const prefix = document.createRange();
        prefix.selectNodeContents(editor);
        prefix.setEnd(node, offset);
        return {range, query:match[1], scope, signature:JSON.stringify([scope, prefix.toString()])};
      };
      const composerMentionCandidates = (query) => {
        const wanted = String(query || '').toLocaleLowerCase();
        const currentAppid = String(msgState.chatAppid || '');
        const role = composerMentionPicker.roles.get(JSON.stringify([msgState.chatId, currentAppid]));
        const items = [{id:'all', name:'全体成员', nickname:'', detail:role === 'member' || (!role && !msgState.botIsAdmin) ? '需机器人为群管理员' : '群内所有成员', disabled:role === 'member'}];
        Object.entries(msgState.profiles || {}).forEach(([id, profile]) => {
          if (!mentionIdPattern.test(id) || !profile || typeof profile !== 'object'
            || (profile.appid && String(profile.appid) !== currentAppid)
            || (profile.group_id && String(profile.group_id) !== msgState.chatId)
            || (profile.group_openid && String(profile.group_openid) !== msgState.chatId)) return;
          const name = validMsgNickname(profile.nickname || profile.username, id);
          const blank = profile.nickname_blank || isBlankMsgNickname(profile.nickname || profile.username);
          if (!name && !blank) return;
          const avatar = safeMediaUrl(profile.avatar) || safeMediaUrl(profile.avatar_url)
            || (currentAppid ? userAvatarUrl(id, currentAppid) : '');
          items.push({id, name:name || '空白昵称', nickname:name || '\u00a0', avatar, detail:'群成员', disabled:false});
        });
        return items.filter((item) => !wanted || item.name.toLocaleLowerCase().includes(wanted) || (wanted.length >= 5 && item.id.toLocaleLowerCase().includes(wanted)));
      };
      const positionComposerMentionPicker = () => {
        const menu = $('msg-mention-picker');
        if (!menu || menu.hidden) return;
        const context = composerMentionContext();
        if (!context || context.scope !== composerMentionPicker.scope) return closeComposerMentionPicker();
        const rect = context.range.getBoundingClientRect();
        const anchor = rect.height ? rect : getComposerEditor().getBoundingClientRect();
        const width = Math.min(260, Math.max(180, window.innerWidth - 20));
        menu.style.width = `${width}px`;
        const height = menu.getBoundingClientRect().height;
        const left = Math.max(10, Math.min(anchor.left, window.innerWidth - width - 10));
        let top = anchor.top - height - 8;
        if (top < 10) top = anchor.bottom + 8;
        top = Math.max(10, Math.min(top, window.innerHeight - height - 10));
        menu.style.left = `${left}px`;
        menu.style.top = `${top}px`;
      };
      const selectComposerMentionItem = (index) => {
        const item = composerMentionPicker.items[index];
        const context = composerMentionContext();
        if (!item || item.disabled || !context || context.signature !== composerMentionPicker.signature) return;
        if (item.id === 'all' && composerMentionPicker.roles.get(JSON.stringify([msgState.chatId, msgState.chatAppid])) === 'member') return updateComposerMentionPicker();
        const range = context.range.cloneRange();
        closeComposerMentionPicker();
        msgState.composerSelection = range;
        msgState.sendType = 'markdown';
        $('msg-composer-tabs')?.querySelectorAll('[data-msg-type]').forEach((button) => button.classList.toggle('active', button.dataset.msgType === 'markdown'));
        renderMsgExtra();
        insertComposerMention(item.id, item.nickname);
      };
      const highlightComposerMentionItem = (index) => {
        const menu = $('msg-mention-picker');
        composerMentionPicker.index = index;
        menu?.querySelectorAll('[data-mention-index]').forEach((button) => {
          const selected = Number(button.dataset.mentionIndex) === index;
          button.classList.toggle('active', selected);
          button.setAttribute('aria-selected', String(selected));
        });
        const active = menu?.querySelector(`[data-mention-index="${index}"]`);
        if (active) {
          getComposerEditor()?.setAttribute('aria-activedescendant', active.id);
          active.scrollIntoView({block:'nearest'});
        } else getComposerEditor()?.removeAttribute('aria-activedescendant');
      };
      const updateComposerMentionPicker = () => {
        const context = composerMentionContext();
        const menu = $('msg-mention-picker');
        if (!context || !menu) return closeComposerMentionPicker();
        if (composerMentionPicker.dismissed === context.signature) return closeComposerMentionPicker();
        const previousId = composerMentionPicker.items[composerMentionPicker.index]?.id;
        const items = composerMentionCandidates(context.query);
        composerMentionPicker.items = items;
        composerMentionPicker.scope = context.scope;
        composerMentionPicker.signature = context.signature;
        composerMentionPicker.dismissed = '';
        menu.innerHTML = '<div class="msg-mention-heading">提及</div><div class="msg-mention-options">' + (items.length ? items.map((item, index) =>
          `<button type="button" id="msg-mention-option-${index}" class="msg-mention-item" role="option" tabindex="-1" data-mention-index="${index}" aria-selected="false"${item.disabled ? ' disabled aria-disabled="true"' : ''}><span class="msg-mention-avatar${item.id === 'all' ? ' everyone' : ''}" aria-hidden="true">${item.id === 'all' ? '@' : avatarHtml(item.avatar, Array.from(item.name)[0] || '·')}</span><span class="msg-mention-copy"><strong>${esc(item.name)}</strong><small>${esc(item.detail)}</small></span></button>`
        ).join('') : '<div class="msg-mention-empty" role="status">暂无匹配的成员</div>') + '</div>';
        menu.hidden = false;
        getComposerEditor()?.setAttribute('aria-expanded', 'true');
        let index = items.findIndex((item) => item.id === previousId && !item.disabled);
        if (index < 0) index = items.findIndex((item) => !item.disabled);
        highlightComposerMentionItem(index);
        positionComposerMentionPicker();
      };
      const scheduleComposerMentionPicker = () => {
        if (composerMentionPicker.frame !== null) return;
        composerMentionPicker.frame = requestAnimationFrame(() => { composerMentionPicker.frame = null; updateComposerMentionPicker(); });
      };
      const handleComposerMentionKeydown = (event) => {
        const menu = $('msg-mention-picker');
        if (!menu || menu.hidden || event.isComposing || composerMentionPicker.composing || event.keyCode === 229) return false;
        if (event.key === 'Escape') { event.preventDefault(); closeComposerMentionPicker(true); return true; }
        if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return false;
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
          event.preventDefault();
          const eligible = composerMentionPicker.items.map((item, index) => item.disabled ? -1 : index).filter((index) => index >= 0);
          if (eligible.length) {
            const position = eligible.indexOf(composerMentionPicker.index);
            highlightComposerMentionItem(eligible[(position + (event.key === 'ArrowDown' ? 1 : -1) + eligible.length) % eligible.length]);
          }
          return true;
        }
        if (event.key === 'Enter') {
          event.preventDefault();
          selectComposerMentionItem(composerMentionPicker.index);
          return true;
        }
        return false;
      };
      const placeCaretAfterComposerCard = (card) => {
        const editor = getComposerEditor();
        editor.focus();
        const selection = window.getSelection();
        const range = document.createRange();
        if (card.nextSibling) {
          range.setStartAfter(card);
        } else {
          // A terminal noneditable block needs editable text for Chrome to enter the draft.
          const space = document.createTextNode('\u00a0');
          card._composerCaretSpace = space;
          card.after(space);
          range.setStart(space, 1);
        }
        range.collapse(true);
        selection.removeAllRanges();
        selection.addRange(range);
        saveComposerSelection();
      };
      const removeComposerCard = (card) => {
        if (!card) return;
        const space = card._composerCaretSpace;
        if (space?.parentNode && space.data.startsWith('\u00a0')) {
          space.deleteData(0, 1);
          if (!space.length) space.remove();
        }
        card.remove();
      };
      const clearMsgQuote = () => {
        removeComposerCard(msgState.quote?.preview);
        removeQuoteMention();
        msgState.quote = null;
      };
      const syncComposerDraftItems = () => {
        const editor = getComposerEditor();
        if (!editor) return;
        const quote = msgState.quote?.preview;
        const attachment = msgState.composerAttachment;
        if (msgState.quote && !editor.contains(quote)) clearMsgQuote();
        if (attachment && !editor.contains(attachment)) clearComposerMedia();
        for (const node of editor.querySelectorAll('[data-composer-quote="1"], [data-composer-attachment="1"]')) {
          if (node !== quote && node !== attachment) node.remove();
        }
      };
      const deleteComposerCardAtCaret = (forward) => {
        const editor = getComposerEditor();
        const selection = window.getSelection();
        if (!editor || !selection?.rangeCount) return false;
        const range = selection.getRangeAt(0);
        if (!range.collapsed) {
          if (range.startContainer !== editor || range.startOffset !== 0
            || range.endContainer !== editor || range.endOffset !== editor.childNodes.length) return false;
          editor.replaceChildren();
          syncComposerDraftItems();
          syncComposerImageState();
          saveComposerSelection();
          return true;
        }
        const {startContainer, startOffset} = range;
        if (!editor.contains(startContainer) || (!forward && startContainer.nodeType === Node.TEXT_NODE && startOffset > 1)) return false;
        const items = [
          [msgState.composerAttachment, clearComposerMedia],
          [msgState.quote?.preview, clearMsgQuote],
        ];
        const quoteMentionSelector = '[data-composer-quote-mention="1"]';
        for (const [card, remove] of items) {
          if (!card || !editor.contains(card)) continue;
          let mention = null;
          if (forward) {
            if (startContainer !== card.parentNode || startContainer.childNodes[startOffset] !== card) continue;
            if (card === msgState.quote?.preview) mention = editor.querySelector(quoteMentionSelector);
          } else {
            const prefix = document.createRange();
            prefix.setStartAfter(card);
            prefix.collapse(true);
            if (prefix.comparePoint(startContainer, startOffset) < 0) continue;
            prefix.setEnd(startContainer, startOffset);
            const fragment = prefix.cloneContents();
            mention = fragment.querySelector(quoteMentionSelector);
            mention?.remove();
            const atCaretSpace = startContainer === card._composerCaretSpace && startOffset === 1;
            if (fragment.querySelector('br, [contenteditable="false"]')
              || (fragment.textContent !== '' && !((mention || atCaretSpace) && fragment.textContent === '\u00a0'))) continue;
          }
          if (mention) {
            removeQuoteMention();
            if (!forward) placeCaretAfterComposerCard(card);
            else saveComposerSelection();
            return true;
          }
          remove();
          saveComposerSelection();
          return true;
        }
        return false;
      };
      const renderMsgQuotePreview = () => {
        const quote = msgState.quote;
        if (!quote) return;
        if (!getComposerEditor()?.contains(quote.preview)
          || quote.chatId !== msgState.chatId || quote.chatType !== msgState.chatType || quote.appid !== msgState.chatAppid) {
          clearMsgQuote();
          return;
        }
        const previewText = quote.preview.querySelector('#msg-quote-text');
        const index = buildMsgReferenceIndex(msgState.historyData?.messages || msgState.messages, {}, msgState.profiles);
        const summary = index.get(quote.id) || msgQuoteSummary({user_id:quote.userId, nickname:quote.name, nickname_blank:quote.nickname_blank, content:quote.text}, msgState.profiles);
        quote.name = summary.nickname;
        quote.nickname_blank = summary.nickname_blank;
        quote.text = summary.content;
        const excerpt = esc(plainMsgPreview(summary.content) || '（空消息）');
        previewText.innerHTML = `<span class="msg-quote-name">${esc(summary.nickname)}</span><span class="msg-quote-content" title="${excerpt}">${excerpt}</span>`;
        getComposerEditor()?.querySelectorAll('[data-composer-quote-mention="1"]').forEach((node) => {
          node.textContent = `@${summary.nickname}`;
        });
      };
      const setMsgQuote = (messageId, userId, nickname, quotedText = '', refidx = '') => {
        const id = String(messageId || '').trim();
        const editor = getComposerEditor();
        const preview = $('msg-quote-template')?.content.firstElementChild?.cloneNode(true);
        if (!id || !editor || !preview) return;
        const uid = String(userId || '').trim();
        const index = buildMsgReferenceIndex([...(msgState.historyData?.messages || []), ...msgState.messages], {}, msgState.profiles);
        const summary = index.get(id) || msgQuoteSummary({user_id:uid, nickname, content:quotedText}, msgState.profiles);
        clearMsgQuote();
        editor.prepend(preview);
        msgState.quote = {id, refidx:String(refidx || summary.refidx || '').trim(), userId:uid || summary.user_id, name:summary.nickname, nickname_blank:summary.nickname_blank, text:summary.content, chatId:msgState.chatId, chatType:msgState.chatType, appid:String(msgState.chatAppid || ''), preview};
        renderMsgQuotePreview();
        if (msgState.quote.userId && msgState.chatType === 'group') {
          msgState.sendType = 'markdown';
          $('msg-composer-tabs')?.querySelectorAll('[data-msg-type]').forEach((x) => x.classList.toggle('active', x.dataset.msgType === 'markdown'));
          renderMsgExtra();
          insertComposerMention(msgState.quote.userId, summary.nickname, true);
        } else {
          placeCaretAfterComposerCard(msgState.composerAttachment || preview);
        }
      };
      const copyMsgText = async (text, row = null, {exact = false, notify = true, current = null} = {}) => {
        let copyText = String(text ?? '');
        if (!exact) {
          try {
            const selection = window.getSelection ? window.getSelection() : null;
            const selected = selection && !selection.isCollapsed ? String(selection.toString() || '') : '';
            const selectedInRow = selected && row && selection.anchorNode && selection.focusNode
              ? row.contains(selection.anchorNode) && row.contains(selection.focusNode)
              : Boolean(selected && !row);
            if (selected && selectedInRow) copyText = selected;
          } catch (_) {}
          if (!copyText.trim() && row) copyText = String(row.querySelector('.msg-bubble')?.innerText || '');
          copyText = copyText.trim();
        }
        if (!copyText) { if (notify) toast('没有可复制的消息内容'); return false; }
        try {
          let copied = false;
          if (navigator.clipboard?.writeText && window.isSecureContext) {
            try { await navigator.clipboard.writeText(copyText); copied = true; } catch (_) {}
          }
          if (!copied) {
            // 剪贴板权限提示可能迟于关闭或切换会话，此时不能在新窗口执行旧链接的备用复制。
            if (current && !current()) return false;
            const previousFocus = document.activeElement;
            const ta = document.createElement('textarea');
            ta.value = copyText;
            ta.style.position = 'fixed';
            ta.style.left = '-9999px';
            const copyHost = activeMsgModal()?.querySelector('[role=dialog]') || document.querySelector('dialog[open]') || document.body;
            copyHost.appendChild(ta);
            try {
              ta.focus();
              ta.select();
              ta.setSelectionRange(0, ta.value.length);
              if (!document.execCommand('copy')) throw new Error('clipboard_failed');
            } finally {
              ta.remove();
              previousFocus?.focus({preventScroll:true});
            }
          }
          if (notify) toast('已复制');
          return true;
        } catch (_) { if (notify) toast('复制失败，请重试'); return false; }
      };
      const enterMultiMode = () => {
        msgState.multi = true; msgState.selected.clear();
        $('msg-multi-bar').hidden = false;
        $('msg-multi-count').textContent = '已选 0 条';
        $('msg-body').classList.add('multi-mode');
        $('msg-body').querySelectorAll('.msg-row').forEach((row) => row.classList.add('multi-mode'));
      };
      const exitMultiMode = () => {
        msgState.multi = false; msgState.selected.clear();
        $('msg-multi-bar').hidden = true;
        $('msg-body').classList.remove('multi-mode');
        $('msg-body').querySelectorAll('.msg-row').forEach((row) => { row.classList.remove('multi-mode'); row.classList.remove('selected'); });
      };
      const normalizeMsgIdentity = (value) => String(value ?? '')
        .replace(/[\u200b-\u200d\ufeff]/g, '')
        .trim();
      const msgExplicitMessageId = (message) => normalizeMsgIdentity(message?.message_id ?? message?.messageId);
      const msgMessageKey = (message) => normalizeMsgIdentity(
        message?.message_id ?? message?.messageId ?? (message?.id || ''),
      );
      const msgIdentityHash = (value) => {
        let hash = 2166136261;
        const text = String(value || '');
        for (let index = 0; index < text.length; index += 1) {
          hash ^= text.charCodeAt(index);
          hash = Math.imul(hash, 16777619);
        }
        return (hash >>> 0).toString(16).padStart(8, '0');
      };
      const msgHasHistoryOrder = (message) => typeof message?.history_origin === 'string'
        && /^[A-Za-z0-9_-]{1,32}$/.test(message.history_origin)
        && Number.isSafeInteger(message.history_order) && message.history_order > 0;
      const sortMsgMessagesForPaging = (messages) => {
        // 按数据库主键截取连续页，避免迟到消息因显示时间较早被裁掉。撤回筛选沿用独立游标。
        if (msgState.recalledOnly || messages.length < 2) return messages;
        const saved = [], pending = [], positions = new Map();
        for (const message of messages) {
          const id = Number(message.id);
          if (Number.isSafeInteger(id) && id > 0) {
            saved.push(message);
            continue;
          }
          if (msgHasHistoryOrder(message)) {
            if (!positions.has(message.history_origin)) positions.set(message.history_origin, []);
            positions.get(message.history_origin).push(pending.length);
          }
          pending.push(message);
        }
        saved.sort((left, right) => left.id - right.id);
        // 未落库消息仅在同一进程的原有位置间排序，不跨来源比较接收序号。
        for (const indexes of positions.values()) {
          if (indexes.length < 2) continue;
          const ordered = indexes.map((index) => pending[index]).sort((a, b) => a.history_order - b.history_order);
          indexes.forEach((index, i) => { pending[index] = ordered[i]; });
        }
        return saved.concat(pending);
      };
      const msgMessageIdentityKeys = (message) => {
        if (!message || typeof message !== 'object') return [];
        const keys = [];
        const primary = msgExplicitMessageId(message);
        if (primary) keys.push(`id:${primary}`);
        const rowId = Number(message.id);
        const hasRow = Number.isSafeInteger(rowId) && rowId > 0;
        if (message.appid && (hasRow || msgHasHistoryOrder(message))) {
          const scope = msgScopeKey(message.chat_type || msgState.chatType, message._session || message.chat_id || msgState.chatId, message.appid);
          if (hasRow) keys.push(`row:${scope}:${rowId}`);
          if (msgHasHistoryOrder(message)) keys.push(`history:${scope}:${message.history_origin}:${message.history_order}`);
        }
        if (keys.length) return keys;
        const isOfficial = String(message.source || '').trim().toLowerCase() === 'qq_official';
        const sessionId = normalizeMsgIdentity(message._session || msgState.chatId);
        const userId = normalizeMsgIdentity(message.user_id);
        if (isOfficial) {
          let rawPayload = message.raw_message;
          if (typeof rawPayload === 'string') {
            try { rawPayload = JSON.parse(rawPayload); } catch (_) { rawPayload = null; }
          }
          if (rawPayload && typeof rawPayload === 'object' && sessionId) {
            const payloads = [rawPayload];
            ['d', 'data', 'message', 'payload'].forEach((field) => {
              const nested = rawPayload[field];
              if (nested && typeof nested === 'object' && !Array.isArray(nested)) payloads.push(nested);
            });
            payloads.forEach((payload) => {
              ['seq_in_channel', 'seq', 'msg_seq'].forEach((field) => {
                const sequence = normalizeMsgIdentity(payload[field]);
                if (sequence && sequence !== '0') {
                  keys.push(`seq:${sessionId}:${userId}:${field}:${sequence}`);
                }
              });
            });
          }
          const directSequence = normalizeMsgIdentity(message.msg_seq);
          if (directSequence && sessionId) keys.push(`seq:${sessionId}:${userId}:msg_seq:${directSequence}`);
          // 原始内容指纹只作为无可靠 ID/序号时的兜底；不能吞掉同文不同 ID 的消息。
          const raw = String(message.raw_message || '').trim();
          if (!keys.length && raw && sessionId && !raw.endsWith('...[已截断]')) keys.push(`raw:${sessionId}:${userId}:${msgIdentityHash(raw)}`);
        }
        return keys;
      };
      const msgMessagesMatch = (left, right) => {
        const leftId = msgExplicitMessageId(left);
        const rightId = msgExplicitMessageId(right);
        if (leftId && rightId) return leftId === rightId;
        if (msgHasHistoryOrder(left) && msgHasHistoryOrder(right)
          && (left.history_origin !== right.history_origin || left.history_order !== right.history_order)
          && !(Number(left.id) > 0 && Number(left.id) === Number(right.id))) return false;
        // 接收标记可把实时项和落库项对齐，但不能据此合并两条不同的数据库记录。
        if (Number(left?.id) > 0 && Number(right?.id) > 0 && Number(left.id) !== Number(right.id)) return false;
        const leftKeys = msgMessageIdentityKeys(left);
        const rightKeys = new Set(msgMessageIdentityKeys(right));
        return leftKeys.some((key) => rightKeys.has(key));
      };
      const msgMessageSortTimestamp = (message) => {
        const seconds = Number(message?.ts || 0);
        if (Number.isFinite(seconds) && seconds > 0) return seconds;
        const raw = String(message?.timestamp || '').trim();
        const numeric = Number(raw);
        if (raw && Number.isFinite(numeric) && numeric > 0) return numeric;
        const parsed = Date.parse(raw);
        return Number.isFinite(parsed) ? parsed / 1000 : 0;
      };
      const sortMsgMessagesByHistoryOrder = (messages) => {
        const entries = (Array.isArray(messages) ? messages : [])
          .map((message, index) => ({
            message,
            index,
            ts:msgMessageSortTimestamp(message),
            rowId:Number(message?.id || 0),
            sequence:String(message?.source || '').trim().toLowerCase() === 'qq_official'
              ? Number(message?.msg_seq || 0) : 0,
          }))
          .sort((left, right) => left.ts - right.ts || left.index - right.index);
        // 同秒优先比较同一进程的接收序号。跨进程只比较数据库主键，未落库项放在已落库项之后。
        for (let start = 0; start < entries.length;) {
          let end = start + 1;
          while (end < entries.length && entries[end].ts === entries[start].ts) end += 1;
          if (end === start + 1) { start = end; continue; }
          const group = entries.slice(start, end);
          const sameOrigin = group.length > 1 && group.every(({message}) =>
            msgHasHistoryOrder(message) && message.history_origin === group[0].message.history_origin);
          const rowOrder = ({rowId}) => Number.isSafeInteger(rowId) && rowId > 0 ? rowId : Infinity;
          if (sameOrigin) group.sort((left, right) => left.message.history_order - right.message.history_order || left.index - right.index);
          else if (group.some((entry) => Number.isFinite(rowOrder(entry)))) {
            group.sort((left, right) => rowOrder(left) - rowOrder(right) || left.index - right.index);
          } else if (group.every(({sequence}) => Number.isSafeInteger(sequence) && sequence > 0)) {
            group.sort((left, right) => left.sequence - right.sequence || left.index - right.index);
          }
          entries.splice(start, group.length, ...group);
          start = end;
        }
        return entries.map((entry) => entry.message);
      };
      const msgIsRecalled = (message) => {
        const value = message?.recalled;
        return value === true || value === 1 || ['1', 'true', 'yes', 'on'].includes(String(value || '').trim().toLowerCase());
      };
      const mergeMsgRecalledStates = (incoming, current = msgState.messages) => {
        const confirmed = msgConfirmedRecallScopes.get(msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid)) || new Set();
        const recalledKeys = new Set((Array.isArray(current) ? current : [])
          .filter((message) => msgIsRecalled(message))
          .map((message) => msgMessageKey(message))
          .filter(Boolean));
        return (Array.isArray(incoming) ? incoming : []).map((message) => {
          const key = msgMessageKey(message);
          const matches = (!message?.appid || String(message.appid) === msgState.chatAppid)
            && (!message?.chat_type || message.chat_type === msgState.chatType)
            && String(message?.chat_id || message?._session || msgState.chatId) === msgState.chatId;
          return matches && key && (recalledKeys.has(key) || confirmed.has(key)) && !msgIsRecalled(message)
            ? {...message, recalled:true}
            : message;
        });
      };
      const msgMediaItemUrl = (item) => String(item?.src || item?.url || item?.download_url || '').trim();
      const msgImgbedUrl = (value) => {
        try {
          const url = new URL(String(value || ''));
          return url.protocol === 'https:' && url.hostname === 'mantou-imgbed.pages.dev'
            && !url.username && !url.password && !url.search && !url.hash
            && (!url.port || url.port === '443') && url.pathname.startsWith('/file/') ? url.href : '';
        } catch (_) { return ''; }
      };
      const msgMediaItemName = (item) => String(item?.name || item?.filename || item?.file_name || '').trim();
      const msgMediaItemKind = (item) => {
        const type = String(item?.type || item?.media_type || '').trim().toLowerCase();
        const mime = String(item?.content_type || item?.mime_type || '').trim().toLowerCase();
        if (['图片','image','img'].includes(type) || mime.startsWith('image/')) return 'image';
        if (['视频','video'].includes(type) || mime.startsWith('video/')) return 'video';
        if (['语音','音频','audio','voice','record'].includes(type) || mime.startsWith('audio/') || mime === 'voice') return 'audio';
        return ['文件','file','document'].includes(type) || mime ? 'file' : type;
      };
      const msgMediaHasValue = (value) => value !== null && value !== undefined
        && (typeof value !== 'string' || Boolean(value.trim()));
      const msgMediaItems = (media) => {
        if (!media || typeof media !== 'object') return [];
        const source = Array.isArray(media) ? media : (Array.isArray(media.items) && media.items.length ? media.items : [media]);
        return source.filter((item) => item && typeof item === 'object' && !Array.isArray(item)).map((item) => {
          const result = {...item};
          ['items','_lanzou_archive','_lanzou_archives','_quark_archives','_imgbed_archives'].forEach((key) => delete result[key]);
          return result;
        }).filter((item) => Boolean(msgMediaItemUrl(item) || msgMediaItemName(item) || msgMediaItemKind(item)));
      };
      const msgMediaMetadataMatches = (left, right) => {
        const name = msgMediaItemName(left);
        if (!name || name !== msgMediaItemName(right)) return false;
        const leftKind = msgMediaItemKind(left), rightKind = msgMediaItemKind(right);
        if (leftKind && rightKind && leftKind !== rightKind) return false;
        if (msgMediaHasValue(left.size) && msgMediaHasValue(right.size)) {
          const leftSize = Number(left.size), rightSize = Number(right.size);
          if (Number.isFinite(leftSize) && Number.isFinite(rightSize) ? leftSize !== rightSize : String(left.size) !== String(right.size)) return false;
        }
        return true;
      };
      const mergeMsgMediaItems = (existing, incoming) => {
        const items = msgMediaItems(existing), nextItems = msgMediaItems(incoming);
        const oldCount = items.length, matched = new Set(), incomingIndexes = [];
        const matchAll = (matches) => nextItems.forEach((item, nextIndex) => {
          if (Number.isInteger(incomingIndexes[nextIndex])) return;
          const index = items.findIndex((old, i) => i < oldCount && !matched.has(i) && matches(old, item, i));
          if (index >= 0) {
            incomingIndexes[nextIndex] = index;
            matched.add(index);
          }
        });
        // Resolve specific URLs first, so a missing URL cannot consume another item's slot.
        matchAll((old, item) => Boolean(msgMediaItemUrl(item)) && msgMediaItemUrl(old) === msgMediaItemUrl(item));
        matchAll((old, item) => (!msgMediaItemUrl(item) || !msgMediaItemUrl(old)) && msgMediaMetadataMatches(old, item));
        nextItems.forEach((item, nextIndex) => {
          const index = incomingIndexes[nextIndex];
          if (!Number.isInteger(index)) {
            incomingIndexes[nextIndex] = items.length;
            items.push({...item});
            return;
          }
          Object.entries(item).forEach(([key, value]) => {
            if (msgMediaHasValue(value) && !msgMediaHasValue(items[index][key])) items[index][key] = value;
          });
          if (typeof item.imgbed_status === 'string') items[index].imgbed_status = item.imgbed_status;
          const savedUrl = msgImgbedUrl(item.imgbed_url);
          if (savedUrl) items[index].imgbed_url = savedUrl;
        });
        return {items, incomingIndexes};
      };
      const mergeMsgRealtimeMedia = (existing, incoming) => {
        if (!existing || typeof existing !== 'object') return incoming;
        const {items, incomingIndexes} = mergeMsgMediaItems(existing, incoming);
        if (!items.length) return existing;
        const result = Array.isArray(existing) ? {} : {...existing};
        if (!Array.isArray(incoming)) Object.entries(incoming).forEach(([key, value]) => {
          if (key === 'items' || key === 'text_segments' || !msgMediaHasValue(value) || msgMediaHasValue(result[key])) return;
          result[key] = value;
        });
        if (!Array.isArray(result.text_segments) || !result.text_segments.length) {
          if (Array.isArray(incoming?.text_segments)) result.text_segments = incoming.text_segments.map((part) => {
            if (!Number.isInteger(part?.media_index)) return part;
            const index = incomingIndexes[part.media_index];
            return Number.isInteger(index) ? {...part, media_index:index} : part;
          });
        }
        // The first item remains the existing slot zero; later metadata cannot replace its URL.
        ['type','media_type','src','url','download_url','name','filename','file_name','content_type','mime_type','size','width','height','optimistic_data','imgbed_url','imgbed_status'].forEach((key) => {
          if (Object.prototype.hasOwnProperty.call(items[0], key)) result[key] = items[0][key];
          else delete result[key];
        });
        if (items.length > 1 || Array.isArray(existing.items) || Array.isArray(incoming?.items)) result.items = items;
        else delete result.items;
        ['_lanzou_archive','_lanzou_archives','_quark_archives','_imgbed_archives'].forEach((key) => delete result[key]);
        return result;
      };
      const mergeMsgRealtimeMessage = (existing, incoming) => {
        const merged = {...existing};
        if (Array.isArray(incoming?.reference_ids)) merged.reference_ids = incoming.reference_ids.slice(0, 8);
        if (typeof incoming?.reference_conflict === 'boolean') merged.reference_conflict = incoming.reference_conflict;
        if (typeof incoming?.is_bot === 'boolean') merged.is_bot = incoming.is_bot;
        const removedMembers = msgRemovedMemberNames(incoming);
        if (removedMembers.length) merged.system_members = removedMembers;
        const privateContact = msgPrivateContactScope(incoming?.user_id || existing?.user_id, incoming || {})
          && msgPrivateContactScope(existing?.user_id, existing || {});
        const oldNameState = privateContact ? msgNicknameState(existing, existing.user_id) : null;
        const newNameState = privateContact ? msgNicknameState(incoming, incoming?.user_id || existing.user_id) : null;
        ['user_id', 'nickname', 'content', 'timestamp', 'source', 'member_role', 'msg_seq', 'avatar', 'reference_id', 'refidx', 'chat_type', 'appid'].forEach((field) => {
          if (field === 'nickname' && privateContact) return;
          const next = incoming?.[field];
          const current = merged[field];
          if (next === null || next === undefined || next === '') return;
          if (field === 'member_role') {
            merged[field] = String(next).trim().toLowerCase();
          } else if (field === 'content') {
            if (!String(current || '').trim() || String(next).length > String(current || '').length) merged[field] = next;
          } else if (field === 'nickname') {
            const name = validMsgNickname(next, incoming?.user_id || merged.user_id);
            if (name && !validMsgNickname(current, merged.user_id)) merged[field] = name;
          } else if (!current) {
            merged[field] = next;
          }
        });
        if (privateContact && newNameState && preferMsgNicknameState(oldNameState, newNameState) === newNameState) {
          Object.assign(merged, newNameState);
        } else if (!privateContact && validMsgNickname(merged.nickname, merged.user_id)) merged.nickname_blank = false;
        else if (!privateContact && incoming?.nickname_blank) merged.nickname_blank = true;
        const oldRaw = String(merged.raw_message || '');
        const newRaw = String(incoming?.raw_message || '');
        if (newRaw.length > oldRaw.length) merged.raw_message = incoming.raw_message;
        const newPreview = incoming?.reference_preview;
        if (newPreview && typeof newPreview === 'object' && !Array.isArray(newPreview)
          && (!merged.reference_preview || newRaw.length > oldRaw.length)) merged.reference_preview = {...newPreview};
        const oldMedia = merged.media;
        const newMedia = incoming?.media;
        if (newMedia && typeof newMedia === 'object') merged.media = mergeMsgRealtimeMedia(oldMedia, newMedia);
        if (!merged.message_id && incoming?.message_id) merged.message_id = incoming.message_id;
        if (!merged.id && incoming?.id) merged.id = incoming.id;
        if (!msgHasHistoryOrder(merged) && msgHasHistoryOrder(incoming)) {
          merged.history_origin = incoming.history_origin;
          merged.history_order = incoming.history_order;
        }
        merged.is_self = Boolean(merged.is_self || incoming?.is_self);
        merged.recalled = Boolean(msgIsRecalled(merged) || msgIsRecalled(incoming));
        merged.ts = Math.max(Number(merged.ts || 0), Number(incoming?.ts || 0));
        return merged;
      };
      const dedupeMsgMessages = (messages) => {
        const seen = new Map();
        const result = [];
        (Array.isArray(messages) ? messages : []).forEach((message) => {
          const keys = msgMessageIdentityKeys(message);
          const duplicateIndex = keys.map((key) => seen.get(key))
            .find((index) => Number.isInteger(index) && msgMessagesMatch(result[index], message));
          if (!keys.length || !Number.isInteger(duplicateIndex)) {
            const index = result.length;
            keys.forEach((key) => seen.set(key, index));
            result.push(message);
            return;
          }
          const existing = result[duplicateIndex];
          if (!existing) return;
          result[duplicateIndex] = mergeMsgRealtimeMessage(existing, message);
          keys.forEach((key) => seen.set(key, duplicateIndex));
        });
        return result;
      };
      const msgMessageListsEqual = (left, right) => {
        const first = Array.isArray(left) ? left : [];
        const second = Array.isArray(right) ? right : [];
        if (first.length !== second.length) return false;
        return first.every((message, index) => {
          const other = second[index];
          if (!msgMessagesMatch(message, other)) return false;
          if (Number(message.id || 0) !== Number(other.id || 0) || message.ts !== other.ts
            || message.history_origin !== other.history_origin || message.history_order !== other.history_order) return false;
          if (String(message?.content || '') !== String(other?.content || '')) return false;
          if (JSON.stringify(msgRemovedMemberNames(message)) !== JSON.stringify(msgRemovedMemberNames(other))) return false;
          if (msgIsRecalled(message) !== msgIsRecalled(other)) return false;
          if (String(message?.raw_message || '') !== String(other?.raw_message || '')) return false;
          if (String(message?.nickname || '') !== String(other?.nickname || '')) return false;
          if (Boolean(message?.nickname_blank) !== Boolean(other?.nickname_blank)) return false;
          if (String(message?.avatar || '') !== String(other?.avatar || '')) return false;
          if (String(message?.reference_id || '') !== String(other?.reference_id || '')) return false;
          if (Boolean(message?.reference_conflict) !== Boolean(other?.reference_conflict) || JSON.stringify(message?.reference_ids || []) !== JSON.stringify(other?.reference_ids || [])) return false;
          if (String(message?.refidx || '') !== String(other?.refidx || '')) return false;
          if (JSON.stringify(message?.reference_preview || null) !== JSON.stringify(other?.reference_preview || null)) return false;
          return JSON.stringify(message?.media || null) === JSON.stringify(other?.media || null);
        });
      };
      const msgSendScopeIsCurrent = (entry) => entry.scopeGeneration === msgState.scopeGeneration
        && entry.consoleGeneration === consoleGeneration && entry.payload.appid === msgState.selectedAppid
        && entry.payload.appid === consoleAppid;
      const mergeOptimisticMessages = (chatId, messages) => {
        const id = String(chatId || '');
        const base = Array.isArray(messages) ? messages.slice() : [];
        const optimistic = [];
        Array.from(msgState.optimisticSends?.entries?.() || []).forEach(([entryId, entry]) => {
          if (!entry || !msgSendScopeIsCurrent(entry) || String(entry.chatId || '') !== id || entry.chatType !== msgState.chatType || String(entry.payload?.appid || '') !== msgState.chatAppid || !entry.message) return;
          if (entry.status === 'sent' && base.some((message) => msgMessagesMatch(message, entry.message))) {
            msgState.optimisticSends.delete(entryId);
            return;
          }
          // 较早的失败项留在下一条已确认回执之前，不因后发消息完成而跳到最下方。
          const anchor = entry.beforeConfirmed;
          const index = anchor ? base.findIndex((item) => msgMessagesMatch(item, anchor)) : -1;
          if (index >= 0) base.splice(index, 0, entry.message);
          else optimistic.push(entry.message);
        });
        return optimistic.length ? dedupeMsgMessages([...base, ...optimistic]) : base;
      };
      const createOptimisticSend = (payload) => {
        // 排队中的附件仍需使用原 File，不能为了腾出展示名额丢弃已接受的发送。
        if (msgState.optimisticSends.size >= 100) {
          const expired = [...msgState.optimisticSends.values()].find((item) => !msgSendScopeIsCurrent(item) || item.status !== 'pending');
          if (!expired) return null;
          msgState.optimisticSends.delete(expired.id);
        }
        const id = `web-${Date.now()}-${++msgState.optimisticSeq}`;
        const rawContent = String(payload.content || '');
        const imageParts = rawContent.split(composerImageMarker);
        const content = imageParts.join('').trim();
        const imageData = String(payload.image_data || '').trim();
        const imageUrl = safeImageSource(payload.image_url);
        const imageFile = typeof File !== 'undefined' && payload.image_file instanceof File ? payload.image_file : null;
        const imageBefore = imageParts.length > 1 ? imageParts[0].trim() : String(payload.image_before || '').trim();
        const imageAfter = imageParts.length > 1 ? imageParts.slice(1).join(composerImageMarker).trim() : String(payload.image_after || '').trim();
        const imageType = imageFile?.type || imageData.match(/^data:([^;,]+)/i)?.[1] || 'image/png';
         const mediaData = String(payload.media_data || '').trim();
         const mediaFile = typeof File !== 'undefined' && payload.media_file instanceof File ? payload.media_file : null;
         const mediaType = Number(payload.media_file_type || 4) === 2 ? '视频' : '文件';
        const mediaMime = String(payload.media_mime || '').trim();
        const mediaName = String(payload.media_name || '').trim() || '附件文件';
        const message = {
          message_id: id,
          optimistic_id: id,
          user_id: '',
          nickname: '我',
          content,
          timestamp: new Date().toISOString(),
          source: 'web_panel',
          chat_type: String(payload.chat_type || 'group'),
          appid: String(payload.appid || ''),
          is_self: true,
          reference_id: String(payload.quote_message_id || '').trim(),
          reference_preview: msgState.quote && msgState.quote.id === payload.quote_message_id && msgState.quote.chatId === payload.chat_id
            ? {message_id:msgState.quote.id, refidx:msgState.quote.refidx, user_id:msgState.quote.userId, nickname:msgState.quote.name, nickname_blank:msgState.quote.nickname_blank, content:msgState.quote.text} : null,
          media: imageData
            ? {type:'图片', content_type:imageType, optimistic_data:imageData, text:content, before_text:imageBefore, after_text:imageAfter}
            : (imageFile || imageUrl
              ? {type:'图片', content_type:imageType, src:imageFile ? browserMediaMarker(payload.browser_media_key) : imageUrl, text:content, before_text:imageBefore, after_text:imageAfter}
              : ((mediaData || mediaFile) ? {type:mediaType, content_type:mediaMime, name:mediaName, optimistic_data:mediaData, text:content} : null)),
        };
        const entry = {
          id,
          scopeGeneration:msgState.scopeGeneration,
          consoleGeneration,
          chatId: String(payload.chat_id || ''),
          chatType: String(payload.chat_type || 'group'),
          payload: {...payload},
          message,
          status: 'pending',
          createdAt: Date.now(),
        };
        msgState.optimisticSends.set(id, entry);
        return entry;
      };
      const renderOptimisticMessages = (chatId, returnLatest = false) => {
        if (String(msgState.chatId || '') !== String(chatId || '') || $('page-messages')?.hidden) return;
        if (msgState.historyWindow || msgQuoteJump.pending) {
          if (returnLatest) scrollMsgToBottom('auto');
          return;
        }
        const body = $('msg-body');
        if (!body) return;
        const previousTop = body.scrollTop || 0;
        const previousHeight = body.scrollHeight || 0;
        const followLatest = msgBodyNearBottom(body) || !msgState.renderedChatId;
        renderMsgMessages(
          {...(msgState.historyData || {}), messages:msgState.messages},
          {previousTop, previousHeight, toBottom:followLatest},
        );
      };
      const buildSendBody = (payload) => {
        const file = payload?.media_file;
        const imageFile = payload?.image_file;
        const hasMediaFile = file && typeof File !== 'undefined' && file instanceof File;
        const hasImageFile = imageFile && typeof File !== 'undefined' && imageFile instanceof File;
        if (!hasMediaFile && !hasImageFile) return JSON.stringify(payload || {});
        const form = new FormData();
        Object.entries(payload || {}).forEach(([key, value]) => {
          if (key === 'media_file' || key === 'image_file' || key === 'media_data' || (key === 'image_data' && hasImageFile) || value == null || value === '') return;
          form.append(key, typeof value === 'object' ? JSON.stringify(value) : String(value));
        });
        if (hasMediaFile) form.append('media_file', file, String(payload.media_name || file.name || 'attachment'));
        if (hasImageFile) form.append('image_file', imageFile, String(imageFile.name || 'image.png'));
        return form;
      };
      const resetComposer = () => {
        closeComposerMentionPicker();
        releaseComposerImagePreview();
        const editor = getComposerEditor();
        if (editor) editor.replaceChildren();
        msgState.quote = null;
        msgState.pastedImage = null;
        msgState.pastedImageFile = null;
        msgState.pastedImageSource = '';
        msgState.composerSelection = null;
        clearComposerMedia();
        $('msg-input-box')?.classList.remove('has-inline-image');
        const file = $('msg-img-file');
        if (file) file.value = '';
      };
      const finishOptimisticSend = async (entry) => {
        const {chatType, chatId, payload} = entry;
        const isPending = () => msgSendScopeIsCurrent(entry) && msgState.optimisticSends.get(entry.id) === entry
          && entry.status === 'pending';
        if (!isPending()) return;
        let result;
        try {
          if (payload.browser_media_key) startBrowserMediaCache(payload);
          result = await api('message/send', {method:'POST', botAppid:payload.appid, body:buildSendBody(payload)});
        } catch (error) {
          if (!isPending()) return;
          const backendOutcome = error?.data?.outcome_unknown;
          const outcomeUnknown = typeof backendOutcome === 'boolean'
            ? backendOutcome
            : error?.requestStarted === false ? false
              : error?.requestStarted === true
                ? (error?.name === 'AbortError' || !Number.isInteger(error?.status)
                  || error.status >= 500 || (error.status >= 200 && error.status < 300))
                : true;
          entry.status = outcomeUnknown ? 'unknown' : 'failed';
          entry.message.send_status = entry.status;
          entry.error = error;
          if (msgMatchesCurrent(chatType, chatId, payload.appid)) {
            renderOptimisticMessages(chatId);
            // 只使用本插件发送接口明确返回的受控提示，网络异常和未知结果不展示原文。
            const detail = error?.status === 409 && error.data?.ok === false
              && (backendOutcome === false || error.data.qq_receipt === true)
              && typeof error.data.error === 'string' ? error.data.error : '';
            if (detail) toast(detail, 4000);
            else if (outcomeUnknown) toast('发送结果暂不明确，请刷新确认，勿重复发送');
            else toast('发送失败，点击感叹号重试');
          }
          return;
        }
        if (!isPending()) return;
        // 只用真实 QQ 消息编号或原接收标记关联回显。界面刷新失败也不能重发已成功提交的消息。
        entry.status = 'sent';
        entry.message.send_status = 'sent';
        const record = result?.message;
        const remoteId = normalizeMsgIdentity(result?.message_id);
        if (remoteId) entry.message.message_id = remoteId;
        const confirmed = record?.is_self && record.appid === payload.appid && record.chat_type === chatType
          && (record._session || record.chat_id) === chatId && (!remoteId || msgExplicitMessageId(record) === remoteId)
          && (msgExplicitMessageId(record) || msgHasHistoryOrder(record));
        const current = msgMatchesCurrent(chatType, chatId, payload.appid);
        const scope = msgScopeKey(chatType, chatId, payload.appid);
        msgState.historyCache.delete(scope);
        if (confirmed) {
          entry.message = {...record, optimistic_id:entry.id, send_status:'sent'};
          if (msgIsKnownCleared(record, chatType, chatId, payload.appid)) msgState.optimisticSends.delete(entry.id);
          else if (current && !msgState.recalledOnly && !msgState.historyWindow && !msgQuoteJump.pending) {
            msgState.messages = sortMsgMessagesByHistoryOrder(dedupeMsgMessages([...msgState.messages, record]));
          }
        }
        if (confirmed || remoteId) {
          for (const earlier of msgState.optimisticSends.values()) {
            if (earlier === entry) break;
            if (earlier.beforeConfirmed || !msgSendScopeIsCurrent(earlier) || earlier.chatType !== chatType
              || earlier.chatId !== chatId || earlier.payload.appid !== payload.appid || earlier.status === 'pending') continue;
            earlier.beforeConfirmed = {appid:payload.appid, chat_type:chatType, chat_id:chatId,
              message_id:remoteId || msgExplicitMessageId(record), history_origin:confirmed ? record.history_origin : '',
              history_order:confirmed ? record.history_order : 0};
          }
        }
        if ($('page-messages') && !$('page-messages').hidden) {
          dropMsgOpeningPrefetch(scope);
          scheduleMsgRealtimeRefresh();
        }
        if (current) renderOptimisticMessages(chatId);
        if (msgState.optimisticSends.has(entry.id)) entry.cleanupTimer = setTimeout(() => {
          if (!msgState.optimisticSends.delete(entry.id)) return;
          if (msgSendScopeIsCurrent(entry) && msgMatchesCurrent(chatType, chatId, payload.appid)) renderOptimisticMessages(chatId);
        }, 15000);
      };
      const msgSendQueues = new Map();
      const queueOptimisticSend = (entry) => {
        // 入队发生在任何异步缓存/上传前。只串行同一机器人、类型和会话，切换会话不改变原目标。
        const key = `${entry.scopeGeneration}:${msgScopeKey(entry.chatType, entry.chatId, entry.payload.appid)}`;
        const previous = msgSendQueues.get(key) || Promise.resolve();
        const send = () => finishOptimisticSend(entry);
        const task = previous.then(send, send);
        msgSendQueues.set(key, task);
        const done = () => {
          if (msgSendQueues.get(key) !== task) return;
          msgSendQueues.delete(key);
          if (msgSendScopeIsCurrent(entry) && msgMatchesCurrent(entry.chatType, entry.chatId, entry.payload.appid)
            && !$('page-messages')?.hidden) void loadMsgHistory(false, true);
        };
        void task.then(done, done);
      };
      const retryOptimisticSend = (id) => {
        const entry = msgState.optimisticSends.get(String(id || ''));
        if (!entry || entry.status !== 'failed' || !msgSendScopeIsCurrent(entry)
          || !msgMatchesCurrent(entry.chatType, entry.chatId, entry.payload.appid)) return;
        if (entry.cleanupTimer) clearTimeout(entry.cleanupTimer);
        delete entry.beforeConfirmed;
        msgState.optimisticSends.delete(entry.id);
        msgState.optimisticSends.set(entry.id, entry);
        entry.status = 'pending';
        entry.message.send_status = 'pending';
        queueOptimisticSend(entry);
        renderOptimisticMessages(entry.chatId, true);
      };
      const msgBodyNearBottom = (body, threshold = 56) => Boolean(body) && body.scrollHeight - body.scrollTop - body.clientHeight <= threshold;
      const syncMsgNewMessagesDisplay = () => {
        const button = $('msg-new-messages');
        if (!button) return;
        const body = $('msg-body');
        const visible = !$('page-messages')?.hidden && document.visibilityState !== 'hidden';
        const ready = Boolean(msgState.chatId && msgState.chatAppid === msgState.selectedAppid
          && (msgState.messages.length || msgState.historyWindow));
        const atLatest = visible && ready && !msgState.historyWindow && msgBodyNearBottom(body);
        const pendingCount = Number(msgState.pendingNewMessages || 0);
        if (atLatest && pendingCount > 0) {
          msgState.pendingNewMessages = 0;
          if (!msgState.recalledOnly) {
            const chatId = msgState.chatId;
            const chatType = msgState.chatType;
            const appid = msgState.chatAppid;
            queueMicrotask(() => {
              if (document.visibilityState === 'hidden' || $('page-messages')?.hidden
                || msgState.chatId !== chatId || msgState.chatType !== chatType || msgState.chatAppid !== appid
                || msgState.historyWindow || msgState.recalledOnly || !msgBodyNearBottom($('msg-body'))) return;
              markMsgRead(chatId, true, chatType, appid);
            });
          }
        }
        const count = Number(msgState.pendingNewMessages || 0);
        const returningScope = msgReturnLatest.pending && msgReturnLatest.scope === msgQuoteJumpScope();
        const text = returningScope
          ? '正在加载最新消息…'
          : msgState.historyWindow
          ? `返回最新消息${count > 0 ? ` · ${count} 条新消息` : ''}`
          : count > 0 ? `有 ${count} 条新消息` : '回到底部';
        const hidden = !visible || !ready || atLatest;
        const label = $('msg-new-messages-label');
        if (label && label.textContent !== text) label.textContent = text;
        const dot = button.querySelector('.msg-new-messages-dot');
        if (dot && dot.hidden !== (count === 0)) dot.hidden = count === 0;
        if (button.title !== text) button.title = text;
        if (button.getAttribute('aria-label') !== text) button.setAttribute('aria-label', text);
        if (button.disabled !== returningScope) button.disabled = returningScope;
        if (button.getAttribute('aria-busy') !== String(returningScope)) button.setAttribute('aria-busy', String(returningScope));
        if (hidden && !button.hidden && document.activeElement === button && visible) body?.focus({preventScroll:true});
        if (button.hidden !== hidden) button.hidden = hidden;
      };
      const clearMsgNewMessages = () => {
        msgState.pendingNewMessages = 0;
        syncMsgNewMessagesDisplay();
      };
      const showMsgNewMessages = (count) => {
        msgState.pendingNewMessages = Math.max(1, Number(msgState.pendingNewMessages || 0) + Number(count || 0));
        syncMsgNewMessagesDisplay();
      };
      const scrollMsgToBottom = (behavior = 'smooth') => {
        const body = $('msg-body');
        if (!body || !msgState.chatId || $('page-messages')?.hidden || document.visibilityState === 'hidden') return;
        cancelMsgQuoteJump();
        cancelMsgBottomPosition(body, true);
        msgState.bottomFollowPaused = false;
        if (msgState.historyWindow) {
          msgState.initialScrollChatId = msgState.chatId;
          return loadMsgHistory(false, false, true, false);
        }
        const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        if (behavior === 'auto') {
          if (msgState.historyAbort && !msgState.historyAbort.signal.aborted) msgState.initialScrollChatId = msgState.chatId;
          scrollMsgBodyToBottom(body, msgState.chatId);
        } else if (typeof body.scrollTo === 'function') {
          body.scrollTo({top:body.scrollHeight, behavior:reduced ? 'auto' : behavior});
        } else {
          body.scrollTop = body.scrollHeight;
        }
        clearMsgNewMessages();
        if (!msgState.recalledOnly) markMsgRead(undefined, true, msgState.chatType, msgState.chatAppid);
      };
      const returnMsgToLatest = async () => {
        const body = $('msg-body');
        if (!body || !msgState.chatId || $('page-messages')?.hidden || document.visibilityState === 'hidden') return;
        const scope = msgQuoteJumpScope();
        if (!msgState.historyWindow) {
          scrollMsgToBottom('smooth');
          return;
        }
        if (msgReturnLatest.pending && msgReturnLatest.scope === scope) return;
        msgReturnLatest.scope = scope;
        msgReturnLatest.pending = true;
        syncMsgNewMessagesDisplay();
        try {
          await scrollMsgToBottom('smooth');
          if (scope === msgQuoteJumpScope() && !msgState.historyWindow && $('msg-body') === body) {
            scrollMsgBodyToBottom(body, msgState.chatId);
          }
        } finally {
          if (msgReturnLatest.scope === scope) {
            msgReturnLatest.pending = false;
            syncMsgNewMessagesDisplay();
          }
        }
      };
      const safeMediaUrl = (value) => {
        const raw = String(value ?? '').trim().replace(/&amp;/gi, '&').replace(/&#0*38;?/gi, '&');
        if (!raw) return '';
        try {
          const url = new URL(raw, location.href);
          return ['http:', 'https:'].includes(url.protocol) ? url.href : '';
        } catch (_) { return ''; }
      };
      const safeImageSource = (value) => {
        const raw = String(value ?? '').trim();
        if (/^data:image\/(?:png|jpe?g|gif|webp|bmp);base64,[A-Za-z0-9+/=]+$/i.test(raw)) return raw;
        return safeMediaUrl(raw);
      };
      const browserMediaCacheName = 'mantou-message-media-v1';
      const browserMediaMarkerPattern = /^\/api\/message\/browser-media\/[A-Za-z0-9_-]{16,96}\.[A-Za-z0-9]{1,8}$/i;
      const browserMediaObjectUrls = new Map();
      const browserMediaMarker = (value) => {
        const raw = String(value || '').trim();
        if (!raw) return '';
        try {
          const url = new URL(raw, location.href);
          return url.origin === pageOrigin && browserMediaMarkerPattern.test(url.pathname) ? url.pathname : '';
        } catch (_) { return ''; }
      };
      const browserMediaDbName = 'mantou-message-media-v1';
      const openBrowserMediaDb = () => new Promise((resolve) => {
        if (typeof indexedDB === 'undefined') { resolve(null); return; }
        try {
          const request = indexedDB.open(browserMediaDbName, 1);
          request.onupgradeneeded = () => {
            const db = request.result;
            if (!db.objectStoreNames.contains('media')) db.createObjectStore('media', {keyPath:'key'});
          };
          request.onsuccess = () => resolve(request.result);
          request.onerror = () => resolve(null);
        } catch (_) { resolve(null); }
      });
      const putBrowserMediaIndexedDb = async (key, blob) => {
        const db = await openBrowserMediaDb();
        if (!db) return false;
        return await new Promise((resolve) => {
          try {
            const tx = db.transaction('media', 'readwrite');
            tx.objectStore('media').put({key, blob, savedAt:Date.now()});
            tx.oncomplete = () => resolve(true);
            tx.onerror = () => resolve(false);
          } catch (_) { resolve(false); }
        });
      };
      const trimBrowserMediaIndexedDb = async () => {
        const db = await openBrowserMediaDb();
        if (!db) return;
        await new Promise((resolve) => {
          try {
            const read = db.transaction('media', 'readonly').objectStore('media').getAll();
            read.onsuccess = () => {
              const items = Array.isArray(read.result) ? read.result : [];
              const excess = items.length - 128;
              if (excess <= 0) { resolve(); return; }
              const tx = db.transaction('media', 'readwrite');
              items.sort((left, right) => Number(left?.savedAt || 0) - Number(right?.savedAt || 0));
              items.slice(0, excess).forEach((item) => tx.objectStore('media').delete(item.key));
              tx.oncomplete = () => resolve();
              tx.onerror = () => resolve();
            };
            read.onerror = () => resolve();
          } catch (_) { resolve(); }
        });
      };
      const getBrowserMediaIndexedDb = async (key) => {
        const db = await openBrowserMediaDb();
        if (!db) return null;
        return await new Promise((resolve) => {
          try {
            const request = db.transaction('media', 'readonly').objectStore('media').get(key);
            request.onsuccess = () => resolve(request.result?.blob || null);
            request.onerror = () => resolve(null);
          } catch (_) { resolve(null); }
        });
      };
      const browserMediaExtension = (name, mime, fallback = 'dat') => {
        let ext = String(name || '').split('.').pop()?.toLowerCase() || '';
        if (!/^[a-z0-9]{1,8}$/.test(ext) || ext === String(name || '').toLowerCase()) ext = '';
        if (ext === 'jpe') ext = 'jpg';
        if (!ext) ext = ({'image/jpeg':'jpg','image/png':'png','image/gif':'gif','image/webp':'webp','image/bmp':'bmp','video/mp4':'mp4','audio/silk':'silk'}[String(mime || '').toLowerCase()] || fallback);
        return /^[a-z0-9]{1,8}$/.test(ext) ? ext : fallback;
      };
      const browserMediaKeyForPayload = (payload) => {
        const data = payload || {};
        const hasFile = (typeof File !== 'undefined' && data.image_file instanceof File) || (typeof File !== 'undefined' && data.media_file instanceof File);
        const hasData = /^data:(?:image|video|audio)\//i.test(String(data.image_data || data.media_data || '').trim());
        if (!hasFile && !hasData) return '';
        const file = data.image_file instanceof File ? data.image_file : (data.media_file instanceof File ? data.media_file : null);
        const mime = String(file?.type || data.media_mime || (String(data.image_data || '').match(/^data:([^;,]+)/i)?.[1] || '')).toLowerCase();
        const name = String(file?.name || data.media_name || (mime.startsWith('image/') ? 'image.png' : 'attachment.dat'));
        const token = (typeof crypto !== 'undefined' && crypto.randomUUID)
          ? crypto.randomUUID().replace(/-/g, '')
          : `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
        return `/api/message/browser-media/${token}.${browserMediaExtension(name, mime, mime.startsWith('image/') ? 'png' : 'dat')}`;
      };
      const browserMediaBlobForPayload = async (payload) => {
        const data = payload || {};
        const file = data.image_file instanceof File ? data.image_file : (data.media_file instanceof File ? data.media_file : null);
        if (file) return file;
        const raw = String(data.image_data || data.media_data || '').trim();
        if (!/^data:(?:image|video|audio)\//i.test(raw)) return null;
        const response = await fetch(raw);
        return response.ok ? response.blob() : null;
      };
      const trimBrowserMediaCache = async (cache) => {
        try {
          const keys = await cache.keys();
          const excess = keys.length - 128;
          for (let index = 0; index < excess; index += 1) await cache.delete(keys[index]);
        } catch (_) {}
      };
      const cacheBrowserMediaPayload = async (payload) => {
        const key = browserMediaMarker(payload?.browser_media_key);
        if (!key) return;
        const blob = await browserMediaBlobForPayload(payload);
        if (!blob || !blob.size) return;
        if (typeof caches !== 'undefined') {
          const cache = await caches.open(browserMediaCacheName);
          await cache.put(
            new Request(new URL(key, location.href).href),
            new Response(blob, {headers:{'Content-Type':blob.type || String(payload?.media_mime || 'application/octet-stream'), 'Cache-Control':'public,max-age=604800'}}),
          );
          await trimBrowserMediaCache(cache);
        } else {
          await putBrowserMediaIndexedDb(key, blob);
          await trimBrowserMediaIndexedDb();
        }
      };
      // 预览缓存和发送并行，只有读取同一附件预览时才短暂等待写入。
      const browserMediaWrites = new Map();
      const startBrowserMediaCache = (payload) => {
        const marker = browserMediaMarker(payload.browser_media_key);
        if (!marker || browserMediaWrites.has(marker)) return;
        let timer;
        const pending = Promise.race([
          cacheBrowserMediaPayload(payload).catch(() => {}),
          new Promise((resolve) => { timer = setTimeout(resolve, 800); }),
        ]).finally(() => {
          clearTimeout(timer);
          if (browserMediaWrites.get(marker) === pending) browserMediaWrites.delete(marker);
        });
        browserMediaWrites.set(marker, pending);
      };
      const loadBrowserMedia = async (key) => {
        const marker = browserMediaMarker(key);
        if (!marker) return '';
        const pending = browserMediaWrites.get(marker);
        if (pending) await pending;
        if (browserMediaObjectUrls.has(marker)) return browserMediaObjectUrls.get(marker);
        try {
          let blob = null;
          if (typeof caches !== 'undefined') {
            const cache = await caches.open(browserMediaCacheName);
            const response = await cache.match(new Request(new URL(marker, location.href).href));
            blob = response ? await response.blob() : null;
          } else {
            blob = await getBrowserMediaIndexedDb(marker);
          }
          if (!blob || !blob.size) return '';
          const url = URL.createObjectURL(blob);
          browserMediaObjectUrls.set(marker, url);
          return url;
        } catch (_) { return ''; }
      };
      const msgImageRecoveryStates = new WeakMap();
      const msgImageScope = () => JSON.stringify([msgState.chatType, msgState.chatId, String(msgState.chatAppid || '').trim()]);
      const msgImageUrl = (value) => {
        try { return value ? new URL(value, location.href) : null; } catch (_) { return null; }
      };
      const clearMsgImageFailure = (img) => {
        img.hidden = false;
        const holder = img.closest('.msg-image-link');
        holder?.classList.remove('is-broken');
        holder?.querySelectorAll('.msg-media-ph').forEach((node) => node.remove());
      };
      const markBrowserMediaUnavailable = (node) => {
        if (!node) return;
        if (node.tagName === 'IMG') {
          const state = msgImageRecoveryStates.get(node);
          if (state) state.pending = false;
          node.hidden = true;
          const holder = node.closest('.msg-image-link');
          holder?.classList.add('is-broken');
          if (holder && !holder.querySelector('.msg-media-ph')) {
            const placeholder = document.createElement('span');
            placeholder.className = 'msg-media-ph';
            placeholder.textContent = '图片加载失败，点击重试';
            holder.appendChild(placeholder);
          }
        } else if (node.tagName === 'A') {
          node.removeAttribute('href');
          node.classList.add('is-unavailable');
        } else {
          node.removeAttribute('src');
        }
      };
      const msgEventBindings = new WeakMap();
      const bindMsgEvent = (node, eventName, identity, handler) => {
        if (!node) return;
        let bindings = msgEventBindings.get(node);
        if (!bindings) { bindings = new Set(); msgEventBindings.set(node, bindings); }
        const key = `${eventName}:${identity}`;
        if (bindings.has(key)) return;
        bindings.add(key);
        node.addEventListener(eventName, handler);
      };
      const bindMsgImageRecovery = (img) => {
        if (msgImageRecoveryStates.has(img)) {
          if (img.complete && img.naturalWidth > 0) clearMsgImageFailure(img);
          return;
        }
        // 状态跟随原节点，实时消息和滚动重绘保留直连回退及手动重试状态。
        const state = {scope:msgImageScope(), source:img.getAttribute('src') || '', pending:false};
        msgImageRecoveryStates.set(img, state);
        const active = () => img.isConnected && state.scope === msgImageScope()
          && !$('page-messages')?.hidden && document.visibilityState !== 'hidden';
        const retry = () => {
          if (!active() || state.pending) return;
          if (img.dataset.browserMediaKey) {
            // 浏览器私有媒体只重读已有缓存，不将缓存键伪造成网络下载地址。
            browserMediaHydrationKeys.delete(img);
            state.pending = true;
            void hydrateBrowserMedia(img.parentElement).finally(() => { state.pending = false; });
            return;
          }
          if (!state.source) return;
          state.pending = true;
          clearMsgImageFailure(img);
          img.loading = 'eager';
          img.src = state.source;
          img.dataset.lightbox = state.source;
        };
        const loaded = () => {
          if (img.naturalWidth <= 0) return;
          state.pending = false;
          clearMsgImageFailure(img);
        };
        const failed = () => {
          state.pending = false;
          if (!active()) { markBrowserMediaUnavailable(img); return; }
          const current = msgImageUrl(img.getAttribute('src'));
          const direct = msgImageUrl(img.dataset.mediaDirect || '');
          if (!img.dataset.browserMediaKey && direct && !img.dataset.mediaDirectTried
            && direct.href !== current?.href) {
            img.dataset.mediaDirectTried = '1';
            state.pending = true;
            clearMsgImageFailure(img);
            img.src = direct.href;
            img.dataset.lightbox = direct.href;
            return;
          }
          markBrowserMediaUnavailable(img);
        };
        bindMsgEvent(img, 'load', 'media-load', loaded);
        bindMsgEvent(img, 'error', 'media-error', failed);
        bindMsgEvent(img.closest('.msg-image-link'), 'click', 'media-retry', (event) => {
          if (!img.closest('.msg-image-link')?.classList.contains('is-broken')) return;
          event.preventDefault();
          event.stopPropagation();
          retry();
        });
        // src 可在绑定前完成；没有 src 的本地缓存图等待 hydrate，不发请求。
        if (img.complete && img.getAttribute('src')) {
          if (img.naturalWidth > 0) loaded();
          else failed();
        }
      };
      const browserMediaHydrationKeys = new WeakMap();
      const hydrateBrowserMedia = async (root) => {
        if (!root) return;
        const nodes = [...root.querySelectorAll('[data-browser-media-key]')];
        await Promise.all(nodes.map(async (node) => {
          const key = String(node.dataset.browserMediaKey || '');
          if (browserMediaHydrationKeys.get(node) === key) return;
          browserMediaHydrationKeys.set(node, key);
          const url = await loadBrowserMedia(key);
          if (!node.isConnected || node.dataset.browserMediaKey !== key) return;
          if (!url) {
            browserMediaHydrationKeys.delete(node);
            markBrowserMediaUnavailable(node);
            return;
          }
          if (node.tagName === 'IMG') {
            clearMsgImageFailure(node);
            if (node.getAttribute('src') !== url) node.src = url;
            node.dataset.lightbox = url;
            bindMsgEvent(node, 'click', 'lightbox', (event) => { event.preventDefault(); openMsgLightbox(node.dataset.lightbox); });
          } else if (node.tagName === 'A') {
            if (node.getAttribute('href') !== url) node.href = url;
          } else if (node.tagName === 'VIDEO' || node.tagName === 'AUDIO') {
            if (node.getAttribute('src') !== url) node.src = url;
          }
        }));
      };
      const messageMediaProxyRevision = 'imgbed-3';
      const tutorialImageUrls = new Map([
        ['https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514788714_share-link.jpg', 'share-link.jpg'],
        ['https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514811013_search-command.png', 'search-command.png'],
        ['https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514819945_select-result.png', 'select-result.png'],
        ['https://mantou-imgbed.pages.dev/file/mantou-bot/tutorial/1795514829399_open-book.jpg', 'open-book.jpg'],
      ]);
      const mediaProxyUrl = (src, mode = 'image', name = '', appid = consoleAppid) => {
        const direct = safeMediaUrl(src);
        if (!direct) return '';
        const tutorialImage = tutorialImageUrls.get(src);
        if (tutorialImage) return botApiUrl(`/tutorial-images/${tutorialImage}`, appid);
        try {
          const imgbedUrl = msgImgbedUrl(direct);
          if (imgbedUrl && ['image', 'avatar'].includes(mode)) return imgbedUrl;
          const host = new URL(direct).hostname.toLowerCase().replace(/\.$/, '');
          const allowed = ['multimedia.nt.qq.com.cn', 'qqbot.ugcimg.cn', 'gchat.qpic.cn', 'qpic.cn', 'qlogo.cn', 'qq.com.cn', 'qq.com'];
          const shouldProxy = Boolean(imgbedUrl) || allowed.some((suffix) => host === suffix || host.endsWith(`.${suffix}`));
          if (!shouldProxy) return direct;
          const query = new URLSearchParams({src: direct, mode: ['image', 'avatar', 'video'].includes(mode) ? mode : 'file'});
          if (/^\d{4,32}$/.test(String(appid || ''))) query.set('appid', appid);
          // 新版本绕过浏览器中旧版 200 占位响应，仍由服务端按 src 统一处理失败冷却。
          query.set('v', messageMediaProxyRevision);
          if (name) query.set('name', name);
          return botApiUrl(`message/media?${query.toString()}`, appid);
        } catch (_) { return direct; }
      };
      const mediaFileName = (media, src) => {
        const explicit = String(media?.name || media?.filename || media?.file_name || '').trim();
        if (explicit) return explicit;
        try {
          const part = decodeURIComponent(new URL(src).pathname.split('/').filter(Boolean).pop() || '');
          return part && !['download', 'file', 'media'].includes(part.toLowerCase()) ? part : '附件文件';
        } catch (_) { return '附件文件'; }
      };
      const mediaSizeLabel = (value) => {
        const size = Number(value || 0);
        if (!Number.isFinite(size) || size <= 0) return '';
        if (size < 1024) return `${size} B`;
        if (size < 1024 * 1024) return `${Number((size / 1024).toFixed(1))} KB`;
        if (size < 1024 * 1024 * 1024) return `${Number((size / 1024 / 1024).toFixed(1))} MB`;
        return `${Number((size / 1024 / 1024 / 1024).toFixed(1))} GB`;
      };
      const renderMessageFileIcon = (type) => type === '视频' ? '▶' : type === '语音' ? '♫'
        : '<svg viewBox="0 0 42 50" width="42" height="50" aria-hidden="true" focusable="false"><use href="#msg-document-symbol"/></svg>';
      const renderMessageMedia = (value, messageId = '', preload = false, mediaIndex = 0) => {
        if (!value) return '';
        const items = Array.isArray(value?.items) && value.items.length ? value.items : [value];
        return items.map((item, index) => {
          if (!item || typeof item !== 'object') return '';
          const type = String(item.type || item.media_type || '文件');
          const contentType = String(item.content_type || item.mime_type || '').toLowerCase();
           const directSrc = msgImgbedUrl(item.imgbed_url) || item.src || item.url || item.download_url;
           const saveLabel = ({queued:'保存中', downloading:'保存中', downloaded:'保存中', uploading:'保存中', submitting:'保存中', unknown:'保存结果待确认', failed:'保存失败', waiting_source:'等待附件地址', source_expired:'QQ 附件地址已过期，等待新地址', waiting_token:'待配置图床 Token'})[String(item.imgbed_status || '')] || '';
           const saveBadge = saveLabel ? `<small class="msg-media-save-status">${esc(saveLabel)}</small>` : '';
           const inlineSrc = String(item.optimistic_data || '').match(/^data:image\/(?:png|jpe?g|gif|webp|bmp);base64,[A-Za-z0-9+/=]+$/i) && String(item.optimistic_data).length <= 12000000 ? String(item.optimistic_data) : '';
           const src = safeMediaUrl(directSrc) || inlineSrc;
          const browserKey = browserMediaMarker(src);
          const typeLower = type.toLowerCase();
          const isImage = ['图片', 'image', 'img'].includes(typeLower) || contentType.startsWith('image/');
          const isVideo = ['视频', 'video'].includes(typeLower) || contentType.startsWith('video/');
          const mediaKey = esc(JSON.stringify([mediaIndex + index, isImage ? 'image' : isVideo ? 'video' : 'file', src]));
          if (isImage) {
            if (!src) return '<div class="msg-media msg-image-media"><span class="msg-media-ph">图片地址未保存</span></div>';
            if (browserKey) return `<div data-msg-media-key="${mediaKey}" class="msg-media msg-image-media"><button class="msg-image-link" type="button" aria-label="打开图片"><img alt="图片" loading="${preload ? 'eager' : 'lazy'}" fetchpriority="${preload ? 'high' : 'low'}" decoding="async" data-browser-media-key="${esc(browserKey)}" data-media-img></button></div>`;
            const preview = mediaProxyUrl(src, 'image');
            const loading = preload ? 'eager' : 'lazy';
            const priority = preload ? 'high' : 'low';
            return `<div data-msg-media-key="${mediaKey}" class="msg-media msg-image-media"><button class="msg-image-link" type="button" aria-label="放大图片"><img src="${esc(preview || src)}" alt="图片" loading="${loading}" fetchpriority="${priority}" decoding="async" draggable="true" referrerpolicy="no-referrer" data-lightbox="${esc(preview || src)}" data-media-direct="${esc(src)}" data-media-proxied="${preview && preview !== src ? '1' : '0'}" data-media-img></button>${saveBadge}</div>`;
          }
          if (isVideo && src) {
            if (browserKey) return `<div data-msg-media-key="${mediaKey}" class="msg-media msg-video-media"><video controls preload="metadata" data-browser-media-key="${esc(browserKey)}"></video></div>`;
            const videoUrl = mediaProxyUrl(src, 'video');
            return `<div data-msg-media-key="${mediaKey}" class="msg-media msg-video-media"><video controls preload="metadata" src="${esc(videoUrl || src)}" data-media-direct="${esc(src)}"></video>${saveBadge}</div>`;
          }
          const name = mediaFileName(item, src);
          const size = mediaSizeLabel(item.size);
          const meta = [['文件', 'file'].includes(typeLower) ? '' : type, size, saveLabel].filter(Boolean).join(' · ') || type || '附件';
          if (!src) return `<div data-msg-media-key="${mediaKey}" class="msg-media msg-file-card is-unavailable"><span class="msg-file-icon">${renderMessageFileIcon(type)}</span><span class="msg-file-info"><strong>${esc(name)}</strong><small>${esc(meta)} · 未提供下载地址</small></span></div>`;
          const download = name ? ` download="${esc(name)}"` : '';
          if (browserKey) return `<a data-msg-media-key="${mediaKey}" class="msg-media msg-file-card" data-browser-media-key="${esc(browserKey)}"${download}><span class="msg-file-icon">${renderMessageFileIcon(type)}</span><span class="msg-file-info"><strong>${esc(name)}</strong><small>${esc(meta)}</small></span><span class="msg-file-action">下载<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg></span></a>`;
          const fileUrl = mediaProxyUrl(src, 'file', name);
          return `<a data-msg-media-key="${mediaKey}" class="msg-media msg-file-card" href="${esc(fileUrl || src)}" target="_blank" rel="noopener noreferrer"${download}><span class="msg-file-icon">${renderMessageFileIcon(type)}</span><span class="msg-file-info"><strong>${esc(name)}</strong><small>${esc(meta)}</small></span><span class="msg-file-action">下载<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg></span></a>`;
        }).join('');
      };
      const renderMsgMediaSegments = (media, messageId = '', preload = false, profiles = msgState.profiles) => {
        const segments = media?.text_segments;
        if (!Array.isArray(segments) || !segments.some((part) => Number.isInteger(part?.media_index))) return '';
        const items = Array.isArray(media?.items) && media.items.length ? media.items : [media];
        const rendered = new Set();
        const html = segments.map((part) => {
          if (typeof part?.text === 'string') return part.text ? '<span class="msg-media-text">' + renderMsgMarkup(part.text, profiles) + '</span>' : '';
          const index = part?.media_index;
          if (!Number.isInteger(index) || index < 0 || index >= items.length) return '';
          rendered.add(index);
          return renderMessageMedia(items[index], messageId, preload, index);
        }).join('');
        return html + items.map((item, index) => rendered.has(index) ? '' : renderMessageMedia(item, messageId, preload, index)).join('');
      };
      const blobToDataUrl = (blob) => new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || ''));
        reader.onerror = () => reject(reader.error || new Error('图片读取失败'));
        reader.readAsDataURL(blob);
      });
      const dataUrlToFile = (dataUrl, name = 'image.png') => {
        const match = String(dataUrl || '').match(/^data:(image\/[a-z0-9.+-]+);base64,([A-Za-z0-9+/=]+)$/i);
        if (!match || typeof atob !== 'function' || typeof File === 'undefined') return null;
        try {
          const binary = atob(match[2]);
          const bytes = new Uint8Array(binary.length);
          for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
          const extension = String(match[1]).split('/')[1].replace(/[^a-z0-9]+/gi, '') || 'png';
          return new File([bytes], String(name || `image.${extension}`), {type:match[1]});
        } catch (_) { return null; }
      };
      const fetchImageBlob = async (source) => {
        const url = safeImageSource(source);
        if (!url) throw new Error('图片地址无效');
        const response = await fetch(url, {credentials:'same-origin', cache:'no-store'});
        if (!response.ok) throw new Error('图片读取失败');
        const blob = await response.blob();
        if (!String(blob.type || '').toLowerCase().startsWith('image/')) throw new Error('不是图片');
        return blob;
      };
      const imageElementToBlob = (image) => new Promise((resolve, reject) => {
        if (!image || !image.complete || !image.naturalWidth || !image.naturalHeight) {
          reject(new Error('图片尚未加载'));
          return;
        }
        try {
          const canvas = document.createElement('canvas');
          canvas.width = image.naturalWidth;
          canvas.height = image.naturalHeight;
          const context = canvas.getContext('2d');
          if (!context) throw new Error('浏览器不支持图片读取');
          context.drawImage(image, 0, 0);
          canvas.toBlob((blob) => blob ? resolve(blob) : reject(new Error('图片转换失败')), 'image/png');
        } catch (error) { reject(error); }
      });
      const getCopyImageBlob = async (source, image) => {
        const sources = [source, image?.dataset?.mediaDirect, image?.currentSrc, image?.src]
          .map((item) => safeImageSource(item))
          .filter(Boolean)
          .filter((item, index, values) => values.indexOf(item) === index);
        let lastError = new Error('图片读取失败');
        for (const candidate of sources) {
          try { return await fetchImageBlob(candidate); }
          catch (error) { lastError = error; }
        }
        try { return await imageElementToBlob(image); }
        catch (error) { lastError = error; }
        throw lastError;
      };
      const copyImageDataUrlWithExecCommand = (dataUrl) => {
        const holder = document.createElement('div');
        const image = document.createElement('img');
        holder.contentEditable = 'true';
        holder.setAttribute('aria-hidden', 'true');
        holder.style.position = 'fixed';
        holder.style.left = '-10000px';
        holder.style.top = '0';
        holder.style.width = '1px';
        holder.style.height = '1px';
        holder.style.overflow = 'hidden';
        image.src = dataUrl;
        image.alt = '图片';
        holder.appendChild(image);
        document.body.appendChild(holder);
        const selection = window.getSelection?.();
        const previousRanges = [];
        try {
          for (let index = 0; selection && index < selection.rangeCount; index += 1) previousRanges.push(selection.getRangeAt(index).cloneRange());
          const range = document.createRange();
          range.selectNode(image);
          selection?.removeAllRanges();
          selection?.addRange(range);
          const onCopy = (event) => {
            const clipboard = event.clipboardData;
            if (!clipboard) return;
            clipboard.setData('text/html', `<img src="${dataUrl}" alt="图片">`);
            clipboard.setData('text/plain', '');
            event.preventDefault();
          };
          document.addEventListener('copy', onCopy, true);
          let copied = false;
          try { copied = document.execCommand('copy'); }
          finally { document.removeEventListener('copy', onCopy, true); }
          return copied;
        } finally {
          selection?.removeAllRanges();
          previousRanges.forEach((range) => selection?.addRange(range));
          holder.remove();
        }
      };
      const setComposerImage = (data, source, preview = '', file = null) => {
        const imageData = String(data || '');
        const mime = String(file?.type || /^data:([^;,]+)/i.exec(imageData)?.[1] || '').toLowerCase();
        if (mime && !['image/png','image/jpeg','image/gif','image/webp'].includes(mime)) { toast('图片仅支持 PNG、JPEG、GIF 或 WebP'); return false; }
        releaseComposerImagePreview();
        clearComposerMedia();
        msgState.pastedImage = String(data || '');
        msgState.pastedImageFile = file && typeof File !== 'undefined' && file instanceof File ? file : null;
        msgState.pastedImageSource = String(source || '');
        const inlineSource = String(preview || data || source || '').trim();
        if (inlineSource) insertComposerImage(inlineSource);
        getComposerEditor()?.focus();
        return true;
      };
      const setComposerImageFile = (file) => {
        const preview = URL.createObjectURL(file);
        if (!setComposerImage('', '', preview, file)) {
          URL.revokeObjectURL(preview);
          return false;
        }
        composerImageObjectUrl = preview;
        return true;
      };
      const setComposerImageBlob = (blob) => {
        const mime = String(blob.type || '').toLowerCase();
        const extension = ({'image/png':'png','image/jpeg':'jpg','image/gif':'gif','image/webp':'webp'})[mime] || 'png';
        return setComposerImageFile(new File([blob], `image.${extension}`, {type:mime}));
      };
      const setComposerMedia = (data, name, fileType, mime = '', file = null) => {
        const editor = getComposerEditor();
        const attachment = $('msg-media-template')?.content.firstElementChild?.cloneNode(true);
        if (!editor || !attachment) return;
        closeComposerMentionPicker();
        clearMsgImage();
        clearComposerMedia();
        msgState.mediaData = String(data || '');
        msgState.mediaFile = file && typeof File !== 'undefined' && file instanceof File ? file : null;
        msgState.mediaName = String(name || '附件文件').trim() || '附件文件';
        msgState.mediaType = Number(fileType || 4) === 2 ? 2 : 4;
        msgState.mediaMime = String(mime || '').trim();
        // 附件类型由发送时的 hasMedia 决定，保留原文字模式供移除或发送后继续使用。
        const fileName = attachment.querySelector('#msg-media-name');
        fileName.textContent = fileName.title = msgState.mediaName;
        const icon = attachment.querySelector('#msg-media-icon');
        const video = msgState.mediaType === 2;
        icon.classList.toggle('video', video);
        icon.replaceChildren($(video ? 'msg-video-pick' : 'msg-file-pick').querySelector('svg').cloneNode(true));
        const preview = msgState.quote?.preview;
        if (editor.contains(preview)) preview.after(attachment);
        else editor.prepend(attachment);
        msgState.composerAttachment = attachment;
        if (!getComposerText().trim()) placeCaretAfterComposerCard(attachment);
        else editor.focus();
      };
      const clearComposerMedia = () => {
        removeComposerCard(msgState.composerAttachment);
        msgState.composerAttachment = null;
        msgState.mediaData = null;
        msgState.mediaFile = null;
        msgState.mediaName = '';
        msgState.mediaType = 0;
        msgState.mediaMime = '';
        const input = $('msg-attachment-file');
        const video = $('msg-video-file');
        if (input) input.value = '';
        if (video) video.value = '';
      };
      const readComposerMediaFile = (file, fileType) => {
        if (!file) return;
        if (Number(file.size || 0) <= 0) return toast('文件为空，无法发送');
        if (Number(fileType) === 2 && String(file.type || '').toLowerCase() !== 'video/mp4' && !/\.mp4$/i.test(String(file.name || ''))) return toast('视频只支持 MP4 格式');
        setComposerMedia('', file.name, Number(fileType) === 2 ? 2 : 4, file.type, file);
        toast(`${Number(fileType) === 2 ? '视频' : '文件'}已添加，可继续输入说明后发送`);
      };
      const copyImageToClipboard = async (source, image) => {
        try {
          const blob = await getCopyImageBlob(source, image);
          let copied = false;
          if (navigator.clipboard?.write && window.ClipboardItem) {
            const mime = String(blob.type || '').toLowerCase().startsWith('image/') ? String(blob.type || '').toLowerCase() : 'image/png';
            try {
              await navigator.clipboard.write([new window.ClipboardItem({[mime]: blob.type === mime ? blob : blob.slice(0, blob.size, mime)})]);
              copied = true;
            } catch (_) {}
          }
          if (!copied) {
            const dataUrl = await blobToDataUrl(blob);
            copied = copyImageDataUrlWithExecCommand(dataUrl);
          }
          if (!copied) throw new Error('浏览器不支持图片复制');
          toast('图片已复制');
        } catch (_) {
          toast('图片复制失败，请重试');
        }
      };
      const attachDroppedImage = async (source) => {
        const url = safeImageSource(source);
        if (!url) return toast('请拖入图片');
        if (!url.startsWith('data:')) {
          const proxy = mediaProxyUrl(url, 'image') || url;
          try {
            if (setComposerImageBlob(await fetchImageBlob(proxy))) toast('图片已读取，可继续输入文字后发送');
          } catch (_) {
            setComposerImage('', url, proxy);
            toast('图片已添加，可继续输入文字后发送');
          }
          return;
        }
        try {
          if (setComposerImageBlob(await fetchImageBlob(url))) toast('图片已添加，可继续输入文字后发送');
        } catch (_) {
          toast('图片读取失败，请重新拖入');
        }
      };
      const bindImageInteractions = (img) => {
        if (!img) return;
        img.draggable = true;
        bindMsgEvent(img, 'contextmenu', 'image-context', (event) => {
          event.preventDefault();
          event.stopPropagation();
          const row = img.closest('.msg-row');
          if (row && msgState.multi) {
            if (canRecallMsgRow(row)) toggleMsgSelect(row, row.dataset.msgMid);
            return;
          }
          const source = img.currentSrc || img.dataset.mediaDirect || img.src;
          const items = [{label:'复制图片', action:() => copyImageToClipboard(source, img)}];
          const rowItems = buildMsgRowContextItems(row);
          if (rowItems.length) items.push({sep:true}, ...rowItems);
          showMsgCtx(event.clientX, event.clientY, items, row);
        });
        bindMsgEvent(img, 'dragstart', 'image-drag', (event) => {
          const source = img.dataset.mediaDirect || img.currentSrc || img.src;
          if (!source || !event.dataTransfer) return;
          event.stopPropagation();
          event.dataTransfer.effectAllowed = 'copy';
          event.dataTransfer.setData('application/x-mantou-image', source);
          event.dataTransfer.setData('text/uri-list', source);
          event.dataTransfer.setData('text/plain', source);
        });
      };
      const stripMediaMarker = (text, media) => {
        const raw = String(text || '');
        if (!media) return raw;
        return raw.replace(/\[(?:图片|语音|视频|文件|媒体|media)\]\s*(?:https?:\/\/[^\s<>]+)?/i, '').trim();
      };
      const splitMediaTextMarkers = (text) => {
        const raw = String(text || '');
        const match = raw.match(/\uFFFC\s*(?:\[?\s*OBJ\s*:\s*\d+\s*\]?)?/i);
        if (!match) return null;
        return {
          before: raw.slice(0, match.index).trim(),
          after: raw.slice((match.index || 0) + match[0].length).replace(/^\s*(?:\[?\s*OBJ\s*:\s*\d+\s*\]?)/i, '').trim(),
        };
      };
      const stripObjectMarker = (text, media) => {
        const raw = String(text || '').trim();
        if (!/^\[?OBJ\s*:\s*\d+\]?$/i.test(raw)) return raw;
        return media ? '' : '（消息对象）';
      };
      const msgMuteRefreshMs = 30 * 1000;
      const formatMuteRemaining = (expireTs) => {
        const left = Math.max(0, Math.ceil(Number(expireTs || 0) - Date.now() / 1000));
        if (!left) return '已结束';
        const days = Math.floor(left / 86400);
        const hours = Math.floor((left % 86400) / 3600);
        const minutes = Math.floor((left % 3600) / 60);
        const seconds = left % 60;
        const pad = (value) => String(value).padStart(2, '0');
        return days > 0
          ? `${days}天 ${pad(hours)}:${pad(minutes)}:${pad(seconds)}`
          : `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
      };
      const updateMuteCountdowns = () => {
        updateGroupMuteExpiry();
        const now = Date.now() / 1000;
        let expired = false;
        document.querySelectorAll('[data-msg-mute-expire]').forEach((node) => {
          const expireTs = Number(node.dataset.msgMuteExpire || 0);
          const row = node.closest('.msg-row');
          if (expireTs > 0 && expireTs <= now) {
            const member = String(row?.dataset.msgUid || '').trim();
            if (member && msgState.mutes.delete(member)) expired = true;
            return;
          }
          node.textContent = expireTs > 0 ? `禁言剩余 ${formatMuteRemaining(expireTs)}` : '已禁言';
        });
        if (expired && msgState.chatId && !$('page-messages')?.hidden) {
          const body = $('msg-body');
          renderMsgMessages(
            {...(msgState.historyData || {}), messages:msgState.messages},
            {previousTop:body?.scrollTop || 0, previousHeight:body?.scrollHeight || 0},
          );
        }
      };
      let msgMuteSnapshot = null;
      const applyMsgMuteSnapshot = (target, data) => {
          if (!msgGroupSnapshotMatches(data, target) || msgGroupSnapshotScope(msgGroupSnapshotTarget()) !== msgGroupSnapshotScope(target)) return;
          const previous = msgMuteSnapshot?.scope === msgGroupSnapshotScope(target) ? msgMuteSnapshot.data : null;
          const known = data.has_data !== false && !data.pending;
          const snapshot = known ? data : {...(previous || {}), ...data, ...(previous?.has_data ? {members:previous.members, global_rule:previous.global_rule, has_data:true, stale:true} : {})};
          msgMuteSnapshot = {scope:msgGroupSnapshotScope(target), data:snapshot};
          const session = groupSettingsState.session;
          if (groupSettingsCurrent(session) && msgGroupSnapshotScope(session.target) === msgGroupSnapshotScope(target)) renderGroupMuteStates(session, snapshot);
          if (snapshot.has_data !== true) return;

          const next = new Map();
          (Array.isArray(snapshot.members) ? snapshot.members : []).forEach((member) => {
            const id = String(member?.member_openid || member?.union_openid || '').trim();
            if (!id) return;
            const expireTs = Number(member?.mute_expire_ts || 0);
            if (!(expireTs > Date.now() / 1000)) return;
            const username = String(member?.username || '').trim();
            if (username) msgState.profiles[id] = {...(msgState.profiles[id] || {}), nickname:username, username};
            next.set(id, {...member, member_openid:id, mute_expire_ts:expireTs});
          });
          const mutesChanged = next.size !== msgState.mutes.size
            || [...next].some(([id, member]) => {
              const previous = msgState.mutes.get(id);
              return !previous
                || Number(previous.mute_expire_ts || 0) !== Number(member.mute_expire_ts || 0)
                || String(previous.username || '') !== String(member.username || '');
            });
          msgState.mutes = next;
          msgState.muteRequestAt = Date.now();
          const body = $('msg-body');
          if (mutesChanged && msgState.renderedChatId === target.chat_id) {
            renderMsgMessages(
              {...(msgState.historyData || {}), messages:msgState.messages},
              {previousTop:body?.scrollTop || 0, previousHeight:body?.scrollHeight || 0},
            );
          }
      };
      const loadMuteStates = (force = false, settingsSession = null) => {
        const target = msgGroupSnapshotTarget();
        const drawerRequest = groupSettingsCurrent(settingsSession) && msgGroupSnapshotScope(settingsSession.target) === msgGroupSnapshotScope(target);
        if (!target || (!msgState.botIsAdmin && !drawerRequest) || !msgGroupSnapshotVisible()) return Promise.resolve(null);
        const existing = msgMuteSnapshot?.scope === msgGroupSnapshotScope(target) ? msgMuteSnapshot.data : null;
        if (drawerRequest) renderGroupMuteStates(settingsSession, existing || {...target, has_data:false, pending:true});
        const now = Date.now();
        if (!force && msgState.muteRequestAt && now - msgState.muteRequestAt < msgMuteRefreshMs && existing) return Promise.resolve(existing);
        msgState.muteRequestAt = now;
        return requestMsgGroupSnapshot('mutes', target, (data) => applyMsgMuteSnapshot(target, data), force);
      };
      const unmuteMember = async (member, name = '') => {
        const memberId = String(member || '').trim();
        const target = captureGroupTarget();
        if (!memberId || !target) return;
        if (!confirm(`确定解除 ${name || memberId} 的禁言吗？`)) return;
        try {
          await api('message/group-member/unmute', {method:'POST', body:JSON.stringify({...target, member_openid:memberId})});
          if (msgGroupSnapshotScope(msgGroupSnapshotTarget()) !== msgGroupSnapshotScope(target)) return;
          toast('已解除禁言');
          void loadMuteStates(true, groupSettingsState.session);
        } catch (error) {
          if (msgGroupSnapshotScope(msgGroupSnapshotTarget()) === msgGroupSnapshotScope(target)) toast(error.message || '解除禁言失败');
        }
      };
      const openMuteDialog = (member, name = '') => {
        msgState.mute = {member:String(member || '').trim(), name:String(name || '').trim()};
        $('msg-mute-title').textContent = `禁言 ${name || member}`;
        setMsgModal('msg-mute-modal', true);
      };
      const msgBottomRows = new Set();
      const observeMsgBottomRows = (body) => {
        const observer = msgState.positionObserver;
        if (!observer) return;
        for (const row of msgBottomRows) {
          if (row.parentElement === body) continue;
          observer.unobserve(row);
          msgBottomRows.delete(row);
        }
        for (const row of body.children) {
          if (msgBottomRows.has(row)) continue;
          observer.observe(row, {box:'border-box'});
          msgBottomRows.add(row);
        }
      };
      const cancelMsgBottomPosition = (body = null, reveal = false) => {
        msgState.positionToken = Number(msgState.positionToken || 0) + 1;
        if (msgState.positionFrame != null) cancelAnimationFrame(msgState.positionFrame);
        msgState.positionFrame = null;
        msgState.positionAbort?.abort();
        msgState.positionAbort = null;
        msgState.positionObserver?.disconnect();
        msgState.positionObserver = null;
        msgBottomRows.clear();
        msgState.positionScope = '';
        const positionedBody = body || msgState.positionBody;
        msgState.positionBody = null;
        msgState.positionTop = null;
        positionedBody?.classList.remove('msg-follow-bottom');
        if (reveal) positionedBody?.classList.remove('msg-positioning');
      };
      const releaseMsgBottomFollow = (body) => {
        if (!msgState.initialScrollChatId && msgState.positionBody !== body) return;
        msgState.initialScrollChatId = '';
        msgState.bottomFollowPaused = true;
        msgState.realtimeToBottom = false;
        cancelMsgBottomPosition(body, true);
      };
      const msgBottomFollowMovedUp = (body) => {
        if (msgState.positionBody !== body || msgState.positionTop == null) return false;
        const maxTop = Math.max(0, body.scrollHeight - body.clientHeight);
        return body.scrollTop < Math.min(msgState.positionTop, maxTop) - 2;
      };
      const scrollMsgBodyToBottom = (body, chatId = msgState.chatId) => {
        if (!body || !chatId) return;
        const scope = msgScopeKey(msgState.chatType, chatId, msgState.chatAppid);
        // 同一会话连续跟随时，只增减进出窗口的行，不重复绑定图片事件和尺寸观察器。
        if (msgState.positionBody === body && msgState.positionScope === scope && msgState.selectedAppid === msgState.chatAppid) {
          observeMsgBottomRows(body);
          body.scrollTop = body.scrollHeight;
          msgState.positionTop = body.scrollTop;
          body.classList.remove('msg-positioning');
          return;
        }
        cancelMsgBottomPosition();
        msgState.positionScope = scope;
        const token = msgState.positionToken;
        msgState.positionBody = body;
        body.classList.add('msg-follow-bottom');
        const apply = () => {
          if (token !== msgState.positionToken || msgState.positionBody !== body) return;
          if (msgState.selectedAppid !== msgState.chatAppid
            || scope !== msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid)) {
            cancelMsgBottomPosition(body, true);
            return;
          }
          if (msgBottomFollowMovedUp(body)) {
            releaseMsgBottomFollow(body);
            return;
          }
          body.scrollTop = body.scrollHeight;
          msgState.positionTop = body.scrollTop;
        };
        apply();
        if (msgState.positionBody !== body) return;
        body.classList.remove('msg-positioning');
        // 图片可能在若干秒后才完成加载。只在跟随最新消息期间观察视口和实际消息行。
        const scheduleApply = () => {
          if (token !== msgState.positionToken || msgState.positionBody !== body || msgState.positionFrame != null) return;
          if (typeof requestAnimationFrame !== 'function') return apply();
          msgState.positionFrame = requestAnimationFrame(() => {
            if (token !== msgState.positionToken || msgState.positionBody !== body) return;
            msgState.positionFrame = null;
            apply();
          });
        };
        const controller = new AbortController();
        msgState.positionAbort = controller;
        body.addEventListener('load', scheduleApply, {capture:true, signal:controller.signal});
        body.addEventListener('loadedmetadata', scheduleApply, {capture:true, signal:controller.signal});
        if (typeof ResizeObserver === 'function') {
          const observer = new ResizeObserver(scheduleApply);
          msgState.positionObserver = observer;
          observer.observe(body);
          observeMsgBottomRows(body);
        }
        if (typeof requestAnimationFrame === 'function') scheduleApply();
      };
      const msgRawFieldOrder = [
        'op', 's', 't', 'd',
        'id', 'event_id', 'message_id', 'msg_id',
        'message_type', 'msg_type',
        'group_openid', 'group_id', 'channel_id', 'guild_id',
        'group_member_openid', 'member_openid', 'user_openid', 'openid',
        'author', 'member', 'user',
        'content', 'timestamp', 'seq', 'seq_in_channel',
        'message_reference', 'mentions',
        'attachments', 'embeds', 'ark', 'ark_data', 'msg_elements',
      ];
      const msgRawFieldRanks = new Map(msgRawFieldOrder.map((field, index) => [field, index]));
      const sortMsgRawValue = (value) => {
        if (Array.isArray(value)) return value.map(sortMsgRawValue);
        if (!value || typeof value !== 'object') return value;
        const sorted = {};
        Object.keys(value).sort((left, right) => {
          const leftRank = msgRawFieldRanks.get(left);
          const rightRank = msgRawFieldRanks.get(right);
          if (leftRank !== undefined || rightRank !== undefined) {
            if (leftRank === undefined) return 1;
            if (rightRank === undefined) return -1;
            return leftRank - rightRank;
          }
          return left < right ? -1 : left > right ? 1 : 0;
        }).forEach((key) => { sorted[key] = sortMsgRawValue(value[key]); });
        return sorted;
      };
      const formatMsgRaw = (raw) => {
        if (raw && typeof raw === 'object') {
          try { return JSON.stringify(sortMsgRawValue(raw), null, 2); }
          catch (_) { return String(raw); }
        }
        const source = typeof raw === 'string' ? raw : raw == null ? '' : String(raw);
        if (!source.trim()) return '无原始数据';
        try {
          return JSON.stringify(sortMsgRawValue(JSON.parse(source)), null, 2);
        } catch (_) {
          // 旧记录可能已截断，或者上游给出的不是 JSON；保留原文供排查。
          return source;
        }
      };
      const outgoingSnapshotMediaFields = ['type', 'media_type', 'content_type', 'name', 'filename', 'file_name', 'size', 'width', 'height', 'text', 'before_text', 'after_text'];
      const copyOutgoingMediaSummary = (value) => {
        if (Array.isArray(value)) return value.map(copyOutgoingMediaSummary).filter(Boolean);
        if (!value || typeof value !== 'object') return null;
        const result = {};
        outgoingSnapshotMediaFields.forEach((field) => {
          const item = value[field];
          if (item !== undefined && item !== null && ['string', 'number', 'boolean'].includes(typeof item)) result[field] = item;
        });
        if (Array.isArray(value.items)) result.items = value.items.map(copyOutgoingMediaSummary).filter(Boolean);
        return Object.keys(result).length ? result : null;
      };
      const createOutgoingRecordSnapshot = (message) => {
        const snapshot = {
          _record_type: 'outgoing_message_snapshot',
          _record_note: '本地发送记录快照，不是 QQ 官方接口原始响应',
          id: message.id ?? null,
          message_id: String(message.message_id || message.messageId || message.id || ''),
          user_id: String(message.user_id || ''),
          nickname: String(message.nickname || ''),
          timestamp: String(message.timestamp || ''),
          source: String(message.source || ''),
          chat_type: String(message.chat_type || ''),
          appid: String(message.appid || ''),
          is_self: true,
          content: String(message.content || ''),
        };
        const media = copyOutgoingMediaSummary(message.media);
        if (media) snapshot.media = media;
        if (message.reference_id) snapshot.reference_id = String(message.reference_id);
        if (message.refidx) snapshot.refidx = String(message.refidx);
        if (Array.isArray(message.keyboard_buttons) && message.keyboard_buttons.length) snapshot.keyboard_buttons = message.keyboard_buttons;
        const reference = message.reference_preview;
        if (reference && typeof reference === 'object') {
          snapshot.reference_preview = Object.fromEntries(
            ['message_id', 'refidx', 'user_id', 'nickname', 'content']
              .filter((field) => reference[field] !== undefined && reference[field] !== null)
              .map((field) => [field, reference[field]]),
          );
        }
        return snapshot;
      };
      const msgDomSignatures = new WeakMap();
      const msgDomKey = (node) => {
        if (node.nodeType !== 1) return `node:${node.nodeType}`;
        const listKey = node.getAttribute('data-msg-list-render-key');
        if (listKey !== null) return 'chat-list:' + listKey;
        const avatarKey = node.getAttribute('data-avatar-list-src');
        if (avatarKey !== null) return 'chat-avatar:' + avatarKey;
        const messageKey = node.getAttribute('data-msg-render-key');
        if (messageKey !== null) return messageKey ? `message:${messageKey}` : null;
        const mediaKey = node.getAttribute('data-msg-media-key');
        if (mediaKey !== null) return `media:${node.tagName}:${mediaKey}`;
        const action = [...node.attributes].map((attr) => attr.name)
          .filter((name) => /^data-msg-(?:recall|retry|command|quote|mute|unmute|raw)$/.test(name)).sort().join(',');
        return `${node.tagName}:${node.id || ''}:${node.classList[0] || ''}:${action}`;
      };
      const rememberMsgDom = (node) => {
        if (node.nodeType !== 1) return;
        // 只需记住可能被图片加载失败回调改写的头像容器，避免序列化每层子树。
        for (const avatar of node.querySelectorAll('.msg-avatar, .msg-chat-avatar, .msg-mention-avatar')) {
          msgDomSignatures.set(avatar, avatar.outerHTML);
        }
      };
      const patchMsgDomNode = (current, incoming) => {
        const signature = incoming.nodeType === 1 ? incoming.outerHTML : incoming.nodeValue;
        if (msgDomSignatures.get(current) === signature) return current;
        if (incoming.nodeType === 1 && incoming.hasAttribute('data-avatar-list-src')
          && current.dataset.avatarListSrc === incoming.dataset.avatarListSrc) return current;
        const mediaKey = incoming.nodeType === 1 ? incoming.getAttribute('data-msg-media-key') : null;
        if (mediaKey !== null && current.getAttribute('data-msg-media-key') === mediaKey) {
          const existingMedia = [...current.querySelectorAll('[data-media-img], video, audio')];
          const nextMedia = [...incoming.querySelectorAll('[data-media-img], video, audio')];
          if (existingMedia.length && existingMedia.length === nextMedia.length
            && existingMedia.every((node, index) => node.tagName === nextMedia[index].tagName)) {
            existingMedia.forEach((node, index) => {
              ['alt', 'loading', 'fetchpriority', 'decoding', 'referrerpolicy', 'controls', 'preload'].forEach((name) => {
                const value = nextMedia[index].getAttribute(name);
                if (value !== null && node.getAttribute(name) !== value) node.setAttribute(name, value);
              });
            });
            msgDomSignatures.set(current, signature);
            return current;
          }
        }
        const mediaSource = (node) => node.dataset.browserMediaKey || node.dataset.mediaDirect || node.getAttribute('src') || '';
        if (incoming.nodeType === 1 && current.matches('[data-media-img], video, audio')
          && mediaSource(current) === mediaSource(incoming)) {
          // Preserve fallback/error state and playback; hint changes must not reset src.
          ['alt', 'loading', 'fetchpriority', 'decoding', 'referrerpolicy', 'controls', 'preload'].forEach((name) => {
            const value = incoming.getAttribute(name);
            if (value !== null && current.getAttribute(name) !== value) current.setAttribute(name, value);
          });
        } else if (incoming.nodeType !== 1) current.nodeValue = incoming.nodeValue;
        else {
          [...current.attributes].forEach((attr) => {
            if (!incoming.hasAttribute(attr.name)) current.removeAttribute(attr.name);
          });
          [...incoming.attributes].forEach((attr) => {
            if (current.getAttribute(attr.name) !== attr.value) current.setAttribute(attr.name, attr.value);
          });
          reconcileMsgDomChildren(current, incoming);
        }
        msgDomSignatures.set(current, signature);
        return current;
      };
      const reconcileMsgDomChildren = (parent, incoming) => {
        const available = new Map();
        [...parent.childNodes].forEach((node) => {
          const key = msgDomKey(node);
          if (key === null) return;
          if (!available.has(key)) available.set(key, []);
          available.get(key).push(node);
        });
        let cursor = parent.firstChild;
        [...incoming.childNodes].forEach((node) => {
          const key = msgDomKey(node);
          const previous = key === null ? null : available.get(key)?.shift();
          const next = previous ? patchMsgDomNode(previous, node) : node;
          if (!previous) rememberMsgDom(next);
          // Append/prepend leave existing rows and their active media connected.
          if (next !== cursor) parent.insertBefore(next, cursor);
          cursor = next.nextSibling;
        });
        while (cursor) { const next = cursor.nextSibling; cursor.remove(); cursor = next; }
      };
      // 每个片段只包含一个根元素。先比较渲染源，只让浏览器解析新增或内容已改变的行。
      // 渲染源随 DOM 节点释放，不在活动窗口之外保留消息、媒体地址或成员资料。
      const msgRowSources = new WeakMap();
      const reconcileMsgRows = (parent, rows) => {
        const available = new Map();
        for (const node of parent.children) {
          const source = msgRowSources.get(node);
          if (!source?.key) continue;
          if (!available.has(source.key)) available.set(source.key, []);
          available.get(source.key).push(node);
        }
        const retained = new Set();
        const pending = [];
        for (const row of rows) {
          const node = available.get(row.key)?.shift();
          if (node) {
            row.node = node;
            retained.add(node);
            if (msgRowSources.get(node).html === row.html) continue;
          }
          pending.push(row);
        }
        const changed = [];
        if (pending.length) {
          const template = document.createElement('template');
          template.innerHTML = pending.map((row) => row.html).join('');
          const elements = Array.from(template.content.children);
          pending.forEach((row, index) => {
            const incoming = elements[index];
            const node = row.node ? patchMsgDomNode(row.node, incoming) : incoming;
            if (!row.node) rememberMsgDom(node);
            msgRowSources.set(node, {key:row.key, html:row.html});
            row.node = node;
            changed.push(node);
          });
        }
        // 先移除离开窗口的行，向上或向下翻页均不会拔出再插入仍在播放的媒体。
        for (const child of Array.from(parent.childNodes)) if (!retained.has(child)) child.remove();
        let cursor = parent.firstChild;
        for (const {node, top} of rows) {
          if (top !== undefined && node.style.top !== top) node.style.top = top;
          if (node !== cursor) parent.insertBefore(node, cursor);
          cursor = node.nextSibling;
        }
        return changed;
      };
      const renderMsgMessageDom = (body, rows, scope) => {
        if (body._msgRenderScope !== scope) body.replaceChildren();
        body._msgRenderScope = scope;
        return reconcileMsgRows(body, rows);
      };
      const captureMsgHistoryAnchor = (body) => {
        const viewportTop = body.getBoundingClientRect().top;
        for (const row of body.querySelectorAll('[data-msg-render-key]')) {
          const rect = row.getBoundingClientRect();
          if (rect.bottom > viewportTop) return {row, key:row.dataset.msgRenderKey, top:rect.top};
        }
        return null;
      };
      const restoreMsgHistoryAnchor = (body, anchor, scroll) => {
        const row = anchor && (body.contains(anchor.row) ? anchor.row
          : body.querySelector('[data-msg-render-key="' + CSS.escape(anchor.key) + '"]'));
        if (row) {
          body.scrollTop += row.getBoundingClientRect().top - anchor.top;
        } else {
          body.scrollTop = Math.max(0, Number(scroll.previousTop || 0) + body.scrollHeight - Number(scroll.previousHeight || 0));
        }
        msgState.historyScrollTop = body.scrollTop;
      };
      const renderMsgMessages = (data, scroll = {}) => {
        if (!msgState.chatId || !msgState.chatAppid || msgState.chatAppid !== msgState.selectedAppid) return;
        if (data.appid && String(data.appid).trim() !== msgState.chatAppid) return;
        if (data.chat_id && String(data.chat_id) !== msgState.chatId) return;
        if (data.chat_type && String(data.chat_type) !== msgState.chatType) return;
        data = {...data, appid:msgState.chatAppid, messages:(data.messages || []).filter((message) => String(message?.appid || '').trim() === msgState.chatAppid)};
        const body = $('msg-body');
        if (msgBottomFollowMovedUp(body)) releaseMsgBottomFollow(body);
        const opening = msgState.initialScrollChatId === msgState.chatId;
        const following = body.classList.contains('msg-follow-bottom');
        const keepLatestVisible = !msgQuoteJump.pending && !msgQuoteJump.anchorAbort && !msgState.historyWindow
          && !scroll.prepend && (opening || following || (!scroll.preservePosition && !msgState.bottomFollowPaused
            && (Boolean(scroll.toBottom) || msgBodyNearBottom(body))));
        const initialPositioning = opening && keepLatestVisible && msgState.renderedChatId !== msgState.chatId;
        // 与读取视口高度放在同一轮布局里，避免改写标题和操作区后再次强制测量。
        const preserveAnchor = scroll.prepend || scroll.preserveAnchor || (scroll.recallUpdate && !keepLatestVisible);
        const historyAnchor = preserveAnchor ? captureMsgHistoryAnchor(body) : null;
        const renderScope = msgQuoteJumpScope();
        const previousData = body._msgRenderScope === renderScope ? (msgState.historyData || {}) : {};
        data = {
          ...previousData,
          ...data,
          member_profiles:previousData.member_profiles && previousData.member_profiles === data.member_profiles
            ? previousData.member_profiles : mergeMsgProfileMaps(previousData.member_profiles, data.member_profiles),
          references:{...(previousData.references || {}), ...(data.references || {})},
        };
        if (msgState.chatType === 'user') data = {...data, ...syncMsgFriendState(msgState.chatId, data)};
        let serverMessages = mergeMsgRecalledStates(dedupeMsgMessages(data.messages || []));
        if (msgState.recalledOnly) serverMessages = sortMsgMessagesByHistoryOrder(serverMessages).filter(msgIsRecalled);
        const keepOlder = scroll.prepend || (!keepLatestVisible && !opening && !msgState.historyWindow && !scroll.toBottom);
        const viewport = scroll.viewportReady || msgState.historyWindow || msgQuoteJump.pending || msgQuoteJump.anchorAbort
          ? {messages:serverMessages, removed:[]}
          : sliceMsgHistoryViewport(body, serverMessages, keepOlder ? 'before' : 'after',
            !opening && !keepLatestVisible && !scroll.toBottom);
        serverMessages = msgState.recalledOnly ? viewport.messages : sortMsgMessagesByHistoryOrder(viewport.messages);
        msgState.messages = serverMessages;
        if (viewport.removed.length) {
          if (keepOlder) {
            const detached = {scope:msgQuoteJumpScope(), browsing:true, has_newer:true};
            updateMsgWindowCursors(detached, serverMessages);
            msgState.historyWindow = detached;
            discardMsgHistoryPrefetch();
            cacheMsgHistoryReversal('after', msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid),
              null, viewport.removed, {...data, chat_id:msgState.chatId, chat_type:msgState.chatType}, false);
          } else {
            data.has_more = true;
            scroll = {...scroll, preserveAnchor:!keepLatestVisible};
          }
        }
        data.references = msgHistoryReferences(serverMessages, data.references);
        const msgs = msgState.historyWindow || msgState.recalledOnly
          ? serverMessages : mergeOptimisticMessages(msgState.chatId, serverMessages);
        // 历史缓存只保存服务器消息；待发送/失败消息由 optimisticSends 单独维护。
        msgState.historyData = {...data, messages:serverMessages};
        // 先归并当前页联系人，首次进入时标题和消息就能用同一份资料。
        const profiles = mergeMsgProfiles(
          msgState.profiles === data.member_profiles ? msgState.profiles : mergeMsgProfileMaps(msgState.profiles, data.member_profiles),
          msgs,
        );
        msgState.profiles = profiles;
        // 会话 AppID 只由所选机器人和会话决定，历史消息不能反向切换发送身份。
        updateMsgHead(data);
        updateMsgAdminTag();
        const rawStore = window._msgRaw = window._msgRaw || {};
        const renderedRawKeys = new Set();
        if (!msgs.length) {
          cancelMsgBottomPosition(body, true);
          const emptyText = msgState.recalledOnly ? '暂无撤回消息' : '暂无消息记录';
          renderMsgMessageDom(body, [{key:'empty',html:'<div class="msg-empty">' + emptyText + '</div>'}], renderScope);
          msgState.messageRenderSignature = JSON.stringify({more:Boolean(data.has_more), messages:[]});
          Object.keys(rawStore).forEach((key) => delete rawStore[key]);
          msgState.renderedChatId = msgState.chatId;
          clearMsgNewMessages();
          return;
        }
        syncMsgMentionPreview();
        renderMsgQuotePreview();
        const referenceIndex = buildMsgReferenceIndex(msgs, data.references, profiles);
        const renderSignature = JSON.stringify({
          scope: renderScope,
          botProfile:botProfileForAppid(msgState.chatAppid),
          botRole:msgState.botRole,
          botIsAdmin:msgState.botIsAdmin,
          profiles,
          references:msgs.map((message) => (message.reference_id ? referenceIndex.get(String(message.reference_id)) : null) || message.reference_preview || null),
          more: Boolean(data.has_more),
          newer: Boolean(msgState.historyWindow?.has_newer),
          multi: Boolean(msgState.multi),
          messages: msgs.map((message) => {
            const id = String(message.message_id || message.id || '');
            const profile = profiles[message.user_id] || {};
            const mute = msgState.mutes.get(String(message.user_id || '').trim());
            const optimisticId = String(message.optimistic_id || '').trim();
            const optimistic = optimisticId ? msgState.optimisticSends.get(optimisticId) : null;
            return [
              id,
              message.timestamp || '',
              message.content || '',
              msgRemovedMemberNames(message),
              message.media ? JSON.stringify(message.media) : '',
              msgIsRecalled(message) ? 1 : 0,
              message.nickname || '',
              Boolean(message.nickname_blank),
              message.avatar || message.avatar_url || '',
              Boolean(profile.nickname_blank),
              profile.nickname || profile.username || '',
              profile.avatar || profile.avatar_url || '',
              profile.role || '',
              mute?.mute_expire_ts || 0,
              optimisticId,
              optimistic?.status || message.send_status || '',
              message.reference_id || '',
              Boolean(referenceIndex.blocked?.has(String(message.reference_id))),
              message.refidx || '',
              message.source || '',
              typeof message.is_bot === 'boolean' ? message.is_bot : null,
              message.member_role || '',
              Boolean(message.is_self),
              message.raw_message ?? null,
              message.keyboard_buttons ?? null,
              message.user_id || '',
              Boolean(msgState.selected.has(message.message_id)),
            ];
          }),
        });
        if (
          msgState.messageRenderSignature === renderSignature
          && msgState.renderedChatId === msgState.chatId
          && !scroll.prepend
          && !scroll.forceRender
        ) {
          if (keepLatestVisible && !following) scrollMsgBodyToBottom(body, msgState.chatId);
          return;
        }
        msgState.messageRenderSignature = renderSignature;
        let lastDay = '';
        const rows = [];
        let renderedDepartureEnd = 0;
        // 一天首条就是系统事件时，把日期和时间放进通知，同时保留翻阅日期的定位标记。
        const systemRow = (key, renderKey, message, notice, firstOfDay) => {
          const added = message.source === 'group_member_join' || message.source === 'friend_add';
          const label = firstOfDay ? fmtDayLabel(message.timestamp) : '';
          const when = [label !== '今天' && label, fmtMsgTime(message.timestamp)].filter(Boolean).join(' ');
          const dayMark = firstOfDay ? ` data-msg-scroll-day="${esc(firstOfDay)}"` : '';
          rows.push({key, html:`<div class="msg-system-row" data-msg-render-key="${esc(renderKey)}"${dayMark}>
            <div class="msg-system-notice" role="note">
              <svg class="msg-system-icon${added ? ' joined' : ''}" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
                <circle cx="9" cy="8" r="3.8"/><path d="M2.5 20a6.5 5.5 0 0 1 13 0M16 10h6${added ? 'm-3-3v6' : ''}"/>
              </svg>
              <span class="msg-system-text">${notice}</span>${when ? `<time class="msg-system-time">${esc(when)}</time>` : ''}
            </div></div>`});
        };
        if (data.has_more) rows.push({key:'before', html:'<button class="msg-load-older" id="msg-load-older" type="button">加载更早消息</button>'});
        msgs.forEach((m, index) => {
          if (index < renderedDepartureEnd) return;
          const day = String(m.timestamp||'').slice(0,10);
          const firstOfDay = day && day !== lastDay ? day : '';
          if (firstOfDay) lastDay = day;
          const systemSource = String(m.source || '');
          const renderKey = String(m.message_id || m.messageId || m.id || m.optimistic_id || '').trim();
          const key = renderKey ? 'message:' + renderKey : null;
          if (systemSource === 'group_members_removed') {
            const names = msgRemovedMemberNames(m);
            const notice = names.length
              ? '机器人将' + names.map((name) => '<span class="msg-system-name">' + esc(name) + '</span>').join('、') + '移出了群聊。'
              : esc(String(m.content || '').trim() || '机器人将成员移出了群聊。');
            systemRow(key, renderKey, m, notice, firstOfDay);
            return;
          }
          if (systemSource === 'group_member_leave') {
            const second = Number(m.ts);
            let end = index + 1;
            if (Number.isSafeInteger(second) && second > 0) {
              while (end < msgs.length && end - index < 20 && msgs[end].source === 'group_member_leave'
                && Number(msgs[end].ts) === second) end += 1;
            }
            renderedDepartureEnd = end;
            const names = msgs.slice(index, end).map((item) =>
              displayMsgNickname(item, profiles[String(item.user_id || '').trim()] || {}, '成员'))
              .filter((name) => name && name !== '成员' && name !== '未知用户');
            const count = end - index;
            const named = names.map((name) => '<span class="msg-system-name">' + esc(name) + '</span>').join('、');
            const members = names.length === count ? named
              : named ? named + '等 ' + count + ' 位成员'
              : count > 1 ? count + ' 位成员' : '成员';
            systemRow(key, renderKey, m, members + '离开了群聊。', firstOfDay);
            return;
          }
          if (['group_member_join','friend_add','friend_del'].includes(systemSource)) {
            const fallbackName = systemSource.startsWith('friend_') ? '用户' : systemSource === 'group_member_join' ? '新成员' : '成员';
            const memberName = displayMsgNickname(m, profiles[String(m.user_id || '').trim()] || {}, fallbackName);
            const actionText = {group_member_join:'加入了群聊。', friend_add:'添加了机器人好友。', friend_del:'删除了机器人好友。'}[systemSource];
            systemRow(key, renderKey, m, `<span class="msg-system-name">${esc(memberName)}</span>${actionText}`, firstOfDay);
            return;
          }
          if (firstOfDay) {
            const label = fmtDayLabel(m.timestamp);
            const clock = fmtMsgTime(m.timestamp);
            const separator = label === '今天' ? clock : [label, clock].filter(Boolean).join(' ');
            rows.push({key:'day:' + day, html:`<div class="msg-day" data-msg-scroll-day="${esc(day)}" title="${esc(label)}"><span>${esc(separator)}</span></div>`});
          }
          const isSelf = Boolean(m.is_self) || ['bot_active', 'bot_send', 'web_panel'].includes(String(m.source || ''));
          const botMessage = String(m.source || '').startsWith('bot') || String(m.source || '') === 'web_panel';
          const recalled = msgIsRecalled(m);
          const optimisticId = String(m.optimistic_id || '').trim();
          const optimisticEntry = optimisticId ? msgState.optimisticSends.get(optimisticId) : null;
          const sendState = String(optimisticEntry?.status || m.send_status || '').trim();
          const failedSend = Boolean(optimisticEntry) && sendState === 'failed';
          const profile = profiles[m.user_id] || {};
          const rawNickname = isSelf ? String(m.nickname || '').trim() : validMsgNickname(m.nickname, m.user_id);
          const botProfile = botProfileForAppid(m.appid || msgState.chatAppid);
          const botProfileName = String(botProfile.username || '').trim();
          const botProfileAvatar = String(botProfile.avatar || '').trim();
          const profileAvatar = safeMediaUrl(String(profile.avatar || profile.avatar_url || '').trim());
          const muteState = !isSelf ? msgState.mutes.get(String(m.user_id || '').trim()) : null;
          const muteExpireTs = Number(muteState?.mute_expire_ts || 0);
          const isMuted = Boolean(muteState) && (!muteExpireTs || muteExpireTs > Date.now() / 1000);
          const displayNickname = isSelf
            ? (botMessage
              ? (botProfileName || (rawNickname && !['未知用户', '未知', '机器人', '我'].includes(rawNickname) ? rawNickname : '机器人'))
              : (rawNickname && rawNickname !== '未知用户' ? rawNickname : '我'))
            : displayMsgNickname(m, profile);
          const groupAuthorAvatar = msgState.chatType === 'group'
            ? safeMediaUrl(String(m.avatar || m.avatar_url || '').trim()) : '';
          const av = isSelf && botMessage ? botProfileAvatar
            : (isSelf ? '' : (groupAuthorAvatar || profileAvatar || userAvatarUrl(m.user_id, m.appid || msgState.chatAppid)));
          const tags = [];
          const botAuthor = msgIsBot(m, profile);
          if (botAuthor) tags.push('<span class="msg-tag bot">BOT</span>');
          else if (isSelf) tags.push('<span class="msg-tag self">我</span>');
          if (m.source === 'web_panel') tags.push('<span class="msg-tag">网页</span>');
          if (recalled) tags.push('<span class="msg-tag recalled">已撤回</span>');
          if (isMuted) tags.push('<span class="msg-tag muted" data-msg-mute-tag="1">被禁言</span>');
          const messageRole = msgMemberRole(m, profile);
          const botRole = currentBotMemberRole(m, isSelf);
          const memberRole = botRole || messageRole;
          const memberTags = msgMemberTagState(m, profile, isSelf, botAuthor, memberRole);
          const kickScope = msgState.chatType === 'group' && m.chat_type === 'group' && m.source === 'qq_official'
            && typeof m.message_id === 'string' && /^[\x21-\x7e]{1,512}$/.test(m.message_id)
            && !/^(?:group|friend)-event:/.test(m.message_id)
            && !isSelf && !botAuthor && !memberTags.removed && m.appid === msgState.chatAppid
            && (!m._session || m._session === msgState.chatId) && (!m.chat_id || m.chat_id === msgState.chatId)
            ? msgScopeKey('group', msgState.chatId, msgState.chatAppid) : '';
          tags.push(...memberTags.tags);
          const renderText = (text) => String(text || '');
          // 引用标识只用于查找，未取得原消息时不把协议 ID 当作正文显示。
          const quote = m.reference_id || m.reference_preview ? renderMsgQuote(referenceIndex.get(String(m.reference_id)), profiles, m.reference_id, m.reference_preview, referenceIndex.blocked?.has(String(m.reference_id))) : '';
          const mediaData = m.media;
          // QQ 图片链接有短时签名。页面已打开时，提前加载最新一批消息可让
          // 浏览器私有缓存保留已成功取得的图片；加载更早历史仍保持惰性请求。
          const preloadMedia = !scroll.prepend && index >= Math.max(0, msgs.length - 12);
          const media = renderMessageMedia(mediaData, m.message_id, preloadMedia);
          const segmentedMedia = renderMsgMediaSegments(mediaData, m.message_id, preloadMedia, profiles);
          const mediaTextPosition = media && mediaData && !Array.isArray(mediaData) ? splitMediaTextMarkers(m.content || '') : null;
          const mediaText = mediaData && !Array.isArray(mediaData) ? String(mediaData.text || '') : '';
          const displayContent = msgAnnouncementText(m) || String(m.content || '');
          const renderedContent = renderText(displayContent);
          let content = stripMediaMarker(renderedContent, mediaData);
          content = stripObjectMarker(content, mediaData);
          content = content.replace(/\uFFFC/g, '').trim();
          if (mediaTextPosition || segmentedMedia) content = '';
          if (!content && mediaText && !segmentedMedia) content = renderText(mediaText);
          if (!content && !media) content = msgIsWhitespaceOnly(displayContent) ? '（空白消息）' : '（空消息）';
          const download = botMessage && !recalled && !media && renderMsgDownload(content, m.keyboard_buttons, profiles);
          const contentHtml = download || (content ? renderMsgMessageContent(m, content, profiles) : '');
          const plainContent = plainMsgPreview(displayContent, profiles);
          const isWelcomeMessage = botMessage && msgState.chatType === 'group'
            && /^欢迎\s*@.+?\s+加入本群/.test(plainContent)
            && /点击下方按钮查看使用教程/.test(plainContent);
          const keyboardHtml = renderMsgKeyboardButtons(m.keyboard_buttons);
          const welcomeKeyboardHtml = keyboardHtml || (isWelcomeMessage
            ? '<div class="msg-inline-keyboard" role="group" aria-label="QQ消息按钮预览"><div class="msg-inline-keyboard-row" style="--msg-keyboard-cols:1"><span class="msg-inline-keyboard-button" aria-disabled="true">使用教程</span></div></div>'
            : '');
          const mediaBeforeText = mediaTextPosition
            ? mediaTextPosition.before
            : (mediaData && !Array.isArray(mediaData) ? String(mediaData.before_text || '').trim() : '');
          const mediaAfterText = mediaTextPosition
            ? mediaTextPosition.after
            : (mediaData && !Array.isArray(mediaData) ? String(mediaData.after_text || '').trim() : '');
          const hasInlineMediaText = media && mediaData && !Array.isArray(mediaData)
            && (Boolean(mediaTextPosition)
              || Object.prototype.hasOwnProperty.call(mediaData, 'before_text')
              || Object.prototype.hasOwnProperty.call(mediaData, 'after_text'));
          const inlineMediaHtml = hasInlineMediaText
            ? `<div class="msg-inline-media">${mediaBeforeText ? `<span class="msg-media-text">${renderMsgMarkup(mediaBeforeText, profiles)}</span>` : ''}${media}${mediaAfterText ? `<span class="msg-media-text msg-media-text-after">${renderMsgMarkup(mediaAfterText, profiles)}</span>` : ''}</div>`
            : '';
          // 权限：撤回自己发的消息总是可以；撤回他人消息需要机器人为管理员；禁言需要机器人为管理员且对方非群主/管理员
          const canRecall = !recalled && !optimisticEntry && canRecallMsg(m.message_id, isSelf, memberRole, botAuthor);
          const rawIdentity = String(m.id || m.message_id || m.messageId || `${m.timestamp || ''}_${m.user_id || ''}`).trim();
          const rawKey = `${msgState.chatId}_${rawIdentity}`;
          const hasRawMessage = typeof m.raw_message === 'string'
            ? Boolean(m.raw_message.trim())
            : m.raw_message !== undefined && m.raw_message !== null && m.raw_message !== false;
          const outgoingSnapshot = isSelf && !hasRawMessage && !['pending', 'failed', 'unknown'].includes(sendState)
            ? createOutgoingRecordSnapshot(m)
            : null;
          const hasRawData = hasRawMessage || Boolean(outgoingSnapshot);
          if (hasRawData) {
            renderedRawKeys.add(rawKey);
            rawStore[rawKey] = hasRawMessage ? m.raw_message : outgoingSnapshot;
          }
          const isSelected = msgState.selected.has(m.message_id);
          const multiEnabled = canRecall;
          const sendStateHtml = failedSend
            ? `<button class="msg-send-error" data-msg-retry="${esc(optimisticId)}" type="button" title="发送失败，点击重试" aria-label="发送失败，点击重试">!</button>`
            : sendState === 'unknown'
              ? '<span class="msg-send-unknown" role="status" title="发送结果暂不明确，请刷新确认；不要重复发送">待确认</span>'
              : '';
          const muteStatusHtml = isMuted
            ? `<span class="msg-mute-countdown" data-msg-mute-expire="${muteExpireTs}">${muteExpireTs ? `禁言剩余 ${formatMuteRemaining(muteExpireTs)}` : '已禁言'}</span>`
            : '';
          rows.push({key, html:`<div class="msg-row ${isSelf ? 'self' : ''}${isMuted ? ' muted' : ''}${msgState.multi ? ' multi-mode' : ''}${isSelected ? ' selected' : ''}${multiEnabled ? '' : ' no-multi'}${optimisticEntry ? ' optimistic' : ''}" tabindex="0" aria-haspopup="menu" aria-label="消息，右键或按 Shift+F10 打开操作菜单" data-msg-render-key="${esc(renderKey)}" data-msg-mid="${esc(m.message_id)}" data-msg-uid="${esc(m.user_id)}" data-msg-nick="${esc(displayNickname)}" data-msg-refidx="${esc(m.refidx || '')}" data-msg-role="${esc(memberRole)}" data-msg-bot="${botAuthor ? '1' : '0'}" data-msg-member-removed="${memberTags.removed ? '1' : '0'}" data-msg-kick-scope="${esc(kickScope)}" data-msg-self="${isSelf ? '1' : ''}" data-msg-recalled="${recalled ? '1' : ''}" data-msg-optimistic="${esc(optimisticId)}" data-msg-send-status="${esc(sendState)}" data-msg-raw-key="${hasRawData ? esc(rawKey) : ''}" data-msg-content="${esc(m.content || '')}">
            <span class="msg-pos">
              <span class="msg-multi-check"></span>
              <span class="msg-avatar${isMuted ? ' muted' : ''}">${avatarHtml(av, displayNickname || '?', msgState.chatAppid)}</span>
            </span>
            <div class="msg-bubble-wrap${download ? ' has-download' : ''}"><div class="msg-bubble-name">${esc(displayNickname)}${tags.length ? `<span class="msg-tags">${tags.join('')}</span>` : ''}</div>
              <div class="msg-bubble ${recalled ? 'recalled' : download ? 'msg-download-bubble' : ''}">${quote}${segmentedMedia || (hasInlineMediaText ? inlineMediaHtml : `${contentHtml ? `<div class="msg-text-content">${contentHtml}</div>` : ''}${media}`)}${welcomeKeyboardHtml}</div>
              ${muteStatusHtml || sendStateHtml ? `<div class="msg-meta">${muteStatusHtml}${sendStateHtml}</div>` : ''}
            </div></div>`});
        });
        if (initialPositioning) body.classList.add('msg-positioning');
        if (msgState.historyWindow?.has_newer) rows.push({key:'after', html:'<button class="msg-load-older" id="msg-load-newer" type="button">加载后续消息</button>'});
        const changedRows = renderMsgMessageDom(body, rows, renderScope);
        Object.keys(rawStore).forEach((key) => {
          if (!renderedRawKeys.has(key)) delete rawStore[key];
        });
        void hydrateBrowserMedia(body);
        body.querySelectorAll('[data-media-img]').forEach((img) => {
          bindImageInteractions(img);
          bindMsgImageRecovery(img);
        });
        if (preserveAnchor) {
          cancelMsgBottomPosition(body, true);
          restoreMsgHistoryAnchor(body, historyAnchor, scroll);
        } else if (keepLatestVisible) {
          // 缓存、实时和资料刷新都独立完成定位，展示不再等待首轮网络响应。
          scrollMsgBodyToBottom(body, msgState.chatId);
          clearMsgNewMessages();
        } else {
          releaseMsgBottomFollow(body);
          body.scrollTop = Math.min(Number(scroll.previousTop || 0), Math.max(0, body.scrollHeight - body.clientHeight));
        }
        msgState.renderedChatId = msgState.chatId;
        syncMsgNewMessagesDisplay();
        bindMsgEvent(body.querySelector('#msg-load-older'), 'click', 'load-older', () => loadMsgHistory(true));
        bindMsgEvent(body.querySelector('#msg-load-newer'), 'click', 'load-newer', () => loadMsgWindowPage('after'));
        body.querySelectorAll('[data-msg-jump]').forEach((el) => bindMsgEvent(el, 'click', 'quote-jump', (event) => {
          event.preventDefault(); event.stopPropagation();
          void jumpToMsgReference(el.dataset.msgJump);
        }));
        body.querySelectorAll('[data-msg-retry]').forEach((el) => bindMsgEvent(el, 'click', 'retry', (event) => { event.preventDefault(); event.stopPropagation(); retryOptimisticSend(el.dataset.msgRetry); }));
        body.querySelectorAll('[data-lightbox]').forEach((img) => bindMsgEvent(img, 'click', 'lightbox', (event) => { event.preventDefault(); openMsgLightbox(img.dataset.lightbox); }));
        body.querySelectorAll('[data-msg-command]').forEach((el) => bindMsgEvent(el, 'click', 'command', () => {
          const command = String(el.dataset.msgCommand || '').trim();
          if (!command || !getComposerEditor()) return;
          insertComposerText(command);
          toast(`已填入 ${command}`);
        }));
        changedRows.forEach((row) => {
          if (!row.classList.contains('msg-row')) return;
          const openRowContext = (e) => {
            e.preventDefault();
            e.stopPropagation();
            if (msgState.multi) {
              if (canRecallMsgRow(row)) toggleMsgSelect(row, row.dataset.msgMid);
              return;
            }
            const items = buildMsgRowContextItems(row);
            const rect = row.getBoundingClientRect();
            const pointer = e.type === 'contextmenu' && (e.clientX || e.clientY);
            if (items.length) showMsgCtx(pointer ? e.clientX : rect.left + 24, pointer ? e.clientY : rect.top + Math.min(24, rect.height / 2), items, row);
          };
          bindMsgEvent(row, 'contextmenu', 'message-context', (e) => {
            if (e.target.closest(msgExternalLinkSelector)) return;
            openRowContext(e);
          });
          bindMsgEvent(row, 'keydown', 'message-context-keyboard', (e) => {
            if (e.target.closest(msgExternalLinkSelector)) return;
            if (e.key === 'ContextMenu' || (e.shiftKey && e.key === 'F10')) openRowContext(e);
          });
          bindMsgEvent(row, 'click', 'message-select', (e) => {
            if (msgState.multi && !e.target.closest('button, a')) {
              const canSel = canRecallMsgRow(row);
              if (canSel) toggleMsgSelect(row, row.dataset.msgMid);
            }
          });
          bindMsgEvent(row.querySelector('.msg-avatar'), 'contextmenu', 'avatar-context', (e) => {
            e.preventDefault();
            e.stopPropagation();
            const uid = row.dataset.msgUid;
            const nick = row.dataset.msgNick;
            const isSelf = row.dataset.msgSelf === '1';
            if (msgState.multi) return;
            const profileA = (msgState.profiles || {})[uid] || {};
            const protectedRole = !isSelf && ['owner', 'admin'].includes(String(row.dataset.msgRole || profileA.role || '').toLowerCase());
            const canMuteAv = !isSelf && msgState.chatType === 'group' && uid && msgState.botIsAdmin && row.dataset.msgRole === 'member' && row.dataset.msgBot !== '1' && !protectedRole;
            const items = [];
            if (!isSelf && msgState.chatType === 'group' && uid) items.push({label:'@' + (nick || 'TA'), action:() => atMember(uid, nick)});
            if (canMuteAv) {
              items.push({label:'禁言', action:() => openMuteDialog(uid, nick)});
              if (msgState.mutes.has(uid)) items.push({label:'解除禁言', action:() => unmuteMember(uid, nick)});
            }
            const kick = msgKickMenuItem(row);
            if (kick) items.push(kick);
            if (items.length) showMsgCtx(e.clientX, e.clientY, items, row);
          });
        });
      };
      // 仅在同一帧又有消息到达时建索引。翻页、切换会话、更新单条记录都会替换数组并自动失效。
      const msgRealtimeBatches = new WeakMap();
      const indexRealtimeMessage = (positions, message, index) => {
        for (const key of msgMessageIdentityKeys(message)) {
          if (!positions.has(key)) positions.set(key, []);
          positions.get(key).push(index);
        }
      };
      const findRealtimeMessage = (message) => {
        const messages = msgState.messages;
        const batch = msgRealtimeBatches.get(messages);
        if (!batch) return messages.findIndex((item) => msgMessagesMatch(item, message));
        if (!batch.positions) {
          batch.positions = new Map();
          messages.forEach((item, index) => indexRealtimeMessage(batch.positions, item, index));
        }
        // 同一条可能同时携带消息 ID、数据库主键与接收序。仍逐候选核对冲突，取第一个匹配。
        let match = -1;
        for (const key of msgMessageIdentityKeys(message)) {
          for (const index of batch.positions.get(key) || []) {
            if ((match < 0 || index < match) && msgMessagesMatch(messages[index], message)) match = index;
          }
        }
        return match;
      };
      const msgAppendOrder = (message) => {
        if (msgHasHistoryOrder(message)) return ['origin:' + message.history_origin, message.history_order];
        const rowId = Number(message.id);
        if (Number.isSafeInteger(rowId) && rowId > 0) return ['row', rowId];
        const sequence = Number(message.msg_seq);
        if (String(message.source || '').trim().toLowerCase() === 'qq_official' && Number.isSafeInteger(sequence) && sequence > 0) {
          return ['sequence', sequence];
        }
        return ['arrival', 0];
      };
      const appendRealtimeMessage = (message) => {
        const messages = msgState.messages;
        const batch = msgRealtimeBatches.get(messages);
        const ts = msgMessageSortTimestamp(message);
        const [kind, order] = msgAppendOrder(message);
        // 只有整段同秒消息使用同一排序依据且顺序递增时才直接追加。
        if (batch && (ts > batch.ts || (ts === batch.ts && kind === batch.kind && order >= batch.order))) {
          if (batch.positions) indexRealtimeMessage(batch.positions, message, messages.length);
          messages.push(message);
          Object.assign(batch, {ts, kind, order});
          return;
        }
        // 本帧首条写入脱离历史快照的新数组。乱序或不同来源混合时使用完整历史排序规则。
        const sorted = sortMsgMessagesByHistoryOrder([...messages, message]);
        msgState.messages = sorted;
        const last = sorted[sorted.length - 1];
        const tail = msgMessageSortTimestamp(last);
        const [lastKind, lastOrder] = msgAppendOrder(last);
        let uniform = true;
        for (let i = sorted.length - 2; i >= 0 && msgMessageSortTimestamp(sorted[i]) === tail; i--) {
          if (msgAppendOrder(sorted[i])[0] !== lastKind) { uniform = false; break; }
        }
        msgRealtimeBatches.set(sorted, {ts:tail, kind:uniform ? lastKind : null, order:lastOrder});
      };
      const msgEventIdentityKeys = (chatId, message) => {
        // 无可靠身份的同文连发也必须保留。已有精确身份时不额外登记易复用的官方序号。
        const keys = msgMessageIdentityKeys(message);
        const scope = msgScopeKey(message.chat_type || msgState.chatType, chatId, message.appid || msgState.selectedAppid);
        return keys.map((key) => scope + ':' + key);
      };
      const msgEventWasSeen = (chatId, message) => {
        const primaryId = msgExplicitMessageId(message) || msgMessageKey(message);
        return msgEventIdentityKeys(chatId, message).some((key) => {
          if (!msgState.eventKeys.has(key)) return false;
          const previousId = msgState.eventKeyPrimaryIds.get(key) || '';
          return !(primaryId && previousId && primaryId !== previousId);
        });
      };
      const rememberMsgEvent = (chatId, message) => {
        const eventKeys = msgEventIdentityKeys(chatId, message);
        const primaryId = msgExplicitMessageId(message) || msgMessageKey(message);
        if (eventKeys.some((key) => {
          if (!msgState.eventKeys.has(key)) return false;
          const previousId = msgState.eventKeyPrimaryIds.get(key) || '';
          return !(primaryId && previousId && primaryId !== previousId);
        })) return false;
        eventKeys.forEach((key) => {
          msgState.eventKeys.add(key);
          if (primaryId) msgState.eventKeyPrimaryIds.set(key, primaryId);
          msgState.eventKeyOrder.push(key);
        });
        while (msgState.eventKeyOrder.length > 1000) {
          const oldest = msgState.eventKeyOrder.shift();
          if (oldest) { msgState.eventKeys.delete(oldest); msgState.eventKeyPrimaryIds.delete(oldest); }
        }
        return true;
      };
      // 同一帧只提交一次列表和正文，后台标签页暂停绘制时仍能收尾。
      const scheduleMsgFrame = (callback) => {
        const frame = requestAnimationFrame(() => { clearTimeout(timer); callback(); });
        const timer = setTimeout(() => { cancelAnimationFrame(frame); callback(); }, 100);
        return () => { cancelAnimationFrame(frame); clearTimeout(timer); };
      };
      const cancelMsgChatRender = () => {
        msgState.chatRenderTimer?.();
        msgState.chatRenderTimer = null;
        pendingMsgChatKeys.clear();
      };
      const scheduleMsgChatRender = (key) => {
        pendingMsgChatKeys.add(key);
        if (msgState.chatRenderTimer) return;
        msgState.chatRenderTimer = scheduleMsgFrame(() => {
          msgState.chatRenderTimer = null;
          if ($('page-messages')?.hidden || !pendingMsgChatKeys.size) return;
          renderMsgChats({_incremental:true});
        });
      };
      const scheduleMsgRealtimeMessageRender = (chatId, toBottom, countAsNew = true) => {
        if (msgState.realtimeRenderChatId && msgState.realtimeRenderChatId !== chatId) return;
        msgState.realtimeRenderChatId = chatId;
        if (countAsNew) msgState.realtimeMessageCount += 1;
        msgState.realtimeToBottom = msgState.realtimeToBottom || Boolean(toBottom);
        if (msgState.realtimeMessageTimer) return;
        msgState.realtimeMessageTimer = scheduleMsgFrame(() => {
          msgState.realtimeMessageTimer = null;
          const count = msgState.realtimeMessageCount;
          const shouldFollow = msgState.realtimeToBottom;
          msgState.realtimeMessageCount = 0;
          msgState.realtimeToBottom = false;
          msgState.realtimeRenderChatId = '';
          if (msgState.chatId !== chatId || $('page-messages')?.hidden) return;
          const body = $('msg-body');
          const previousTop = body?.scrollTop || 0;
          const previousHeight = body?.scrollHeight || 0;
          const followLatest = shouldFollow && msgBodyNearBottom(body);
          renderMsgMessages(
            {...(msgState.historyData || {}), messages:msgState.messages},
            {previousTop, previousHeight, toBottom:followLatest, preserveAnchor:!followLatest},
          );
          if (!followLatest && count > 0) showMsgNewMessages(count);
        });
      };
      const cancelMsgRealtimeMessageRender = () => {
        if (msgState.realtimeMessageTimer) {
          msgState.realtimeMessageTimer();
          msgState.realtimeMessageTimer = null;
        }
        msgState.realtimeMessageCount = 0;
        msgState.realtimeToBottom = false;
        msgState.realtimeRenderChatId = '';
      };
      const applyMsgRealtimeEvent = (payload) => {
        const chatId = String(payload.chat_id || '').trim();
        const message = payload.message && typeof payload.message === 'object' ? {...payload.message} : null;
        if (!chatId || !message || !msgInSelectedBot({appid:payload.appid || message.appid})) return;
        const chatType = String(payload.chat_type || message.chat_type || 'group');
        if (msgIsKnownCleared(message, chatType, chatId, payload.appid || message.appid)) return;
        const chatKey = msgScopeKey(chatType, chatId, payload.appid || message.appid);
        const existing = msgState.realtimeChats.get(chatKey) || msgChatIndex.get(chatKey) || {};
        const eventAppid = String(payload.appid || message.appid || existing.appid || '').trim();
        if (payload.chat_type && message.chat_type && String(payload.chat_type) !== String(message.chat_type)) return;
        if (payload.appid && message.appid && String(payload.appid).trim() !== String(message.appid).trim()) return;
        if (existing.chat_type && String(existing.chat_type) !== chatType) return;
        if (existing.appid && eventAppid && String(existing.appid).trim() !== eventAppid) return;
        const currentAppid = String(msgState.chatAppid || msgState.historyData?.messages?.find((item) => item?.appid)?.appid || '').trim();
        const matchesCurrent = msgState.chatId === chatId && msgState.chatType === chatType
          && (!currentAppid || currentAppid === eventAppid);
        // 实时事件不能改变当前选中的机器人身份。
        const messageKey = msgMessageKey(message);
        dropMsgOpeningPrefetch(chatKey);
        if (msgIsRecalled(message)) {
          msgState.historyCache.delete(chatKey);
          if ([...msgHistoryPrefetch.values()].some((entry) => entry.scope === chatKey)) discardMsgHistoryPrefetch();
        }
        const recalledIndex = matchesCurrent && messageKey && msgIsRecalled(message) ? findRealtimeMessage(message) : -1;
        if (msgIsRecalled(message) && recalledIndex >= 0) {
          msgState.messages = msgState.messages.map((item, index) => index === recalledIndex ? {...item, recalled:true} : item);
          if (msgState.chatId === chatId && !$('page-messages')?.hidden) {
            const body = $('msg-body');
            renderMsgMessages(
              {...(msgState.historyData || {}), messages:msgState.messages},
              {recallUpdate:true, previousTop:body?.scrollTop || 0, previousHeight:body?.scrollHeight || 0},
            );
          }
          return;
        }
        const eventUserId = String(message.user_id || '').trim();
        const eventSource = String(message.source || '').trim();
        const eventIsSelf = Boolean(message.is_self)
          || eventSource.startsWith('bot_')
          || eventSource === 'web_panel';
        const eventIsContact = chatType === 'user' && eventUserId === chatId && !eventIsSelf
          && !msgIsBot(message, payload.member_profiles?.[eventUserId] || {});
        const isNewEvent = rememberMsgEvent(chatId, message);
        const friendState = chatType === 'user' ? syncMsgFriendState(chatId, {...payload, chat_type:chatType, appid:eventAppid}, isNewEvent && ['friend_add','friend_del'].includes(String(message.source || ''))) : {};
        const friendChanged = chatType === 'user' && (String(friendState.friend_status || '') !== String(existing.friend_status || '') || Number(friendState.friend_checked_at || 0) !== Number(existing.friend_checked_at || 0));
        let profilesChanged = false;
        if (matchesCurrent && (chatType !== 'user' || eventIsContact)) {
          // 实时推送只合并涉及的成员。批量渲染前不逐条复制、序列化整个群的资料。
          const ids = new Set(Object.keys(payload.member_profiles || {}).map((id) => id.trim()));
          if (eventUserId) ids.add(eventUserId);
          const previous = Object.fromEntries([...ids].filter((id) => Object.hasOwn(msgState.profiles, id))
            .map((id) => [id, msgState.profiles[id]]));
          const changes = mergeMsgProfiles(mergeMsgProfileMaps(previous, payload.member_profiles), [message]);
          for (const [id, profile] of Object.entries(changes)) {
            if (!profile || JSON.stringify(previous[id]) === JSON.stringify(profile)) continue;
            msgState.profiles[id] = profile;
            profilesChanged = true;
          }
          if (profilesChanged) msgState.historyData = {...(msgState.historyData || {}), member_profiles:msgState.profiles};
        }
        const referencesChanged = matchesCurrent && Boolean(payload.references)
          && JSON.stringify(payload.references) !== JSON.stringify(msgState.historyData?.references || {});
        if (matchesCurrent && payload.references) {
          msgState.historyData = {...(msgState.historyData || {}), references:{...(msgState.historyData?.references || {}), ...payload.references}};
        }
        const isViewing = matchesCurrent && !$('page-messages')?.hidden;
        const body = $('msg-body');
        const followLatest = isViewing && !msgState.recalledOnly && !msgQuoteJump.pending && !msgQuoteJump.anchorAbort && !msgState.historyWindow
          && !msgState.bottomFollowPaused && msgState.pendingNewMessages === 0
          && (body?.classList.contains('msg-follow-bottom') || msgBodyNearBottom(body));
        if (isNewEvent && !followLatest) msgReadOverrides.delete(chatKey);
        const payloadUnread = Number(payload.unread);
        const fallbackUnread = Math.max(0, Number(existing.unread || 0) + (isNewEvent ? 1 : 0));
        const unread = followLatest
          ? 0
          : (Number.isFinite(payloadUnread) ? Math.max(0, payloadUnread) : fallbackUnread);
        const eventAvatar = String(
          message.avatar
          || payload.member_profiles?.[eventUserId]?.avatar
          || '',
        ).trim();
        const existingAvatar = String(existing.avatar || existing.avatar_url || '').trim();
        const contactProfile = (matchesCurrent ? msgState.profiles?.[chatId] : eventIsContact ? payload.member_profiles?.[chatId] : {}) || {};
        const contactAvatar = String(contactProfile.avatar || '').trim();
        const botAvatar = String(botProfileForAppid(payload.appid || message.appid || existing.appid).avatar || '').trim();
        const preservedAvatar = contactAvatar
          || (existingAvatar && (!botAvatar || existingAvatar !== botAvatar) ? existingAvatar : '');
        const overlayAvatar = chatType === 'user' && !eventIsContact
          ? preservedAvatar
          : (eventAvatar || preservedAvatar);
        const eventContactName = eventIsContact ? validMsgNickname(message.nickname, chatId) : '';
        const previousContactName = validMsgNickname(existing._private_nickname, chatId)
          || validMsgNickname(existing.nickname, chatId) || validMsgNickname(contactProfile.nickname || contactProfile.username, chatId);
        const eventContactBlank = eventIsContact
          && Boolean(message.nickname_blank === true || isBlankMsgNickname(message.nickname));
        const contactNameTs = Number(message.nickname_ts ?? message.ts ?? 0);
        const previousContactState = pickMsgNicknameState(chatId, existing, contactProfile);
        const oldContactNameTs = Number(previousContactState?.nickname_ts || 0);
        const previousContactKnown = Boolean(previousContactName || previousContactState?.nickname_blank);
        const replacesProfileName = previousContactState?.nickname_source === 'profile';
        const contactNameChanged = (eventContactName || eventContactBlank)
          && (replacesProfileName || !oldContactNameTs || (contactNameTs && contactNameTs >= oldContactNameTs))
          && (replacesProfileName || !(previousContactState?.nickname_blank && !eventContactBlank && contactNameTs === oldContactNameTs))
          && (replacesProfileName || isNewEvent || !previousContactKnown || contactNameTs > oldContactNameTs
            || (eventContactBlank && !previousContactState?.nickname_blank && contactNameTs === oldContactNameTs));
        const contactPatch = contactNameChanged
          ? {_private_nickname:eventContactBlank ? '' : eventContactName, _private_nickname_blank:eventContactBlank, _private_nickname_ts:contactNameTs,
            _private_nickname_source:'event', nickname_blank:eventContactBlank, nickname_ts:contactNameTs, nickname_source:'event'} : {};
        const contactName = contactNameChanged ? (eventContactBlank ? '\u00a0' : eventContactName)
          : (msgLivePrivateNickname(existing, chatId) || (existing.nickname_blank ? '\u00a0' : existing.nickname) || chatId);
        const overlay = {
          ...existing,
          chat_id:chatId,
          chat_type:chatType,
          appid:String(payload.appid || message.appid || existing.appid || ''),
          nickname:chatType === 'user' ? (existing.remark || contactName) : (existing.nickname || chatId),
          ...contactPatch,
          avatar:overlayAvatar,
          ...msgRealtimeChatSummary(payload, message, existing),
          ...friendState,
          msg_count:Math.max(0, Number(existing.msg_count || 0) + (isNewEvent ? 1 : 0)),
          unread,
        };
        msgState.realtimeChats.set(chatKey, overlay);
        const avatarChanged = eventIsContact && overlayAvatar !== existingAvatar;
        if (friendChanged || contactNameChanged || avatarChanged || isNewEvent || overlay.last_content !== existing.last_content || overlay.last_ts !== existing.last_ts
          || JSON.stringify(overlay.mention_profiles) !== JSON.stringify(existing.mention_profiles)
            || !msgChatIndex.has(chatKey)) {
          scheduleMsgChatRender(chatKey);
        }
        if (!isViewing) return;
        if (friendChanged || contactNameChanged) updateMsgHead({...msgState.historyData, ...friendState, chat_name:overlay.nickname});
        if (msgState.recalledOnly) {
          if (msgIsRecalled(message) && !msgState.historyWindow) void loadMsgHistory(false, true);
          return;
        }
        const realtimeMessage = {...message, chat_type:chatType, appid:String(payload.appid || message.appid || '')};
        const existingIndex = findRealtimeMessage(realtimeMessage);
        if (existingIndex >= 0) {
          const existingMessage = msgState.messages[existingIndex];
          const mergedMessage = mergeMsgRealtimeMessage(existingMessage, realtimeMessage);
          const messageChanged = JSON.stringify(existingMessage) !== JSON.stringify(mergedMessage);
          if (messageChanged) {
            msgState.messages = msgState.messages.map((item, index) => index === existingIndex ? mergedMessage : item);
          }
          if (messageChanged || profilesChanged || referencesChanged) scheduleMsgRealtimeMessageRender(chatId, false, false);
        } else if (isNewEvent && (msgState.historyWindow || msgQuoteJump.pending)) {
          if (msgState.historyWindow) markMsgHistoryWindowHasNewer(body);
          showMsgNewMessages(1);
        } else if (isNewEvent) {
          appendRealtimeMessage(realtimeMessage);
          scheduleMsgRealtimeMessageRender(chatId, followLatest);
        }
        if (isNewEvent && followLatest) markMsgRead(chatId, true, chatType, eventAppid);
      };
      // 状态推送、角色快照和后台扫描共用当前作用域的角色投影，推送不触发额外查询。
      const syncMsgGroupRole = (chatId, appid, membership, chat, updateCurrent = true) => {
        if (!appid || appid !== msgState.selectedAppid) return null;
        const removed = membership.membership_status === 'removed';
        const role = removed ? '' : membership.bot_role;
        if (!removed && (membership.membership_status !== 'active' || !['owner','admin','member'].includes(role))) return null;
        const isAdmin = role === 'owner' || role === 'admin';
        const key = JSON.stringify([chatId, appid]);
        if (removed) composerMentionPicker.roles.delete(key);
        else composerMentionPicker.roles.set(key, role);
        msgState.adminByChat.set(chatId, isAdmin);
        msgState.adminScanFailures.delete(chatId);
        if (chat) chat.is_admin = isAdmin;
        const localAdmins = getLocalAdminGroups();
        if (localAdmins.has(chatId) !== isAdmin) {
          if (isAdmin) localAdmins.add(chatId);
          else localAdmins.delete(chatId);
          saveLocalAdminGroups(localAdmins);
        }
        if (updateCurrent && msgMatchesCurrent('group', chatId, appid)) {
          const changed = msgState.botRole !== role || msgState.botIsAdmin !== isAdmin;
          msgState.botRole = role;
          msgState.botIsAdmin = isAdmin;
          updateMsgAdminTag();
          if (changed) rerenderMsgRoleTags();
        }
        return isAdmin;
      };
      const applyMsgGroupStatus = (payload) => {
        if (!msgInSelectedBot(payload) || (payload.chat_type && payload.chat_type !== 'group')) return;
        const chatId = String(payload.chat_id || '').trim(), appid = String(payload.appid || '').trim();
        const incoming = readMsgGroupState(payload);
        if (!chatId || !incoming || (payload.group_openid && String(payload.group_openid) !== chatId)) return;
        const membership = syncMsgGroupState(chatId, payload, appid);
        if (incoming.membership_revision < membership.membership_revision || incoming.membership_status !== membership.membership_status) return;
        const current = msgChatIndex.get(msgScopeKey('group', chatId, appid));
        syncMsgGroupRole(chatId, appid, membership, current);
        const session = groupSettingsState.session;
        if (groupSettingsCurrent(session) && session.target.chat_id === chatId && session.target.appid === appid) {
          renderGroupSettingsProfile(session, {...membership, chat_id:chatId, appid}, true);
        }
        if (msgMatchesCurrent('group', chatId, appid)) updateMsgHead({chat_name:current?.nickname || chatId, group_info:membership});
        scheduleMsgChatRender(msgScopeKey('group', chatId, appid));
      };
      const applyMsgGroupInfo = (payload) => {
        if (!msgInSelectedBot(payload) || (payload.chat_type && payload.chat_type !== 'group')) return;
        const chatId = String(payload?.chat_id || payload?.group_openid || '').trim();
        if (!chatId || (payload.group_openid && String(payload.group_openid) !== chatId)) return;
        const memberNum = msgKnownGroupMemberCount(payload?.member_num, payload?.group_member_num);
        const groupName = String(payload?.group_name || '').trim();
        const groupPhoto = msgGroupPhoto(payload);
        const appid = String(payload?.appid || '').trim();
        const updatedAt = Number(payload?.updated_at || 0);
        const membership = syncMsgGroupState(chatId, payload, appid);
        const update = (chat) => {
          if (String(chat.chat_id || '') !== chatId || String(chat.chat_type || 'group') !== 'group' || (appid && chat.appid && String(chat.appid) !== appid)) return chat;
          if (updatedAt && Number(chat.group_info_updated_at || 0) > updatedAt) return chat;
          const next = {...chat};
          if (memberNum !== null) next.member_num = next.group_member_num = memberNum;
          if (groupName) { next.group_name = groupName; next.nickname = String(next.remark || groupName); }
          if (groupPhoto || payload.group_avatar === '') {
            next.group_avatar = groupPhoto;
            delete next.group_avatar_url;
          }
          groupProfileFields.forEach((field) => {
            const value = payload[field];
            if (field === 'group_tags' ? Array.isArray(value) : typeof value === 'string') next[field] = field === 'group_tags' ? value.filter((tag) => typeof tag === 'string') : value;
          });
          if (updatedAt) next.group_info_updated_at = updatedAt;
          return next;
        };
        const scope = msgScopeKey('group', chatId, appid);
        const current = msgChatIndex.get(scope);
        if (current) Object.assign(current, update(current));
        const overlay = msgState.realtimeChats.get(scope);
        if (overlay || current) msgState.realtimeChats.set(scope, update(overlay || current));
        if (msgState.chatId === chatId && msgState.chatType === 'group') {
          updateMsgHead({group_info:current ? {group_name:current.group_name, member_num:current.member_num ?? current.group_member_num, updated_at:current.group_info_updated_at, ...membership} : payload});
        }
        const session = groupSettingsState.session;
        if (groupSettingsCurrent(session) && session.target.chat_id === chatId) renderGroupSettingsProfile(session, payload);
        if (groupPhoto || payload.group_avatar === '' || groupName || readMsgGroupState(payload)) scheduleMsgChatRender(scope);
      };

      const toggleMsgSelect = (row, mid) => {
        if (!mid) return;
        if (msgState.selected.has(mid)) { msgState.selected.delete(mid); row.classList.remove('selected'); }
        else { msgState.selected.add(mid); row.classList.add('selected'); }
        $('msg-multi-count').textContent = `已选 ${msgState.selected.size} 条`;
      };
      const discardMsgHistoryPrefetch = () => {
        for (const entry of msgHistoryPrefetch.values()) entry.controller.abort();
        msgHistoryPrefetch.clear();
      };
      const requestMsgHistoryPage = (chatId, chatType, appid, beforeId, beforeKey, limit, signal, recalledOnly = msgState.recalledOnly) => api('message/history', {
        method:'POST', priority:beforeId || beforeKey ? 'auto' : 'high', body:JSON.stringify({
          chat_id:chatId, chat_type:chatType, appid, before_id:beforeId, limit,
          ...(recalledOnly ? {recalled_only:true, history_window:true} : {}),
          ...(!beforeId && beforeKey ? beforeKey : {}),
        }), signal,
      });
      // One short-lived first page, separate from the active chat's scroll prefetch.
      const msgOpeningPrefetch = {pending:null, entry:null};
      const stopMsgOpeningIntent = (row = null) => {
        const pending = msgOpeningPrefetch.pending;
        if (!pending || (row && pending.row !== row)) return;
        clearTimeout(pending.timer);
        msgOpeningPrefetch.pending = null;
      };
      const dropMsgOpeningPrefetch = (scope = '') => {
        if (!scope || msgOpeningPrefetch.pending?.scope === scope) stopMsgOpeningIntent();
        const entry = msgOpeningPrefetch.entry;
        if (!entry || (scope && entry.scope !== scope)) return;
        msgOpeningPrefetch.entry = null;
        clearTimeout(entry.timer);
        entry.controller.abort();
      };
      const queueMsgOpeningPrefetch = (row, immediate = false) => {
        const {msgChat:chatId, msgType:chatType, msgAppid:appid} = row.dataset;
        if (!chatId || !['group', 'user'].includes(chatType) || !appid || appid !== msgState.selectedAppid
          || msgMatchesCurrent(chatType, chatId, appid) || groupSettingsState.mutating
          || navigator.connection?.saveData || document.visibilityState === 'hidden'
          || $('page-messages')?.hidden) return;
        const scope = msgScopeKey(chatType, chatId, appid);
        if (msgState.historyCache.get(scope)?.messages?.length || msgOpeningPrefetch.entry?.scope === scope
          || (!immediate && msgOpeningPrefetch.pending?.scope === scope)) return;
        stopMsgOpeningIntent();
        const start = () => {
          msgOpeningPrefetch.pending = null;
          if (!row.isConnected || appid !== msgState.selectedAppid || msgMatchesCurrent(chatType, chatId, appid)
            || groupSettingsState.mutating || document.visibilityState === 'hidden' || $('page-messages')?.hidden) return;
          dropMsgOpeningPrefetch();
          const controller = new AbortController();
          const entry = {scope, controller, timer:0, promise:null};
          entry.timer = setTimeout(() => dropMsgOpeningPrefetch(scope), 8000);
          msgOpeningPrefetch.entry = entry;
          entry.promise = requestMsgHistoryPage(chatId, chatType, appid, 0, '', msgHistoryInitialPageSize,
            controller.signal, false).then((data) => (
              data.chat_id === chatId && data.chat_type === chatType && String(data.appid || '') === appid
                && data.recalled_only !== true ? data : null
            ));
          // 无人接收的预取也要处理拒绝。点选时仍需保留真实状态码，尤其不能重放 401。
          void entry.promise.catch(() => {});
        };
        if (immediate) start();
        else msgOpeningPrefetch.pending = {row, scope, timer:setTimeout(start, 80)};
      };
      const takeMsgOpeningPrefetch = (scope) => {
        stopMsgOpeningIntent();
        const entry = msgOpeningPrefetch.entry;
        if (!entry || entry.scope !== scope) {
          dropMsgOpeningPrefetch();
          return null;
        }
        msgOpeningPrefetch.entry = null;
        clearTimeout(entry.timer);
        return entry;
      };
      // 同一秒可跨多页。内存消息必须精确定位，不得用时间戳跳过同秒的其他记录。
      const msgOlderRowId = () => {
        const firstId = Number(msgState.messages[0]?.id || 0);
        if (msgState.recalledOnly) return firstId;
        // 展示按时间排序，迟到的消息可能有更大的主键。翻页边界只取窗口内最小的真实主键。
        let oldest = 0;
        for (const message of msgState.messages) {
          const id = Number(message.id);
          if (Number.isSafeInteger(id) && id > 0 && (!oldest || id < oldest)) oldest = id;
        }
        return oldest;
      };
      const msgOlderHistoryKey = (message) => {
        if (msgState.recalledOnly) {
          const id = msgExplicitMessageId(message);
          return id ? {before_message_id:id} : null;
        }
        if (!msgHasHistoryOrder(message)) return null;
        let order = message.history_order;
        for (const item of msgState.messages) {
          if (!msgHasHistoryOrder(item) || item.history_origin !== message.history_origin) return null;
          order = Math.min(order, item.history_order);
        }
        return {before_origin:message.history_origin, before_order:order};
      };
      const msgOlderPrefetchKey = (beforeId, beforeKey) => JSON.stringify(['latest', msgState.recalledOnly, beforeId || beforeKey]);
      const currentMsgHistoryPrefetch = (direction, scope, key) => {
        const entry = msgHistoryPrefetch.get(direction);
        if (!entry) return null;
        if (entry.scope === scope && entry.key === key && !entry.controller.signal.aborted
          && Date.now() - entry.startedAt < msgHistoryPrefetchLifetime) return entry;
        entry.controller.abort();
        msgHistoryPrefetch.delete(direction);
        return null;
      };
      const takeMsgHistoryPrefetch = (direction, scope, key) => {
        const entry = currentMsgHistoryPrefetch(direction, scope, key);
        if (entry) msgHistoryPrefetch.delete(direction);
        return entry;
      };
      const rememberMsgHistoryPrefetch = (direction, entry) => {
        msgHistoryPrefetch.get(direction)?.controller.abort();
        msgHistoryPrefetch.set(direction, entry);
      };
      const startMsgHistoryPrefetch = (direction, scope, key, request) => {
        const controller = new AbortController();
        const entry = {scope, key, controller, startedAt:Date.now(), promise:null};
        rememberMsgHistoryPrefetch(direction, entry);
        const timeout = setTimeout(() => controller.abort(), 18000);
        entry.promise = request(controller.signal).catch(() => {
          if (msgHistoryPrefetch.get(direction) === entry) msgHistoryPrefetch.delete(direction);
          return null;
        }).finally(() => clearTimeout(timeout));
      };
      const cacheMsgHistoryRemainder = (direction, key, remainder, source) => {
        if (!source || source.controller.signal.aborted || Date.now() - source.startedAt >= msgHistoryPrefetchLifetime) return;
        rememberMsgHistoryPrefetch(direction, {...source, key, local:source.local ? remainder : null, promise:Promise.resolve(remainder)});
      };
      const cacheMsgHistoryReversal = (direction, scope, previousCursor, removed, history, hasBeyond) => {
        const cursor = msgWindowCursor(direction);
        if (!cursor) return;
        const previous = previousCursor && currentMsgHistoryPrefetch(direction, scope, JSON.stringify(previousCursor));
        const older = direction === 'before';
        const flag = older ? 'has_more' : 'has_newer';
        const buffered = previous?.local;
        const messages = dedupeMsgMessages(older
          ? [...(buffered?.messages || []), ...removed]
          : [...removed, ...(buffered?.messages || [])]);
        const limit = msgHistoryPrefetchSize;
        const data = {
          ...history,
          messages:older ? messages.slice(-limit) : messages.slice(0, limit),
          references:{...(buffered?.references || {}), ...(history.references || {})},
          [flag]:Boolean(buffered ? buffered[flag] : hasBeyond) || messages.length > limit,
        };
        const entry = {scope, key:JSON.stringify(cursor), controller:new AbortController(),
          startedAt:buffered ? previous.startedAt : Date.now(), local:data, promise:Promise.resolve(data)};
        rememberMsgHistoryPrefetch(direction, entry);
      };
      const sanitizeMsgHistoryPage = (data, direction, cursor, chatType, chatId, appid, localReversal = false) => {
        const boundary = Number(cursor?.[direction + '_id'] || 0);
        return dedupeMsgMessages((data.messages || []).filter((message) => {
          if (String(message?.appid || '').trim() !== appid
            || (message.chat_type && String(message.chat_type) !== chatType)
            || (message._session && String(message._session) !== chatId)
            || (message.chat_id && String(message.chat_id) !== chatId)
            || msgIsKnownCleared(message, chatType, chatId, appid)
            || (msgState.recalledOnly && !msgIsRecalled(message))) return false;
          if (!boundary) return true;
          const id = Number(message.id || 0);
          if (direction === 'after' && id === 0) {
            // 仅接纳当前窗口反向缓存中的未落库消息，远端数字游标仍须严格校验主键。
            return msgState.recalledOnly ? Boolean(normalizeMsgIdentity(message.message_id))
              : localReversal && msgHasHistoryOrder(message);
          }
          return Number.isSafeInteger(id) && id > 0 && (direction === 'before' ? id < boundary : id > boundary);
        }));
      };
      const splitMsgHistoryPage = (data, direction, cursor, limit, chatType, chatId, appid, localReversal = false) => {
        let messages = sanitizeMsgHistoryPage(data, direction, cursor, chatType, chatId, appid, localReversal);
        if (messages.length <= limit) return {page:{...data, messages}, remainder:null};
        messages = sortMsgMessagesForPaging(messages);
        const older = direction === 'before';
        const page = {...data, messages:older ? messages.slice(-limit) : messages.slice(0, limit),
          [older ? 'has_more' : 'has_newer']:true};
        const remainder = {...data, messages:older ? messages.slice(0, -limit) : messages.slice(limit)};
        return {page, remainder};
      };
      const warmMsgOlderHistory = () => {
        if (msgHistoryEdgeSuppressesWarm('before') || !msgState.chatId || !msgState.historyData?.has_more || msgState.historyOlderLoading
          || msgState.historyWindow || msgQuoteJump.pending || msgQuoteJump.anchorAbort
          || $('page-messages')?.hidden || document.visibilityState === 'hidden') return;
        const {chatId, chatType, chatAppid} = msgState;
        const oldest = msgState.messages[0];
        const beforeId = msgOlderRowId();
        const beforeKey = beforeId ? '' : msgOlderHistoryKey(oldest);
        if (!beforeId && !beforeKey) return;
        const scope = msgScopeKey(chatType, chatId, chatAppid);
        const key = msgOlderPrefetchKey(beforeId, beforeKey);
        if (currentMsgHistoryPrefetch('before', scope, key)) return;
        startMsgHistoryPrefetch('before', scope, key, (signal) => requestMsgHistoryPage(chatId, chatType, chatAppid,
          beforeId, beforeKey, beforeId ? msgHistoryPrefetchSize : msgHistoryInitialPageSize, signal));
      };
      // 只有用户点开的只读首屏可在一次短暂故障后重取。第一次包括已经在途的意图预取，
      // 两次共用原有总时限。换群、清理和隐藏离页由外层 signal 终止，不补发请求。
      let msgOpeningRead = null;
      const readOpeningMsgPage = async (entry, signal, request) => {
        const first = entry?.controller || new AbortController();
        const stop = () => first.abort();
        signal.addEventListener('abort', stop, {once:true});
        let stalled = false;
        const timer = setTimeout(() => { stalled = true; stop(); }, 3200);
        try {
          const data = await (entry?.promise || request(first.signal));
          if (data && !signal.aborted) return data;
        } catch (error) {
          if (signal.aborted || !canRetryMsgHistory(error, stalled)) throw error;
        } finally {
          clearTimeout(timer);
          signal.removeEventListener('abort', stop);
        }
        if (signal.aborted) throw new DOMException('已取消', 'AbortError');
        return request(signal);
      };
      const loadMsgHistory = async (older = false, quiet = false, authoritative = false, opening = false,
        olderLimit = msgHistoryInitialPageSize, automatic = null) => {
        if (!msgState.chatId) return;
        if (msgQuoteJump.pending || (quiet && msgState.historyWindow)) return;
        if (older && msgState.historyWindow) return loadMsgWindowPage('before', olderLimit, automatic);
        const returningWindow = !older ? msgState.historyWindow : null;
        if (returningWindow) {
          cancelMsgQuoteJump();
          discardMsgHistoryPrefetch();
        }
        const requestScope = msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid);
        // 后台校准不能中止尚未返回的首屏；切换和主动刷新仍可替换旧请求。
        if (!older && quiet && msgState.historyActiveScope === requestScope
          && msgState.historyAbort && !msgState.historyAbort.signal.aborted) return;
        if (older && msgState.historyOlderLoading) return;
        const beforeId = older ? msgOlderRowId() : 0;
        const before = older && !beforeId ? msgOlderHistoryKey(msgState.messages[0]) : null;
        if (older && !beforeId && !before) {
          if (!automatic) toast('找不到历史消息位置，请刷新后重试');
          return 'failed';
        }
        if (older) msgState.historyOlderLoading = true;
        $('msg-composer').hidden = msgState.chatRemoved;
        const requestId = Number(msgState[older ? 'historyOlderRequest' : 'historyRequest'] || 0) + 1;
        msgState[older ? 'historyOlderRequest' : 'historyRequest'] = requestId;
        const previousAbort = msgState[older ? 'historyOlderAbort' : 'historyAbort'];
        if (previousAbort) previousAbort.abort();
        const smallPage = opening && !older && !quiet && !returningWindow;
        const prefetched = older ? takeMsgHistoryPrefetch('before', requestScope, msgOlderPrefetchKey(beforeId, before))
          : smallPage && !msgState.recalledOnly ? takeMsgOpeningPrefetch(requestScope) : null;
        const controller = (!smallPage && prefetched?.controller) || new AbortController();
        msgState[older ? 'historyOlderAbort' : 'historyAbort'] = controller;
        if (!older) msgState.historyActiveScope = requestScope;
        let timedOut = false;
        const historyTimeoutId = setTimeout(() => { timedOut = true; controller.abort(); }, 18000);
        const requestChatId = msgState.chatId;
        const requestChatType = msgState.chatType;
        const requestAppid = msgState.chatAppid;
        const requestIsCurrent = () => requestId === Number(msgState[older ? 'historyOlderRequest' : 'historyRequest'] || 0)
          && msgMatchesCurrent(requestChatType, requestChatId, requestAppid);
        const body = $('msg-body');
        const previousTop = body?.scrollTop || 0;
        const previousHeight = body?.scrollHeight || 0;
        const previousLast = msgState.renderedChatId === requestChatId
          ? msgMessageKey(msgState.messages[msgState.messages.length - 1]) : '';
        const historyCacheKey = msgScopeKey(requestChatType, requestChatId, requestAppid);
        const messagesAtRequest = msgState.messages.map((message) => ({...message}));
        let loadedPage = false;
        let requesting = true;
        try {
          const historyLimit = older ? olderLimit
            : (smallPage || quiet) ? msgHistoryInitialPageSize : msgHistoryPageSize;
          const recalledOnly = msgState.recalledOnly;
          const requestPage = (signal) => requestMsgHistoryPage(requestChatId, requestChatType, requestAppid,
            beforeId, before, historyLimit, signal, recalledOnly);
          let data;
          if (smallPage) {
            const read = msgOpeningRead = readOpeningMsgPage(prefetched, controller.signal, requestPage);
            try { data = await read; }
            finally { if (msgOpeningRead === read) msgOpeningRead = null; }
          } else {
            data = prefetched ? await prefetched.promise : null;
            if (!data && requestIsCurrent() && !controller.signal.aborted) data = await requestPage(controller.signal);
          }
          if (!requestIsCurrent()) return;
          if (timedOut) throw new DOMException('消息加载超时', 'TimeoutError');
          if (controller.signal.aborted) return automatic ? 'retry' : undefined;
          requesting = false;
          if (!requestIsCurrent() || (!older && !returningWindow && msgState.historyWindow)
            || (data.recalled_only === true) !== msgState.recalledOnly
            || (data.appid && String(data.appid).trim() !== requestAppid)
            || (data.chat_id && String(data.chat_id) !== requestChatId)
            || (data.chat_type && data.chat_type !== requestChatType)) return;
          if (automatic && !msgHistoryEdgeIsCurrent(automatic, body)) {
            if (prefetched && msgHistoryEdgeScopeMatches(automatic)) rememberMsgHistoryPrefetch('before', prefetched);
            return;
          }
          let remainder = null;
          if (older) {
            const split = splitMsgHistoryPage(data, 'before', {before_id:beforeId},
              olderLimit, requestChatType, requestChatId, requestAppid);
            data = split.page;
            remainder = beforeId ? split.remainder : null;
          } else data.messages = sanitizeMsgHistoryPage(data, 'after', null, requestChatType, requestChatId, requestAppid);
          const incoming = mergeMsgRecalledStates(data.messages);
          // 等待期间实时消息可能已首屏渲染，按当前页面状态判断是否仍是第一次显示。
          const newChat = msgState.renderedChatId !== requestChatId;
          const forceInitialBottom = !older && msgState.initialScrollChatId === requestChatId;
          const sameRenderedPage = !returningWindow && !older && !newChat
            && msgState.messageRenderSignature !== null
            && msgMessageListsEqual(incoming, msgState.messages)
            && JSON.stringify(data.member_profiles || {}) === JSON.stringify(msgState.historyData?.member_profiles || {})
            && JSON.stringify(data.references || {}) === JSON.stringify(msgState.historyData?.references || {})
            && Boolean(data.has_more) === Boolean(msgState.historyData?.has_more);
          if (sameRenderedPage) {
            msgState.historyData = {...(msgState.historyData || {}), ...data, messages:incoming};
            msgState.profiles = mergeMsgProfiles(
              mergeMsgProfileMaps(msgState.profiles, data.member_profiles),
              incoming,
            );
            updateMsgHead(data);
            cacheMsgHistory(historyCacheKey, {...data, messages:incoming.map((message) => ({...message}))});
            loadedPage = true;
            if (forceInitialBottom) {
              msgState.initialScrollChatId = '';
              scrollMsgBodyToBottom(body, requestChatId);
            }
            return;
          }
          const currentMessages = Array.isArray(msgState.messages) ? msgState.messages : [];
          const concurrentMessages = currentMessages.filter((message) => {
            const before = messagesAtRequest.find((snapshot) => msgMessagesMatch(snapshot, message));
            return !before || JSON.stringify(before) !== JSON.stringify(message);
          });
          let newCount = 0;
          if (!older && previousLast) {
            newCount = incoming.filter((message) =>
              !messagesAtRequest.some((snapshot) => msgMessagesMatch(snapshot, message))
              && !currentMessages.some((current) => msgMessagesMatch(current, message))
              && !msgEventWasSeen(requestChatId, message)).length;
          }
          const renderTop = body?.scrollTop ?? previousTop;
          const renderHeight = body?.scrollHeight ?? previousHeight;
          const renderNearBottom = forceInitialBottom || Boolean(returningWindow) || newChat
            || (!msgState.bottomFollowPaused && (body?.classList.contains('msg-follow-bottom') || msgBodyNearBottom(body)));
          // 轮询可能在上翻页完成后才返回；保留当前已展开的更早消息，避免刷新把它们截掉。
          const preserveLoadedHistory = !returningWindow && !older && !newChat && currentMessages.length > incoming.length;
          if (quiet && preserveLoadedHistory && msgState.historyData && !msgState.historyData.has_more) {
            data.has_more = false;
          }
          const preserveAfterClear = [...msgHistoryClearBoundaries.values()].some((boundary) => msgClearScopeMatches(boundary, requestChatType, requestChatId, requestAppid));
          if (returningWindow) msgState.historyWindow = null;
          msgState.messages = older
            ? dedupeMsgMessages([...incoming, ...currentMessages])
            : returningWindow ? dedupeMsgMessages([...incoming, ...concurrentMessages])
            : (authoritative || smallPage)
              ? dedupeMsgMessages([...incoming, ...concurrentMessages])
              : ((preserveLoadedHistory || preserveAfterClear)
                ? dedupeMsgMessages([...currentMessages, ...incoming])
                : dedupeMsgMessages([...incoming, ...concurrentMessages]));
          renderMsgMessages(
            {...data, messages: msgState.messages},
            {
              prepend:older,
              previousTop:renderTop,
              previousHeight:renderHeight,
              toBottom:!older && renderNearBottom,
              preserveAnchor:!older && !renderNearBottom,
            },
          );
          if (forceInitialBottom) {
            msgState.initialScrollChatId = '';
          }
          if (!older && !msgState.historyWindow) cacheMsgHistory(historyCacheKey, {...data, messages:msgState.messages});
          if (remainder) {
            const windowCursor = msgState.historyWindow ? msgWindowCursor('before') : null;
            const nextBeforeId = msgOlderRowId();
            if (windowCursor || nextBeforeId > 0) {
              const key = windowCursor ? JSON.stringify(windowCursor) : msgOlderPrefetchKey(nextBeforeId, '');
              cacheMsgHistoryRemainder('before', key, remainder, prefetched);
            }
          }
          loadedPage = !older || (incoming.length > 0 && (beforeId
            ? msgOlderRowId() !== beforeId
            : JSON.stringify(msgOlderHistoryKey(msgState.messages[0])) !== JSON.stringify(before)));
          if (!older && !renderNearBottom && newCount > 0) showMsgNewMessages(newCount);
          // 首次打开会话获取一次群内权限；继续向上分页时不重复请求官方接口。
          if (!older) {
            void loadGroupRoles(true).then(() => loadMuteStates());
          }
        } catch (error) {
          if (!requestIsCurrent()) return;
          if (error.name === 'AbortError' && !timedOut && !(automatic && controller.signal.aborted)) return;
          if (automatic && error.status !== 401) {
            return requesting && canRetryMsgHistory(error, timedOut || controller.signal.aborted) ? 'retry' : 'failed';
          }
          if (!older && msgState.initialScrollChatId === requestChatId) {
            msgState.initialScrollChatId = '';
            cancelMsgBottomPosition(body, true);
            body.scrollTop = body.scrollHeight;
          }
          if (error.status === 401) { showAuthError(error); return; }
          const message = timedOut ? '消息加载超时，请重试' : '消息加载失败，请重试';
          if (!older && !msgState.messages.length && body?.querySelector('.msg-loading')) {
            body.innerHTML = `<div class="msg-empty msg-load-error" role="status">${message}<button type="button" class="msg-load-retry" data-msg-history-retry>重新加载</button></div>`;
            body.querySelector('[data-msg-history-retry]')?.addEventListener('click', () => {
              if (!msgMatchesCurrent(requestChatType, requestChatId, requestAppid)) return;
              body.innerHTML = '<div class="msg-loading" role="status" aria-label="正在加载消息"><span></span><span></span><span></span></div>';
              void loadMsgHistory(false, false, authoritative, opening);
            });
          } else if (!quiet || timedOut) toast(message);
        }
        finally {
          clearTimeout(historyTimeoutId);
          const abortKey = older ? 'historyOlderAbort' : 'historyAbort';
          if (msgState[abortKey] === controller) {
            msgState[abortKey] = null;
            if (!older) msgState.historyActiveScope = '';
          }
          if (older && requestId === msgState.historyOlderRequest) msgState.historyOlderLoading = false;
          if (loadedPage && requestIsCurrent()) {
            if (msgState.historyWindow) {
              warmMsgWindow('before');
              warmMsgWindow('after');
            } else warmMsgOlderHistory();
          }
          resumeMsgHistoryEdge();
        }
      };
      const rerenderMsgRoleTags = () => {
        if (msgState.chatType !== 'group' || !msgState.historyData || $('page-messages')?.hidden) return;
        const body = $('msg-body');
        renderMsgMessages(
          {...msgState.historyData, messages:msgState.messages, member_profiles:msgState.profiles},
          {preservePosition:true, previousTop:body?.scrollTop || 0, previousHeight:body?.scrollHeight || 0},
        );
      };
      const loadGroupRoles = (throttled = false) => {
        const target = msgGroupSnapshotTarget();
        if (!target || !msgGroupSnapshotVisible()) return Promise.resolve(null);
        const requestChatId = target.chat_id;
        const now = Date.now();
        if (throttled && msgState.lastRolesChatId === requestChatId && msgState.lastRolesAppid === target.appid && msgState.lastRolesAt && now - msgState.lastRolesAt < msgRoleRetryMs) return Promise.resolve(null);
        msgState.lastRolesAt = now; msgState.lastRolesChatId = requestChatId; msgState.lastRolesAppid = target.appid;
        msgState.adminCheckedAt.set(requestChatId, now);
        return requestMsgGroupSnapshot('roles', target, (data) => {
          const scope = msgScopeKey('group', requestChatId, target.appid);
          const current = msgChatIndex.get(scope);
          const previousMembership = current?.membership_status;
          const membership = syncMsgGroupState(requestChatId, data, target.appid);
          if ((readMsgGroupState(data)?.membership_revision || 0) < membership.membership_revision) return;
          const isAdmin = syncMsgGroupRole(requestChatId, target.appid, membership, current);
          updateMsgHead({chat_name:current?.nickname || requestChatId, group_info:membership});
          renderGroupSettingsProfile(groupSettingsState.session, data, true);
          if (previousMembership !== membership.membership_status) scheduleMsgChatRender(scope);
          if (isAdmin) void loadMuteStates();
        });
      };
      const markLocalMessageRecalled = (messageId, {render = true} = {}) => {
        discardMsgHistoryPrefetch();
        const id = String(messageId || '').trim();
        if (!id) return;
        const scope = msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid);
        msgState.historyCache.delete(scope);
        const confirmed = msgConfirmedRecallScopes.get(scope) || new Set();
        confirmed.add(id);
        while (confirmed.size > 4096) confirmed.delete(confirmed.values().next().value);
        msgConfirmedRecallScopes.delete(scope); msgConfirmedRecallScopes.set(scope, confirmed);
        while (msgConfirmedRecallScopes.size > 16) msgConfirmedRecallScopes.delete(msgConfirmedRecallScopes.keys().next().value);
        let changed = false;
        msgState.messages = msgState.messages.map((message) => {
          if ((message?.appid && String(message.appid) !== msgState.chatAppid)
            || (message?.chat_type && message.chat_type !== msgState.chatType)
            || String(message?.chat_id || message?._session || msgState.chatId) !== msgState.chatId) return message;
          if (String(message?.message_id || '') !== id || message.recalled) return message;
          changed = true;
          return {...message, recalled:true};
        });
        if (!changed || !render || $('page-messages')?.hidden) return;
        const body = $('msg-body');
        renderMsgMessages(
          {...(msgState.historyData || {}), messages:msgState.messages},
          {recallUpdate:true, previousTop:body?.scrollTop || 0, previousHeight:body?.scrollHeight || 0},
        );
      };
      const msgRecallInFlight = new Set();
      const recallMessages = async (ids, row = null) => {
        if (!ids.length) return toast('请先选择要撤回的消息');
        const target = {chat_id:msgState.chatId, chat_type:msgState.chatType, appid:msgState.chatAppid};
        const scope = msgScopeKey(target.chat_type, target.chat_id, target.appid);
        const generation = msgMemberOperationContext();
        const current = () => msgActionTargetCurrent(target, generation);
        if (!current()) return toast('会话状态已变化，请重新选择');
        // 右键、长按和多选均直接提交，只拦截同一会话内仍在处理的同一消息。
        const keys = ids.map((id) => JSON.stringify([scope, id]));
        if (keys.some((key) => msgRecallInFlight.has(key))) return toast('正在撤回消息，请稍候');
        const valid = () => row
          ? row.isConnected && row.dataset.msgMid === ids[0] && canRecallMsgRow(row)
          : msgState.multi && ids.length === msgState.selected.size && ids.every((id) => msgState.selected.has(id));
        if (!valid()) return toast('消息已变化，请重新选择');
        keys.forEach((key) => msgRecallInFlight.add(key));
        let confirmed = 0, reason = '';
        try {
          for (const [index, id] of ids.entries()) {
            if (!current() || (!row && !valid())) return;
            if (msgConfirmedRecallScopes.get(scope)?.has(id)) { confirmed++; continue; }
            toast(row ? '正在撤回消息…' : '正在撤回 ' + (index + 1) + ' / ' + ids.length, 5000);
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), 60000);
            try {
              const result = await api('message/recall', {
                method:'POST', body:JSON.stringify({...target, message_id:id}), signal:controller.signal,
              });
              if (!current()) return;
              if (result.ok !== true) throw new Error('unconfirmed');
            } catch (error) {
              if (!current()) return;
              if (error.status === 401) return showAuthError(error);
              if (!error.status || error.status >= 500 || error.status < 400) {
                reason = '撤回结果未确认，请核对 QQ 消息，避免重复操作';
                break;
              }
              reason ||= error.data?.error || error.data?.message || '撤回失败，请刷新后重试';
              continue;
            } finally {
              clearTimeout(timer);
            }
            markLocalMessageRecalled(id);
            confirmed++;
          }
          if (row) toast(reason || '撤回成功', reason ? 5500 : 2200);
          else if (valid()) {
            exitMultiMode();
            toast('已撤回 ' + confirmed + ' / ' + ids.length + ' 条' + (reason ? '，' + reason : ''), reason ? 6000 : 2500);
          }
        } finally {
          keys.forEach((key) => msgRecallInFlight.delete(key));
        }
      };
      const refreshGroupInfo = async () => {
        if (!msgState.chatId || msgState.chatType !== 'group') return;
        const chatId = String(msgState.chatId);
        const requestType = msgState.chatType;
        try {
          const data = await api('message/group-info/refresh', {method:'POST', body:JSON.stringify({chat_id:chatId})});
          msgState.historyCache.delete(msgScopeKey('group', chatId));
          applyMsgGroupInfo({...data, chat_id:chatId});
          toast(data.group_name ? '群信息已刷新：' + data.group_name + (data.member_num ? '（成员 ' + data.member_num + ' 人）' : '') : '群信息已刷新');
          if (msgState.chatId === chatId && msgState.chatType === requestType) void loadMsgHistory();
        } catch (error) { toast(error.message); }
      };
      const msgPrivateProfileCooldown = new Map();
      const getMsgPrivateProfileTarget = (chatId, appid) => {
        const matches = (chat) => chat?.chat_type === 'user' && String(chat.chat_id || '') === chatId
          && String(chat.appid || '').trim() === appid;
        const scope = msgScopeKey('user', chatId, appid);
        const current = msgChatIndex.get(scope);
        const overlay = msgState.realtimeChats.get(scope);
        const viewing = msgMatchesCurrent('user', chatId, appid);
        const contact = matches(overlay) ? overlay : current;
        const friend = pickMsgFriendState(pickMsgFriendState(current, contact), viewing ? msgState.historyData : null);
        return {matches, scope, current, contact, friend, viewing};
      };
      const msgPrivateProfileName = (chat) => chat?.remark && chat.nickname === chat.remark
        ? {...chat, nickname:''} : chat;
      const applyMsgPrivateProfile = (data, {friendCheckedAt = null, refreshAvatar = false} = {}) => {
        const chatId = String(data?.chat_id || '').trim();
        const appid = String(data?.appid || '').trim();
        if (!chatId || !appid || appid !== msgState.selectedAppid || data.chat_type !== 'user') return null;
        const {matches, scope, current, contact, friend, viewing} = getMsgPrivateProfileTarget(chatId, appid);
        if (!contact && !viewing) return null;
        if (friendCheckedAt !== null && (friend.friend_status !== 'active'
          || friend.friend_checked_at !== Number(friendCheckedAt)
          || (data.friend_checked_at != null && Number(data.friend_checked_at) !== friend.friend_checked_at))) return null;
        const name = pickMsgNicknameState(chatId, msgPrivateProfileName(current), msgPrivateProfileName(contact),
          viewing ? msgState.profiles?.[chatId] : null, data);
        const avatar = typeof data.avatar === 'string' ? data.avatar.trim() : '';
        const profile = {...(name || {}), appid, chat_type:'user', avatar};
        if (!name && !avatar) return profile;
        const applyProfile = (chat) => ({...chat, ...(name || {}),
          ...(name ? {nickname:chat.remark || (name.nickname_blank ? '\u00a0' : name.nickname)} : {}),
          ...(avatar ? {avatar} : {})});
        if (current && matches(current)) Object.assign(current, applyProfile(current));
        if (contact) msgState.realtimeChats.set(scope, {...applyProfile(contact),
          ...(name ? {_private_nickname:name.nickname, _private_nickname_blank:name.nickname_blank,
            _private_nickname_ts:name.nickname_ts, _private_nickname_source:name.nickname_source} : {})});
        if (refreshAvatar) {
          msgState.avatarRefresh = msgState.avatarRefresh || new Map();
          if (msgState.avatarRefresh.size >= 256) msgState.avatarRefresh.clear();
          const nonce = Date.now();
          [avatar, current?.avatar, userAvatarUrl(chatId, appid)].filter(Boolean)
            .forEach((url) => msgState.avatarRefresh.set(String(url), nonce));
        }
        msgState.historyCache.delete(scope);
        if (viewing && !$('page-messages')?.hidden) {
          msgState.profiles = mergeMsgProfileMaps(msgState.profiles, {[chatId]:profile});
          updateMsgHead({});
        }
        scheduleMsgChatRender(scope);
        return profile;
      };
      const maybeRefreshMsgPrivateProfile = (chat) => {
        const chatId = String(chat?.chat_id || '').trim();
        const appid = String(chat?.appid || '').trim();
        if (!msgMatchesCurrent('user', chatId, appid) || !/^[A-Za-z0-9_-]{1,128}$/.test(chatId)
          || !/^\d{4,32}$/.test(appid)) return;
        const {scope, current, contact, friend} = getMsgPrivateProfileTarget(chatId, appid);
        if (friend.friend_status !== 'active' || !friend.friend_checked_at
          || pickMsgNicknameState(chatId, msgPrivateProfileName(chat), msgPrivateProfileName(current),
            msgPrivateProfileName(contact), msgState.profiles?.[chatId])) return;
        const now = Date.now();
        if ((msgPrivateProfileCooldown.get(scope) || 0) > now) return;
        if (msgPrivateProfileCooldown.size >= 128) msgPrivateProfileCooldown.delete(msgPrivateProfileCooldown.keys().next().value);
        msgPrivateProfileCooldown.set(scope, now + 60000);
        const generation = msgState.scopeGeneration;
        const friendCheckedAt = friend.friend_checked_at;
        void api('message/user-profile/refresh', {method:'POST',
          body:JSON.stringify({chat_id:chatId, chat_type:'user', appid, only_missing:true})}).then((data) => {
          if (generation !== msgState.scopeGeneration || !msgMatchesCurrent('user', chatId, appid)
            || $('page-messages')?.hidden || document.visibilityState === 'hidden'
            || data?.chat_id !== chatId || String(data?.appid || '') !== appid) return;
          applyMsgPrivateProfile(data, {friendCheckedAt});
        }).catch(() => {});
      };
      const refreshMsgConversation = async () => {
        const button = $('msg-reload');
        if (button.disabled) return;
        const chatId = String(msgState.chatId || '');
        const chatType = msgState.chatType;
        const appid = String(msgState.chatAppid || msgState.selectedAppid || '');
        const isCurrent = () => msgMatchesCurrent(chatType, chatId, appid);
        button.disabled = true;
        try {
          if (chatId && chatType === 'user') {
            const data = await api('message/user-profile/refresh', {method:'POST', body:JSON.stringify({chat_id:chatId, chat_type:'user', appid})});
            if (!isCurrent() || (data.appid && String(data.appid) !== appid)
              || (data.chat_id && String(data.chat_id) !== chatId) || (data.chat_type && data.chat_type !== 'user')) return;
            const profile = applyMsgPrivateProfile(data, {refreshAvatar:true});
            msgState.messageRenderSignature = null;
            toast(profile?.nickname || profile?.nickname_blank ? '私聊资料已刷新' : '已重新查询；当前记录未提供有效昵称');
          }
          await Promise.all([
            chatId && isCurrent() ? loadMsgHistory(false, false, true) : undefined,
            loadMsgChats(true),
          ]);
        } catch (error) { toast(error.message || '刷新失败'); }
        finally { button.disabled = false; }
      };

      // 群设置只使用打开时捕获的目标；切群、翻页和迟到响应不能改变写入目标。
      const groupSettingsState = {session:null, generation:0, mutating:false, announcementSession:null};
      const groupSwitches = {ad:'广告拦截', welcome:'进群欢迎'};
      const groupSettingsPage = () => ({rows:[], nextCursor:'', selected:new Set(), loading:false, loaded:false, available:true});
      const captureGroupTarget = () => {
        const chatId = String(msgState.chatId || '').trim();
        if (!chatId || msgState.chatType !== 'group') return null;
        const appid = String(msgState.chatAppid || '').trim();
        if (!appid || appid !== msgState.selectedAppid) return null;
        return Object.freeze({chat_id:chatId, chat_type:'group', appid});
      };
      const groupSettingsCurrent = (session) => Boolean(session && groupSettingsState.session === session && session.generation === groupSettingsState.generation && msgState.chatType === 'group' && msgState.chatId === session.target.chat_id && (!session.target.appid || captureGroupTarget()?.appid === session.target.appid) && !$('msg-group-settings').hidden);
      const groupProfileFields = ['group_finger_memo','group_class_text','group_tags','owner_openid','owner_union_openid'];
      const renderGroupBotStatus = (state) => {
        $('msg-group-bot-role').textContent = {owner:'群主',admin:'管理员',member:'普通成员'}[state.bot_role] || '未知';
        $('msg-group-bot-proactive').textContent = state.allow_proactive_msg === true ? '允许' : state.allow_proactive_msg === false ? '不允许' : '未知';
        const receive = {all:'全部消息',only_mention:'仅 @机器人',mention_and_context:'@机器人及上下文'};
        $('msg-group-bot-recv').textContent = Object.hasOwn(receive, state.recv_msg_setting) ? receive[state.recv_msg_setting] : '未知';
        groupBotPermissions.forEach((permission) => {
          const authorized = state.admin_permissions?.find((item) => item.permission === permission)?.group_authorized;
          $(`msg-group-bot-${permission}`).textContent = authorized === true ? '已授权' : authorized === false ? '未授权' : '未知';
        });
      };
      const decodeGroupProfileText = (value) => {
        const text = String(value || '');
        if (!text.includes('&')) return text;
        const decoder = document.createElement('textarea');
        return text.replace(/&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});/g, (entity) => {
          decoder.innerHTML = entity;
          return decoder.value;
        });
      };
      const clearGroupSettingsProfile = () => {
        $('msg-group-profile-memo').textContent = '未设置';
        $('msg-group-profile-class').textContent = '未设置';
        $('msg-group-profile-owner').textContent = '未知';
        $('msg-group-profile-owner-union').textContent = '未知';
        renderGroupBotStatus({});
        const placeholder = document.createElement('span');
        placeholder.className = 'msg-group-profile-empty'; placeholder.textContent = '暂无标签';
        $('msg-group-profile-tags').replaceChildren(placeholder);
      };
      const renderGroupSettingsProfile = (session, info = {}, onlyMissing = false) => {
        if (!groupSettingsCurrent(session) || !info || typeof info !== 'object') return;
        const chatId = String(info.chat_id || info.group_openid || '');
        if ((chatId && chatId !== session.target.chat_id) || (session.target.appid && info.appid && String(info.appid) !== session.target.appid)) return;
        const membership = readMsgGroupState(info);
        const revision = membership?.membership_revision || Number(info.membership_revision || 0);
        const previous = session.botRevision || 0;
        if (membership?.membership_status === 'removed' && revision >= previous) {
          session.botState = {};
          session.botRevision = revision;
          session.botRemoved = true;
          renderGroupBotStatus(session.botState);
        } else if (revision >= previous && (!session.botRemoved || (revision > previous && membership?.membership_status === 'active'))) {
          const fields = groupBotDisplay(info);
          if (Object.keys(fields).length) {
            session.botState = revision > previous ? fields : {...session.botState, ...fields};
            session.botRevision = revision;
            session.botRemoved = false;
            renderGroupBotStatus(session.botState);
          }
        }
        const updatedAt = Number(info.updated_at || info.group_info_updated_at || 0);
        if (updatedAt && session.profileUpdatedAt > updatedAt) return;
        const profile = session.profile || (session.profile = {});
        let changed = false;
        groupProfileFields.forEach((field) => {
          if (onlyMissing && Object.prototype.hasOwnProperty.call(profile, field)) return;
          const value = info[field];
          if (field === 'group_tags' ? !Array.isArray(value) : typeof value !== 'string') return;
          const next = field === 'group_tags' ? value.filter((tag) => typeof tag === 'string' && tag.trim()) : value;
          if (!Object.prototype.hasOwnProperty.call(profile, field) || JSON.stringify(profile[field]) !== JSON.stringify(next)) changed = true;
          profile[field] = next;
        });
        if (changed) session.profileRevision = Number(session.profileRevision || 0) + 1;
        if (updatedAt) session.profileUpdatedAt = Math.max(session.profileUpdatedAt || 0, updatedAt);
        const memo = decodeGroupProfileText(profile.group_finger_memo);
        const category = decodeGroupProfileText(profile.group_class_text);
        $('msg-group-profile-memo').textContent = memo.trim() ? memo : '未设置';
        $('msg-group-profile-class').textContent = category.trim() ? category : '未设置';
        $('msg-group-profile-owner').textContent = profile.owner_openid?.trim() || '未知';
        $('msg-group-profile-owner-union').textContent = profile.owner_union_openid?.trim() || '未知';
        const tags = Array.isArray(profile.group_tags) ? profile.group_tags.map(decodeGroupProfileText).filter((tag) => tag.trim()) : [];
        const nodes = tags.map((tag) => {
          const node = document.createElement('span');
          node.className = 'msg-group-profile-tag'; node.textContent = tag;
          return node;
        });
        if (!nodes.length) {
          const node = document.createElement('span');
          node.className = 'msg-group-profile-empty'; node.textContent = '暂无标签'; nodes.push(node);
        }
        $('msg-group-profile-tags').replaceChildren(...nodes);
      };
      const groupMuteDate = (value) => {
        const date = new Date(value);
        return Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat('zh-CN', {timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', second:'2-digit', hour12:false}).format(date) : '时间未知';
      };
      const renderGroupMuteStates = (session, data = {}) => {
        if (!groupSettingsCurrent(session) || !msgGroupSnapshotMatches(data, session.target)) return;
        const known = data.has_data === true;
        session.muteLoading = Boolean(data.pending || data.refreshing);
        $('msg-group-mutes-refresh').disabled = groupSettingsState.mutating || session.muteLoading;
        const status = data.refreshing || data.pending ? (known ? '正在后台刷新，先显示上次成功取得的状态。' : '正在后台查询禁言状态…') : data.stale ? '刷新未完成，保留上次成功取得的状态。' : known ? '已读取当前群聊的禁言状态。' : '暂未取得禁言状态，请稍后刷新；机器人需拥有本群管理员身份。';
        groupSettingsMessage('mutes', status, !known && !session.muteLoading);
        if (!known) return;
        const rule = data.global_rule && typeof data.global_rule === 'object' ? data.global_rule : {};
        $('msg-group-mutes-mode').textContent = {none:'未开启全员禁言', always:'始终全员禁言', schedule:'按定时或周期规则禁言'}[String(rule.mode || '')] || '未知状态';
        const checked = Number(data.last_success_at || data.checked_at || 0);
        $('msg-group-mutes-checked').textContent = checked > 0 ? `上次成功更新：${groupMuteDate(checked * 1000)}（北京时间）` : '';
        const schedules = Array.isArray(rule.schedule_rules) ? rule.schedule_rules : [];
        $('msg-group-mutes-schedules').innerHTML = schedules.length ? schedules.map((item) => `<div class="msg-group-mute-rule${item.enabled === true ? '' : ' is-disabled'}"><span>${esc(groupMuteDate(item.start_at))} — ${esc(groupMuteDate(item.end_at))}</span><small>${item.enabled === true ? '已启用' : '未启用'} · 北京时间</small></div>`).join('') : '<span class="msg-group-profile-empty">暂无定时禁言</span>';
        const recurring = Array.isArray(rule.recurring_rules) ? rule.recurring_rules : [];
        const weekdays = ['','周一','周二','周三','周四','周五','周六','周日'];
        $('msg-group-mutes-recurring').innerHTML = recurring.length ? recurring.map((item) => {
          const days = [...new Set((Array.isArray(item.weekdays) ? item.weekdays : []).filter((day) => Number.isInteger(day) && day >= 1 && day <= 7))].sort((a,b) => a-b).map((day) => weekdays[day]).join('、');
          const start = String(item.start_time || ''), end = String(item.end_time || '');
          const crossDay = /^\d{2}:\d{2}$/.test(start) && /^\d{2}:\d{2}$/.test(end) && end < start;
          return `<div class="msg-group-mute-rule${item.enabled === true ? '' : ' is-disabled'}"><span>${esc(days || '未指定日期')} · ${esc(start)} — ${crossDay ? '次日 ' : ''}${esc(end)}</span><small>${item.enabled === true ? '已启用' : '未启用'}</small></div>`;
        }).join('') : '<span class="msg-group-profile-empty">暂无周期禁言</span>';
        const members = (Array.isArray(data.members) ? data.members : []).filter((member) => Number(member?.mute_expire_ts) > Date.now() / 1000 && String(member?.member_openid || '').trim());
        $('msg-group-mutes-count').textContent = `${members.length} 人`;
        $('msg-group-mutes-members').innerHTML = members.length ? members.map((member) => `<div class="msg-group-muted-member" data-group-mute-expire="${esc(Number(member.mute_expire_ts))}"><strong>${esc(groupMemberName(member))}</strong><small>到期：${esc(groupMuteDate(Number(member.mute_expire_ts) * 1000))}（北京时间）</small></div>`).join('') : '<span class="msg-group-profile-empty">当前没有被禁言的成员</span>';
      };
      const updateGroupMuteExpiry = () => {
        if (!groupSettingsCurrent(groupSettingsState.session)) return;
        const list = $('msg-group-mutes-members');
        let changed = false;
        list.querySelectorAll('[data-group-mute-expire]').forEach((node) => {
          if (!(Number(node.dataset.groupMuteExpire) > Date.now() / 1000)) { node.remove(); changed = true; }
        });
        if (!changed) return;
        const count = list.querySelectorAll('[data-group-mute-expire]').length;
        $('msg-group-mutes-count').textContent = `${count} 人`;
        if (!count) list.innerHTML = '<span class="msg-group-profile-empty">当前没有被禁言的成员</span>';
      };
      const clearGroupMuteStates = () => {
        $('msg-group-mutes-mode').textContent = '未知状态';
        $('msg-group-mutes-checked').textContent = '';
        $('msg-group-mutes-count').textContent = '';
        ['schedules','recurring','members'].forEach((kind) => { $(`msg-group-mutes-${kind}`).innerHTML = '<span class="msg-group-profile-empty">尚未查询</span>'; });
        groupSettingsMessage('mutes', '尚未查询');
        $('msg-group-mutes-refresh').disabled = false;
      };
      const groupSettingsMessage = (kind, message = '', error = false) => {
        const node = $(`msg-group-${kind}-status`);
        node.textContent = String(message || ''); node.classList.toggle('error', Boolean(error));
      };
      const groupSettingsRequest = async (session, path, payload = {}) => {
        const data = await api(path, {method:'POST', body:JSON.stringify({...payload, ...session.target})});
        if ((data.chat_id && String(data.chat_id) !== session.target.chat_id) || (data.chat_type && data.chat_type !== 'group') || (session.target.appid && data.appid && String(data.appid) !== session.target.appid)) throw new Error('群聊资料与当前目标不一致，请重新打开设置');
        return data;
      };
      const groupMemberName = (member) => displayMsgNickname({user_id:member.member_openid, nickname:member.username, nickname_blank:member.nickname_blank}, member, '未提供昵称');
      const groupMemberAvatar = (member, session) => avatarHtml(safeMediaUrl(String(member.avatar || '')) || userAvatarUrl(member.member_openid, session.target.appid), groupMemberName(member), session.target.appid);
      const groupSettingsControls = () => {
        const session = groupSettingsState.session;
        if (!session) return;
        const busy = groupSettingsState.mutating;
        const settings = session.settings || {};
        const loaded = Boolean(session.settings);
        const manageable = loaded && settings.can_manage !== false && settings.available !== false;
        $('msg-group-settings-close').disabled = busy;
        $('msg-group-settings-mask').disabled = busy;
        $('msg-group-back').disabled = busy;
        $('msg-group-home').querySelectorAll('button').forEach((node) => { node.disabled = busy; });
        const pick = $('msg-group-grid').querySelector('[data-group-pick]');
        if (pick) pick.disabled = busy || !manageable || !session.members.available || session.members.loading;
        syncGroupMemberControls(session, manageable, busy);
        syncGroupApprovalControls(session, manageable, busy);
        $('msg-remark').disabled = busy;
        for (const key of Object.keys(groupSwitches)) {
          $('msg-group-' + key + '-enabled').disabled = busy || session.switches[key]?.editable !== true;
        }
        $('msg-remark-modal').querySelectorAll('input,button').forEach((node) => { node.disabled = busy; });
        {
          const kind = 'blacklist', page = session.blacklist;
          const canSelect = manageable && page.available && !page.loading && !busy;
          const boxes = $(`msg-group-${kind}-list`).querySelectorAll('input[data-group-select]');
          boxes.forEach((node) => { node.disabled = !canSelect; node.checked = page.selected.has(node.dataset.groupSelect); });
          const all = $(`msg-group-${kind}-all`);
          all.disabled = !canSelect || !page.rows.length;
          all.checked = page.selected.size > 0 && page.selected.size === Math.min(20, page.rows.length);
          all.indeterminate = page.selected.size > 0 && !all.checked;
          $(`msg-group-${kind}-count`).textContent = `已选 ${page.selected.size} / 20`;
          $(`msg-group-${kind}-prev`).disabled = busy || page.loading || page.index === 0;
          $(`msg-group-${kind}-next`).disabled = busy || page.loading || !page.nextCursor;
          $(`msg-group-${kind}-refresh`).disabled = !groupDirectoryAvailable || busy || page.loading;
          $(`msg-group-${kind}-remove`).disabled = !canSelect || page.selected.size < 1;
          $('msg-group-blacklist-page').textContent = `第 ${page.index + 1} 页 · 每页 20 人`;
        }
        $('msg-group-blacklist-openid').disabled = !groupDirectoryAvailable || !manageable || busy;
        $('msg-group-blacklist-add').disabled = !groupDirectoryAvailable || !manageable || busy;
        $('msg-group-mutes-refresh').disabled = busy || Boolean(session.muteLoading);
      };
      const closeGroupSettings = (force = false) => {
        if (groupSettingsState.mutating && !force) return;
        const panel = $('msg-group-settings');
        if (!$('msg-group-announces').hidden) {
          setMsgModal('msg-lightbox', false, false);
          setMsgModal('msg-group-announces', false, false);
        }
        if (groupSettingsState.session) setMsgModal('msg-kick-modal', false, false);
        setMsgModal('msg-remark-modal', false, false);
        const previous = groupSettingsState.session?.returnFocus;
        const restoreFocus = !force && !panel.hidden && panel.contains(document.activeElement);
        clearGroupApproval(); closeGroupMemberInfo(false);
        panel.querySelector('.msg-group-drawer').classList.remove('is-picking');
        $('msg-group-members').classList.remove('is-picking');
        $('msg-group-members-search').value = '';
        $('msg-group-members-chosen').replaceChildren(); $('msg-group-grid').replaceChildren();
        setMsgChatAvatar($('msg-group-avatar'), null);
        $('msg-group-title').textContent = $('msg-group-openid').textContent = '';
        groupSettingsState.session = null;
        groupSettingsState.generation += 1;
        $('msg-group-settings').hidden = true;
        if ($('msg-head-menu-panel').hidden) $('msg-head-menu-toggle').setAttribute('aria-expanded','false');
        $('msg-head-name').setAttribute('aria-expanded','false');
        clearGroupSettingsProfile();
        clearGroupMuteStates();
        $('msg-group-member-detail').hidden = true;
        ['members','blacklist'].forEach((kind) => { $(`msg-group-${kind}-list`).innerHTML = ''; });
        if (restoreFocus) {
          const target = msgFocusReturnTarget(previous);
          if (target?.isConnected && target.getClientRects().length) target.focus({preventScroll:true});
          else if (!$('page-messages').hidden) $('msg-head-menu-toggle')?.focus({preventScroll:true});
        }
      };
      const groupMemberRemovable = (member) => member?.bot === false && !member.member_removed
        && normalizeMsgMemberRole(member.member_role ?? member.role) === 'member';
      const groupMemberSummary = (member, session) => {
        const name = groupMemberName(member);
        const role = normalizeMsgMemberRole(member.member_role ?? member.role);
        const badge = role === 'owner' ? '群主' : role === 'admin' ? '管理员' : !role ? '身份未知' : '';
        return `<span class="msg-avatar">${groupMemberAvatar(member, session)}</span><span class="mg-person-name" title="${esc(name)}">${esc(name)}</span>`
          + (member.bot === true ? '<span class="mg-bot">BOT</span>' : '')
          + (badge ? `<span class="mg-rank ${esc(role)}">${badge}</span>` : '');
      };
      const renderGroupMembers = (session) => {
        if (!groupSettingsCurrent(session)) return;
        const page = session.members;
        const query = (page.keyword || '').trim();
        const rows = query ? page.rows.filter((member) => groupRosterMatches(member, query)) : page.rows;
        const search = $('msg-group-members-search');
        if (search.value !== (page.keyword || '')) search.value = page.keyword || '';
        $('msg-group-members-clear').hidden = !search.value;
        const empty = query ? (page.nextCursor ? '已加载的成员中没有匹配项' : '没有找到相关成员') : '暂无群成员';
        $('msg-group-members-list').innerHTML = rows.length ? rows.map((member) => {
          const id = esc(member.member_openid);
          const content = groupMemberSummary(member, session);
          if (!page.picking) return `<button type="button" class="mg-person" data-group-member-info="${id}">${content}</button>`;
          return `<label class="mg-person"><input type="checkbox" data-group-select="${id}" disabled>${content}</label>`;
        }).join('') : (page.loaded && page.available !== false && !page.loading ? `<div class="mg-no-members">${empty}</div>` : '');
        $('msg-group-members-next').textContent = query ? '加载更多并继续搜索' : '加载更多';
        groupSettingsControls();
      };
      const syncGroupMemberControls = (session, manageable, busy) => {
        const page = session.members;
        const enabled = manageable && page.available && !busy && !page.loading;
        const canPick = enabled && page.picking;
        const byId = new Map(page.rows.map((member) => [member.member_openid, member]));
        for (const id of page.selected) if (!groupMemberRemovable(byId.get(id))) page.selected.delete(id);
        const boxes = $('msg-group-members-list').querySelectorAll('[data-group-select]');
        let candidates = 0, checked = 0;
        boxes.forEach((node) => {
          const id = node.dataset.groupSelect;
          const eligible = groupMemberRemovable(byId.get(id));
          node.checked = page.selected.has(id);
          node.disabled = !canPick || !eligible;
          if (eligible) candidates++;
          if (node.checked) checked++;
        });
        const all = $('msg-group-members-all');
        all.disabled = !canPick || !candidates;
        all.checked = checked > 0 && (checked === candidates || page.selected.size >= 20);
        all.indeterminate = checked > 0 && !all.checked;
        $('msg-group-members-next').hidden = !page.nextCursor;
        $('msg-group-members-next').disabled = $('msg-group-members-refresh').disabled = !groupDirectoryAvailable || busy || page.loading;
        $('msg-group-members-pick').disabled = !enabled;
        $('msg-group-members-remove').disabled = !canPick || !page.selected.size || page.selected.size > 20;
        $('msg-group-members-cancel').disabled = busy;
        $('msg-group-remove-blacklist').disabled = !groupDirectoryAvailable || !canPick;
        $('msg-group-members-count').textContent = `已选 ${page.selected.size} / 20 人`;
        $('msg-group-members-chosen').innerHTML = Array.from(page.selected, (id) => {
          const member = byId.get(id);
          return `<div class="mg-person">${groupMemberSummary(member, session)}<button type="button" data-group-unselect="${esc(id)}" aria-label="取消选择${esc(groupMemberName(member))}"${busy ? ' disabled' : ''}>×</button></div>`;
        }).join('');
      };
      const setGroupMemberPicking = (session, picking) => {
        if (!groupSettingsCurrent(session) || groupSettingsState.mutating) return;
        const page = session.members;
        page.picking = Boolean(picking);
        page.selected.clear();
        $('msg-group-remove-blacklist').checked = false;
        $('msg-group-members').classList.toggle('is-picking', page.picking);
        $('msg-group-settings').querySelector('.msg-group-drawer').classList.toggle('is-picking', page.picking);
        renderGroupMembers(session);
        $('msg-group-members-search').focus({preventScroll:true});
      };
      const bindGroupMemberPicker = () => {
        const search = $('msg-group-members-search');
        const filter = () => {
          const session = groupSettingsState.session;
          if (!groupSettingsCurrent(session)) return;
          session.members.keyword = search.value;
          $('msg-group-members-list').parentElement.scrollTop = 0;
          renderGroupMembers(session);
        };
        search.addEventListener('input', filter);
        $('msg-group-members-clear').addEventListener('click', () => { search.value = ''; filter(); search.focus(); });
        $('msg-group-members-pick').addEventListener('click', () => setGroupMemberPicking(groupSettingsState.session, true));
        $('msg-group-members-cancel').addEventListener('click', () => setGroupMemberPicking(groupSettingsState.session, false));
        $('msg-group-members').addEventListener('change', (event) => {
          const session = groupSettingsState.session, input = event.target;
          if (!groupSettingsCurrent(session) || !session.members.picking || groupSettingsState.mutating || input.disabled) return;
          const all = input === $('msg-group-members-all');
          if (!all && !input.dataset.groupSelect) return;
          const selected = session.members.selected;
          const boxes = all ? $('msg-group-members-list').querySelectorAll('[data-group-select]:enabled') : [input];
          for (const box of boxes) {
            const id = box.dataset.groupSelect;
            if (!input.checked) selected.delete(id);
            else if (!selected.has(id)) {
              if (selected.size >= 20) { toast('每次最多选择 20 人'); break; }
              selected.add(id);
            }
          }
          groupSettingsControls();
        });
        $('msg-group-members-chosen').addEventListener('click', (event) => {
          const session = groupSettingsState.session, button = event.target.closest('[data-group-unselect]');
          if (!button || !groupSettingsCurrent(session) || !session.members.picking || groupSettingsState.mutating) return;
          session.members.selected.delete(button.dataset.groupUnselect);
          groupSettingsControls();
        });
      };
      let groupRail = null;
      const groupRailCurrent = (rail) => Boolean(rail && rail === groupRail && rail.generation === consoleGeneration
        && activeView === 'messages' && !$('page-messages').hidden && !msgState.chatRemoved
        && rail.target.appid === consoleAppid && msgGroupSnapshotMatches(captureGroupTarget(), rail.target));
      const groupRailFor = (target) => groupRailCurrent(groupRail) && msgGroupSnapshotMatches(target, groupRail.target) ? groupRail : null;
      const getGroupRailPage = (target, kind) => {
        const page = groupRailFor(target)?.[kind];
        if (!page?.loaded) return null;
        return {rows:page.rows.slice(), cursors:new Set(page.cursors), nextCursor:page.nextCursor, loaded:true, available:page.available};
      };
      const waitForGroupRailPage = async (target, kind) => {
        const rail = groupRailFor(target);
        if (!rail) return null;
        await rail[kind]?.pending;
        return groupRailCurrent(rail) ? getGroupRailPage(target, kind) : null;
      };
      // 只补当前群最新一条机器人回复开头的提及。优先等已发起的侧栏请求，不让历史页触发批量查询。
      // 保留成员和黑名单页面，暂不向宿主发送未开放的接口请求。
      const groupDirectoryAvailable = false;
      if (!groupDirectoryAvailable) {
        $('msg-rail-find').disabled = true;
        $('msg-group-members-search').disabled = true;
      }
      const renderGroupRail = (rail, kind) => {
        if (!groupRailCurrent(rail)) return;
        const page = rail[kind];
        if (kind === 'announces') {
          const item = page.rows.find((entry) => entry.pinned === true) || page.rows.find((entry) => entry.type === 'announcement') || page.rows[0];
          $('msg-rail-preview').textContent = item ? ((item.images?.length ? '【图片】' : '') + String(item.content || '').replace(/\s+/g, ' ').trim() || '查看详情')
            : (page.error || (page.loaded ? (page.nextCursor ? '查看群公告' : '暂无群公告') : '正在加载…'));
          return;
        }
        const keyword = $('msg-rail-keyword').value.trim();
        const rows = keyword ? page.rows.filter((member) => groupRosterMatches(member, keyword)) : page.rows;
        $('msg-rail-list').innerHTML = rows.map((member) => `<button type="button" class="mg-person" data-rail-member="${esc(member.member_openid)}">${groupMemberSummary(member, rail)}</button>`).join('');
        $('msg-rail-status').textContent = page.error || (page.pending ? '正在加载…' : rows.length ? ''
          : keyword ? (page.nextCursor ? '已加载的成员中没有匹配项' : '没有找到相关成员') : '暂无群成员');
        const more = $('msg-rail-more');
        more.hidden = Boolean(page.pending || (!page.nextCursor && !page.error));
        more.textContent = page.error ? '重试' : keyword ? '加载更多并继续搜索' : '加载更多';
      };
      const updateGroupRailPage = (target, kind, rows, nextCursor, cursors = new Set(['']), available = true) => {
        const rail = groupRailFor(target);
        if (!rail || !Array.isArray(rows) || !['members','announces'].includes(kind)) return;
        rail[kind]?.controller?.abort();
        rail[kind] = {rows:rows.slice(), nextCursor:nextCursor || '', cursors:new Set(cursors), loaded:true, available};
        renderGroupRail(rail, kind);
      };
      const loadGroupRail = (rail, kind, force = false) => {
        if (!groupRailCurrent(rail) || rail[kind]?.pending) return;
        if (!groupDirectoryAvailable && kind === 'members') {
          $('msg-rail-status').textContent = 'QQ 暂未开放群成员列表';
          $('msg-rail-more').hidden = true;
          return;
        }
        const page = rail[kind] ||= {rows:[], cursors:new Set(), nextCursor:'', loaded:false};
        const cursor = force ? '' : page.nextCursor;
        const controller = page.controller = new AbortController();
        const isCurrent = () => groupRailCurrent(rail) && rail[kind] === page && !controller.signal.aborted;
        const retry = Boolean(page.error);
        page.error = '';
        // 让首屏历史先占用 Bridge，快速切群时只为停留的群启动侧栏请求。
        const ready = !force && !retry && !page.loaded
          ? new Promise((resolve) => setTimeout(resolve, 120)).then(() => {
            if (isCurrent() && msgOpeningRead) return msgOpeningRead.catch(() => {});
          }) : Promise.resolve();
        page.pending = ready.then(() => {
          if (!isCurrent()) return;
          return api(`message/group-${kind}`, {method:'POST', signal:controller.signal, body:JSON.stringify({
            ...rail.target, cursor, force:force || retry, ...(kind === 'announces' ? {limit:10} : {}),
          })});
        }).then((data) => {
          if (!isCurrent()) return;
          if (!msgGroupSnapshotMatches(data, rail.target) || data.available === false || !Array.isArray(data[kind]) || typeof data.next_cursor !== 'string') throw new Error('群资料暂不可用');
          const cursors = new Set(cursor ? page.cursors : []);
          cursors.add(cursor);
          if (data.next_cursor && cursors.has(data.next_cursor)) throw new Error('分页游标重复');
          let rows = cursor ? page.rows.concat(data[kind]) : data[kind];
          if (kind === 'members') rows = [...new Map(rows.filter((m) => typeof m?.member_openid === 'string' && m.member_openid.trim()).map((m) => [m.member_openid, m])).values()];
          Object.assign(page, {rows, cursors, nextCursor:data.next_cursor, loaded:true, available:data.editable !== false});
          if (kind === 'members') applyMsgRosterMentions(rail.target, data.members);
        }).catch((error) => {
          if (!isCurrent()) return;
          if (error.status === 401) showAuthError(error);
          const reason = error.data?.reason;
          const hint = reason === 'api_permission' ? '暂未开通接口权限'
            : reason === 'group_permission' ? '该群未授予机器人所需权限'
            : reason === 'rate_limited' || error.status === 429 ? '请求频繁，请稍后重试'
            : reason === 'auth_expired' ? '机器人登录状态已失效'
            : reason === 'invalid_response' ? '群资料返回不完整，请重试' : '';
          page.error = hint || (kind === 'members' ? '群成员加载失败' : '群公告加载失败，点击查看');
        }).finally(() => {
          if (!isCurrent()) return;
          page.pending = page.controller = null;
          renderGroupRail(rail, kind);
        });
        renderGroupRail(rail, kind);
      };
      const closeGroupRail = () => {
        if (!groupRail) return;
        const previous = groupRail;
        groupRail = null;
        previous.members?.controller?.abort(); previous.announces?.controller?.abort();
        $('msg-group-rail').hidden = true;
        $('msg-rail-search').hidden = true; $('msg-rail-tools').hidden = false;
        $('msg-rail-find').setAttribute('aria-expanded','false');
        $('msg-rail-keyword').value = '';
        $('msg-rail-scroll').scrollTop = 0;
        for (const id of ['msg-rail-list','msg-rail-preview','msg-rail-status','msg-rail-count']) $(id).replaceChildren();
      };
      const syncGroupRail = (force = false, count = null, headUpdate = false) => {
        const panel = $('msg-group-rail');
        const target = captureGroupTarget();
        if (!target || target.appid !== consoleAppid || activeView !== 'messages' || $('page-messages').hidden
            || msgState.chatRemoved || compactMessageViewport.matches) return closeGroupRail();
        const fresh = !groupRailFor(target);
        // 展开后由 ResizeObserver 监听宽度变化，消息到达时只同步人数，避免强制整页布局。
        if ((!headUpdate || fresh) && panel.parentElement.clientWidth < 680) return closeGroupRail();
        if (fresh) {
          closeGroupRail();
          if (document.hidden) return;
          groupRail = {target, generation:consoleGeneration};
          panel.hidden = false;
        }
        if (fresh || count !== null) {
          const chat = msgChatIndex.get(msgScopeKey('group', target.chat_id, target.appid));
          const text = String(msgKnownGroupMemberCount(count,chat?.member_num,chat?.group_member_num) ?? '');
          if ($('msg-rail-count').textContent !== text) $('msg-rail-count').textContent = text;
        }
        if (fresh || force) for (const kind of ['members','announces']) loadGroupRail(groupRail, kind, force);
      };
      const bindGroupRail = () => {
        const input = $('msg-rail-keyword');
        const filter = () => { $('msg-rail-scroll').scrollTop = 0; renderGroupRail(groupRail,'members'); };
        const search = (open) => {
          $('msg-rail-tools').hidden = open; $('msg-rail-search').hidden = !open;
          $('msg-rail-find').setAttribute('aria-expanded',String(open));
          if (open) input.focus();
          else { input.value = ''; filter(); $('msg-rail-find').focus(); }
        };
        $('msg-rail-find').addEventListener('click', () => search(true));
        input.addEventListener('input', filter);
        input.addEventListener('keydown', (event) => { if (event.key === 'Escape') { event.preventDefault(); search(false); } });
        $('msg-rail-reset').addEventListener('click', () => { if (!input.value) return search(false); input.value = ''; filter(); input.focus(); });
        $('msg-rail-more').addEventListener('click', () => loadGroupRail(groupRail, 'members'));
        $('msg-rail-announces').addEventListener('click', () => { if (groupRailCurrent(groupRail)) openGroupAnnouncements(); });
        $('msg-rail-members').addEventListener('click', () => { if (groupRailCurrent(groupRail)) void openGroupSettings('members'); });
        $('msg-rail-list').addEventListener('click', (event) => {
          const id = event.target.closest('[data-rail-member]')?.dataset.railMember;
          if (!id || !groupRailCurrent(groupRail)) return;
          const member = groupRail.members.rows.find((item) => item.member_openid === id);
          if (member) void openGroupSettings('members', member);
        });
        const sync = () => syncGroupRail();
        if (typeof ResizeObserver === 'function') new ResizeObserver(sync).observe($('msg-group-rail').parentElement);
        else window.addEventListener('resize', sync);
        document.addEventListener('visibilitychange', () => { if (!document.hidden) sync(); });
      };
      const groupRosterMatches = (member, keyword) => {
        const term = keyword.trim().toLowerCase();
        return [member.member_openid, groupMemberName(member)].some((text) => String(text || '').toLowerCase().includes(term));
      };
      const renderGroupHome = (session) => {
        if (!groupSettingsCurrent(session)) return;
        const {target, settings, members, announces} = session;
        const title = settings?.group_name || session.groupName || session.name;
        const count = msgKnownGroupMemberCount(settings?.member_num, session.memberCount);
        $('msg-group-settings-name').textContent = session.name;
        syncMsgChatAvatar(msgScopeKey('group', target.chat_id, target.appid), title,
          currentMsgGroupInfo(settings?.group_info || settings));
        $('msg-group-title').textContent = title;
        $('msg-group-openid').textContent = target.chat_id;
        $('msg-group-remark-preview').textContent = (session.localRemark ?? settings?.remark ?? session.initialRemark) || '填写备注';
        $('msg-group-total').textContent = !groupDirectoryAvailable ? '暂未开放' : count !== null ? `查看${count}名群成员` : '查看全部成员';
        const preview = members.rows.slice(0, 14).map((member) => {
          const name = esc(groupMemberName(member));
          return `<button type="button" data-group-member-info="${esc(member.member_openid)}" title="${name}"><span class="msg-avatar">${groupMemberAvatar(member,session)}</span><small>${name}</small></button>`;
        });
        if (members.loaded && members.available && settings?.can_manage && settings.available !== false && members.rows.length)
          preview.push('<button type="button" data-group-pick><span class="msg-avatar" aria-hidden="true">−</span><small>移出</small></button>');
        $('msg-group-grid').innerHTML = preview.join('');
        $('msg-group-grid-status').textContent = members.loaded ? (members.rows.length ? '' : '暂无群成员') : members.loading ? '正在读取群成员…' : members.error || '';
        renderGroupAnnouncementPreview(announces);
      };
      const renderGroupAnnouncementPreview = (announces) => {
        const item = announces.rows.find((row) => row.pinned === true) || announces.rows.find((row) => row.type !== 'instruction') || announces.rows[0];
        $('msg-group-announcement-preview').textContent = item ? ((item.images?.length ? '【图片】' : '') + (item.content || '').replace(/\s+/g, ' ').trim() || '查看详情') : announces.error ? '公告读取失败，点击查看' : announces.loaded && !announces.nextCursor ? '暂无群公告' : '查看群公告';
      };
      const renderGroupBlacklist = (session) => {
        if (!groupSettingsCurrent(session)) return;
        const page = session.blacklist;
        $('msg-group-blacklist-list').innerHTML = page.rows.length ? page.rows.map((member) => {
          const id = esc(member.member_openid), name = esc(groupMemberName(member));
          return `<label class="msg-group-member"><input type="checkbox" data-group-select="${id}" aria-label="选择成员 ${name}"><span class="msg-group-member-open"><span class="msg-avatar">${groupMemberAvatar(member, session)}</span><span><strong>${name}</strong><small>${id}</small></span></span></label>`;
        }).join('') : (page.loaded ? '<div class="msg-empty">本群黑名单为空</div>' : '');
        groupSettingsControls();
      };
      const loadGroupSettingsPage = async (session, kind, force = false, more = false) => {
        if (!groupSettingsCurrent(session) || groupSettingsState.mutating || session[kind].loading) return;
        const page = session[kind], members = kind === 'members';
        if (!groupDirectoryAvailable) {
          page.available = false;
          page.error = 'QQ 暂未开放' + (members ? '群成员列表和资料查询' : '群黑名单查询和操作');
          groupSettingsMessage(kind, page.error);
          if (members) $('msg-group-grid-status').textContent = page.error;
          groupSettingsControls();
          return;
        }
        const cursor = members ? (more ? page.nextCursor : '') : page.cursors[page.index] || '';
        if (more && !cursor) return;
        page.loading = true; page.error = '';
        groupSettingsMessage(kind, '正在读取当前群资料…');
        if (members && !page.loaded) renderGroupHome(session);
        groupSettingsControls();
        try {
          const shared = members && !force && !more ? await waitForGroupRailPage(session.target, kind) : null;
          if (!groupSettingsCurrent(session)) return;
          if (shared) Object.assign(page, shared);
          else {
            const data = await groupSettingsRequest(session, members ? 'message/group-members' : 'message/group-blacklist', {cursor, ...(!members ? {limit:20} : {}), force});
            if (!groupSettingsCurrent(session)) return;
            if (data.available === false) { page.available = false; throw new Error(data.message || '当前群暂不支持读取此项资料'); }
            const rows = members ? data.members : data.users;
            if (!msgGroupSnapshotMatches(data, session.target) || !Array.isArray(rows) || typeof data.next_cursor !== 'string') throw new Error('群聊资料返回不完整，请重试');
            const seen = new Set(members ? (more ? page.cursors : []) : page.cursors.slice(0, page.index));
            seen.add(cursor);
            if (data.next_cursor && seen.has(data.next_cursor)) { page.nextCursor = ''; throw new Error('分页游标重复，请刷新后重试'); }
            const validRows = rows.filter((member) => typeof member?.member_openid === 'string' && member.member_openid.trim());
            page.rows = more ? page.rows.concat(validRows) : validRows;
            page.loaded = true; page.available = data.editable !== false; page.nextCursor = data.next_cursor;
            if (!more) page.selected.clear();
            if (members) {
              page.cursors = seen;
              page.rows = [...new Map(page.rows.map((member) => [member.member_openid,member])).values()];
              updateGroupRailPage(session.target, kind, page.rows, page.nextCursor, seen, page.available);
              applyMsgRosterMentions(session.target, validRows);
            }
          }
          groupSettingsMessage(kind, !page.available || session.settings?.can_manage === false ? '当前权限仅允许查看' : members ? '' : '每次最多选择 20 人，翻页会清空选择');
        } catch (error) {
          if (!groupSettingsCurrent(session)) return;
          if (error.data?.reason === 'api_permission') page.available = false;
          if (error.status === 401) showAuthError(error);
          page.error = error.message || '读取失败，请稍后重试';
          groupSettingsMessage(kind, page.error, true);
        } finally {
          if (groupSettingsCurrent(session)) {
            page.loading = false;
            if (members) { renderGroupHome(session); renderGroupMembers(session); }
            else renderGroupBlacklist(session);
          }
        }
      };
      const groupAnnouncementCard = (item) => {
        const card = document.createElement('article');
        card.className = 'msg-group-announce';
        const add = (parent, tag, cls, text = '') => {
          const node = document.createElement(tag);
          node.className = cls; node.textContent = text; parent.append(node);
          return node;
        };
        const instruction = item.type === 'instruction';
        const meta = add(card, 'div', 'msg-announce-meta');
        if (instruction) add(meta, 'strong', 'msg-announce-badge', '入群须知');
        add(meta, 'span', 'msg-announce-author', item.publisher_name || item.publisher_openid || '发布人未知');
        add(meta, 'span', 'msg-announce-time', groupMuteDate(item.publish_time));
        if (!instruction && item.pinned === true) add(meta, 'strong', 'msg-announce-badge', '置顶');
        if (!instruction && Number.isSafeInteger(item.read_count) && item.read_count >= 0) add(meta, 'span', 'msg-announce-read', `${item.read_count} 人已读`);
        const body = add(card, 'div', 'msg-announce-content');
        if (item.content) add(body, 'p', 'msg-announce-copy', item.content);
        let media;
        for (const src of Array.isArray(item.images) ? item.images : []) {
          if (typeof src !== 'string' || src.length > 4096 || !/^https:\/\/gdynamic\.qpic\.cn\/[^#\\\s\x00-\x1f\x7f]+$/i.test(src)) continue;
          media ??= add(body, 'div', 'msg-announce-images');
          const zoom = add(media, 'button', 'msg-announce-image');
          zoom.type = 'button'; zoom.setAttribute('aria-label', `查看公告图片 ${media.childElementCount}`);
          zoom.addEventListener('click', () => openMsgLightbox(src));
          const image = add(zoom, 'img', '');
          image.alt = '公告图片'; image.loading = 'lazy'; image.referrerPolicy = 'no-referrer'; image.src = src;
        }
        const toggle = add(card, 'button', 'msg-announce-toggle', '展开');
        toggle.type = 'button'; toggle.hidden = !(media?.childElementCount > 1);
        toggle.setAttribute('aria-expanded', 'false');
        toggle.addEventListener('click', () => {
          const expanded = card.classList.toggle('is-expanded');
          toggle.setAttribute('aria-expanded', String(expanded));
          toggle.textContent = expanded ? '收起' : '展开';
          if (!expanded) {
            measureGroupAnnouncement(card);
            const pane = card.closest('.msg-group-body');
            if (pane) {
              const offset = card.getBoundingClientRect().top - pane.getBoundingClientRect().top;
              if (offset < 0) pane.scrollTop += offset - 12;
            }
          }
        });
        return card;
      };
      const measureGroupAnnouncement = (card) => {
        if (!card.isConnected || card.classList.contains('is-expanded')) return;
        const copy = card.querySelector('.msg-announce-copy');
        card.querySelector('.msg-announce-toggle').hidden = !(copy && copy.scrollHeight > copy.clientHeight + 1) && !card.querySelector('.msg-announce-image + .msg-announce-image');
      };
      const groupAnnouncementObserver = typeof ResizeObserver === 'function' ? new ResizeObserver((entries) => {
        for (const entry of entries) measureGroupAnnouncement(entry.target.closest('.msg-group-announce'));
      }) : null;
      const syncGroupAnnouncementCards = (active = true) => {
        groupAnnouncementObserver?.disconnect();
        if (!active) return;
        for (const card of $('msg-group-announces-list').children) {
          const copy = card.querySelector('.msg-announce-copy');
          if (copy && groupAnnouncementObserver) groupAnnouncementObserver.observe(copy);
          else measureGroupAnnouncement(card);
        }
      };
      // 抽屉的预览与弹窗共享一份公告页。侧栏直达时只读公告，不打开抽屉或加载群设置。
      const groupAnnouncementPage = () => ({loading:false, loaded:false, rows:[], cursors:new Set(), nextCursor:'', error:''});
      const groupAnnouncementsCurrent = (session) => Boolean(session && activeView === 'messages' && !msgState.chatRemoved
        && session.target.appid === consoleAppid && msgGroupSnapshotMatches(captureGroupTarget(), session.target)
        && (groupSettingsCurrent(session) || groupSettingsState.announcementSession === session));
      const syncGroupAnnouncementStatus = (session) => {
        if (groupSettingsState.announcementSession !== session) return;
        const page = session.announces;
        const empty = page.loaded && !page.rows.length && !page.nextCursor;
        groupSettingsMessage('announces', page.loading ? '正在读取群公告…' : page.error || (empty ? '暂无群公告或入群须知' : ''), Boolean(page.error));
        $('msg-group-announces-refresh').disabled = $('msg-group-announces-more').disabled = page.loading;
        $('msg-group-announces-more').hidden = !page.nextCursor;
      };
      const renderGroupAnnouncements = (session, append = null) => {
        if (groupSettingsState.announcementSession !== session) return;
        const list = $('msg-group-announces-list');
        if (!append) {
          list.replaceChildren();
          list.closest('.msg-group-body').scrollTop = 0;
        }
        list.append(...(append || session.announces.rows).map(groupAnnouncementCard));
        syncGroupAnnouncementCards();
      };
      const openGroupAnnouncements = (session = null) => {
        const target = captureGroupTarget();
        if (!target || target.appid !== consoleAppid || msgState.chatRemoved || groupSettingsState.mutating || activeMsgModal()) return;
        if (session && !groupSettingsCurrent(session)) return;
        session ??= {target, announces:groupAnnouncementPage()};
        groupSettingsState.announcementSession = session;
        $('msg-announces-name').textContent = session.settings?.group_name || session.groupName || $('msg-head-name').textContent || target.chat_id;
        setMsgModal('msg-group-announces', true);
        renderGroupAnnouncements(session);
        syncGroupAnnouncementStatus(session);
        if (!session.announces.loaded && !session.announces.error) void loadGroupAnnouncements(session);
      };
      const loadGroupAnnouncements = async (session, more = false, force = false) => {
        if (!groupAnnouncementsCurrent(session) || session.announces.loading) return;
        const page = session.announces;
        const cursor = more ? page.nextCursor : '';
        if (more && !cursor) return;
        page.loading = true; page.error = '';
        syncGroupAnnouncementStatus(session);
        try {
          const shared = !more && !force ? await waitForGroupRailPage(session.target, 'announces') : null;
          if (!groupAnnouncementsCurrent(session)) return;
          let rows;
          if (shared) { Object.assign(page, shared); rows = page.rows; }
          else {
            const data = await groupSettingsRequest(session, 'message/group-announces', {cursor, limit:10, force});
            if (!groupAnnouncementsCurrent(session)) return;
            if (data.available === false) throw new Error(data.message || '当前机器人暂未开通群公告权限');
            if (!msgGroupSnapshotMatches(data, session.target) || !Array.isArray(data.announces) || typeof data.next_cursor !== 'string') throw new Error('群公告返回不完整，请重试');
            const seen = new Set(more ? page.cursors : []);
            seen.add(cursor);
            if (data.next_cursor && seen.has(data.next_cursor)) { page.nextCursor = ''; throw new Error('分页游标重复，请刷新群公告'); }
            rows = data.announces;
            page.cursors = seen; page.nextCursor = data.next_cursor;
            page.rows = more ? page.rows.concat(rows) : rows;
            page.loaded = true;
            updateGroupRailPage(session.target, 'announces', page.rows, page.nextCursor, seen);
          }
          renderGroupAnnouncements(session, more ? rows : null);
        } catch (error) {
          if (!groupAnnouncementsCurrent(session)) return;
          if (error.status === 401) showAuthError(error);
          page.error = error.message || '读取群公告失败，请重试';
        } finally {
          page.loading = false;
          if (groupAnnouncementsCurrent(session)) {
            if (groupSettingsCurrent(session)) renderGroupAnnouncementPreview(page);
            syncGroupAnnouncementStatus(session);
          }
        }
      };
      const closeGroupMemberInfo = (focus = true) => {
        const session = groupSettingsState.session;
        const detail = $('msg-group-member-detail');
        detail.hidden = true; detail.replaceChildren();
        if (!session) return;
        ++session.detailRequest;
        if (focus) {
          const source = session.detailFocus;
          (source?.isConnected && source.getClientRects().length ? source : $('msg-group-settings-close')).focus({preventScroll:true});
        }
        session.detailFocus = null;
      };
      const groupSettingsPages = {home:'群聊设置', profile:'群资料设置', permissions:'机器人权限', mutes:'禁言状态', members:'群聊成员', blacklist:'群黑名单', approval:'加群自动审批'};
      const showGroupSettingsTab = (kind) => {
        const session = groupSettingsState.session;
        if (!groupSettingsCurrent(session) || groupSettingsState.mutating || !Object.hasOwn(groupSettingsPages,kind)) return;
        const panel = $('msg-group-settings'), body = panel.querySelector('.msg-group-body');
        if (session.tab === 'home') session.homeScroll = body.scrollTop;
        closeGroupMemberInfo(false);
        if (session.members.picking) setGroupMemberPicking(session,false);
        session.tab = kind;
        Object.keys(groupSettingsPages).forEach((key) => { $(`msg-group-${key}`).hidden = key !== kind; });
        $('msg-group-settings-title').textContent = groupSettingsPages[kind];
        $('msg-group-back').hidden = $('msg-group-settings-name').hidden = kind === 'home';
        body.scrollTop = kind === 'home' ? session.homeScroll || 0 : 0;
        if (kind === 'mutes') void loadMuteStates(false, session);
        if (kind === 'approval') void loadGroupApproval(session);
        if (kind === 'home') {
          if (!session.announces.loaded && !session.announces.error) void loadGroupAnnouncements(session);
          for (const key of Object.keys(groupSwitches)) {
            if (!session.switches[key]) void loadGroupSwitch(session, key);
          }
          if (!msgState.panSelectionData && !msgState.panSelectionLoading && !msgState.panSelectionSaving) void loadMsgPanSelection();
          renderGroupHome(session);
        }
        if (['home','members'].includes(kind) && !session.members.loaded) void loadGroupSettingsPage(session,'members');
        if (kind === 'blacklist' && !session.blacklist.loaded) void loadGroupSettingsPage(session,kind);
        if (kind === 'members') renderGroupMembers(session);
        const back = kind === 'home' ? panel.querySelector(`[data-group-page="${session.fromHome || 'members'}"]`) : $('msg-group-back');
        back?.focus({preventScroll:true});
      };
      const openGroupSettings = async (initial = 'home', member = null) => {
        const target = captureGroupTarget();
        if (!target || target.appid !== consoleAppid || msgState.chatRemoved || groupSettingsState.mutating || activeMsgModal()) return;
        closeMsgHeadMenu(true); closeGroupSettings();
        const current = msgChatIndex.get(msgScopeKey('group', target.chat_id, target.appid));
        const session = {target, returnFocus:msgFocusReturnTarget(), generation:++groupSettingsState.generation, name:current?.remark || current?.group_name || current?.nickname || target.chat_id, settings:null, profile:{}, profileRevision:0, profileUpdatedAt:0, tab:'', detailRequest:0,
          groupName:current?.group_name, initialRemark:current?.remark, memberCount:msgKnownGroupMemberCount(current?.member_num,current?.group_member_num),
          switches:{}, announces:groupAnnouncementPage(),
          members:{...groupSettingsPage(),cursors:new Set(),picking:false,keyword:''}, blacklist:{...groupSettingsPage(),cursors:[''],index:0}};
        groupSettingsState.session = session;
        $('msg-group-settings').hidden = false;
        $('msg-head-menu-toggle').setAttribute('aria-expanded','true');
        $('msg-head-name').setAttribute('aria-expanded','true');
        $('msg-group-settings-name').textContent = session.name;
        renderGroupSettingsProfile(session, current || {});
        if (msgState.historyData?.group_info) renderGroupSettingsProfile(session, msgState.historyData.group_info);
        groupSettingsMessage('home');
        for (const key of Object.keys(groupSwitches)) {
          $('msg-group-' + key + '-enabled').checked = false;
          $('msg-group-' + key + '-hint').textContent = '';
        }
        $('msg-group-remove-blacklist').checked = false;
        $('msg-group-blacklist-openid').value = '';
        ['members','blacklist'].forEach((kind) => groupSettingsMessage(kind));
        showGroupSettingsTab(initial); groupSettingsControls();
        $('msg-group-settings').querySelector('.msg-group-drawer')?.focus({preventScroll:true});
        if (initial === 'members' && member?.member_openid) void showGroupMemberInfo(member.member_openid);
        try {
          const profileRevision = session.profileRevision;
          const data = await groupSettingsRequest(session, 'message/group-settings');
          if (!groupSettingsCurrent(session)) return;
          session.settings = data;
          renderGroupSettingsProfile(session, data.group_info || data, session.profileRevision !== profileRevision);
          session.name = (session.localRemark ?? data.remark) || data.group_name || session.name;
          renderGroupHome(session);
          if (data.message) groupSettingsMessage('home', data.message);
          groupSettingsControls();
        } catch (error) {
          if (!groupSettingsCurrent(session)) return;
          groupSettingsMessage('home', error.message || '本群设置读取失败，请重新打开设置', true);
          groupSettingsControls();
        }
      };
      const mutateGroupSettings = async (session, kind, action) => {
        if (!groupSettingsCurrent(session) || groupSettingsState.mutating) return;
        groupSettingsState.mutating = true; groupSettingsControls();
        try { await action(); }
        catch (error) {
          if (groupSettingsCurrent(session)) groupSettingsMessage(kind, error.message || '本群操作失败，请重试', true);
          if (error.status === 401) showAuthError(error);
        } finally {
          groupSettingsState.mutating = false;
          if (groupSettingsCurrent(session)) groupSettingsControls();
        }
      };
      // 同一群标识的本地设置由各机器人共用，读取失败时不能用其他群的状态填充。
      const groupSwitchRequest = async (session, key, action, enabled) => {
        const data = await groupSettingsRequest(session, 'message/group-' + key, {action, enabled});
        if (data.chat_id !== session.target.chat_id || data.chat_type !== 'group' || data.appid !== session.target.appid
          || typeof data.enabled !== 'boolean' || typeof data.editable !== 'boolean'
          || (action === 'set' && data.enabled !== enabled)) throw new Error('开关状态未确认，请重新打开群聊设置');
        return data;
      };
      const loadGroupSwitch = async (session, key) => {
        const input = $('msg-group-' + key + '-enabled');
        const hint = $('msg-group-' + key + '-hint');
        const name = groupSwitches[key];
        session.switches[key] = {loading:true};
        input.disabled = true;
        input.title = '正在读取' + name + '设置';
        hint.textContent = '读取中';
        try {
          const data = await groupSwitchRequest(session, key, 'get');
          if (!groupSettingsCurrent(session)) return;
          session.switches[key] = data;
          input.checked = data.enabled;
          hint.textContent = data.editable ? '' : '需配置数据库';
          input.title = data.editable ? '所有机器人共用本群的' + name + '设置' : '数据库未配置，无法保存' + name + '设置';
        } catch (error) {
          if (!groupSettingsCurrent(session)) return;
          delete session.switches[key];
          hint.textContent = '读取失败';
          input.title = name + '设置读取失败，请重新打开群聊设置';
          if (error.status === 401) showAuthError(error);
        } finally {
          if (groupSettingsCurrent(session)) groupSettingsControls();
        }
      };
      const saveGroupSwitch = async (key) => {
        const session = groupSettingsState.session;
        const input = $('msg-group-' + key + '-enabled');
        if (!groupSettingsCurrent(session) || input.disabled || !session.switches[key]?.editable) return;
        const enabled = input.checked;
        const previous = session.switches[key].enabled;
        await mutateGroupSettings(session, 'home', async () => {
          try {
            const data = await groupSwitchRequest(session, key, 'set', enabled);
            if (!groupSettingsCurrent(session)) return;
            session.switches[key] = data;
            groupSettingsMessage('home', '本群已' + (enabled ? '开启' : '关闭') + groupSwitches[key]);
          } catch (error) {
            if (!groupSettingsCurrent(session)) return;
            input.checked = previous;
            // 写入结果未知时只读复核，不重复提交。
            if (error.status !== 401 && error.requestStarted !== false) {
              await loadGroupSwitch(session, key);
              if (!groupSettingsCurrent(session)) return;
              if (session.switches[key]?.enabled === enabled) {
                groupSettingsMessage('home', '已核对，本群' + groupSwitches[key] + (enabled ? '已开启' : '已关闭'));
                return;
              }
            }
            throw error;
          }
        });
      };
      const showGroupMemberInfo = async (id, source = null) => {
        const session = groupSettingsState.session;
        if (!groupSettingsCurrent(session) || groupSettingsState.mutating || session.members.picking) return;
        if (!groupDirectoryAvailable) return toast('QQ 暂未开放群成员资料查询');
        const request = ++session.detailRequest;
        session.detailFocus = source;
        const detail = $('msg-group-member-detail');
        detail.hidden = false;
        detail.innerHTML = '<div class="msg-group-detail-head"><strong>成员资料</strong><button class="msg-group-close" type="button" data-group-detail-close aria-label="关闭成员资料">×</button></div><div class="msg-group-detail-content" role="status">正在读取成员资料…</div>';
        detail.querySelector('button').focus({preventScroll:true});
        const content = detail.querySelector('.msg-group-detail-content');
        try {
          const data = await groupSettingsRequest(session, 'message/group-member/info', {member_openid:id});
          if (!groupSettingsCurrent(session) || session.detailRequest !== request) return;
          const member = data.member;
          if (!msgGroupSnapshotMatches(data, session.target) || !member || member.member_openid !== id) throw new Error('成员资料返回不完整，请重试');
          applyMsgRosterMentions(session.target, [member]);
          const role = normalizeMsgMemberRole(member.member_role ?? member.role);
          const fields = [['身份', ({owner:'群主',admin:'管理员',member:'成员'}[role] || '未知') + (member.bot === true ? ' · 机器人' : '')],['OpenID', id],['加入时间', member.joined_at ? groupMuteDate(member.joined_at) : '未提供']];
          content.innerHTML = `<div class="msg-group-detail-head"><span class="msg-avatar">${groupMemberAvatar(member, session)}</span><strong>${esc(groupMemberName(member))}</strong></div>`
            + fields.map(([label, value]) => `<div class="msg-group-detail-field"><span>${label}</span><b>${esc(value)}</b></div>`).join('');
        } catch (error) {
          if (!groupSettingsCurrent(session) || session.detailRequest !== request) return;
          content.textContent = error.message || '成员资料读取失败';
          if (error.status === 401) showAuthError(error);
        }
      };
      const removeGroupSettingsMembers = async () => {
        const session = groupSettingsState.session;
        if (!groupSettingsCurrent(session) || $('msg-group-members-remove').disabled) return;
        const ids = Array.from(session.members.selected);
        const generation = msgMemberOperationContext();
        const addToBlacklist = $('msg-group-remove-blacklist').checked;
        if (ids.length < 1 || ids.length > 20) return groupSettingsMessage('members', '每次请选择 1 至 20 位成员', true);
        if (!await confirmMsgKick(`确认从「${session.name}」移出选中的 ${ids.length} 位成员吗？`, addToBlacklist)) return;
        if (!groupSettingsCurrent(session) || !msgKickTargetCurrent(session.target, generation) || session.tab !== 'members') return;
        groupSettingsControls();
        if ($('msg-group-members-remove').disabled || $('msg-group-remove-blacklist').checked !== addToBlacklist
          || session.members.selected.size !== ids.length || ids.some((id) => !session.members.selected.has(id))) {
          return groupSettingsMessage('members', '成员或移出选项已变化，请重新确认', true);
        }
        if (ids.some((id) => msgKickInFlight.has(msgKickKey(session.target, id)))) {
          return groupSettingsMessage('members', '所选成员正在移出，请稍候刷新成员列表', true);
        }
        await mutateGroupSettings(session, 'members', async () => {
          const data = await groupSettingsRequest(session, 'message/group-members/remove', {member_openids:ids, add_to_member_blacklist:addToBlacklist});
          if (!groupSettingsCurrent(session)) return;
          const removed = applyMsgRemovedMembersResult(session.target, generation, data, ids);
          const failed = data.failed_member_openids || ids.filter((id) => !removed.has(id));
          const blacklistFailed = data.blacklist_failed_member_openids || data.add_to_member_blacklist_fail_openids || [];
          session.blacklistPendingIds = blacklistFailed.filter((id) => ids.includes(id));
          session.members.rows = session.members.rows.filter((member) => !removed.has(member.member_openid));
          session.members.selected = new Set(failed.filter((id) => ids.includes(id)));
          const resultMessage = (data.message || `已移除 ${removed.size} 人${failed.length ? `，${failed.length} 人未移除，已保留选择` : ''}`) + msgRecallResultText(data);
          groupSettingsMessage('members', resultMessage + (session.blacklistPendingIds.length ? `；加入黑名单失败的 OpenID：${session.blacklistPendingIds.join('、')}` : ''), Boolean(failed.length || blacklistFailed.length || data.blacklist_unconfirmed === true));
          renderGroupHome(session); renderGroupMembers(session);
          updateGroupRailPage(session.target, 'members', session.members.rows, session.members.nextCursor, session.members.cursors, session.members.available);
          session.blacklist.loaded = false;
          session.blacklist.selected.clear();
          void loadMsgChats(true);
        });
      };
      const updateGroupSettingsBlacklist = async (op) => {
        if (!groupDirectoryAvailable) return toast('QQ 暂未开放群黑名单操作');
        const session = groupSettingsState.session;
        if (!groupSettingsCurrent(session) || groupSettingsState.mutating) return;
        const ids = op === 'add' ? [$('msg-group-blacklist-openid').value.trim()].filter(Boolean) : Array.from(session.blacklist.selected);
        if (ids.length < 1 || ids.length > 20 || ids.some((id) => !/^[A-Za-z0-9_-]{1,128}$/.test(id))) return groupSettingsMessage('blacklist', '请输入有效的成员 OpenID；每次最多操作 20 人', true);
        if (op === 'add' && $('msg-group-blacklist-add').disabled || op === 'del' && $('msg-group-blacklist-remove').disabled) return;
        if (!confirm(`确认${op === 'add' ? '将' : '解除'}「${session.name}」${ids.length} 位成员的${op === 'add' ? '入群黑名单限制' : '黑名单限制'}？`)) return;
        let reload = false;
        await mutateGroupSettings(session, 'blacklist', async () => {
          const data = await groupSettingsRequest(session, 'message/group-blacklist/update', {op, member_openids:ids});
          if (!groupSettingsCurrent(session)) return;
          const success = new Set(data.success_member_openids || data.success_openids || []);
          const failed = data.failed_member_openids || data.fail_openids || ids.filter((id) => !success.has(id));
          if (op === 'del') {
            session.blacklist.rows = session.blacklist.rows.filter((member) => !success.has(member.member_openid));
            session.blacklist.selected = new Set(failed.filter((id) => ids.includes(id)));
            renderGroupBlacklist(session);
          } else if (!failed.length) { $('msg-group-blacklist-openid').value = ''; reload = true; }
          groupSettingsMessage('blacklist', data.message || `已完成 ${success.size} 人${failed.length ? `，${failed.length} 人未完成，已保留待处理对象` : ''}`, Boolean(failed.length));
        });
        if (reload && groupSettingsCurrent(session)) await loadGroupSettingsPage(session, 'blacklist', true);
      };
      const groupApprovalCurrent = (session) => groupSettingsCurrent(session) && session.tab === 'approval';
      const clearGroupApproval = () => {
        $('msg-group-approval-list').replaceChildren();
        $('msg-group-approval-remark').value = '';
        groupSettingsMessage('approval');
      };
      const syncGroupApprovalControls = (session, manageable, busy) => {
        const page = session.approval;
        const locked = busy || !manageable || !page?.loaded || page.loading;
        $('msg-group-approval-refresh').disabled = busy || Boolean(page?.loading);
        $('msg-group-approval-create').disabled = $('msg-group-approval-remark').disabled = locked;
        $('msg-group-approval-list').querySelectorAll('button,textarea').forEach((node) => { node.disabled = locked; });
      };
      const groupApprovalCard = (row, index) => {
        const enabled = row.is_enable === 'on';
        const count = Number.isSafeInteger(row.whitelist_user_count) && row.whitelist_user_count >= 0 ? `约 ${row.whitelist_user_count} 人` : '人数未知';
        const card = document.createElement('article');
        card.className = 'msg-approval-card'; card.dataset.approvalIndex = String(index);
        card.innerHTML = `<div class="msg-approval-head"><strong>${esc(row.remark || '未命名策略')}</strong><span class="msg-approval-enabled">${enabled ? '已启用' : '已停用'}</span>
          ${row.editable === true ? `<button class="msg-btn" type="button" data-approval-action="update" disabled>${enabled ? '停用' : '启用'}</button>` : '<span>只读</span>'}</div>
          <small>策略 ID　${esc(row.strategy_id)}</small><small>白名单${count} · 到期时间 ${esc(groupMuteDate(row.expire_at || ''))}</small>
          ${row.updated_at ? `<small>最近更新 ${esc(groupMuteDate(row.updated_at))}</small>` : ''}
          ${row.editable === true ? `<textarea rows="2" aria-label="白名单 QQ 号" placeholder="输入 QQ 号，多个号码用空格、逗号或换行分隔，每次最多 10000 个" autocomplete="off" spellcheck="false" disabled></textarea>
          <div class="msg-approval-actions"><button type="button" class="msg-btn" data-approval-action="del" disabled>移出白名单</button><button type="button" class="msg-btn primary" data-approval-action="add" disabled>加入白名单</button></div>` : ''}`;
        return card;
      };
      const loadGroupApproval = async (session, force = false, notice = '') => {
        if (!groupApprovalCurrent(session) || groupSettingsState.mutating) return;
        if (!session.approval) { clearGroupApproval(); session.approval = {rows:[], loaded:false, loading:false}; }
        const page = session.approval;
        if (page.loading || (page.loaded && !force)) return;
        page.loading = true; page.loaded = false;
        groupSettingsMessage('approval', `${notice}正在读取审批策略…`); groupSettingsControls();
        try {
          const data = await groupSettingsRequest(session, 'message/group-approval');
          if (!groupApprovalCurrent(session) || page !== session.approval) return;
          if (data.available === false) throw new Error(data.message || '当前群暂不支持读取审批策略');
          if (!Array.isArray(data.strategies) || data.strategies.some((row) => !row || typeof row.strategy_id !== 'string' || !row.strategy_id || !['on','off'].includes(row.is_enable))) throw new Error('审批策略返回不完整，请刷新');
          page.rows = data.strategies;
          $('msg-group-approval-list').replaceChildren(...page.rows.map(groupApprovalCard));
          page.loaded = true;
          groupSettingsMessage('approval', notice || (page.rows.length ? '' : '本群暂无审批策略'));
        } catch (error) {
          if (!groupApprovalCurrent(session) || page !== session.approval) return;
          groupSettingsMessage('approval', notice + (error.message || '读取审批策略失败，请刷新'), true);
          if (error.status === 401) showAuthError(error);
        } finally {
          page.loading = false;
          if (groupSettingsCurrent(session)) groupSettingsControls();
        }
      };
      const bindGroupApproval = () => {
        $('msg-group-approval-refresh').addEventListener('click', () => void loadGroupApproval(groupSettingsState.session, true));
        $('msg-group-approval').addEventListener('click', async (event) => {
          const button = event.target.closest('[data-approval-action]');
          const session = groupSettingsState.session;
          if (!button || button.disabled || !groupApprovalCurrent(session) || groupSettingsState.mutating || !session.approval?.loaded) return;
          const action = button.dataset.approvalAction;
          const card = button.closest('[data-approval-index]');
          const index = card?.dataset.approvalIndex;
          const row = session.approval.rows[index];
          let endpoint, payload, prompt, message;
          if (action === 'create') {
            const remark = $('msg-group-approval-remark').value.trim();
            if (Array.from(remark).length > 255) return groupSettingsMessage('approval', '策略备注最多 255 字', true);
            endpoint = 'create'; payload = remark ? {remark} : {};
            prompt = `为「${session.name}」新建审批策略？新策略默认停用。`;
            message = '策略已创建，当前为停用状态。';
          } else {
            if (row?.editable !== true) return;
            const target = `「${session.name}」的策略「${row.remark || row.strategy_id}」`;
            if (action === 'update') {
              const enable = row.is_enable === 'off';
              endpoint = 'update'; payload = {strategy_id:row.strategy_id, is_enable:enable ? 'on' : 'off'};
              prompt = `确认${enable ? '启用' : '停用'}${target}？${enable ? '机器人须为本群管理员，策略才能生效。' : ''}`;
              message = enable ? '审批策略已启用' : '审批策略已停用';
            } else if (action === 'add' || action === 'del') {
              const users = [...new Set(card.querySelector('textarea').value.trim().split(/[\s,，、]+/).filter(Boolean))];
              if (!users.length || users.length > 10000 || users.some((id) => !/^[1-9][0-9]{0,19}$/.test(id))) return groupSettingsMessage('approval', '请输入 1 至 10000 个纯数字 QQ 号', true);
              endpoint = 'whitelist'; payload = {strategy_id:row.strategy_id, op:action, whitelist_users:users};
              prompt = `确认将 ${users.length} 个 QQ 号${action === 'add' ? '加入' : '移出'}${target}的白名单？`;
              message = '策略白名单已更新';
            } else return;
          }
          if (!confirm(prompt) || !groupApprovalCurrent(session)) return;
          let reload = false;
          await mutateGroupSettings(session, 'approval', async () => {
            groupSettingsMessage('approval', '正在提交…');
            const data = await groupSettingsRequest(session, `message/group-approval/${endpoint}`, payload);
            if (!groupApprovalCurrent(session)) return;
            if (data.available === false || typeof data.strategy_id !== 'string' || !data.strategy_id || (row && data.strategy_id !== row.strategy_id)
              || (endpoint === 'whitelist' ? !Number.isSafeInteger(data.whitelist_user_count) || data.whitelist_user_count < 0 : data.is_enable !== (payload.is_enable || 'off'))) throw new Error('操作结果未确认，请刷新策略后核对');
            if (action === 'create') {
              $('msg-group-approval-remark').value = ''; reload = true;
            } else {
              const input = card.querySelector('textarea');
              if (action === 'update') { row.is_enable = data.is_enable; row.expire_at = data.expire_at; row.updated_at = ''; }
              else { row.whitelist_user_count = data.whitelist_user_count; row.updated_at = data.updated_at; }
              const next = groupApprovalCard(row, index);
              if (action === 'update') next.querySelector('textarea').value = input.value;
              card.replaceWith(next); groupSettingsMessage('approval', message);
            }
          });
          if (reload && groupApprovalCurrent(session)) await loadGroupApproval(session, true, message);
        });
      };
      const bindGroupSettings = () => {
        bindGroupMemberPicker(); bindGroupApproval();
        $('msg-head-name').addEventListener('click', () => {
          if ($('msg-head-name').disabled) return;
          if ($('msg-group-settings').hidden) void openGroupSettings();
          else closeGroupSettings();
        });
        const panel = $('msg-group-settings');
        const back = () => {
          const session = groupSettingsState.session;
          if (!groupSettingsCurrent(session) || groupSettingsState.mutating) return;
          if (!$('msg-group-member-detail').hidden) closeGroupMemberInfo();
          else if (session.members.picking) setGroupMemberPicking(session,false);
          else if (session.tab !== 'home') showGroupSettingsTab('home');
          else closeGroupSettings();
        };
        $('msg-group-settings-close').addEventListener('click', () => closeGroupSettings());
        $('msg-group-settings-mask').addEventListener('click', () => $('msg-group-member-detail').hidden ? closeGroupSettings() : closeGroupMemberInfo());
        $('msg-group-back').addEventListener('click', back);
        panel.addEventListener('click', (event) => {
          const session = groupSettingsState.session;
          if (!groupSettingsCurrent(session) || groupSettingsState.mutating) return;
          const button = event.target.closest('button');
          if (!button || button.disabled) return;
          if (button.dataset.groupPage || button.hasAttribute('data-group-pick')) {
            session.fromHome = button.dataset.groupPage || 'members';
            showGroupSettingsTab(session.fromHome);
            if (button.hasAttribute('data-group-pick')) setGroupMemberPicking(session, true);
          } else if (button.dataset.groupMemberInfo) void showGroupMemberInfo(button.dataset.groupMemberInfo, button);
          else if (button.hasAttribute('data-group-detail-close')) closeGroupMemberInfo();
          else if (button.id === 'msg-group-clear' && session.tab === 'home' && !msgState.chatRemoved && session.target.appid === consoleAppid) openMsgClear({chatOnly:true});
        });
        $('msg-group-members-refresh').addEventListener('click', () => {
          closeGroupMemberInfo(false);
          void loadGroupSettingsPage(groupSettingsState.session, 'members', true);
        });
        $('msg-group-members-next').addEventListener('click', () => void loadGroupSettingsPage(groupSettingsState.session,'members',false,true));
        $('msg-group-announces-open').addEventListener('click', () => openGroupAnnouncements(groupSettingsState.session));
        $('msg-group-announces-close').addEventListener('click', () => setMsgModal('msg-group-announces', false));
        $('msg-group-announces').addEventListener('click', (event) => {
          if (event.target === event.currentTarget) setMsgModal('msg-group-announces', false);
        });
        $('msg-group-announces-refresh').addEventListener('click', () => void loadGroupAnnouncements(groupSettingsState.announcementSession, false, true));
        $('msg-group-announces-more').addEventListener('click', () => void loadGroupAnnouncements(groupSettingsState.announcementSession, true));
        $('msg-group-mutes-refresh').addEventListener('click', () => { const session = groupSettingsState.session; if (groupSettingsCurrent(session) && !groupSettingsState.mutating) void loadMuteStates(true, session); });
        for (const key of Object.keys(groupSwitches)) {
          $('msg-group-' + key + '-enabled').addEventListener('change', () => saveGroupSwitch(key));
        }
        $('msg-group-members-remove').addEventListener('click', removeGroupSettingsMembers);
        $('msg-group-blacklist-add').addEventListener('click', () => updateGroupSettingsBlacklist('add'));
        $('msg-group-blacklist-remove').addEventListener('click', () => updateGroupSettingsBlacklist('del'));
        {
          const kind = 'blacklist';
          $(`msg-group-${kind}-list`).addEventListener('change', (event) => {
            const session = groupSettingsState.session; const id = event.target.dataset.groupSelect;
            if (!groupSettingsCurrent(session) || groupSettingsState.mutating || !id) return;
            const selected = session[kind].selected;
            if (event.target.checked) { if (selected.size >= 20) { event.target.checked = false; return toast('每次最多选择 20 人'); } selected.add(id); } else selected.delete(id);
            groupSettingsControls();
          });
          $(`msg-group-${kind}-all`).addEventListener('change', (event) => {
            const session = groupSettingsState.session;
            if (!groupSettingsCurrent(session) || groupSettingsState.mutating) return;
            session[kind].selected = new Set(event.target.checked ? session[kind].rows.slice(0,20).map((member) => member.member_openid) : []);
            if (event.target.checked && session[kind].rows.length > 20) toast('每次最多选择 20 人，已选择本页前 20 人');
            groupSettingsControls();
          });
          $(`msg-group-${kind}-refresh`).addEventListener('click', () => { const session = groupSettingsState.session; if (session) { session[kind].selected.clear(); void loadGroupSettingsPage(session, kind, true); } });
          ['prev','next'].forEach((direction) => $(`msg-group-${kind}-${direction}`).addEventListener('click', () => {
            const session = groupSettingsState.session;
            if (!groupSettingsCurrent(session) || groupSettingsState.mutating || session[kind].loading) return;
            const page = session[kind];
            if (direction === 'next') { if (!page.nextCursor) return; page.cursors[page.index + 1] = page.nextCursor; ++page.index; } else { if (page.index < 1) return; --page.index; }
            page.selected.clear(); page.rows = []; page.loaded = false; page.nextCursor = '';
            renderGroupBlacklist(session); void loadGroupSettingsPage(session, kind);
          }));
        }
        document.addEventListener('keydown', (event) => {
          if (panel.hidden || event.defaultPrevented || activeMsgModal()) return;
          if (event.key === 'Escape') { event.preventDefault(); back(); return; }
          if (event.key !== 'Tab') return;
          const scope = $('msg-group-member-detail').hidden ? panel.querySelector('.msg-group-drawer') : $('msg-group-member-detail');
          const focusable = modalFocusable(scope);
          if (!focusable.length) return;
          const first = focusable[0], last = focusable[focusable.length - 1];
          if (event.shiftKey && (document.activeElement === first || !scope.contains(document.activeElement) || document.activeElement === scope)) { last.focus(); event.preventDefault(); }
          else if (!event.shiftKey && (document.activeElement === last || !scope.contains(document.activeElement) || document.activeElement === scope)) { first.focus(); event.preventDefault(); }
        });
      };

      const showRemarkDialog = async () => {
        const session = groupSettingsState.session;
        if (!groupSettingsCurrent(session) || session.remarkLoading || groupSettingsState.mutating) return;
        session.remarkLoading = true;
        try {
          const data = await groupSettingsRequest(session, 'message/remarks', {action:'get'});
          if (!groupSettingsCurrent(session) || session.tab !== 'home' || groupSettingsState.mutating || activeMsgModal()) return;
          session.localRemark = data.remark;
          $('msg-remark-name').value = data.remark || '';
          $('msg-remark-qq').value = data.group_qq || '';
          renderGroupHome(session);
          setMsgModal('msg-remark-modal', true);
        } catch (error) {
          if (!groupSettingsCurrent(session)) return;
          if (error.status === 401) showAuthError(error);
          else toast(error.message || '群备注读取失败');
        } finally { session.remarkLoading = false; }
      };
      const saveRemark = async (remove = false) => {
        const session = groupSettingsState.session;
        if (!groupSettingsCurrent(session) || $('msg-remark-modal').hidden || $('msg-remark').disabled) return;
        if (remove && !confirm('确定删除该群的备注和群号吗？')) return;
        const remark = remove ? '' : $('msg-remark-name').value.trim();
        const groupQQ = remove ? '' : $('msg-remark-qq').value.trim();
        if (groupQQ && !/^\d{5,12}$/.test(groupQQ)) return toast('群号需为 5 至 12 位数字，或留空');
        await mutateGroupSettings(session, 'home', async () => {
          try {
            await groupSettingsRequest(session, 'message/remarks', remove ? {action:'delete'} : {remark, group_qq:groupQQ});
          } catch (error) {
            if (!groupSettingsCurrent(session)) return;
            if (error.status === 401) showAuthError(error);
            else toast(error.message || '群备注更新失败');
            return;
          }
          if (!groupSettingsCurrent(session)) return;
          session.localRemark = remark;
          session.name = remark || session.settings?.group_name || session.groupName || session.target.chat_id;
          renderGroupHome(session);
          setMsgModal('msg-remark-modal', false, false);
          toast(remove ? '备注已删除' : '备注已保存');
          msgState.historyCache.delete(msgScopeKey('group', session.target.chat_id, session.target.appid));
          void loadMsgChats(true); void loadMsgHistory();
        });
        if (groupSettingsCurrent(session) && $('msg-remark-modal').hidden) $('msg-remark').focus({preventScroll:true});
      };
      const sendMessage = () => {
        if (!msgState.chatId || !msgState.chatAppid || msgState.chatAppid !== msgState.selectedAppid) return toast('请先选择当前机器人的会话');
        if (msgState.chatRemoved) return toast(msgChatRemovedText({
          ...(msgState.groupMembership.get(msgScopeKey('group', msgState.chatId, msgState.chatAppid)) || {}), chat_type:msgState.chatType,
        }));
        syncComposerDraftItems();
        syncComposerImageState();
        const hasImage = composerHasImage();
        const hasMedia = composerHasMedia();
        const editorText = getComposerText();
        const imageParts = editorText.split(composerImageMarker);
        const imageBefore = imageParts.length > 1 ? imageParts[0].trim() : '';
        const imageAfter = imageParts.length > 1 ? imageParts.slice(1).join('').trim() : '';
        const content = imageParts.length > 1 ? imageParts.join('').trim() : editorText.trim();
        const customId = $('msg-custom-id')?.value.trim() || '';
        const payload = { chat_id:msgState.chatId, chat_type:msgState.chatType, appid:String(msgState.chatAppid || ''), msg_type:hasImage ? 'text' : (hasMedia ? 'media' : msgState.sendType), content, send_mode:msgState.sendMode, custom_id:customId, quote_message_id:msgState.quote?.id || '', quote_message_refidx:msgState.quote?.refidx || '', image_url:msgState.pastedImageSource || '', image_before:imageBefore, image_after:imageAfter, image_marker:hasImage ? composerImageMarker : '' };
        if (hasMedia) {
          if (msgState.mediaFile) payload.media_file = msgState.mediaFile;
          else payload.media_data = msgState.mediaData;
          payload.media_name = msgState.mediaName;
          payload.media_file_type = msgState.mediaType;
          payload.media_mime = msgState.mediaMime;
          if (content) payload.media_text = content;
        } else if (msgState.sendType === 'media' && !hasImage) {
          payload.media_file_type = Number($('msg-media-type')?.value || 1);
          payload.media = $('msg-media-path')?.value.trim() || '';
          payload.media_url = $('msg-media-url')?.value.trim() || '';
          const mediaText = $('msg-media-text')?.value.trim() || '';
          if (mediaText) payload.media_text = mediaText;
          if (!payload.media && !payload.media_url && !hasImage) return toast('请填写媒体文件路径或 URL');
        }
        if (msgState.pastedImage) { payload.image_data = msgState.pastedImage; }
        if (msgState.pastedImageFile) { payload.image_file = msgState.pastedImageFile; }
        payload.browser_media_key = browserMediaKeyForPayload(payload);
        if (msgState.sendType === 'ark') {
          payload.ark_template_id = $('msg-ark-template')?.value || '24';
          const fields = {};
          document.querySelectorAll('#msg-extra [data-ark-field]').forEach((el) => { const v = el.value.trim(); if (v) fields[el.dataset.arkField] = v; });
          payload.ark_fields = fields;
          payload.ark_list = $('msg-ark-list')?.value.trim() || '';
        }
        if (msgState.sendType === 'card') {
          payload.card = { title: $('msg-card-title')?.value.trim() || '', description: $('msg-card-desc')?.value.trim() || '', pic_url: $('msg-card-pic')?.value.trim() || '', url: $('msg-card-url')?.value.trim() || '' };
          if (!payload.card.title) return toast('请填写卡片标题');
        }
        if (!content && !hasImage && !hasMedia && !['media','ark','card'].includes(msgState.sendType)) return toast('请输入消息内容');
        const entry = createOptimisticSend(payload);
        if (!entry) return toast('待发送消息过多，请稍后再试');
        // 先完成本地发送事务，输入框立即恢复可用；网络请求在后台运行。
        resetComposer();
        queueOptimisticSend(entry);
        renderOptimisticMessages(entry.chatId, true);
      };
      const renderMsgExtra = () => {
        const extra = $('msg-extra'); const type = msgState.sendType;
        if (type === 'media') { extra.hidden = false; extra.innerHTML = `<input id="msg-media-type" type="number" min="1" max="4" value="1" title="1图片 2视频 3语音 4文件"><input id="msg-media-path" type="text" placeholder="本地文件路径（服务器）"><input id="msg-media-url" type="text" placeholder="或媒体 URL"><input type="text" placeholder="媒体说明（可选，显示在消息中）" id="msg-media-text">`; }
        else if (type === 'ark') { extra.hidden = false; extra.innerHTML = `<select id="msg-ark-template"><option value="23">23 链接列表</option><option value="24" selected>24 文本卡片</option><option value="37">37 大图卡片</option></select><input data-ark-field="#DESC#" type="text" placeholder="#DESC# 描述"><input data-ark-field="#PROMPT#" type="text" placeholder="#PROMPT# 提示"><input data-ark-field="#TITLE#" type="text" placeholder="#TITLE# 标题"><input data-ark-field="#METADESC#" type="text" placeholder="#METADESC# 元描述"><input data-ark-field="#IMG#" type="text" placeholder="#IMG# 图片URL"><input data-ark-field="#LINK#" type="text" placeholder="#LINK# 跳转链接"><input data-ark-field="#SUBTITLE#" type="text" placeholder="#SUBTITLE# 副标题"><textarea id="msg-ark-list" class="msg-textarea" style="min-height:52px" placeholder="23 模板列表：每行 描述|链接"></textarea>`; }
        else if (type === 'card') { extra.hidden = false; extra.innerHTML = `<input id="msg-card-title" type="text" placeholder="卡片标题"><input id="msg-card-desc" type="text" placeholder="卡片描述"><input id="msg-card-pic" type="text" placeholder="图片 URL"><input id="msg-card-url" type="text" placeholder="跳转 URL">`; }
        else { extra.hidden = true; extra.innerHTML = ''; }
      };
      const refreshMsgChatView = () => {
        msgState.chatListTopPending = true;
        stopMsgOpeningIntent();
        if (msgState.chatListServerLoaded || msgState.chats.length) renderMsgChats();
        else void loadMsgChats();
      };
      const msgFilterButtons = $('msg-filter').querySelectorAll('[data-msg-filter]');
      const syncMsgFilterButtons = () => {
        msgFilterButtons.forEach((button) => {
          const active = button.dataset.msgFilter === msgState.filter;
          button.classList.toggle('active', active);
          button.setAttribute('aria-pressed', String(active));
        });
      };
      syncMsgFilterButtons();
      msgFilterButtons.forEach((el) => el.addEventListener('click', () => {
        msgState.filter = el.dataset.msgFilter;
        syncMsgFilterButtons();
        refreshMsgChatView();
      }));
      const applyMsgSearch = () => {
        cancelMsgSearch();
        const keyword = msgSearchInput.value.trim().toLowerCase();
        $('msg-search-clear').hidden = !msgSearchInput.value;
        if (keyword === msgState.search) return;
        msgState.search = keyword;
        refreshMsgChatView();
      };
      const closeMsgSearch = () => {
        setMsgSearchOpen(false);
        applyMsgSearch();
        msgSearchToggle.focus();
      };
      msgSearchToggle.addEventListener('click', () => {
        if ($('msg-search').hidden) setMsgSearchOpen(true);
        else closeMsgSearch();
      });
      $('msg-search-clear').addEventListener('click', () => {
        msgSearchInput.value = '';
        applyMsgSearch();
        msgSearchInput.focus();
      });
      msgSearchInput.addEventListener('compositionstart', cancelMsgSearch);
      msgSearchInput.addEventListener('compositionend', applyMsgSearch);
      msgSearchInput.addEventListener('input', (event) => {
        cancelMsgSearch();
        $('msg-search-clear').hidden = !msgSearchInput.value;
        if (event.isComposing) return;
        if (!msgSearchInput.value) applyMsgSearch();
        else msgSearchFrame = requestAnimationFrame(applyMsgSearch);
      });
      $('msg-search').addEventListener('keydown', (event) => {
        if (event.isComposing) return;
        if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closeMsgSearch(); }
        else if (event.key === 'Enter' && event.target === msgSearchInput) { event.preventDefault(); applyMsgSearch(); }
      });
      $('msg-recall-filter').addEventListener('click', () => {
        if (!msgState.chatId) return;
        const body = $('msg-body');
        closeMsgHeadMenu(); hideMsgCtx();
        if (msgState.multi) exitMultiMode();
        cancelMsgQuoteJump(true);
        cancelMsgRealtimeMessageRender();
        discardMsgHistoryPrefetch();
        cancelMsgBottomPosition(body, true);
        for (const key of ['historyAbort', 'historyOlderAbort']) {
          msgState[key]?.abort();
          msgState[key] = null;
        }
        Object.assign(msgState, {
          recalledOnly:!msgState.recalledOnly,
          historyRequest:msgState.historyRequest + 1, historyOlderRequest:msgState.historyOlderRequest + 1,
          historyActiveScope:'', historyOlderLoading:false, historyScrollTop:0,
          messages:[], historyData:null, renderedChatId:'', messageRenderSignature:null,
          initialScrollChatId:msgState.chatId, bottomFollowPaused:false,
        });
        syncMsgRecallFilter();
        clearMsgNewMessages();
        body.innerHTML = '<div class="msg-loading" role="status" aria-label="正在加载消息"><span></span><span></span><span></span></div>';
        body.scrollTop = 0;
        void loadMsgHistory(false, false, false, true);
        scheduleMsgChatRender(msgScopeKey(msgState.chatType, msgState.chatId, msgState.chatAppid));
      });
      const msgHeadMenu = $('msg-head-menu-panel');
      const msgHeadMenuToggle = $('msg-head-menu-toggle');
      msgHeadMenuToggle?.addEventListener('click', (event) => {
        if (msgHeadMenu.hidden) openMsgHeadMenu(event.detail === 0 ? 'first' : '');
        else closeMsgHeadMenu(true);
      });
      msgHeadMenuToggle?.addEventListener('keydown', (event) => {
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') { event.preventDefault(); openMsgHeadMenu(event.key === 'ArrowUp' ? 'last' : 'first'); }
        else if (event.key === 'Escape') { event.preventDefault(); closeMsgHeadMenu(true); }
      });
      msgHeadMenu?.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closeMsgHeadMenu(true); return; }
        if (event.key === 'Tab') { closeMsgHeadMenu(true); return; }
        if (!['ArrowDown','ArrowUp','Home','End'].includes(event.key)) return;
        const controls = modalFocusable(msgHeadMenu);
        if (!controls.length) return;
        const index = controls.indexOf(document.activeElement);
        const next = event.key === 'Home' ? 0 : event.key === 'End' ? controls.length - 1 : (index + (event.key === 'ArrowUp' ? -1 : 1) + controls.length) % controls.length;
        event.preventDefault(); controls[next].focus({preventScroll:true});
      });
      // 先关闭菜单并将焦点还给触发器，再由原按钮执行原有业务和弹窗。
      msgHeadMenu?.addEventListener('click', (event) => { if (event.target.closest('button:not(:disabled)')) closeMsgHeadMenu(true); }, true);
      document.addEventListener('click', (event) => { if (!event.target.closest('.msg-head-menu')) closeMsgHeadMenu(); });
      document.addEventListener('focusin', (event) => { if (!event.target.closest('.msg-head-menu')) closeMsgHeadMenu(); });
      $('msg-composer-tabs').querySelectorAll('[data-msg-type]').forEach((el) => el.addEventListener('click', () => { $('msg-composer-tabs').querySelectorAll('[data-msg-type]').forEach((x) => x.classList.toggle('active', x === el)); msgState.sendType = el.dataset.msgType; renderMsgExtra(); }));
      $('msg-send-mode').addEventListener('change', (e) => { msgState.sendMode = e.target.value; $('msg-custom-id').hidden = !(msgState.sendMode === 'custom_msg_id' || msgState.sendMode === 'custom_event_id'); });
      $('msg-send').addEventListener('click', sendMessage);
      const handleComposerKeydown = (e) => {
        if (handleComposerMentionKeydown(e)) return;
        if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && !e.isComposing
          && !composerMentionPicker.composing && e.key.toLowerCase() === 'a' && e.target === getComposerEditor()
          && (msgState.quote || msgState.composerAttachment)) {
          e.preventDefault();
          const range = document.createRange();
          range.selectNodeContents(e.target);
          const selection = window.getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
          saveComposerSelection();
          return;
        }
        if (!e.isComposing && !composerMentionPicker.composing && e.keyCode !== 229
          && !e.ctrlKey && !e.metaKey && !e.altKey && ['Backspace', 'Delete'].includes(e.key)
          && deleteComposerCardAtCaret(e.key === 'Delete')) {
          e.preventDefault();
          return;
        }
        if (e.key === 'Enter' && e.ctrlKey && !e.metaKey && !e.altKey && !e.isComposing && !composerMentionPicker.composing && e.keyCode !== 229) {
          e.preventDefault();
          document.execCommand('insertLineBreak');
          syncComposerImageState(); saveComposerSelection(); scheduleComposerMentionPicker();
          return;
        }
        if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.metaKey && !e.altKey && !e.isComposing && !composerMentionPicker.composing && e.keyCode !== 229) {
          e.preventDefault();
          if (!e.repeat) sendMessage();
        }
      };
      document.querySelectorAll('#msg-editor').forEach((node) => {
        // 全选删除后浏览器可能保留一个占位 br。只更新提示，不移动光标或清理真实空行。
        const syncDraftHint = () => {
          const first = node.firstChild;
          node.toggleAttribute('data-empty', !first || (first.nodeName === 'BR' && !first.nextSibling));
        };
        syncDraftHint();
        new MutationObserver(syncDraftHint).observe(node, {childList:true});
        node.addEventListener('keydown', handleComposerKeydown);
        node.addEventListener('keyup', () => { saveComposerSelection(); scheduleComposerMentionPicker(); });
        node.addEventListener('mouseup', () => { saveComposerSelection(); scheduleComposerMentionPicker(); });
        node.addEventListener('beforeinput', (event) => {
          if (event.cancelable && !event.isComposing && !composerMentionPicker.composing
            && ['deleteContentBackward', 'deleteContentForward'].includes(event.inputType)
            && deleteComposerCardAtCaret(event.inputType === 'deleteContentForward')) event.preventDefault();
        });
        node.addEventListener('input', () => {
          syncComposerDraftItems();
          syncComposerImageState();
          saveComposerSelection();
          scheduleComposerMentionPicker();
        });
        node.addEventListener('click', (event) => {
          if (msgState.quote?.preview?.contains(event.target) && event.target.closest('#msg-quote-clear')) clearMsgQuote();
          else if (msgState.composerAttachment?.contains(event.target) && event.target.closest('#msg-media-clear')) clearComposerMedia();
          else return;
          getComposerEditor()?.focus({preventScroll:true});
          saveComposerSelection();
        });
        node.addEventListener('compositionstart', () => { composerMentionPicker.composing = true; closeComposerMentionPicker(); });
        node.addEventListener('compositionend', () => { composerMentionPicker.composing = false; saveComposerSelection(); scheduleComposerMentionPicker(); });
        node.addEventListener('blur', () => closeComposerMentionPicker());
      });
      $('msg-mention-picker')?.addEventListener('pointerdown', (event) => event.preventDefault());
      $('msg-mention-picker')?.addEventListener('click', (event) => {
        const button = event.target.closest('[data-mention-index]');
        if (button && !button.disabled) selectComposerMentionItem(Number(button.dataset.mentionIndex));
      });
      document.addEventListener('selectionchange', scheduleComposerMentionPicker);
      document.addEventListener('pointerdown', (event) => {
        if (!getComposerEditor()?.contains(event.target) && !$('msg-mention-picker')?.contains(event.target)) closeComposerMentionPicker(true);
      });
      window.addEventListener('resize', positionComposerMentionPicker);
      document.addEventListener('scroll', positionComposerMentionPicker, true);
      const handleComposerPaste = (e) => {
        const items = e.clipboardData && e.clipboardData.items;
        if (!items) return;
        saveComposerSelection();
        for (const item of items) {
          if (item.type && item.type.indexOf('image/') === 0) {
            const file = item.getAsFile();
            if (!file) continue;
            if (setComposerImageFile(file)) toast('已粘贴图片，可继续输入文字后发送');
            e.preventDefault();
            return;
          }
        }
        const html = e.clipboardData.getData('text/html') || '';
        const plain = e.clipboardData.getData('text/plain') || '';
        let pastedSource = '';
        try {
          const parsed = new DOMParser().parseFromString(html, 'text/html');
          pastedSource = safeImageSource(parsed.querySelector('img')?.getAttribute('src') || '');
        } catch (_) {}
        if (!pastedSource && /^data:image\//i.test(plain.trim())) pastedSource = safeImageSource(plain.trim());
        if (!pastedSource) return;
        e.preventDefault();
        if (pastedSource.startsWith('data:image/')) {
          const file = dataUrlToFile(pastedSource);
          if (setComposerImage(pastedSource, '', pastedSource, file)) toast('已粘贴图片，可单独发送或继续输入文字');
          return;
        }
        const proxy = mediaProxyUrl(pastedSource, 'image') || pastedSource;
        void fetchImageBlob(proxy)
          .then((blob) => {
            if (setComposerImageBlob(blob)) toast('已粘贴图片，可单独发送或继续输入文字');
          })
          .catch(() => {
            setComposerImage('', pastedSource, proxy);
            toast('已粘贴图片，可单独发送或继续输入文字');
          });
      };
      document.querySelectorAll('#msg-editor').forEach((node) => node.addEventListener('paste', handleComposerPaste));
      const msgInputBox = $('msg-input-box');
      msgInputBox?.addEventListener('dragover', (event) => {
        const types = Array.from(event.dataTransfer?.types || []);
        if (!types.includes('Files') && !types.includes('application/x-mantou-image') && !types.includes('text/uri-list')) return;
        event.preventDefault();
        event.stopPropagation();
        event.dataTransfer.dropEffect = 'copy';
        msgInputBox.classList.add('drag-over');
      });
      msgInputBox?.addEventListener('dragleave', (event) => {
        if (event.relatedTarget && msgInputBox.contains(event.relatedTarget)) return;
        msgInputBox.classList.remove('drag-over');
      });
      msgInputBox?.addEventListener('drop', (event) => {
        event.preventDefault();
        event.stopPropagation();
        msgInputBox.classList.remove('drag-over');
        saveComposerSelection();
        const transfer = event.dataTransfer;
        const droppedFile = transfer?.files?.[0];
        if (droppedFile) {
          if (String(droppedFile.type || '').toLowerCase().startsWith('image/')) {
            setComposerImageFile(droppedFile);
          } else {
            readComposerMediaFile(droppedFile, String(droppedFile.type || '').toLowerCase().startsWith('video/') ? 2 : 4);
          }
          return;
        }
        const custom = transfer?.getData('application/x-mantou-image') || '';
        const uri = transfer?.getData('text/uri-list') || transfer?.getData('text/plain') || '';
        const source = String(custom || uri).split(/\r?\n/).map((value) => value.trim()).find((value) => value && !value.startsWith('#')) || '';
        void attachDroppedImage(source);
      });
      const clearMsgImage = () => {
        getComposerEditor()?.querySelector('[data-composer-image="1"]')?.remove();
        releaseComposerImagePreview();
        msgState.pastedImage = null;
        msgState.pastedImageFile = null;
        msgState.pastedImageSource = '';
        $('msg-input-box')?.classList.remove('has-inline-image');
        getComposerEditor()?.focus();
      };
      // 原生按钮同时支持鼠标和键盘。每次操作只打开一次文件选择器。
      for (const [buttonId, inputId] of [['msg-img-pick','msg-img-file'], ['msg-video-pick','msg-video-file'], ['msg-file-pick','msg-attachment-file']]) {
        const picker = $(buttonId);
        picker.addEventListener('mousedown', saveComposerSelection);
        picker.addEventListener('click', () => $(inputId).click());
      }
      $('msg-img-file').addEventListener('change', (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file) return;
        if (!file.type.startsWith('image/')) { toast('请选择图片文件'); e.target.value = ''; return; }
        setComposerImageFile(file);
        e.target.value = '';
      });
      $('msg-video-file').addEventListener('change', (e) => {
        const file = e.target.files && e.target.files[0];
        readComposerMediaFile(file, 2);
      });
      $('msg-attachment-file').addEventListener('change', (e) => {
        const file = e.target.files && e.target.files[0];
        readComposerMediaFile(file, 4);
      });
      const measureMsgHistoryViewport = (body) => {
        const heights = new Map();
        const visible = new Set();
        const view = body.getBoundingClientRect();
        if (body._msgRenderScope !== msgQuoteJumpScope() || !body.clientHeight) return {heights, visible, average:72};
        const rows = body.querySelectorAll('.msg-row[data-msg-mid], .msg-system-row[data-msg-render-key]');
        let total = 0;
        for (const row of rows) {
          const id = normalizeMsgIdentity(row.dataset.msgMid || row.dataset.msgRenderKey);
          const box = row.getBoundingClientRect();
          if (!id || !box.height) continue;
          const gap = Number.parseFloat(getComputedStyle(row).marginBottom) || 0;
          heights.set(id, box.height + gap);
          total += box.height + gap;
          if (box.bottom > view.top && box.top < view.bottom) visible.add(id);
        }
        return {heights, visible, average:heights.size ? total / heights.size : 72};
      };
      const sliceMsgHistoryViewport = (body, messages, direction, preserveVisible) => {
        if (messages.length <= msgHistoryMinScrollBatch) return {messages, removed:[]};
        messages = sortMsgMessagesForPaging(messages);
        const {heights, visible, average} = measureMsgHistoryViewport(body);
        const budget = body.clientHeight ? body.clientHeight * msgHistoryViewportScreens : Infinity;
        const older = direction === 'before';
        let count = 0;
        let required = 0;
        let height = 0;
        const limit = Math.min(messages.length, msgHistoryPageSize);
        for (let index = 0; index < limit; index += 1) {
          const id = msgMessageKey(messages[older ? index : messages.length - 1 - index]);
          height += heights.get(id) || average;
          if (height <= budget || count < msgHistoryMinScrollBatch) count += 1;
          if (preserveVisible && visible.has(id)) required = index + 1;
        }
        // The current screen remains in the slice even if a tall row crosses the budget.
        count = Math.max(count, required);
        return older
          ? {messages:messages.slice(0, count), removed:messages.slice(count)}
          : {messages:messages.slice(-count), removed:messages.slice(0, -count)};
      };
      const msgHistorySwitchDistance = (body) => body.clientHeight * msgHistoryPreloadScreens;
      const msgHistoryScrollBatch = (body) => {
        const {average} = measureMsgHistoryViewport(body);
        const count = Math.ceil(body.clientHeight * msgHistoryStepScreens / Math.max(30, average));
        return Math.max(msgHistoryMinScrollBatch, Math.min(msgHistoryMaxScrollBatch, count));
      };
      const msgHistoryEdgeScopeMatches = (intent) => intent.scope === msgQuoteJumpScope()
        && intent.generation === msgQuoteJump.generation && !$('page-messages')?.hidden
        && document.visibilityState !== 'hidden';
      const canLoadMsgHistoryEdge = (body, direction) => {
        if (!body?.clientHeight || !msgState.chatId || msgQuoteJump.anchorAbort || msgQuoteJump.pending) return false;
        const threshold = msgHistorySwitchDistance(body);
        if (direction === 'before') {
          return !msgState.initialScrollChatId && Boolean(msgState.historyData?.has_more) && body.scrollTop <= threshold;
        }
        return canPageMsgWindow('after') && body.scrollHeight - body.clientHeight - body.scrollTop <= threshold;
      };
      const msgHistoryEdgeCursorKey = (direction) => {
        if (msgState.historyWindow) {
          const cursor = msgWindowCursor(direction);
          return cursor ? JSON.stringify(cursor) : '';
        }
        const oldest = msgState.messages[0];
        const beforeId = msgOlderRowId();
        const beforeKey = beforeId ? null : msgOlderHistoryKey(oldest);
        return beforeId || beforeKey ? msgOlderPrefetchKey(beforeId, beforeKey) : '';
      };
      const msgHistoryEdgeIsCurrent = (intent, body) => msgHistoryEdgeIntent === intent
        && msgHistoryEdgeScopeMatches(intent) && canLoadMsgHistoryEdge(body, intent.direction)
        && (!intent.cursorKey || intent.cursorKey === msgHistoryEdgeCursorKey(intent.direction));
      const resumeMsgHistoryEdge = () => {
        const intent = msgHistoryEdgeIntent;
        if (!intent || intent.running || intent.exhausted || intent.retryTimer !== null
          || msgQuoteJump.pagePending || msgState.historyOlderLoading) return;
        const body = $('msg-body');
        if (!msgHistoryEdgeIsCurrent(intent, body)) {
          cancelMsgHistoryEdge();
          return;
        }
        intent.cursorKey = msgHistoryEdgeCursorKey(intent.direction);
        if (!intent.cursorKey) {
          // 无主键且缺少同源接收标记时，不猜测时间游标，也不在每次滚轮事件重复提示。
          if (!intent.missingCursorNotified) toast('找不到历史消息位置，请刷新后重试');
          intent.missingCursorNotified = true;
          return;
        }
        intent.missingCursorNotified = false;
        const limit = msgHistoryScrollBatch(body);
        intent.running = true;
        const load = msgState.historyWindow
          ? loadMsgWindowPage(intent.direction, limit, intent)
          : loadMsgHistory(true, true, false, false, limit, intent);
        void load.then((result) => {
          intent.running = false;
          if (msgHistoryEdgeIntent !== intent) {
            resumeMsgHistoryEdge();
            return;
          }
          if (!msgHistoryEdgeIsCurrent(intent, body)) {
            cancelMsgHistoryEdge();
            return;
          }
          if (result === 'retry' && intent.retries < msgHistoryRetryDelays.length) {
            intent.retryTimer = setTimeout(() => {
              intent.retryTimer = null;
              resumeMsgHistoryEdge();
            }, msgHistoryRetryDelays[intent.retries++]);
            return;
          }
          if (result) {
            intent.exhausted = true;
            toast('消息加载失败，请重试');
          } else cancelMsgHistoryEdge();
        });
      };
      const queueMsgHistoryEdge = (body, direction) => {
        if (!canLoadMsgHistoryEdge(body, direction)) return;
        const previous = msgHistoryEdgeIntent;
        if (!previous || previous.exhausted || previous.direction !== direction || !msgHistoryEdgeScopeMatches(previous)) {
          cancelMsgHistoryEdge();
          msgHistoryEdgeIntent = {direction, scope:msgQuoteJumpScope(), generation:msgQuoteJump.generation,
            cursorKey:'', retries:0, running:false, retryTimer:null, exhausted:false};
        }
        resumeMsgHistoryEdge();
      };
      const markMsgHistoryWindowHasNewer = (body = $('msg-body')) => {
        const windowState = msgState.historyWindow;
        if (!windowState || windowState.scope !== msgQuoteJumpScope()) return;
        windowState.has_newer = true;
        windowState.newerEventGeneration = Number(windowState.newerEventGeneration || 0) + 1;
        const prefetched = msgHistoryPrefetch.get('after');
        if (!msgQuoteJump.pagePending && prefetched?.scope === windowState.scope) {
          prefetched.controller.abort();
          msgHistoryPrefetch.delete('after');
        }
        if (body && msgBodyNearBottom(body, msgHistorySwitchDistance(body))) {
          queueMsgHistoryEdge(body, 'after');
        }
      };
      const maybeLoadOlderMessages = (body, upwardDistance) => {
        if (upwardDistance > 0) queueMsgHistoryEdge(body, 'before');
      };
      const maybeLoadNewerMessages = (body, upwardDistance) => {
        if (upwardDistance < 0) queueMsgHistoryEdge(body, 'after');
      };
      const msgChatsNode = $('msg-chats');
      const flushPendingMsgChats = () => {
        if (msgState.chatListScrollActive || msgState.chatListPointerActive) return;
        const pending = msgState.chatListPendingData;
        msgState.chatListPendingData = null;
        if (pending) renderMsgChats(pending);
      };
      msgChatsNode?.addEventListener('pointerdown', () => {
        msgState.chatListPointerActive = true;
      });
      msgChatsNode?.addEventListener('mousedown', () => {
        msgState.chatListPointerActive = true;
      });
      const releaseMsgChatPointer = () => {
        if (!msgState.chatListPointerActive) return;
        msgState.chatListPointerActive = false;
        setTimeout(flushPendingMsgChats, 0);
      };
      window.addEventListener('pointerup', releaseMsgChatPointer, {passive:true});
      window.addEventListener('pointercancel', releaseMsgChatPointer, {passive:true});
      window.addEventListener('mouseup', releaseMsgChatPointer, {passive:true});
      window.addEventListener('blur', releaseMsgChatPointer, {passive:true});
      msgChatsNode?.addEventListener('scroll', () => {
        stopMsgOpeningIntent();
        msgState.chatListScrollActive = true;
        renderMsgChatVirtualWindow();
        if (msgState.chatListScrollTimer) clearTimeout(msgState.chatListScrollTimer);
        msgState.chatListScrollTimer = setTimeout(() => {
          msgState.chatListScrollTimer = null;
          msgState.chatListScrollActive = false;
          flushPendingMsgChats();
        }, 140);
      }, {passive:true});
      window.addEventListener('resize', () => {
        syncMsgNewMessagesDisplay();
        if (!msgChatsNode) return;
        const rowHeight = getMsgChatRowHeight(msgChatsNode);
        if (rowHeight !== msgState.chatListRowHeight && msgState.chatListRendered) {
            renderMsgChats();
        } else {
          renderMsgChatVirtualWindow();
        }
      }, {passive:true});
      const msgScrollBody = $('msg-body');
      // AstrBot 的隔离插件页没有 allow-popups。保留真实 href 供长按或右键使用。
      msgScrollBody.addEventListener('click', (event) => {
        const link = event.target.closest?.(msgExternalLinkSelector);
        if (!link || event.defaultPrevented) return;
        const href = msgButtonUrl(link.getAttribute('href'));
        if (activeView !== 'messages' || msgState.chatAppid !== consoleAppid
          || msgState.selectedAppid !== consoleAppid || msgScrollBody._msgRenderScope !== msgQuoteJumpScope()) {
          event.preventDefault();
          return;
        }
        if (!href) { event.preventDefault(); toast('链接地址无效'); return; }
        if (window.self === window.top || (window.origin !== 'null' && !window.__MANTOU_PLUGIN_BRIDGE__)) return;
        event.preventDefault();
        hideMsgCtx();
        $('msg-link-host').textContent = new URL(href).host;
        $('msg-link-url').value = href;
        $('msg-link-status').textContent = '当前页面无法打开新标签，请复制链接到浏览器地址栏打开。';
        setMsgModal('msg-link-modal', true);
      });
      $('msg-link-url').addEventListener('click', (event) => event.currentTarget.select());
      $('msg-link-copy').addEventListener('click', async () => {
        const field = $('msg-link-url');
        const button = $('msg-link-copy');
        if (!field.value || button.disabled) return;
        const generation = msgLinkGeneration;
        button.disabled = true;
        const current = () => generation === msgLinkGeneration;
        const copied = await copyMsgText(field.value, null, {exact:true, notify:false, current});
        if (!current()) return;
        button.disabled = false;
        $('msg-link-status').textContent = copied
          ? '链接已复制，请粘贴到浏览器地址栏打开。'
          : '链接已选中，请长按或按 Ctrl / ⌘ + C 复制。';
        if (!copied) { field.focus(); field.select(); }
      });
      $('msg-link-close').addEventListener('click', () => setMsgModal('msg-link-modal', false));
      $('msg-link-modal').addEventListener('click', (event) => {
        if (event.target === event.currentTarget) setMsgModal('msg-link-modal', false);
      });
      const markMsgScrollDateInput = () => {
        msgScrollDateState.inputUntil = performance.now() + 1200;
      };
      const updateMsgScrollDate = (upwardDistance) => {
        const body = msgScrollBody;
        if (upwardDistance < -0.5) {
          hideMsgScrollDate();
          return;
        }
        const hasScrollInput = msgScrollDateState.scrollbarPointerId !== null
          || performance.now() <= msgScrollDateState.inputUntil;
        if (upwardDistance < 0.5 || !hasScrollInput
          || !msgState.chatId || msgState.initialScrollChatId || msgQuoteJump.pending || msgQuoteJump.anchorAbort
          || $('page-messages')?.hidden || document.visibilityState === 'hidden'
          || body._msgRenderScope !== msgQuoteJumpScope()) return;
        const viewport = body.getBoundingClientRect();
        const rows = body.querySelectorAll(':scope > [data-msg-render-key]');
        let start = 0;
        let end = rows.length;
        while (start < end) {
          const middle = (start + end) >> 1;
          if (rows[middle].getBoundingClientRect().bottom > viewport.top) end = middle;
          else start = middle + 1;
        }
        let row = rows[start];
        if (!row || row.getBoundingClientRect().top >= viewport.bottom) return;
        while (row && !row.dataset.msgScrollDay) row = row.previousElementSibling;
        const date = /^(?:[0-9]{4})-([0-9]{2})-([0-9]{2})$/.exec(row?.dataset.msgScrollDay || '');
        const label = $('msg-scroll-date');
        if (!date || !label) return;
        const text = Number(date[1]) + '月' + Number(date[2]) + '日';
        if (label.textContent !== text) label.textContent = text;
        label.classList.remove('is-fading');
        label.classList.add('is-visible');
        clearTimeout(msgScrollDateState.fadeTimer);
        msgScrollDateState.fadeTimer = setTimeout(() => {
          label.classList.add('is-fading');
          label.classList.remove('is-visible');
        }, 900);
      };
      let msgScrollbarTimer;
      msgScrollBody.addEventListener('wheel', (event) => {
        if (event.deltaY >= 0) {
          if (event.deltaY > 0) resetMsgScrollDate();
          if (msgBodyNearBottom(msgScrollBody, 2)) maybeLoadNewerMessages(msgScrollBody, -event.deltaY);
          return;
        }
        markMsgScrollDateInput();
        releaseMsgBottomFollow(msgScrollBody);
        if (msgScrollBody.scrollTop <= 2) maybeLoadOlderMessages(msgScrollBody, -event.deltaY);
      }, {passive:true});
      let msgTouchY = null;
      msgScrollBody.addEventListener('touchstart', (event) => { msgTouchY = event.touches[0]?.clientY ?? null; }, {passive:true});
      msgScrollBody.addEventListener('touchmove', (event) => {
        releaseMsgBottomFollow(msgScrollBody);
        const y = event.touches[0]?.clientY ?? null;
        if (msgTouchY !== null && y !== null) {
          if (y > msgTouchY) markMsgScrollDateInput();
          else if (y < msgTouchY) resetMsgScrollDate();
        }
        if (msgTouchY !== null && y !== null && msgScrollBody.scrollTop <= 2) {
          maybeLoadOlderMessages(msgScrollBody, y - msgTouchY);
        }
        if (msgTouchY !== null && y !== null && msgBodyNearBottom(msgScrollBody, 2)) {
          maybeLoadNewerMessages(msgScrollBody, y - msgTouchY);
        }
        msgTouchY = y;
      }, {passive:true});
      msgScrollBody.addEventListener('pointerdown', (event) => {
        if (event.target !== msgScrollBody || event.pointerType === 'touch' || event.button !== 0) return;
        const left = msgScrollBody.getBoundingClientRect().left + msgScrollBody.clientLeft;
        if (event.clientX >= left + msgScrollBody.clientWidth) {
          msgScrollDateState.scrollbarPointerId = event.pointerId;
          releaseMsgBottomFollow(msgScrollBody);
        }
      }, {passive:true});
      const finishMsgScrollbarDrag = (event) => {
        if (msgScrollDateState.scrollbarPointerId === event.pointerId) msgScrollDateState.scrollbarPointerId = null;
      };
      window.addEventListener('pointerup', finishMsgScrollbarDrag, true);
      window.addEventListener('pointercancel', finishMsgScrollbarDrag, true);
      window.addEventListener('blur', resetMsgScrollDate);
      msgScrollBody.addEventListener('keydown', (event) => {
        if (['ArrowUp', 'PageUp', 'Home'].includes(event.key) || (event.key === ' ' && event.shiftKey)) {
          markMsgScrollDateInput();
          releaseMsgBottomFollow(msgScrollBody);
          if (msgScrollBody.scrollTop <= 2) queueMsgHistoryEdge(msgScrollBody, 'before');
        } else if (['ArrowDown', 'PageDown', 'End', ' '].includes(event.key)) {
          resetMsgScrollDate();
          if (msgBodyNearBottom(msgScrollBody, 2)) queueMsgHistoryEdge(msgScrollBody, 'after');
        }
      });
      msgScrollBody.addEventListener('scroll', () => {
        msgScrollBody.classList.add('msg-scroll-active');
        clearTimeout(msgScrollbarTimer);
        msgScrollbarTimer = setTimeout(() => msgScrollBody.classList.remove('msg-scroll-active'), 650);
        const upwardDistance = msgState.historyScrollTop - msgScrollBody.scrollTop;
        msgState.historyScrollTop = msgScrollBody.scrollTop;
        if (msgBottomFollowMovedUp(msgScrollBody)) releaseMsgBottomFollow(msgScrollBody);
        updateMsgScrollDate(upwardDistance);
        syncMsgNewMessagesDisplay();
        if (msgState.bottomFollowPaused || msgState.historyWindow) maybeLoadOlderMessages(msgScrollBody, upwardDistance);
        maybeLoadNewerMessages(msgScrollBody, upwardDistance);
        if (msgState.historyWindow || msgQuoteJump.pending || msgQuoteJump.anchorAbort) return;
        if (msgState.positionBody !== msgScrollBody && msgState.renderedChatId === msgState.chatId
          && msgScrollBody.scrollTop > 0 && msgBodyNearBottom(msgScrollBody, 2)) {
          msgState.bottomFollowPaused = false;
          scrollMsgBodyToBottom(msgScrollBody, msgState.chatId);
        }
        if (!msgBodyNearBottom(msgScrollBody)) return;
        const activeChat = msgChatIndex.get(msgScopeKey(msgState.chatType, msgState.chatId));
        const shouldRead = msgState.pendingNewMessages > 0 || Number(activeChat?.unread || 0) > 0;
        if (msgState.pendingNewMessages > 0) clearMsgNewMessages();
        if (shouldRead && !msgState.recalledOnly) markMsgRead(undefined, true, msgState.chatType, msgState.chatAppid);
      });
      $('msg-new-messages').addEventListener('click', () => { void returnMsgToLatest(); });
      $('msg-reload').addEventListener('click', refreshMsgConversation);
      $('msg-multi-recall').addEventListener('click', () => recallMessages([...msgState.selected]));
      $('msg-multi-cancel').addEventListener('click', () => { exitMultiMode(); });
      $('msg-pan-account-select').addEventListener('change', saveMsgPanSelection);
      $('msg-refresh-info').addEventListener('click', () => { closeGroupSettings(); void refreshGroupInfo(); });
      $('msg-group-reload').addEventListener('click', () => { closeGroupSettings(); void refreshMsgConversation(); });
      $('msg-remark').addEventListener('click', showRemarkDialog);
      bindGroupSettings(); bindGroupRail();
      $('msg-raw-copy').addEventListener('click', async () => {
        const button = $('msg-raw-copy');
        const content = $('msg-raw-content').textContent || '';
        button.disabled = true;
        try {
          const copied = await copyMsgText(content, null, {exact:true, notify:false});
          if ($('msg-raw-content').textContent === content) button.textContent = copied ? '已复制' : '复制失败，请重试';
        } finally { button.disabled = false; }
      });
      $('msg-raw-close').addEventListener('click', () => { setMsgModal('msg-raw-modal', false); });
      $('msg-raw-modal').addEventListener('click', (e) => { if (e.target === $('msg-raw-modal')) setMsgModal('msg-raw-modal', false); });
      $('msg-mute-presets').querySelectorAll('[data-mute-min]').forEach((el) => el.addEventListener('click', () => { $('msg-mute-presets').querySelectorAll('[data-mute-min]').forEach((x) => x.classList.toggle('active', x === el)); msgState.muteMinutes = Number(el.dataset.muteMin); $('msg-mute-custom').value = ''; }));
      $('msg-mute-custom').addEventListener('input', (e) => { const raw = Number(e.target.value); if (!Number.isFinite(raw) || raw < 1) return; const days = Math.min(30, Math.floor(raw)); e.target.value = String(days); msgState.muteMinutes = days * 1440; });
      $('msg-mute-cancel').addEventListener('click', () => { setMsgModal('msg-mute-modal', false); });
      $('msg-clear-open').addEventListener('click', openMsgClear);
      $('msg-clear-scope').addEventListener('change', () => { void previewMsgClear(); });
      $('msg-clear-preview-button').addEventListener('click', () => { void previewMsgClear(); });
      $('msg-clear-confirm').addEventListener('click', () => { void confirmMsgClear(); });
      for (const id of ['msg-clear-close','msg-clear-cancel']) $(id).addEventListener('click', () => setMsgModal('msg-clear-modal', false));
      $('msg-clear-modal').addEventListener('click', (event) => { if (event.target === $('msg-clear-modal')) setMsgModal('msg-clear-modal', false); });
      $('msg-remark-cancel').addEventListener('click', () => { setMsgModal('msg-remark-modal', false); });
      $('msg-remark-save').addEventListener('click', () => void saveRemark());
      $('msg-remark-delete').addEventListener('click', () => void saveRemark(true));
      $('msg-mute-confirm').addEventListener('click', async () => { if (!msgState.mute.member) return; const custom = $('msg-mute-custom'); const rawDays = Number(custom?.value); if (Number.isFinite(rawDays) && rawDays >= 1) { const days = Math.min(30, Math.floor(rawDays)); if (custom) custom.value = String(days); msgState.muteMinutes = days * 1440; } try { await api('message/group-member/mute', {method:'POST', body:JSON.stringify({chat_id:msgState.chatId, member_openid:msgState.mute.member, minutes:Math.min(43200, Math.max(1, Number(msgState.muteMinutes) || 30))})}); toast('禁言成功'); setMsgModal('msg-mute-modal', false); void loadMuteStates(true); } catch (error) { toast(error.message); } });
      bindMsgLayoutControls();
      // QQ 官方群消息通过 Gateway 事件接收，没有可轮询的群历史 REST 接口。
      // 这里仅低频校准本地消息记录，事件通道在线时也能修复偶发漏事件，
      // 不会额外消耗 QQ 官方消息或 bot_state 请求额度。
      const msgPollOfflineMs = 15000;
      const msgPollOnlineMs = 60000;
      let msgLastPollAt = 0;
      let msgPollPromise = null;
      const pollLocalMessages = () => {
        const page = document.querySelector('#page-messages');
        if (!page || page.hidden || document.visibilityState === 'hidden' || msgPollPromise) return;
        const now = Date.now();
        const interval = msgState.eventTransport ? msgPollOnlineMs : msgPollOfflineMs;
        if (now - msgLastPollAt < interval) return;
        msgLastPollAt = now;
        const history = msgState.chatId ? loadMsgHistory(false, true) : Promise.resolve();
        const mutes = msgState.chatType === 'group' && msgState.chatId ? loadMuteStates() : Promise.resolve();
        msgPollPromise = Promise.allSettled([loadMsgChats(), history, mutes]).finally(() => { msgPollPromise = null; });
      };
      document.addEventListener('visibilitychange', () => { syncMsgNewMessagesDisplay(); if (document.visibilityState === 'visible') { msgLastPollAt = 0; pollLocalMessages(); void loadGroupRoles(true).then(() => loadMuteStates()); void refreshQuarkProfilesSilently(); } else { resetDock(); dropMsgListIntent(); dropMsgOpeningPrefetch(); discardMsgHistoryPrefetch(); closeMsgHeadMenu(); closeAdminPopover(); closeComposerMentionPicker(); cancelMsgQuoteJump(); stopMsgGroupSnapshots(); } });
      window.addEventListener('pagehide', () => { setMsgModal('msg-link-modal', false, false); dropMsgListIntent(); dropMsgOpeningPrefetch(); discardMsgHistoryPrefetch(); closeMsgHeadMenu(); closeAdminPopover(); closeComposerMentionPicker(); cancelMsgQuoteJump(); stopMsgGroupSnapshots(); setMsgModal('msg-clear-modal', false, false); setMsgModal('msg-kick-modal', false, false); });
      setInterval(() => {
        void refreshQuarkProfilesSilently();
        if (document.visibilityState === 'visible') { void loadBotProfile(); }
      }, 60000);
      setInterval(() => { if (document.visibilityState === 'visible') void loadZLibraryAccount(); }, 300000);
      msgState.timer = setInterval(pollLocalMessages, 5000);
      msgState.muteTimer = setInterval(() => {
        updateMuteCountdowns();
        if (document.visibilityState === 'hidden' || $('page-messages')?.hidden) return;
        if (msgState.chatType === 'group' && msgState.chatId) void loadMuteStates();
      }, 1000);

      $('studio-bot-exit').addEventListener('click', () => exitBotConsole());
      $('bot-profile-list').addEventListener('click', (event) => {
        const button = event.target.closest('[data-bot-select]');
        if (!button || button.disabled) return;
        const profile = window.msgBotProfiles?.find((item) => item.key === button.dataset.botSelect);
        if (profile) void enterBotConsole(profile);
      });
      $('bot-picker-refresh').addEventListener('click', async () => {
        if (consoleEntering) return;
        const button = $('bot-picker-refresh'); button.disabled = true; botProfileLoadedAt = 0;
        showBotPicker();
        try { await loadBotProfile(); } finally { button.disabled = false; }
      });
      showBotPicker();
      void loadBotProfile(window.__MANTOU_BOT_SUMMARY__).then(() => {
        const profile = botProfileForAppid(initialParams.get('appid'));
        if (profile.appid) void enterBotConsole(profile, false);
      });
    })();
  """


from .起点账号页面 import 起点账号脚本
from .知乎账号页面 import 知乎账号脚本
_知乎脚本插入点 = "      const leaveQQReader = () => backQQReaderList(false);"
if 控制台脚本.count(_知乎脚本插入点) != 1:
    raise RuntimeError("zhihu_script_anchor_invalid")
控制台脚本 = 控制台脚本.replace(_知乎脚本插入点, 起点账号脚本 + "\n" + 知乎账号脚本 + "\n" + _知乎脚本插入点, 1)
