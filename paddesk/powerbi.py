"""Power BI widget: last refresh status of selected semantic models + on-demand refresh.

Two sign-in methods:
  * "azcli": uses the Azure CLI session (`az login`). No app registration needed.
  * "app":   your own Entra ID app registration (public client) with device-code sign-in.
             The token cache is stored next to config.json (pbi_token_cache.json).
"""
import json
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from .log import log
from .paths import DATA_DIR, IS_WIN

API = "https://api.powerbi.com/v1.0/myorg"
RESOURCE = "https://analysis.windows.net/powerbi/api"
SCOPES = [RESOURCE + "/Dataset.ReadWrite.All", RESOURCE + "/Workspace.Read.All"]
CACHE_PATH = os.path.join(DATA_DIR, "pbi_token_cache.json")
NO_WINDOW = 0x08000000 if IS_WIN else 0


def _iso_to_epoch(s):
    if not s:
        return None
    s = s.rstrip("Z")
    if "." in s:
        head, frac = s.split(".", 1)
        s = head + "." + frac[:6]
        fmt = "%Y-%m-%dT%H:%M:%S.%f"
    else:
        fmt = "%Y-%m-%dT%H:%M:%S"
    return int(datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp())


class PowerBI:
    def __init__(self, cfg):
        self.cfg = cfg
        self.items = []            # public status per dataset
        self.error = None
        self.login = None          # device-code flow status for the editor
        self._tok = None
        self._tok_exp = 0
        self._msal = None
        self._msal_key = None
        self._cache = None
        self._force = threading.Event()
        self._lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True, name="powerbi").start()

    # ------------------------------------------------------------ auth
    def _w(self):
        return self.cfg.widget("powerbi")

    def _azcli_token(self):
        az = shutil.which("az") or shutil.which("az.cmd")
        if not az:
            raise RuntimeError("No encuentro Azure CLI ('az'). Instálala y ejecuta 'az login' / Azure CLI not found")
        r = subprocess.run([az, "account", "get-access-token", "--resource", RESOURCE, "-o", "json"],
                           capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW)
        if r.returncode != 0:
            msg = (r.stderr or r.stdout).strip().splitlines()
            raise RuntimeError("Azure CLI: %s (ejecuta 'az login' / run 'az login')" % (msg[-1] if msg else "error"))
        j = json.loads(r.stdout)
        exp = j.get("expires_on") or 0
        if not exp and j.get("expiresOn"):
            exp = time.mktime(datetime.strptime(j["expiresOn"][:19], "%Y-%m-%d %H:%M:%S").timetuple())
        return j["accessToken"], float(exp or time.time() + 1800)

    def _app(self):
        w = self._w()
        cid = (w.get("clientId") or "").strip()
        if not cid:
            raise RuntimeError("Falta el Client ID de tu app en el editor / missing Client ID")
        key = (cid, w.get("tenant") or "organizations")
        if self._msal is None or self._msal_key != key:
            import msal
            self._cache = msal.SerializableTokenCache()
            if os.path.exists(CACHE_PATH):
                try:
                    with open(CACHE_PATH, encoding="utf-8") as f:
                        self._cache.deserialize(f.read())
                except Exception:
                    pass
            self._msal = msal.PublicClientApplication(
                cid, authority="https://login.microsoftonline.com/" + key[1], token_cache=self._cache)
            self._msal_key = key
        return self._msal

    def _save_cache(self):
        if self._cache is not None and self._cache.has_state_changed:
            with open(CACHE_PATH, "w", encoding="utf-8") as f:
                f.write(self._cache.serialize())

    def _app_token(self):
        app = self._app()
        accts = app.get_accounts()
        res = app.acquire_token_silent(SCOPES, account=accts[0]) if accts else None
        self._save_cache()
        if not res or "access_token" not in res:
            raise RuntimeError("Inicia sesión en el editor (Widgets → Power BI) / sign in from the editor")
        return res["access_token"], time.time() + int(res.get("expires_in", 1800))

    def token(self):
        with self._lock:
            if self._tok and time.time() < self._tok_exp - 120:
                return self._tok
            if self._w().get("auth") == "app":
                self._tok, self._tok_exp = self._app_token()
            else:
                self._tok, self._tok_exp = self._azcli_token()
            return self._tok

    def start_device_login(self):
        """Begin device-code sign-in; returns the code to show the user."""
        app = self._app()
        flow = app.initiate_device_flow(scopes=SCOPES)
        if "user_code" not in flow:
            raise RuntimeError(flow.get("error_description") or "No se pudo iniciar sesión / could not start sign-in")
        self.login = {"status": "pending", "code": flow["user_code"], "url": flow["verification_uri"],
                      "expires": int(time.time() + int(flow.get("expires_in", 900)))}

        def wait():
            res = app.acquire_token_by_device_flow(flow)
            self._save_cache()
            if "access_token" in res:
                self.login = {"status": "ok", "user": (res.get("id_token_claims") or {}).get("preferred_username", "")}
                self._tok = None
                self.refresh_now()
            else:
                self.login = {"status": "error", "error": res.get("error_description", "error")}
        threading.Thread(target=wait, daemon=True).start()
        return self.login

    def logout(self):
        self._tok = None
        if self._msal is not None:
            for a in self._msal.get_accounts():
                self._msal.remove_account(a)
            self._save_cache()
        if os.path.exists(CACHE_PATH):
            os.remove(CACHE_PATH)
        self.login = None

    # ------------------------------------------------------------ REST
    def api(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(API + path, data=data, method=method, headers={
            "Authorization": "Bearer " + self.token(), "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            if e.code == 401:
                self._tok = None
            raise RuntimeError("Power BI %d: %s" % (e.code, detail))

    @staticmethod
    def _base(ws):
        return "/groups/%s" % ws if ws and ws != "me" else ""

    def workspaces(self):
        res = [{"id": "me", "name": "Mi área de trabajo / My workspace"}]
        res += [{"id": g["id"], "name": g["name"]} for g in self.api("GET", "/groups?$top=500").get("value", [])]
        return res

    def datasets(self, ws):
        return [{"id": d["id"], "name": d["name"], "refreshable": d.get("isRefreshable", True)}
                for d in self.api("GET", self._base(ws) + "/datasets").get("value", [])]

    def trigger_refresh(self, idx):
        ds = (self._w().get("datasets") or [])[int(idx)]
        self.api("POST", "%s/datasets/%s/refreshes" % (self._base(ds.get("workspaceId")), ds["datasetId"]),
                 {"notifyOption": "NoNotification"})
        if idx < len(self.items):
            self.items[idx]["status"] = "Unknown"
            self.items[idx]["requested"] = True
        threading.Timer(8, self.refresh_now).start()

    # ------------------------------------------------------------ watcher
    def refresh_now(self):
        self._force.set()

    def _run(self):
        last, sig = 0, None
        while True:
            w = self._w()
            cur = json.dumps([w.get("on"), w.get("auth"), w.get("clientId"), w.get("datasets")], sort_keys=True)
            busy = any(i.get("status") == "Unknown" for i in self.items)
            every = 30 if busy else 300
            if w.get("on") and (cur != sig or time.time() - last > every or self._force.is_set()):
                self._force.clear()
                sig, last = cur, time.time()
                self._poll(w)
            self._force.wait(5)

    def _poll(self, w):
        items = []
        try:
            for ds in w.get("datasets") or []:
                it = {"name": ds.get("datasetName", "?"), "workspace": ds.get("workspaceName", ""),
                      "status": None, "end": None, "start": None, "error": None}
                try:
                    r = self.api("GET", "%s/datasets/%s/refreshes?$top=1" % (self._base(ds.get("workspaceId")),
                                                                            ds["datasetId"])).get("value", [])
                    if r:
                        it["status"] = r[0].get("status")             # Completed | Failed | Unknown | Disabled
                        it["start"] = _iso_to_epoch(r[0].get("startTime"))
                        it["end"] = _iso_to_epoch(r[0].get("endTime"))
                        if it["status"] == "Failed":
                            try:
                                ex = json.loads(r[0].get("serviceExceptionJson") or "{}")
                                it["error"] = ex.get("errorDescription") or ex.get("errorCode")
                            except Exception:
                                it["error"] = "Failed"
                except Exception as e:
                    it["error"] = str(e)[:160]
                items.append(it)
            self.items = items
            self.error = None
        except Exception as e:
            self.error = str(e)
            log.info("[powerbi] %s", e)
