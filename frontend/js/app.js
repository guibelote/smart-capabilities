/**
 * app.js - Camada de Aplicação Frontend do Smart Capabilities V2
 * Single Page Application (Vanilla ES6+) com Chart.js e Lucide Icons
 */

// Estado Global da Aplicação
const AppState = {
  activeTab: 'kanban',
  currentPlan: null,
  burnoutChart: null,
  pmStagesChart: null,
  liveMlRiskChart: null,
  liveMlWorkloadChart: null,
  dbData: {
    projetos: [],
    tarefas: [],
    colaboradores: [],
    eventos: [],
    previsoes: []
  },
  activeDbTable: 'projetos',
  pmSource: 'software_house',
  teamMembers: [],
  kanbanData: {
    columns: { backlog: [], in_progress: [], review: [], done: [] },
    wip_limits: { backlog: 999, in_progress: 5, review: 4, done: 999 },
    filterAssignee: '',
    filterProject: '',
    filterHighRisk: false,
    searchQuery: '',
    draggedCardId: null,
    allProjects: [],
    allTeam: [],
    currentPlannerChecklist: [],
    currentPlannerTaskId: null
  }
};
let processMiningRequestId = 0;
let simulationRequestId = 0;

// ==========================================================================
// INICIALIZAÇÃO DA APLICAÇÃO
// ==========================================================================

document.addEventListener('DOMContentLoaded', () => {
  initNavigation();
  initFormControls();
  initEventListeners();
  loadSystemStatus();
  loadKanbanBoard();
  loadTeamAndDashboard();
  loadMLBenchmark();
  loadProcessMining('software_house');
  loadDatabaseExplorer();
  
  // Executar um primeiro planejamento padrão automaticamente para enriquecer a tela
  autoCalculateDefaultPlan();
});

// ==========================================================================
// GERENCIADOR DE NAVEGAÇÃO SPA
// ==========================================================================

function initNavigation() {
  const navLinks = document.querySelectorAll('.nav-link');
  const pageTitle = document.getElementById('page-title');
  const pageSubtitle = document.getElementById('page-subtitle');
  
  const tabInfo = {
    'kanban': {
      title: 'Quadro Kanban Ágil (Jira / Microsoft Planner)',
      subtitle: 'Visualização de fluxo por colunas, limites de WIP e detecção de retrabalho'
    },
    'dashboard': {
      title: 'Dashboard Executivo',
      subtitle: 'Visão macro de capacidade operacional, modelos preditivos e conformidade'
    },
    'planning': {
      title: 'Planejamento & Alocação Inteligente',
      subtitle: 'Despacho por competências, previsão supervisionada e prevenção de burnout'
    },
    'ml-lab': {
      title: 'Laboratório de Machine Learning',
      subtitle: 'Benchmark competitivo (XGBoost/RF), simulação interativa e evidências científicas'
    },
    'process-mining': {
      title: 'Mineração de Processos (Process Mining)',
      subtitle: 'Descoberta de gargalos e taxa de retrabalho com validação em dataset BPI Challenge'
    },
    'database': {
      title: 'Explorador do Banco de Dados',
      subtitle: 'Auditoria e inspeção dos registros relacionais em 3ª Forma Normal (SQLite / PostgreSQL)'
    },
    'copilot': {
      title: 'Copiloto IA de Gestão',
      subtitle: 'Ollama generativo opcional, consultas ao banco e fallback analítico local'
    }
  };

  navLinks.forEach(link => {
    link.addEventListener('click', () => {
      const targetTab = link.getAttribute('data-tab');
      switchTab(targetTab);
    });
  });

  // Botões com data-tab no corpo da página
  document.querySelectorAll('[data-tab]').forEach(elem => {
    if (!elem.classList.contains('nav-link')) {
      elem.addEventListener('click', (e) => {
        const targetTab = elem.getAttribute('data-tab');
        switchTab(targetTab);
      });
    }
  });

  function switchTab(targetTab) {
    if (!tabInfo[targetTab]) return;
    AppState.activeTab = targetTab;

    const mainContent = document.querySelector('.main-content');
    if (mainContent) mainContent.scrollTop = 0;

    // Atualizar links ativos na sidebar
    navLinks.forEach(l => {
      if (l.getAttribute('data-tab') === targetTab) {
        l.classList.add('active');
        l.setAttribute('aria-current', 'page');
      } else {
        l.classList.remove('active');
        l.removeAttribute('aria-current');
      }
    });

    // Atualizar abas visíveis
    document.querySelectorAll('.tab-pane').forEach(pane => {
      pane.classList.remove('active');
    });
    const targetPane = document.getElementById(`pane-${targetTab}`);
    if (targetPane) {
      targetPane.classList.add('active');
    }

    // Atualizar Título do Header
    pageTitle.textContent = tabInfo[targetTab].title;
    pageSubtitle.textContent = tabInfo[targetTab].subtitle;

    // Reinicializar ícones Lucide
    if (window.lucide) {
      window.lucide.createIcons();
    }

    // Se navegou para a aba de Machine Learning, atualizar monitoramento dinâmico
    if (targetTab === 'ml-lab') {
      renderLiveMLMonitoring();
    }
  }

  // Mobile sidebar toggle
  const mobileToggle = document.getElementById('mobile-sidebar-toggle');
  const sidebar = document.querySelector('.sidebar');
  if (mobileToggle) {
    mobileToggle.addEventListener('click', () => {
      const isOpen = sidebar.classList.toggle('open');
      mobileToggle.setAttribute('aria-expanded', String(isOpen));
      mobileToggle.setAttribute('aria-label', isOpen ? 'Fechar menu de navegação' : 'Abrir menu de navegação');
    });

    navLinks.forEach(link => link.addEventListener('click', () => {
      if (window.matchMedia('(max-width: 768px)').matches) {
        sidebar.classList.remove('open');
        mobileToggle.setAttribute('aria-expanded', 'false');
        mobileToggle.setAttribute('aria-label', 'Abrir menu de navegação');
      }
    }));

    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && sidebar.classList.contains('open')) {
        sidebar.classList.remove('open');
        mobileToggle.setAttribute('aria-expanded', 'false');
        mobileToggle.setAttribute('aria-label', 'Abrir menu de navegação');
        mobileToggle.focus();
      }
    });
  }

  // Botão Rápido de Novo Planejamento no Topo
  const btnQuickPlan = document.getElementById('btn-quick-new-plan');
  if (btnQuickPlan) {
    btnQuickPlan.addEventListener('click', () => {
      switchTab('planning');
    });
  }
}

// ==========================================================================
// CONTROLES DE FORMULÁRIO & SLIDERS
// ==========================================================================

function initFormControls() {
  // Configurar data padrão de início (Hoje às 09:00)
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  
  const startInput = document.getElementById('plan-data-inicio');
  if (startInput) {
    startInput.value = `${year}-${month}-${day}T09:00`;
  }

  // Configurar deadline padrão (Hoje + 25 dias corridos)
  const deadlineDate = new Date();
  deadlineDate.setDate(deadlineDate.getDate() + 25);
  const dYear = deadlineDate.getFullYear();
  const dMonth = String(deadlineDate.getMonth() + 1).padStart(2, '0');
  const dDay = String(deadlineDate.getDate()).padStart(2, '0');
  
  const deadlineInput = document.getElementById('plan-deadline');
  if (deadlineInput) {
    deadlineInput.value = `${dYear}-${dMonth}-${dDay}`;
  }

  // Slider de Complexidade do Formulário
  const compSlider = document.getElementById('plan-complexidade');
  const compBadge = document.getElementById('val-complexidade');
  const compLabels = {
    1: '1 - Muito Baixa',
    2: '2 - Baixa',
    3: '3 - Média',
    4: '4 - Alta',
    5: '5 - Crítica / Complexa'
  };
  if (compSlider && compBadge) {
    compSlider.addEventListener('input', (e) => {
      compBadge.textContent = compLabels[e.target.value] || e.target.value;
    });
  }

  // Controles Segmentados: Prioridade
  setupSegmentedControl('control-prioridade');
  setupSegmentedControl('control-dependencia');

  // Sliders do Simulador ML
  setupSimulatorSliders();
}

function setupSegmentedControl(containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;
  const btns = container.querySelectorAll('.segment-btn');
  btns.forEach(btn => {
    btn.addEventListener('click', () => {
      btns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
    });
  });
}

function setupSimulatorSliders() {
  const sliders = [
    { id: 'sim-comp', badge: 'sim-val-comp', suffix: '' },
    { id: 'sim-ocup', badge: 'sim-val-ocup', suffix: '%' },
    { id: 'sim-exp', badge: 'sim-val-exp', suffix: '' },
    { id: 'sim-tam', badge: 'sim-val-tam', suffix: '' },
  ];

  sliders.forEach(s => {
    const el = document.getElementById(s.id);
    const badge = document.getElementById(s.badge);
    if (el && badge) {
      el.addEventListener('input', (e) => {
        badge.textContent = e.target.value + s.suffix;
        debounceSimulateML();
      });
    }
  });

  const simSelects = ['sim-servico', 'sim-dep', 'sim-prio'];
  simSelects.forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      el.addEventListener('change', () => debounceSimulateML());
    }
  });
}

let simulateTimeout = null;
function debounceSimulateML() {
  clearTimeout(simulateTimeout);
  simulateTimeout = setTimeout(runInteractiveSimulation, 300);
}

// ==========================================================================
// STATUS DO SISTEMA & INFRAESTRUTURA
// ==========================================================================

async function loadSystemStatus() {
  try {
    const res = await fetch('/api/status');
    if (!res.ok) throw new Error('Falha ao obter status');
    const data = await res.json();

    // Banco de Dados
    const dotDb = document.getElementById('status-dot-db');
    const valDb = document.getElementById('status-val-db');
    if (data.database.online) {
      dotDb.className = 'status-dot online';
      valDb.textContent = `${data.database.info.dialeto.toUpperCase()}`;
    } else {
      dotDb.className = 'status-dot warning';
      valDb.textContent = 'Indisponível';
    }

    // Modelo ML
    const dotMl = document.getElementById('status-dot-ml');
    const valMl = document.getElementById('status-val-ml');
    if (data.machine_learning.loaded) {
      dotMl.className = 'status-dot online';
      valMl.textContent = data.machine_learning.best_model;
    } else {
      dotMl.className = 'status-dot warning';
      valMl.textContent = 'Erro ao carregar';
    }

    // Ollama / Copiloto
    const dotAi = document.getElementById('status-dot-ai');
    const valAi = document.getElementById('status-val-ai');
    const copilotStatus = document.getElementById('copilot-status-pill');
    const copilotLabel = document.getElementById('copilot-engine-label');

    if (data.ollama.online) {
      dotAi.className = 'status-dot online';
      valAi.textContent = 'Online (Ollama)';
      if (copilotStatus) {
        copilotStatus.innerHTML = `<div class="status-dot online"></div><span>Ollama (${data.ollama.version})</span>`;
      }
      if (copilotLabel) {
        copilotLabel.textContent = `Conectado ao modelo local: ${data.ollama.models.join(', ') || 'gemma3'}`;
      }
    } else {
      dotAi.className = 'status-dot warning';
      valAi.textContent = 'Ollama indisponível';
      if (copilotStatus) {
        copilotStatus.innerHTML = `<div class="status-dot warning"></div><span>Fallback local</span>`;
      }
      if (copilotLabel) {
        copilotLabel.textContent = 'Consultas objetivas usam o banco; geração pelo Ollama está indisponível.';
      }
    }

    // Atualizar Contadores do Topo
    const counts = data.database.counts || {};
    if (counts.projetos !== undefined) {
      document.getElementById('header-stat-projects').textContent = counts.projetos;
      document.getElementById('kpi-total-projects').textContent = counts.projetos;
    }
    if (counts.colaboradores !== undefined) {
      document.getElementById('header-stat-team').textContent = counts.colaboradores;
    }
    if (counts.eventos !== undefined) {
      document.getElementById('header-stat-events').textContent = counts.eventos.toLocaleString('pt-BR');
    }

  } catch (err) {
    console.warn('Erro ao carregar status do sistema:', err);
  }
}

// ==========================================================================
// ABA PRINCIPAL: QUADRO KANBAN ÁGIL (JIRA / PLANNER)
// ==========================================================================

async function loadKanbanBoard() {
  try {
    const res = await fetch('/api/kanban');
    if (!res.ok) throw new Error('Falha ao carregar o Quadro Kanban');
    const data = await res.json();
    AppState.kanbanData.columns = data.columns;
    AppState.kanbanData.wip_limits = data.wip_limits;

    // Atualizar dropdowns de filtro e modal
    populateKanbanFilters(data.colaboradores || [], data.projetos || []);
    
    // Renderizar colunas com cards
    renderKanbanColumns();

    // Atualizar métricas de monitoramento de IA em tempo real
    renderLiveMLMonitoring();
  } catch (err) {
    console.error('Erro ao carregar Kanban:', err);
  }
}

