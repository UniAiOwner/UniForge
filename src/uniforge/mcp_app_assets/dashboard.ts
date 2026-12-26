import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps';
import { z } from 'zod';

type DoctorCheck = {
  name?: string;
  passed?: boolean;
  details?: string;
};

type TaskItem = {
  task_id: string;
  title: string;
  status: string;
  level?: string;
  subsystem?: string;
};

type DashboardPayload = {
  workspace?: string;
  project_name?: string;
  initialized?: boolean;
  doctor?: {
    passed?: number;
    total?: number;
    checks?: DoctorCheck[];
  };
  dag?: {
    completed?: number;
    in_progress?: number;
    ready?: number;
    pending?: number;
    blocked?: number;
    constraints?: string[];
    active_tasks?: TaskItem[];
    recent_completed?: TaskItem[];
  };
  git_status?: {
    clean?: boolean;
    changed?: number;
    is_git?: boolean;
  };
  checkpoint?: {
    status?: string;
    task_id?: string;
    goal?: string;
    current_step?: string;
  };
  unireview?: {
    repository_uqi?: number;
    files_reviewed?: number;
    critical_count?: number;
    high_count?: number;
  };
  message?: string;
};

const app = new App({ name: 'UniForge', version: '2.0.0' }, {});
const AUX_PANE_SCHEMA = z.object({ isError: z.boolean().optional() }).passthrough();

let currentWorkspace: string | undefined;
let currentOffset = 0;
let autoRefreshEnabled = false;
let autoRefreshTimer: number | undefined;
let isBusy = false;
let filterIssuesOnly = false;
let filterQuery = '';
const PAGE_SIZE = 25;

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className?: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function setStatus(msg: string, isError = false): void {
  const banner = document.getElementById('status-banner');
  if (!banner) return;
  banner.textContent = msg;
  banner.className = isError ? 'banner error' : 'banner';
  banner.style.display = msg ? 'block' : 'none';
}

function setButtonsDisabled(disabled: boolean): void {
  isBusy = disabled;
  document.querySelectorAll<HTMLButtonElement>('button[data-action]').forEach((btn) => {
    btn.disabled = disabled;
  });
}

function statusPillClass(status: string): string {
  if (status === 'COMPLETED' || status === 'READY') return 'pill ok';
  if (status === 'IN_PROGRESS' || status === 'PENDING') return 'pill warn';
  return 'pill';
}

function toggleAutoRefresh(): void {
  autoRefreshEnabled = !autoRefreshEnabled;
  if (autoRefreshTimer !== undefined) {
    window.clearInterval(autoRefreshTimer);
    autoRefreshTimer = undefined;
  }
  if (autoRefreshEnabled) {
    autoRefreshTimer = window.setInterval(() => {
      if (!isBusy) void refreshQuietly();
    }, 8000);
  }
  const btn = document.getElementById('live-toggle');
  if (btn) {
    btn.textContent = autoRefreshEnabled ? 'Live 8s: ON' : 'Live 8s: OFF';
    btn.className = autoRefreshEnabled ? 'btn primary' : 'btn';
  }
}

async function refreshQuietly(): Promise<void> {
  try {
    const res = await app.callServerTool({
      name: 'uniforge_dashboard',
      arguments: currentWorkspace ? { workspace: currentWorkspace } : {},
    });
    const sc = (res as { structuredContent?: DashboardPayload }).structuredContent;
    if (sc) renderDashboard(sc);
  } catch {
    // Keep silent during background polling
  }
}

function renderTaskRow(task: TaskItem, canMessage: boolean): HTMLLIElement {
  const li = el('li', 'task-row');
  const top = el('div', 'row-between');
  const left = el('div', 'task-meta');
  left.appendChild(el('span', statusPillClass(task.status), task.status));
  if (task.level) left.appendChild(el('span', 'pill', task.level));
  left.appendChild(el('span', 'mono muted', task.task_id));
  top.appendChild(left);

  const btns = el('div', 'task-actions');
  if (task.status === 'READY') {
    const startBtn = el('button', 'btn primary', 'Start');
    startBtn.dataset.action = 'task';
    startBtn.addEventListener('click', () => void callTaskTool('app_start_task', task.task_id));
    btns.appendChild(startBtn);
  } else if (task.status === 'IN_PROGRESS') {
    const verifyBtn = el('button', 'btn primary', 'Verify');
    verifyBtn.dataset.action = 'task';
    verifyBtn.addEventListener('click', () => void callTaskTool('app_verify_task', task.task_id));
    btns.appendChild(verifyBtn);
  }
  if (canMessage && (task.status === 'READY' || task.status === 'IN_PROGRESS')) {
    const askBtn = el('button', 'btn', 'Work in Chat');
    askBtn.dataset.action = 'task';
    askBtn.addEventListener('click', () => void sendTaskToChat(task));
    btns.appendChild(askBtn);
  }
  top.appendChild(btns);
  li.appendChild(top);
  li.appendChild(el('div', 'task-title', task.title));
  return li;
}

