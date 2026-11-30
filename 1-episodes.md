---
layout: page
title: 全部單集
permalink: /episodes/
image: https://ik.imagekit.io/bg6mlrw7i/travelwok/banner-main.png
---

{%- assign episodes = site.posts | where: "layout", "episode" -%}
{%- assign date_format = site.date_format | default: "%Y年%-m月%-d日" -%}

<div class="archive-controls" aria-label="單集篩選工具">
  <div class="archive-controls__row">
    <input type="search" id="ep-filter-query" class="archive-search-input" placeholder="搜尋單集標題、簡介、來賓或標籤…" aria-label="搜尋單集">
    <select id="ep-filter-year" class="archive-select" aria-label="依年份篩選">
      <option value="">全部年份</option>
    </select>
    <select id="ep-filter-tag" class="archive-select" aria-label="依主題篩選">
      <option value="">全部主題</option>
    </select>
  </div>
  <div class="archive-controls__row archive-controls__row--meta">
    <div class="filter-chip-group" role="group" aria-label="依節目形式篩選">
      <button type="button" class="filter-chip is-active" data-ep-format="all">全部 ({{ episodes.size }})</button>
      <button type="button" class="filter-chip" data-ep-format="solo">主廚獨自聊</button>
      <button type="button" class="filter-chip" data-ep-format="guest">有來賓</button>
    </div>
    <div class="archive-status">
      <span id="ep-filter-count">顯示 20 / {{ episodes.size }} 集</span>
      <button type="button" id="ep-filter-reset" class="archive-reset-btn" hidden>清除篩選</button>
    </div>
  </div>
</div>

<div id="episodes-list" class="entries">
  {%- for post in episodes limit: 20 -%}
    {% include entry.html %}
  {%- endfor -%}
</div>

<div class="archive-more-wrap">
  <button type="button" id="ep-load-more" class="archive-more-btn">顯示更多單集</button>
</div>

<script id="episodes-archive-data" type="application/json">[
{%- for post in episodes -%}
  {%- assign raw_img = post.image.thumbnail | default: post.image | default: "" | strip -%}
  {%- if raw_img != "" -%}
    {%- assign thumb_url = raw_img | relative_url -%}
    {%- capture thumb -%}{% include imagekit-url.html url=thumb_url tr='w-320,h-320,fo-auto,f-auto,q-auto' %}{%- endcapture -%}
  {%- else -%}
    {%- assign thumb = "" -%}
  {%- endif -%}
  {%- capture g_names -%}
    {%- if post.guests -%}
      {%- for g_slug in post.guests -%}
        {%- assign g_obj = site.guests | where: "slug", g_slug | first -%}
        {%- if g_obj -%}{{ g_obj.title }} {% endif -%}
      {%- endfor -%}
    {%- endif -%}
  {%- endcapture -%}
  {
    "title": {{ post.title | markdownify | strip_html | normalize_whitespace | jsonify }},
    "episode": {{ post.episode | default: "" | jsonify }},
    "url": {{ post.url | relative_url | jsonify }},
    "img": {{ thumb | jsonify }},
    "date": {{ post.date | date: "%Y-%m-%d" | jsonify }},
    "dateLabel": {{ post.date | date: date_format | jsonify }},
    "year": {{ post.date | date: "%Y" | jsonify }},
    "duration": {{ post.duration | default: "" | jsonify }},
    "tags": {{ post.tags | default: empty | jsonify }},
    "hasGuest": {% if post.guests and post.guests.size > 0 %}true{% else %}false{% endif %},
    "guests": {{ g_names | strip | jsonify }},
    "excerpt": {{ post.excerpt | strip_html | normalize_whitespace | truncate: 130 | jsonify }}
  }{% unless forloop.last %},{% endunless %}
{%- endfor -%}
]</script>