function populateKanbanFilters(teamList, projectList) {
  AppState.kanbanData.allProjects = projectList || [];
  AppState.kanbanData.allTeam = teamList || [];

  const teamSelect = document.getElementById('kanban-filter-team');
  const plannerAssignee = document.getElementById('planner-assignee');
  if (teamSelect) {
    const curVal = teamSelect.value;
    teamSelect.innerHTML = '<option value="">Todos os Membros</option>';
    teamList.forEach(name => {
      teamSelect.insertAdjacentHTML('beforeend', `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`);
    });
    teamSelect.value = curVal;
  }
  if (plannerAssignee) {
    const curVal = plannerAssignee.value;
    plannerAssignee.innerHTML = '<option value="">-- Não Atribuído --</option>';
    teamList.forEach(name => {
      plannerAssignee.insertAdjacentHTML('beforeend', `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`);
    });
    plannerAssignee.value = curVal;
  }

  const projSelect = document.getElementById('kanban-filter-project');
  const plannerProj = document.getElementById('planner-project');
  if (projSelect) {
    const curVal = projSelect.value;
    projSelect.innerHTML = '<option value="">Todos os Projetos</option>';
    projectList.forEach(p => {
      projSelect.insertAdjacentHTML('beforeend', `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`);
    });
    projSelect.value = curVal;
  }
  if (plannerProj) {
    const curVal = plannerProj.value;
    plannerProj.innerHTML = '';
    projectList.forEach(p => {
      plannerProj.insertAdjacentHTML('beforeend', `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`);
    });
    plannerProj.value = curVal || (projectList[0] || '');
  }
}


function renderKanbanColumns() {
  const cols = AppState.kanbanData.columns;
  const limits = AppState.kanbanData.wip_limits;
  const filterAssignee = AppState.kanbanData.filterAssignee;
  const filterProject = AppState.kanbanData.filterProject;
  const filterHighRisk = AppState.kanbanData.filterHighRisk;
  const query = AppState.kanbanData.searchQuery.toLowerCase().trim();

  let totalActiveWIP = 0;

  const colMapping = [
    { key: 'backlog', dropzoneId: 'dropzone-backlog', countId: 'count-col-backlog', statusName: 'Backlog' },
    { key: 'in_progress', dropzoneId: 'dropzone-in-progress', countId: 'count-col-in-progress', wipId: 'wip-ratio-in-progress', wipBadgeId: 'wip-badge-in-progress', statusName: 'Em Andamento', limitKey: 'in_progress' },
    { key: 'review', dropzoneId: 'dropzone-review', countId: 'count-col-review', wipId: 'wip-ratio-review', wipBadgeId: 'wip-badge-review', statusName: 'Em Revisão', limitKey: 'review' },
    { key: 'done', dropzoneId: 'dropzone-done', countId: 'count-col-done', statusName: 'Concluído' }
  ];

  colMapping.forEach(col => {
    const rawCards = cols[col.key] || [];
    // Aplicar filtros
    const filteredCards = rawCards.filter(c => {
      if (filterAssignee && c.responsavel !== filterAssignee) return false;
      if (filterProject && c.projeto_nome !== filterProject) return false;
      if (filterHighRisk && c.risco_atraso !== 'Alto') return false;
      if (query) {
        const text = `${c.id} ${c.atividade} ${c.projeto_nome} ${c.responsavel} ${c.cargo}`.toLowerCase();
        if (!text.includes(query)) return false;
      }
      return true;
    });

    // Atualizar contadores
    const countEl = document.getElementById(col.countId);
    if (countEl) countEl.textContent = filteredCards.length;

    // Atualizar WIP Limits
    if (col.wipId && col.limitKey) {
      const limit = limits[col.limitKey] || 5;
      const ratioEl = document.getElementById(col.wipId);
      const badgeEl = document.getElementById(col.wipBadgeId);
      if (ratioEl) ratioEl.textContent = `${filteredCards.length}/${limit}`;
      if (badgeEl) {
        if (filteredCards.length > limit) {
          badgeEl.className = 'col-wip-pill exceeded';
          badgeEl.title = '⚠️ Limite de WIP Excedido! Risco de sobrecarga e gargalos (Kitamura & Savoretti, 2022)';
        } else {
          badgeEl.className = 'col-wip-pill';
          badgeEl.title = 'Limite de WIP operacional sob controle';
        }
      }
      totalActiveWIP += filteredCards.length;
    }

    // Renderizar cards na dropzone
    const dropzone = document.getElementById(col.dropzoneId);
    if (dropzone) {
      if (filteredCards.length === 0) {
        dropzone.innerHTML = `<div class="text-muted text-center py-4" style="font-size:11px;">Sem tarefas nesta coluna.</div>`;
      } else {
        let cardsHtml = '';
        filteredCards.forEach(card => {
          cardsHtml += renderKanbanCardHtml(card, col.key);
        });
        dropzone.innerHTML = cardsHtml;
      }
    }
  });

  // Atualizar indicador de WIP no topo
  const totalWipVal = document.getElementById('kanban-total-wip-val');
  if (totalWipVal) totalWipVal.textContent = totalActiveWIP;

  // Registrar listeners de drag and drop e botões de atalho
  setupKanbanDragAndDrop();
  if (window.lucide) window.lucide.createIcons();
}

function renderKanbanCardHtml(card, colKey) {
  const prioClass = card.prioridade === 3 ? 'prio-high' : card.prioridade === 2 ? 'prio-medium' : 'prio-low';
  const riskClass = card.risco_atraso === 'Alto' ? 'high' : card.risco_atraso === 'Medio' ? 'medium' : 'low';
  const riskIcon = card.risco_atraso === 'Alto' ? 'alert-triangle' : 'shield-check';
  const initial = card.responsavel && card.responsavel.length > 0 ? card.responsavel.charAt(0).toUpperCase() : '?';

  // Botões de navegação rápida (◀ e ▶) para acessibilidade
  let moveButtonsHtml = '';
  if (colKey === 'backlog') {
    moveButtonsHtml = `<button class="btn-move" onclick="event.stopPropagation(); moveCard(${card.id}, 'Em Andamento')" title="Iniciar (Mover para Em Andamento)" aria-label="Mover demanda #${card.id} para Em Andamento">▶</button>`;
  } else if (colKey === 'in_progress') {
    moveButtonsHtml = `
      <button class="btn-move" onclick="event.stopPropagation(); moveCard(${card.id}, 'Backlog')" title="Voltar para Backlog" aria-label="Voltar demanda #${card.id} para Backlog">◀</button>
      <button class="btn-move" onclick="event.stopPropagation(); moveCard(${card.id}, 'Em Revisão')" title="Enviar para Revisão / QA" aria-label="Enviar demanda #${card.id} para Revisão / QA">▶</button>
    `;
  } else if (colKey === 'review') {
    moveButtonsHtml = `
      <button class="btn-move" onclick="event.stopPropagation(); moveCard(${card.id}, 'Em Andamento', 'Retrabalho')" title="Reprovar / Retrabalho (Volta para Em Andamento)" aria-label="Retornar demanda #${card.id} para retrabalho em Em Andamento" style="color:#ef4444;">◀</button>
      <button class="btn-move" onclick="event.stopPropagation(); moveCard(${card.id}, 'Concluído')" title="Aprovar e Concluir" aria-label="Concluir demanda #${card.id}">▶</button>
    `;
  } else if (colKey === 'done') {
    moveButtonsHtml = `<button class="btn-move" onclick="event.stopPropagation(); moveCard(${card.id}, 'Em Revisão')" title="Reabrir tarefa" aria-label="Reabrir demanda #${card.id} para Revisão">◀</button>`;
  }

  // Badges adicionais do Microsoft Planner
  let extraBadgesHtml = '';
  if (card.data_entrega) {
    const dStr = card.data_entrega.replace('T', ' ').slice(5, 16);
    extraBadgesHtml += `<span class="card-hours-badge" title="Data de Entrega ML"><i data-lucide="calendar" style="width:10px;height:10px;display:inline;"></i> ${dStr}</span>`;
  }
  if (card.checklist && card.checklist.length > 0) {
    const doneCount = card.checklist.filter(c => c.concluido).length;
    extraBadgesHtml += `<span class="card-hours-badge" title="Checklist"><i data-lucide="check-square" style="width:10px;height:10px;display:inline;"></i> ${doneCount}/${card.checklist.length}</span>`;
  }

  return `
    <div class="kanban-card ${prioClass}" draggable="true" id="kcard-${card.id}" data-id="${card.id}" data-status="${card.status}" tabindex="0" role="button" aria-label="Demanda #${card.id}: ${escapeHtml(card.atividade)}. Pressione Enter para abrir detalhes" onclick="openPlannerModal(${card.id})" onkeydown="if((event.key==='Enter'||event.key===' ') && event.target===this){event.preventDefault();openPlannerModal(${card.id});}" title="Clique ou pressione Enter para abrir detalhes no estilo Microsoft Planner">
      <div class="card-top-meta">
        <span class="card-id-tag">#T-${card.id}</span>
        <span class="card-proj-tag" title="${escapeHtml(card.projeto_nome)}">${escapeHtml(card.projeto_nome)}</span>
      </div>
      <div class="card-activity-title">${escapeHtml(card.atividade)}</div>
      <div class="card-middle-info">
        <i data-lucide="briefcase" style="width:12px;height:12px;"></i>
        <span>${escapeHtml(card.cargo)} (${escapeHtml(card.senioridade)})</span>
      </div>
      <div class="card-bottom-footer">
        <div class="card-assignee">
          <div class="card-avatar" title="${escapeHtml(card.responsavel)}">${initial}</div>
          <span class="card-assignee-name">${escapeHtml(card.responsavel)}</span>
        </div>
        <div class="card-badges-group">
          ${extraBadgesHtml}
          <span class="card-hours-badge"><i data-lucide="clock" style="width:10px;height:10px;display:inline;"></i> ${card.estimativa_horas}h</span>
          <span class="card-risk-pill ${riskClass}" title="Risco ML de atraso">
            <i data-lucide="${riskIcon}" style="width:10px;height:10px;display:inline;"></i>
            ${card.risco_atraso}
          </span>
          <div class="card-move-actions">
            ${moveButtonsHtml}
          </div>
        </div>
      </div>
    </div>
  `;

}

function setupKanbanDragAndDrop() {
  const cards = document.querySelectorAll('.kanban-card');
  const dropzones = document.querySelectorAll('.kanban-cards-dropzone');

  cards.forEach(card => {
    card.addEventListener('dragstart', (e) => {
      AppState.kanbanData.draggedCardId = parseInt(card.getAttribute('data-id'));
      card.classList.add('dragging');
      e.dataTransfer.setData('text/plain', card.getAttribute('data-id'));
      e.dataTransfer.effectAllowed = 'move';
    });

    card.addEventListener('dragend', () => {
      card.classList.remove('dragging');
      AppState.kanbanData.draggedCardId = null;
      dropzones.forEach(dz => dz.classList.remove('drag-over'));
    });
  });

  dropzones.forEach(dz => {
    dz.addEventListener('dragover', (e) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'move';
      dz.classList.add('drag-over');
    });

    dz.addEventListener('dragleave', (e) => {
      if (e.target === dz) {
        dz.classList.remove('drag-over');
      }
    });

    dz.addEventListener('drop', (e) => {
      e.preventDefault();
      dz.classList.remove('drag-over');
      const cardId = parseInt(e.dataTransfer.getData('text/plain') || AppState.kanbanData.draggedCardId);
      const targetStatus = dz.getAttribute('data-status');
      if (cardId && targetStatus) {
        moveCard(cardId, targetStatus);
      }
    });
  });
}

async function moveCard(cardId, targetStatus, reason = null) {
  try {
    const res = await fetch('/api/kanban/move', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tarefa_id: cardId,
        novo_status: targetStatus,
        motivo: reason
      })
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || 'Erro ao mover tarefa');
    }

    const data = await res.json();
    if (data.is_rework) {
      showToast(`⚠️ Tarefa #${cardId} movida para ${targetStatus}. Loop de retrabalho auditado no Process Mining!`, 'warning');
      loadProcessMining(AppState.pmSource);
    } else {
      showToast(`✅ Tarefa #${cardId} atualizada para ${targetStatus}!`, 'success');
    }

    // Recarregar o quadro kanban e dados do sistema
    loadKanbanBoard();
    loadSystemStatus();
    loadTeamAndDashboard();
  } catch (err) {
    showToast(`Erro ao mover cartão: ${err.message}`, 'danger');
  }
}
window.moveCard = moveCard;

// ==========================================================================
// MODAL DETALHADO MICROSOFT PLANNER & ASSISTENTE PREDITIVO ML
// ==========================================================================

