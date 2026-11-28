---
layout: page
title: 地圖
permalink: /maps/
image: https://ik.imagekit.io/bg6mlrw7i/travelwok/banner-maps.png
---

{%- assign maps = site.posts | where: "layout", "map" -%}
{%- assign date_format = site.date_format | default: "%Y年%-m月%-d日" -%}

<div class="archive-controls" aria-label="地圖篩選工具">
  <div class="archive-controls__row">
    <input type="search" id="map-filter-query" class="archive-search-input" placeholder="搜尋地圖標題、說明或標籤…" aria-label="搜尋地圖">
    <select id="map-filter-tag" class="archive-select" aria-label="依主題篩選">
      <option value="">全部主題</option>
    </select>
  </div>
  <div class="archive-controls__row archive-controls__row--meta">
    <div id="map-year-chips" class="filter-chip-group" role="group" aria-label="依年份篩選地圖">
      <button type="button" class="filter-chip is-active" data-map-year="">全部 ({{ maps.size }})</button>
    </div>
    <div class="archive-status">
      <span id="map-filter-count">顯示 24 / {{ maps.size }} 張地圖</span>
      <button type="button" id="map-filter-reset" class="archive-reset-btn" hidden>清除篩選</button>
    </div>
  </div>
</div>

<div id="maps-gallery" class="map-gallery-grid">
  {%- for post in maps limit: 24 -%}
    {%- assign preview_img = post.image | relative_url -%}
    {%- capture preview_img -%}{% include imagekit-url.html url=preview_img tr='w-900,f-auto,q-auto' %}{%- endcapture -%}
    <a class="map-card" href="{{ post.url | relative_url }}">
      <div class="map-card__media">
        <img src="{{ preview_img | escape }}" alt="{{ post.title | escape }}" loading="lazy">
      </div>
      <div class="map-card__body">
        <time class="map-card__date" datetime="{{ post.date | date_to_xmlschema }}">{{ post.date | date: date_format }}</time>
        <h3 class="map-card__title">{{ post.title | markdownify | strip_html | normalize_whitespace }}</h3>
      </div>
    </a>
  {%- endfor -%}
</div>

<div class="archive-more-wrap">
  <button type="button" id="map-load-more" class="archive-more-btn">顯示更多地圖</button>
</div>

<script id="maps-archive-data" type="application/json">[
{%- for post in maps -%}
  {%- assign preview_img = post.image | relative_url -%}
  {%- capture preview_img -%}{% include imagekit-url.html url=preview_img tr='w-900,f-auto,q-auto' %}{%- endcapture -%}
  {
    "title": {{ post.title | markdownify | strip_html | normalize_whitespace | jsonify }},
    "url": {{ post.url | relative_url | jsonify }},
    "img": {{ preview_img | jsonify }},
    "date": {{ post.date | date: "%Y-%m-%d" | jsonify }},
    "dateLabel": {{ post.date | date: date_format | jsonify }},
    "year": {{ post.date | date: "%Y" | jsonify }},
    "tags": {{ post.tags | default: empty | jsonify }},
    "excerpt": {{ post.excerpt | default: post.content | strip_html | normalize_whitespace | truncate: 100 | jsonify }}
  }{% unless forloop.last %},{% endunless %}
{%- endfor -%}
]</script>

