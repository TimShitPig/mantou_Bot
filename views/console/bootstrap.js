const bridge = window.AstrBotPluginView;

const acceptsGzip = typeof DecompressionStream === 'function' && typeof Blob.prototype.stream === 'function';
if (acceptsGzip) window.__MANTOU_GZIP_RESPONSE__ = (packed) => {
  let bytes;
  if (typeof Uint8Array.fromBase64 === 'function') bytes = Uint8Array.fromBase64(packed);
  else {
    const raw = atob(packed);
    bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
  }
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream);
};

const copyAttributes = (target, source) => {
  for (const attribute of [...target.attributes]) target.removeAttribute(attribute.name);
  for (const attribute of [...source.attributes]) target.setAttribute(attribute.name, attribute.value);
};

const executeScript = async (source, parent) => {
  const script = document.createElement('script');
  for (const attribute of [...source.attributes]) script.setAttribute(attribute.name, attribute.value);
  if (source.src || source.getAttribute('src')) {
    await new Promise((resolve, reject) => {
      script.addEventListener('load', resolve, {once:true});
      script.addEventListener('error', () => reject(new Error('console_script_load_failed')), {once:true});
      parent.appendChild(script);
    });
    return;
  }
  script.textContent = source.textContent || '';
  parent.appendChild(script);
};

const mountPage = async (html) => {
  const parsed = new DOMParser().parseFromString(html, 'text/html');
  if (!parsed?.documentElement || !parsed.head || !parsed.body) throw new Error('page_markup_invalid');

  copyAttributes(document.documentElement, parsed.documentElement);
  if (parsed.title) document.title = parsed.title;

  const headScripts = [...parsed.head.querySelectorAll('script')];
  const bodyScripts = [...parsed.body.querySelectorAll('script')];
  for (const script of [...headScripts, ...bodyScripts]) script.remove();
  document.head.replaceChildren(...parsed.head.childNodes);
  copyAttributes(document.body, parsed.body);
  document.body.replaceChildren(...parsed.body.childNodes);

  for (const script of headScripts) await executeScript(script, document.head);
  for (const script of bodyScripts) await executeScript(script, document.body);
};

const showLoadError = (text) => {
  const message = document.createElement('main');
  message.id = 'mantou-plugin-page';
  message.setAttribute('aria-live', 'polite');
  if (!document.head.querySelector('link[href="./loading.css"]')) {
    const style = document.createElement('link');
    style.rel = 'stylesheet';
    style.href = './loading.css';
    document.head.appendChild(style);
  }
  message.textContent = text;
  document.body.replaceChildren(message);
};

if (!bridge) {
  showLoadError('当前 AstrBot 版本未提供插件页 Bridge，请升级 AstrBot 后重试。');
} else {
  try {
    const context = await bridge.ready();
    window.__MANTOU_PLUGIN_BRIDGE__ = bridge;
    // 插件页运行在隔离 iframe 中，location.origin 可能是 "null"；
    // 从页面自身 URL 解析服务 origin，供旧控制台模板的同源 URL 构造使用。
    window.__MANTOU_PAGE_ORIGIN__ = new URL(location.href).origin;
    window.__MANTOU_HOST_THEME__ = context?.isDark === true ? 'dark' : 'light';
    // 优先请求页面。主题读取慢时先跟随宿主，迟到的偏好不能覆盖用户刚做的选择。
    const pageRequest = bridge.apiGet('console/page', acceptsGzip ? {encoding:'gzip'} : {});
    document.documentElement.dataset.theme = window.__MANTOU_HOST_THEME__;
    window.__MANTOU_THEME_PREFERENCE__ = null;
    window.__MANTOU_THEME_OVERRIDE__ = false;
    void bridge.apiGet('console/theme').then((received) => {
      const theme = (received?.data || received)?.theme;
      if (window.__MANTOU_THEME_OVERRIDE__ || (theme !== 'dark' && theme !== 'light')) return;
      window.__MANTOU_THEME_PREFERENCE__ = theme;
      window.__MANTOU_THEME_OVERRIDE__ = true;
      window.dispatchEvent(new Event('mantou-host-theme-change'));
    }).catch(() => {});
    window.__MANTOU_SAVE_THEME__ = async (theme) => {
      if (theme !== 'dark' && theme !== 'light') return false;
      const result = await bridge.apiPost('console/theme', {theme});
      const data = result?.data && typeof result.data === 'object' ? result.data : result;
      return data?.ok === true;
    };
    bridge.onContext?.((next) => {
      window.__MANTOU_HOST_THEME__ = next?.isDark === true ? 'dark' : 'light';
      if (!window.__MANTOU_THEME_OVERRIDE__) {
        window.dispatchEvent(new Event('mantou-host-theme-change'));
      }
    });
    const received = await pageRequest;
    const page = received?.html || received?.gzip_html ? received : received?.data;
    const html = page?.gzip_html ? await window.__MANTOU_GZIP_RESPONSE__(page.gzip_html).text() : page?.html;
    if (typeof html !== 'string' || !html) throw new Error('page_unavailable');
    window.__MANTOU_MEDIA_BASE__ = String(page.media_base || '').replace(/\/$/, '');
    window.__MANTOU_MEDIA_TOKEN__ = String(page.media_token || '');
    if (Array.isArray(page.bot_summary?.profiles)) window.__MANTOU_BOT_SUMMARY__ = page.bot_summary;
    try { await mountPage(html); }
    finally { delete window.__MANTOU_BOT_SUMMARY__; }
  } catch (_) {
    showLoadError('控制台暂时无法加载，请刷新 AstrBot 插件页。');
  }
}
