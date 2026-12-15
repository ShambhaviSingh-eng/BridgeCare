const form = document.getElementById('inspection-form');
const recordList = document.getElementById('record-list');
const message = document.getElementById('form-message');
const submitButton = document.getElementById('submit-button');
const cancelButton = document.getElementById('cancel-button');
const searchInput = document.getElementById('search-input');
const statusFilter = document.getElementById('status-filter');
let editingId = null;
let allRecords = [];

const fields = {
  bridge_name: document.getElementById('bridge-name'),
  inspection_date: document.getElementById('inspection-date'),
  priority: document.getElementById('record-priority'),
  status: document.getElementById('record-status'),
  observations: document.getElementById('observations')
};

async function api(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { ...(options.body ? { 'Content-Type': 'application/json' } : {}), ...(options.headers || {}) }
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || 'Something went wrong. Please try again.');
  return data;
}

function setMessage(text, type = '') {
  message.textContent = text;
  message.className = `form-message ${type}`;
}

function formatDate(value) {
  if (!value) return '—';
  const [year, month, day] = value.split('-').map(Number);
  return new Date(year, month - 1, day).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function statusClass(status) {
  return status === 'Reviewed' ? 'reviewed' : (status === 'Follow-up Pending' || status === 'Pending') ? 'pending' : 'progress';
}

function renderRecords() {
  const term = searchInput.value.trim().toLowerCase();
  const filter = statusFilter.value;
  const records = allRecords.filter(record => {
    const searchable = `${record.bridge_name} ${record.observations} ${record.priority}`.toLowerCase();
    return searchable.includes(term) && (filter === 'All' || record.status === filter);
  });
  recordList.replaceChildren();
  if (!records.length) {
    recordList.append(makeElement('div', 'empty-state', allRecords.length ? 'No records match your search.' : 'No inspection records yet. Add your first record using the form above.'));
    return;
  }

  records.forEach(record => {
    const card = makeElement('article', 'record-card');
    const main = makeElement('div', 'record-main');
    const titleLine = makeElement('div', 'record-title-line');
    titleLine.append(makeElement('h3', '', record.bridge_name));
    const status = makeElement('span', `status-badge ${statusClass(record.status)}`, record.status);
    titleLine.append(status);
    main.append(titleLine);
    main.append(makeElement('p', 'record-observation', record.observations));
    const meta = makeElement('div', 'record-meta');
    meta.append(makeElement('span', '', `▦ ${formatDate(record.inspection_date)}`));
    meta.append(makeElement('span', `priority-${record.priority.toLowerCase()}`, `● ${record.priority} priority`));
    main.append(meta);
    const actions = makeElement('div', 'record-actions');
    const edit = makeElement('button', 'action-button edit-button', '✎ Edit');
    edit.type = 'button';
    edit.addEventListener('click', () => startEditing(record));
    const del = makeElement('button', 'action-button delete-button', '⌫ Delete');
    del.type = 'button';
    del.addEventListener('click', () => deleteRecord(record));
    actions.append(edit, del);
    card.append(main, actions);
    recordList.append(card);
  });
}

function updateDashboard(data) {
  document.getElementById('bridges').textContent = data.total_bridges ?? 0;
  document.getElementById('inspections').textContent = data.inspections_recorded ?? 0;
  document.getElementById('defects').textContent = data.reported_defects ?? 0;
  document.getElementById('repairs').textContent = data.repairs_pending ?? 0;
  document.getElementById('reviewed-count').textContent = data.reviewed ?? 0;
  document.getElementById('pending-count').textContent = data.repairs_pending ?? 0;
  document.getElementById('progress-count').textContent = Math.max(0, (data.inspections_recorded ?? 0) - (data.reviewed ?? 0) - (data.repairs_pending ?? 0));
}

async function refreshApp() {
  try {
    const [records, dashboard] = await Promise.all([api('/api/inspections'), api('/api/dashboard')]);
    allRecords = records;
    renderRecords();
    updateDashboard(dashboard);
  } catch (error) {
    recordList.replaceChildren(makeElement('div', 'error-state', `${error.message} Refresh the page or check the server.`));
    setMessage(error.message, 'error');
  }
}

function startEditing(record) {
  editingId = record.id;
  Object.keys(fields).forEach(key => { fields[key].value = record[key] ?? (key === 'priority' ? 'Medium' : ''); });
  document.getElementById('form-heading').textContent = 'Edit Inspection';
  submitButton.textContent = 'Update inspection';
  cancelButton.hidden = false;
  setMessage(`Editing ${record.bridge_name}. Save your changes when ready.`);
  document.getElementById('add-record').scrollIntoView({ behavior: 'smooth', block: 'start' });
  fields.bridge_name.focus({ preventScroll: true });
}

function cancelEditing() {
  editingId = null;
  form.reset();
  fields.priority.value = 'Medium';
  document.getElementById('form-heading').textContent = 'Add New Inspection';
  submitButton.textContent = 'Save inspection';
  cancelButton.hidden = true;
  setMessage('Edit cancelled.');
}

async function deleteRecord(record) {
  if (!window.confirm(`Delete the inspection record for “${record.bridge_name}”? This cannot be undone.`)) return;
  try {
    await api(`/api/inspections/${record.id}`, { method: 'DELETE' });
    if (editingId === record.id) cancelEditing();
    setMessage('Inspection deleted successfully.', 'success');
    await refreshApp();
  } catch (error) {
    setMessage(error.message, 'error');
  }
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  const payload = Object.fromEntries(Object.entries(fields).map(([key, input]) => [key, input.value.trim()]));
  if (Object.values(payload).some(value => !value)) {
    setMessage('Please complete all required fields.', 'error');
    return;
  }
  submitButton.disabled = true;
  cancelButton.disabled = true;
  setMessage(editingId === null ? 'Saving inspection…' : 'Updating inspection…');
  try {
    const isEditing = editingId !== null;
    const result = await api(isEditing ? `/api/inspections/${editingId}` : '/api/inspections', {
      method: isEditing ? 'PUT' : 'POST', body: JSON.stringify(payload)
    });
    editingId = null;
    form.reset();
    fields.priority.value = 'Medium';
    document.getElementById('form-heading').textContent = 'Add New Inspection';
    submitButton.textContent = 'Save inspection';
    cancelButton.hidden = true;
    setMessage(result.message || 'Saved successfully.', 'success');
    await refreshApp();
  } catch (error) {
    setMessage(error.message, 'error');
  } finally {
    submitButton.disabled = false;
    cancelButton.disabled = false;
  }
});

cancelButton.addEventListener('click', cancelEditing);
searchInput.addEventListener('input', renderRecords);
statusFilter.addEventListener('change', renderRecords);
document.getElementById('today-date').textContent = new Date().toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
document.getElementById('year').textContent = new Date().getFullYear();
document.getElementById('menu-toggle').addEventListener('click', () => document.getElementById('sidebar').classList.toggle('sidebar-open'));
document.querySelectorAll('.nav-link').forEach(link => link.addEventListener('click', () => document.getElementById('sidebar').classList.remove('sidebar-open')));
refreshApp();
