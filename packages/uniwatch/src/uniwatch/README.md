# `uniwatch` Package Modules

Implementation reference for [`packages/uniwatch/src/uniwatch/`](.).

## Module Map

| Module | Key Symbols | Responsibility |
| :--- | :--- | :--- |
| [`__init__.py`](__init__.py) | `UniWatchEngine`, `WatcherLoop`, `audit_file`, `FileWatchAuditResult`, `NativeInotify`, `validate_file_syntax` | Public package exports. |
| [`config.py`](config.py) | `MONITORED_EXTENSIONS`, `IGNORED_DIRECTORIES`, `DEFAULT_DEBOUNCE_MS`, `MAX_SCAN_BYTES`, `INOTIFY_MAX_USER_WATCHES_PATH` | Extension allowlist, ignored directories, 50ms debounce, and 5 MiB file scan cap. |
| [`inotify.py`](inotify.py) | `NativeInotify`, `DEFAULT_EVENT_MASK`, `IN_CLOSE_WRITE`, `IN_MOVED_TO`, `IN_CREATE`, `IN_Q_OVERFLOW`, `IN_IGNORED`, `IN_ISDIR` | Zero-dependency `ctypes` binding to `libc.so.6` (`inotify_init1`, `inotify_add_watch`, `inotify_rm_watch`) with non-blocking `select` event reader and recursive directory registration. |
| [`parsers.py`](parsers.py) | `validate_file_syntax`, `validate_python_syntax`, `validate_json_syntax`, `validate_toml_syntax`, `validate_yaml_syntax`, `validate_sql_syntax`, `validate_delimiter_balance` | Extension-routed syntax and delimiter balance validators. |
| [`sentinel.py`](sentinel.py) | `check_unibus_lease`, `check_unibeacon_drift`, `check_univerify_invariants`, `dispatch_reflex_alert` | Cross-pillar bridge to UniBus leases/events, UniMemory drift checks, UniVerify `InvariantGuard`, and rate-limited `notify-send` alerts. |
| [`watcher.py`](watcher.py) | `FileWatchAuditResult`, `audit_file`, `WatcherLoop` | 4-stage `audit_file` pipeline, symlink/root-escape guards, trailing-edge coalescing debounce loop, and `st_mtime` fallback polling. |
| [`engine.py`](engine.py) | `UniWatchEngine` | Facade providing `check_file()`, `check_tree()`, `doctor()`, and `status()`. |
| [`cli.py`](cli.py) | `app`, `check`, `watch`, `doctor`, `status` | Typer CLI (`uniwatch`) with `--json` output on `check`. |

## Key Invariants

1. **Path Confinement & Symlink Exclusion**: `NativeInotify.add_watch`, `UniWatchEngine.check_tree`, `audit_file`, and `WatcherLoop._is_safe_target` reject symlinks and paths resolving outside `root_dir`.
2. **Bounded Debounce Cache**: `WatcherLoop._prune_debounce_cache` caps `last_seen_times` at 5,000 entries to prevent unbounded memory growth during burst writes.
3. **Fail-Safe Cross-Pillar Hooks**: If `unimemory` or `unibus` is unavailable during `audit_file`, drift/lease checks degrade gracefully instead of crashing the watcher loop.
