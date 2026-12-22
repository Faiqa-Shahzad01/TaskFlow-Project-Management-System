(() => {
  const $ = (id) => document.getElementById(id);
  const token = localStorage.getItem('tf_token');
  let currentUser = {};
  let allTasks = [];
  let editingTaskId = null;
  let currentFilter = 'all';
  let currentView = 'board';
  let draggedTaskId = null;
  const priorityRank = { urgent: 0, high: 1, medium: 2, low: 3 };
  const tagPalette = ['#6387e8', '#a17be2', '#28a88d', '#d9983d', '#d66e85', '#4b9fb0'];
  const todayISO = () => {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  };
  const escapeHTML = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[char]);

  if (!token) {
    window.location.replace('/');
    return;
  }

  async function api(method, path, body) {
    const options = {
      method,
      headers: { Authorization: `Bearer ${token}` },
    };
    if (body !== undefined) {
      options.headers['Content-Type'] = 'application/json';
      options.body = JSON.stringify(body);
    }
    const response = await fetch(`/api${path}`, options);
    if (response.status === 401) {
      logout(false);
      throw new Error('Your session has expired. Please sign in again.');
    }
    const contentType = response.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await response.json() : await response.text();
    if (!response.ok) {
      const detail = typeof data === 'object' && data ? data.detail : data;
      const message = Array.isArray(detail) ? detail.map((item) => item.msg).join(' ') : detail;
      throw new Error(message || 'The request could not be completed.');
    }
    return data;
  }

  function toast(message, type = 'info') {
    const region = $('toast-region');
    const item = document.createElement('div');
    item.className = `toast ${type}`;
    item.textContent = message;
    region.appendChild(item);
    window.setTimeout(() => item.remove(), 3200);
  }

  function logout(announce = true) {
    localStorage.removeItem('tf_token');
    localStorage.removeItem('tf_user');
    if (announce) toast('Signed out. See you next time.', 'success');
    window.location.replace('/');
  }

  function localDateLabel(iso) {
    if (!iso) return 'No due date';
    const parts = iso.split('-').map(Number);
    if (parts.length !== 3 || parts.some(Number.isNaN)) return iso;
    return new Date(parts[0], parts[1] - 1, parts[2]).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }

  function isOverdue(task) {
    return Boolean(task.due_date && task.due_date < todayISO() && !task.completed && task.status !== 'completed');
  }

  function setUser(user) {
    currentUser = user || {};
    const name = currentUser.name || 'TaskFlow user';
    const initial = name.trim().charAt(0).toUpperCase() || 'T';
    $('user-name-text').textContent = name;
    $('user-email-text').textContent = currentUser.email || '';
    $('user-avatar').textContent = initial;
    $('top-avatar').textContent = initial;
    const color = currentUser.avatar_color || '#557fe8';
    $('user-avatar').style.background = color;
    $('top-avatar').style.background = color;
    localStorage.setItem('tf_user', JSON.stringify(currentUser));
  }

  async function init() {
    try {
      const user = await api('GET', '/auth/me');
      setUser(user);
      $('today-date').textContent = new Date().toLocaleDateString(undefined, { weekday: 'short', month: 'long', day: 'numeric' });
      await loadTasks();
    } catch (error) {
      if (localStorage.getItem('tf_token')) toast(error.message, 'error');
    }
  }

  async function loadTasks() {
    try {
      const [tasks, stats] = await Promise.all([
        api('GET', '/tasks/'),
        api('GET', '/tasks/stats/summary'),
      ]);
      allTasks = Array.isArray(tasks) ? tasks : [];
      renderStats(stats || {});
      renderBadges(stats || {});
      renderTasks();
      renderTags();
      renderUpcoming();
    } catch (error) {
      toast(error.message || 'Unable to load your tasks.', 'error');
    }
  }

  function renderStats(stats) {
    const total = Number(stats.total ?? allTasks.length);
    const completed = Number(stats.completed ?? allTasks.filter((task) => task.completed).length);
    const progress = Number(stats.in_progress ?? allTasks.filter((task) => task.status === 'in_progress').length);
    const overdue = Number(stats.overdue ?? allTasks.filter(isOverdue).length);
    const rate = total ? Math.round((completed / total) * 100) : 0;
    $('stat-total').textContent = total;
    $('stat-progress').textContent = progress;
    $('stat-completed').textContent = completed;
    $('stat-overdue').textContent = overdue;
    $('stat-rate').textContent = `${rate}% completion rate`;
    $('ring-rate').textContent = `${rate}%`;
    $('progress-ring').style.background = `conic-gradient(#5f86ef ${rate * 3.6}deg, #e9eef7 0deg)`;
    $('breakdown-todo').textContent = stats.todo ?? allTasks.filter((task) => task.status === 'todo' && !task.completed).length;
    $('breakdown-progress').textContent = progress;
    $('breakdown-completed').textContent = completed;
  }

  function renderBadges(stats) {
    const today = todayISO();
    $('badge-all').textContent = allTasks.length;
    $('badge-today').textContent = allTasks.filter((task) => task.due_date === today && !task.completed && task.status !== 'completed').length;
    $('badge-overdue').textContent = stats.overdue ?? allTasks.filter(isOverdue).length;
    $('badge-upcoming').textContent = allTasks.filter((task) => task.due_date && task.due_date >= today && !task.completed && task.status !== 'completed').length;
    $('badge-todo').textContent = allTasks.filter((task) => task.status === 'todo' && !task.completed).length;
    $('badge-progress').textContent = allTasks.filter((task) => task.status === 'in_progress' && !task.completed).length;
    $('badge-done').textContent = allTasks.filter((task) => task.completed || task.status === 'completed').length;
    $('badge-urgent').textContent = allTasks.filter((task) => task.priority === 'urgent' && !task.completed).length;
  }

  function filteredTasks() {
    let tasks = [...allTasks];
    const query = $('search-input').value.trim().toLowerCase();
    const priority = $('priority-filter').value;
    if (query) {
      tasks = tasks.filter((task) => [task.title, task.description, task.tag].some((value) => String(value || '').toLowerCase().includes(query)));
    }
    if (priority) tasks = tasks.filter((task) => task.priority === priority);
    if (currentFilter === 'todo') tasks = tasks.filter((task) => task.status === 'todo' && !task.completed);
    else if (currentFilter === 'in_progress') tasks = tasks.filter((task) => task.status === 'in_progress' && !task.completed);
    else if (currentFilter === 'completed') tasks = tasks.filter((task) => task.completed || task.status === 'completed');
    else if (currentFilter === 'urgent') tasks = tasks.filter((task) => task.priority === 'urgent' && !task.completed);
    else if (currentFilter === 'today') tasks = tasks.filter((task) => task.due_date === todayISO() && !task.completed && task.status !== 'completed');
    else if (currentFilter === 'overdue') tasks = tasks.filter(isOverdue);
    else if (currentFilter === 'upcoming') tasks = tasks.filter((task) => task.due_date && task.due_date >= todayISO() && !task.completed && task.status !== 'completed');
    else if (currentFilter.startsWith('tag:')) tasks = tasks.filter((task) => task.tag === currentFilter.slice(4));

    const sort = $('sort-filter').value;
    if (sort === 'due') tasks.sort((a, b) => (a.due_date || '9999-99-99').localeCompare(b.due_date || '9999-99-99'));
    else if (sort === 'priority') tasks.sort((a, b) => priorityRank[a.priority] - priorityRank[b.priority]);
    else if (sort === 'newest') tasks.sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''));
    else if (sort === 'oldest') tasks.sort((a, b) => (a.created_at || '').localeCompare(b.created_at || ''));
    else tasks.sort((a, b) => Number(a.position || 0) - Number(b.position || 0));
    return tasks;
  }

  function setFilter(filter, button) {
    currentFilter = filter;
    document.querySelectorAll('.nav-item').forEach((item) => item.classList.toggle('active', item === button));
    const titles = { all: 'All tasks', today: 'Due today', upcoming: 'Upcoming tasks', overdue: 'Overdue tasks', todo: 'To do', in_progress: 'In progress', completed: 'Completed', urgent: 'Urgent priority' };
    const title = filter.startsWith('tag:') ? `# ${filter.slice(4)}` : (titles[filter] || 'Your tasks');
    $('breadcrumb-title').textContent = title;
    $('tasks-heading').textContent = filter === 'all' ? 'Your tasks' : title;
    $('tasks-subtitle').textContent = filter === 'overdue' ? 'Bring late items back into focus.' : 'Move work forward, one clear step at a time.';
    renderTasks();
    renderTags();
    closeSidebar();
  }

  function renderTasks() {
    const tasks = filteredTasks();
    if (currentView === 'board') renderBoard(tasks);
    else renderList(tasks);
    $('board-view').classList.toggle('hidden', currentView !== 'board');
    $('list-view').classList.toggle('hidden', currentView !== 'list');
    $('kanban-button').classList.toggle('active', currentView === 'board');
    $('list-button').classList.toggle('active', currentView === 'list');
  }

  function emptyState(message) {
    return `<div class="empty-state"><span>✦</span>${escapeHTML(message)}</div>`;
  }

  function taskCard(task) {
    const completed = task.completed || task.status === 'completed';
    const overdue = isOverdue(task);
    const due = task.due_date ? `<span class="due-pill ${overdue ? 'overdue' : ''}">${overdue ? 'Overdue · ' : 'Due '}${escapeHTML(localDateLabel(task.due_date))}</span>` : '';
    return `<article class="task-card" draggable="true" data-task-id="${task.id}" id="task-card-${task.id}">
      <div class="task-card-top"><div class="task-title ${completed ? 'done' : ''}">${escapeHTML(task.title)}</div></div>
      ${task.description ? `<p class="task-description">${escapeHTML(task.description)}</p>` : ''}
      <div class="task-meta"><span class="priority-pill ${escapeHTML(task.priority)}">${escapeHTML(task.priority)}</span><span class="tag-pill">${escapeHTML(task.tag || 'General')}</span>${due}</div>
      <div class="task-card-actions"><button class="mini-action" data-action="edit" data-id="${task.id}" type="button">Edit</button><button class="mini-action" data-action="complete" data-id="${task.id}" type="button">${completed ? 'Reopen' : 'Complete'}</button><button class="mini-action delete" data-action="delete" data-id="${task.id}" type="button">Delete</button></div>
    </article>`;
  }

  function renderBoard(tasks) {
    const columns = { todo: [], in_progress: [], completed: [] };
    tasks.forEach((task) => {
      const status = task.completed ? 'completed' : task.status;
      if (columns[status]) columns[status].push(task);
    });
    const targets = [
      ['todo', 'col-todo', 'col-todo-count'],
      ['in_progress', 'col-in_progress', 'col-progress-count'],
      ['completed', 'col-completed', 'col-done-count'],
    ];
    targets.forEach(([status, elementId, countId]) => {
      $(elementId).innerHTML = columns[status].length ? columns[status].map(taskCard).join('') : emptyState('Nothing here yet.');
      $(countId).textContent = columns[status].length;
    });
  }

  function renderList(tasks) {
    const container = $('list-rows');
    if (!tasks.length) {
      container.innerHTML = emptyState('No tasks match these filters.');
      return;
    }
    container.innerHTML = tasks.map((task) => {
      const completed = task.completed || task.status === 'completed';
      return `<div class="list-row"><span class="list-task-name" title="${escapeHTML(task.title)}">${escapeHTML(task.title)}</span><span><i class="priority-pill ${escapeHTML(task.priority)}">${escapeHTML(task.priority)}</i></span><span>${escapeHTML(task.status.replace('_', ' '))}</span><span>${escapeHTML(task.tag || 'General')}</span><span>${escapeHTML(localDateLabel(task.due_date))}${isOverdue(task) ? ' · overdue' : ''}</span><span class="list-actions"><button class="list-action" data-action="edit" data-id="${task.id}" title="Edit">✎</button><button class="list-action" data-action="complete" data-id="${task.id}" title="${completed ? 'Reopen' : 'Complete'}">${completed ? '↶' : '✓'}</button><button class="list-action" data-action="delete" data-id="${task.id}" title="Delete">×</button></span></div>`;
    }).join('');
  }

  function renderTags() {
    const tags = [...new Set(allTasks.map((task) => task.tag).filter(Boolean))].sort((a, b) => a.localeCompare(b));
    $('tag-count').textContent = tags.length;
    $('tags-container').innerHTML = tags.length ? tags.map((tag, index) => {
      const color = tagPalette[index % tagPalette.length];
      return `<button type="button" class="tag-chip ${currentFilter === `tag:${tag}` ? 'active' : ''}" data-tag="${escapeHTML(tag)}" style="--tag-color:${color}">${escapeHTML(tag)}</button>`;
    }).join('') : '<span class="tag-empty">Tags appear as you create tasks.</span>';
  }

  function renderUpcoming() {
    const upcoming = allTasks
      .filter((task) => task.due_date && !task.completed && task.status !== 'completed')
      .sort((a, b) => a.due_date.localeCompare(b.due_date))
      .slice(0, 3);
    $('upcoming-list').innerHTML = upcoming.length ? upcoming.map((task) => `<div class="upcoming-item"><strong title="${escapeHTML(task.title)}">${escapeHTML(task.title)}</strong><small class="upcoming-date">${isOverdue(task) ? 'Overdue · ' : ''}${escapeHTML(localDateLabel(task.due_date))}</small></div>`).join('') : '<div class="upcoming-empty">No upcoming deadlines. Add a due date to a task to see it here.</div>';
  }

  function openModal(task = null) {
    editingTaskId = task ? task.id : null;
    $('modal-title').textContent = task ? 'Edit task' : 'Create a task';
    $('save-task').textContent = task ? 'Save changes' : 'Create task';
    $('task-title').value = task?.title || '';
    $('task-description').value = task?.description || '';
    $('task-priority').value = task?.priority || 'medium';
    $('task-status').value = task?.status || 'todo';
    $('task-tag').value = task?.tag || 'General';
    $('task-due').value = task?.due_date || '';
    $('task-modal').classList.add('open');
    $('task-modal').setAttribute('aria-hidden', 'false');
    window.setTimeout(() => $('task-title').focus(), 50);
  }

  function closeModal() {
    $('task-modal').classList.remove('open');
    $('task-modal').setAttribute('aria-hidden', 'true');
    editingTaskId = null;
    $('task-form').reset();
  }

  async function saveTask(event) {
    event.preventDefault();
    const title = $('task-title').value.trim();
    if (!title) return toast('A task title is required.', 'error');
    const body = {
      title,
      description: $('task-description').value.trim(),
      priority: $('task-priority').value,
      status: $('task-status').value,
      tag: $('task-tag').value.trim() || 'General',
      due_date: $('task-due').value || null,
    };
    const button = $('save-task');
    button.disabled = true;
    button.textContent = 'Saving…';
    try {
      if (editingTaskId) {
        await api('PUT', `/tasks/${editingTaskId}`, body);
        toast('Task updated.', 'success');
      } else {
        await api('POST', '/tasks/', body);
        toast('Task created.', 'success');
      }
      closeModal();
      await loadTasks();
    } catch (error) {
      toast(error.message || 'Could not save this task.', 'error');
    } finally {
      button.disabled = false;
      button.textContent = editingTaskId ? 'Save changes' : 'Create task';
    }
  }

  async function completeTask(id) {
    const task = allTasks.find((item) => item.id === id);
    if (!task) return;
    const completed = !(task.completed || task.status === 'completed');
    try {
      await api('PUT', `/tasks/${id}`, { completed });
      toast(completed ? 'Task completed. Nice work!' : 'Task moved back to To do.', 'success');
      await loadTasks();
    } catch (error) { toast(error.message, 'error'); }
  }

  async function deleteTask(id) {
    if (!window.confirm('Delete this task? This action cannot be undone.')) return;
    try {
      await api('DELETE', `/tasks/${id}`);
      toast('Task deleted.', 'success');
      await loadTasks();
    } catch (error) { toast(error.message, 'error'); }
  }

  async function moveTask(id, status) {
    const task = allTasks.find((item) => item.id === id);
    if (!task || task.status === status) return;
    try {
      await api('PUT', `/tasks/${id}`, { status });
      toast(`Moved to ${status.replace('_', ' ')}.`, 'success');
      await loadTasks();
    } catch (error) { toast(error.message, 'error'); }
  }

  async function exportTasks() {
    try {
      const response = await fetch('/api/tasks/export.csv', { headers: { Authorization: `Bearer ${token}` } });
      if (response.status === 401) { logout(false); return; }
      if (!response.ok) throw new Error('Could not export tasks.');
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'taskflow-tasks.csv';
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      toast('CSV export downloaded.', 'success');
    } catch (error) { toast(error.message, 'error'); }
  }

  function setView(view) {
    currentView = view;
    renderTasks();
  }

  function closeSidebar() {
    $('sidebar').classList.remove('open');
    $('mobile-scrim').classList.remove('show');
  }

  // Sidebar filters and tag chips use delegated events; tag text is never interpolated into code.
  document.querySelector('.sidebar-nav').addEventListener('click', (event) => {
    const button = event.target.closest('[data-filter]');
    if (button) setFilter(button.dataset.filter, button);
  });
  $('tags-container').addEventListener('click', (event) => {
    const button = event.target.closest('[data-tag]');
    if (button) setFilter(`tag:${button.dataset.tag}`);
  });

  // Task actions are delegated so every fresh render retains working controls.
  document.addEventListener('click', (event) => {
    const action = event.target.closest('[data-action]');
    if (!action) return;
    const id = Number(action.dataset.id);
    if (!Number.isInteger(id)) return;
    if (action.dataset.action === 'edit') openModal(allTasks.find((task) => task.id === id));
    else if (action.dataset.action === 'complete') completeTask(id);
    else if (action.dataset.action === 'delete') deleteTask(id);
  });

  document.querySelectorAll('.task-stack').forEach((stack) => {
    stack.addEventListener('dragover', (event) => {
      event.preventDefault();
      stack.closest('.board-column').classList.add('drag-over');
    });
    stack.addEventListener('dragleave', (event) => {
      if (!stack.contains(event.relatedTarget)) stack.closest('.board-column').classList.remove('drag-over');
    });
    stack.addEventListener('drop', (event) => {
      event.preventDefault();
      stack.closest('.board-column').classList.remove('drag-over');
      if (draggedTaskId !== null) moveTask(draggedTaskId, stack.dataset.status);
      draggedTaskId = null;
    });
  });
  document.addEventListener('dragstart', (event) => {
    const card = event.target.closest('.task-card');
    if (!card) return;
    draggedTaskId = Number(card.dataset.taskId);
    card.classList.add('dragging');
    if (event.dataTransfer) {
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', String(draggedTaskId));
    }
  });
  document.addEventListener('dragend', (event) => {
    const card = event.target.closest('.task-card');
    if (card) card.classList.remove('dragging');
    document.querySelectorAll('.board-column').forEach((column) => column.classList.remove('drag-over'));
    draggedTaskId = null;
  });

  $('task-form').addEventListener('submit', saveTask);
  $('new-task-button').addEventListener('click', () => openModal());
  $('modal-close').addEventListener('click', closeModal);
  $('cancel-task').addEventListener('click', closeModal);
  $('task-modal').addEventListener('click', (event) => { if (event.target === $('task-modal')) closeModal(); });
  $('priority-filter').addEventListener('change', renderTasks);
  $('sort-filter').addEventListener('change', renderTasks);
  $('search-input').addEventListener('input', renderTasks);
  $('kanban-button').addEventListener('click', () => setView('board'));
  $('list-button').addEventListener('click', () => setView('list'));
  $('export-button').addEventListener('click', exportTasks);
  $('logout-button').addEventListener('click', () => logout());
  $('mobile-menu').addEventListener('click', () => {
    $('sidebar').classList.add('open');
    $('mobile-scrim').classList.add('show');
  });
  $('mobile-scrim').addEventListener('click', closeSidebar);
  $('view-upcoming').addEventListener('click', () => {
    $('search-input').value = '';
    $('priority-filter').value = '';
    $('sort-filter').value = 'due';
    setFilter('upcoming', document.querySelector('.nav-item[data-filter="upcoming"]'));
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeModal();
      closeSidebar();
    }
    if (event.key.toLowerCase() === 'n' && !event.ctrlKey && !event.metaKey && !['INPUT', 'TEXTAREA', 'SELECT'].includes(event.target.tagName)) {
      event.preventDefault();
      openModal();
    }
    if (event.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(event.target.tagName)) {
      event.preventDefault();
      $('search-input').focus();
    }
  });

  init();
})();
