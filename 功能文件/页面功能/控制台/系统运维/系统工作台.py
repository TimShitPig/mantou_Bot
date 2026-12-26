"""运行状态、帮助指令及系统设置的工作台页面。"""

系统页面 = """
        <section id="page-runtime" class="page-view studio-system" data-page="runtime" hidden>
          <header class="sky-title">
            <h2>运行状态</h2>
            <span id="runtime-sampled"></span>
          </header>
          <div class="sky-meters">
            <article class="studio-resource">
              <div class="sky-dial">
                <svg aria-hidden="true" viewBox="0 0 24 24"><rect x="6" y="6" width="12" height="12" rx="3"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3"/></svg>
                <h3>CPU 占用</h3>
                <strong id="runtime-cpu">—</strong>
                <progress id="runtime-cpu-usage" max="100" aria-hidden="true" hidden></progress>
              </div>
            </article>
            <article class="studio-resource">
              <div class="sky-dial">
                <svg aria-hidden="true" viewBox="0 0 24 24"><rect x="3" y="6" width="18" height="11" rx="2"/><path d="M7 9h3v4H7zm7 0h3v4h-3zM7 17v3m5-3v3m5-3v3"/></svg>
                <h3>内存占用</h3>
                <strong data-usage-value>—</strong>
                <progress id="runtime-memory-usage" max="100" aria-hidden="true" hidden></progress>
              </div>
              <span class="sky-capacity" id="runtime-memory">—</span>
            </article>
            <article class="studio-resource">
              <div class="sky-dial">
                <svg aria-hidden="true" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M3 13h18m-5 3h.01m2.5 0h.01"/></svg>
                <h3>磁盘占用</h3>
                <strong data-usage-value>—</strong>
                <progress id="runtime-disk-usage" max="100" aria-hidden="true" hidden></progress>
              </div>
              <span class="sky-capacity" id="runtime-disk">—</span>
            </article>
          </div>
          <div class="sky-readout">
            <dl>
              <div><dt>操作系统</dt><dd id="runtime-os">—</dd></div>
              <div><dt>持续运行</dt><dd id="runtime-runtime">—</dd></div>
              <div><dt>插件版本</dt><dd id="runtime-version">—</dd></div>
            </dl>
            <dl>
              <div><dt>可用分享网盘</dt><dd id="runtime-pan">—</dd></div>
              <div id="runtime-pan-preference-row" hidden><dt>主分享偏好</dt><dd id="runtime-pan-preference"></dd></div>
              <div><dt>数据库</dt><dd><span id="runtime-db">—</span> <a href="?view=settings" data-view="settings">连接设置 <span aria-hidden="true">↗</span></a></dd></div>
            </dl>
          </div>
        </section>

        <section id="page-help" class="page-view studio-system" data-page="help" hidden>
          <header class="notes-heading">
            <h2>QQ 指令手册</h2>
            <p>在群聊或私聊中发送指令。管理操作需要相应的插件或 QQ 群权限。</p>
          </header>
          <div class="notes-board">
            <article class="command-note">
              <header><span class="studio-item-art art-novels" aria-hidden="true"></span><h2>找书与下载</h2><a href="?view=novels" data-view="novels">小说功能 <span aria-hidden="true">↗</span></a></header>
              <dl class="commands">
                <div><dt><code>找关键词</code> <code>找书 关键词</code> <code>找作者 关键词</code></dt><dd>按书名或作者搜索</dd></div>
                <div><dt><code>上一页</code> <code>下一页</code></dt><dd>翻阅搜索结果</dd></div>
                <div><dt><code>1</code> <code>2</code> <code>选一</code></dt><dd>按找书结果编号下载，编号跨页连续</dd></div>
                <div><dt><span>小说平台分享链接、小说分享卡片</span></dt><dd>识别并处理受支持的小说来源</dd></div>
              </dl>
            </article>
            <article class="command-note">
              <header><span class="studio-item-art art-messages" aria-hidden="true"></span><h2>成员与消息管理</h2><a href="?view=messages" data-view="messages">消息记录 <span aria-hidden="true">↗</span></a></header>
              <dl class="commands">
                <div><dt><code>禁言 @成员</code> <code>禁 @成员 1</code></dt><dd>按群聊权限禁言成员</dd></div>
                <div><dt><code>解 @成员</code></dt><dd>解除指定成员的禁言</dd></div>
                <div><dt><code>开启进群欢迎</code> <code>关闭进群欢迎</code> <code>进群欢迎状态</code></dt><dd>插件管理员可设置或查询本群自动欢迎，默认开启</dd></div>
                <div><dt><span>数字撤回、卡片撤回、合并转发撤回</span></dt><dd>按现有撤回规则处理消息</dd></div>
              </dl>
            </article>
            <article class="command-note">
              <header><span class="studio-item-art art-bot" aria-hidden="true"></span><h2>菜单与开关</h2></header>
              <dl class="commands">
                <div><dt><code>帮助</code> <code>状态</code> <code>小说</code></dt><dd>打开帮助、查看运行状态或小说菜单</dd></div>
                <div><dt><code>开小说</code> <code>关小说</code></dt><dd>调整所有机器人的小说总开关</dd></div>
                <div><dt><code>开测试</code> <code>关测试</code></dt><dd>切换管理员测试模式</dd></div>
              </dl>
            </article>
            <article class="command-note">
              <header><span class="studio-item-art art-pans" aria-hidden="true"></span><h2>网盘与登录</h2><a href="?view=pans" data-view="pans">网盘配置 <span aria-hidden="true">↗</span></a></header>
              <dl class="commands">
                <div><dt><code>网盘状态</code></dt><dd>查看网盘配置摘要</dd></div>
                <div><dt><code>换UC</code> <code>换夸克</code> <code>换百度</code></dt><dd>切换所有机器人的默认网盘</dd></div>
                <div><dt><code>夸克登录</code></dt><dd>开启夸克网盘登录流程</dd></div>
              </dl>
            </article>
          </div>
        </section>

        <section id="page-settings" class="page-view studio-system" data-page="settings" hidden>
          <div id="settings" class="db-layout">
            <aside class="db-overview" aria-labelledby="db-heading">
              <header class="db-heading">
                <div class="db-emblem" aria-hidden="true"><span class="treasure db"></span></div>
                <div>
                  <h2 id="db-heading">MySQL 数据库</h2>
                  <div class="studio-db-status">已保存的连接 <strong id="settings-db-status">读取中</strong></div>
                </div>
              </header>
              <dl class="db-snapshot">
                <div><dt>数据库名</dt><dd id="settings-db-name">—</dd></div>
                <div><dt>TLS 策略</dt><dd id="settings-db-tls">—</dd></div>
                <div><dt>连接超时</dt><dd id="settings-db-timeout">—</dd></div>
              </dl>
              <p class="db-scope"><span>机器人共用数据库、账号和设置。</span><span>聊天记录按机器人分开保存。</span></p>
            </aside>
            <div id="database-config-editor" class="config-editor db-workshop"><div class="empty">正在读取数据库配置…</div></div>
          </div>
        </section>
"""