async function openPlannerModal(taskId = null) {
  const modal = document.getElementById('modal-planner-task');
  if (!modal) return;

  const projSelect = document.getElementById('planner-project');
  const assigneeSelect = document.getElementById('planner-assignee');
  
  if (projSelect && AppState.kanbanData.allProjects && AppState.kanbanData.allProjects.length > 0) {
    projSelect.innerHTML = AppState.kanbanData.allProjects.map(p => 
      `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`
    ).join('');
  }

  if (assigneeSelect && AppState.kanbanData.allTeam && AppState.kanbanData.allTeam.length > 0) {
    assigneeSelect.innerHTML = '<option value="">-- Não Atribuído --</option>' +
      AppState.kanbanData.allTeam.map(t => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join('');
  }

  const metricsRow = document.getElementById('planner-ml-metrics');
  const diagBox = document.getElementById('planner-ml-diagnosis');
  if (metricsRow) metricsRow.style.display = 'none';
  if (diagBox) diagBox.style.display = 'none';

  AppState.kanbanData.currentPlannerTaskId = taskId;

  if (!taskId) {
    // Modo Criação de Nova Demanda
    document.getElementById('planner-task-id').value = '';
    document.getElementById('planner-project-breadcrumb').textContent = AppState.kanbanData.filterProject || 'Demanda Ágil';
    document.getElementById('planner-task-id-badge').textContent = '#Nova Demanda';
    document.getElementById('planner-title').value = '';
    document.getElementById('planner-role-text').textContent = 'Dev Frontend (Pleno)';
    document.getElementById('planner-avatar-preview').textContent = '?';
    document.getElementById('planner-assignee').value = '';
    document.getElementById('planner-bucket').value = 'Backlog';
    document.getElementById('planner-progress').value = '0';
    document.getElementById('planner-priority').value = '2';
    document.getElementById('planner-complexity').value = '3';
    document.getElementById('planner-hours').value = '8';
    document.getElementById('planner-notes').value = '';
    
    const now = new Date();
    const nowIso = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    document.getElementById('planner-start-date').value = nowIso;
    document.getElementById('planner-due-date').value = '';

    document.getElementById('planner-quick-action-text').textContent = 'Iniciar Tarefa';
    document.getElementById('btn-delete-planner-task').style.display = 'none';
    document.getElementById('btn-save-planner-task').innerHTML = `<i data-lucide="check"></i> Criar no Quadro`;

    AppState.kanbanData.currentPlannerChecklist = [
      { id: 1, texto: 'Entendimento do escopo e requisitos', concluido: false },
      { id: 2, texto: 'Execução técnica da demanda', concluido: false },
      { id: 3, texto: 'Revisão por pares e validação', concluido: false }
    ];
    renderPlannerChecklist();

    modal.classList.add('active');
    setTimeout(() => document.getElementById('planner-title').focus(), 150);
    if (window.lucide) window.lucide.createIcons();
    return;
  }

  // Modo Edição / Visualização de Tarefa Existente
  try {
    const res = await fetch(`/api/kanban/task/${taskId}`);
    if (!res.ok) throw new Error('Não foi possível carregar os detalhes da tarefa');
    const data = await res.json();

    document.getElementById('planner-task-id').value = data.id;
    document.getElementById('planner-project-breadcrumb').textContent = data.projeto_nome || 'Projeto';
    document.getElementById('planner-task-id-badge').textContent = `#T-${data.id}`;
    document.getElementById('planner-title').value = data.atividade || '';
    document.getElementById('planner-role-text').textContent = `${data.cargo} (${data.senioridade})`;
    
    const initial = data.responsavel && data.responsavel !== 'Não Atribuído' ? data.responsavel.charAt(0).toUpperCase() : '?';
    document.getElementById('planner-avatar-preview').textContent = initial;
    
    document.getElementById('planner-assignee').value = data.responsavel !== 'Não Atribuído' ? data.responsavel : '';
    document.getElementById('planner-bucket').value = data.status || 'Backlog';
    document.getElementById('planner-progress').value = data.progresso || 0;
    document.getElementById('planner-priority').value = data.prioridade || 2;
    document.getElementById('planner-hours').value = data.estimativa_horas || 8;
    document.getElementById('planner-notes').value = data.descricao || '';
    if (data.projeto_nome && projSelect) {
      projSelect.value = data.projeto_nome;
    }

    if (data.data_inicio) {
      document.getElementById('planner-start-date').value = data.data_inicio.slice(0, 16);
    }
    if (data.data_entrega) {
      document.getElementById('planner-due-date').value = data.data_entrega.slice(0, 16);
    } else if (data.data_fim) {
      document.getElementById('planner-due-date').value = data.data_fim.slice(0, 16);
    }

    const quickBtnText = document.getElementById('planner-quick-action-text');
    if (data.status === 'Backlog') {
      quickBtnText.textContent = 'Iniciar Tarefa';
    } else if (data.status === 'Em Andamento') {
      quickBtnText.textContent = 'Enviar para Revisão / QA';
    } else if (data.status === 'Em Revisão') {
      quickBtnText.textContent = 'Aprovar e Concluir';
    } else {
      quickBtnText.textContent = 'Reabrir Tarefa';
    }

    if (metricsRow) {
      metricsRow.style.display = 'flex';
      const riskEl = document.getElementById('planner-ml-risk-val');
      riskEl.textContent = `${data.risco_atraso} (${Math.round((data.probabilidade_atraso || 0.2) * 100)}%)`;
      riskEl.className = data.risco_atraso === 'Alto' ? 'text-danger font-bold' : data.risco_atraso === 'Médio' ? 'text-warning font-bold' : 'text-success font-bold';
      document.getElementById('planner-ml-days-val').textContent = `${(data.estimativa_horas / 8).toFixed(1)} dias úteis`;
      document.getElementById('planner-ml-workload-val').textContent = `${data.responsavel || 'Equipe'}`;
    }

    AppState.kanbanData.currentPlannerChecklist = Array.isArray(data.checklist) ? data.checklist : [];
    renderPlannerChecklist();

    document.getElementById('btn-delete-planner-task').style.display = 'inline-flex';
    document.getElementById('btn-save-planner-task').innerHTML = `<i data-lucide="check"></i> Salvar Alterações`;

    modal.classList.add('active');
    if (window.lucide) window.lucide.createIcons();
  } catch (err) {
    showToast(`Erro ao carregar detalhes: ${err.message}`, 'danger');
  }
}
window.openPlannerModal = openPlannerModal;

function closePlannerModal() {
  const modal = document.getElementById('modal-planner-task');
  if (modal) modal.classList.remove('active');
  AppState.kanbanData.currentPlannerTaskId = null;
}
window.closePlannerModal = closePlannerModal;

async function triggerSmartFill() {
  const titleInput = document.getElementById('planner-title');
  const atividade = titleInput ? titleInput.value.trim() : '';
  if (!atividade) {
    showToast('Informe o título da demanda para o Smart Fill analisar!', 'warning');
    if (titleInput) titleInput.focus();
    return;
  }

  const projSelect = document.getElementById('planner-project');
  const compSelect = document.getElementById('planner-complexity');
  const prioSelect = document.getElementById('planner-priority');
  const startInput = document.getElementById('planner-start-date');

  const btn = document.getElementById('btn-trigger-smart-fill');
  const originalHtml = btn ? btn.innerHTML : '';
  if (btn) {
    btn.innerHTML = `<i data-lucide="loader-2" class="spin"></i> Calculando ML...`;
    btn.disabled = true;
  }

  try {
    const payload = {
      atividade: atividade,
      projeto_nome: projSelect ? projSelect.value : null,
      complexidade: compSelect ? parseInt(compSelect.value) : 3,
      prioridade: prioSelect ? parseInt(prioSelect.value) : 2,
      data_inicio: startInput && startInput.value ? startInput.value : null
    };

    const res = await fetch('/api/kanban/smart-fill', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail || 'Falha ao executar Smart Fill');
    }

    const data = await res.json();

    const assigneeSelect = document.getElementById('planner-assignee');
    if (assigneeSelect && data.responsavel) {
      assigneeSelect.value = data.responsavel;
      document.getElementById('planner-avatar-preview').textContent = data.responsavel.charAt(0).toUpperCase();
    }
    document.getElementById('planner-role-text').textContent = `${data.cargo} (${data.senioridade})`;

    document.getElementById('planner-hours').value = data.estimativa_horas;
    if (data.data_inicio) {
      document.getElementById('planner-start-date').value = data.data_inicio.slice(0, 16);
    }
    if (data.data_entrega) {
      document.getElementById('planner-due-date').value = data.data_entrega.slice(0, 16);
    }

    if (prioSelect && data.prioridade) {
      prioSelect.value = data.prioridade;
    }

    if (data.checklist && data.checklist.length > 0) {
      AppState.kanbanData.currentPlannerChecklist = data.checklist;
      renderPlannerChecklist();
    }

    const metricsRow = document.getElementById('planner-ml-metrics');
    const diagBox = document.getElementById('planner-ml-diagnosis');
    if (metricsRow) {
      metricsRow.style.display = 'flex';
      const riskEl = document.getElementById('planner-ml-risk-val');
      riskEl.textContent = `${data.risco_atraso} (${Math.round((data.probabilidade_atraso || 0.18) * 100)}%)`;
      riskEl.className = data.risco_atraso === 'Alto' ? 'text-danger font-bold' : data.risco_atraso === 'Médio' ? 'text-warning font-bold' : 'text-success font-bold';
      document.getElementById('planner-ml-days-val').textContent = `${data.dias_uteis_previstos} dias úteis (~${data.estimativa_horas}h)`;
      document.getElementById('planner-ml-workload-val').textContent = `${data.ocupacao_atual_responsavel}h / 40h`;
    }
    if (diagBox) {
      diagBox.style.display = 'block';
      diagBox.innerHTML = `<strong>Diagnóstico Prescritivo ML:</strong> ${escapeHtml(data.diagnostico_ia)}`;
    }

    showToast(`✨ Demanda calibrada com Inteligência ML (Due Date: ${data.data_entrega.slice(0, 10)})!`, 'success');
  } catch (err) {
    showToast(`Erro no Smart Fill: ${err.message}`, 'danger');
  } finally {
    if (btn) {
      btn.innerHTML = originalHtml;
      btn.disabled = false;
      if (window.lucide) window.lucide.createIcons();
    }
  }
}
window.triggerSmartFill = triggerSmartFill;

function renderPlannerChecklist() {
  const container = document.getElementById('planner-checklist-container');
  if (!container) return;

  const items = AppState.kanbanData.currentPlannerChecklist || [];
  if (items.length === 0) {
    container.innerHTML = `<div class="text-muted text-center py-2" style="font-size:11px;">Nenhum item na lista de verificação.</div>`;
    return;
  }

  container.innerHTML = items.map((item, idx) => `
    <div class="planner-checklist-item ${item.concluido ? 'checked' : ''}">
      <div class="item-content">
        <input type="checkbox" ${item.concluido ? 'checked' : ''} onchange="togglePlannerChecklistItem(${idx})">
        <span>${escapeHtml(item.texto)}</span>
      </div>
      <button type="button" class="btn-remove-item" onclick="removePlannerChecklistItem(${idx})" title="Remover item">✕</button>
    </div>
  `).join('');
}

function addPlannerChecklistItem() {
  const input = document.getElementById('planner-new-item-input');
  if (!input) return;
  const val = input.value.trim();
  if (!val) return;

  if (!AppState.kanbanData.currentPlannerChecklist) {
    AppState.kanbanData.currentPlannerChecklist = [];
  }
  AppState.kanbanData.currentPlannerChecklist.push({
    id: Date.now(),
    texto: val,
    concluido: false
  });
  input.value = '';
  renderPlannerChecklist();
}
window.addPlannerChecklistItem = addPlannerChecklistItem;

function togglePlannerChecklistItem(idx) {
  if (AppState.kanbanData.currentPlannerChecklist && AppState.kanbanData.currentPlannerChecklist[idx]) {
    AppState.kanbanData.currentPlannerChecklist[idx].concluido = !AppState.kanbanData.currentPlannerChecklist[idx].concluido;
    renderPlannerChecklist();
  }
}
window.togglePlannerChecklistItem = togglePlannerChecklistItem;

function removePlannerChecklistItem(idx) {
  if (AppState.kanbanData.currentPlannerChecklist) {
    AppState.kanbanData.currentPlannerChecklist.splice(idx, 1);
    renderPlannerChecklist();
  }
}
window.removePlannerChecklistItem = removePlannerChecklistItem;

