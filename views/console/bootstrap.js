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
  const head = parsed.head.cloneNode(true);
  const body = parsed.body.cloneNode(true);
  head.querySelectorAll('script').forEach((script) => script.remove());
  body.querySelectorAll('script').forEach((script) => script.remove());
  document.head.replaceChildren(...[...head.childNodes]);
  copyAttributes(document.body, parsed.body);
  document.body.replaceChildren(...[...body.childNodes]);

  for (const script of [...headScripts, ...bodyScripts]) {
    await executeScript(script, script.parentElement?.tagName === 'HEAD' ? document.head : document.body);
  }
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
    const [themeReceived, received] = await Promise.all([
      bridge.apiGet('console/theme').catch(() => null),
      bridge.apiGet('console/page', acceptsGzip ? {encoding:'gzip'} : {}),
    ]);
    const themeData = themeReceived?.data && typeof themeReceived.data === 'object'
      ? themeReceived.data
      : themeReceived;
    const themePreference = themeData?.theme === 'dark' || themeData?.theme === 'light'
      ? themeData.theme
      : null;
    document.documentElement.dataset.theme = themePreference || window.__MANTOU_HOST_THEME__;
    window.__MANTOU_THEME_PREFERENCE__ = themePreference;
    window.__MANTOU_THEME_OVERRIDE__ = Boolean(themePreference);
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
    const page = received?.html || received?.gzip_html ? received : received?.data;
    const html = page?.gzip_html ? await window.__MANTOU_GZIP_RESPONSE__(page.gzip_html).text() : page?.html;
    if (typeof html !== 'string' || !html) throw new Error('page_unavailable');
    window.__MANTOU_MEDIA_BASE__ = String(page.media_base || '').replace(/\/$/, '');
    window.__MANTOU_MEDIA_TOKEN__ = String(page.media_token || '');
    await mountPage(html);
  } catch (_) {
    showLoadError('控制台暂时无法加载，请刷新 AstrBot 插件页。');
  }
}
