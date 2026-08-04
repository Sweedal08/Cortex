/* Cortex frontend — vanilla JS port of the old React components. */
(function () {
  'use strict';

  var DATA = null;
  var dataEl = document.getElementById('cortex-data');
  if (dataEl) {
    try { DATA = JSON.parse(dataEl.textContent); } catch (e) { DATA = null; }
  }

  var $ = function (sel) { return document.querySelector(sel); };
  var $$ = function (sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); };
  var isProjectsPage = Array.isArray(DATA);

  var ACCEPTED = ['pdf', 'docx', 'txt', 'md', 'csv', 'html', 'htm', 'json', 'xml', 'log', 'py', 'js', 'ts'];
  var ACCEPTED_LABEL = 'PDF, DOCX, TXT, MD, CSV, HTML, and other text files';
  var SUGGESTIONS_WITH_SOURCES = [
    'Summarize the key ideas',
    'Compare the main arguments',
    'What are the important numbers or data points?',
    'What are the biggest open questions?',
  ];

  function refreshIcons() {
    if (window.lucide && typeof window.lucide.createIcons === 'function') {
      window.lucide.createIcons();
    }
  }

  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function timeAgo(ts) {
    var s = Math.floor((Date.now() - ts) / 1000);
    if (s < 60) return 'just now';
    var m = Math.floor(s / 60);
    if (m < 60) return m + 'm ago';
    var h = Math.floor(m / 60);
    if (h < 24) return h + 'h ago';
    var d = Math.floor(h / 24);
    if (d < 7) return d + 'd ago';
    return new Date(ts).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  }

  /* ------------------------------ modals ------------------------------ */
  function openModal(el) {
    el.classList.remove('hidden');
    el.classList.add('flex');
    document.body.style.overflow = 'hidden';
  }
  function closeModal(el) {
    el.classList.add('hidden');
    el.classList.remove('flex');
    document.body.style.overflow = '';
  }

  var confirmCb = null;
  var confirmOpts = null;
  function confirmDialog(opts) {
    confirmOpts = opts || {};
    $('#confirm-title').textContent = opts.title || '';
    $('#confirm-description').textContent = opts.description || '';
    $('#confirm-ok-label').textContent = opts.confirmLabel || 'Delete';
    confirmCb = opts.onConfirm || null;
    openModal($('#confirm-modal'));
  }

  function bindConfirm() {
    $('#confirm-cancel').addEventListener('click', function () {
      closeModal($('#confirm-modal'));
    });
    $('#confirm-ok').addEventListener('click', async function () {
      var btn = $('#confirm-ok');
      var label = $('#confirm-ok-label');
      btn.disabled = true;
      label.textContent = 'Working…';
      try {
        if (confirmCb) await confirmCb();
      } finally {
        btn.disabled = false;
        label.textContent = (confirmOpts && confirmOpts.confirmLabel) || 'Delete';
        closeModal($('#confirm-modal'));
      }
    });
  }

  function bindModalBasics() {
    $$('.modal-overlay').forEach(function (overlay) {
      var backdrop = overlay.querySelector('.modal-backdrop');
      if (backdrop && !backdrop.dataset.bound) {
        backdrop.dataset.bound = '1';
        backdrop.addEventListener('click', function () {
          if (overlay.id === 'upload-modal' && uploadState.busy) return;
          closeModal(overlay);
        });
      }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        $$('.modal-overlay:not(.hidden)').forEach(function (ov) {
          if (ov.id === 'upload-modal' && uploadState.busy) return;
          closeModal(ov);
        });
      }
    });
  }

  var uploadState = { busy: false };

  /* ------------------------------ projects page ------------------------------ */
  function initProjectsPage() {
    var projects = DATA || [];
    $$('#new-project-btn, #new-project-btn2, #new-project-btn3').forEach(function (b) {
      b.addEventListener('click', openNewProject);
    });
    $('#new-project-close').addEventListener('click', closeNewProject);
    $('#new-project-cancel').addEventListener('click', closeNewProject);
    $('#new-project-form').addEventListener('submit', submitNewProject);

    $$('[data-time-ago]').forEach(function (el) {
      el.textContent = timeAgo(Number(el.dataset.timeAgo) || 0);
    });

    $$('[data-project-card]').forEach(function (card) {
      var id = card.dataset.id;
      card.addEventListener('click', function (e) {
        if (e.target.closest('input, textarea, button')) return;
        window.location.href = '/project/' + encodeURIComponent(id);
      });
      card.addEventListener('keydown', function (e) {
        if (e.target.closest('input, textarea, button')) return;
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          window.location.href = '/project/' + encodeURIComponent(id);
        }
      });
      var renameBtn = card.querySelector('[data-rename]');
      if (renameBtn) renameBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        startCardRename(card, id);
      });
      var delBtn = card.parentElement ? card.parentElement.querySelector('[data-delete]') : null;
      if (delBtn) delBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        var p = projects.find(function (x) { return x.id === id; });
        confirmDialog({
          title: 'Delete "' + (p ? p.name : '') + '"?',
          description: 'All sources and chat history will be permanently removed.',
          confirmLabel: 'Delete project',
          onConfirm: async function () {
            await fetch('/api/projects/' + encodeURIComponent(id), { method: 'DELETE' });
            window.location.reload();
          },
        });
      });
    });
  }

  function openNewProject() {
    $('#new-project-name').value = '';
    $('#new-project-error').classList.add('hidden');
    openModal($('#new-project-modal'));
    setTimeout(function () { $('#new-project-name').focus(); }, 30);
  }
  function closeNewProject() {
    closeModal($('#new-project-modal'));
  }
  async function submitNewProject(e) {
    e.preventDefault();
    var name = $('#new-project-name').value.trim();
    if (!name) return;
    var btn = $('#new-project-submit');
    btn.disabled = true;
    $('#new-project-submit-label').textContent = 'Creating…';
    $('#new-project-error').classList.add('hidden');
    try {
      var res = await fetch('/api/projects', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name }),
      });
      var data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Could not create project.');
      window.location.href = '/project/' + encodeURIComponent(data.project.id);
    } catch (err) {
      $('#new-project-error').textContent = err.message || 'Could not create project.';
      $('#new-project-error').classList.remove('hidden');
      btn.disabled = false;
      $('#new-project-submit-label').textContent = 'Create project';
    }
  }

  function startCardRename(card, id) {
    var nameEl = card.querySelector('h3');
    var name = nameEl.textContent;
    var form = document.createElement('form');
    form.className = 'flex items-center gap-1.5';
    form.innerHTML =
      '<input maxlength="80" class="w-full rounded-lg border border-brand bg-white px-2.5 py-1 text-lg font-semibold text-ink outline-none ring-4 ring-brand/10" />' +
      '<button type="submit" title="Save" class="shrink-0 rounded-lg p-1.5 text-green-600 transition hover:bg-green-50"><i data-lucide="check" class="h-[18px] w-[18px]"></i></button>' +
      '<button type="button" title="Cancel" class="shrink-0 rounded-lg p-1.5 text-muted transition hover:bg-stone-100"><i data-lucide="x" class="h-[18px] w-[18px]"></i></button>';
    var input = form.querySelector('input');
    input.value = name;
    nameEl.parentNode.replaceChild(form, nameEl);
    refreshIcons();
    input.focus();
    input.select();
    form.addEventListener('click', function (e) { e.stopPropagation(); });
    form.querySelector('button[type=button]').addEventListener('click', function () {
      form.parentNode.replaceChild(nameEl, form);
      refreshIcons();
    });
    form.addEventListener('submit', async function (ev) {
      ev.preventDefault();
      var v = input.value.trim();
      if (!v || v === name) {
        form.parentNode.replaceChild(nameEl, form);
        refreshIcons();
        return;
      }
      try {
        var res = await fetch('/api/projects/' + encodeURIComponent(id), {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: v }),
        });
        var data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Rename failed.');
        nameEl.textContent = data.project.name;
      } catch (err) {
        /* keep old name */
      }
      form.parentNode.replaceChild(nameEl, form);
      refreshIcons();
    });
  }

  /* ------------------------------ workspace ------------------------------ */
  var state = null;
  var sources = [];
  var selected = new Set();
  var hasSources = false;
  var projectId = '';
  var chatHistory = [];
  var streaming = false;
  var abortController = null;
  var searchTimer = null;
  var searchResults = [];
  var searchResultsShown = false;

  function initWorkspace() {
    state = DATA || { project: {}, sources: [], messages: [] };
    projectId = state.project.id || '';
    sources = state.sources || [];
    hasSources = sources.length > 0;
    selected = new Set();
    sources.forEach(function (s) {
      if (s.status === 'ready') selected.add(s.id);
    });
    chatHistory = (state.messages || []).map(function (m) { return { role: m.role, content: m.content }; });

    bindHeader();
    bindRail();
    bindChat();
    bindUpload();
    bindModalBasics();

    renderRail();
    renderEmptyState();
    updateComposer();
    updateHeaderCount();

    var mdEls = $$('#messages .js-md');
    var assistantMsgs = (state.messages || []).filter(function (m) { return m.role === 'assistant'; });
    mdEls.forEach(function (el, i) {
      var msg = assistantMsgs[i];
      if (msg) fillMessage(el, msg);
    });
    refreshIcons();
  }

  /* --- header --- */
  function bindHeader() {
    $('#project-name-btn').addEventListener('click', startRename);
    $('#rename-save').addEventListener('click', saveRename);
    $('#rename-cancel').addEventListener('click', cancelRename);
    $('#project-name-input').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); saveRename(); }
      if (e.key === 'Escape') cancelRename();
    });
    $('#add-source-btn').addEventListener('click', function () { uploadOpen(); });
    $('#delete-project-btn').addEventListener('click', function () {
      confirmDialog({
        title: 'Delete "' + (state.project.name || '') + '"?',
        description: 'All sources and chat history will be permanently removed.',
        confirmLabel: 'Delete project',
        onConfirm: async function () {
          await fetch('/api/projects/' + encodeURIComponent(projectId), { method: 'DELETE' });
          window.location.href = '/';
        },
      });
    });
    $('#mobile-sources-btn').addEventListener('click', function () {
      $('#rail').classList.add('translate-x-0');
      $('#rail').classList.remove('-translate-x-full');
      $('#rail-backdrop').classList.remove('hidden');
    });
    $('#mobile-rail-close').addEventListener('click', closeRail);
    $('#rail-backdrop').addEventListener('click', closeRail);
  }

  function closeRail() {
    $('#rail').classList.remove('translate-x-0');
    $('#rail').classList.add('-translate-x-full');
    $('#rail-backdrop').classList.add('hidden');
  }

  function updateHeaderCount() {
    var n = sources.length;
    $('#source-count-line').textContent = n + ' source' + (n === 1 ? '' : 's') + ' · private to this device';
  }

  function startRename() {
    $('#project-name-btn').classList.add('hidden');
    $('#project-name-edit').classList.remove('hidden');
    $('#project-name-edit').classList.add('flex');
    var input = $('#project-name-input');
    input.value = state.project.name || '';
    input.focus();
    input.select();
  }
  function cancelRename() {
    $('#project-name-btn').classList.remove('hidden');
    $('#project-name-edit').classList.add('hidden');
    $('#project-name-edit').classList.remove('flex');
  }
  async function saveRename() {
    var v = $('#project-name-input').value.trim();
    if (!v || v === (state.project.name || '')) { cancelRename(); return; }
    try {
      var res = await fetch('/api/projects/' + encodeURIComponent(projectId), {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: v }),
      });
      var data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Rename failed.');
      state.project.name = data.project.name;
      $('#project-name').textContent = state.project.name;
      document.title = state.project.name + ' · Cortex';
    } catch (e) { /* keep old */ }
    cancelRename();
  }

  /* --- rail --- */
  function bindRail() {
    var search = $('#rail-search');
    search.addEventListener('input', function () {
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(function () { runSearch(search.value); }, 300);
      $('#rail-search-clear').classList.toggle('hidden', !search.value);
    });
    $('#rail-search-clear').addEventListener('click', function () {
      search.value = '';
      searchResults = [];
      searchResultsShown = false;
      $('#rail-search-clear').classList.add('hidden');
      renderRail();
    });
    $$('[data-add-source]').forEach(function (b) {
      b.addEventListener('click', function () { uploadOpen(); });
    });
  }

  function sourceCard(s) {
    var active = s.status === 'ready' && selected.has(s.id);
    var typeLabel =
      s.type === 'pdf' ? 'PDF document'
      : s.type === 'docx' ? 'Word document'
      : s.type === 'url' ? 'Web page'
      : 'Text file';
    var icon = s.type === 'pdf'
      ? '<i data-lucide="file-text" class="h-[15px] w-[15px]"></i>'
      : '<i data-lucide="globe" class="h-[15px] w-[15px]"></i>';
    var iconColor = s.type === 'pdf' ? 'bg-rose-50 text-rose-600'
      : s.type === 'docx' ? 'bg-blue-50 text-blue-600'
      : s.type === 'url' ? 'bg-purple-50 text-purple-600'
      : 'bg-sky-50 text-sky-600';

    var statusBadge = '';
    if (s.status === 'ready') {
      statusBadge = '<span class="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10.5px] font-medium text-emerald-700"><i data-lucide="check" class="h-[11px] w-[11px]"></i> Ready</span>';
    } else if (s.status === 'processing') {
      statusBadge = '<span class="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10.5px] font-medium text-amber-700"><i data-lucide="loader-2" class="h-[11px] w-[11px] animate-spin"></i> Reading…</span>';
    } else {
      statusBadge = '<span title="' + escapeHtml(s.error || 'Failed to process') + '" class="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-[10.5px] font-medium text-red-700"><i data-lucide="alert-triangle" class="h-[11px] w-[11px]"></i> Failed</span>';
    }

    return (
      '<div class="group flex items-start gap-2.5 rounded-2xl border p-3 transition-all ' +
      (active ? 'border-brand/50 bg-brandsoft shadow-card' : 'border-line bg-surface hover:border-linebold') + '">' +
      '<button data-toggle="' + s.id + '" aria-label="Toggle ' + escapeHtml(s.title) + '" ' +
      'class="mt-0.5 flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-md border transition ' +
      (selected.has(s.id) ? 'border-brand brand-gradient text-white' : 'border-linebold bg-white hover:border-brand/50') + '">' +
      (selected.has(s.id) ? '<i data-lucide="check" class="h-3 w-3"></i>' : '') + '</button>' +
      '<div class="min-w-0 flex-1">' +
      '<div class="flex items-start justify-between gap-2">' +
      '<span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ' + iconColor + '">' + icon + '</span>' +
      '<div class="min-w-0 flex-1">' +
      '<p class="truncate text-[13px] font-semibold text-ink">' + escapeHtml(s.title) + '</p>' +
      '<p class="text-[11px] text-muted">' + typeLabel + '</p></div>' +
      '<button data-remove="' + s.id + '" title="Remove source" class="rounded-lg p-1 text-muted opacity-0 transition hover:bg-red-50 hover:text-red-600 group-hover:opacity-100"><i data-lucide="trash-2" class="h-[14px] w-[14px]"></i></button>' +
      '</div>' +
      '<div class="mt-2 flex items-center gap-1.5">' + statusBadge + '</div>' +
      '</div></div>'
    );
  }

  function renderRail() {
    var body = $('#rail-body');
    if (!body) return;
    var readyCount = sources.filter(function (s) { return s.status === 'ready'; }).length;
    var q = ($('#rail-search').value || '').trim();
    if (q.length >= 2) { renderSearchResults(); return; }

    var html = '';
    if (sources.length > 0 && readyCount > 0) {
      var allSelected = readyCount === sources.filter(function (s) {
        return s.status === 'ready' && selected.has(s.id);
      }).length;
      html += '<button id="select-all-btn" class="mb-3 flex w-full items-center justify-between rounded-xl px-2 py-1.5 text-xs font-medium text-muted transition hover:bg-stone-100 hover:text-ink">' +
        '<span>' + (allSelected ? 'Deselect all' : 'Select all') + '</span>' +
        '<span class="text-[11px]">' + selected.size + '/' + readyCount + '</span></button>';
    }
    if (sources.length === 0) {
      html += '<div class="mt-6 rounded-2xl border border-dashed border-linebold bg-surface/60 p-5 text-center">' +
        '<p class="text-sm font-semibold text-inksoft">No sources yet</p>' +
        '<p class="mt-1 text-xs leading-relaxed text-muted">Upload a PDF or paste a URL to start researching.</p>' +
        '<button id="rail-empty-add" class="mt-3 rounded-lg brand-gradient px-3 py-1.5 text-xs font-semibold text-white">Add a source</button></div>';
    } else {
      html += '<div class="space-y-2">' + sources.map(sourceCard).join('') + '</div>';
    }
    body.innerHTML = html;
    bindRailBody();
    refreshIcons();
  }

  function bindRailBody() {
    var body = $('#rail-body');
    var allBtn = $('#select-all-btn');
    if (allBtn) {
      allBtn.addEventListener('click', function () {
        var readyCount = sources.filter(function (s) { return s.status === 'ready'; }).length;
        var allSelected = readyCount === sources.filter(function (s) {
          return s.status === 'ready' && selected.has(s.id);
        }).length;
        selected = allSelected ? new Set() : new Set(sources.filter(function (s) { return s.status === 'ready'; }).map(function (s) { return s.id; }));
        renderRail();
        updateComposer();
      });
    }
    var emptyAdd = $('#rail-empty-add');
    if (emptyAdd) emptyAdd.addEventListener('click', function () { uploadOpen(); });

    body.querySelectorAll('[data-toggle]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.dataset.toggle;
        if (selected.has(id)) selected.delete(id); else selected.add(id);
        renderRail();
        updateComposer();
      });
    });
    body.querySelectorAll('[data-remove]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.dataset.remove;
        var s = sources.find(function (x) { return x.id === id; });
        confirmDialog({
          title: 'Remove "' + (s ? s.title : '') + '"?',
          description: 'This source and its vectors will be removed from the project.',
          confirmLabel: 'Remove source',
          onConfirm: async function () {
            await fetch('/api/sources/' + encodeURIComponent(id), { method: 'DELETE' });
            sources = sources.filter(function (x) { return x.id !== id; });
            selected.delete(id);
            hasSources = sources.length > 0;
            renderRail();
            renderEmptyState();
            updateComposer();
            updateHeaderCount();
          },
        });
      });
    });
  }

  function renderSearchLoading() {
    var body = $('#rail-body');
    body.innerHTML = '<p class="pt-1 text-[11px] font-medium text-muted">Searching…</p>';
  }

  function renderSearchResults() {
    var body = $('#rail-body');
    var html = '<p class="pt-1 text-[11px] font-medium text-muted">' +
      searchResults.length + ' matching passage' + (searchResults.length === 1 ? '' : 's') + '</p>';
    if (!searchResults.length) {
      html += '<p class="pt-1 text-center text-xs text-muted">No passages found.</p>';
    } else {
      html += searchResults.map(function (r) {
        return '<button data-result="' + r.sourceId + '" class="block w-full rounded-xl border border-line bg-surface p-3 text-left transition hover:border-brand/40">' +
          '<p class="text-[11px] font-semibold text-brand">' + escapeHtml(r.title) + '</p>' +
          '<p class="mt-1 line-clamp-3 text-xs leading-relaxed text-inksoft">' + escapeHtml(r.content) + '</p></button>';
      }).join('');
    }
    body.innerHTML = html;
    body.querySelectorAll('[data-result]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        selectSource(btn.dataset.result);
        $('#rail-search').value = '';
        $('#rail-search-clear').classList.add('hidden');
        searchResults = [];
        renderRail();
      });
    });
    refreshIcons();
  }

  async function runSearch(q) {
    q = (q || '').trim();
    if (q.length < 2) {
      searchResults = [];
      searchResultsShown = false;
      renderRail();
      return;
    }
    searchResultsShown = true;
    renderSearchLoading();
    try {
      var res = await fetch('/api/search?projectId=' + encodeURIComponent(projectId) + '&q=' + encodeURIComponent(q));
      var data = await res.json();
      searchResults = data.results || [];
    } catch (e) {
      searchResults = [];
    }
    if (searchResultsShown) renderSearchResults();
  }

  function selectSource(id) {
    selected.add(id);
    renderRail();
    updateComposer();
  }

  /* --- chat --- */
  function bindChat() {
    var input = $('#chat-input');
    input.addEventListener('input', function () { autoGrow(input); updateSend(); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        var v = input.value;
        if (v.trim() && !streaming) {
          input.value = '';
          autoGrow(input);
          sendChat(v);
        }
      }
    });
    $('#send-btn').addEventListener('click', function () {
      var v = input.value;
      if (v.trim() && !streaming) {
        input.value = '';
        autoGrow(input);
        sendChat(v);
      }
    });
    $('#stop-btn').addEventListener('click', function () {
      if (abortController) abortController.abort();
    });
    updateSend();
  }

  function updateSend() {
    var input = $('#chat-input');
    $('#send-btn').disabled = !(input.value || '').trim() || streaming;
  }

  function autoGrow(el) {
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
  }

  function scrollToEnd() {
    var el = $('#scroll-end');
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }

  function renderEmptyState() {
    $('#empty-title').textContent = hasSources ? 'Ask about your sources' : 'Add your first source';
    $('#empty-desc').textContent = hasSources
      ? 'Select sources on the left (or leave all selected) and ask precise, grounded questions. Every answer is cited.'
      : 'No sources yet. Upload a PDF or paste a URL to start.';

    var wrap = $('#empty-suggestions');
    if (hasSources) {
      wrap.className = 'mx-auto mt-8 grid max-w-xl gap-2.5 sm:grid-cols-2';
      wrap.innerHTML = SUGGESTIONS_WITH_SOURCES.map(function (s) {
        return '<button type="button" data-suggestion="' + escapeHtml(s) + '" class="group flex items-center gap-2.5 rounded-2xl border border-line bg-surface px-4 py-3 text-left text-sm font-medium text-inksoft shadow-card transition hover:-translate-y-0.5 hover:border-brand/40 hover:text-brand">' +
          '<i data-lucide="lightbulb" class="h-4 w-4 shrink-0 text-ember"></i>' +
          '<span class="leading-snug">' + escapeHtml(s) + '</span></button>';
      }).join('');
      wrap.querySelectorAll('[data-suggestion]').forEach(function (btn) {
        btn.addEventListener('click', function () { sendChat(btn.dataset.suggestion); });
      });
    } else {
      wrap.className = 'mx-auto mt-8 max-w-xl text-center';
      wrap.innerHTML = '<button id="empty-upload-btn" class="inline-flex items-center gap-2.5 rounded-2xl brand-gradient px-6 py-3.5 text-sm font-semibold text-white shadow-pop transition hover:brightness-110 active:scale-[0.98]">' +
        '<i data-lucide="upload-cloud" class="h-[17px] w-[17px]"></i>' +
        'Upload a PDF or paste a URL to begin</button>';
      $('#empty-upload-btn').addEventListener('click', function () { uploadOpen(); });
    }
    refreshIcons();
  }

  function showMessagesView() {
    $('#empty-state').classList.add('hidden');
    $('#messages').classList.remove('hidden');
  }
  function hideMessagesView() {
    $('#empty-state').classList.remove('hidden');
    $('#messages').classList.add('hidden');
  }

  function appendUserMsg(text) {
    var wrap = $('#messages .space-y-8');
    if (!wrap) {
      showMessagesView();
      wrap = document.createElement('div');
      wrap.className = 'space-y-8';
      $('#messages').appendChild(wrap);
    }
    var div = document.createElement('div');
    div.className = 'flex justify-end animate-fade-up';
    div.innerHTML = '<div class="max-w-[85%] rounded-3xl rounded-br-lg brand-gradient px-5 py-3 text-[15px] leading-relaxed text-white shadow-card md:max-w-[70%]"></div>';
    div.firstChild.textContent = text;
    wrap.appendChild(div);
    scrollToEnd();
  }

  function appendAssistantMsg() {
    var wrap = $('#messages .space-y-8');
    if (!wrap) {
      showMessagesView();
      wrap = document.createElement('div');
      wrap.className = 'space-y-8';
      $('#messages').appendChild(wrap);
    }
    var div = document.createElement('div');
    div.className = 'animate-fade-up';
    div.innerHTML =
      '<div class="flex items-center gap-2 pb-1">' +
      '<span class="flex h-6 w-6 items-center justify-center rounded-lg brand-gradient text-white"><i data-lucide="sparkles" class="h-[13px] w-[13px]"></i></span>' +
      '<span class="text-xs font-semibold uppercase tracking-[0.14em] text-muted">Cortex</span></div>' +
      '<div class="rounded-3xl border border-line bg-surface px-6 py-5 shadow-card">' +
      '<div class="cortex-prose js-md"></div>' +
      '<div class="js-cites mt-5 flex flex-wrap items-center gap-2"></div></div>';
    wrap.appendChild(div);
    refreshIcons();
    scrollToEnd();
    return { el: div, md: div.querySelector('.js-md'), bar: div.querySelector('.js-cites') };
  }

  function renderMarkdown(content, citations) {
    var max = (citations || []).length;
    var html;
    try {
      html = marked.parse(content || '', { gfm: true });
    } catch (e) {
      html = '<p>' + escapeHtml(content || '') + '</p>';
    }
    var pres = [];
    html = html.replace(/<pre[\s\S]*?<\/pre>/gi, function (m) {
      pres.push(m);
      return '\u0000PRE' + (pres.length - 1) + '\u0000';
    });
    html = html.replace(/<a href=/gi, '<a target="_blank" rel="noreferrer noopener" href=');
    html = html.replace(/\[(\d+(?:,\s*\d+)*)\]/g, function (m, nums) {
      var ns = nums.split(',').map(function (x) { return parseInt(x.trim(), 10); })
        .filter(function (n) { return !isNaN(n) && n >= 1 && n <= max; });
      if (!ns.length) return m;
      return ns.map(function (n) {
        return '<button type="button" title="Citation ' + n + '" data-cite="' + n + '" ' +
          'class="mx-0.5 inline-flex -translate-y-[1px] cursor-pointer items-center justify-center rounded-full brand-gradient px-1 text-[10px] font-bold leading-[14px] text-white shadow-sm transition hover:scale-110">' + n + '</button>';
      }).join('');
    });
    return html.replace(/\u0000PRE(\d+)\u0000/g, function (m, i) { return pres[Number(i)] || ''; });
  }

  function renderCitationsBar(container, citations) {
    citations = citations || [];
    if (!citations.length) { container.innerHTML = ''; return; }
    var html = '<span class="mr-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-muted">Sources</span>';
    citations.forEach(function (c) {
      html += '<button type="button" data-citebar="' + c.label + '" title="' + escapeHtml(c.snippet || '') + '" ' +
        'class="inline-flex max-w-[240px] items-center gap-1.5 rounded-full border py-1 pl-1.5 pr-2.5 text-xs font-medium shadow-sm transition hover:border-brand/40 hover:text-brand border-line bg-white text-inksoft">' +
        '<span class="flex h-5 w-5 shrink-0 items-center justify-center rounded-full brand-gradient text-[10px] font-bold text-white">' + c.label + '</span>' +
        '<span class="truncate">' + escapeHtml(c.title) + '</span></button>';
    });
    container.innerHTML = html;
    container.querySelectorAll('[data-citebar]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        handleCite(Number(btn.dataset.citebar), citations);
        flashCite(btn);
      });
    });
  }

  function flashCite(btn) {
    btn.classList.add('border-brand', 'bg-brandsoft', 'text-brand');
    setTimeout(function () {
      btn.classList.remove('border-brand', 'bg-brandsoft', 'text-brand');
    }, 1400);
  }

  function handleCite(n, citations) {
    var c = citations[n - 1];
    if (c && c.source_id) selectSource(c.source_id);
  }

  function bindMd(mdEl, citations) {
    mdEl.querySelectorAll('[data-cite]').forEach(function (btn) {
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        handleCite(Number(btn.dataset.cite), citations);
      });
    });
  }

  function fillMessage(mdEl, msg) {
    var citations = msg.citations || [];
    if (!mdEl.children.length) mdEl.innerHTML = renderMarkdown(msg.content, citations);
    bindMd(mdEl, citations);
    var bar = mdEl.parentElement.querySelector('.js-cites');
    if (bar) renderCitationsBar(bar, citations);
  }

  function finishAssistant(assistant, content, citations) {
    assistant.md.innerHTML = renderMarkdown(content, citations);
    bindMd(assistant.md, citations);
    renderCitationsBar(assistant.bar, citations);
    chatHistory.push({ role: 'assistant', content: content });
    refreshIcons();
    scrollToEnd();
  }

  function showThinking(status) {
    $('#thinking-status').textContent = status;
    $('#thinking').classList.remove('hidden');
  }
  function hideThinking() {
    $('#thinking').classList.add('hidden');
  }
  function showError(msg) {
    if (msg) {
      $('#error-box').textContent = msg;
      $('#error-box').classList.remove('hidden');
    } else {
      $('#error-box').classList.add('hidden');
    }
  }

  async function* streamChat(opts) {
    var res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(opts),
      signal: opts.signal,
    });
    if (!res.ok) {
      var msg = 'Request failed (' + res.status + ')';
      try {
        var j = await res.json();
        if (j && j.error) msg = j.error;
      } catch (e) { /* keep */ }
      throw new Error(msg);
    }
    if (!res.body) throw new Error('No response body.');
    var reader = res.body.getReader();
    var decoder = new TextDecoder();
    var buffer = '';
    try {
      while (true) {
        var r = await reader.read();
        if (r.done) break;
        buffer += decoder.decode(r.value, { stream: true });
        var idx;
        while ((idx = buffer.indexOf('\n\n')) !== -1) {
          var raw = buffer.slice(0, idx);
          buffer = buffer.slice(idx + 2);
          var lines = raw.split('\n');
          for (var i = 0; i < lines.length; i++) {
            var line = lines[i].trim();
            if (line.indexOf('data:') !== 0) continue;
            var payload = line.slice(5).trim();
            if (payload === '[DONE]') return;
            try { yield JSON.parse(payload); } catch (e) { /* skip */ }
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  async function sendChat(text) {
    var question = (text || '').trim();
    if (!question || streaming) return;
    showError('');
    if (selected.size === 0) {
      var readyCount = sources.filter(function (s) { return s.status === 'ready'; }).length;
      if (readyCount === 0) {
        showError(sources.length === 0 ? 'Add a source first to ask about it.' : 'Your sources are still processing — try again in a moment.');
      } else {
        showError('Select at least one source to ask about.');
      }
      return;
    }
    abortController = new AbortController();

    chatHistory.push({ role: 'user', content: question });
    var history = chatHistory.slice(-10);

    appendUserMsg(question);
    var assistant = appendAssistantMsg();

    streaming = true;
    setStreamingUI(true);
    showThinking('Analyzing your question…');

    var citations = [];
    var content = '';
    try {
      for await (var ev of streamChat({
        projectId: projectId,
        question: question,
        selectedSourceIds: Array.from(selected),
        history: history,
        signal: abortController.signal,
      })) {
        if (abortController.signal.aborted) break;
        if (ev.type === 'status') {
          showThinking(ev.message);
        } else if (ev.type === 'citations') {
          citations = ev.citations || [];
        } else if (ev.type === 'token') {
          content += ev.text;
          assistant.md.innerHTML = renderMarkdown(content, citations);
          bindMd(assistant.md, citations);
          scrollToEnd();
        } else if (ev.type === 'done') {
          content = ev.content;
          citations = ev.citations || [];
          finishAssistant(assistant, content, citations);
        } else if (ev.type === 'error') {
          throw new Error(ev.message);
        }
      }
      if (abortController.signal.aborted) return;
    } catch (e) {
      if (abortController && abortController.signal.aborted) return;
      var errMsg = e && e.message ? e.message : 'Something went wrong.';
      assistant.md.innerHTML = '<span class="text-red-600">⚠️ ' + escapeHtml(errMsg) + '</span>';
      showError(errMsg);
    } finally {
      streaming = false;
      setStreamingUI(false);
      hideThinking();
      abortController = null;
      scrollToEnd();
    }
  }

  function setStreamingUI(on) {
    var input = $('#chat-input');
    input.disabled = on;
    input.placeholder = on ? 'Cortex is thinking…' : (hasSources ? 'Ask a question about your sources…' : 'Ask anything, or upload sources first…');
    updateSend();
  }

  function updateComposer() {
    var note = $('#composer-note');
    if (selected.size > 0) {
      note.textContent = 'Answering from ' + selected.size + ' selected source' + (selected.size === 1 ? '' : 's') + ' · Cortex may make mistakes. Verify important claims against their cited sources.';
    } else if (hasSources) {
      note.textContent = 'No sources selected — pick at least one to ask · Cortex may make mistakes.';
    } else {
      note.textContent = 'Cortex may make mistakes. Verify important claims against their cited sources.';
    }
    var input = $('#chat-input');
    if (!streaming) input.placeholder = hasSources ? 'Ask a question about your sources…' : 'Ask anything, or upload sources first…';
  }

  /* --- upload modal --- */
  function uploadOpen() {
    uploadState.busy = false;
    uploadState.added = null;
    uploadState.fileName = null;
    uploadState.tab = 'file';
    $('#url-input').value = '';
    $('#file-input').value = '';
    hideBusy();
    hideSuccess();
    hideError();
    renderUploadTabs();
    renderUploadFooter();
    openModal($('#upload-modal'));
    refreshIcons();
  }
  function uploadClose() {
    if (uploadState.busy) return;
    closeModal($('#upload-modal'));
  }

  function bindUpload() {
    $('#upload-close').addEventListener('click', uploadClose);
    $('#upload-cancel').addEventListener('click', uploadClose);
    $('#upload-again').addEventListener('click', function () {
      uploadState.added = null;
      uploadState.fileName = null;
      $('#file-input').value = '';
      hideSuccess();
      hideError();
      renderUploadTabs();
      renderUploadFooter();
      refreshIcons();
    });
    $('#upload-done').addEventListener('click', function () {
      if (uploadState.added) {
        sources.push(uploadState.added);
        hasSources = true;
        if (uploadState.added.status === 'ready') selected.add(uploadState.added.id);
        renderRail();
        renderEmptyState();
        updateComposer();
        updateHeaderCount();
      }
      uploadClose();
    });

    $$('.tab-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        uploadState.tab = btn.dataset.tab;
        hideError();
        renderUploadTabs();
        refreshIcons();
      });
    });

    $('#file-input').addEventListener('change', function (e) {
      var f = e.target.files && e.target.files[0];
      if (f) handleFile(f);
    });

    var dz = $('#dropzone');
    dz.addEventListener('click', function () { $('#file-input').click(); });
    dz.addEventListener('dragover', function (e) {
      e.preventDefault();
      dz.classList.add('border-brand', 'bg-brandsoft');
    });
    dz.addEventListener('dragleave', function () {
      dz.classList.remove('border-brand', 'bg-brandsoft');
    });
    dz.addEventListener('drop', function (e) {
      e.preventDefault();
      dz.classList.remove('border-brand', 'bg-brandsoft');
      var f = e.dataTransfer.files && e.dataTransfer.files[0];
      if (f) handleFile(f);
    });

    $('#url-form').addEventListener('submit', async function (e) {
      e.preventDefault();
      var url = $('#url-input').value.trim();
      if (!url) return;
      uploadState.busy = true;
      showBusy('Fetching page…');
      hideError();
      renderUploadFooter();
      try {
        var res = await fetch('/api/sources', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ projectId: projectId, url: url }),
        });
        var data = await res.json();
        if (!res.ok) throw new Error(data.error || 'Failed to fetch URL.');
        uploadState.added = data.source;
        uploadState.busy = false;
        hideBusy();
        showSuccess(data.source);
        renderUploadFooter();
      } catch (err) {
        uploadState.busy = false;
        hideBusy();
        showErrorBox(err.message || 'Failed to fetch URL.');
        renderUploadFooter();
      }
      refreshIcons();
    });
  }

  function renderUploadTabs() {
    $$('.tab-btn').forEach(function (btn) {
      var active = btn.dataset.tab === uploadState.tab;
      btn.className = 'tab-btn flex flex-1 items-center justify-center gap-2 rounded-lg py-2 text-sm font-semibold transition ' +
        (active ? 'bg-white text-ink shadow-card' : 'text-muted hover:text-ink');
    });
    $('#tab-file').classList.toggle('hidden', uploadState.tab !== 'file');
    $('#tab-url').classList.toggle('hidden', uploadState.tab !== 'url');
    if (uploadState.fileName) {
      $('#dropzone-label').textContent = uploadState.fileName;
    } else {
      $('#dropzone-label').textContent = 'Drag & drop a file here';
    }
  }

  function renderUploadFooter() {
    var hasAdded = !!uploadState.added;
    $('#upload-again').classList.toggle('hidden', !hasAdded);
    $('#upload-done').classList.toggle('hidden', !hasAdded);
    $('#upload-cancel').classList.toggle('hidden', hasAdded);
  }

  function showBusy(phase) {
    $('#upload-phase').textContent = phase || 'Reading document…';
    $('#upload-busy').classList.remove('hidden');
  }
  function hideBusy() {
    $('#upload-busy').classList.add('hidden');
  }
  function showSuccess(source) {
    $('#success-title').textContent = source.title || '';
    $('#upload-success').classList.remove('hidden');
  }
  function hideSuccess() {
    $('#upload-success').classList.add('hidden');
  }
  function showErrorBox(msg) {
    $('#upload-error-msg').textContent = msg;
    $('#upload-error').classList.remove('hidden');
  }
  function hideError() {
    $('#upload-error').classList.add('hidden');
  }

  async function handleFile(file) {
    uploadState.busy = true;
    uploadState.added = null;
    var ext = (file.name.split('.').pop() || '').toLowerCase();
    if (ACCEPTED.indexOf(ext) === -1) {
      uploadState.busy = false;
      showErrorBox('Unsupported file type (.' + ext + '). Accepted: ' + ACCEPTED_LABEL);
      renderUploadFooter();
      refreshIcons();
      return;
    }
    uploadState.fileName = file.name;
    renderUploadTabs();
    showBusy('Reading document…');
    hideError();
    renderUploadFooter();
    var form = new FormData();
    form.append('projectId', projectId);
    form.append('file', file);
    try {
      var res = await fetch('/api/sources', { method: 'POST', body: form });
      var data = await res.json();
      if (!res.ok) throw new Error(data.error || 'Failed to upload file.');
      uploadState.added = data.source;
      uploadState.busy = false;
      hideBusy();
      showSuccess(data.source);
      renderUploadFooter();
    } catch (err) {
      uploadState.busy = false;
      hideBusy();
      var msg = err.message || 'Failed to upload file.';
      if (msg.indexOf('already in this project') !== -1) msg += ' Skipping duplicate.';
      showErrorBox(msg);
      renderUploadFooter();
    }
    refreshIcons();
  }

  /* ------------------------------ boot ------------------------------ */
  function boot() {
    if (!DATA) return;
    bindConfirm();
    if (isProjectsPage) {
      initProjectsPage();
    } else {
      initWorkspace();
    }
    bindModalBasics();
    refreshIcons();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