function renderDashboard(data: DashboardPayload | undefined): void {
  if (!data) return;
  if (data.workspace) currentWorkspace = data.workspace;

  const root = document.getElementById('dashboard-root');
  if (!root) return;
  root.replaceChildren();

  const canMessage = Boolean((app.getHostCapabilities() as { message?: unknown } | undefined)?.message);

  // Header
  const header = el('div', 'card header-card');
  const titleRow = el('div', 'row-between');
  const titleWrap = el('div');
  titleWrap.appendChild(el('h2', 'title', data.project_name || 'UniForge'));
  titleWrap.appendChild(el('div', 'muted mono', data.workspace || 'No workspace selected'));
  titleRow.appendChild(titleWrap);

  const badgeRow = el('div', 'task-meta');
  badgeRow.appendChild(
    el(
      'span',
      data.initialized ? 'pill ok' : 'pill warn',
      data.initialized ? 'GOVERNANCE ACTIVE' : 'NOT INITIALIZED',
    ),
  );
  if (data.git_status?.is_git) {
    badgeRow.appendChild(
      el(
        'span',
        data.git_status.clean ? 'pill ok' : 'pill warn',
        data.git_status.clean ? 'GIT CLEAN' : `GIT: ${data.git_status.changed ?? 0} changed`,
      ),
    );
  }
  titleRow.appendChild(badgeRow);
  header.appendChild(titleRow);

  const actions = el('div', 'actions');
  const btnConfigs: Array<{ id: string; label: string; primary?: boolean }> = [
    { id: 'refresh', label: 'Refresh' },
    { id: 'activate', label: 'Activate', primary: true },
    { id: 'next_task', label: 'Start Next Ready' },
    { id: 'doctor', label: 'Run Doctor' },
    { id: 'unireview', label: 'Run UniReview' },
  ];
  for (const cfg of btnConfigs) {
    const btn = el('button', cfg.primary ? 'btn primary' : 'btn', cfg.label);
    btn.dataset.action = cfg.id;
    btn.addEventListener('click', () => void handleAction(cfg.id));
    actions.appendChild(btn);
  }
  const liveBtn = el(
    'button',
    autoRefreshEnabled ? 'btn primary' : 'btn',
    autoRefreshEnabled ? 'Live 8s: ON' : 'Live 8s: OFF',
  );
  liveBtn.id = 'live-toggle';
  liveBtn.addEventListener('click', toggleAutoRefresh);
  actions.appendChild(liveBtn);

  header.appendChild(actions);
  root.appendChild(header);

  const grid = el('div', 'grid');

  // Task DAG Summary Card
  const dagCard = el('div', 'card');
  dagCard.appendChild(el('h3', 'card-title', 'UniGov Task DAG'));
  const stats = el('div', 'stats-row-5');
  const dag = data.dag || {};
  const statItems: Array<[string, number]> = [
    ['Active', dag.in_progress ?? 0],
    ['Ready', dag.ready ?? 0],
    ['Pending', dag.pending ?? 0],
    ['Blocked', dag.blocked ?? 0],
    ['Done', dag.completed ?? 0],
  ];
  for (const [label, val] of statItems) {
    const box = el('div', 'stat-box');
    box.appendChild(el('div', 'stat-val', String(val)));
    box.appendChild(el('div', 'muted', label));
    stats.appendChild(box);
  }
  dagCard.appendChild(stats);
  const constraints = dag.constraints || [];
  if (constraints.length > 0) {
    const cList = el('ul', 'list');
    for (const c of constraints.slice(0, 3)) {
      cList.appendChild(el('li', 'muted', `• ${c}`));
    }
    dagCard.appendChild(cList);
  }
  grid.appendChild(dagCard);

  // Checkpoint & Drift Card
  const cpCard = el('div', 'card');
  const cpHead = el('div', 'row-between');
  cpHead.appendChild(el('h3', 'card-title', 'Checkpoint & Drift'));
  const cpStatus = data.checkpoint?.status || 'NONE';
  cpHead.appendChild(
    el('span', cpStatus === 'NONE' || cpStatus === 'COMPLETED' ? 'pill ok' : 'pill warn', cpStatus),
  );
  cpCard.appendChild(cpHead);
  if (data.checkpoint?.task_id) {
    cpCard.appendChild(el('div', 'mono muted', `Task: ${data.checkpoint.task_id}`));
    if (data.checkpoint.goal) cpCard.appendChild(el('div', 'task-title', data.checkpoint.goal));
    if (data.checkpoint.current_step) {
      cpCard.appendChild(el('div', 'muted', `Step: ${data.checkpoint.current_step}`));
    }
  } else {
    cpCard.appendChild(el('p', 'muted', 'No interrupted checkpoint pending.'));
  }
  grid.appendChild(cpCard);

  // Doctor Card
  const docCard = el('div', 'card');
  const docHead = el('div', 'row-between');
  docHead.appendChild(el('h3', 'card-title', '20-Pillar Doctor'));
  const passed = data.doctor?.passed ?? 0;
  const total = data.doctor?.total ?? 0;
  docHead.appendChild(
    el('span', total > 0 && passed === total ? 'pill ok' : 'pill warn', `${passed}/${total}`),
  );
  docCard.appendChild(docHead);
  const checks = data.doctor?.checks || [];
  if (checks.length > 0) {
    const list = el('ul', 'list');
    for (const c of checks.slice(0, 5)) {
      const li = el('li', 'list-item');
      li.appendChild(el('span', c.passed ? 'dot ok' : 'dot err', c.passed ? '✓' : '✗'));
      li.appendChild(el('span', 'item-name', c.name || 'Pillar'));
      list.appendChild(li);
    }
    if (checks.length > 5) {
      list.appendChild(el('li', 'muted', `+${checks.length - 5} more pillars`));
    }
    docCard.appendChild(list);
  } else {
    docCard.appendChild(el('p', 'muted', 'Click "Run Doctor" for live 20-pillar diagnostics.'));
  }
  grid.appendChild(docCard);

  // UniReview Card
  const revCard = el('div', 'card');
  const revHead = el('div', 'row-between');
  revHead.appendChild(el('h3', 'card-title', 'UniReview UQI'));
  const uqi = data.unireview?.repository_uqi;
  revHead.appendChild(
    el('span', uqi !== undefined && uqi >= 9.0 ? 'pill ok' : 'pill', uqi !== undefined ? `${uqi}/10` : 'N/A'),
  );
  revCard.appendChild(revHead);
  if (data.unireview) {
    revCard.appendChild(
      el(
        'p',
        'muted',
        `Files: ${data.unireview.files_reviewed ?? 0} · Critical: ${data.unireview.critical_count ?? 0} · High: ${data.unireview.high_count ?? 0}`,
      ),
    );
  } else {
    revCard.appendChild(el('p', 'muted', 'Run UniReview to compute 10-dimension UQI.'));
  }
  const detailsBtn = el('button', 'btn', 'Load File Details');
  detailsBtn.dataset.action = 'details';
  detailsBtn.addEventListener('click', () => void loadDetails(0));
  revCard.appendChild(detailsBtn);
  grid.appendChild(revCard);

  root.appendChild(grid);

  // Live Task Queue + In-UI Plan Ingest Panel
  const queueCard = el('div', 'card section-card');
  const qHead = el('div', 'row-between');
  qHead.appendChild(el('h3', 'card-title', 'Live Task Queue'));
  const activeTasks = dag.active_tasks || [];
  qHead.appendChild(el('span', 'pill', `${activeTasks.length} open`));
  queueCard.appendChild(qHead);

  const ingestRow = el('div', 'ingest-row');
  const pathInput = el('input', 'input');
  pathInput.type = 'text';
  pathInput.placeholder = 'Plan or doc path (e.g. PLANNING/antigravity_plan)';
  pathInput.id = 'ingest-path-input';
  const ingestBtn = el('button', 'btn', 'Ingest Plan');
  ingestBtn.dataset.action = 'ingest';
  ingestBtn.addEventListener('click', () => void ingestPlan(pathInput.value));
  ingestRow.appendChild(pathInput);
  ingestRow.appendChild(ingestBtn);
  queueCard.appendChild(ingestRow);

  if (activeTasks.length > 0) {
    const tList = el('ul', 'task-list');
    for (const t of activeTasks) {
      tList.appendChild(renderTaskRow(t, canMessage));
    }
    queueCard.appendChild(tList);
  } else {
    queueCard.appendChild(
      el('p', 'muted', 'No open tasks in DAG. Enter a plan path above and click "Ingest Plan".'),
    );
  }

  const recentDone = dag.recent_completed || [];
  if (recentDone.length > 0) {
    queueCard.appendChild(el('h4', 'sub-title', 'Recent Completed'));
    const dList = el('ul', 'list');
    for (const t of recentDone) {
      const li = el('li', 'list-item');
      li.appendChild(el('span', 'dot ok', '✓'));
      li.appendChild(el('span', 'mono muted', t.task_id));
      li.appendChild(el('span', 'item-name', t.title));
      dList.appendChild(li);
    }
    queueCard.appendChild(dList);
  }
  root.appendChild(queueCard);

  if (data.message) setStatus(data.message);
}

