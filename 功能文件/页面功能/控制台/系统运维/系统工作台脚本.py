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
      if (actions) {
        const note = add(actions, 'p', '测试使用当前填写的参数。保存后，重载插件使新配置生效。', 'db-footnote');
        actions.prepend(note, actions.querySelector('[data-database-test]'));
      }
      group.querySelector(':scope > h3')?.remove();
      fields.classList.add('db-groups');
      const server = add(fields, 'fieldset', '', 'db-server');
      add(server, 'legend', '连接目标');
      const address = add(server, 'div', '', 'config-fields');
      includeField(address, 'database_host', '服务器地址');
      includeField(address, 'database_port', '端口', '留空沿用地址中的端口，默认 3306。');
      includeField(address, 'database_name', '数据库名', '留空使用用户名，区分大小写。', '默认与用户名相同');

      const login = add(fields, 'fieldset', '', 'db-login');
      add(login, 'legend', '登录凭据');
      const credentials = add(login, 'div', '', 'config-fields');
      const savedPassword = Boolean(fields.querySelector('#saved-cfg-database_password'));
      includeField(credentials, 'database_user', '用户名');
      includeField(credentials, 'database_password', '密码', '', savedPassword ? '留空保留已保存的密码' : '');

      const advanced = add(fields, 'details', '', 'studio-db-advanced');
      const title = add(advanced, 'summary');
      add(title, 'span', '高级连接设置');
      add(title, 'small', 'TLS、CA 证书与超时');
      const tls = add(advanced, 'div', '', 'config-fields');
      includeField(tls, 'database_ssl_mode', '加密方式（TLS）', '验证证书时，地址须与证书匹配。');
      includeField(tls, 'database_connect_timeout', '连接超时（秒）', '可设为 1～60 秒。');
      includeField(tls, 'database_ssl_ca', 'CA 证书路径', '留空使用系统证书。自定义证书须允许服务器读取。');
    };
"""