<script>
document.addEventListener('DOMContentLoaded', function () {
  var dataEl = document.getElementById('maps-archive-data');
  var gridEl = document.getElementById('maps-gallery');
  var queryEl = document.getElementById('map-filter-query');
  var tagEl = document.getElementById('map-filter-tag');
  var yearChipsEl = document.getElementById('map-year-chips');
  var countEl = document.getElementById('map-filter-count');
  var resetEl = document.getElementById('map-filter-reset');
  var moreEl = document.getElementById('map-load-more');
  if (!dataEl || !gridEl) return;

  var items = [];
  try { items = JSON.parse(dataEl.textContent); } catch (e) { return; }

  var PAGE_SIZE = 24;
  var state = { query: '', year: '', tag: '', visible: PAGE_SIZE };
  var tagLabels = {{ site.data.tags | jsonify }};
  function tagLabel(t) { return tagLabels[t] || t; }

  var yearCounts = {};
  var tagCounts = {};
  items.forEach(function (it) {
    if (it.year) yearCounts[it.year] = (yearCounts[it.year] || 0) + 1;
    (it.tags || []).forEach(function (t) { tagCounts[t] = (tagCounts[t] || 0) + 1; });
  });

  Object.keys(yearCounts).sort().reverse().forEach(function (y) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'filter-chip';
    btn.setAttribute('data-map-year', y);
    btn.textContent = y + ' (' + yearCounts[y] + ')';
    yearChipsEl.appendChild(btn);
  });

  if (tagEl) {
    Object.keys(tagCounts).sort(function (a, b) {
      return tagCounts[b] - tagCounts[a] || tagLabel(a).localeCompare(tagLabel(b), 'zh-Hant-TW');
    }).forEach(function (t) {
      var opt = document.createElement('option');
      opt.value = t;
      opt.textContent = tagLabel(t) + ' (' + tagCounts[t] + ')';
      tagEl.appendChild(opt);
    });
  }

  function norm(s) { return (s || '').toLowerCase(); }

  function buildCard(it) {
    var card = document.createElement('a');
    card.className = 'map-card';
    card.href = it.url;

    var media = document.createElement('div');
    media.className = 'map-card__media';
    var img = document.createElement('img');
    img.src = it.img;
    img.alt = it.title;
    img.loading = 'lazy';
    media.appendChild(img);

    var body = document.createElement('div');
    body.className = 'map-card__body';

    var time = document.createElement('time');
    time.className = 'map-card__date';
    time.setAttribute('datetime', it.date);
    time.textContent = it.dateLabel;
    body.appendChild(time);

    var h3 = document.createElement('h3');
    h3.className = 'map-card__title';
    h3.textContent = it.title;
    body.appendChild(h3);

    card.appendChild(media);
    card.appendChild(body);
    return card;
  }

  function getFiltered() {
    var terms = norm(state.query).trim().split(/\s+/).filter(Boolean);
    return items.filter(function (it) {
      if (state.year && it.year !== state.year) return false;
      if (state.tag && (!it.tags || it.tags.indexOf(state.tag) === -1)) return false;
      if (terms.length) {
        var tagText = (it.tags || []).map(function (t) { return t + ' ' + tagLabel(t); }).join(' ');
        var hay = norm(it.title + ' ' + it.excerpt + ' ' + tagText);
        for (var i = 0; i < terms.length; i++) {
          if (hay.indexOf(terms[i]) === -1) return false;
        }
      }
      return true;
    });
  }

  function getColCount() {
    if (window.innerWidth <= 540) return 1;
    if (window.innerWidth <= 900) return 2;
    return 3;
  }

  var activeCols = [];
  var renderedCount = 0;
  var currentColCount = getColCount();

  function updateStatus(shown, total) {
    countEl.textContent = '顯示 ' + shown + ' / ' + total + ' 張地圖';
    resetEl.hidden = !(state.query.trim() || state.year || state.tag);

    var remaining = total - shown;
    if (remaining > 0) {
      moreEl.hidden = false;
      moreEl.textContent = '顯示更多地圖（還有 ' + remaining + ' 張）';
    } else {
      moreEl.hidden = true;
    }
  }

  function render() {
    var filtered = getFiltered();
    var shown = Math.min(state.visible, filtered.length);
    currentColCount = getColCount();

    gridEl.textContent = '';
    activeCols = [];
    renderedCount = 0;

    if (!filtered.length) {
      gridEl.classList.remove('is-masonry');
      var empty = document.createElement('p');
      empty.className = 'archive-empty';
      empty.textContent = '沒有符合條件的地圖，請嘗試其他關鍵字或年份。';
      gridEl.appendChild(empty);
    } else {
      gridEl.classList.add('is-masonry');
      var frag = document.createDocumentFragment();
      for (var c = 0; c < currentColCount; c++) {
        var col = document.createElement('div');
        col.className = 'map-gallery-col';
        activeCols.push(col);
        frag.appendChild(col);
      }
      for (var i = 0; i < shown; i++) {
        activeCols[i % currentColCount].appendChild(buildCard(filtered[i]));
      }
      gridEl.appendChild(frag);
      renderedCount = shown;
    }

    updateStatus(shown, filtered.length);
  }

  function appendMore() {
    var filtered = getFiltered();
    var target = Math.min(state.visible, filtered.length);
    if (!activeCols.length || activeCols.length !== getColCount()) {
      render();
      return;
    }
    for (var i = renderedCount; i < target; i++) {
      activeCols[i % currentColCount].appendChild(buildCard(filtered[i]));
    }
    renderedCount = target;
    updateStatus(target, filtered.length);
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

  yearChipsEl.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-map-year]');
    if (!btn) return;
    state.year = btn.getAttribute('data-map-year');
    state.visible = PAGE_SIZE;
    yearChipsEl.querySelectorAll('[data-map-year]').forEach(function (b) {
      b.classList.toggle('is-active', b === btn);
    });
    render();
  });

  if (tagEl) {
    tagEl.addEventListener('change', function () {
      state.tag = tagEl.value;
      state.visible = PAGE_SIZE;
      render();
    });
  }

  resetEl.addEventListener('click', function () {
    state = { query: '', year: '', tag: '', visible: PAGE_SIZE };
    queryEl.value = '';
    if (tagEl) tagEl.value = '';
    yearChipsEl.querySelectorAll('[data-map-year]').forEach(function (b) {
      b.classList.toggle('is-active', b.getAttribute('data-map-year') === '');
    });
    render();
  });

  moreEl.addEventListener('click', function () {
    state.visible += PAGE_SIZE;
    appendMore();
  });

  var resizeTimer;
  window.addEventListener('resize', function () {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      if (getColCount() !== currentColCount) {
        render();
      }
    }, 150);
  });

  render();
});
</script>
