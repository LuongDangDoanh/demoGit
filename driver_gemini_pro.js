// Injected into the gemini.google.com tab. Requires window.__recv (receiver window opened by a user click) and window.__jobs.
(() => {
  if (window.__drv && window.__drv.running && !window.__drv.stop) return 'already running';
  const D = window.__drv = { running: true, stop: false, log: [], ok: 0, fail: 0, cur: null };
  const tsleep = ms => new Promise(r => setTimeout(r, ms));
  const sleep = async ms => { while (ms > 0) { const m = Math.min(ms, 50000); const r = await get('/sleep?ms=' + Math.round(m)); if (!r.ok) await tsleep(m); ms -= m; } };
  let reqN = 0; const pending = {};
  window.addEventListener('message', e => { const d = e.data; if (d && d.resp && pending[d.resp]) { pending[d.resp](d); delete pending[d.resp]; } if (d && d.ack && pending['ack:' + d.ack]) { pending['ack:' + d.ack](d); delete pending['ack:' + d.ack]; } });
  const get = url => new Promise(res => { const id = 'g' + Date.now() + '_' + (++reqN); pending[id] = res; window.__recv.postMessage({ req: id, url }, '*'); setTimeout(() => res({ ok: false }), 90000); });
  const save = (name, blob) => new Promise(res => { pending['ack:' + name] = res; window.__recv.postMessage({ name, blob }, '*'); setTimeout(() => res({ timeout: true }), 30000); });
  const log = s => { s = new Date().toISOString().slice(11, 19) + ' [pro] ' + s; D.log.push(s); if (D.log.length > 200) D.log.shift(); window.__recv.postMessage({ log: s }, '*'); };
  const waitFor = async (fn, ms, step = 500) => { const t = Date.now(); while (Date.now() - t < ms) { const v = fn(); if (v) return v; await sleep(step); } return null; };
  const vis = sel => [...document.querySelectorAll(sel)].filter(e => e.offsetParent);
  const editor = () => vis('.ql-editor.textarea').pop();
  let seen = new Set();
  const genImgs = () => [...document.querySelectorAll('img')].filter(i => !i.closest('[data-stale]')).filter(i => /AI generated|do AI tạo/i.test(i.alt || '') && i.complete && i.naturalWidth > 500 && !seen.has(i.src));
  const busy = () => vis('button').some(b => /^(Stop|Dừng)/i.test(b.getAttribute('aria-label') || ''));

  const fresh = sel => [...document.querySelectorAll(sel)].filter(e => !e.hasAttribute('data-stale'));
  async function newChat() {
    document.querySelectorAll('user-query,model-response').forEach(e => e.setAttribute('data-stale', '1'));
    const b = vis('a,button,side-nav-action-button').find(e => (e.getAttribute('aria-label') || e.textContent || '').trim() === 'Cuộc trò chuyện mới' || (e.getAttribute('aria-label') || '').trim() === 'New chat');
    if (b) b.click();
    await waitFor(() => /\/app\/?$/.test(location.pathname) && editor(), 20000);
    await sleep(2500);
  }

  async function runJob(job) {
    const ex = await get('/generated/inbox/' + job.id + '.png');
    if (ex.ok) return -1;
    await newChat();
    if (!/\/app\/?$/.test(location.pathname)) throw new Error('new chat failed vis=' + document.visibilityState + ' focus=' + (window.__realHasFocus ? window.__realHasFocus() : document.hasFocus()));
    const r = await get('/' + job.frame);
    if (!r.ok) throw new Error('frame fetch failed');
    seen = new Set([...document.querySelectorAll('img')].map(i => i.src));
    const file = new File([r.blob], job.frame.split('/').pop(), { type: 'image/jpeg' });
    let attached = false;
    const clear = async () => { for (const b of vis('button[aria-label="đóng tệp đính kèm"], button[aria-label="close attachment"]')) { b.click(); await sleep(400); } };
    for (let a = 0; a < 3 && !attached; a++) {
      await clear();
      const ed = editor(); ed.focus();
      try { const q = ed.closest('.ql-container').__quill; const sel = document.getSelection(); const rg = document.createRange(); rg.selectNodeContents(ed); rg.collapse(false); sel.removeAllRanges(); sel.addRange(rg); if (q) { q.focus(); q.setSelection(q.getLength(), 0, 'silent'); q.selection.update('silent'); } } catch (e) { log('sel err ' + e); }
      const dt = new DataTransfer(); dt.items.add(file);
      ed.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
      attached = !!(await waitFor(() => vis('button[aria-label="đóng tệp đính kèm"], button[aria-label="close attachment"]').length === 1 && vis('img.gem-attachment-style-img').some(i => i.complete && i.naturalWidth > 0), 20000));
      if (!attached) { log('attach retry ' + a + ' vis=' + document.visibilityState + ' focus=' + (window.__realHasFocus ? window.__realHasFocus() : document.hasFocus())); await sleep(4000); }
    }
    if (!attached) { await clear(); throw new Error('attach failed vis=' + document.visibilityState + ' focus=' + (window.__realHasFocus ? window.__realHasFocus() : document.hasFocus())); }
    const ok = await waitFor(() => {
      const ed = editor(); if (!ed) return false;
      if (!ed.innerText.includes('anatomically correct') || ed.innerText.length > job.prompt.length + 50) { ed.focus(); document.execCommand('selectAll'); document.execCommand('insertText', false, job.prompt); }
      return ed.innerText.includes('anatomically correct');
    }, 20000, 1500);
    if (!ok) throw new Error('prompt not inserted');
    await sleep(1000);
    const send = await waitFor(() => { const s = vis('button[aria-label="Gửi tin nhắn"], button[aria-label="Send message"]')[0]; return s && s.getAttribute('aria-disabled') !== 'true' && !s.disabled && s; }, 60000);
    if (!send) throw new Error('send never enabled');
    send.click();
    const um = await waitFor(() => fresh('user-query').pop(), 20000);
    if (!um || !um.innerText.includes('CCTV')) throw new Error('sent without prompt');
    const t0 = Date.now(); let lastSrc = null, stableSince = 0;
    await waitFor(() => {
      const g = genImgs(); const b = busy();
      if (g.length) { const src = g[0].src; if (src !== lastSrc) { lastSrc = src; stableSince = Date.now(); } return !b && Date.now() - stableSince > 6000; }
      return !b && Date.now() - t0 > 90000;
    }, 400000, 2000);
    const imgs = genImgs();
    if (!imgs.length) {
      const txt = (fresh('model-response').pop() || {}).innerText || '';
      throw new Error('no image: ' + txt.slice(0, 300).replace(/\s+/g, ' '));
    }
    const im = imgs[0];
    const c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight;
    c.getContext('2d').drawImage(im, 0, 0);
    const blob = await new Promise(res => c.toBlob(res, 'image/png'));
    const a = await save(job.id + '.png', blob);
    if (!a || a.timeout) throw new Error('save timeout');
    return Date.now() - t0;
  }

  D.start = async (jobs, skip) => {
    skip = new Set(skip || []);
    const todo = jobs.filter(j => !skip.has(j.id)); if (D.reverse) todo.reverse();
    log('start ' + todo.length + ' jobs');
    let consecFail = 0;
    for (let i = 0; i < todo.length && !D.stop; i++) {
      const job = todo[i]; D.cur = job.id;
      try {
        const ms = await runJob(job); if (ms < 0) { log('skip existing ' + job.id); continue; } D.ok++; consecFail = 0;
        log('OK ' + job.id + ' ' + Math.round(ms / 1000) + 's [' + D.ok + '/' + todo.length + ']');
      } catch (err) {
        D.fail++; consecFail++;
        const m = String(err.message || err);
        log('FAIL ' + job.id + ' ' + m);
        if (/limit|too many|quota|reached|try again later|tomorrow|can't (create|generate) more|giới hạn|hạn mức|thử lại sau/i.test(m)) { log('rate-limit pause 30min'); await sleep(30 * 60000); i--; continue; }
        if (consecFail >= 5) { log('5 consecutive failures, pausing 10min'); await sleep(10 * 60000); consecFail = 0; }
      }
      await sleep(4000 + Math.random() * 4000);
    }
    D.running = false; log('driver finished ok=' + D.ok + ' fail=' + D.fail);
  };
  return 'driver loaded';
})();
