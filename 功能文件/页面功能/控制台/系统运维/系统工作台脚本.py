"""MySQL 设置清单复用控制台字段，切换分组不重建输入节点。"""

系统脚本 = r"""
    const 更新数据库改动标记 = (input) => {
      const section = input.closest('[data-db-section]');
      if (!section) return;
      const changed = Array.from(section.querySelectorAll('[data-config-field]')).some((field) =>
        field.tagName === 'SELECT' ? !field.selectedOptions[0]?.defaultSelected : field.value !== field.defaultValue);
      section.querySelector('.db-mark').hidden = !changed;
    };

    const 整理数据库连接表单 = (editor) => {
      const group = editor.querySelector('[data-config-category="database_settings"]');
      if (!group) return;
      const sections = document.getElementById('db-sections').content.cloneNode(true);
      const place = (section, key, label, hint = '', placeholder = '') => {
        const input = group.querySelector('[data-config-field="database_' + key + '"]');
        const field = input?.closest('.config-field');
        if (!field) return;
        field.querySelector('label').textContent = label;
        if (placeholder) input.placeholder = placeholder;
        const note = field.querySelector('small');
        if (hint && note) {
          note.id = input.id + '-hint';
          note.textContent = hint;
          input.setAttribute('aria-describedby', note.id);
        } else {
          note?.remove();
        }
        const panel = sections.querySelector('[data-db-section="' + section + '"] .db-inputs');
        panel.append(field);
        if (key === 'port' && note) panel.append(note);
      };
      const savedPassword = Boolean(group.querySelector('#saved-cfg-database_password'));
      place('server', 'host', '服务器地址', '', 'IP 地址或域名');
      place('server', 'port', '端口', '端口留空时使用地址中的端口，默认 3306。', '3306');
      place('server', 'name', '数据库名', '区分大小写，留空同用户名。', '默认与用户名相同');
      place('login', 'user', '用户名', '', 'MySQL 用户名');
      place('login', 'password', '密码', '', savedPassword ? '留空保留已保存的密码' : '');
      place('security', 'ssl_mode', 'TLS 模式', '验证时须匹配服务器地址。');
      place('security', 'connect_timeout', '连接超时（秒）', '可设为 1～60 秒。');
      place('security', 'ssl_ca', 'CA 证书路径', '留空用系统证书，路径须在服务器上可读。');
      group.className = 'db-entries';
      group.replaceChildren(sections);

      const actions = editor.querySelector('.config-actions');
      const feedback = document.createElement('div');
      feedback.className = 'db-feedback';
      const note = document.createElement('span');
      note.textContent = '保存后需重载插件才能生效。';
      feedback.append(actions.querySelector('[data-config-message]'), editor.querySelector('[data-database-test-result]'), note);
      actions.prepend(feedback, actions.querySelector('[data-database-test]'));
    };
"""
