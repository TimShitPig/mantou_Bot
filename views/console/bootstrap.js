const bridge = window.AstrBotPluginView;
const mount = document.getElementById('mantou-plugin-page');

if (!bridge) {
  mount.textContent = '当前 AstrBot 版本未提供插件页 Bridge，请升级 AstrBot 后重试。';
} else {
  try {
    const context = await bridge.ready();
    window.__MANTOU_PLUGIN_BRIDGE__ = bridge;
    // 插件页运行在隔离 iframe 中，location.origin 可能是 "null"；
    // 从页面自身 URL 解析服务 origin，供旧控制台模板的同源 URL 构造使用。
    window.__MANTOU_PAGE_ORIGIN__ = new URL(location.href).origin;
    window.__MANTOU_HOST_THEME__ = context?.isDark === true ? 'dark' : 'light';
    const themeReceived = await bridge.apiGet('console/theme').catch(() => null);
    const themeData = themeReceived?.data && typeof themeReceived.data === 'object'
      ? themeReceived.data
      : themeReceived;
    const themePreference = themeData?.theme === 'dark' || themeData?.theme === 'light'
      ? themeData.theme
      : null;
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
    const received = await bridge.apiGet('console/page');
    const page = received?.html ? received : received?.data;
    if (!page || typeof page.html !== 'string' || !page.html) throw new Error('page_unavailable');
    window.__MANTOU_MEDIA_BASE__ = String(page.media_base || '').replace(/\/$/, '');
    window.__MANTOU_MEDIA_TOKEN__ = String(page.media_token || '');
    document.open();
    document.write(page.html);
    document.close();
  } catch (_) {
    mount.textContent = '控制台暂时无法加载，请刷新 AstrBot 插件页。';
  }
}
