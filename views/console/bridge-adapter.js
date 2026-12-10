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

  window.fetch = async (input, init = {}) => {
    let url;
    try { url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url, location.href); }
    catch (_) { return nativeFetch(input, init); }
    if (url.origin !== pageOrigin || !url.pathname.startsWith('/api/')) return nativeFetch(input, init);

    const method = String(init.method || (input instanceof Request ? input.method : 'GET') || 'GET').toUpperCase();
    const bodySource = init.body === undefined && input instanceof Request ? input.clone().body : init.body;
    const requestId = newRequestId();
    const query = [...url.searchParams.entries()].map(([key, value]) => [key, value]);
    const envelope = {path:url.pathname, method, query, request_id:requestId};
    const files = [];
    const cleanedUploadIds = new Set();
    let cancellationPromise = Promise.resolve();
    const uncleanedUploadIds = () => files.map((file) => String(file.id || ''))
      .filter((id) => id && !cleanedUploadIds.has(id));
    const sendCancel = (upload_ids) => {
      upload_ids.forEach((id) => cleanedUploadIds.add(id));
      cancellationPromise = bridge.apiPost('console/cancel', {request_id:requestId, upload_ids})
        .catch(() => {});
      return cancellationPromise;
    };
    const cleanupUploaded = async () => {
      const upload_ids = uncleanedUploadIds();
      if (upload_ids.length) await sendCancel(upload_ids);
      else await cancellationPromise;
    };
    const cancel = () => {
      const upload_ids = uncleanedUploadIds();
      void sendCancel(upload_ids);
    };
    init.signal?.addEventListener('abort', cancel, {once:true});
    let dispatchStarted = false;
    try {
      if (init.signal?.aborted) throw new DOMException('The operation was aborted.', 'AbortError');
      if (bodySource instanceof FormData) {
        envelope.body = [];
        for (const [field, value] of bodySource.entries()) {
          if (init.signal?.aborted) throw new DOMException('The operation was aborted.', 'AbortError');
          if (value instanceof Blob) {
            const uploadPromise = Promise.resolve(bridge.upload('console/upload', value));
            let abortUpload;
            const abortPromise = init.signal ? new Promise((_, reject) => {
              abortUpload = () => reject(new DOMException('The operation was aborted.', 'AbortError'));
              init.signal.addEventListener('abort', abortUpload, {once:true});
            }) : null;
            let uploadedValue;
            try {
              const received = abortPromise ? await Promise.race([uploadPromise, abortPromise]) : await uploadPromise;
              uploadedValue = unwrap(received);
            } catch (error) {
              if (init.signal?.aborted) {
                void uploadPromise.then((received) => {
                  const pending = unwrap(received);
                  const uploadId = String(pending?.id || '');
                  if (uploadId) {
                    void sendCancel([uploadId]);
                  }
                }).catch(() => {});
              }
              throw error;
            } finally {
              if (abortUpload) init.signal?.removeEventListener('abort', abortUpload);
            }
            const uploadId = String(uploadedValue?.id || '');
            if (!uploadId) throw new TypeError('upload_failed');
            files.push({field, id:uploadId});
            if (init.signal?.aborted) {
              await cleanupUploaded();
              throw new DOMException('The operation was aborted.', 'AbortError');
            }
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

      if (init.signal?.aborted) throw new DOMException('The operation was aborted.', 'AbortError');
      dispatchStarted = true;
      const received = unwrap(await bridge.apiPost('console/dispatch', envelope));
      return asResponse(received?.http_status, received?.body);
    } catch (error) {
      if (init.signal?.aborted || error?.name === 'AbortError') {
        if (!dispatchStarted) await cleanupUploaded();
        else cancel();
        throw new DOMException('The operation was aborted.', 'AbortError');
      }
      if (!dispatchStarted) await cleanupUploaded();
      return asResponse(503, {ok:false, error:'服务暂不可用'});
    } finally {
      init.signal?.removeEventListener('abort', cancel);
    }
  };
})();
