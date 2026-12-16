"""配置入口、账号说明和业务工作台的页面内导航。"""

业务脚本 = """


    // 入口只呈现摘要。表单在打开时创建，关闭即销毁，避免把另一个分区的草稿一同提交。
    function renderRobotArchive(node, fields, editable, renderField, renderLogin, bind, escapeText, clear) {
      const pending = new Map(fields.map((field) => [field.key, field]));
      const fieldValue = (key) => {
        const field = pending.get(key);
        return !field || field.secret ? '' : String(field.value ?? '').trim();
      };
      const admins = pending.get('group_file_cleanup_admin_qq')?.value;
      const width = fieldValue('welcome_tutorial_image_width');
      const token = pending.get('image_host_token')?.configured;
      const host = fieldValue('help_web_host');
      const port = fieldValue('help_web_port');
      const endpoint = [host.includes(':') && !host.startsWith('[') ? `[${host}]` : host, port].filter(Boolean).join(':');
      const specs = [
        ['admins','管理员名单','treasure crown', ['group_file_cleanup_admin_qq'], `${Array.isArray(admins) ? admins.length : 0} 位管理员`, '添加或移除当前机器人的管理员。'],
        ['media','图床与教程','treasure photo', ['image_host_token','welcome_tutorial_image_width'], [token ? '已配置' : '未配置', width && width + ' px'].filter(Boolean).join(' · '), '设置图片上传凭据与使用教程的图片宽度。'],
        ['dream','少年梦','shelf-icon shelf-dream', ['shaoniandream_session'], pending.get('shaoniandream_session')?.configured ? '已保存会话' : '未保存会话', '使用手机号登录或导入已有会话。'],
        ['api','网页与 API','treasure globe', ['help_web_domain','help_web_host','help_web_port'], endpoint || '未设置监听地址', '设置资源访问地址和服务监听端口，所有机器人共用。'],
        ['auth','控制台登录','treasure key', ['help_web_admin_username','help_web_admin_password'], fieldValue('help_web_admin_username') || '未设置登录账号', '本服务的所有机器人共用这组控制台登录信息。']
      ];
      const entries = specs.map(([id,title,icon,keys,summary,description]) => {
        const items = keys.map((key) => pending.get(key)).filter(Boolean);
        keys.forEach((key) => pending.delete(key));
        return {id,title,icon,summary,description,items};
      }).filter((entry) => entry.items.length);
      if (pending.size) entries.push({id:'other',title:'其他设置',icon:'shelf-icon shelf-basic',summary:'查看配置',description:'请按各字段的适用范围修改。',items:[...pending.values()]});
      node.innerHTML = entries.map(({id,title,icon,summary}) => `
        <button type="button" class="archive-entry entry-${id}" data-settings-open="${id}" aria-haspopup="dialog">
          <span class="${icon}" aria-hidden="true"></span>
          <span class="entry-copy"><strong>${title}</strong><small title="${escapeText(summary)}">${escapeText(summary)}</small></span>
          <span class="entry-arrow" aria-hidden="true"></span>
        </button>`).join('');
      const labels = {
        help_web_domain:'公开资源 / API 地址', help_web_host:'API 监听地址', help_web_port:'端口',
        help_web_admin_username:'登录账号', help_web_admin_password:'登录密码'
      };
      for (const entry of entries) {
        const {id,title,icon,description,items} = entry;
        const trigger = node.querySelector(`[data-settings-open="${id}"]`);
        trigger.addEventListener('click', () => {
          if (!node.isConnected || node.querySelector('dialog[open]')) return;
          const scope = items.every((item) => item.scope === 'shared') ? '服务共用' : '当前机器人';
          const dialog = document.createElement('dialog');
          dialog.id = 'robot-settings-dialog';
          dialog.className = `qq-reader-modal settings-dialog form-${id}`;
          dialog.setAttribute('aria-labelledby','robot-settings-title');
          dialog.setAttribute('aria-describedby','robot-settings-note');
          const controls = items.map((item) => {
            const field = {...item, scope:id === 'other' ? item.scope : '', label:labels[item.key] || item.label};
            if (field.key === 'image_host_token') field.placeholder = item.configured ? '填写新 Token 可替换' : '输入 imgbed_ 开头的 Token';
            if (field.key === 'help_web_domain') field.placeholder = '输入公开访问地址';
            return renderField(field);
          }).join('');
          dialog.innerHTML = `
            <header class="settings-dialog-head">
              <span class="${icon}" aria-hidden="true"></span>
              <div><small>${id === 'other' ? '基础设置' : scope}</small><h3 id="robot-settings-title">${title}</h3></div>
              <button type="button" class="qq-reader-modal-close" aria-label="关闭设置" data-settings-close>×</button>
            </header>
            <div class="qq-reader-modal-body">
              <p id="robot-settings-note">${description}</p>
              ${id === 'dream' ? renderLogin(editable,items[0].configured) : ''}
              <div class="config-fields">${controls}</div>
              <div class="config-actions settings-commit">
                <span class="config-message" data-config-message role="status" aria-live="polite"></span>
                <button class="outline-button" type="button" data-settings-close>取消</button>
                <button class="primary-button" type="button" data-config-save ${editable ? '' : 'disabled'}>${id === 'dream' ? '保存导入会话' : '保存配置'}</button>
              </div>
            </div>`;
          node.appendChild(dialog);
          bind(dialog);
          const close = () => {
            if (!dialog.isConnected) return;
            clear(dialog);
            dialog.close();
            dialog.remove();
            trigger.setAttribute('aria-expanded','false');
            if (trigger.isConnected) trigger.focus({preventScroll:true});
          };
          dialog.querySelectorAll('[data-settings-close]').forEach((button) => button.addEventListener('click', close));
          dialog.addEventListener('close', close, {once:true});
          trigger.setAttribute('aria-expanded','true');
          dialog.showModal();
        });
      }
    }

    // 只在确认无账号时显示操作说明。加载、错误和已有账号仍显示各平台的实时状态。
    function accountGuide(platform) {
      const paths = {
        scan:'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM20 14v2m-6 4h2m4 0h-1',
        phone:'M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zm3 16h4',
        key:'M16 3a5 5 0 1 1-1 10l-3 3H9v3H6v2H3v-5l8-8a5 5 0 0 1 5-5zm1 4v1',
        book:'M12 6v14M3 5c4-1 6 0 9 2 3-2 5-3 9-2v13c-4-1-6 0-9 2-3-2-5-3-9-2z',
        user:'M17 8a5 5 0 1 1-10 0 5 5 0 0 1 10 0zM3 21a9 7 0 0 1 18 0'
      };
      const choices = {
        qq:[['scan','扫码登录','使用 QQ、微信或 QQ 阅读扫码确认。'],['phone','手机或阅文账号','可使用短信验证码或账号密码登录。'],['key','Cookie 登录','已有登录凭据时可手动填写。']],
        jinjiang:[['scan','App 扫码','在晋江小说阅读 App 内扫码并确认登录。'],['key','手动添加','已有登录信息时，选择手动添加并填写账号凭据。']],
        qidian:[['scan','扫码或 Cookie','使用起点 App 扫码，或手动填写 Cookie。'],['phone','登录设备','可填 36 位 qimei，Cookie 登录时留空优先沿用其中的设备。']],
        zhihu:[['phone','短信验证码','填写手机号，获取验证码后登录。'],['key','账号密码','在登录窗口切换至密码登录，按提示完成验证。']],
        stv:[['user','账号登录或注册','使用用户名和密码登录，注册时还需要再次确认密码。'],['book','个人页与阅读','登录后点击账号查看修为、背包、阅读状态和奖励记录。']]
      };
      return `<div class="account-guide">${choices[platform].map(([icon,title,note]) =>
        `<div><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[icon]}"/></svg>
          <div><strong>${title}</strong><p>${note}</p></div></div>`).join('')}</div>`;
    }


    (() => {
      const layout = document.querySelector('.studio-bot-workspace');
      const nav = layout.querySelector('.studio-bot-tabs');
      const buttons = [...nav.querySelectorAll('button[aria-controls]')];
      const panels = buttons.map((button) => document.getElementById(button.getAttribute('aria-controls')));
      const select = (index) => {
        const previous = buttons.find((item) => item.getAttribute('aria-current') === 'page');
        if (buttons[index] === previous) return;
        layout.classList.toggle('is-archive', index === 0);
        buttons.forEach((button,i) => {
          button.setAttribute('aria-current', i === index ? 'page' : 'false');
          panels[i].hidden = i !== index;
        });
        const main = layout.closest('.main');
        if (index === 0) {
          previous?.focus({preventScroll:true});
          previous?.scrollIntoView({block:'nearest'});
        } else {
          if (main) main.scrollTop = 0;
          buttons[index].focus({preventScroll:true});
        }
      };
      buttons.forEach((button, index) => {
        button.addEventListener('click', () => select(index));
        button.addEventListener('keydown', (event) => {
          if (!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'].includes(event.key)) return;
          event.preventDefault();
          const inArchive = layout.classList.contains('is-archive');
          const first = inArchive ? 1 : 0;
          const count = buttons.length - first;
          const columns = inArchive ? getComputedStyle(nav).gridTemplateColumns.split(' ').length : 1;
          const delta = {ArrowLeft:-1, ArrowRight:1, ArrowUp:-columns, ArrowDown:columns}[event.key];
          const target = event.key === 'Home' ? first : event.key === 'End' ? buttons.length-1
            : first + (index-first+count+delta)%count;
          if (inArchive) buttons[target].focus();
          else buttons[target].click();
        });
      });
    })();
"""
