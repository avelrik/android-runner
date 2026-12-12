#!/usr/bin/env python3
"""Tiny phone viewer: streams the Android screen as JPEG and injects touches/typing.
Pure stdlib. All endpoints require ?k=CODE."""
import os, sys, time, threading, subprocess, urllib.parse, http.server, socketserver, json, base64

CODE = os.environ.get("CODE", "")
PORT = int(os.environ.get("PORT", "8080"))
SCALE = int(os.environ.get("SCALE", "480"))
QUAL = os.environ.get("QUAL", "8")

st = {"jpeg": b"", "ts": 0.0, "w": 720, "h": 1280, "fps": 0.0, "err": ""}
lk = threading.Lock()


def adb(*args, timeout=30, inp=None):
    try:
        p = subprocess.run(["adb"] + list(args), capture_output=True, timeout=timeout, input=inp)
        return (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    except Exception as e:
        return "ERR " + repr(e)


def size():
    o = adb("shell", "wm", "size")
    for line in o.splitlines():
        if "Physical size" in line and ":" in line:
            try:
                w, h = line.split(":")[1].strip().split("x")
                return int(w), int(h)
            except Exception:
                pass
    return 720, 1280


def grab_loop():
    n, t0 = 0, time.time()
    while True:
        try:
            png = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=25).stdout
            if png[:4] == b"\x89PNG":
                jpg = subprocess.run(
                    ["ffmpeg", "-loglevel", "error", "-f", "image2pipe", "-i", "pipe:0",
                     "-vf", "scale=%d:-2" % SCALE, "-q:v", QUAL, "-f", "mjpeg", "-frames:v", "1", "pipe:1"],
                    input=png, capture_output=True, timeout=25).stdout
                if jpg:
                    with lk:
                        st["jpeg"] = jpg
                        st["ts"] = time.time()
                    n += 1
            else:
                with lk:
                    st["err"] = "screencap returned nothing"
        except Exception as e:
            with lk:
                st["err"] = repr(e)
        d = time.time() - t0
        if d > 3:
            with lk:
                st["fps"] = round(n / d, 1)
            n, t0 = 0, time.time()
        time.sleep(0.05)


