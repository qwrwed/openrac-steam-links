"""OpenRAC Install Links: makes the Install buttons on openrac.dev work in Steam's browser.

Steam's browser can't open openrac:// links: it shows an error page instead. This watches
Steam's pages through the CEF debugging port Decky Loader opens (127.0.0.1:8080). When an
openrac.dev page tries to open an openrac:// link, the link is caught inside the page and
handed to the OpenRAC launcher, through the handler entry the launcher registers.

openrac.dev also checks for Steam's browser and shows a copy-the-link box instead of opening
the link, so on openrac.dev pages only, Steam's name is taken out of the user agent the page
sees. Nothing else is changed.
"""
import asyncio
import glob
import json
import os
import re
import shlex
import struct
import subprocess
import time

import aiohttp

import decky

DEBUG = "http://127.0.0.1:8080/json"
HOME = decky.DECKY_USER_HOME
HANDLER = os.path.join(HOME, ".local/share/applications/dev.openrac.launcher.desktop")
SETTINGS = os.path.join(decky.DECKY_PLUGIN_SETTINGS_DIR, "settings.json")
REPEAT_SECONDS = 15  # the same link again within this time is a repeated press

PAGE_SCRIPT = r"""(() => {
  try {
    if (location.hostname !== "openrac.dev") return;
    const ua = navigator.userAgent.replace(/valve (steam|client)/gi, "").replace(/\s+/g, " ");
    Object.defineProperty(Navigator.prototype, "userAgent", { get: () => ua, configurable: true });
    // Stop the openrac:// navigation before Steam loads its error page, and hand the link to
    // the plugin instead. The blur tells the site the launcher took over, so it doesn't show
    // its "couldn't open the launcher" box.
    window.navigation?.addEventListener("navigate", (e) => {
      const url = e.destination.url;
      if (!/^openrac:/i.test(url) || !e.cancelable || typeof window.openracOpen !== "function") return;
      e.preventDefault();
      window.openracOpen(url);
      setTimeout(() => window.dispatchEvent(new Event("blur")), 0);
    });
  } catch {}
})();"""


def child_env():
    """The environment for programs started from here: the desktop session's, without the
    library paths Decky's own bundle sets, which break system programs."""
    env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}
    uid = os.getuid()
    env.update({
        "HOME": HOME,
        "DISPLAY": env.get("DISPLAY") or ":0",
        "XDG_RUNTIME_DIR": f"/run/user/{uid}",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{uid}/bus",
        "PATH": "/usr/local/bin:/usr/bin:/bin",
    })
    return env


def launcher_running():
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open(f"/proc/{pid}/comm") as f:
                    if f.read().strip() == "openrac-launche":
                        return True
            except OSError:
                pass
    return False


def shortcut_app_id():
    """The app id of the launcher's own Steam entry, the one its "Add to Steam" setting writes:
    named "OpenRAC". Its per-game entries (named after each game, started with --play) are skipped."""
    key = b"\x02appid\x00"
    for path in glob.glob(os.path.join(HOME, ".local/share/Steam/userdata/*/config/shortcuts.vdf")):
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            continue
        starts = [m.start() for m in re.finditer(re.escape(key), data)]
        for n, s in enumerate(starts):
            entry = data[s:starts[n + 1] if n + 1 < len(starts) else len(data)]
            if re.search(rb"\x01AppName\x00OpenRAC\x00", entry, re.I) and b"--play" not in entry:
                return struct.unpack_from("<I", data, s + len(key))[0]
    return None


def handler_command(url):
    """The Exec line of the launcher's handler entry, with %u replaced by the link."""
    try:
        with open(HANDLER) as f:
            text = f.read()
    except OSError:
        return None
    m = re.search(r"^Exec=(.*)$", text, re.M)
    if not m:
        return None
    words = shlex.split(m.group(1))
    return [url if w in ("%u", "%U") else w for w in words if w in ("%u", "%U") or not re.fullmatch(r"%[a-zA-Z]", w)]