async function ingestPlan(docPath: string): Promise<void> {
  const cleaned = docPath.trim();
  if (!cleaned) {
    setStatus('Enter a markdown plan/doc path to ingest.', true);
    return;
  }
  setButtonsDisabled(true);
  setStatus(`Ingesting ${cleaned}...`);
  try {
    const args: Record<string, string> = { path: cleaned };
    if (currentWorkspace) args.workspace = currentWorkspace;
    const res = await app.callServerTool({ name: 'app_ingest_plan', arguments: args });
    const sc = (res as { structuredContent?: DashboardPayload }).structuredContent;
    if (sc) renderDashboard(sc);
  } catch (err) {
    setStatus(`Ingest failed: ${String(err)}`, true);
  } finally {
    setButtonsDisabled(false);
  }
}

async function callTaskTool(toolName: string, taskId: string): Promise<void> {
  setButtonsDisabled(true);
  setStatus(`Running ${toolName} on ${taskId}...`);
  try {
    const args: Record<string, string> = { task_id: taskId };
    if (currentWorkspace) args.workspace = currentWorkspace;
    const res = await app.callServerTool({ name: toolName, arguments: args });
    const sc = (res as { structuredContent?: DashboardPayload }).structuredContent;
    if (sc) renderDashboard(sc);
  } catch (err) {
    setStatus(`Task error: ${String(err)}`, true);
  } finally {
    setButtonsDisabled(false);
  }
}

