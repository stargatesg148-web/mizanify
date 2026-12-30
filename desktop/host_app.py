import os, sys, threading, time, ssl, urllib.request, secrets, subprocess, ctypes
try:
    ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)
except Exception:
    pass
sys.path.insert(0, os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__)))
if getattr(sys, "frozen", False):
    sys.path.insert(0, sys._MEIPASS)

def _frozen():
    return getattr(sys, "frozen", False)

BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if _frozen() else __file__))
DATA_DIR = os.environ.get("MIZANIFY_LAN_DATA") or os.path.join(os.path.dirname(BASE_DIR), "MIZANIFY_LAN_Data")
os.makedirs(DATA_DIR, exist_ok=True)
os.environ.setdefault("MIZANIFY_LAN_DATA", DATA_DIR)

db_path = os.path.join(DATA_DIR, "mizanify_lan_demo.db")
os.environ["DATABASE_URL"] = "sqlite:///" + db_path.replace("\\", "/")
os.environ.setdefault("AI_ENABLED", "false")
os.environ.setdefault("DEBUG", "false")
os.environ.setdefault("ENVIRONMENT", "production")
os.environ.setdefault("LOG_DIR", os.path.join(DATA_DIR, "logs"))
os.makedirs(os.path.join(DATA_DIR, "logs"), exist_ok=True)

secret_file = os.path.join(DATA_DIR, "secret.txt")
if not os.path.exists(secret_file):
    with open(secret_file, "w") as f:
        f.write(secrets.token_hex(32))
os.environ.setdefault("SECRET_KEY", open(secret_file).read().strip())

frontend_dist = os.path.join(BASE_DIR, "frontend", "dist")
if not os.path.isdir(frontend_dist) and getattr(sys, "frozen", False):
    frontend_dist = os.path.join(sys._MEIPASS, "frontend", "dist")
if os.path.isdir(frontend_dist):
    os.environ.setdefault("FRONTEND_DIST_DIR", frontend_dist)

PORT = int(os.environ.get("APP_PORT", "8443"))
HOST = os.environ.get("APP_HOST", "127.0.0.1")
cert = os.path.join(DATA_DIR, "tls", "server.crt")
key = os.path.join(DATA_DIR, "tls", "server.key.pem")
ca = os.path.join(DATA_DIR, "tls", "rootCA.cer")
use_tls = os.path.exists(cert) and os.path.exists(key)
scheme = "https" if use_tls else "http"

LOADING_HTML = "<html><body style='font-family:sans-serif;text-align:center;margin-top:20%'><h2>Starting MIZANIFY host...</h2><p>Please wait.</p></body></html>"

def _wait_ready():
    url = f"{scheme}://{HOST}:{PORT}/"
    ctx = ssl.create_default_context()
    if use_tls and os.path.exists(ca):
        ctx.load_verify_locations(ca)
    for _ in range(90):
        try:
            urllib.request.urlopen(url, context=ctx, timeout=2)
            return True
        except Exception:
            time.sleep(1)
    return False

def _trust_ca_current_user():
    if os.path.exists(ca):
        try:
            subprocess.run(["certutil", "-user", "-addstore", "Root", ca], capture_output=True, timeout=30)
        except Exception:
            pass

def main():
    _trust_ca_current_user()
    import uvicorn
    import app.main  # noqa: ensure bundled
    def run():
        try:
            uvicorn.run("app.main:app", host=HOST, port=PORT,
                        ssl_certfile=cert if use_tls else None,
                        ssl_keyfile=key if use_tls else None,
                        log_level="info")
        except Exception:
            import traceback; traceback.print_exc()
    threading.Thread(target=run, daemon=True).start()
    if not _wait_ready():
        import webview
        webview.create_window("MIZANIFY", html="<html><body><h2>Host failed to start</h2></body></html>", width=600, height=400)
        webview.start()
        return
    import webview
    webview.create_window("MIZANIFY", f"{scheme}://{HOST}:{PORT}/", width=1280, height=800, min_size=(900, 600))
    webview.start()

if __name__ == "__main__":
    main()