class Plugin:
    enabled = True
    session = None
    attached = {}  # target id -> task
    last_link = ("", 0.0)
    history = []  # recent events for the panel: (time, text)
    task = None

    # --- called by the panel -------------------------------------------------------------

    async def status(self):
        return {
            "enabled": self.enabled,
            "watching": len(self.attached),
            "handler": os.path.exists(HANDLER),
            "shortcut": shortcut_app_id() is not None,
            "history": [{"at": at, "text": text} for at, text in self.history[-5:]],
        }

    async def set_enabled(self, on):
        self.enabled = bool(on)
        self._save()
        self._note("turned on" if self.enabled else "turned off")
        return self.enabled

    # --- internals ------------------------------------------------------------------------

    def _note(self, text):
        decky.logger.info(text)
        self.history.append((time.time(), text))
        del self.history[:-20]

    def _save(self):
        try:
            with open(SETTINGS, "w") as f:
                json.dump({"enabled": self.enabled}, f)
        except OSError as e:
            decky.logger.warning(f"couldn't save settings: {e}")

    def _load(self):
        try:
            with open(SETTINGS) as f:
                self.enabled = bool(json.load(f).get("enabled", True))
        except (OSError, ValueError):
            self.enabled = True

    async def _open_link(self, url):
        now = time.time()
        if url == self.last_link[0] and now - self.last_link[1] < REPEAT_SECONDS:
            return
        self.last_link = (url, now)

        if not launcher_running():
            app_id = shortcut_app_id()
            if app_id is None:
                self._note("the OpenRAC launcher isn't running and has no Steam shortcut to start it")
                return
            game_id = (app_id << 32) | 0x02000000
            self._note("starting the OpenRAC launcher through Steam")
            subprocess.Popen(["steam", f"steam://rungameid/{game_id}"], env=child_env(),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            for _ in range(60):
                if launcher_running():
                    break
                await asyncio.sleep(1)
            await asyncio.sleep(3)

        cmd = handler_command(url)
        if not cmd:
            self._note("the OpenRAC launcher's link handler wasn't found; start the launcher once first")
            return
        self._note(f"opening {url}")
        proc = await asyncio.create_subprocess_exec(*cmd, env=child_env(), stdout=asyncio.subprocess.DEVNULL,
                                                    stderr=asyncio.subprocess.PIPE, start_new_session=True)
        _, err = await proc.communicate()
        if err.strip():
            decky.logger.info(f"handler: {err.decode(errors='replace').strip()[:500]}")
        self._note(f"handed to the launcher (exit {proc.returncode})")
        await self._close_steam_browser()

    async def _close_steam_browser(self):
        """Go back from Steam's browser to the running game (the launcher), as pressing B would."""
        try:
            async with self.session.get(DEBUG, timeout=aiohttp.ClientTimeout(total=3)) as r:
                targets = await r.json(content_type=None)
            ui = next((t for t in targets if t.get("title") == "SharedJSContext"), None)
            if not ui or "/routes/externalweb" not in ui.get("url", ""):
                return
            async with self.session.ws_connect(ui["webSocketDebuggerUrl"], max_msg_size=0) as ws:
                await ws.send_json({"id": 1, "method": "Runtime.evaluate", "params": {"expression": "history.back()"}})
                await asyncio.sleep(0.3)
            self._note("closed Steam's browser")
        except Exception as e:  # noqa: BLE001 - nothing here may stop the watcher
            decky.logger.warning(f"couldn't close Steam's browser: {e}")

    async def _watch_page(self, target):
        """Attach to one page and catch openrac:// links in it until it closes."""
        next_id = 0
        replies = {}
        go_back_until = 0.0
        try:
            async with self.session.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=0) as ws:
                async def send(method, params=None):
                    nonlocal next_id
                    next_id += 1
                    fut = asyncio.get_event_loop().create_future()
                    replies[next_id] = fut
                    await ws.send_json({"id": next_id, "method": method, "params": params or {}})
                    return fut

                async def go_back():
                    """Back to the newest page before the link that isn't an error page."""
                    h = await asyncio.wait_for(await send("Page.getNavigationHistory"), 5)
                    entries = h.get("result", {}).get("entries", [])
                    for i in range(h.get("result", {}).get("currentIndex", 0) - 1, -1, -1):
                        u = entries[i]["url"]
                        if u != "http://error/" and not u.startswith("chrome-error:") and not re.match(r"openrac:", u, re.I):
                            await send("Page.navigateToHistoryEntry", {"entryId": entries[i]["id"]})
                            return

                for method, params in (("Page.enable", None), ("Runtime.enable", None),
                                       ("Runtime.addBinding", {"name": "openracOpen"}),
                                       ("Page.addScriptToEvaluateOnNewDocument", {"source": PAGE_SCRIPT}),
                                       ("Runtime.evaluate", {"expression": PAGE_SCRIPT})):
                    await send(method, params)

                async for raw in ws:
                    if raw.type != aiohttp.WSMsgType.TEXT:
                        break
                    msg = json.loads(raw.data)
                    if "id" in msg and msg["id"] in replies:
                        fut = replies.pop(msg["id"])
                        if not fut.done():
                            fut.set_result(msg)
                        continue
                    if not self.enabled:
                        continue
                    method = msg.get("method")
                    params = msg.get("params", {})
                    if method == "Runtime.bindingCalled" and params.get("name") == "openracOpen":
                        url = params.get("payload", "")
                        if re.match(r"openrac:", url, re.I):  # caught inside the page: no error page
                            asyncio.get_event_loop().create_task(self._open_link(url))
                    elif method == "Page.frameRequestedNavigation":
                        url = params.get("url", "")
                        if re.match(r"openrac:", url, re.I):  # the page script missed it
                            go_back_until = time.time() + 5
                            asyncio.get_event_loop().create_task(self._open_link(url))
                    elif method == "Page.frameNavigated":
                        frame = params.get("frame", {})
                        # Steam shows a chrome-error page, then its own http://error/ page.
                        if not frame.get("parentId") and frame.get("url") == "http://error/" and time.time() < go_back_until:
                            go_back_until = 0.0
                            await asyncio.sleep(0.3)
                            asyncio.get_event_loop().create_task(go_back())
        except Exception as e:  # noqa: BLE001 - one page failing must not stop the others
            decky.logger.debug(f"page {target.get('title') or target.get('url')}: {e}")
        finally:
            self.attached.pop(target["id"], None)

    async def _loop(self):
        self.session = aiohttp.ClientSession()
        while True:
            try:
                async with self.session.get(DEBUG, timeout=aiohttp.ClientTimeout(total=3)) as r:
                    targets = await r.json(content_type=None)
                for t in targets:
                    if t.get("type") == "page" and t.get("webSocketDebuggerUrl") and t["id"] not in self.attached:
                        self.attached[t["id"]] = asyncio.get_event_loop().create_task(self._watch_page(t))
            except Exception:  # noqa: BLE001 - Steam's debugging port isn't up yet: try again
                pass
            await asyncio.sleep(2)

    async def _main(self):
        self._load()
        self._note("watching Steam's browser" if self.enabled else "loaded, turned off")
        self.task = asyncio.get_event_loop().create_task(self._loop())

    async def _unload(self):
        # Nothing here may wait. When Decky stops a plugin it closes its connection to the plugin
        # process, and from then on Decky's reader for that connection loops without pausing, so an
        # await that has to wait never resumes and Decky kills the plugin 5 s later. The process
        # exits right after this, which closes Steam's debugging connections with it.
        if self.task:
            self.task.cancel()
        for t in self.attached.values():
            t.cancel()
        self.attached.clear()
