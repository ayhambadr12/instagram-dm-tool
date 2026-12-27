/* ============================================================
   app.js — Instagram DM Automation Tool
   Vanilla JS SPA: tab navigation, CRUD campaigns, settings,
   post preview fetching, toast notifications.
   ============================================================ */

'use strict';

// ── State ───────────────────────────────────────────────────
const state = {
  campaigns: [],
  editingId: null,
};

// ── DOM refs ────────────────────────────────────────────────
const $ = (sel, ctx = document) => ctx.querySelector(sel);
const $$ = (sel, ctx = document) => [...ctx.querySelectorAll(sel)];

// ── Toast ────────────────────────────────────────────────────
function showToast(message, type = 'info') {
  const container = $('#toast-container');
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `<span class="toast-icon"></span><span>${message}</span>`;
  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add('fade-out');
    toast.addEventListener('animationend', () => toast.remove());
  }, 3500);
}

// ── Navigation ───────────────────────────────────────────────
function initNav() {
  $$('.nav-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const target = btn.dataset.tab;
      $$('.nav-btn').forEach(b => b.classList.remove('active'));
      $$('.tab-panel').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      $(`#tab-${target}`).classList.add('active');

      if (target === 'campaigns') loadCampaigns();
      if (target === 'settings') loadSettings();
    });
  });
}

// ── API helpers ──────────────────────────────────────────────
async function apiFetch(path, options = {}) {
  try {
    const res = await fetch(path, {
      headers: { 'Content-Type': 'application/json', ...options.headers },
      ...options,
    });
    const data = await res.json().catch(() => null);
    if (!res.ok) {
      const detail = data?.detail || `HTTP ${res.status}`;
      throw new Error(detail);
    }
    return data;
  } catch (err) {
    throw err;
  }
}

// ── Stats ────────────────────────────────────────────────────
async function refreshStats() {
  try {
    const stats = await apiFetch('/api/stats');
    $('#stat-active').textContent = stats.active_campaigns;
    $('#stat-total').textContent = stats.total_campaigns;
    $('#stat-processed').textContent = stats.total_processed;
  } catch (_) {}
}

// ── Settings ─────────────────────────────────────────────────
async function loadSettings() {
  try {
    const cfg = await apiFetch('/api/config');
    $('#cfg-token').value = cfg.access_token || '';
    $('#cfg-page-id').value = cfg.page_id || '';
    $('#cfg-ig-account').value = cfg.instagram_account_id || '';
  } catch (err) {
    showToast('Failed to load settings: ' + err.message, 'error');
  }
}