HTML = """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>phone</title><style>
*{box-sizing:border-box}body{margin:0;background:#0b0b0c;color:#e8e8ea;font:15px system-ui;-webkit-user-select:none;user-select:none}
#wrap{position:relative;touch-action:none;background:#000}
#v{width:100%;display:block}
#bar{display:flex;gap:6px;padding:6px;flex-wrap:wrap;align-items:center;background:#151517;position:sticky;bottom:0}
button{font-size:15px;padding:9px 11px;border-radius:9px;border:1px solid #333;background:#232327;color:#eee}
button:active{background:#3a3a40}
#t{flex:1;min-width:120px;font-size:16px;padding:9px;border-radius:9px;border:1px solid #333;background:#1b1b1e;color:#eee}
#st{font-size:12px;color:#8a8a92;padding:2px 8px}
input[type=file]{display:none}
</style></head><body>
<div id=wrap><img id=v src=""></div>
<div id=bar>
 <button onclick="k(4)">◀ back</button>
 <button onclick="k(3)">● home</button>
 <button onclick="k(187)">□ apps</button>
 <button onclick="k(66)">enter</button>
 <button onclick="k(67)">⌫</button>
 <input id=t placeholder="type here…" autocapitalize=off autocomplete=off>
 <button onclick="send()">send</button>
 <button onclick="document.getElementById('f').click()">install APK</button>
 <input type=file id=f accept=".apk,application/vnd.android.package-archive" onchange="up(this)">
</div>
<div id=st>…</div>
<script>
const K="__K__", DW=__DW__, DH=__DH__;
const v=document.getElementById('v'), st=document.getElementById('st');
let busy=false;
function frame(){
  const im=new Image();
  im.onload=()=>{v.src=im.src;busy=false;};
  im.onerror=()=>{busy=false;};
  im.src="/f?k="+K+"&t="+Date.now();
}
setInterval(()=>{if(!busy){busy=true;frame();}},160);
setInterval(()=>{fetch("/ping?k="+K).then(r=>r.json()).then(j=>{st.textContent=j.text;}).catch(()=>{st.textContent="offline";});},2000);
function post(u,body){return fetch(u+(u.indexOf("?")>=0?"&":"?")+"k="+K,{method:"POST",body:body||""});}
function k(c){post("/key?c="+c);}
function send(){const e=document.getElementById('t');if(!e.value)return;post("/text",e.value);e.value="";}
document.getElementById('t').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();send();}});
let sx=0,sy=0,t0=0,moved=false;
function pt(e){const r=v.getBoundingClientRect();return [Math.round((e.clientX-r.left)*DW/r.width),Math.round((e.clientY-r.top)*DH/r.height)];}
v.addEventListener('pointerdown',e=>{e.preventDefault();const p=pt(e);sx=p[0];sy=p[1];t0=Date.now();moved=false;try{v.setPointerCapture(e.pointerId);}catch(_){}});
v.addEventListener('pointermove',e=>{const p=pt(e);if(Math.abs(p[0]-sx)>12||Math.abs(p[1]-sy)>12)moved=true;});
v.addEventListener('pointerup',e=>{e.preventDefault();const p=pt(e);const dt=Date.now()-t0;
 if(!moved&&dt<450){post("/tap?x="+sx+"&y="+sy);}
 else if(moved){post("/swipe?x1="+sx+"&y1="+sy+"&x2="+p[0]+"&y2="+p[1]+"&ms="+Math.min(900,Math.max(120,dt)));}
 else{post("/tap?x="+sx+"&y="+sy+"&ms="+dt);}});
function up(inp){const f=inp.files[0];if(!f)return;st.textContent="uploading "+f.name+"…";
 fetch("/apk?k="+K,{method:"POST",body:f}).then(r=>r.text()).then(t=>{st.textContent=t;});}
</script></body></html>"""


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _q(self):
        return urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)

    def _ok(self):
        return bool(CODE) and self._q().get("k", [""])[0] == CODE

    def _send(self, body, ctype="text/plain; charset=utf-8", code=200):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def do_GET(self):
        if not self._ok():
            return self._send("no", code=403)
        p = urllib.parse.urlparse(self.path).path
        q = self._q()
        if p == "/":
            html = HTML.replace("__K__", CODE).replace("__DW__", str(st["w"])).replace("__DH__", str(st["h"]))
            return self._send(html, "text/html; charset=utf-8")
        if p == "/f":
            with lk:
                d = st["jpeg"]
            return self._send(d or b"", "image/jpeg")
        if p == "/ping":
            with lk:
                age = round(time.time() - st["ts"], 1) if st["ts"] else -1
                t = "%.0f fps · frame %.1fs old · %dx%d · %s" % (st["fps"], age, st["w"], st["h"], st["err"] or "ok")
            return self._send(json.dumps({"text": t}), "application/json")
        if p == "/apps":
            return self._send(adb("shell", "pm", "list", "packages", "-3"))
        if p == "/shot":
            png = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=30).stdout
            return self._send(png, "image/png")
        return self._send("404", code=404)

    def do_POST(self):
        if not self._ok():
            return self._send("no", code=403)
        u = urllib.parse.urlparse(self.path)
        q = self._q()
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        p = u.path
        if p == "/tap":
            x, y = q.get("x", ["0"])[0], q.get("y", ["0"])[0]
            ms = int(q.get("ms", ["0"])[0])
            if ms > 600:
                return self._send(adb("shell", "input", "swipe", x, y, x, y, str(min(ms, 3000))))
            return self._send(adb("shell", "input", "tap", x, y))
        if p == "/swipe":
            return self._send(adb("shell", "input", "swipe", q.get("x1", ["0"])[0], q.get("y1", ["0"])[0],
                                  q.get("x2", ["0"])[0], q.get("y2", ["0"])[0], q.get("ms", ["300"])[0]))
        if p == "/key":
            return self._send(adb("shell", "input", "keyevent", q.get("c", ["66"])[0]))
        if p == "/text":
            t = body.decode("utf-8", "replace")
            b64 = base64.b64encode(t.encode()).decode()
            o = adb("shell", "am", "broadcast", "-a", "ADB_INPUT_B64", "--es", "msg", b64)
            if "Broadcast completed" not in o and "result=0" not in o:
                esc = t.replace(" ", "%s")
                for ch in "()<>|;&*\\~\"'`$":
                    esc = esc.replace(ch, "\\" + ch)
                o += adb("shell", "input", "text", esc)
            return self._send(o or "ok")
        if p == "/install":
            url = body.decode("utf-8", "replace").strip()
            if not url.startswith("http"):
                return self._send("need an http(s) url", code=400)
            subprocess.run(["curl", "-sSL", "--max-time", "300", "-o", "/tmp/app.apk", url], timeout=320)
            return self._send(adb("install", "-r", "-g", "/tmp/app.apk", timeout=300))
        if p == "/apk":
            open("/tmp/app.apk", "wb").write(body)
            return self._send(adb("install", "-r", "-g", "/tmp/app.apk", timeout=300))
        if p == "/sh":
            return self._send(adb("shell", body.decode("utf-8", "replace")))
        return self._send("404", code=404)


class S(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    w, h = size()
    st["w"], st["h"] = w, h
    threading.Thread(target=grab_loop, daemon=True).start()
    print("viewer on %d, device %dx%d" % (PORT, w, h), flush=True)
    S(("127.0.0.1", PORT), H).serve_forever()
