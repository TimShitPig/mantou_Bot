"""整理既有的 MySQL 输入节点，保留原字段、读写权限与测试逻辑。"""

系统脚本 = r"""
    const 整理数据库连接表单 = (editor) => {
      const group = editor.querySelector('[data-config-category="database_settings"]');
      const fields = group?.querySelector('.config-fields');
      if (!fields) return;
      const add = (container, tag, text = '', className = '') => {
        const element = document.createElement(tag);
        if (text) element.textContent = text;
        if (className) element.className = className;
        container.append(element);
        return element;
      };
      const includeField = (container, key, title, hint = '', placeholder = '') => {
        const input = fields.querySelector('[data-config-field="' + key + '"]');
        const element = input?.closest('.config-field');
        if (!element) return;
        element.querySelector('label').textContent = title;
        if (placeholder) input.placeholder = placeholder;
        const note = element.querySelector('small');
        if (note && hint) {
          note.id = input.id + '-hint';
          note.textContent = hint;
          input.setAttribute('aria-describedby', note.id);
        } else {
          note?.remove();
        }
        container.append(element);
      };

      const actions = editor.querySelector('.config-actions');
      const result = editor.querySelector('[data-database-test-result]');
      if (actions && result) {
        const footnote = add(actions, 'div', '', 'db-footnote');
        footnote.append(result);
        add(footnote, 'span', '保存后需重载插件才能生效。');
        actions.prepend(footnote, actions.querySelector('[data-database-test]'));
      }
      group.querySelector(':scope > h3')?.remove();
      fields.classList.add('db-groups');
      const basic = add(fields, 'fieldset');
      add(basic, 'legend', '连接参数');
      const connection = add(basic, 'div', '', 'db-fields');
      const address = add(connection, 'div', '', 'db-pair');
      includeField(address, 'database_host', '服务器地址', '', 'IP 地址或域名');
      includeField(address, 'database_port', '端口', '端口留空时优先使用地址中的端口，默认 3306。', '3306');
      includeField(connection, 'database_name', '数据库名', '库名区分大小写，留空时使用用户名。', '默认与用户名相同');
      includeField(connection, 'database_user', '用户名', '', 'MySQL 用户名');
      const savedPassword = Boolean(fields.querySelector('#saved-cfg-database_password'));
      includeField(connection, 'database_password', '密码', '', savedPassword ? '留空保留已保存的密码' : '');

      const advanced = add(fields, 'details', '', 'studio-db-advanced');
      const title = add(advanced, 'summary');
      add(title, 'span', '高级连接设置');
      add(title, 'small', 'TLS、CA 证书与超时');
      const tls = add(advanced, 'div', '', 'db-fields');
      const security = add(tls, 'div', '', 'db-pair db-security');
      includeField(security, 'database_ssl_mode', 'TLS 模式', '验证证书时，地址须与证书匹配。');
      includeField(security, 'database_connect_timeout', '超时（秒）', '1～60 秒。');
      includeField(tls, 'database_ssl_ca', 'CA 证书路径', '留空使用系统证书，路径需在服务器上可读。');
    };
"""