async function handlePlannerQuickAction() {
  const taskId = AppState.kanbanData.currentPlannerTaskId;
  const currentBucket = document.getElementById('planner-bucket').value;
  
  let nextStatus = 'Em Andamento';
  if (currentBucket === 'Backlog') nextStatus = 'Em Andamento';
  else if (currentBucket === 'Em Andamento') nextStatus = 'Em Revisão';
  else if (currentBucket === 'Em Revisão') nextStatus = 'Concluído';
  else if (currentBucket === 'Concluído') nextStatus = 'Em Andamento';

  document.getElementById('planner-bucket').value = nextStatus;
  
  if (taskId) {
    await moveCard(taskId, nextStatus);
    closePlannerModal();
  } else {
    showToast(`Status inicial alterado para '${nextStatus}'!`, 'info');
  }
}
window.handlePlannerQuickAction = handlePlannerQuickAction;

async function savePlannerTask(e) {
  if (e) e.preventDefault();
  const taskId = AppState.kanbanData.currentPlannerTaskId;

  const title = document.getElementById('planner-title').value.trim();
  const project = document.getElementById('planner-project').value;
  const bucket = document.getElementById('planner-bucket').value;
  const progress = parseInt(document.getElementById('planner-progress').value) || 0;
  const priority = parseInt(document.getElementById('planner-priority').value) || 2;
  const assignee = document.getElementById('planner-assignee').value;
  const hours = parseFloat(document.getElementById('planner-hours').value) || 8;
  const startDate = document.getElementById('planner-start-date').value || null;
  const dueDate = document.getElementById('planner-due-date').value || null;
  const notes = document.getElementById('planner-notes').value || '';
  const checklist = AppState.kanbanData.currentPlannerChecklist || [];

  if (!title) {
    showToast('O título da demanda é obrigatório!', 'warning');
    return;
  }

  try {
    if (taskId) {
      const res = await fetch(`/api/kanban/task/${taskId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          atividade: title,
          status: bucket,
          progresso: progress,
          prioridade: priority,
          responsavel: assignee,
          estimativa_horas: hours,
          data_inicio: startDate,
          data_entrega: dueDate,
          descricao: notes,
          checklist: checklist
        })
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Erro ao atualizar tarefa');
      }
      showToast(`✅ Demanda #${taskId} salva com sucesso!`, 'success');
    } else {
      const res = await fetch('/api/kanban/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          atividade: title,
          projeto_nome: project,
          status: bucket,
          responsavel: assignee,
          estimativa_horas: hours,
          prioridade: priority,
          data_inicio: startDate,
          data_entrega: dueDate,
          progresso: progress,
          descricao: notes,
          checklist: checklist
        })
      });
      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || 'Erro ao criar demanda');
      }
      const data = await res.json();
      showToast(`✅ Demanda #${data.tarefa_id} criada no quadro com sucesso!`, 'success');
    }

    closePlannerModal();
    loadKanbanBoard();
    loadTeamAndDashboard();
    loadSystemStatus();
  } catch (err) {
    showToast(`Erro ao salvar demanda: ${err.message}`, 'danger');
  }
}
window.savePlannerTask = savePlannerTask;


// ==========================================================================
// ABA 2: DASHBOARD EXECUTIVO & EQUIPE
// ==========================================================================

async function loadTeamAndDashboard() {
  try {
    const res = await fetch('/api/team');
    if (!res.ok) throw new Error('Falha ao carregar equipe');
    const team = await res.json();
    AppState.teamMembers = team;
    renderTeamOccupancy(team);
  } catch (err) {
    console.error('Erro na equipe:', err);
  }
}

function renderTeamOccupancy(team) {
  const container = document.getElementById('dashboard-team-list');
  if (!container) return;

  if (!team || team.length === 0) {
    container.innerHTML = '<div class="text-muted text-center py-3">Nenhum colaborador encontrado.</div>';
    return;
  }

  let html = '';
  team.forEach(m => {
    const cap = parseFloat(m.capacidade_horas_semana || 40);
    const horas = parseFloat(m.horas_ocupadas_semana || 0);
    const pct = Math.min(Math.round((horas / cap) * 100), 150);
    
    let barClass = 'normal';
    let textClass = 'text-success';
    let statusText = 'Disponível';

    if (horas > cap) {
      barClass = 'danger';
      textClass = 'text-danger';
      statusText = 'Sobrecarga (Burnout)';
    } else if (horas >= cap * 0.85) {
      barClass = 'warning';
      textClass = 'text-warning';
      statusText = 'Alerta de Carga';
    }

    html += `
      <div class="occupancy-item">
        <div class="occupancy-header">
          <div class="occupancy-member-name">
            <span>${m.membro || m.nome}</span>
            <span class="occupancy-role">• ${m.cargo} (${m.senioridade})</span>
          </div>
          <div class="occupancy-stats">
            <strong class="${textClass}">${horas.toFixed(1)}h</strong> / ${cap}h (${pct}%)
            <span class="badge-subtle ml-1">${statusText}</span>
          </div>
        </div>
        <div class="occupancy-bar-bg">
          <div class="occupancy-bar-fill ${barClass}" style="width: ${pct}%;"></div>
        </div>
      </div>
    `;
  });

  container.innerHTML = html;
  if (window.lucide) window.lucide.createIcons();
}

// ==========================================================================
// ABA 2: PLANEJAMENTO INTELIGENTE & DESPACHO
// ==========================================================================

function autoCalculateDefaultPlan() {
  const form = document.getElementById('form-plan-project');
  if (form) {
    calculatePlan({
      tipo_servico: 'Site Institucional',
      nome_projeto: 'Portal Corporativo V2',
      complexidade: 3,
      prioridade: 2,
      dependencia_externa: 0,
      data_inicio: document.getElementById('plan-data-inicio').value,
      prazo_desejado: document.getElementById('plan-deadline').value
    });
  }
}

async function calculatePlan(params) {
  const submitBtn = document.getElementById('btn-submit-plan');
  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.innerHTML = `<div class="spinner mr-2" style="width:16px;height:16px;border-width:2px;"></div><span>Calculando...</span>`;
  }

  try {
    const res = await fetch('/api/plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tipo_servico: params.tipo_servico,
        prazo_desejado: params.prazo_desejado,
        complexidade: parseInt(params.complexidade),
        prioridade: parseInt(params.prioridade),
        dependencia_externa: parseInt(params.dependencia_externa),
        data_inicio: params.data_inicio
      })
    });

    if (!res.ok) {
      const errData = await res.json();
      throw new Error(errData.detail || 'Erro ao processar planejamento');
    }

    const plan = await res.json();
    AppState.currentPlan = { ...plan, nome_projeto: params.nome_projeto, rawParams: params };
    renderPlanningResults(plan, params);
    showToast('Planejamento calculado com sucesso via IA!', 'success');

  } catch (err) {
    showToast(`Erro no cálculo: ${err.message}`, 'danger');
    console.error(err);
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.innerHTML = `<i data-lucide="zap"></i><span>Calcular Planejamento & Alocação</span>`;
      if (window.lucide) window.lucide.createIcons();
    }
  }
}

function renderPlanningResults(plan, params) {
  const r = plan.resumo;
  const diag = plan.diagnostico;

  // 1. Status do Prazo
  const statusBadge = document.getElementById('badge-deadline-status');
  if (r.cumpre_prazo) {
    statusBadge.className = 'status-pill meets';
    statusBadge.innerHTML = `<i data-lucide="check-circle"></i><span>Cumpre Deadline (${r.prazo_desejado})</span>`;
  } else {
    statusBadge.className = 'status-pill fails';
    statusBadge.innerHTML = `<i data-lucide="alert-circle"></i><span>Ultrapassa Deadline</span>`;
  }

  // 2. Métricas Resumo
  document.getElementById('res-prazo-ml').textContent = `${r.prazo_estimado_modelo_dias} dias úteis`;
  document.getElementById('res-prob-atraso').textContent = `${(r.probabilidade_atraso * 100).toFixed(1)}%`;
  
  const riscoTag = document.getElementById('res-risco-tag');
  riscoTag.textContent = `Risco: ${r.risco_atraso}`;
  riscoTag.className = `sub ${r.risco_atraso === 'Alto' ? 'text-danger' : r.risco_atraso === 'Medio' ? 'text-warning' : 'text-success'}`;

  document.getElementById('res-data-fim').textContent = r.data_final_planejada;
  document.getElementById('res-horas-totais').textContent = `${r.horas_totais} h`;

  // 3. Recomendações Prescritivas (Bueno, 2022)
  const prescList = document.getElementById('prescriptive-list');
  let recHtml = '';
  diag.recomendacoes.forEach(rec => {
    recHtml += `<li>${rec}</li>`;
  });
  prescList.innerHTML = recHtml;

  // 4. Gráfico de Burnout via Chart.js
  renderBurnoutChart(r.carga_final_por_colaborador);

  // 5. Tabela de Tarefas Encadeadas (Cronograma)
  renderScheduleTable(plan.cronograma);

  // 6. Habilitar Botões de Gravação e Exportação
  document.getElementById('btn-save-project').disabled = false;
  document.getElementById('btn-export-csv').disabled = false;

  if (window.lucide) window.lucide.createIcons();
}

function renderBurnoutChart(cargas) {
  const ctx = document.getElementById('chart-burnout-planning');
  if (!ctx || typeof Chart === 'undefined') return;

  const labels = Object.keys(cargas);
  const dataVals = Object.values(cargas);
  const bgColors = dataVals.map(v => v > 40 ? 'rgba(239, 68, 68, 0.85)' : v >= 34 ? 'rgba(245, 158, 11, 0.85)' : 'rgba(59, 130, 246, 0.85)');
  const borderColors = dataVals.map(v => v > 40 ? '#ef4444' : v >= 34 ? '#f59e0b' : '#3b82f6');

  if (AppState.burnoutChart) {
    AppState.burnoutChart.destroy();
  }

  AppState.burnoutChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Horas Alocadas',
          data: dataVals,
          backgroundColor: bgColors,
          borderColor: borderColors,
          borderWidth: 1,
          borderRadius: 6,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            afterLabel: function(context) {
              const val = context.raw;
              if (val > 40) return '⚠️ Sobrecarga Crítica (Risco de Burnout)';
              if (val >= 34) return '⚠️ Alerta de Capacidade';
              return '✅ Carga Operacional Segura';
            }
          }
        }
      },
      scales: {
        x: {
          grid: { color: 'rgba(255, 255, 255, 0.05)' },
          ticks: { color: '#94a3b8', font: { family: 'Plus Jakarta Sans', size: 11 } }
        },
        y: {
          beginAtZero: true,
          suggestedMax: 48,
          grid: { color: 'rgba(255, 255, 255, 0.05)' },
          ticks: { color: '#94a3b8', font: { family: 'JetBrains Mono', size: 11 } },
          title: { display: true, text: 'Horas / Semana', color: '#64748b' }
        }
      }
    }
  });
}

function renderScheduleTable(tasks) {
  const tbody = document.getElementById('table-schedule-body');
  if (!tbody) return;

  if (!tasks || tasks.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" class="text-center text-muted">Nenhuma tarefa no cronograma.</td></tr>';
    return;
  }

  let html = '';
  tasks.forEach(t => {
    html += `
      <tr>
        <td><span class="val-badge">${t.ordem}</span></td>
        <td><strong>${t.atividade}</strong></td>
        <td><span class="badge-subtle">${t.cargo}</span></td>
        <td>${t.senioridade_ideal}</td>
        <td>
          <div class="d-flex align-items-center gap-1">
            <i data-lucide="user" style="width:14px;height:14px;color:#3b82f6;"></i>
            <strong>${t.responsavel}</strong>
          </div>
        </td>
        <td><span class="font-mono">${t.horas_planejadas}h</span></td>
        <td class="font-mono text-muted" style="font-size:11px;">${t.data_inicio}</td>
        <td class="font-mono text-light" style="font-size:11px;">${t.data_fim}</td>
      </tr>
    `;
  });

  tbody.innerHTML = html;
  if (window.lucide) window.lucide.createIcons();
}

