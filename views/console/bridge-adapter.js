(() => {
  const bridge = window.__MANTOU_PLUGIN_BRIDGE__ || window.AstrBotPluginView;
  if (!bridge) return;
  window.__MANTOU_PLUGIN_BRIDGE__ = bridge;
  const pageOrigin = window.__MANTOU_PAGE_ORIGIN__ || new URL(location.href).origin;

  const nativeFetch = window.fetch.bind(window);
  const unwrap = (value) => value?.data && typeof value.data === 'object' ? value.data : value;
  const newRequestId = () => {
    if (globalThis.crypto?.randomUUID) return crypto.randomUUID();
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    return [...bytes].map((value) => value.toString(16).padStart(2, '0')).join('');
  };
  const unpack = window.__MANTOU_GZIP_RESPONSE__;
  const asResponse = (status, body) => {
    const code = Number.isInteger(status) && status >= 200 && status <= 599 ? status : 503;
    const payload = JSON.stringify(body ?? {});
    if (code === 204 || code === 205 || code === 304) {
      return new Response(null, {status:code, headers:{'Cache-Control':'no-store'}});
    }
    return new Response(payload, {
      status:code,
      headers:{'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'no-store'},
    });
  };

  const dispatch = async (input, init = {}, decoded = false) => {
    let url;
    try { url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url, location.href); }
    catch (_) { return nativeFetch(input, init); }
    if (url.origin !== pageOrigin || !url.pathname.startsWith('/api/')) return nativeFetch(input, init);

    const signal = init.signal === undefined && input instanceof Request ? input.signal : init.signal;
    const abortError = () => new DOMException('The operation was aborted.', 'AbortError');
    if (signal?.aborted) throw abortError();
    const method = String(init.method || (input instanceof Request ? input.method : 'GET') || 'GET').toUpperCase();
    const bodySource = init.body === undefined && input instanceof Request ? input.clone().body : init.body;
    const requestId = newRequestId();
    const query = [...url.searchParams.entries()].map(([key, value]) => [key, value]);
    const envelope = {path:url.pathname, method, query, request_id:requestId};
    if (decoded && unpack) envelope.accept_gzip = true;
    const files = [];
    const pendingUploads = new Set();
    let dispatchStarted = false;
    const cancel = async () => {
      if (!dispatchStarted && !pendingUploads.size) return;
      const upload_ids = [...pendingUploads];
      pendingUploads.clear();
      try { await bridge.apiPost('console/cancel', {request_id:requestId, upload_ids}); }
      catch (_) {}
    };
    // Bridge 取消回执可能迟到，前端等待只受当前请求的 signal 控制。
    let onAbort;
    const aborted = signal ? new Promise((resolve) => {
      onAbort = resolve;
      signal.addEventListener('abort', onAbort, {once:true});
    }) : null;
    const wait = (promise) => aborted ? Promise.race([promise, aborted]) : promise;
    try {
      if (bodySource instanceof FormData) {
        envelope.body = [];
        for (const [field, value] of bodySource.entries()) {
          if (signal?.aborted) throw abortError();
          if (value instanceof Blob) {
            const upload = Promise.resolve(bridge.upload('console/upload', value)).then((received) => {
              const id = String(unwrap(received)?.id || '');
              if (!id) throw new TypeError('upload_failed');
              pendingUploads.add(id);
              // 上传在取消之后才返回时，仍需释放刚拿到的临时文件。
              if (signal?.aborted) void cancel();
              else files.push({field, id});
            });
            await wait(upload);
          } else {
            envelope.body.push({name:field, value:String(value)});
          }
        }
        envelope.files = files;
      } else if (bodySource != null && method !== 'GET' && method !== 'HEAD') {
        if (typeof bodySource === 'string') {
          try { envelope.body = JSON.parse(bodySource); }
          catch (_) { envelope.body = bodySource; }
        } else if (bodySource instanceof Blob) {
          throw new TypeError('unsupported_upload');
        } else {
          envelope.body = bodySource;
        }
      }

      if (signal?.aborted) throw abortError();
      dispatchStarted = true;
      const result = await wait(bridge.apiPost('console/dispatch', envelope));
      if (signal?.aborted) throw abortError();
      const received = unwrap(result);
      const status = received?.http_status;
      if (decoded && typeof received?.gzip_body === 'string') {
        const data = await wait(unpack(received.gzip_body).json());
        if (signal?.aborted) throw abortError();
        if (status !== 200) return asResponse(status, data);
        if (received.snapshot_tag) data.snapshot_tag = received.snapshot_tag;
        return {ok:true, status, json:async () => data};
      }
      // 消息快照和历史已由 Bridge 解码。仅内部读取路径可直接消费对象，普通 fetch 仍返回标准 Response。
      if (decoded && status === 200 && received?.body && typeof received.body === 'object') {
        return {ok:true, status, json:async () => received.body};
      }
      return asResponse(status, received?.body);
    } catch (error) {
      // 附件上传失败时尚未提交消息，允许手动重试。调用方主动取消仍按取消处理。
      const uploadFailed = !dispatchStarted && method === 'POST'
        && url.pathname === '/api/message/send' && bodySource instanceof FormData;
      if (signal?.aborted || (error?.name === 'AbortError' && !uploadFailed)) {
        void cancel();
        throw abortError();
      }
      if (!dispatchStarted) {
        await wait(cancel());
        if (signal?.aborted) throw abortError();
        if (uploadFailed) return asResponse(503, {ok:false, error:'附件上传失败', outcome_unknown:false});
      }
      return asResponse(503, {ok:false, error:'服务暂不可用'});
    } finally {
      signal?.removeEventListener('abort', onAbort);
    }
  };
  window.fetch = (input, init) => dispatch(input, init);
  window.__MANTOU_MESSAGE_JSON__ = (input, init) => dispatch(input, init, true);
})();