async function sendTaskToChat(task: TaskItem): Promise<void> {
  try {
    await app.sendMessage({
      role: 'user',
      content: [
        {
          type: 'text',
          text: `Work on UniForge task ${task.task_id} (${task.status}): ${task.title}`,
        },
      ],
    });
    setStatus(`Sent ${task.task_id} to chat.`);
  } catch (err) {
    setStatus(`Could not send message: ${String(err)}`, true);
  }
}

async function openFileInPane(absPath: string): Promise<void> {
  try {
    const res = await app.request(
      {
        method: 'com.google.antigravity/toggle-aux-pane',
        params: { tabType: 'fileView', uri: `file://${absPath}` },
      },
      AUX_PANE_SCHEMA,
    );
    if (res.isError) {
      setStatus(`Could not open ${absPath} in side pane.`, true);
    }
  } catch (err) {
    setStatus(`File preview unavailable: ${String(err)}`, true);
  }
}

async function handleAction(action: string): Promise<void> {
  setButtonsDisabled(true);
  setStatus(`Running ${action}...`);
  try {
    const toolMap: Record<string, string> = {
      refresh: 'uniforge_dashboard',
      activate: 'app_activate_workspace',
      next_task: 'app_start_next_task',
      doctor: 'app_run_doctor',
      unireview: 'app_run_unireview',
    };
    const toolName = toolMap[action] || 'uniforge_dashboard';
    const res = await app.callServerTool({
      name: toolName,
      arguments: currentWorkspace ? { workspace: currentWorkspace } : {},
    });
    const sc = (res as { structuredContent?: DashboardPayload }).structuredContent;
    if (sc) renderDashboard(sc);
    if (!sc?.message) setStatus(`${action} completed.`);
  } catch (err) {
    setStatus(`Error running ${action}: ${String(err)}`, true);
  } finally {
    setButtonsDisabled(false);
  }
}

