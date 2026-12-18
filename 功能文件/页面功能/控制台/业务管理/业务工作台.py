"""机器人、小说服务与网盘配置的控制台页面。"""

from ..知乎账号页面 import 知乎账号页签, 知乎账号分区
from ..起点账号页面 import 起点账号页签, 起点账号分区

业务页面 = """
        <section id="page-bot" class="page-view studio-service-page" data-page="bot" hidden>
          <div class="studio-bot-workspace is-archive">
              <header id="overview" class="studio-bot-identity" aria-label="机器人档案">
                <div class="studio-bot-badge">
                  <div class="bot-avatar" data-bot-avatar><span class="avatar-face">•ᴗ•</span></div>
                  <div class="studio-bot-copy">
                    <h2 data-bot-name>馒头助手</h2>
                    <span class="bot-profile-status" data-bot-status>状态未知</span>
                  </div>
                </div>
                <dl class="studio-bot-facts"><dt>QQ 号</dt><dd data-bot-id>由适配器提供</dd></dl>
              </header>

            <section id="config" class="studio-bot-panel" aria-labelledby="archive-title">
              <div class="album-heading"><h2 id="archive-title">基础设置</h2><span id="archive-time"></span></div>
              <div id="basic-config-editor" class="config-editor"><div class="empty">正在读取配置…</div></div>
            </section>
            <div class="studio-bot-index">
              <div class="album-heading"><h2>平台账号</h2></div>
              <nav class="studio-bot-tabs" aria-label="机器人与账号分区">
                <button id="bot-tab-basic" title="返回档案" aria-label="返回档案" type="button" aria-current="page" aria-controls="config">
                  <span aria-hidden="true">‹</span>返回档案
                </button>
                <button id="bot-tab-qq" title="QQ 阅读" aria-label="QQ 阅读" type="button" aria-current="false" aria-controls="bot-panel-qq">
                  <span aria-hidden="true" class="shelf-icon shelf-qq"></span>QQ 阅读
                </button>
                <button id="bot-tab-jinjiang" title="晋江" aria-label="晋江" type="button" aria-current="false" aria-controls="bot-panel-jinjiang">
                  <span aria-hidden="true" class="shelf-icon shelf-jinjiang"></span>晋江
                </button>
                <button id="bot-tab-zlibrary" title="ZLibrary" aria-label="ZLibrary" type="button" aria-current="false" aria-controls="bot-panel-zlibrary">
                  <span aria-hidden="true" class="shelf-icon shelf-zlibrary"></span>ZLibrary
                </button>
""" + 起点账号页签 + 知乎账号页签 + """              <button id="bot-tab-stv" title="STV" aria-label="STV" type="button" aria-current="false" aria-controls="bot-panel-stv">
                  <span aria-hidden="true" class="shelf-icon shelf-stv"></span>STV
                </button>
              </nav>
            </div>
            <section id="bot-panel-qq" class="studio-bot-panel" role="region" aria-labelledby="bot-tab-qq" tabindex="0" hidden>
              <section class="studio-account-section" aria-labelledby="qq-reader-section-title">
                <header class="studio-service-head account-cover">
                  <div><h2 id="qq-reader-section-title">QQ 阅读账号</h2>
                    <button class="library-setup" id="reader-api-open" type="button" aria-controls="reader-api-dialog" aria-haspopup="dialog">
                      <span class="treasure key" aria-hidden="true"></span>开放接口<span id="reader-api-status"></span>
                    </button>
                  </div>
                </header>
                <div id="qq-auth-editor" class="studio-panel-body"><div class="empty">正在读取登录态…</div></div>
              </section>
              <dialog id="reader-api-dialog" aria-labelledby="reader-api-title">
                <header class="reader-api-cover">
                  <span class="treasure key" aria-hidden="true"></span>
                  <div><h3 id="reader-api-title">QQ 阅读开放接口</h3><p>服务共用 · 设置对所有机器人生效</p></div>
                  <button id="reader-api-close" type="button" class="qq-reader-modal-close" aria-label="关闭开放接口设置">×</button>
                </header>
                <div id="qq-reader-api-config-editor" class="config-editor"></div>
              </dialog>
            </section>

            <section id="bot-panel-jinjiang" class="studio-bot-panel" role="region" aria-labelledby="bot-tab-jinjiang" tabindex="0" hidden>
              <header class="studio-service-head account-cover">
                <div><h2>晋江账号</h2><p>管理读者账号，点击账号可查看详情或切换。</p></div>
              </header>
              <div id="jinjiang-auth-editor" class="studio-panel-body"><div class="empty">选择晋江分区后读取账号…</div></div>
            </section>

            <section id="bot-panel-zlibrary" class="studio-bot-panel" role="region" aria-labelledby="bot-tab-zlibrary" tabindex="0" hidden>
              <div id="zlibrary-account-editor" class="studio-panel-body"><div class="empty">正在读取账号…</div></div>
            </section>
""" + 起点账号分区 + 知乎账号分区 + """            <section id="bot-panel-stv" class="studio-bot-panel" role="region" aria-labelledby="bot-tab-stv" tabindex="0" hidden>
              <header class="studio-service-head account-cover">
                <div><h2>STV 账号</h2><p>Sáng Tác Việt · 所有机器人共用一个账号。</p></div>
              </header>
              <div class="studio-panel-body">
                <div class="qq-reader-toolbar">
                  <p id="stv-summary" role="status" aria-live="polite">选择 STV 分区后读取账号…</p>
                  <div class="stv-page-actions"><button id="stv-refresh" class="outline-button" type="button">刷新资料</button><button id="stv-add" class="outline-button" type="button">登录账号</button></div>
                </div>
                <div id="stv-accounts" class="stv-accounts"></div>
              </div>
              <dialog id="stv-account-dialog" class="qq-reader-modal reader-dialog stv-modal" aria-labelledby="stv-modal-title" aria-modal="true" tabindex="-1">
                <header class="qq-reader-modal-head">
                  <div class="stv-modal-heading"><h3 id="stv-modal-title">STV 账号</h3><p id="stv-modal-subtitle"></p></div>
                  <button id="stv-modal-close" class="qq-reader-modal-close" type="button" aria-label="关闭 STV 账号弹窗"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="m6 6 12 12M18 6 6 18"/></svg></button>
                </header>
                <div class="qq-reader-modal-body stv-modal-body">
                  <section id="stv-login-panel" hidden>
                    <form id="stv-login-form" class="config-editor" autocomplete="off">
                      <div class="config-field"><label for="stv-username">用户名</label><input id="stv-username" type="text" maxlength="128" autocomplete="off" required></div>
                      <div class="config-field"><label for="stv-password">密码</label><input id="stv-password" type="password" maxlength="4096" autocomplete="new-password" required></div>
                      <div class="config-field"><label for="stv-repeat-password">确认密码（仅注册时填写）</label><input id="stv-repeat-password" type="password" maxlength="4096" autocomplete="new-password"></div>
                      <div class="config-actions"><button id="stv-login" class="outline-button" type="submit">登录</button><button id="stv-register" class="outline-button" type="button">注册</button></div>
                    </form>
                  </section>
                  <section id="stv-detail-panel" hidden>
                    <div id="stv-detail-tabs" class="stv-detail-tabs" role="tablist" aria-label="STV 账号详情">
                      <button id="stv-tab-profile" type="button" role="tab" data-stv-tab="profile" aria-controls="stv-panel-profile" aria-selected="true">个人页</button>
                      <button id="stv-tab-inventory" type="button" role="tab" data-stv-tab="inventory" aria-controls="stv-panel-inventory" aria-selected="false" tabindex="-1">背包</button>
                      <button id="stv-tab-reading" type="button" role="tab" data-stv-tab="reading" aria-controls="stv-panel-reading" aria-selected="false" tabindex="-1">阅读</button>
                    </div>
                    <section id="stv-panel-profile" class="stv-detail-pane" role="tabpanel" aria-labelledby="stv-tab-profile" tabindex="0">
                      <div id="stv-profile-result" class="stv-section-result" aria-live="polite"></div>
                      <div class="config-actions"><button id="stv-cultivation" class="outline-button" type="button" disabled>查询修为</button><button id="stv-breakthrough" class="outline-button" type="button" disabled>突破</button><button id="stv-delete" class="outline-button stv-logout" type="button">退出账号</button></div>
                    </section>
                    <section id="stv-panel-inventory" class="stv-detail-pane" role="tabpanel" aria-labelledby="stv-tab-inventory" tabindex="0" hidden>
                      <div class="config-actions"><span class="stv-inventory-help">点击物品查看详情</span><button id="stv-inventory" class="outline-button" type="button" disabled>查询背包</button></div>
                      <div id="stv-inventory-result" class="stv-section-result" aria-live="polite"></div>
                    </section>
                    <section id="stv-panel-reading" class="stv-detail-pane" role="tabpanel" aria-labelledby="stv-tab-reading" tabindex="0" hidden>
                      <div class="stv-reading-status"><span class="book-pet pet-0" aria-hidden="true"></span><div><span>阅读状态</span><strong id="stv-reading-state">未读取</strong></div><div><span>最近活动</span><strong id="stv-reading-time">—</strong></div></div>
                      <div class="stv-reading-controls">
                        <div class="stv-switch-row"><span id="stv-online-label">挂时长</span><button id="stv-online" class="switch" type="button" aria-labelledby="stv-online-label" aria-pressed="false" disabled><span></span></button></div>
                        <div class="stv-switch-row"><span id="stv-rewards-label">领取奖励</span><button id="stv-rewards" class="switch" type="button" aria-labelledby="stv-rewards-label" aria-pressed="false" disabled><span></span></button></div>
                      </div>
                      <section class="stv-log-section" aria-labelledby="stv-logs-title"><h4 id="stv-logs-title">领取奖励日志</h4><ol id="stv-reward-logs" class="stv-reward-logs" aria-live="polite"><li class="stv-log-empty">暂无领取记录</li></ol></section>
                    </section>
                  </section>
                  <div id="stv-result" class="config-message" role="status" aria-live="polite"></div>
                </div>
                <div id="stv-item-tooltip" class="stv-item-tooltip" role="tooltip" hidden></div>
                <dialog id="stv-item-dialog" class="qq-reader-modal stv-item-dialog" aria-labelledby="stv-item-title" aria-modal="true" tabindex="-1">
                  <header class="qq-reader-modal-head">
                    <h3 id="stv-item-title">物品详情</h3>
                    <button id="stv-item-close" class="qq-reader-modal-close" type="button" aria-label="关闭物品详情"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="m6 6 12 12M18 6 6 18"/></svg></button>
                  </header>
                  <div class="qq-reader-modal-body stv-item-dialog-body">
                    <div id="stv-item-result" class="stv-section-result" aria-live="polite"></div>
                    <label id="stv-item-choice" for="stv-item-instance" hidden>选择物品实例
                      <select id="stv-item-instance" class="stv-item-instance"></select>
                    </label>
                    <div id="stv-item-message" class="config-message" role="status" aria-live="polite"></div>
                    <div class="config-actions stv-item-actions"><button id="stv-use" type="button" disabled>使用</button></div>
                  </div>
                </dialog>
              </dialog>
            </section>
          </div>
        </section>

        <section id="page-novels" class="page-view studio-service-page" data-page="novels" hidden>

          <div id="novels" class="studio-novel-grid">
            <header class="novel-masthead">
              <div class="novel-inscription">
                <span class="novel-symbol symbol-b col-3 row-2" aria-hidden="true"></span>
                <div><h2>小说书架</h2><strong id="novel-enabled-count">正在读取平台状态</strong></div>
              </div>
              <div class="studio-novel-control">
                <div><h3>小说总开关</h3><p id="novel-master-label">读取中</p></div>
                <button id="global-switch" class="switch" type="button" aria-label="切换本机器人的小说功能" aria-describedby="novel-master-label novel-enabled-count" disabled><span></span></button>
              </div>
              <button id="legado-open" type="button" aria-haspopup="dialog" aria-controls="legado-dialog">
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">
                  <path d="M12 6Q8 3 2 4v15q6-1 10 2 4-3 10-2V4q-6-1-10 2v15"/><path d="M7 7v6l2-1 2 1V6" fill="currentColor" stroke="none"/>
                </svg>阅读书源<span id="legado-indicator"></span>
              </button>
              <div class="studio-novel-control novel-test">
                <div><h3>管理员测试模式</h3><p id="novel-test-label">读取中</p></div>
                <button id="test-switch" class="switch" type="button" aria-label="切换管理员测试模式" aria-describedby="novel-test-label" disabled><span></span></button>
              </div>
            </header>
            <dialog id="legado-dialog" aria-labelledby="legado-title">
              <header class="legado-cover">
                <div><span>LEGADO</span><h2 id="legado-title">阅读书源</h2></div>
                <button id="legado-close" type="button" aria-label="关闭阅读书源">×</button>
              </header>
              <div id="legado-editor"><div class="empty">正在读取书源设置…</div></div>
            </dialog>
            <section class="novel-album" aria-label="小说平台">
              <div id="novel-grid" class="novel-grid"><div class="empty">正在读取小说平台…</div></div>
              <footer><span>点按平台切换链接识别和下载</span><span>书耽开关同时控制找书</span></footer>
            </section>
          </div>
        </section>

        <section id="page-pans" class="page-view studio-service-page" data-page="pans" hidden>
          <div id="pans" class="pan-page studio-pan-page">
            <article class="studio-pan-accounts">
              <div class="pan-tabs" role="tablist" aria-label="选择网盘">
                  <button id="pan-tab-UC" class="pan-tab" type="button" role="tab" data-pan-tab="UC" aria-controls="pan-card-UC" aria-selected="false"><span class="treasure uc" aria-hidden="true"></span><span class="pan-tab-copy"><span>UC 网盘</span><small data-pan-tab-meta="UC">读取中</small></span></button>
                  <button id="pan-tab-夸克" class="pan-tab" type="button" role="tab" data-pan-tab="夸克" aria-controls="pan-card-夸克" aria-selected="false"><span class="treasure quark" aria-hidden="true"></span><span class="pan-tab-copy"><span>夸克网盘</span><small data-pan-tab-meta="夸克">读取中</small></span></button>
                  <button id="pan-tab-百度" class="pan-tab" type="button" role="tab" data-pan-tab="百度" aria-controls="pan-card-百度" aria-selected="false"><span class="treasure baidu" aria-hidden="true"></span><span class="pan-tab-copy"><span>百度网盘</span><small data-pan-tab-meta="百度">读取中</small></span></button>
              </div>
              <div id="pan-grid" class="pan-grid"><div class="empty">正在读取网盘状态…</div></div>
            </article>
          </div>
        </section>
"""