<script>
document.addEventListener('DOMContentLoaded', function () {
  var dataEl = document.getElementById('episodes-archive-data');
  var listEl = document.getElementById('episodes-list');
  var queryEl = document.getElementById('ep-filter-query');
  var yearEl = document.getElementById('ep-filter-year');
  var tagEl = document.getElementById('ep-filter-tag');
  var countEl = document.getElementById('ep-filter-count');
  var resetEl = document.getElementById('ep-filter-reset');
  var moreEl = document.getElementById('ep-load-more');
  var formatBtns = Array.prototype.slice.call(document.querySelectorAll('[data-ep-format]'));
  if (!dataEl || !listEl) return;

  var items = [];
  try { items = JSON.parse(dataEl.textContent); } catch (e) { return; }

  var PAGE_SIZE = 20;
  var state = { query: '', year: '', tag: '', format: 'all', visible: PAGE_SIZE };
  var topicsBase = {{ '/topics/' | relative_url | jsonify }};
  var tagLabels = {{ site.data.tags | jsonify }};
  function tagLabel(t) { return tagLabels[t] || t; }

  // Populate years & tags
  var yearCounts = {};
  var tagCounts = {};
  items.forEach(function (it) {
    if (it.year) yearCounts[it.year] = (yearCounts[it.year] || 0) + 1;
    (it.tags || []).forEach(function (t) { tagCounts[t] = (tagCounts[t] || 0) + 1; });
  });

  Object.keys(yearCounts).sort().reverse().forEach(function (y) {
    var opt = document.createElement('option');
    opt.value = y;
    opt.textContent = y + ' 年 (' + yearCounts[y] + ')';
    yearEl.appendChild(opt);
  });

  Object.keys(tagCounts).sort(function (a, b) {
    return tagCounts[b] - tagCounts[a] || tagLabel(a).localeCompare(tagLabel(b), 'zh-Hant-TW');
  }).forEach(function (t) {
    var opt = document.createElement('option');
    opt.value = t;
    opt.textContent = tagLabel(t) + ' (' + tagCounts[t] + ')';
    tagEl.appendChild(opt);
  });

  function norm(s) {
    return (s || '').toLowerCase();
  }

  function createGlobeSvg() {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'ep-placeholder__globe');
    svg.setAttribute('viewBox', '0 0 64 64');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('aria-hidden', 'true');
    var shapes = [
      ['circle', { cx: '32', cy: '32', r: '24', 'stroke-width': '3' }],
      ['ellipse', { cx: '32', cy: '32', rx: '11', ry: '24', 'stroke-width': '2.5' }],
      ['line', { x1: '8', y1: '32', x2: '56', y2: '32', 'stroke-width': '2.5' }],
      ['path', { d: 'M12.5 20.5 C21 23.5 43 23.5 51.5 20.5', 'stroke-width': '2.2' }],
      ['path', { d: 'M12.5 43.5 C21 40.5 43 40.5 51.5 43.5', 'stroke-width': '2.2' }]
    ];
    shapes.forEach(function (s) {
      var el = document.createElementNS(ns, s[0]);
      Object.keys(s[1]).forEach(function (k) { el.setAttribute(k, s[1][k]); });
      svg.appendChild(el);
    });
    return svg;
  }

  function buildPlaceholder(it) {
    var box = document.createElement('div');
    box.className = 'ep-placeholder ep-placeholder--thumb';
    box.setAttribute('aria-hidden', 'true');
    box.appendChild(createGlobeSvg());

    var rawTitle = (it.title || '').trim();
    var badgeText = '';
    var displayTitle = rawTitle;
    var spaceIdx = rawTitle.indexOf(' ');
    if (spaceIdx > 0) {
      var firstToken = rawTitle.slice(0, spaceIdx);
      var prefix = firstToken.slice(0, 2).toUpperCase();
      if (prefix === 'EP' || prefix === 'SP') {
        badgeText = firstToken;
        displayTitle = rawTitle.slice(spaceIdx + 1).trim();
      }
    }
    if (!badgeText && it.episode !== '' && it.episode != null) {
      badgeText = 'EP' + it.episode;
    }

    if (badgeText) {
      var badge = document.createElement('span');
      badge.className = 'ep-placeholder__badge';
      badge.textContent = badgeText;
      box.appendChild(badge);
    }

    var titleSpan = document.createElement('span');
    titleSpan.className = 'ep-placeholder__title';
    titleSpan.textContent = displayTitle;
    box.appendChild(titleSpan);
    return box;
  }

  function buildCard(it) {
    var article = document.createElement('article');
    article.className = 'entry';

    var wrap = document.createElement('div');
    wrap.className = 'entry-card';

    var thumbWrap = document.createElement('a');
    thumbWrap.href = it.url;
    thumbWrap.tabIndex = -1;
    thumbWrap.setAttribute('aria-hidden', 'true');
    if (it.img) {
      thumbWrap.className = 'entry-card__thumb';
      var img = document.createElement('img');
      img.src = it.img;
      img.alt = '';
      img.loading = 'lazy';
      thumbWrap.appendChild(img);
    } else {
      thumbWrap.className = 'entry-card__thumb entry-card__thumb--placeholder';
      thumbWrap.appendChild(buildPlaceholder(it));
    }
    wrap.appendChild(thumbWrap);

    var body = document.createElement('div');
    body.className = 'entry-card__body';

    var h3 = document.createElement('h3');
    h3.className = 'entry-title';
    var a = document.createElement('a');
    a.href = it.url;
    a.rel = 'bookmark';
    a.textContent = it.title;
    h3.appendChild(a);
    body.appendChild(h3);

    var meta = document.createElement('div');
    meta.className = 'entry-meta';
    if (it.dateLabel) {
      var dSpan = document.createElement('span');
      dSpan.className = 'entry-meta-item';
      var tEl = document.createElement('time');
      tEl.className = 'entry-time';
      tEl.setAttribute('datetime', it.date);
      tEl.textContent = it.dateLabel;
      dSpan.appendChild(tEl);
      meta.appendChild(dSpan);
    }
    if (it.duration) {
      var durSpan = document.createElement('span');
      durSpan.className = 'entry-meta-item entry-duration';
      durSpan.textContent = '⏱ ' + it.duration;
      meta.appendChild(durSpan);
    }
    body.appendChild(meta);

    if (it.tags && it.tags.length) {
      var tagsDiv = document.createElement('div');
      tagsDiv.className = 'entry-tags entry-tags--compact';
      it.tags.slice(0, 3).forEach(function (t) {
        var tl = document.createElement('a');
        tl.className = 'tag-pill tag-pill--sm';
        tl.href = topicsBase + '#' + encodeURIComponent(t);
        tl.textContent = '#' + tagLabel(t);
        tagsDiv.appendChild(tl);
      });
      body.appendChild(tagsDiv);
    }

    if (it.excerpt) {
      var ex = document.createElement('div');
      ex.className = 'entry-excerpt';
      ex.textContent = it.excerpt;
      body.appendChild(ex);
    }

    wrap.appendChild(body);
    article.appendChild(wrap);
    return article;
  }

  function getFiltered() {
    var terms = norm(state.query).trim().split(/\s+/).filter(Boolean);
    return items.filter(function (it) {
      if (state.year && it.year !== state.year) return false;
      if (state.tag && (!it.tags || it.tags.indexOf(state.tag) === -1)) return false;
      if (state.format === 'solo' && it.hasGuest) return false;
      if (state.format === 'guest' && !it.hasGuest) return false;
      if (terms.length) {
        var tagText = (it.tags || []).map(function (t) { return t + ' ' + tagLabel(t); }).join(' ');
        var hay = norm(it.title + ' ' + it.excerpt + ' ' + it.guests + ' ' + tagText);
        for (var i = 0; i < terms.length; i++) {
          if (hay.indexOf(terms[i]) === -1) return false;
        }
      }
      return true;
    });
  }

  function render() {
    var filtered = getFiltered();
    var shown = Math.min(state.visible, filtered.length);

    listEl.textContent = '';
    if (!filtered.length) {
      var empty = document.createElement('p');
      empty.className = 'archive-empty';
      empty.textContent = '沒有符合條件的單集，請嘗試其他關鍵字或清除篩選條件。';
      listEl.appendChild(empty);
    } else {
      var frag = document.createDocumentFragment();
      for (var i = 0; i < shown; i++) {
        frag.appendChild(buildCard(filtered[i]));
      }
      listEl.appendChild(frag);
    }

    countEl.textContent = '顯示 ' + shown + ' / ' + filtered.length + ' 集';
    var hasFilter = !!(state.query.trim() || state.year || state.tag || state.format !== 'all');
    resetEl.hidden = !hasFilter;

    var remaining = filtered.length - shown;
    if (remaining > 0) {
      moreEl.hidden = false;
      moreEl.textContent = '顯示更多單集（還有 ' + remaining + ' 集）';
    } else {
      moreEl.hidden = true;
    }
  }

  var timer;
  queryEl.addEventListener('input', function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      state.query = queryEl.value;
      state.visible = PAGE_SIZE;
      render();
    }, 120);
  });

  yearEl.addEventListener('change', function () {
    state.year = yearEl.value;
    state.visible = PAGE_SIZE;
    render();
  });

  tagEl.addEventListener('change', function () {
    state.tag = tagEl.value;
    state.visible = PAGE_SIZE;
    render();
  });

  formatBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      state.format = btn.getAttribute('data-ep-format');
      state.visible = PAGE_SIZE;
      formatBtns.forEach(function (b) { b.classList.toggle('is-active', b === btn); });
      render();
    });
  });

  resetEl.addEventListener('click', function () {
    state = { query: '', year: '', tag: '', format: 'all', visible: PAGE_SIZE };
    queryEl.value = '';
    yearEl.value = '';
    tagEl.value = '';
    formatBtns.forEach(function (b) { b.classList.toggle('is-active', b.getAttribute('data-ep-format') === 'all'); });
    render();
  });

  moreEl.addEventListener('click', function () {
    state.visible += PAGE_SIZE;
    render();
  });

  // Support URL query params (?tag=...&year=...&format=...)
  try {
    var params = new URLSearchParams(window.location.search);
    if (params.get('tag')) {
      var rawTag = params.get('tag');
      if (tagCounts[rawTag]) {
        state.tag = rawTag;
      } else {
        var lowerTag = rawTag.toLowerCase();
        var matchedKey = Object.keys(tagCounts).find(function (k) {
          return k.toLowerCase() === lowerTag || tagLabel(k).toLowerCase() === lowerTag;
        });
        state.tag = matchedKey || rawTag;
      }
      tagEl.value = state.tag;
    }
    if (params.get('year')) { state.year = params.get('year'); yearEl.value = state.year; }
    if (params.get('q')) { state.query = params.get('q'); queryEl.value = state.query; }
    if (params.get('format') === 'solo' || params.get('format') === 'guest') {
      state.format = params.get('format');
      formatBtns.forEach(function (b) { b.classList.toggle('is-active', b.getAttribute('data-ep-format') === state.format); });
    }
  } catch (e) {}

  render();
});
</script>