async function loadDetails(offset: number): Promise<void> {
  const panel = document.getElementById('details-panel');
  if (!panel) return;
  setButtonsDisabled(true);
  setStatus('Loading UniReview details...');
  try {
    const res = await app.callServerTool({
      name: 'app_get_unireview_details',
      arguments: {
        workspace: currentWorkspace || '.',
        offset,
        limit: PAGE_SIZE,
        only_issues: filterIssuesOnly,
        query: filterQuery,
      },
    });
    const sc = (res as {
      structuredContent?: {
        total?: number;
        offset?: number;
        items?: Array<{
          file_path: string;
          abs_path?: string;
          overall_score: number;
          findings_count: number;
        }>;
      };
    }).structuredContent;
    panel.replaceChildren();
    if (!sc || !sc.items) {
      panel.appendChild(el('p', 'muted', 'No details available.'));
      return;
    }
    currentOffset = sc.offset ?? offset;
    const card = el('div', 'card');
    card.appendChild(
      el(
        'h3',
        'card-title',
        `Files (${sc.items.length === 0 ? 0 : currentOffset + 1}–${currentOffset + sc.items.length} of ${sc.total ?? sc.items.length})`,
      ),
    );

    const filterRow = el('div', 'ingest-row');
    const qInput = el('input', 'input');
    qInput.type = 'text';
    qInput.placeholder = 'Filter by path...';
    qInput.value = filterQuery;
    const chkLabel = el('label', 'muted check-label');
    const chk = el('input');
    chk.type = 'checkbox';
    chk.checked = filterIssuesOnly;
    chkLabel.appendChild(chk);
    chkLabel.appendChild(document.createTextNode(' Issues only'));
    const applyBtn = el('button', 'btn', 'Filter');
    applyBtn.dataset.action = 'filter';
    applyBtn.addEventListener('click', () => {
      filterQuery = qInput.value;
      filterIssuesOnly = chk.checked;
      void loadDetails(0);
    });
    filterRow.appendChild(qInput);
    filterRow.appendChild(chkLabel);
    filterRow.appendChild(applyBtn);
    card.appendChild(filterRow);

    const list = el('ul', 'list');
    for (const item of sc.items) {
      const li = el('li', 'list-item row-between');
      const linkBtn = el('button', 'link-btn mono', item.file_path);
      if (item.abs_path) {
        const targetAbs = item.abs_path;
        linkBtn.addEventListener('click', () => void openFileInPane(targetAbs));
      }
      li.appendChild(linkBtn);
      li.appendChild(
        el(
          'span',
          item.overall_score >= 9.5 ? 'pill ok' : 'pill',
          `${item.overall_score} (${item.findings_count} findings)`,
        ),
      );
      list.appendChild(li);
    }
    card.appendChild(list);

    const pager = el('div', 'actions');
    if (currentOffset > 0) {
      const prev = el('button', 'btn', 'Prev');
      prev.addEventListener('click', () => void loadDetails(Math.max(0, currentOffset - PAGE_SIZE)));
      pager.appendChild(prev);
    }
    if ((sc.total ?? 0) > currentOffset + sc.items.length) {
      const next = el('button', 'btn', 'Next');
      next.addEventListener('click', () => void loadDetails(currentOffset + PAGE_SIZE));
      pager.appendChild(next);
    }
    card.appendChild(pager);
    panel.appendChild(card);
    setStatus('');
  } catch (err) {
    setStatus(`Failed to load details: ${String(err)}`, true);
  } finally {
    setButtonsDisabled(false);
  }
}

app.ontoolinput = () => {
  setStatus('Loading UniForge workspace...');
};

app.ontoolresult = (result) => {
  setStatus('');
  renderDashboard((result as { structuredContent?: DashboardPayload }).structuredContent);
};

app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function init(): Promise<void> {
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
}

void init();
