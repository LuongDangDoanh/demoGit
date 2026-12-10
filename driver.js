// Injected into the chatgpt.com tab. Requires window.__recv (receiver window opened by a user click).
(() => {
  if (window.__drv && window.__drv.running && !window.__drv.stop) return 'already running';
  const D = window.__drv = { running: true, stop: false, log: [], ok: 0, fail: 0, cur: null };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  let reqN = 0; const pending = {};
  window.addEventListener('message', e => { const d = e.data; if (d && d.resp && pending[d.resp]) { pending[d.resp](d); delete pending[d.resp]; } if (d && d.ack && pending['ack:' + d.ack]) { pending['ack:' + d.ack](d); delete pending['ack:' + d.ack]; } });
  const get = url => new Promise(res => { const id = 'w' + Date.now() + '_' + (++reqN); pending[id] = res; window.__recv.postMessage({ req: id, url }, '*'); });
  const save = (name, blob) => new Promise(res => { pending['ack:' + name] = res; window.__recv.postMessage({ name, blob }, '*'); setTimeout(() => res({ timeout: true }), 30000); });
  const log = s => { s = new Date().toISOString().slice(11, 19) + ' ' + s; D.log.push(s); if (D.log.length > 200) D.log.shift(); window.__recv.postMessage({ log: s }, '*'); };
  const waitFor = async (fn, ms, step = 500) => { const t = Date.now(); while (Date.now() - t < ms) { const v = fn(); if (v) return v; await sleep(step); } return null; };
  let seen = new Set();
  const genImgs = () => [...document.querySelectorAll('main img')].filter(i => (i.alt || '').startsWith('Generated image') && i.complete && i.naturalWidth > 500 && i.offsetParent && !seen.has(i.src));
  const busy = () => !!(document.querySelector('[data-testid="stop-button"]') || [...document.querySelectorAll('button[aria-label^="Stop"]')].find(b => b.offsetParent));

  async function newChat() {
    const b = [...document.querySelectorAll('a,button')].find(e => (e.textContent || '').trim() === 'New chat' && e.offsetParent);
    if (b) b.click(); else location.assign('/');
    await waitFor(() => !document.querySelector('[data-message-author-role]') && document.querySelector('[contenteditable=true]'), 15000);
    await sleep(2500);
  }

  async function runJob(job) {
    await newChat();
    const r = await get('/' + job.frame);
    if (!r.ok) throw new Error('frame fetch failed');
    const file = new File([r.blob], job.frame.split('/').pop(), { type: 'image/jpeg' });
    seen = new Set([...document.querySelectorAll('img')].map(i => i.src));
    const clearComposer = async () => {
      for (const b of [...document.querySelectorAll('button')].filter(b => /^Remove /.test(b.getAttribute('aria-label') || '') && b.offsetParent)) { b.click(); await sleep(400); }
    };
    let attached = false;
    for (let attempt = 0; attempt < 3 && !attached; attempt++) {
      await clearComposer();
      const ins = [...document.querySelectorAll('input[type=file]')].filter(i => i.accept === 'image/*' && i.multiple);
      const input = ins[ins.length - 1];
      const dt = new DataTransfer(); dt.items.add(file); input.files = dt.files;
      input.dispatchEvent(new Event('change', { bubbles: true }));
      const st = await waitFor(() => {
        if (/Upload failed/.test(document.querySelector('form')?.innerText || document.body.innerText)) return 'failed';
        const n = [...document.querySelectorAll('button')].filter(b => /^Remove /.test(b.getAttribute('aria-label') || '') && b.offsetParent).length;
        return n === 1 ? 'ok' : null;
      }, 20000);
      if (st === 'ok') attached = true; else { log('upload ' + (st || 'timeout') + ', retry ' + attempt); await sleep(5000 * (attempt + 1)); }
    }
    if (!attached) { await clearComposer(); throw new Error('upload failed 3x'); }
    const ok = await waitFor(() => {
      const ed = [...document.querySelectorAll('[contenteditable=true]')].find(e => e.offsetParent);
      if (!ed) return false;
      if (!ed.innerText.includes('anatomically correct') || ed.innerText.length > job.prompt.length + 50) { ed.focus(); document.execCommand('selectAll'); document.execCommand('insertText', false, job.prompt); }
      return ed.innerText.includes('anatomically correct');
    }, 20000, 1500);
    if (!ok) throw new Error('prompt not inserted');
    await sleep(1000);
    const send = await waitFor(() => { const s = (document.querySelector('[data-testid="send-button"]') || [...document.querySelectorAll('button[aria-label="Send"]')].find(b => b.offsetParent)); return s && !s.disabled && s; }, 60000);
    if (!send) { await clearComposer(); throw new Error('send button never enabled'); }
    await sleep(1500); send.click();
    const um = await waitFor(() => [...document.querySelectorAll('[data-message-author-role="user"]')].pop(), 20000);
    if (um && !um.innerText.includes('CCTV')) throw new Error('sent without prompt');
    const t0 = Date.now(); let lastSrc = null, stableSince = 0;
    await waitFor(() => {
      const g = genImgs(); const b = busy();
      if (g.length) { const src = g[0].src; if (src !== lastSrc) { lastSrc = src; stableSince = Date.now(); } return !b && Date.now() - stableSince > 6000; }
      return !b && Date.now() - t0 > 120000;
    }, 400000, 2000);
    const imgs = genImgs();
    if (!imgs.length) {
      const msgs = [...document.querySelectorAll('[data-message-author-role="assistant"]')];
      const txt = (msgs.pop() || {}).innerText || '';
      throw new Error('no image: ' + txt.slice(0, 300).replace(/\s+/g, ' '));
    }
    const blob = await (await fetch(imgs[0].src)).blob();
    const a = await save(job.id + '.png', blob);
    if (!a || a.timeout) throw new Error('save timeout');
    return Date.now() - t0;
  }

  D.start = async (jobs, skip) => {
    skip = new Set(skip || []);
    const todo = jobs.filter(j => !skip.has(j.id));
    log('start ' + todo.length + ' jobs');
    let consecFail = 0;
    for (let i = 0; i < todo.length && !D.stop; i++) {
      const job = todo[i]; D.cur = job.id;
      try {
        const ms = await runJob(job); D.ok++; consecFail = 0;
        log('OK ' + job.id + ' ' + Math.round(ms / 1000) + 's [' + D.ok + '/' + todo.length + ']');
      } catch (err) {
        D.fail++; consecFail++;
        const m = String(err.message || err);
        log('FAIL ' + job.id + ' ' + m);
        if (/limit|too many|quota|reached/i.test(m)) { log('rate-limit pause 20min'); await sleep(20 * 60000); i--; continue; }
        if (consecFail >= 5) { log('5 consecutive failures, pausing 10min'); await sleep(10 * 60000); consecFail = 0; }
      }
      await sleep(4000 + Math.random() * 4000);
    }
    D.running = false; log('driver finished ok=' + D.ok + ' fail=' + D.fail);
  };
  return 'driver loaded';
})();