// Salvar Projeto no Banco Relacional
async function saveCurrentProject() {
  if (!AppState.currentPlan) return;
  const p = AppState.currentPlan;
  const raw = p.rawParams;

  const btn = document.getElementById('btn-save-project');
  btn.disabled = true;
  btn.innerHTML = `<div class="spinner mr-2" style="width:16px;height:16px;"></div><span>Gravando...</span>`;

  try {
    const payload = {
      nome: p.nome_projeto || 'Projeto Sem Nome',
      cliente_id: 1,
      tipo_servico: raw.tipo_servico,
      complexidade: parseInt(raw.complexidade),
      prioridade: parseInt(raw.prioridade),
      dependencia: parseInt(raw.dependencia_externa),
      inicio: raw.data_inicio,
      deadline: raw.prazo_desejado,
      cronograma: p.cronograma.map(c => ({
        ...c,
        horas_planejadas: c.horas_planejadas,
        data_inicio: c.data_inicio_iso,
        data_fim: c.data_fim_iso
      })),
      previsao: {
        modelo: 'XGBoost/RF Pipeline V2',
        probabilidade_atraso: p.resumo.probabilidade_atraso,
        prazo_estimado_modelo_dias: p.resumo.prazo_estimado_modelo_dias,
        risco_atraso: p.resumo.risco_atraso
      }
    };

    const res = await fetch('/api/projects', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    if (!res.ok) throw new Error('Erro ao salvar projeto no banco.');
    const result = await res.json();

    showToast(`✅ ${result.mensagem}`, 'success');
    btn.innerHTML = `<i data-lucide="check"></i><span>Projeto Gravado (#${result.projeto_id})</span>`;

    // Atualizar dados do sistema e banco
    loadSystemStatus();
    loadDatabaseExplorer();

  } catch (err) {
    showToast(`Erro ao gravar: ${err.message}`, 'danger');
    btn.disabled = false;
    btn.innerHTML = `<i data-lucide="save"></i><span>Gravar Projeto no Banco Relacional</span>`;
  }
}

// Exportar Cronograma para CSV (Jira / DevOps)
function exportScheduleCSV() {
  if (!AppState.currentPlan) return;
  const crono = AppState.currentPlan.cronograma;

  let csvContent = '\uFEFF'; // UTF-8 BOM
  csvContent += 'Ordem;Atividade;Cargo;Senioridade_Ideal;Responsavel;Horas_Planejadas;Data_Inicio;Data_Fim\n';

  crono.forEach(t => {
    csvContent += `${t.ordem};"${t.atividade}";"${t.cargo}";"${t.senioridade_ideal}";"${t.responsavel}";${t.horas_planejadas};"${t.data_inicio}";"${t.data_fim}"\n`;
  });

  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `cronograma_${AppState.currentPlan.nome_projeto.toLowerCase().replace(/\s+/g, '_')}.csv`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('Arquivo CSV exportado com sucesso para Jira/DevOps!', 'success');
}

// ==========================================================================
// ABA 3: LABORATÓRIO ML & SIMULADOR
// ==========================================================================

async function loadMLBenchmark() {
  const status = document.getElementById('ml-benchmark-status');
  try {
    const res = await fetch('/api/ml/benchmark');
    if (!res.ok) throw new Error('Falha no benchmark ML');
    const data = await res.json();

    document.getElementById('ml-best-model-name').textContent = `${data.best_classifier} & Regressor V2`;
    if (status) status.textContent = 'Métricas do bundle avaliado: holdout estratificado de 25%; regressão e classificação avaliadas no conjunto separado.';
    
    if (Number.isFinite(data.classification_metrics?.accuracy)) {
      const acc = (data.classification_metrics.accuracy * 100).toFixed(1);
      const f1 = Number.isFinite(data.classification_metrics.f1)
        ? data.classification_metrics.f1.toFixed(3)
        : '—';
      document.getElementById('ml-best-accuracy').textContent = `${acc}%`;
      document.getElementById('ml-best-f1').textContent = f1;
      document.getElementById('kpi-accuracy').textContent = `${acc}%`;
      const context = document.getElementById('kpi-accuracy-context');
      if (context && Number.isFinite(data.classification_metrics?.baseline_accuracy)) {
        const baseline = (data.classification_metrics.baseline_accuracy * 100).toFixed(1);
        const delta = ((data.classification_metrics.accuracy - data.classification_metrics.baseline_accuracy) * 100).toFixed(1);
        const sign = delta > 0 ? '+' : '';
        const f1Note = Number.isFinite(data.classification_metrics?.baseline_f1)
          ? `; F1 ${f1} vs baseline ${data.classification_metrics.baseline_f1.toFixed(3)}`
          : '';
        context.textContent = `Baseline acurácia ${baseline}%; ${sign}${delta} p.p.${f1Note}`;
      }
    }

    if (Number.isFinite(data.regression_metrics?.model_mae) && Number.isFinite(data.regression_metrics?.baseline_mae)) {
      const mae = data.regression_metrics.model_mae.toFixed(1);
      const baseMae = data.regression_metrics.baseline_mae.toFixed(1);
      document.getElementById('ml-mae-reduction').innerHTML = `${mae} dias <small class="text-muted">(Baseline: ${baseMae}d)</small>`;
    } else {
      document.getElementById('ml-mae-reduction').textContent = '—';
    }

    // Renderizar Galeria de Gráficos Científicos
    renderScientificGallery(data.graficos || []);

    // Rodar primeira simulação
    runInteractiveSimulation();

    // Renderizar monitoramento de IA em tempo real com dados locais
    renderLiveMLMonitoring();

  } catch (err) {
    console.error('Erro ML Benchmark:', err);
    document.getElementById('ml-best-model-name').textContent = 'Indisponível';
    document.getElementById('ml-best-accuracy').textContent = '—';
    document.getElementById('ml-best-f1').textContent = '—';
    document.getElementById('ml-mae-reduction').textContent = '—';
    if (status) status.textContent = 'Não foi possível carregar as métricas de avaliação do modelo.';
    renderScientificGallery([]);
  }
}

function renderScientificGallery(graficos) {
  const container = document.getElementById('scientific-gallery');
  if (!container) return;

  container.innerHTML = '';
  graficos.forEach(g => {
    const card = document.createElement('div');
    card.className = 'gallery-card';
    card.setAttribute('role', 'button');
    card.setAttribute('tabindex', '0');
    card.setAttribute('aria-label', `Visualizar evidência gráfica: ${g.titulo}`);

    const imgWrap = document.createElement('div');
    imgWrap.className = 'gallery-img-wrap';
    const img = document.createElement('img');
    img.src = g.url;
    img.alt = g.titulo;
    img.loading = 'lazy';
    imgWrap.appendChild(img);

    const info = document.createElement('div');
    info.className = 'gallery-info';
    const title = document.createElement('div');
    title.className = 'gallery-title';
    title.textContent = g.titulo;
    const desc = document.createElement('div');
    desc.className = 'gallery-desc';
    desc.textContent = g.descricao;
    info.appendChild(title);
    info.appendChild(desc);

    card.appendChild(imgWrap);
    card.appendChild(info);

    const openHandler = () => openImageModal(g.url, g.titulo, g.descricao);
    card.addEventListener('click', openHandler);
    card.addEventListener('keydown', (e) => {
      if ((e.key === 'Enter' || e.key === ' ') && e.target === card) {
        e.preventDefault();
        openHandler();
      }
    });

    container.appendChild(card);
  });
}

function openImageModal(src, title, desc) {
  const modal = document.getElementById('image-modal');
  document.getElementById('modal-image-src').src = src;
  document.getElementById('modal-image-title').textContent = title;
  document.getElementById('modal-image-desc').textContent = desc;
  modal.classList.add('active');
}

async function runInteractiveSimulation() {
  const requestId = ++simulationRequestId;
  const servico = document.getElementById('sim-servico').value;
  const comp = parseInt(document.getElementById('sim-comp').value);
  const ocup = parseFloat(document.getElementById('sim-ocup').value) / 100.0;
  const exp = parseFloat(document.getElementById('sim-exp').value);
  const tam = parseInt(document.getElementById('sim-tam').value);
  const dep = parseInt(document.getElementById('sim-dep').value);
  const prio = parseInt(document.getElementById('sim-prio').value);
  document.getElementById('sim-prob-display').textContent = '…';
  document.getElementById('sim-days-display').textContent = 'Calculando…';
  document.getElementById('sim-risk-badge').textContent = 'Atualizando simulação';

  try {
    const res = await fetch('/api/ml/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tipo_servico: servico,
        complexidade: comp,
        experiencia_equipe: exp,
        tamanho_equipe: tam,
        prioridade: prio,
        tem_dependencia_externa: dep,
        ocupacao_equipe: ocup
      })
    });

    if (!res.ok) {
      const error = await res.json().catch(() => ({}));
      throw new Error(error.detail || `Falha HTTP ${res.status} na simulação`);
    }
    const sim = await res.json();
    if (requestId !== simulationRequestId) return;
    if (!Number.isFinite(Number(sim.prob_atraso)) || !Number.isFinite(Number(sim.prazo_previsto_dias))) {
      throw new Error('A API retornou métricas inválidas para a simulação.');
    }

    const probVal = (Number(sim.prob_atraso) * 100).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    document.getElementById('sim-prob-display').textContent = `${probVal}%`;
    const prazoDias = Number(sim.prazo_previsto_dias).toLocaleString('pt-BR', { maximumFractionDigits: 1 });
    document.getElementById('sim-days-display').textContent = `${prazoDias} dias úteis`;

    const badge = document.getElementById('sim-risk-badge');
    badge.textContent = `Risco ${sim.risco_atraso}`;
    badge.className = `risk-badge ${sim.risco_atraso === 'Alto' ? 'badge-danger' : sim.risco_atraso === 'Medio' ? 'badge-warning' : 'badge-success'}`;

  } catch (err) {
    console.warn('Erro simulação ML:', err);
    if (requestId === simulationRequestId) {
      document.getElementById('sim-prob-display').textContent = '—';
      document.getElementById('sim-days-display').textContent = 'Indisponível';
      const badge = document.getElementById('sim-risk-badge');
      badge.textContent = 'Simulação indisponível';
      badge.className = 'risk-badge badge-warning';
    }
  }
}

// ==========================================================================
// MONITORAMENTO DE IA EM TEMPO REAL (DEMANDAS ATIVAS NO BANCO)
// ==========================================================================

async function renderLiveMLMonitoring(forceFetch = false) {
  const emptyState = document.getElementById('live-ml-empty-state');
  const content = document.getElementById('live-ml-content');
  if (!emptyState || !content) return;

  // Obter tarefas ativas
  let tasks = [];
  let dataLoadError = false;
  const cols = AppState.kanbanData.columns || {};
  tasks = [
    ...(cols.backlog || []),
    ...(cols.in_progress || []),
    ...(cols.review || []),
    ...(cols.done || [])
  ];

  if ((tasks.length === 0 || forceFetch) && window.fetch) {
    try {
      const res = await fetch('/api/kanban');
      if (!res.ok) throw new Error(`Falha HTTP ${res.status} ao carregar demandas`);
      const d = await res.json();
      if (!d.columns) throw new Error('Resposta do Kanban sem colunas');
      AppState.kanbanData.columns = d.columns;
      tasks = [
        ...(d.columns.backlog || []),
        ...(d.columns.in_progress || []),
        ...(d.columns.review || []),
        ...(d.columns.done || [])
      ];
    } catch (e) {
      dataLoadError = true;
      if (forceFetch) tasks = [];
      console.warn('Erro ao carregar tarefas para monitoramento ML:', e);
    }
  }

  tasks = tasks.filter(task => task.status !== 'Concluído');

  // Estado vazio: quando não há demandas no banco
  if (tasks.length === 0) {
    emptyState.style.display = 'block';
    content.style.display = 'none';
    const emptyTitle = emptyState.querySelector('h4');
    const emptyMessage = emptyState.querySelector('p');
    if (emptyTitle) emptyTitle.textContent = dataLoadError ? 'Não foi possível carregar as demandas' : 'Nenhuma demanda ativa no Kanban';
    if (emptyMessage) emptyMessage.textContent = dataLoadError
      ? 'Tente atualizar novamente quando a API do Kanban estiver disponível.'
      : 'Este resumo considera as tarefas em Backlog, Em Andamento e Em Revisão. Tarefas concluídas não entram nos indicadores.';
    const totalEl = document.getElementById('live-ml-total-tasks');
    if (totalEl) totalEl.textContent = '0';
    document.getElementById('live-ml-avg-prob').textContent = '—';
    document.getElementById('live-ml-high-risk-count').textContent = '0';
    document.getElementById('live-ml-total-hours').textContent = '0h';
    if (AppState.liveMlRiskChart) {
      AppState.liveMlRiskChart.destroy();
      AppState.liveMlRiskChart = null;
    }
    if (AppState.liveMlWorkloadChart) {
      AppState.liveMlWorkloadChart.destroy();
      AppState.liveMlWorkloadChart = null;
    }
    return;
  }

  emptyState.style.display = 'none';
  content.style.display = 'block';

  // Métricas acumuladas
  const totalTasks = tasks.length;
  let baixoCount = 0;
  let medioCount = 0;
  let altoCount = 0;
  let sumProb = 0;
  let sumHours = 0;
  const hoursByRole = {};

  tasks.forEach(t => {
    const r = (t.risco_atraso || 'Baixo').trim();
    if (r === 'Alto') altoCount++;
    else if (r === 'Médio' || r === 'Medio') medioCount++;
    else baixoCount++;

    const rawProb = Number(t.probabilidade_atraso);
    const prob = Number.isFinite(rawProb) ? rawProb : 0.20;
    sumProb += prob;

    const h = parseFloat(t.estimativa_horas) || 8.0;
    sumHours += h;

    const cargo = (t.cargo || 'Dev Frontend').trim();
    hoursByRole[cargo] = (hoursByRole[cargo] || 0) + h;
  });

  const avgProbPct = Math.round((sumProb / totalTasks) * 100);

  // Atualizar Mini KPIs
  const elTotal = document.getElementById('live-ml-total-tasks');
  const elAvg = document.getElementById('live-ml-avg-prob');
  const elHigh = document.getElementById('live-ml-high-risk-count');
  const elHours = document.getElementById('live-ml-total-hours');

  if (elTotal) elTotal.textContent = totalTasks;
  if (elAvg) elAvg.textContent = `${avgProbPct}%`;
  if (elHigh) elHigh.textContent = altoCount;
  if (elHours) elHours.textContent = `${Math.round(sumHours)}h`;

  // 1. Gráfico de Rosca: Perfil de Risco ML
  const ctxRisk = document.getElementById('chart-live-ml-risk');
  if (ctxRisk && typeof Chart !== 'undefined') {
    if (AppState.liveMlRiskChart) {
      AppState.liveMlRiskChart.destroy();
    }
    AppState.liveMlRiskChart = new Chart(ctxRisk, {
      type: 'doughnut',
      data: {
        labels: ['Risco Baixo', 'Risco Médio', 'Risco Alto'],
        datasets: [
          {
            data: [baixoCount, medioCount, altoCount],
            backgroundColor: [
              'rgba(16, 185, 129, 0.85)',
              'rgba(245, 158, 11, 0.85)',
              'rgba(239, 68, 68, 0.85)'
            ],
            borderColor: ['#10b981', '#f59e0b', '#ef4444'],
            borderWidth: 2,
            hoverOffset: 4
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '65%',
        plugins: {
          legend: {
            position: 'bottom',
            labels: { boxWidth: 12, font: { size: 11 } }
          },
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const val = ctx.raw || 0;
                const pct = totalTasks > 0 ? Math.round((val / totalTasks) * 100) : 0;
                return ` ${ctx.label}: ${val} demanda(s) (${pct}%)`;
              }
            }
          }
        }
      }
    });
  }

  // 2. Gráfico de Barras: Esforço Horário por Perfil Técnico
  const ctxWorkload = document.getElementById('chart-live-ml-workload');
  if (ctxWorkload && typeof Chart !== 'undefined') {
    if (AppState.liveMlWorkloadChart) {
      AppState.liveMlWorkloadChart.destroy();
    }

    const roleLabels = Object.keys(hoursByRole);
    const roleValues = Object.values(hoursByRole);

    AppState.liveMlWorkloadChart = new Chart(ctxWorkload, {
      type: 'bar',
      data: {
        labels: roleLabels,
        datasets: [
          {
            label: 'Horas Estimadas (ML)',
            data: roleValues,
            backgroundColor: 'rgba(59, 130, 246, 0.75)',
            borderColor: '#3b82f6',
            borderWidth: 1,
            borderRadius: 6
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: 'y',
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => ` ${ctx.raw} horas estimadas`
            }
          }
        },
        scales: {
          x: {
            beginAtZero: true,
            ticks: { font: { size: 11 } },
            grid: { color: 'rgba(0, 0, 0, 0.05)' }
          },
          y: {
            ticks: { font: { size: 11 } },
            grid: { display: false }
          }
        }
      }
    });
  }

  if (window.lucide) window.lucide.createIcons();
}
window.renderLiveMLMonitoring = renderLiveMLMonitoring;

