import threading
import webview
import os
import sys
import time
import urllib.request
import django
import requests
from django.core.management import call_command

if getattr(sys, 'frozen', False):
    base_dir = sys._MEIPASS
else:
    base_dir = os.path.dirname(os.path.abspath(__file__))

os.chdir(base_dir)
sys.path.insert(0, base_dir)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "shufy.settings")


class ShufyAPI:
    def download_file(self, remote_path, filename):
        try:
            # Prompt user to pick save location
            save_path = webview.windows[0].create_file_dialog(
                webview.SAVE_DIALOG,
                save_filename=filename
            )
            if not save_path:
                return {"ok": False, "msg": "Cancelled"}

            # Get session cookie from webview
            #cookies = webview.windows[0].get_cookies()
            #cookie_header = "; ".join(
            #    [f"{c['name']}={c['value']}" for c in cookies]
            #)
            cookie_header = self._get_cookies()

            url = f"http://127.0.0.1:8765/download/?path={requests.utils.quote(remote_path, safe='')}"
            resp = requests.get(url, headers={"Cookie": cookie_header}, stream=True)
            if resp.status_code == 400:
                error = resp.json().get("error", "Download failed")
                return {"ok": False, "msg": error}
            resp.raise_for_status()

            # save_path can be a tuple on some platforms
            if isinstance(save_path, tuple):
                save_path = save_path[0]

            with open(save_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)

            return {"ok": True}
        except Exception as e:
            return {"ok": False, "msg": str(e)}

    def _get_cookies(self):
        try:
            cookies = webview.windows[0].get_cookies()
            # pywebview cookies are objects, not dicts
            parts = []
            for c in cookies:
                if hasattr(c, 'name'):
                    parts.append(f"{c.name}={c.value}")
                elif isinstance(c, dict):
                    name = c.get('name') or c.get('Name') or ''
                    value = c.get('value') or c.get('Value') or ''
                    if name:
                        parts.append(f"{name}={value}")
            return "; ".join(parts)
        except Exception as e:
            return ""

def run_django():
    django.setup()
    call_command("migrate", "--run-syncdb", verbosity=0)
    call_command("runserver", "--noreload", "127.0.0.1:8765")


if __name__ == "__main__":
    t = threading.Thread(target=run_django, daemon=True)
    t.start()

    for _ in range(30):
        try:
            urllib.request.urlopen("http://127.0.0.1:8765")
            break
        except:
            time.sleep(0.5)

    api = ShufyAPI()

    webview.create_window(
        "Shufy",  # also fixes the title from VMExplorer btw
        "http://127.0.0.1:8765",
        width=1280,
        height=800,
        min_size=(800, 600),
        js_api=api
    )
    webview.start(debug=False)