async function saveSettings(e) {
  e.preventDefault();
  const btn = $('#save-settings-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Saving…';

  try {
    await apiFetch('/api/config', {
      method: 'POST',
      body: JSON.stringify({
        access_token: $('#cfg-token').value.trim(),
        page_id: $('#cfg-page-id').value.trim(),
        instagram_account_id: $('#cfg-ig-account').value.trim(),
      }),
    });
    showToast('Settings saved successfully!', 'success');
    refreshStats();
  } catch (err) {
    showToast('Error: ' + err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = '💾 Save Settings';
  }
}

// ── Campaigns ────────────────────────────────────────────────
async function loadCampaigns() {
  const grid = $('#campaign-grid');
  grid.innerHTML = `
    <div style="grid-column:1/-1;text-align:center;padding:40px;color:var(--text-muted);">
      <div class="spinner" style="width:28px;height:28px;border-width:3px;"></div>
      <p style="margin-top:12px;">Loading campaigns…</p>
    </div>`;

  try {
    const campaigns = await apiFetch('/api/campaigns');
    state.campaigns = campaigns;
    renderCampaigns(campaigns);
    refreshStats();
  } catch (err) {
    grid.innerHTML = `<div style="grid-column:1/-1"><div class="empty-state">
      <div class="empty-state-icon">⚠️</div>
      <div class="empty-state-title">Failed to load</div>
      <div class="empty-state-desc">${err.message}</div>
    </div></div>`;
  }
}

function renderCampaigns(campaigns) {
  const grid = $('#campaign-grid');
  if (!campaigns.length) {
    grid.innerHTML = `
      <div style="grid-column:1/-1">
        <div class="empty-state">
          <div class="empty-state-icon">📭</div>
          <div class="empty-state-title">No campaigns yet</div>
          <div class="empty-state-desc">Create your first automation to start replying to comments and sending DMs automatically.</div>
          <button class="btn btn-primary" onclick="openAddModal()">✨ Create Campaign</button>
        </div>
      </div>`;
    return;
  }

  grid.innerHTML = campaigns.map(c => campaignCardHTML(c)).join('');
}

function campaignCardHTML(c) {
  const keywords = c.keywords.split(',').map(k => k.trim()).filter(Boolean);
  const keywordChips = keywords.map(k => `<span class="keyword-chip">${escapeHtml(k)}</span>`).join('');
  const thumb = c.post_thumbnail_url
    ? `<img class="cc-thumb" src="${escapeHtml(c.post_thumbnail_url)}" alt="Post thumbnail" onerror="this.style.display='none';this.nextElementSibling.style.display='flex'">`
    : '';
  const placeholder = `<div class="cc-thumb-placeholder" ${c.post_thumbnail_url ? 'style="display:none"' : ''}>📷</div>`;
  const badge = c.is_active
    ? `<span class="badge badge-active"><span class="stat-dot" style="width:6px;height:6px;"></span>Active</span>`
    : `<span class="badge badge-inactive">Paused</span>`;

  return `
  <div class="campaign-card ${c.is_active ? '' : 'inactive'}" id="campaign-${c.id}">
    <div class="cc-header">
      ${thumb}${placeholder}
      <div class="cc-meta">
        <div class="cc-name">${escapeHtml(c.name || 'Untitled Campaign')}</div>
        <div class="cc-post-id">Post: ${escapeHtml(c.post_id)}</div>
      </div>
      ${badge}
    </div>

    <div class="keyword-chips">${keywordChips || '<span style="color:var(--text-muted);font-size:12px">No keywords</span>'}</div>

    <div class="cc-messages">
      <div class="cc-msg-row">
        <span class="cc-msg-label">💬 Reply:</span>
        <span class="cc-msg-text">${escapeHtml(c.comment_reply)}</span>
      </div>
      <div class="cc-msg-row">
        <span class="cc-msg-label">✉️ DM:</span>
        <span class="cc-msg-text">${escapeHtml(c.dm_message)}</span>
      </div>
    </div>

    <div class="cc-stats">
      <strong>${c.processed_count}</strong> comment${c.processed_count !== 1 ? 's' : ''} processed
      · Created ${formatDate(c.created_at)}
    </div>

    <div class="cc-actions">
      <button class="btn btn-secondary btn-sm" onclick="editCampaign(${c.id})">✏️ Edit</button>
      <button class="btn btn-sm ${c.is_active ? 'btn-secondary' : 'btn-success'}" onclick="toggleCampaign(${c.id})">
        ${c.is_active ? '⏸ Pause' : '▶️ Activate'}
      </button>
      <button class="btn btn-danger btn-sm btn-icon" title="Delete" onclick="deleteCampaign(${c.id})" style="margin-left:auto">🗑️</button>
    </div>
  </div>`;
}

// ── Add / Edit Modal ─────────────────────────────────────────
function openAddModal() {
  state.editingId = null;
  resetCampaignForm();
  $('#modal-title').textContent = '✨ New Campaign';
  $('#modal-delete-btn').style.display = 'none';
  $('#campaign-modal').classList.remove('hidden');
}

function editCampaign(id) {
  const campaign = state.campaigns.find(c => c.id === id);
  if (!campaign) return;
  state.editingId = id;

  $('#modal-title').textContent = '✏️ Edit Campaign';
  $('#modal-delete-btn').style.display = 'inline-flex';

  $('#campaign-name').value = campaign.name || '';
  $('#campaign-post-id').value = campaign.post_id || '';
  $('#campaign-keywords').value = campaign.keywords || '';
  $('#campaign-comment-reply').value = campaign.comment_reply || '';
  $('#campaign-dm-message').value = campaign.dm_message || '';
  $('#campaign-active').checked = campaign.is_active;

  // Show cached thumbnail if available
  if (campaign.post_thumbnail_url) {
    showPostPreview({
      thumbnail_url: campaign.post_thumbnail_url,
      caption: campaign.post_caption,
      media_type: '',
    });
  } else {
    $('#post-preview-box').classList.add('hidden');
  }

  $('#campaign-modal').classList.remove('hidden');
}

function closeModal() {
  $('#campaign-modal').classList.add('hidden');
  state.editingId = null;
}

function resetCampaignForm() {
  $('#campaign-form').reset();
  $('#post-preview-box').classList.add('hidden');
}

async function saveCampaign(e) {
  e.preventDefault();
  const btn = $('#modal-save-btn');
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span> Saving…';

  const payload = {
    name: $('#campaign-name').value.trim(),
    post_id: $('#campaign-post-id').value.trim(),
    keywords: $('#campaign-keywords').value.trim(),
    comment_reply: $('#campaign-comment-reply').value.trim(),
    dm_message: $('#campaign-dm-message').value.trim(),
    is_active: $('#campaign-active').checked,
  };

  try {
    if (state.editingId) {
      await apiFetch(`/api/campaigns/${state.editingId}`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      showToast('Campaign updated!', 'success');
    } else {
      await apiFetch('/api/campaigns', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      showToast('Campaign created!', 'success');
    }
    closeModal();
    loadCampaigns();
  } catch (err) {
    showToast('Error: ' + err.message, 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = '💾 Save Campaign';
  }
}

async function toggleCampaign(id) {
  try {
    const result = await apiFetch(`/api/campaigns/${id}/toggle`, { method: 'PATCH' });
    const msg = result.is_active ? 'Campaign activated!' : 'Campaign paused.';
    showToast(msg, 'info');
    loadCampaigns();
  } catch (err) {
    showToast('Error: ' + err.message, 'error');
  }
}

async function deleteCampaign(id) {
  if (!confirm('Delete this campaign? This cannot be undone.')) return;
  try {
    await apiFetch(`/api/campaigns/${id}`, { method: 'DELETE' });
    showToast('Campaign deleted.', 'info');
    if (state.editingId === id) closeModal();
    loadCampaigns();
  } catch (err) {
    showToast('Error: ' + err.message, 'error');
  }
}

// ── Post Preview ─────────────────────────────────────────────
let previewTimeout;

function onPostIdBlur() {
  clearTimeout(previewTimeout);
  const postId = $('#campaign-post-id').value.trim();
  if (!postId) {
    $('#post-preview-box').classList.add('hidden');
    return;
  }
  previewTimeout = setTimeout(() => fetchPostPreview(postId), 400);
}

async function fetchPostPreview(postId) {
  const box = $('#post-preview-box');
  box.classList.remove('hidden');
  box.innerHTML = `
    <div style="display:flex;align-items:center;gap:10px;color:var(--text-muted);font-size:13px">
      <span class="spinner"></span> Fetching post details…
    </div>`;

  try {
    const details = await apiFetch(`/api/post-preview?post_id=${encodeURIComponent(postId)}`);
    showPostPreview(details);
  } catch (err) {
    box.innerHTML = `<div style="color:var(--color-danger);font-size:13px">⚠️ ${escapeHtml(err.message)}</div>`;
  }
}

function showPostPreview(details) {
  const box = $('#post-preview-box');
  box.classList.remove('hidden');
  const thumbSrc = details.thumbnail_url || '';
  const caption = details.caption || '(No caption)';
  const type = details.media_type || 'POST';

  box.innerHTML = `
    ${thumbSrc ? `<img class="post-preview-thumb" src="${escapeHtml(thumbSrc)}" alt="Post thumbnail">` : '<div class="cc-thumb-placeholder">📷</div>'}
    <div class="post-preview-info">
      <div class="post-preview-type">${escapeHtml(type)}</div>
      <div class="post-preview-caption">${escapeHtml(caption)}</div>
    </div>`;
}

// ── Utilities ────────────────────────────────────────────────
function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatDate(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

// ── Init ─────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initNav();

  // Settings form
  $('#settings-form')?.addEventListener('submit', saveSettings);

  // Campaign form
  $('#campaign-form')?.addEventListener('submit', saveCampaign);

  // Post ID blur → preview
  $('#campaign-post-id')?.addEventListener('blur', onPostIdBlur);

  // Modal close
  $('#modal-close-btn')?.addEventListener('click', closeModal);
  $('#modal-cancel-btn')?.addEventListener('click', closeModal);
  $('#modal-delete-btn')?.addEventListener('click', () => {
    if (state.editingId) deleteCampaign(state.editingId);
  });

  // Click overlay to close modal
  $('#campaign-modal')?.addEventListener('click', (e) => {
    if (e.target === $('#campaign-modal')) closeModal();
  });

  // Load initial tab
  loadSettings();
  refreshStats();

  // Keyboard: Escape closes modal
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
  });
});