// ==========================================================================
// ABA 4: PROCESS MINING & DFG
// ==========================================================================

async function loadProcessMining(source = 'software_house') {
  const requestId = ++processMiningRequestId;
  AppState.pmSource = source;

  // Botões de alternância
  const btnSh = document.getElementById('btn-pm-sh');
  const btnBpi = document.getElementById('btn-pm-bpi');
  if (source === 'bpi') {
    btnBpi.classList.add('active');
    btnSh.classList.remove('active');
  } else {
    btnSh.classList.add('active');
    btnBpi.classList.remove('active');
  }

  document.getElementById('pm-dataset-name').textContent = 'Carregando Process Mining…';
  document.getElementById('pm-dataset-meta').textContent = 'Carregando eventos da fonte selecionada…';
  ['pm-kpi-cases', 'pm-kpi-leadtime', 'pm-kpi-leadtime-days', 'pm-kpi-bottleneck', 'pm-kpi-rework'].forEach(id => {
    document.getElementById(id).textContent = '—';
  });
  if (AppState.pmStagesChart) {
    AppState.pmStagesChart.destroy();
    AppState.pmStagesChart = null;
  }
  renderPMTransitions([]);
  renderDFGFlow({}, 'N/A');

  try {
    const res = await fetch(`/api/process-mining?source=${source}`);
    if (!res.ok) throw new Error('Falha ao obter dados de Process Mining');
    const data = await res.json();
    if (requestId !== processMiningRequestId) return;
    if (data.origem !== source || !Number.isInteger(data.total_eventos) || data.total_eventos < 0) {
      throw new Error('Resposta incompatível: a API não informou a fonte e a quantidade de eventos carregados.');
    }
    const m = data.metricas;

    // Header info
    document.getElementById('pm-dataset-name').textContent = data.nome_dataset;
    document.getElementById('pm-dataset-meta').textContent = `${data.total_eventos.toLocaleString('pt-BR')} eventos carregados • Fundamentação: Wik (2025) e Mendes et al. (2018)`;
    document.getElementById('pm-kpi-cases').textContent = m.total_casos;
    document.getElementById('pm-kpi-leadtime').innerHTML = `${m.throughput_medio_horas} <span class="unit">horas</span>`;
    document.getElementById('pm-kpi-leadtime-days').textContent = `~${m.throughput_medio_dias} dias corridos`;
    document.getElementById('pm-kpi-bottleneck').textContent = m.estagio_gargalo;
    document.getElementById('pm-kpi-rework').textContent = `${m.pct_retrabalho}%`;

    // Atualizar KPI do Dashboard principal se for Software House
    if (source === 'software_house') {
      document.getElementById('kpi-throughput').innerHTML = `${m.throughput_medio_dias} <span class="unit">dias</span>`;
      document.getElementById('kpi-rework').textContent = `${m.pct_retrabalho}%`;
    }

    // Gráfico de Duração por Estágio
    renderPMStagesChart(m.media_por_estagio || {});

    // Tabela de Transições
    renderPMTransitions(m.transicoes || []);

    // Visual DFG Workflow
    renderDFGFlow(m.media_por_estagio || {}, m.estagio_gargalo);

  } catch (err) {
    if (requestId !== processMiningRequestId) return;
    console.error('Erro Process Mining:', err);
    document.getElementById('pm-dataset-name').textContent = source === 'bpi' ? 'BPI Challenge 2019 indisponível' : 'Software House indisponível';
    document.getElementById('pm-dataset-meta').textContent = `Não foi possível carregar os dados: ${err.message}`;
    ['pm-kpi-cases', 'pm-kpi-leadtime', 'pm-kpi-leadtime-days', 'pm-kpi-bottleneck', 'pm-kpi-rework'].forEach(id => {
      document.getElementById(id).textContent = '—';
    });
    renderPMTransitions([]);
    renderDFGFlow({}, 'N/A');
    showToast('Não foi possível carregar os dados de Process Mining.', 'warning');
  }
}

function renderPMStagesChart(stages) {
  const ctx = document.getElementById('chart-pm-stages');
  if (!ctx || typeof Chart === 'undefined') return;

  const labels = Object.keys(stages);
  const vals = Object.values(stages);

  if (AppState.pmStagesChart) {
    AppState.pmStagesChart.destroy();
  }

  AppState.pmStagesChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: labels,
      datasets: [
        {
          label: 'Duração Média (Horas)',
          data: vals,
          backgroundColor: labels.map((_, i) => i === 0 ? 'rgba(239, 68, 68, 0.85)' : 'rgba(59, 130, 246, 0.85)'),
          borderColor: labels.map((_, i) => i === 0 ? '#ef4444' : '#3b82f6'),
          borderWidth: 1,
          borderRadius: 6,
        }
      ]
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false }
      },
      scales: {
        x: {
          grid: { color: 'rgba(255, 255, 255, 0.05)' },
          ticks: { color: '#94a3b8', font: { family: 'JetBrains Mono', size: 11 } }
        },
        y: {
          grid: { display: false },
          ticks: { color: '#cbd5e1', font: { family: 'Plus Jakarta Sans', size: 11, weight: '600' } }
        }
      }
    }
  });
}

function renderPMTransitions(transicoes) {
  const tbody = document.getElementById('pm-transitions-body');
  if (!tbody) return;

  if (!transicoes || transicoes.length === 0) {
    tbody.innerHTML = '<tr><td colspan="4" class="text-center text-muted">Sem transições mapeadas.</td></tr>';
    return;
  }

  let html = '';
  transicoes.slice(0, 10).forEach(t => {
    html += `
      <tr>
        <td><strong>${t.de}</strong></td>
        <td><strong>${t.para}</strong></td>
        <td><span class="val-badge">${t.frequencia}x</span></td>
        <td><span class="font-mono text-muted">${t.tempo_espera_medio_horas}h</span></td>
      </tr>
    `;
  });

  tbody.innerHTML = html;
}

function renderDFGFlow(stages, gargalo) {
  const container = document.getElementById('dfg-nodes-row');
  if (!container) return;

  const stageKeys = Object.keys(stages);
  if (stageKeys.length === 0) {
    container.innerHTML = '<span class="text-muted">Fluxo padrão não identificado.</span>';
    return;
  }

  let html = '';
  stageKeys.slice(0, 5).forEach((st, idx) => {
    const isBottleneck = st === gargalo;
    const dur = stages[st] || 0;

    html += `
      <div class="dfg-node ${isBottleneck ? 'bottleneck' : ''}">
        <div class="dfg-node-title">${st}</div>
        <div class="dfg-node-sub">${dur.toFixed(1)}h média</div>
        ${isBottleneck ? '<span class="badge-subtle text-danger mt-1">Gargalo</span>' : ''}
      </div>
    `;

    if (idx < Math.min(stageKeys.length, 5) - 1) {
      html += `
        <div class="dfg-arrow">
          <i data-lucide="arrow-right"></i>
          <span>Fluxo</span>
        </div>
      `;
    }
  });

  container.innerHTML = html;
  if (window.lucide) window.lucide.createIcons();
}

// ==========================================================================
// ABA 5: EXPLORADOR DO BANCO DE DADOS RELACIONAL
// ==========================================================================

async function loadDatabaseExplorer() {
  try {
    const res = await fetch('/api/database/summary');
    if (!res.ok) throw new Error('Falha ao ler banco de dados');
    const data = await res.json();
    AppState.dbData = data;

    // Atualizar contadores das abas
    if (data.projetos) document.getElementById('count-tab-projetos').textContent = data.projetos.length;
    if (data.tarefas) document.getElementById('count-tab-tarefas').textContent = data.tarefas.length;
    if (data.colaboradores) document.getElementById('count-tab-colaboradores').textContent = data.colaboradores.length;
    if (data.eventos) document.getElementById('count-tab-eventos').textContent = data.eventos.length;

    // Renderizar tabela de projetos recentes no Dashboard
    renderDashboardRecentProjects(data.projetos || []);

    // Renderizar tabela ativa do explorador
    renderDbActiveTable(AppState.activeDbTable);

  } catch (err) {
    console.error('Erro no banco explorer:', err);
  }
}

function renderDashboardRecentProjects(projects) {
  const tbody = document.getElementById('dashboard-recent-projects-body');
  if (!tbody) return;

  if (!projects || projects.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">Nenhum projeto encontrado.</td></tr>';
    return;
  }

  let html = '';
  projects.slice(0, 7).forEach(p => {
    const statusClass = p.status === 'Concluído' ? 'success' : p.status === 'Em Andamento' ? 'warning' : 'primary';
    html += `
      <tr>
        <td><span class="font-mono">#${p.id}</span></td>
        <td><strong>${p.nome}</strong></td>
        <td><span class="badge-subtle">${p.tipo_servico}</span></td>
        <td><span class="val-badge">${p.complexidade}/5</span></td>
        <td class="font-mono text-muted" style="font-size:11px;">${p.deadline}</td>
        <td><span class="status-badge ${p.status === 'Planejado' ? 'warning' : 'success'}">${p.status}</span></td>
      </tr>
    `;
  });

  tbody.innerHTML = html;
}

