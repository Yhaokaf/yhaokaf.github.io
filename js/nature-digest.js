/* Interactive filtering for Nature DL Bioinfo Digest posts & /papers/ library */
(function () {
  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function initPostFilter(root) {
    if (!root || root.dataset.ndInitialized === '1') return;
    root.dataset.ndInitialized = '1';

    var cards = Array.prototype.slice.call(root.querySelectorAll('.nd-card'));
    if (!cards.length) return;

    var searchInput = root.querySelector('.nd-search-input');
    var journalSelect = root.querySelector('.nd-journal-select');
    var issueSelect = root.querySelector('.nd-issue-select');
    var onlyFocusBtn = root.querySelector('.nd-only-focus-btn');
    var toggleAbstractBtn = root.querySelector('.nd-toggle-all-btn');
    var chips = Array.prototype.slice.call(root.querySelectorAll('.nd-chip[data-tag]'));
    var countEl = root.querySelector('.nd-visible-count');
    var emptyEl = root.querySelector('.nd-empty');

    var state = {
      query: '',
      journal: 'all',
      issue: 'all',
      tag: 'all',
      onlyFocus: false,
      collapsed: root.dataset.defaultCollapsed === '1'
    };

    function applyFilter() {
      var q = state.query.trim().toLowerCase();
      var visible = 0;

      cards.forEach(function (card) {
        var journal = card.dataset.journal || '';
        var issue = card.dataset.issue || '';
        var tags = (card.dataset.tags || '').split('|').filter(Boolean);
        var hasFocus = card.dataset.matched === '1';
        var searchBlob = (card.dataset.search || card.textContent || '').toLowerCase();

        var ok = true;
        if (q && searchBlob.indexOf(q) === -1) ok = false;
        if (ok && state.journal !== 'all' && journal !== state.journal) ok = false;
        if (ok && state.issue !== 'all' && issue !== state.issue) ok = false;
        if (ok && state.tag !== 'all' && tags.indexOf(state.tag) === -1) ok = false;
        if (ok && state.onlyFocus && !hasFocus) ok = false;

        card.classList.toggle('is-hidden', !ok);
        if (ok) visible += 1;
      });

      if (countEl) countEl.textContent = String(visible);
      if (emptyEl) emptyEl.style.display = visible === 0 ? 'block' : 'none';
    }

    if (searchInput) {
      searchInput.addEventListener('input', function (e) {
        state.query = e.target.value || '';
        applyFilter();
      });
    }

    if (journalSelect) {
      journalSelect.addEventListener('change', function (e) {
        state.journal = e.target.value || 'all';
        applyFilter();
      });
    }

    if (issueSelect) {
      issueSelect.addEventListener('change', function (e) {
        state.issue = e.target.value || 'all';
        applyFilter();
      });
    }

    if (onlyFocusBtn) {
      onlyFocusBtn.addEventListener('click', function () {
        state.onlyFocus = !state.onlyFocus;
        onlyFocusBtn.classList.toggle('is-active', state.onlyFocus);
        applyFilter();
      });
    }

    if (toggleAbstractBtn) {
      toggleAbstractBtn.addEventListener('click', function () {
        state.collapsed = !state.collapsed;
        toggleAbstractBtn.classList.toggle('is-active', state.collapsed);
        var label = toggleAbstractBtn.querySelector('span');
        if (label) label.textContent = state.collapsed ? '展开全部摘要' : '收起摘要预览';
        root.querySelectorAll('.nd-abstract-box').forEach(function (box) {
          box.classList.toggle('is-collapsed', state.collapsed);
        });
        root.querySelectorAll('.nd-card-toggle').forEach(function (btn) {
          btn.textContent = state.collapsed ? '展开摘要' : '收起摘要';
        });
      });
    }

    chips.forEach(function (chip) {
      chip.addEventListener('click', function () {
        chips.forEach(function (c) { c.classList.remove('is-active'); });
        chip.classList.add('is-active');
        state.tag = chip.dataset.tag || 'all';
        applyFilter();
      });
    });

    root.querySelectorAll('.nd-card-toggle').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var card = btn.closest('.nd-card');
        if (!card) return;
        var box = card.querySelector('.nd-abstract-box');
        if (!box) return;
        var collapsed = box.classList.toggle('is-collapsed');
        btn.textContent = collapsed ? '展开摘要' : '收起摘要';
      });
    });

    applyFilter();
  }

  function renderLibraryPage(container) {
    if (!container || container.dataset.ndLoaded === '1') return;
    container.dataset.ndLoaded = '1';

    var dataUrl = container.dataset.src || '/data/nature_papers.json';
    container.innerHTML = '<div class="nd-empty"><i class="fas fa-spinner fa-spin"></i> 正在加载 Nature 生信深度学习文献库...</div>';

    fetch(dataUrl)
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (data) {
        var papers = Array.isArray(data.papers) ? data.papers : [];
        if (!papers.length) {
          container.innerHTML = '<div class="nd-empty">暂无已收录文献，等待定时任务抓取。</div>';
          return;
        }

        var journals = {};
        var tags = {};
        var issues = {};
        var matchedCount = 0;

        papers.forEach(function (p) {
          if (p.journal) journals[p.journal] = (journals[p.journal] || 0) + 1;
          if (p.issue_date) issues[p.issue_date] = (issues[p.issue_date] || 0) + 1;
          if (Array.isArray(p.matched_tags) && p.matched_tags.length) {
            matchedCount += 1;
            p.matched_tags.forEach(function (t) {
              tags[t] = (tags[t] || 0) + 1;
            });
          }
        });

        var sortedJournals = Object.keys(journals).sort(function (a, b) {
          return journals[b] - journals[a];
        });
        var sortedTags = Object.keys(tags).sort(function (a, b) {
          return tags[b] - tags[a];
        });
        var sortedIssues = Object.keys(issues).sort().reverse();

        var journalOptions = sortedJournals
          .map(function (j) {
            return '<option value="' + escapeHtml(j) + '">' + escapeHtml(j) + ' (' + journals[j] + ')</option>';
          })
          .join('');

        var issueOptions = sortedIssues
          .map(function (d) {
            return '<option value="' + escapeHtml(d) + '">' + escapeHtml(d) + ' 期 (' + issues[d] + ')</option>';
          })
          .join('');

        var tagChips =
          '<button type="button" class="nd-chip is-active" data-tag="all">全部方向</button>' +
          sortedTags
            .map(function (t) {
              return (
                '<button type="button" class="nd-chip" data-tag="' +
                escapeHtml(t) +
                '">' +
                escapeHtml(t) +
                ' (' +
                tags[t] +
                ')</button>'
              );
            })
            .join('');

        var cardsHtml = papers
          .map(function (p, idx) {
            var matched = Array.isArray(p.matched_tags) ? p.matched_tags : [];
            var kws = Array.isArray(p.keywords) ? p.keywords.slice(0, 10) : [];
            var num = String(idx + 1).padStart(2, '0');
            var focusHtml = matched.length
              ? matched
                  .map(function (t) {
                    return '<span class="nd-focus-tag">' + escapeHtml(t) + '</span>';
                  })
                  .join('')
              : '<span class="nd-focus-tag nd-focus-tag--general">General DL</span>';

            var kwHtml = kws
              .map(function (k) {
                return '<span class="nd-kw">' + escapeHtml(k) + '</span>';
              })
              .join('');

            var searchBlob = [p.title, p.journal, p.abstract, matched.join(' '), kws.join(' ')].join(' ');
            var dateStr = [p.pub_date, p.issue_date ? '收录 ' + p.issue_date : ''].filter(Boolean).join(' · ');

            return (
              '<article class="nd-card' +
              (matched.length ? ' nd-card--matched' : '') +
              '" data-journal="' +
              escapeHtml(p.journal) +
              '" data-issue="' +
              escapeHtml(p.issue_date || '') +
              '" data-tags="' +
              escapeHtml(matched.join('|')) +
              '" data-matched="' +
              (matched.length ? '1' : '0') +
              '" data-search="' +
              escapeHtml(searchBlob) +
              '">' +
              '<div class="nd-card-head">' +
              '<span class="nd-index">#' +
              num +
              '</span>' +
              '<span class="nd-journal" data-journal="' +
              escapeHtml(p.journal) +
              '">' +
              escapeHtml(p.journal) +
              '</span>' +
              (dateStr ? '<span class="nd-date">' + escapeHtml(dateStr) + '</span>' : '') +
              '<div class="nd-focus-tags">' +
              focusHtml +
              '</div>' +
              '</div>' +
              '<h3 class="nd-card-title"><a href="' +
              escapeHtml(p.url) +
              '" target="_blank" rel="noopener noreferrer">' +
              escapeHtml(p.title) +
              '</a></h3>' +
              '<div class="nd-abstract-box is-collapsed"><p>' +
              escapeHtml(p.abstract) +
              '</p></div>' +
              '<div class="nd-card-foot">' +
              '<div class="nd-keywords">' +
              kwHtml +
              '</div>' +
              '<div class="nd-card-actions">' +
              '<button type="button" class="nd-btn nd-card-toggle">展开摘要</button>' +
              '<a class="nd-action-link" href="' +
              escapeHtml(p.url) +
              '" target="_blank" rel="noopener noreferrer">原文 <i class="fas fa-external-link-alt"></i></a>' +
              '</div>' +
              '</div>' +
              '</article>'
            );
          })
          .join('');

        container.innerHTML =
          '<div class="nd-summary">' +
          '<div class="nd-summary-top">' +
          '<div class="nd-summary-title"><i class="fas fa-microscope"></i> Nature 系列生信 × 深度学习文献雷达</div>' +
          '<div class="nd-stats-row">' +
          '<span class="nd-stat-pill">累计收录 <strong>' +
          papers.length +
          '</strong> 篇</span>' +
          '<span class="nd-stat-pill">命中关注方向 <strong>' +
          matchedCount +
          '</strong> 篇</span>' +
          '<span class="nd-stat-pill">期数 <strong>' +
          sortedIssues.length +
          '</strong> 期</span>' +
          (data.updated_at
            ? '<span class="nd-stat-pill">更新于 <strong>' + escapeHtml(data.updated_at) + '</strong></span>'
            : '') +
          '</div>' +
          '</div>' +
          '<div class="nd-meta-lines">' +
          '<div class="nd-meta-line"><span class="nd-meta-label">追踪机制：</span>GitHub Actions 每 3 天自动检索 PubMed（回溯 4 天 + PMID 去重），静默更新本交互文献库，不打扰主站原创文章流。</div>' +
          '</div>' +
          '</div>' +
          '<div class="nd-toolbar">' +
          '<div class="nd-toolbar-row">' +
          '<div class="nd-search-wrap"><i class="fas fa-search"></i><input type="search" class="nd-search-input" placeholder="搜索标题、摘要、关键词..."></div>' +
          '<select class="nd-select nd-journal-select"><option value="all">全部期刊</option>' +
          journalOptions +
          '</select>' +
          '<select class="nd-select nd-issue-select"><option value="all">全部期号</option>' +
          issueOptions +
          '</select>' +
          '<button type="button" class="nd-btn nd-only-focus-btn"><i class="fas fa-bullseye"></i> 仅看重点方向</button>' +
          '<button type="button" class="nd-btn nd-toggle-all-btn is-active"><i class="fas fa-align-left"></i> <span>展开全部摘要</span></button>' +
          '</div>' +
          '<div class="nd-toolbar-row">' +
          '<div class="nd-chips">' +
          tagChips +
          '</div>' +
          '<div class="nd-toolbar-status">显示 <strong class="nd-visible-count">' +
          papers.length +
          '</strong> / ' +
          papers.length +
          ' 篇</div>' +
          '</div>' +
          '</div>' +
          '<div class="nd-list">' +
          cardsHtml +
          '</div>' +
          '<div class="nd-empty" style="display:none;">没有符合当前筛选条件的文献，试试清空搜索词或切换标签。</div>';

        container.dataset.defaultCollapsed = '1';
        initPostFilter(container);
      })
      .catch(function (err) {
        container.innerHTML =
          '<div class="nd-empty">文献库数据加载失败：' + escapeHtml(err.message) + '</div>';
      });
  }

  function boot() {
    document.querySelectorAll('.nd-app[data-mode="post"]').forEach(initPostFilter);
    document.querySelectorAll('.nd-app[data-mode="library"]').forEach(renderLibraryPage);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
  document.addEventListener('pjax:complete', boot);
})();
