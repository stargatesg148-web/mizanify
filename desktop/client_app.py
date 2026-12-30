import os, sys, json, time, ssl, urllib.request, ctypes, webview
try:
    ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)
except Exception:
    pass

APP_NAME = "MIZANIFY"
BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_NAME)
CONFIG_FILE = os.path.join(CONFIG_DIR, "client_config.json")
DEFAULT_URL = "https://127.0.0.1:8443"

def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception as e:
        import sys as _e
        print("LOAD_CONFIG_FAIL", repr(e), file=_e.stderr, flush=True)
        try:
            with open(os.path.join(CONFIG_DIR, "client_diagnostic.log"), "a", encoding="utf-8") as _f:
                _f.write(f"LOAD_CONFIG_FAIL {repr(e)}\n")
        except Exception:
            pass
        return {}

def save_config(cfg):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

def health_ok(url):
    try:
        ctx = ssl.create_default_context()
        ca_candidates = [
            os.path.join(BASE_DIR, "client", "rootCA.cer"),
            os.path.join(BASE_DIR, "rootCA.cer"),
        ]
        if getattr(sys, "frozen", False):
            ca_candidates.append(os.path.join(sys._MEIPASS, "client", "rootCA.cer"))
            ca_candidates.append(os.path.join(sys._MEIPASS, "rootCA.cer"))
        for ca in ca_candidates:
            if os.path.exists(ca):
                ctx.load_verify_locations(ca)
                break
        urllib.request.urlopen(url.rstrip("/") + "/", context=ctx, timeout=8)
        return True
    except Exception:
        return False

SETUP_HTML = """
<html><body style="font-family:sans-serif;margin:40px">
<h2>MIZANIFY Client Setup</h2>
<p>Enter the host URL (HTTPS):</p>
<input id="u" style="width:360px;padding:8px" value="https://127.0.0.1:8000" />
<button onclick="save()" style="padding:8px 16px">Save & Connect</button>
<p id="m" style="color:#c00"></p>
<script>
function save(){
  var u=document.getElementById('u').value.trim();
  if(!u.startsWith('https://')){document.getElementById('m').innerText='URL must start with https://';return;}
  window.pywebview.api.save_url(u);
}
</script></body></html>
"""

ERROR_HTML = """
<html><body style="font-family:sans-serif;text-align:center;margin-top:15%">
<h2 style="color:#c00">Cannot reach MIZANIFY host</h2>
<p id="u"></p>
<p>Check the host is running and the address is correct, then retry.</p>
<button onclick="window.pywebview.api.retry()" style="padding:8px 16px">Retry</button>
<script>window.addEventListener('pywebviewready',function(){window.pywebview.api.get_url().then(function(u){document.getElementById('u').innerText=u;});});</script>
</body></html>
"""

class Api:
    def __init__(self):
        self.url = None
        self.window = None
    def save_url(self, url):
        cfg = load_config()
        cfg["host_url"] = url
        save_config(cfg)
        self.url = url
        if self.window:
            self.window.load_url(url)
    def get_url(self):
        return self.url or ""
    def retry(self):
        cfg = load_config()
        url = cfg.get("host_url", DEFAULT_URL)
        if health_ok(url):
            if self.window:
                self.window.load_url(url)
        else:
            # stay on error page; update text
            pass

def main():
    cfg = load_config()
    url = cfg.get("host_url")
    # diagnostic log (no secrets)
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(os.path.join(CONFIG_DIR, "client_diagnostic.log"), "a", encoding="utf-8") as _f:
            _f.write(f"CONFIG_DIR={CONFIG_DIR} CONFIG_FILE={CONFIG_FILE} exists={os.path.exists(CONFIG_FILE)} cfg={cfg} url={url} frozen={getattr(sys,'frozen',False)}\n")
    except Exception:
        pass
    api = Api()
    api.url = url or DEFAULT_URL
    if not url:
        save_config({"host_url": DEFAULT_URL})
        url = DEFAULT_URL
        api.url = url

    if not health_ok(url):
        try:
            with open(os.path.join(CONFIG_DIR, "client_diagnostic.log"), "a", encoding="utf-8") as _f:
                _f.write(f"health_ok=False for {url}\n")
        except Exception:
            pass
        w = webview.create_window("MIZANIFY", html=ERROR_HTML, js_api=api, width=600, height=400)
        api.window = w
        webview.start()
        return

    # setup needed?
    if not cfg.get("host_url"):
        w = webview.create_window("MIZANIFY Client Setup", html=SETUP_HTML, js_api=api, width=480, height=260)
        api.window = w
        webview.start()
        return

    w = webview.create_window("MIZANIFY", url, width=1280, height=800, min_size=(900, 600))
    api.window = w
    webview.start()

if __name__ == "__main__":
    main()