function renderDbActiveTable(tableName, searchFilter = '') {
  AppState.activeDbTable = tableName;
  const rows = AppState.dbData[tableName] || [];
  const thead = document.getElementById('db-explorer-thead');
  const tbody = document.getElementById('db-explorer-tbody');

  // Filtrar se houver texto de busca
  const query = searchFilter.toLowerCase().trim();
  const filteredRows = query ? rows.filter(r => JSON.stringify(r).toLowerCase().includes(query)) : rows;

  if (filteredRows.length === 0) {
    thead.innerHTML = '<tr><th>Resultado</th></tr>';
    tbody.innerHTML = '<tr><td class="text-center text-muted py-4">Nenhum registro encontrado nesta tabela.</td></tr>';
    return;
  }

  // Cabeçalhos a partir das chaves do primeiro registro
  const cols = Object.keys(filteredRows[0]);
  let thHtml = '<tr>';
  cols.forEach(c => {
    thHtml += `<th>${escapeHtml(c.toUpperCase())}</th>`;
  });
  if (tableName === 'colaboradores') {
    thHtml += '<th style="text-align:center;">AÇÕES</th>';
  }
  thHtml += '</tr>';
  thead.innerHTML = thHtml;

  // Linhas
  let trHtml = '';
  filteredRows.forEach(row => {
    trHtml += '<tr>';
    cols.forEach(c => {
      let val = row[c];
      if (val === null || val === undefined) val = '-';
      if (typeof val === 'boolean' || c === 'ativo') {
        const isTrue = val === true || val === 1 || val === '1';
        val = `<span class="${isTrue ? 'badge-status-active' : 'badge-status-inactive'}">${isTrue ? 'Ativo' : 'Inativo'}</span>`;
      } else {
        val = escapeHtml(String(val));
      }
      trHtml += `<td>${val}</td>`;
    });

    if (tableName === 'colaboradores') {
      const isAct = row.ativo === true || row.ativo === 1 || row.ativo === '1';
      trHtml += `
        <td style="text-align:center; white-space:nowrap;">
          <button type="button" class="btn-colab-action btn-edit-colab" data-id="${row.id}">
            Editar
          </button>
          <button type="button" class="btn-colab-action btn-toggle-colab" data-id="${row.id}" data-active="${isAct ? 1 : 0}">
            ${isAct ? 'Inativar' : 'Ativar'}
          </button>
        </td>
      `;
    }
    trHtml += '</tr>';
  });
  tbody.innerHTML = trHtml;

  if (tableName === 'colaboradores') {
    tbody.querySelectorAll('.btn-edit-colab').forEach(btn => {
      btn.addEventListener('click', () => {
        const id = parseInt(btn.getAttribute('data-id'));
        const colab = filteredRows.find(r => r.id === id);
        if (colab) openCollaboratorModal(colab);
      });
    });

    tbody.querySelectorAll('.btn-toggle-colab').forEach(btn => {
      btn.addEventListener('click', () => {
        const id = parseInt(btn.getAttribute('data-id'));
        const act = parseInt(btn.getAttribute('data-active')) === 1;
        toggleCollaboratorStatus(id, act);
      });
    });
  }

  if (window.lucide) window.lucide.createIcons();
}

// ==========================================================================
// GERENCIADOR DE BANCO DE DADOS & NOVOS RECURSOS (FRONTEND)
// ==========================================================================

function openCollaboratorModal(colab = null) {
  const modal = document.getElementById('modal-add-collaborator');
  const title = document.getElementById('modal-collaborator-title');
  const form = document.getElementById('form-add-collaborator');
  if (!modal || !form) return;

  form.reset();
  if (colab) {
    title.textContent = 'Editar Colaborador(a)';
    document.getElementById('colab-id').value = colab.id || '';
    document.getElementById('colab-nome').value = colab.nome || colab.membro || '';
    document.getElementById('colab-cargo').value = colab.cargo || 'Dev Frontend';
    document.getElementById('colab-senioridade').value = colab.senioridade || 'Pleno';
    document.getElementById('colab-experiencia').value = colab.experiencia || 3.5;
    document.getElementById('colab-capacidade').value = colab.capacidade_horas_semana || 40;
    document.getElementById('colab-especialidades').value = colab.especialidades || '';
    document.getElementById('colab-ativo').checked = colab.ativo !== false && colab.ativo !== 0;
  } else {
    title.textContent = 'Cadastrar Novo Colaborador (Pessoa)';
    document.getElementById('colab-id').value = '';
    document.getElementById('colab-experiencia').value = '3.5';
    document.getElementById('colab-capacidade').value = '40';
    document.getElementById('colab-ativo').checked = true;
  }

  modal.classList.add('active');
  if (window.lucide) window.lucide.createIcons();
}

function closeCollaboratorModal() {
  const modal = document.getElementById('modal-add-collaborator');
  if (modal) modal.classList.remove('active');
}

function openAddColumnModal() {
  const modal = document.getElementById('modal-add-column');
  const form = document.getElementById('form-add-column');
  if (!modal || !form) return;
  form.reset();
  modal.classList.add('active');
  if (window.lucide) window.lucide.createIcons();
}

function closeAddColumnModal() {
  const modal = document.getElementById('modal-add-column');
  if (modal) modal.classList.remove('active');
}

