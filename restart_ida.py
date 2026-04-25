"""
Restart IDA - Close and relaunch IDA against the same database.

Saves the current database, spawns a detached process that waits for
this instance to exit, then opens a new IDA on the same IDB.
"""

import os
import sys
import subprocess
import json

import ida_idaapi
import idaapi
import ida_kernwin
import ida_loader
import ida_diskio
import ida_pro


PLUGIN_NAME = "Restart IDA"
ACTION_ID = "restart_ida:restart"
ACTION_NAME = "Restart IDA"
ACTION_TOOLTIP = "Save database and restart IDA on the same IDB"


def _load_plugin_metadata():
    """Load ida-plugin.json from the plugin root for addon registration."""
    metadata_path = os.path.join(os.path.dirname(__file__), "ida-plugin.json")
    with open(metadata_path, "r", encoding="utf-8") as handle:
        return json.load(handle)["plugin"]


PLUGIN_METADATA = _load_plugin_metadata()
PLUGIN_VERSION = PLUGIN_METADATA["version"]
PLUGIN_REPOSITORY_URL = PLUGIN_METADATA["urls"]["repository"]
PLUGIN_ADDON_ID = f"milankovo.{PLUGIN_METADATA['name']}"


def _get_ida_executable():
    """Return the full path to the current IDA binary (ida/idat)."""
    ida_dir = ida_diskio.idadir("")
    is_text = ida_kernwin.cvar.batch != 0
    base = "idat" if is_text else "ida"
    if sys.platform == "win32":
        base += ".exe"
    return os.path.join(ida_dir, base)


def _spawn_relaunch(exe, idb_path):
    """Spawn a detached process that waits for this IDA to exit, then relaunches."""
    pid = os.getpid()
    if sys.platform == "win32":
        # PowerShell Wait-Process blocks until the PID is gone
        cmd = (
            f'powershell -NoProfile -Command "'
            f"Wait-Process -Id {pid} -ErrorAction SilentlyContinue; "
            f'Start-Process \\"{exe}\\" -ArgumentList \\"{idb_path}\\"'
            f'"'
        )
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        DETACHED_PROCESS = 0x00000008
        subprocess.Popen(
            cmd,
            shell=True,
            close_fds=True,
            creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
        )
    else:
        # Poll until the parent PID is no longer alive
        cmd = (
            f'while kill -0 {pid} 2>/dev/null; do sleep 0.2; done; "{exe}" "{idb_path}"'
        )
        subprocess.Popen(
            cmd,
            shell=True,
            close_fds=True,
            start_new_session=True,
        )


def _do_restart(save):
    """Schedule relaunch and exit. Optionally save the database first."""
    idb_path = ida_loader.get_path(ida_loader.PATH_TYPE_IDB)
    if not idb_path:
        ida_kernwin.warning("Cannot restart: no database is open.")
        return

    exe = _get_ida_executable()
    if not os.path.isfile(exe):
        ida_kernwin.warning(f"Cannot restart: IDA executable not found at\n{exe}")
        return

    if save:
        ida_kernwin.msg(f"{PLUGIN_NAME}: saving database...\n")
        ida_loader.save_database()

    ida_kernwin.msg(f"{PLUGIN_NAME}: relaunching {exe} on {idb_path}\n")
    _spawn_relaunch(exe, idb_path)

    ida_pro.qexit(0)


class RestartActionHandler(ida_kernwin.action_handler_t):
    def activate(self, ctx):
        answer = ida_kernwin.ask_buttons(
            "Save",
            "Don't save",
            "Cancel",
            ida_kernwin.ASKBTN_BTN1,
            "Restart IDA?",
        )
        if answer == ida_kernwin.ASKBTN_BTN1:
            _do_restart(save=True)
        elif answer == ida_kernwin.ASKBTN_BTN2:
            _do_restart(save=False)
        return 1

    def update(self, ctx):
        return ida_kernwin.AST_ENABLE_ALWAYS


class RestartIDAPlugin(ida_idaapi.plugin_t):
    flags = ida_idaapi.PLUGIN_KEEP
    comment = "Save and restart IDA on the same database"
    help = "Closes IDA, then reopens it against the current IDB"
    wanted_name = PLUGIN_NAME
    wanted_hotkey = ""

    def init(self):
        addon = idaapi.addon_info_t()
        addon.id = PLUGIN_ADDON_ID
        addon.name = PLUGIN_NAME
        addon.producer = "Milankovo"
        addon.url = PLUGIN_REPOSITORY_URL
        addon.version = PLUGIN_VERSION
        idaapi.register_addon(addon)

        action_desc = ida_kernwin.action_desc_t(
            ACTION_ID,
            ACTION_NAME,
            RestartActionHandler(),
            "",
            ACTION_TOOLTIP,
            -1,
        )
        if not ida_kernwin.register_action(action_desc):
            ida_kernwin.msg(f"{PLUGIN_NAME}: failed to register action\n")
            return ida_idaapi.PLUGIN_SKIP

        ida_kernwin.attach_action_to_menu(
            "File/",
            ACTION_ID,
            ida_kernwin.SETMENU_APP,
        )
        return ida_idaapi.PLUGIN_KEEP

    def run(self, arg):
        _do_restart(save=True)

    def term(self):
        ida_kernwin.detach_action_from_menu("File/", ACTION_ID)
        ida_kernwin.unregister_action(ACTION_ID)


def PLUGIN_ENTRY():
    return RestartIDAPlugin()
