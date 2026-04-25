# Restart IDA

An IDA Pro 9.x plugin that restarts IDA against the same database.

## Installation

Place this directory under your IDA plugins folder (for example `~/.idapro/plugins/restart-ida/`). The `ida-plugin.json` manifest tells IDA to load `restart_ida.py` on startup.

Alternatively, install via [HCLI](https://hcli.docs.hex-rays.com/):

```
hcli plugin install restart-ida
```

## Usage

Go to **File > Restart IDA** in the menu bar. A dialog with three options appears:

| Button | Behavior |
|---|---|
| **Save** | Save the database, then restart |
| **Don't save** | Restart without saving |
| **Cancel** | Abort, stay in the current session |

The plugin automatically detects GUI (`ida`) vs text (`idat`) mode and restarts in the same mode.

## How It Works

The tricky part is that IDA locks the IDB while it is open, so a new instance cannot be started before the old one exits. The plugin solves this by spawning a detached shell process that monitors the current process ID:

- **macOS / Linux**: polls with `kill -0 <pid>` every 200 ms until the process is gone, then launches IDA.
- **Windows**: uses PowerShell `Wait-Process -Id <pid>` to block until exit, then launches IDA via `Start-Process`.

## License

MIT