async function handleSaveCollaborator(e) {
  e.preventDefault();
  const colabId = document.getElementById('colab-id').value;
  const payload = {
    nome: document.getElementById('colab-nome').value.trim(),
    cargo: document.getElementById('colab-cargo').value,
    senioridade: document.getElementById('colab-senioridade').value,
    experiencia: parseFloat(document.getElementById('colab-experiencia').value) || 3.0,
    capacidade_horas_semana: parseFloat(document.getElementById('colab-capacidade').value) || 40.0,
    especialidades: document.getElementById('colab-especialidades').value.trim(),
    ativo: document.getElementById('colab-ativo').checked,
  };

  try {
    const url = colabId ? `/api/collaborators/${colabId}` : '/api/collaborators';
    const method = colabId ? 'PUT' : 'POST';

    const res = await fetch(url, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Erro ao salvar colaborador');

    showToast(data.mensagem || 'Colaborador salvo com sucesso!', 'success');
    closeCollaboratorModal();

    await loadTeamAndDashboard();
    await loadKanbanData();
    await loadDatabaseExplorer();

  } catch (err) {
    console.error('Erro ao salvar colaborador:', err);
    showToast(err.message, 'danger');
  }
}

async function toggleCollaboratorStatus(colabId, currentActive) {
  try {
    const res = await fetch(`/api/collaborators/${colabId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ativo: !currentActive }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Erro ao atualizar status');

    showToast(data.mensagem || 'Status atualizado com sucesso!', 'success');
    await loadTeamAndDashboard();
    await loadKanbanData();
    await loadDatabaseExplorer();
  } catch (err) {
    console.error('Erro ao alternar status do colaborador:', err);
    showToast(err.message, 'danger');
  }
}

async function handleAddColumn(e) {
  e.preventDefault();
  const payload = {
    tabela: document.getElementById('col-table').value,
    coluna: document.getElementById('col-name').value.trim(),
    tipo: document.getElementById('col-type').value,
    valor_padrao: document.getElementById('col-default').value.trim(),
  };

  try {
    const res = await fetch('/api/database/add-column', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Erro ao adicionar coluna');

    if (data.sucesso) {
      showToast(data.mensagem, 'success');
      closeAddColumnModal();
      await loadDatabaseExplorer();
    } else {
      showToast(data.mensagem, 'warning');
    }
  } catch (err) {
    console.error('Erro ao adicionar coluna:', err);
    showToast(err.message, 'danger');
  }
}

async function handleExecuteSQL() {
  const input = document.getElementById('db-sql-input');
  const statusEl = document.getElementById('db-sql-status');
  const query = input ? input.value.trim() : '';

  if (!query) {
    showToast('Digite uma instrução SQL para executar.', 'warning');
    return;
  }

  if (statusEl) statusEl.textContent = 'Executando instrução no banco...';

  try {
    const res = await fetch('/api/database/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, max_linhas: 100 }),
    });

    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Erro na execução SQL');

    if (data.tipo === 'SELECT') {
      const thead = document.getElementById('db-explorer-thead');
      const tbody = document.getElementById('db-explorer-tbody');

      if (data.colunas && thead) {
        let thHtml = '<tr>';
        data.colunas.forEach(c => { thHtml += `<th>${escapeHtml(c.toUpperCase())}</th>`; });
        thHtml += '</tr>';
        thead.innerHTML = thHtml;
      }

      if (tbody) {
        if (!data.linhas || data.linhas.length === 0) {
          tbody.innerHTML = '<tr><td colspan="100%" class="text-center text-muted py-3">Consulta retornou 0 linhas.</td></tr>';
        } else {
          let trHtml = '';
          data.linhas.forEach(row => {
            trHtml += '<tr>';
            row.forEach(val => {
              trHtml += `<td>${val !== null ? escapeHtml(String(val)) : '<span class="text-muted">NULL</span>'}</td>`;
            });
            trHtml += '</tr>';
          });
          tbody.innerHTML = trHtml;
        }
      }

      if (statusEl) statusEl.textContent = `Consulta executada: ${data.total_retornado} linhas retornadas.`;
      showToast(`Consulta executada com sucesso (${data.total_retornado} registros)!`, 'success');

    } else {
      if (statusEl) statusEl.textContent = `Comando executado com sucesso! Linhas afetadas: ${data.linhas_afetadas}`;
      showToast(`Comando executado! Linhas afetadas: ${data.linhas_afetadas}`, 'success');
      await loadDatabaseExplorer();
    }
  } catch (err) {
    console.error('Erro ao executar SQL:', err);
    if (statusEl) statusEl.textContent = `Erro: ${err.message}`;
    showToast(err.message, 'danger');
  }
}


// ==========================================================================
// ABA 6: COPILOTO IA (OLLAMA & AGENT EXPERT)
// ==========================================================================

let isChatSubmitting = false;

async function sendChatMessage(promptText) {
  if (isChatSubmitting) return;

  const input = document.getElementById('chat-input');
  const btnSend = document.getElementById('btn-send-chat');
  const question = promptText || (input ? input.value.trim() : '');
  if (!question) return;

  isChatSubmitting = true;
  if (input) {
    input.value = '';
    input.disabled = true;
  }
  if (btnSend) {
    btnSend.disabled = true;
  }

  const chatContainer = document.getElementById('chat-messages');
  if (!chatContainer) {
    isChatSubmitting = false;
    if (input) input.disabled = false;
    if (btnSend) btnSend.disabled = false;
    return;
  }

  // 1. Mensagem do Usuário
  const userMsgHtml = `
    <div class="message-bubble user">
      <div class="bubble-sender">
        <span>Você</span>
        <i data-lucide="user"></i>
      </div>
      <div class="bubble-text">${escapeHtml(question)}</div>
      <div class="bubble-time">Agora</div>
    </div>
  `;
  chatContainer.insertAdjacentHTML('beforeend', userMsgHtml);

  // 2. Indicador de Digitação (Bot)
  const typingId = `typing-${Date.now()}`;
  const typingHtml = `
    <div class="message-bubble bot" id="${typingId}">
      <div class="bubble-sender">
        <i data-lucide="bot"></i>
        <span>Copiloto Smart Capabilities</span>
      </div>
      <div class="bubble-text">
        <div class="d-flex align-items-center gap-2">
          <div class="spinner" style="width:14px;height:14px;border-width:2px;"></div>
          <span>Analisando dados do sistema...</span>
        </div>
      </div>
    </div>
  `;
  chatContainer.insertAdjacentHTML('beforeend', typingHtml);
  chatContainer.scrollTop = chatContainer.scrollHeight;
  if (window.lucide) window.lucide.createIcons();

  // 3. Chamada à API
  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question: question,
        context: { current_plan: AppState.currentPlan ? AppState.currentPlan.resumo : null }
      })
    });

    if (!res.ok) throw new Error('Falha ao comunicar com o Copiloto.');
    const data = await res.json();

    const typingElem = document.getElementById(typingId);
    if (typingElem) {
      typingElem.querySelector('.bubble-text').innerHTML = formatMarkdown(String(data.reply || 'O Copiloto não retornou uma resposta.'));
      const time = document.createElement('div');
      time.className = 'bubble-time';
      time.textContent = `${data.provider || 'Copiloto'} • Agora`;
      typingElem.appendChild(time);
      if (data.notice) {
        const notice = document.createElement('div');
        notice.className = 'bubble-time';
        notice.textContent = data.notice;
        typingElem.appendChild(notice);
      }
    }

  } catch (err) {
    const typingElem = document.getElementById(typingId);
    if (typingElem) {
      const message = typingElem.querySelector('.bubble-text');
      message.textContent = 'Não foi possível processar a pergunta. Tente novamente.';
      message.classList.add('text-danger');
    }
  } finally {
    isChatSubmitting = false;
    if (input) {
      input.disabled = false;
      input.focus();
    }
    if (btnSend) {
      btnSend.disabled = false;
    }
    chatContainer.scrollTop = chatContainer.scrollHeight;
    if (window.lucide) window.lucide.createIcons();
  }
}

function formatMarkdown(text) {
  if (!text) return '';
  let formatted = escapeHtml(text);
  formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  formatted = formatted.replace(/\*(.*?)\*/g, '<em>$1</em>');
  formatted = formatted.replace(/`(.*?)`/g, '<code style="background:rgba(255,255,255,0.1);padding:2px 4px;border-radius:3px;">$1</code>');
  formatted = formatted.replace(/\n\n/g, '<br><br>');
  formatted = formatted.replace(/\n/g, '<br>');
  return formatted;
}

function escapeHtml(str) {
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function closeAllOpenModals() {
  const plannerModal = document.getElementById('modal-planner-task');
  if (plannerModal && plannerModal.classList.contains('active')) {
    closePlannerModal();
  }
  const colabModal = document.getElementById('modal-add-collaborator');
  if (colabModal && colabModal.classList.contains('active')) {
    closeCollaboratorModal();
  }
  const colModal = document.getElementById('modal-add-column');
  if (colModal && colModal.classList.contains('active')) {
    closeAddColumnModal();
  }
  const imgModal = document.getElementById('image-modal');
  if (imgModal && imgModal.classList.contains('active')) {
    imgModal.classList.remove('active');
  }
}

// ==========================================================================
// LISTENERS & EVENTOS DA INTERFACE
// ==========================================================================

function initEventListeners() {
  // --- LISTENERS DO QUADRO KANBAN ÁGIL (JIRA / PLANNER) ---
  const kanbanSearch = document.getElementById('kanban-search-input');
  if (kanbanSearch) {
    kanbanSearch.addEventListener('input', (e) => {
      AppState.kanbanData.searchQuery = e.target.value.toLowerCase().trim();
      renderKanbanColumns();
    });
  }

  const kanbanFilterTeam = document.getElementById('kanban-filter-team');
  if (kanbanFilterTeam) {
    kanbanFilterTeam.addEventListener('change', (e) => {
      AppState.kanbanData.filterAssignee = e.target.value;
      renderKanbanColumns();
    });
  }

  const kanbanFilterProj = document.getElementById('kanban-filter-project');
  if (kanbanFilterProj) {
    kanbanFilterProj.addEventListener('change', (e) => {
      AppState.kanbanData.filterProject = e.target.value;
      renderKanbanColumns();
    });
  }

  const btnFilterRisk = document.getElementById('btn-filter-high-risk');
  if (btnFilterRisk) {
    btnFilterRisk.addEventListener('click', () => {
      AppState.kanbanData.filterHighRisk = !AppState.kanbanData.filterHighRisk;
      btnFilterRisk.classList.toggle('active', AppState.kanbanData.filterHighRisk);
      renderKanbanColumns();
    });
  }

  const btnRefreshKanban = document.getElementById('btn-refresh-kanban');
  if (btnRefreshKanban) {
    btnRefreshKanban.addEventListener('click', () => {
      loadKanbanBoard();
      showToast('Quadro Kanban sincronizado com o banco!', 'info');
    });
  }

  // --- MODAL DETALHADO MICROSOFT PLANNER ---
  const btnNewTask = document.getElementById('btn-kanban-new-task');
  const btnAddBacklog = document.getElementById('btn-add-backlog-task');
  if (btnNewTask) btnNewTask.addEventListener('click', () => openPlannerModal(null));
  if (btnAddBacklog) btnAddBacklog.addEventListener('click', () => openPlannerModal(null));

  const btnClosePlanner = document.getElementById('btn-close-planner-modal');
  const btnCancelPlanner = document.getElementById('btn-cancel-planner-modal');
  if (btnClosePlanner) btnClosePlanner.addEventListener('click', closePlannerModal);
  if (btnCancelPlanner) btnCancelPlanner.addEventListener('click', closePlannerModal);

  // Fechamento de modais pelo clique no backdrop (sem afetar cliques no conteúdo interno)
  document.querySelectorAll('.modal-backdrop').forEach(modalEl => {
    modalEl.addEventListener('click', (e) => {
      if (e.target === modalEl) {
        if (modalEl.id === 'modal-planner-task') closePlannerModal();
        else if (modalEl.id === 'modal-add-collaborator') closeCollaboratorModal();
        else if (modalEl.id === 'modal-add-column') closeAddColumnModal();
        else modalEl.classList.remove('active');
      }
    });
  });

  // Atalho de teclado Esc para fechar qualquer modal ativo
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      closeAllOpenModals();
    }
  });

  // Botão Smart Fill
  const btnSmartFill = document.getElementById('btn-trigger-smart-fill');
  if (btnSmartFill) {
    btnSmartFill.addEventListener('click', triggerSmartFill);
  }

  // Ação Rápida do Planner (Iniciar Tarefa / Concluir)
  const btnQuickAction = document.getElementById('btn-planner-quick-action');
  if (btnQuickAction) {
    btnQuickAction.addEventListener('click', handlePlannerQuickAction);
  }

  // Adicionar Item no Checklist
  const btnAddChecklist = document.getElementById('btn-add-checklist-item');
  const inputNewChecklist = document.getElementById('planner-new-item-input');
  if (btnAddChecklist) {
    btnAddChecklist.addEventListener('click', addPlannerChecklistItem);
  }
  if (inputNewChecklist) {
    inputNewChecklist.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        addPlannerChecklistItem();
      }
    });
  }

  // Mudança de Responsável atualiza Avatar
  const selectAssignee = document.getElementById('planner-assignee');
  if (selectAssignee) {
    selectAssignee.addEventListener('change', (e) => {
      const name = e.target.value;
      const initial = name && name.length > 0 ? name.charAt(0).toUpperCase() : '?';
      document.getElementById('planner-avatar-preview').textContent = initial;
    });
  }

  // Submissão do Formulário do Planner
  const formPlanner = document.getElementById('form-planner-task');
  if (formPlanner) {
    formPlanner.addEventListener('submit', savePlannerTask);
  }


  // --- LISTENERS DOS DEMAIS MÓDULOS ---
  // Submissão do Formulário de Planejamento
  const formPlan = document.getElementById('form-plan-project');
  if (formPlan) {
    formPlan.addEventListener('submit', (e) => {
      e.preventDefault();
      const tipo = document.getElementById('plan-tipo-servico').value;
      const nome = document.getElementById('plan-nome-projeto').value;
      const comp = document.getElementById('plan-complexidade').value;
      
      const prioBtn = document.querySelector('#control-prioridade .segment-btn.active');
      const prio = prioBtn ? prioBtn.getAttribute('data-val') : 2;

      const depBtn = document.querySelector('#control-dependencia .segment-btn.active');
      const dep = depBtn ? depBtn.getAttribute('data-val') : 0;

      const ini = document.getElementById('plan-data-inicio').value;
      const dead = document.getElementById('plan-deadline').value;

      calculatePlan({
        tipo_servico: tipo,
        nome_projeto: nome,
        complexidade: comp,
        prioridade: prio,
        dependencia_externa: dep,
        data_inicio: ini,
        prazo_desejado: dead
      });
    });
  }

  // Gravar Projeto
  const btnSave = document.getElementById('btn-save-project');
  if (btnSave) {
    btnSave.addEventListener('click', saveCurrentProject);
  }

  // Exportar CSV
  const btnCsv = document.getElementById('btn-export-csv');
  if (btnCsv) {
    btnCsv.addEventListener('click', exportScheduleCSV);
  }

  // Atualizar Monitoramento ML em Tempo Real
  const btnRefreshLiveMl = document.getElementById('btn-refresh-live-ml');
  if (btnRefreshLiveMl) {
    btnRefreshLiveMl.addEventListener('click', () => {
      renderLiveMLMonitoring(true);
      showToast('Métricas de IA em tempo real atualizadas!', 'info');
    });
  }

  // Alternar fonte de Process Mining
  const btnPmSh = document.getElementById('btn-pm-sh');
  const btnPmBpi = document.getElementById('btn-pm-bpi');
  if (btnPmSh) btnPmSh.addEventListener('click', () => loadProcessMining('software_house'));
  if (btnPmBpi) btnPmBpi.addEventListener('click', () => loadProcessMining('bpi'));

  // Abas internas do explorador de banco
  const dbTabs = document.querySelectorAll('.table-tab');
  dbTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      dbTabs.forEach(t => t.classList.remove('active'));
      tab.classList.add('active');
      const targetTable = tab.getAttribute('data-table');
      renderDbActiveTable(targetTable);
    });
  });

  // Campo de busca do banco de dados
  const dbSearch = document.getElementById('db-search-input');
  if (dbSearch) {
    dbSearch.addEventListener('input', (e) => {
      renderDbActiveTable(AppState.activeDbTable, e.target.value);
    });
  }

  // Chat: envio por botão e tecla Enter
  const btnSendChat = document.getElementById('btn-send-chat');
  const chatInput = document.getElementById('chat-input');
  if (btnSendChat) btnSendChat.addEventListener('click', () => sendChatMessage());
  if (chatInput) {
    chatInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        sendChatMessage();
      }
    });
  }

  // Chips de perguntas rápidas do Copiloto
  const chips = document.querySelectorAll('.chip-btn');
  chips.forEach(chip => {
    chip.addEventListener('click', () => {
      const prompt = chip.getAttribute('data-prompt');
      sendChatMessage(prompt);
    });
  });

  // Fechar modal de imagem
  const btnCloseModal = document.getElementById('btn-close-modal');
  const modal = document.getElementById('image-modal');
  if (btnCloseModal && modal) {
    btnCloseModal.addEventListener('click', () => modal.classList.remove('active'));
    modal.addEventListener('click', (e) => {
      if (e.target === modal) modal.classList.remove('active');
    });
  }

  // Atualizar Equipe
  const btnRefreshTeam = document.getElementById('btn-refresh-team');
  if (btnRefreshTeam) {
    btnRefreshTeam.addEventListener('click', () => {
      loadTeamAndDashboard();
      showToast('Carga da equipe recalculada!', 'success');
    });
  }

  // --- Ações do Banco de Dados & Modais ---
  const btnDbAddColab = document.getElementById('btn-db-add-collaborator');
  if (btnDbAddColab) btnDbAddColab.addEventListener('click', () => openCollaboratorModal());

  const btnCloseColabModal = document.getElementById('btn-close-colab-modal');
  const btnCancelColabModal = document.getElementById('btn-cancel-colab-modal');
  if (btnCloseColabModal) btnCloseColabModal.addEventListener('click', () => closeCollaboratorModal());
  if (btnCancelColabModal) btnCancelColabModal.addEventListener('click', () => closeCollaboratorModal());

  const formAddColab = document.getElementById('form-add-collaborator');
  if (formAddColab) formAddColab.addEventListener('submit', handleSaveCollaborator);

  const btnDbAddCol = document.getElementById('btn-db-add-column');
  if (btnDbAddCol) btnDbAddCol.addEventListener('click', () => openAddColumnModal());

  const btnCloseColModal = document.getElementById('btn-close-column-modal');
  const btnCancelColModal = document.getElementById('btn-cancel-column-modal');
  if (btnCloseColModal) btnCloseColModal.addEventListener('click', () => closeAddColumnModal());
  if (btnCancelColModal) btnCancelColModal.addEventListener('click', () => closeAddColumnModal());

  const formAddCol = document.getElementById('form-add-column');
  if (formAddCol) formAddCol.addEventListener('submit', handleAddColumn);

  const btnToggleSql = document.getElementById('btn-toggle-sql-console');
  const sqlPanel = document.getElementById('db-sql-console-panel');
  if (btnToggleSql && sqlPanel) {
    btnToggleSql.addEventListener('click', () => {
      const isHidden = sqlPanel.style.display === 'none';
      sqlPanel.style.display = isHidden ? 'block' : 'none';
      if (isHidden && window.lucide) window.lucide.createIcons();
    });
  }

  const sqlPresets = document.getElementById('db-sql-presets');
  const sqlInput = document.getElementById('db-sql-input');
  if (sqlPresets && sqlInput) {
    sqlPresets.addEventListener('change', () => {
      if (sqlPresets.value) sqlInput.value = sqlPresets.value;
    });
  }

  const btnRunSql = document.getElementById('btn-db-run-sql');
  if (btnRunSql) btnRunSql.addEventListener('click', handleExecuteSQL);

  const btnRefreshDb = document.getElementById('btn-refresh-db');
  if (btnRefreshDb) {
    btnRefreshDb.addEventListener('click', async () => {
      await loadDatabaseExplorer();
      showToast('Dados do banco de dados atualizados!', 'info');
    });
  }
}

// ==========================================================================
// NOTIFICAÇÕES TOAST
// ==========================================================================

function showToast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  
  const iconMap = {
    success: 'check-circle',
    warning: 'alert-triangle',
    danger: 'x-circle',
    info: 'info'
  };

  toast.innerHTML = `
    <i data-lucide="${iconMap[type] || 'info'}"></i>
    <span>${message}</span>
  `;

  container.appendChild(toast);
  if (window.lucide) window.lucide.createIcons();

  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(100%)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}
