# UniWatch

**Sovereign Filesystem Inotify Compiler & Syntax Watchdog**

UniWatch is the filesystem reflex organ for UniForge. It monitors source trees in real time via Linux `libc.so.6` `inotify` (with mtime polling fallback on non-Linux hosts) and executes a 4-stage audit pipeline on every monitored file mutation.

## Architecture & Reflex Pipeline

[`WatcherLoop`](src/uniwatch/watcher.py) watches a root directory recursively (skipping symlinks and `IGNORED_DIRECTORIES` such as `.git`, `__pycache__`, `node_modules`, `build`, `.gradle`, `dist`, `.venv`, `.idea`, `.unigov`) using trailing-edge coalescing debouncing (`DEFAULT_DEBOUNCE_MS = 50`).

Each ready event on a monitored extension (`.py`, `.kt`, `.kts`, `.rs`, `.json`, `.toml`, `.yaml`, `.yml`, `.sql`) triggers [`audit_file`](src/uniwatch/watcher.py):

1. **Syntax & Delimiter Balance** ([`src/uniwatch/parsers.py`](src/uniwatch/parsers.py)):
   - `.py`: `ast.parse` (`validate_python_syntax`)
   - `.json`: `json.loads` (`validate_json_syntax`)
   - `.toml`: stdlib `tomllib.loads` (`validate_toml_syntax`)
   - `.yaml` / `.yml`: `yaml.safe_load` if PyYAML is installed, otherwise tab-indentation check (`validate_yaml_syntax`)
   - `.sql`: quote, comment, and parenthesis balance (`validate_sql_syntax`)
   - `.kt` / `.kts` / `.rs`: tokenizer-level delimiter, string, comment, and Rust lifetime balancer (`validate_delimiter_balance`)
2. **Law-000 Invariants** ([`check_univerify_invariants`](src/uniwatch/sentinel.py)): Delegates to `univerify.invariants.InvariantGuard.check_code` (falling back to `@Suppress` / `@SuppressWarnings` detection if `univerify` is not installed).
3. **Mission Drift Check** ([`check_unibeacon_drift`](src/uniwatch/sentinel.py)): Queries `unimemory.engine.get_engine().check_drift(...)` when `unimemory` is available.
4. **Work Lease Contention** ([`check_unibus_lease`](src/uniwatch/sentinel.py)): Queries `UniBus.list_leases(active_only=True)` for matching relative/absolute `resource_id`s and surfaces active lease holders as warnings.

On audit failure, [`dispatch_reflex_alert`](src/uniwatch/sentinel.py) publishes a `CRITICAL` `watch.syntax_violation` event to UniBus and dispatches a rate-limited (`_NOTIFY_COOLDOWN_SECONDS = 2.0`), non-blocking `notify-send` desktop notification when `DISPLAY` or `WAYLAND_DISPLAY` is present.

## CLI Usage

Entrypoint defined in [`pyproject.toml`](pyproject.toml) (`uniwatch = "uniwatch.cli:main"`):

```bash
# Pre-flight audit on a single file or directory tree
uniwatch check src/main.kt
uniwatch check src/ --json

# Continuous inotify watcher daemon
uniwatch watch /path/to/repo --debounce 50

# Kernel capacity and status diagnostics
uniwatch doctor
uniwatch status
```

## Runtime Requirements & Honest Limitations

- **Requirements**: Python `>=3.10`, `typer>=0.12.0`, `rich>=13.7.0`, `pydantic>=2.7.0`, plus sibling packages `univerify>=2026.1.0`, `unimemory>=2026.1.0`, and `unibus>=2026.1.0`.
- **Linux `inotify` Capacity**: [`NativeInotify`](src/uniwatch/inotify.py) binds `libc.so.6` via `ctypes` (`inotify_init1`, `inotify_add_watch`, `inotify_rm_watch`). Large trees can hit `ENOSPC` if `/proc/sys/fs/inotify/max_user_watches` is too low (`doctor()` flags `HEALTHY` when `inotify_available and max_watches > 8192`, and `kernel_capacity_sufficient` at `>= 65536`).
- **Non-Linux Fallback**: On Windows/macOS (or when `libc.so.6` is unavailable), `WatcherLoop` falls back to `rglob("*")` `st_mtime` polling, which has higher CPU/I/O latency on large trees. Note also that `UniWatchEngine.doctor()` checks for `watchdog.observers` on `win32`.
- **Parser Scope**: Kotlin/Rust validation (`validate_delimiter_balance`) is a lexical delimiter/string/comment balancer, not a full compiler AST parser. YAML validation falls back to tab-indentation checks if `PyYAML` is absent.
- **Safety Bounds**: Symlinks and paths escaping `root_dir` are skipped; files larger than `MAX_SCAN_BYTES` (5 MiB) are skipped with a warning.

## Further Documentation

- [`src/uniwatch/README.md`](src/uniwatch/README.md) — Module-by-module implementation reference.
- [`tests/`](tests/) — Unit, inotify, parser, sentinel, and cross-platform test suites (`pytest`).
