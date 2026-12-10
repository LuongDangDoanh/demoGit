import http.server, os, re, sys, json
OUT = sys.argv[1]; ROOT = sys.argv[2]
PAGE = b"""<html><body><h3>receiver</h3><pre id=l></pre><script>
const L=t=>{const e=document.getElementById('l'); e.textContent=(t+'\\n'+e.textContent).slice(0,5000)};
window.addEventListener('message', async e=>{ const d=e.data||{};
 try{
 if(d.blob){ const r=await fetch('/save/'+d.name,{method:'POST',body:d.blob}); const t=await r.text(); L('saved '+d.name+' '+t); e.source.postMessage({ack:d.name,t},'*'); }
 else if(d.req){ const r=await fetch(d.url); const b=await r.blob(); e.source.postMessage({resp:d.req,ok:r.ok,blob:b},'*'); }
 else if(d.log){ await fetch('/log',{method:'POST',body:d.log}); }
 }catch(err){ L('ERR '+err); e.source.postMessage({resp:d.req,ok:false,err:String(err)},'*'); }
});
</script></body></html>"""
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/sleep'):
            import time, urllib.parse
            ms = int(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get('ms', ['500'])[0])
            time.sleep(min(ms, 60000) / 1000)
            self.send_response(200); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(b'ok'); return
        if self.path == '/':
            self.send_response(200); self.send_header('Content-Type','text/html'); self.end_headers(); self.wfile.write(PAGE); return
        p = os.path.normpath(os.path.join(ROOT, self.path.lstrip('/')))
        if not p.startswith(ROOT) or not os.path.isfile(p):
            self.send_response(404); self.end_headers(); return
        data=open(p,'rb').read()
        self.send_response(200); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        data = self.rfile.read(int(self.headers['Content-Length']))
        if self.path.startswith('/save/'):
            name = re.sub(r'[^A-Za-z0-9_.-]', '_', self.path[6:])[:150]
            with open(os.path.join(OUT, name), 'wb') as f: f.write(data)
        elif self.path == '/log':
            with open(os.path.join(ROOT, 'driver.log'), 'ab') as f: f.write(data + b'\n')
        self.send_response(200); self.end_headers(); self.wfile.write(b'ok')
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(('127.0.0.1', 8765), H).serve_forever()
