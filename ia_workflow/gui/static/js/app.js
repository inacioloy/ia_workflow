/* IA Workflow — Frontend Application */

document.addEventListener('DOMContentLoaded', () => {

  // =====================================================================
  // Theme (claro/escuro)
  // =====================================================================
  const themeToggleBtn = document.getElementById('btn-theme-toggle');
  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    themeToggleBtn.innerText = theme === 'dark' ? '☀️' : '🌙';
  }
  (function initTheme() {
    let saved = null;
    try { saved = localStorage.getItem('iaw-theme'); } catch { /* ignore */ }
    const preferred = saved || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    applyTheme(preferred);
  })();
  themeToggleBtn.addEventListener('click', () => {
    const current = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    const next = current === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    try { localStorage.setItem('iaw-theme', next); } catch { /* ignore */ }
  });

  // =====================================================================
  // Navigation
  // =====================================================================
  const navItems = document.querySelectorAll('.nav-item');
  const sections = document.querySelectorAll('.section');

  function goToSection(targetId) {
    navItems.forEach(nav => nav.classList.remove('active'));
    sections.forEach(sec => sec.classList.remove('active'));
    const navItem = document.querySelector(`.nav-item[data-target="${targetId}"]`);
    if (navItem) navItem.classList.add('active');
    document.getElementById(targetId).classList.add('active');

    if (targetId === 'tools-section') { loadTasks(); loadTeamsStatus(); }
    if (targetId === 'skills-section') loadSkills();
    if (targetId === 'settings-section') loadConfig();
    if (targetId === 'help-section') loadDocsList();
  }

  navItems.forEach(item => {
    item.addEventListener('click', (e) => {
      e.preventDefault();
      goToSection(item.getAttribute('data-target'));
    });
  });

  // Links internos (ex: "vá em Configurações" dentro de um card).
  document.querySelectorAll('[data-nav]').forEach(el => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      goToSection(el.getAttribute('data-nav'));
    });
  });

  // =====================================================================
  // Status de conexão com o servidor local
  // =====================================================================
  const connDot = document.getElementById('connection-dot');
  async function pingServer() {
    try {
      await fetch('/api/config', { method: 'GET' });
      connDot.classList.remove('offline');
      connDot.classList.add('online');
    } catch {
      connDot.classList.remove('online');
      connDot.classList.add('offline');
    }
  }
  pingServer();
  setInterval(pingServer, 15000);

  // =====================================================================
  // Modals
  // =====================================================================
  function openModal(id) { document.getElementById(id).classList.add('open'); }
  function closeModal(modal) { modal.classList.remove('open'); }

  document.querySelectorAll('.close-modal').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      closeModal(btn.closest('.modal'));
    });
  });

  window.addEventListener('click', (e) => {
    document.querySelectorAll('.modal').forEach(modal => {
      if (e.target === modal) closeModal(modal);
    });
  });

  // =====================================================================
  // Toasts
  // =====================================================================
  window.showToast = function (message, type = 'success', url = null) {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    if (url) {
      const span = document.createElement('span');
      span.innerText = message;
      const link = document.createElement('a');
      link.href = url;
      link.target = '_blank';
      link.className = 'toast-link';
      link.innerText = 'Abrir no GitLab ↗';
      toast.appendChild(span);
      toast.appendChild(document.createElement('br'));
      toast.appendChild(link);
    } else {
      toast.innerText = message;
    }
    container.appendChild(toast);
    const duration = url ? 8000 : 3000;
    setTimeout(() => {
      toast.style.animation = 'slideOut 0.3s forwards';
      setTimeout(() => toast.remove(), 300);
    }, duration);
  };

  // =====================================================================
  // API helpers
  // =====================================================================
  async function api(method, url, body = null, timeoutMs = 120000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const opts = { method, headers: { 'Content-Type': 'application/json' }, signal: controller.signal };
      if (body) opts.body = JSON.stringify(body);
      const res = await fetch(url, opts);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Erro HTTP ${res.status}`);
      }
      return await res.json();
    } catch (err) {
      if (err.name === 'AbortError') {
        throw new Error('A requisição demorou demais e foi cancelada (servidor local não respondeu). Tente novamente.');
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }

  // =====================================================================
  // Section: Workflow Dev
  // =====================================================================
  const btnNewTask = document.getElementById('btn-new-task');
  const btnNewEvidence = document.getElementById('btn-new-evidence');
  const btnFinishTask = document.getElementById('btn-finish-task');
  const btnFinishEvidence = document.getElementById('btn-finish-evidence');

  const formNewTask = document.getElementById('form-new-task');
  const taskRecordingCheck = document.getElementById('task-recording');
  const taskRecordingOptions = document.getElementById('task-recording-options');
  const taskShotInterval = document.getElementById('task-shot-interval');
  const taskShotIntervalVal = document.getElementById('task-shot-interval-val');

  btnNewTask.addEventListener('click', () => { formNewTask.reset(); openModal('modal-new-task'); });

  const formNewEvidence = document.getElementById('form-new-evidence');
  const evidenceShotInterval = document.getElementById('evidence-shot-interval');
  const evidenceShotIntervalVal = document.getElementById('evidence-shot-interval-val');

  btnNewEvidence.addEventListener('click', () => { formNewEvidence.reset(); openModal('modal-new-evidence'); });

  evidenceShotInterval.addEventListener('input', (e) => {
    evidenceShotIntervalVal.innerText = e.target.value;
  });

  formNewEvidence.addEventListener('submit', async (e) => {
    e.preventDefault();
    const data = {
      iid: parseInt(document.getElementById('evidence-iid').value),
      project_id: document.getElementById('evidence-project').value || null,
      shot_interval: parseInt(evidenceShotInterval.value),
      monitor: parseInt(document.getElementById('evidence-monitor').value),
    };
    try {
      const result = await api('POST', '/api/evidence/start', data);
      showToast('Gravação de evidências iniciada!', 'success', result.web_url);
      closeModal(document.getElementById('modal-new-evidence'));
      checkRecordingStatus();
    } catch (err) { showToast(err.message, 'error'); }
  });

  taskRecordingCheck.addEventListener('change', (e) => {
    taskRecordingOptions.classList.toggle('hidden', !e.target.checked);
  });

  taskShotInterval.addEventListener('input', (e) => {
    taskShotIntervalVal.innerText = e.target.value;
  });

  formNewTask.addEventListener('submit', async (e) => {
    e.preventDefault();
    const data = {
      title: document.getElementById('task-title').value,
      kind: document.getElementById('task-kind').value,
      demanda: document.getElementById('task-demanda').checked,
      recording: document.getElementById('task-recording').checked,
      shot_interval: parseInt(taskShotInterval.value),
      monitor: parseInt(document.getElementById('task-monitor').value),
    };
    try {
      const result = await api('POST', '/api/tasks', data);
      showToast('Task criada com sucesso!', 'success', result.web_url);
      closeModal(document.getElementById('modal-new-task'));
      checkRecordingStatus();
    } catch (err) { showToast(err.message, 'error'); }
  });

  // ----- Recording Status -----
  let recordingTimerInterval;
  let ws;

  async function checkRecordingStatus() {
    try {
      const data = await api('GET', '/api/recording/status');
      if (data && data.iid) {
        showRecordingPanel(data);
        const isEvidence = data.mode === 'evidence';
        btnFinishTask.disabled = isEvidence;
        btnFinishEvidence.disabled = !isEvidence;
      } else {
        hideRecordingPanel();
        btnFinishTask.disabled = true;
        btnFinishEvidence.disabled = true;
      }
    } catch {
      hideRecordingPanel();
      btnFinishTask.disabled = true;
      btnFinishEvidence.disabled = true;
    }
  }

  function showRecordingPanel(data) {
    document.getElementById('recording-status-card').classList.remove('hidden');
    document.getElementById('recording-task-title').innerText = data.title || `#${data.iid}`;
    document.getElementById('recording-screenshots-count').innerText = data.screenshot_count || 0;

    const start = new Date(data.started_at);
    clearInterval(recordingTimerInterval);
    recordingTimerInterval = setInterval(() => {
      const diff = Math.floor((Date.now() - start.getTime()) / 1000);
      const h = String(Math.floor(diff / 3600)).padStart(2, '0');
      const m = String(Math.floor((diff % 3600) / 60)).padStart(2, '0');
      const s = String(diff % 60).padStart(2, '0');
      document.getElementById('recording-timer').innerText = `${h}:${m}:${s}`;
    }, 1000);

    connectWebSocket();
    loadScreenshots();
  }

  function hideRecordingPanel() {
    document.getElementById('recording-status-card').classList.add('hidden');
    clearInterval(recordingTimerInterval);
    if (ws) { ws.close(); ws = null; }
  }

  function connectWebSocket() {
    if (ws && ws.readyState === WebSocket.OPEN) return;
    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${protocol}//${location.host}/ws/recording`);
    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.active) {
        document.getElementById('recording-screenshots-count').innerText = msg.screenshot_count || 0;
        loadScreenshots();
      } else {
        hideRecordingPanel();
        btnFinishTask.disabled = true;
        btnFinishEvidence.disabled = true;
      }
    };
    ws.onerror = () => {};
    ws.onclose = () => { ws = null; };
  }

  async function loadScreenshots() {
    try {
      const files = await api('GET', '/api/recording/screenshots');
      const grid = document.getElementById('screenshot-preview');
      grid.innerHTML = '';
      const recent = files.slice(-4);
      recent.forEach(f => {
        const img = document.createElement('img');
        img.src = `/api/recording/screenshot/${f}`;
        img.alt = f;
        img.loading = 'lazy';
        grid.appendChild(img);
      });
    } catch { /* silently ignore */ }
  }

  document.getElementById('btn-stop-recording').addEventListener('click', () => {
    if (!btnFinishTask.disabled) btnFinishTask.click();
    else if (!btnFinishEvidence.disabled) btnFinishEvidence.click();
  });

  document.getElementById('btn-cancel-recording').addEventListener('click', async () => {
    const ok = window.confirm(
      'Cancelar a gravação ativa? Os screenshots serão descartados e NADA será enviado ao GitLab.'
    );
    if (!ok) return;
    try {
      await api('POST', '/api/recording/cancel', {});
      showToast('Gravação cancelada.');
      hideRecordingPanel();
      btnFinishTask.disabled = true;
      btnFinishEvidence.disabled = true;
    } catch (err) { showToast(err.message, 'error'); }
  });

  btnFinishTask.addEventListener('click', async () => {
    try {
      const data = await api('GET', '/api/recording/status');
      if (data && data.iid) {
        document.getElementById('finish-iid').value = data.iid;
        document.getElementById('finish-title').value = data.title || '';
        document.getElementById('finish-summary').value = '';
        setAiStatus(null);
        document.getElementById('form-finish-task').setAttribute('data-action', 'task');
        openModal('modal-finish-task');
      }
    } catch (e) { showToast('Erro ao buscar status da gravação', 'error'); }
  });

  btnFinishEvidence.addEventListener('click', async () => {
    try {
      const data = await api('GET', '/api/recording/status');
      if (data && data.iid) {
        document.getElementById('finish-iid').value = data.iid;
        document.getElementById('finish-title').value = data.title || '';
        document.getElementById('finish-summary').value = '';
        setAiStatus(null);
        document.getElementById('form-finish-task').setAttribute('data-action', 'evidence');
        openModal('modal-finish-task');
      }
    } catch (e) { showToast('Erro ao buscar status da gravação', 'error'); }
  });

  const formFinishTask = document.getElementById('form-finish-task');
  const finishAttach = document.getElementById('finish-attach');
  const finishMaxAttachGroup = document.getElementById('finish-max-attach-group');

  finishAttach.addEventListener('change', (e) => {
    finishMaxAttachGroup.classList.toggle('hidden', !e.target.checked);
  });

  const aiStatusEl = document.getElementById('finish-ai-status');
  const btnSuggestAi = document.getElementById('btn-suggest-ai');
  const btnSubmitFinish = document.getElementById('btn-submit-finish');

  function setAiStatus(kind, html) {
    // kind: 'pending' | 'success' | 'error' | null (null esconde)
    if (!kind) { aiStatusEl.classList.add('hidden'); aiStatusEl.innerHTML = ''; return; }
    aiStatusEl.className = `ai-status ${kind}`;
    aiStatusEl.innerHTML = html;
  }

  function setFinishModalBusy(busy, { suggestOnly = false } = {}) {
    btnSuggestAi.disabled = busy;
    if (!suggestOnly) {
      btnSubmitFinish.disabled = busy;
      document.getElementById('finish-title').disabled = busy;
      document.getElementById('finish-summary').disabled = busy;
    }
  }

  btnSuggestAi.addEventListener('click', async () => {
    setFinishModalBusy(true, { suggestOnly: true });
    document.getElementById('finish-title').disabled = true;
    document.getElementById('finish-summary').disabled = true;
    setAiStatus('pending', '<span class="spinner sm"></span> Gerando sugestão com IA... pode levar até 1 minuto.');
    try {
      const result = await api('GET', '/api/recording/suggest');
      const gotTitle = !!result.title;
      const gotSummary = !!result.summary;
      if (!gotTitle && !gotSummary) {
        setAiStatus('error', '⚠️ Não foi possível gerar sugestão agora (motor de IA indisponível ou sem resposta no formato esperado). Preencha manualmente.');
      } else {
        if (gotTitle) document.getElementById('finish-title').value = result.title;
        if (gotSummary) document.getElementById('finish-summary').value = result.summary;
        if (gotTitle && gotSummary) {
          setAiStatus('success', '✓ Título e resumo preenchidos pela IA — revise antes de finalizar.');
        } else if (gotSummary) {
          setAiStatus('success', '✓ Resumo preenchido pela IA. Não deu pra gerar um título — preencha ou deixe em branco (mantém o atual).');
        } else {
          setAiStatus('success', '✓ Título preenchido pela IA. Não deu pra gerar um resumo — preencha manualmente se quiser.');
        }
      }
    } catch (err) {
      setAiStatus('error', '⚠️ Erro ao gerar sugestão: ' + escapeHtml(err.message));
    } finally {
      setFinishModalBusy(false, { suggestOnly: true });
      document.getElementById('finish-title').disabled = false;
      document.getElementById('finish-summary').disabled = false;
    }
  });

  formFinishTask.addEventListener('submit', async (e) => {
    e.preventDefault();
    const action = formFinishTask.getAttribute('data-action');
    const iid = document.getElementById('finish-iid').value;
    const url = action === 'evidence' ? `/api/evidence/${iid}/finish` : `/api/tasks/${iid}/finish`;

    const data = {
      title: document.getElementById('finish-title').value || null,
      summary: document.getElementById('finish-summary').value || null,
      attach_screenshots: finishAttach.checked,
      max_attachments: parseInt(document.getElementById('finish-max-attach').value),
    };

    setFinishModalBusy(true);
    if (!data.title && !data.summary) {
      setAiStatus('pending', '<span class="spinner sm"></span> Gerando resumo por IA e finalizando... pode levar até 1 minuto.');
    } else {
      setAiStatus('pending', '<span class="spinner sm"></span> Finalizando...');
    }

    try {
      const result = await api('POST', url, data);
      setAiStatus(null);
      showToast('Finalizado com sucesso!', 'success', result.web_url);
      closeModal(document.getElementById('modal-finish-task'));
      checkRecordingStatus();
    } catch (err) {
      setAiStatus('error', '⚠️ ' + escapeHtml(err.message));
      showToast(err.message, 'error');
    } finally {
      setFinishModalBusy(false);
    }
  });

  // =====================================================================
  // Section: Ferramentas (Task Manager)
  // =====================================================================
  async function loadTasks() {
    try {
      const monthFilter = document.getElementById('task-month-filter').value || '';
      const statusFilter = document.getElementById('task-status-filter').value || 'all';

      const params = new URLSearchParams();
      if (monthFilter) params.append('label', monthFilter);
      params.append('include_open', statusFilter !== 'closed' ? 'true' : 'false');
      const url = `/api/tasks?${params.toString()}`;

      const data = await api('GET', url);

      if (data.username) document.getElementById('tools-username').innerText = data.username;

      const tbody = document.querySelector('#tasks-table tbody');
      tbody.innerHTML = '';

      let items = data.items || [];
      if (statusFilter === 'open') items = items.filter(t => t.state === 'opened');
      if (statusFilter === 'closed') items = items.filter(t => t.state === 'closed');

      if (items.length === 0) {
        document.getElementById('tasks-empty-state').classList.remove('hidden');
        document.getElementById('tasks-table').classList.add('hidden');
      } else {
        document.getElementById('tasks-empty-state').classList.add('hidden');
        document.getElementById('tasks-table').classList.remove('hidden');

        items.forEach(t => {
          const tr = document.createElement('tr');
          const statusBadge = t.state === 'opened'
            ? '<span class="badge primary">Aberta</span>'
            : '<span class="badge success">Fechada</span>';
          const tipo = (t.issue_type || '').toLowerCase() === 'task' ? 'Task' : 'Issue';
          const date = t.created_at ? new Date(t.created_at).toLocaleDateString('pt-BR') : '—';

          tr.innerHTML = `
            <td>#${t.iid}</td>
            <td>${escapeHtml(t.title)}</td>
            <td>${tipo}</td>
            <td><span class="badge warning">${escapeHtml(t.categoria || '—')}</span></td>
            <td>${statusBadge}</td>
            <td>${date}</td>
            <td class="table-actions"></td>
          `;

          if (t.web_url) {
            tr.addEventListener('click', () => window.open(t.web_url, '_blank'));
          }

          if (t.state === 'opened') {
            const actionCell = tr.querySelector('.table-actions');
            const evBtn = document.createElement('button');
            evBtn.className = 'btn btn-outline btn-sm';
            evBtn.innerText = '▶ Evidência';
            evBtn.title = 'Iniciar gravação de evidências para este item';
            evBtn.addEventListener('click', (ev) => {
              ev.stopPropagation();
              document.getElementById('form-new-evidence').reset();
              document.getElementById('evidence-iid').value = t.iid;
              openModal('modal-new-evidence');
            });
            actionCell.appendChild(evBtn);
          }

          tbody.appendChild(tr);
        });
      }
    } catch (e) { showToast('Erro ao carregar tasks: ' + e.message, 'error'); }
  }

  document.getElementById('btn-refresh-tasks').addEventListener('click', loadTasks);
  document.getElementById('task-month-filter').addEventListener('change', loadTasks);
  document.getElementById('task-status-filter').addEventListener('change', loadTasks);

  // =====================================================================
  // Section: Relatórios
  // =====================================================================
  const RELATORIO_GRUPOS = [
    { key: 'task geral', label: '✅ Task geral' },
    { key: 'erro', label: '🐞 Erros (issues)' },
    { key: 'demanda', label: '📦 Demandas' },
  ];
  let lastPgdText = '';

  function renderRelatorioGrupo(titulo, items) {
    if (!items || items.length === 0) return '';
    const rows = items.map(t => `
      <tr data-url="${escapeHtml(t.web_url || '')}">
        <td>#${t.iid}</td>
        <td>${escapeHtml(t.title)}</td>
        <td>${escapeHtml(t.papel || '')}</td>
        <td>${escapeHtml(t.status || '')}</td>
      </tr>
    `).join('');
    return `
      <h4 class="mt-4 mb-2">${titulo} <span class="badge">${items.length}</span></h4>
      <table class="table">
        <thead><tr><th>#ID</th><th>Título</th><th>Papel</th><th>Status</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }

  async function gerarRelatorio() {
    const label = document.getElementById('relatorio-label').value.trim() || null;
    const projectId = document.getElementById('relatorio-project').value.trim() || null;
    const incluirAbertos = document.getElementById('relatorio-incluir-abertos').checked;

    const params = new URLSearchParams();
    if (label) params.append('label', label);
    if (projectId) params.append('project_id', projectId);
    params.append('incluir_abertos', incluirAbertos ? 'true' : 'false');

    const btn = document.getElementById('btn-gerar-relatorio');
    btn.disabled = true;
    btn.innerText = 'Gerando...';
    try {
      const data = await api('GET', `/api/relatorio/tasks?${params.toString()}`);
      lastPgdText = data.pgd_text || '';

      document.getElementById('relatorio-title').innerText = `Relatório ${data.label} — ${data.username}`;
      document.getElementById('relatorio-total').innerText = `${data.total} work item(s) encontrado(s).`;

      let html = RELATORIO_GRUPOS.map(g => renderRelatorioGrupo(g.label, data.fechados[g.key])).join('');
      if (incluirAbertos) html += renderRelatorioGrupo('🔄 Em execução', data.abertos);
      if (!html) html = '<p class="text-muted">Nenhum work item encontrado para esse mês.</p>';

      const groups = document.getElementById('relatorio-groups');
      groups.innerHTML = html;
      groups.querySelectorAll('tr[data-url]').forEach(tr => {
        const url = tr.getAttribute('data-url');
        if (url) {
          tr.style.cursor = 'pointer';
          tr.addEventListener('click', () => window.open(url, '_blank'));
        }
      });

      document.getElementById('relatorio-empty-state').classList.add('hidden');
      document.getElementById('relatorio-results').classList.remove('hidden');
    } catch (e) {
      showToast('Erro ao gerar relatório: ' + e.message, 'error');
    } finally {
      btn.disabled = false;
      btn.innerText = 'Gerar Relatório';
    }
  }

  document.getElementById('btn-gerar-relatorio').addEventListener('click', gerarRelatorio);

  document.getElementById('btn-copy-pgd').addEventListener('click', () => {
    if (!lastPgdText) { showToast('Gere o relatório primeiro.', 'error'); return; }
    navigator.clipboard?.writeText(lastPgdText).then(
      () => showToast('Formato PGD copiado!'),
      () => showToast('Não foi possível copiar automaticamente.', 'error')
    );
  });

  // =====================================================================
  // Section: Skills
  // =====================================================================
  const skillsList = document.getElementById('skills-list');
  const skillsEmptyState = document.getElementById('skills-empty-state');

  function skillBaselineBadge(s) {
    if (!s.has_evals) return '<span class="badge">sem evals</span>';
    if (s.baseline == null) return '<span class="badge warning">evals sem baseline</span>';
    return `<span class="badge success">score: ${s.baseline.toFixed(1)}</span>`;
  }

  async function loadSkills() {
    try {
      const list = await api('GET', '/api/skills');
      skillsList.innerHTML = '';
      skillsEmptyState.classList.toggle('hidden', list.length > 0);

      list.forEach(s => {
        const card = document.createElement('div');
        card.className = 'card';
        card.innerHTML = `
          <div class="card-body flex-between skill-row">
            <div class="skill-info">
              <div class="flex-between" style="justify-content:flex-start; gap:10px;">
                <h3 class="m-0">${escapeHtml(s.name)}</h3>
                ${skillBaselineBadge(s)}
              </div>
              <p class="text-muted mt-2">${escapeHtml(s.description || 'Sem descrição.')}</p>
            </div>
            <div class="skill-actions">
              <label class="switch" title="${s.enabled ? 'Habilitada — usada pelos workflows' : 'Desabilitada — runner ignora e usa a skill padrão'}">
                <input type="checkbox" class="skill-toggle" ${s.enabled ? 'checked' : ''}>
                <span class="switch-slider"></span>
              </label>
              <button class="btn btn-outline btn-sm btn-skill-history">Histórico</button>
              <button class="btn btn-primary btn-sm btn-skill-update">Atualizar</button>
            </div>
          </div>
        `;

        card.querySelector('.skill-toggle').addEventListener('change', async (e) => {
          const enabled = e.target.checked;
          try {
            await api('POST', `/api/skills/${encodeURIComponent(s.name)}/${enabled ? 'enable' : 'disable'}`, {});
            showToast(`Skill '${s.name}' ${enabled ? 'habilitada' : 'desabilitada'}.`);
          } catch (err) {
            e.target.checked = !enabled;
            showToast(err.message, 'error');
          }
        });

        card.querySelector('.btn-skill-history').addEventListener('click', () => openSkillHistory(s.name));

        card.querySelector('.btn-skill-update').addEventListener('click', async (e) => {
          const btn = e.target;
          btn.disabled = true;
          btn.innerText = 'Atualizando...';
          try {
            const result = await api('POST', `/api/skills/${encodeURIComponent(s.name)}/update`, {});
            if (result.applied) {
              showToast(`'${s.name}' atualizada (score: ${result.score != null ? result.score.toFixed(1) : '—'}).`);
            } else {
              showToast(result.reason || 'Atualização bloqueada pela trava de qualidade.', 'error');
            }
            loadSkills();
          } catch (err) {
            showToast(err.message, 'error');
          } finally {
            btn.disabled = false;
            btn.innerText = 'Atualizar';
          }
        });

        skillsList.appendChild(card);
      });
    } catch (e) { showToast('Erro ao carregar skills: ' + e.message, 'error'); }
  }

  document.getElementById('btn-refresh-skills').addEventListener('click', loadSkills);

  async function openSkillHistory(name) {
    document.getElementById('skill-history-title').innerText = `Histórico — ${name}`;
    const tbody = document.querySelector('#skill-history-table tbody');
    tbody.innerHTML = '';
    try {
      const entries = await api('GET', `/api/skills/${encodeURIComponent(name)}/history`);
      document.getElementById('skill-history-empty').classList.toggle('hidden', entries.length > 0);
      document.getElementById('skill-history-table').classList.toggle('hidden', entries.length === 0);
      entries.slice().reverse().forEach(e => {
        const tr = document.createElement('tr');
        const score = e.score != null ? e.score.toFixed(1) : '—';
        const baseline = e.baseline != null ? e.baseline.toFixed(1) : '—';
        const aplicada = e.applied
          ? '<span class="badge success">✓ sim</span>'
          : '<span class="badge danger">✗ bloqueada</span>';
        tr.innerHTML = `<td>${escapeHtml(e.date || '')}</td><td>${escapeHtml(e.author || '')}</td><td>${score}</td><td>${baseline}</td><td>${aplicada}</td>`;
        tbody.appendChild(tr);
      });
    } catch (err) {
      showToast('Erro ao carregar histórico: ' + err.message, 'error');
    }
    openModal('modal-skill-history');
  }

  // =====================================================================
  // Section: Configurações
  // =====================================================================
  async function loadConfig() {
    try {
      const config = await api('GET', '/api/config');

      setVal('cfg_gitlab_url', config.gitlab_url);
      setVal('cfg_gitlab_project', config.gitlab_project);
      document.getElementById('cfg_gitlab_token').placeholder = config.gitlab_token_set
        ? 'Já configurado — deixe em branco para manter'
        : 'Deixe em branco para manter';
      setVal('cfg_default_engine', config.default_engine);
      setVal('cfg_default_model', config.default_model);
      setVal('cfg_recording_summary_model', config.recording_summary_model);

      if (config.recording_shot_interval != null) {
        document.getElementById('cfg_recording_shot_interval').value = config.recording_shot_interval;
        document.getElementById('cfg_recording_shot_interval_val').innerText = `${config.recording_shot_interval}s`;
      }
      if (config.recording_monitor != null) setVal('cfg_recording_monitor', config.recording_monitor);
      setVal('cfg_dev_name', config.dev_name);
      setVal('cfg_relatorio_path', config.relatorio_path);
      setVal('cfg_teams_client_id', config.teams_client_id);
      setVal('cfg_teams_tenant_id', config.teams_tenant_id);
      setVal('cfg_teams_timezone', config.teams_timezone);
    } catch (e) { console.error('Error loading config', e); }
  }

  function setVal(id, val) {
    const el = document.getElementById(id);
    if (el && val != null) el.value = val;
  }

  document.getElementById('cfg_recording_shot_interval').addEventListener('input', (e) => {
    document.getElementById('cfg_recording_shot_interval_val').innerText = `${e.target.value}s`;
  });

  const toggleTokenBtn = document.getElementById('btn-toggle-token');
  const tokenInput = document.getElementById('cfg_gitlab_token');
  toggleTokenBtn.addEventListener('click', () => {
    if (tokenInput.type === 'password') { tokenInput.type = 'text'; toggleTokenBtn.innerText = 'Ocultar'; }
    else { tokenInput.type = 'password'; toggleTokenBtn.innerText = 'Mostrar'; }
  });

  window.saveConfigGroup = async function (group) {
    const payload = {};
    if (group === 'gitlab') {
      payload.gitlab_url = document.getElementById('cfg_gitlab_url').value;
      const token = document.getElementById('cfg_gitlab_token').value;
      if (token) payload.gitlab_token = token;
      payload.gitlab_project = document.getElementById('cfg_gitlab_project').value;
    } else if (group === 'ia') {
      payload.default_engine = document.getElementById('cfg_default_engine').value;
      payload.default_model = document.getElementById('cfg_default_model').value;
      payload.recording_summary_model = document.getElementById('cfg_recording_summary_model').value;
    } else if (group === 'recording') {
      payload.recording_shot_interval = parseInt(document.getElementById('cfg_recording_shot_interval').value);
      payload.recording_monitor = parseInt(document.getElementById('cfg_recording_monitor').value);
    } else if (group === 'dev') {
      payload.dev_name = document.getElementById('cfg_dev_name').value;
      payload.relatorio_path = document.getElementById('cfg_relatorio_path').value;
    } else if (group === 'teams') {
      payload.teams_client_id = document.getElementById('cfg_teams_client_id').value;
      payload.teams_tenant_id = document.getElementById('cfg_teams_tenant_id').value;
      payload.teams_timezone = document.getElementById('cfg_teams_timezone').value;
    }

    try {
      for (const [key, value] of Object.entries(payload)) {
        if (value !== undefined && value !== '') {
          await api('PUT', '/api/config', { key, value });
        }
      }
      showToast('Configurações salvas!');
    } catch (e) { showToast('Erro ao salvar: ' + e.message, 'error'); }
  };

  // =====================================================================
  // Section: Ferramentas (Microsoft Teams)
  // =====================================================================
  const teamsStatusBadge = document.getElementById('teams-status-badge');
  const teamsNotConfigured = document.getElementById('teams-not-configured');
  const teamsLoginBlock = document.getElementById('teams-login-block');
  const teamsAuthBlock = document.getElementById('teams-authenticated-block');
  const teamsDeviceCode = document.getElementById('teams-device-code');
  let teamsLoginPollTimer = null;

  async function loadTeamsStatus() {
    clearInterval(teamsLoginPollTimer);
    teamsDeviceCode.classList.add('hidden');
    try {
      const status = await api('GET', '/api/teams/status');
      teamsNotConfigured.classList.toggle('hidden', status.configured);
      teamsLoginBlock.classList.toggle('hidden', !status.configured || status.authenticated);
      teamsAuthBlock.classList.toggle('hidden', !status.authenticated);

      if (!status.configured) {
        teamsStatusBadge.innerText = 'Não configurado';
        teamsStatusBadge.className = 'badge warning';
      } else if (!status.authenticated) {
        teamsStatusBadge.innerText = 'Não autenticado';
        teamsStatusBadge.className = 'badge warning';
      } else {
        teamsStatusBadge.innerText = 'Conectado';
        teamsStatusBadge.className = 'badge success';
        loadMeetings();
      }
    } catch (e) { console.error('Error loading teams status', e); }
  }

  document.getElementById('btn-teams-login').addEventListener('click', async () => {
    try {
      const res = await api('POST', '/api/teams/login/start', {});
      if (res.already_authenticated) {
        showToast('Já autenticado!');
        loadTeamsStatus();
        return;
      }
      document.getElementById('teams-verification-link').href = res.verification_uri;
      document.getElementById('teams-verification-link').innerText = res.verification_uri;
      document.getElementById('teams-user-code').innerText = res.user_code;
      teamsDeviceCode.classList.remove('hidden');

      clearInterval(teamsLoginPollTimer);
      teamsLoginPollTimer = setInterval(async () => {
        try {
          const st = await api('GET', '/api/teams/login/status');
          if (st.status === 'success') {
            clearInterval(teamsLoginPollTimer);
            showToast(`Autenticado como ${st.name || 'usuário Microsoft'}!`);
            loadTeamsStatus();
          } else if (st.status === 'error') {
            clearInterval(teamsLoginPollTimer);
            showToast(st.error || 'Falha no login.', 'error');
            teamsDeviceCode.classList.add('hidden');
          }
        } catch { /* keep polling */ }
      }, 3000);
    } catch (e) { showToast(e.message, 'error'); }
  });

  document.getElementById('btn-copy-code').addEventListener('click', () => {
    const code = document.getElementById('teams-user-code').innerText;
    navigator.clipboard?.writeText(code).then(() => showToast('Código copiado!'));
  });

  async function loadMeetings() {
    try {
      const meetings = await api('GET', '/api/teams/meetings?days=14');
      const list = document.getElementById('meetings-list');
      list.innerHTML = '';
      document.getElementById('meetings-empty-state').classList.toggle('hidden', meetings.length > 0);

      meetings.forEach(m => {
        const card = document.createElement('div');
        card.className = 'result-card';
        const start = m.start ? new Date(m.start).toLocaleString('pt-BR') : '—';
        const attendees = (m.attendees || []).join(', ');
        card.innerHTML = `
          <h4>${escapeHtml(m.subject)}</h4>
          <div class="result-snippet">${start}${attendees ? ' &bull; ' + escapeHtml(attendees) : ''}</div>
        `;
        if (m.join_url) {
          card.style.cursor = 'pointer';
          card.addEventListener('click', () => window.open(m.join_url, '_blank'));
        }
        list.appendChild(card);
      });
    } catch (e) { showToast('Erro ao carregar reuniões: ' + e.message, 'error'); }
  }

  document.getElementById('btn-refresh-meetings').addEventListener('click', loadMeetings);
  document.getElementById('btn-new-meeting').addEventListener('click', () => {
    document.getElementById('form-new-meeting').reset();
    openModal('modal-new-meeting');
  });

  document.getElementById('form-new-meeting').addEventListener('submit', async (e) => {
    e.preventDefault();
    const attendeesRaw = document.getElementById('meeting-attendees').value;
    const data = {
      subject: document.getElementById('meeting-subject').value,
      date: document.getElementById('meeting-date').value,
      time: document.getElementById('meeting-time').value,
      duration: parseInt(document.getElementById('meeting-duration').value),
      attendees: attendeesRaw.split(',').map(s => s.trim()).filter(Boolean),
      message: document.getElementById('meeting-message').value,
    };
    try {
      await api('POST', '/api/teams/meetings', data);
      showToast('Reunião agendada!');
      closeModal(document.getElementById('modal-new-meeting'));
      loadMeetings();
    } catch (err) { showToast(err.message, 'error'); }
  });

  // =====================================================================
  // Section: Ajuda (Help / Docs)
  // =====================================================================
  const helpSearchInput = document.getElementById('help-search-input');
  const helpSearchResults = document.getElementById('help-search-results');
  const helpResultsList = document.getElementById('help-results-list');
  const helpSearchEmpty = document.getElementById('help-search-empty');
  const helpDocList = document.getElementById('help-doc-list');
  const helpDocsGrid = document.getElementById('help-docs-grid');
  const helpDocReader = document.getElementById('help-doc-reader');
  const readerTitle = document.getElementById('reader-title');
  const readerContent = document.getElementById('reader-content');
  const readerTocList = document.getElementById('reader-toc-list');
  const btnBackDocs = document.getElementById('btn-back-docs');

  let helpSearchTimeout;

  const CATEGORY_BADGE_CLASS = {
    'Configuração': 'primary',
    'Ferramentas': 'warning',
    'Conceitos': '',
  };

  let allDocs = [];
  let activeCategory = '';

  function renderDocsGrid() {
    helpDocsGrid.innerHTML = '';
    const filtered = activeCategory
      ? allDocs.filter(d => (d.categories || []).includes(activeCategory))
      : allDocs;

    if (filtered.length === 0) {
      helpDocsGrid.innerHTML = '<p class="text-muted">Nenhum documento nessa categoria.</p>';
      return;
    }

    filtered.forEach(doc => {
      const card = document.createElement('div');
      card.className = 'card';
      card.style.cursor = 'pointer';
      const kb = Math.round(doc.size / 1024);
      const badges = (doc.categories || []).map(c =>
        `<span class="badge ${CATEGORY_BADGE_CLASS[c] || ''}">${escapeHtml(c)}</span>`
      ).join(' ');
      card.innerHTML = `
        <div class="card-body">
          <h3>${escapeHtml(doc.title)}</h3>
          <p class="text-muted">${escapeHtml(doc.filename)} &bull; ${kb} KB</p>
          <div class="doc-badges">${badges}</div>
        </div>
      `;
      card.addEventListener('click', () => openDoc(doc.filename, doc.title));
      helpDocsGrid.appendChild(card);
    });
  }

  document.querySelectorAll('#help-category-filters .chip').forEach(chip => {
    chip.addEventListener('click', () => {
      document.querySelectorAll('#help-category-filters .chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      activeCategory = chip.getAttribute('data-category') || '';
      renderDocsGrid();
    });
  });

  async function loadDocsList() {
    try {
      allDocs = await api('GET', '/api/docs');
      renderDocsGrid();
    } catch (e) { console.error('Error loading docs list', e); }
  }

  function parseMarkdown(md) {
    let html = md;
    const toc = [];

    // Code blocks (fenced)
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
      return `<pre><code class="lang-${lang || 'text'}">${escapeHtml(code.trim())}</code></pre>`;
    });

    // Inline code
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

    // Headings
    html = html.replace(/^(#{1,6})\s+(.+)$/gm, (match, hashes, title) => {
      const level = hashes.length;
      const id = title.toLowerCase().replace(/[^\w]+/g, '-').replace(/-+$/, '');
      if (level <= 3) toc.push({ level, title, id });
      return `<h${level} id="${id}">${title}</h${level}>`;
    });

    // Bold / Italic
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>');

    // Links
    html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>');

    // Horizontal rules
    html = html.replace(/^---+$/gm, '<hr>');

    // Blockquotes
    html = html.replace(/^>\s+(.+)$/gm, '<blockquote>$1</blockquote>');

    // Unordered lists
    html = html.replace(/^- (.+)$/gm, '<li>$1</li>');

    // Wrap consecutive <li> in <ul>
    html = html.replace(/(<li>[\s\S]*?<\/li>)(\s*<li>)/g, '$1$2');
    html = html.replace(/((?:<li>.*<\/li>\s*)+)/g, '<ul>$1</ul>');

    // Tables (GFM): header row + separator row (---|:--:|--:) + data rows.
    // Roda antes do wrap de parágrafos, já que uma tabela vira um único
    // bloco separado por linha simples (sem linha em branco entre as linhas).
    function splitRow(line) {
      let l = line.trim();
      if (l.startsWith('|')) l = l.slice(1);
      if (l.endsWith('|')) l = l.slice(0, -1);
      return l.split('|').map(c => c.trim());
    }

    function renderTable(block) {
      const lines = block.split('\n').filter(l => l.trim() !== '');
      if (lines.length < 2 || !lines[0].includes('|') || !lines[1].includes('|')) return null;

      const sepCells = splitRow(lines[1]);
      const isSeparator = sepCells.length > 0 && sepCells.every(c => /^:?-{1,}:?$/.test(c));
      if (!isSeparator) return null;

      const align = sepCells.map(c => {
        const left = c.startsWith(':');
        const right = c.endsWith(':');
        if (left && right) return 'center';
        if (right) return 'right';
        if (left) return 'left';
        return '';
      });

      const header = splitRow(lines[0]);
      const rows = lines.slice(2).map(splitRow);
      const styleFor = (i) => (align[i] ? ` style="text-align:${align[i]}"` : '');

      let out = '<table><thead><tr>';
      header.forEach((h, i) => { out += `<th${styleFor(i)}>${h}</th>`; });
      out += '</tr></thead><tbody>';
      rows.forEach(r => {
        out += '<tr>';
        header.forEach((_, i) => { out += `<td${styleFor(i)}>${r[i] || ''}</td>`; });
        out += '</tr>';
      });
      out += '</tbody></table>';
      return out;
    }

    // Paragraphs (e tabelas)
    html = html.split('\n\n').map(p => {
      const trimmed = p.trim();
      if (!trimmed) return '';
      if (/^<(h[1-6]|pre|ul|ol|blockquote|hr|table|div)/.test(trimmed)) return trimmed;
      const table = renderTable(trimmed);
      if (table) return table;
      return `<p>${trimmed}</p>`;
    }).join('\n');

    return { html, toc };
  }

  async function openDoc(filename, title, scrollToHeading = null) {
    try {
      document.getElementById('help-search-container').classList.add('hidden');
      helpSearchResults.classList.add('hidden');
      helpDocList.classList.add('hidden');
      helpDocReader.classList.remove('hidden');

      readerTitle.innerText = title;
      readerContent.innerHTML = '<p class="text-muted">Carregando...</p>';
      readerTocList.innerHTML = '';

      const data = await api('GET', `/api/docs/${filename}`);
      const { html, toc } = parseMarkdown(data.content);
      readerContent.innerHTML = html;

      toc.forEach(item => {
        const li = document.createElement('li');
        li.style.marginLeft = `${(item.level - 1) * 12}px`;
        const a = document.createElement('a');
        a.href = `#${item.id}`;
        a.innerText = item.title;
        a.addEventListener('click', (e) => {
          e.preventDefault();
          document.getElementById(item.id)?.scrollIntoView({ behavior: 'smooth' });
        });
        li.appendChild(a);
        readerTocList.appendChild(li);
      });

      if (scrollToHeading) {
        setTimeout(() => {
          const headings = readerContent.querySelectorAll('h1, h2, h3, h4, h5, h6');
          for (const h of headings) {
            if (h.innerText.includes(scrollToHeading)) {
              h.scrollIntoView({ behavior: 'smooth' });
              break;
            }
          }
        }, 150);
      }
    } catch (e) {
      readerContent.innerHTML = '<p class="text-muted">Erro ao carregar documento.</p>';
      console.error(e);
    }
  }

  btnBackDocs.addEventListener('click', () => {
    helpDocReader.classList.add('hidden');
    document.getElementById('help-search-container').classList.remove('hidden');
    if (helpSearchInput.value.trim()) helpSearchResults.classList.remove('hidden');
    else helpDocList.classList.remove('hidden');
  });

  helpSearchInput.addEventListener('input', (e) => {
    clearTimeout(helpSearchTimeout);
    const query = e.target.value.trim();

    if (!query) {
      helpSearchResults.classList.add('hidden');
      helpDocList.classList.remove('hidden');
      return;
    }

    helpSearchTimeout = setTimeout(async () => {
      try {
        const data = await api('GET', `/api/docs/search?q=${encodeURIComponent(query)}`);
        helpDocList.classList.add('hidden');
        helpSearchResults.classList.remove('hidden');
        helpResultsList.innerHTML = '';

        if (!data.results || data.results.length === 0) {
          helpSearchEmpty.classList.remove('hidden');
        } else {
          helpSearchEmpty.classList.add('hidden');
          data.results.forEach(docResult => {
            docResult.matches.forEach(match => {
              const card = document.createElement('div');
              card.className = 'result-card';
              card.innerHTML = `
                <h4>${escapeHtml(docResult.title)} &rarr; ${escapeHtml(match.heading || 'Conteúdo')}</h4>
                <div class="result-snippet">${match.snippet}</div>
              `;
              card.addEventListener('click', () =>
                openDoc(docResult.filename, docResult.title, match.heading)
              );
              helpResultsList.appendChild(card);
            });
          });
        }
      } catch (e) { console.error('Search error', e); }
    }, 300);
  });

  // =====================================================================
  // Utilities
  // =====================================================================
  function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  // =====================================================================
  // Init
  // =====================================================================
  checkRecordingStatus();
  setInterval(checkRecordingStatus, 10000);  // Poll every 10s as fallback
});
