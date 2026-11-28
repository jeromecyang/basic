---
layout: page
title: 文章
permalink: /posts/
image: https://ik.imagekit.io/bg6mlrw7i/travelwok/banner-main.png
---

{%- assign articles = site.posts | where: "layout", "post" -%}
{%- assign date_format = site.date_format | default: "%Y年%-m月%-d日" -%}

<div class="archive-controls" aria-label="文章篩選工具">
  <div class="archive-controls__row">
    <input type="search" id="post-filter-query" class="archive-search-input" placeholder="搜尋文章標題、簡介或標籤…" aria-label="搜尋文章">
    <select id="post-filter-year" class="archive-select" aria-label="依年份篩選">
      <option value="">全部年份</option>
    </select>
    <select id="post-filter-tag" class="archive-select" aria-label="依主題篩選">
      <option value="">全部主題</option>
    </select>
  </div>
  <div class="archive-controls__row archive-controls__row--meta">
    <div class="archive-status">
      <span id="post-filter-count">顯示 20 / {{ articles.size }} 篇文章</span>
      <button type="button" id="post-filter-reset" class="archive-reset-btn" hidden>清除篩選</button>
    </div>
  </div>
</div>

<div id="posts-list" class="entries">
  {%- for post in articles limit: 20 -%}
    {% include entry.html %}
  {%- endfor -%}
</div>

<div class="archive-more-wrap">
  <button type="button" id="post-load-more" class="archive-more-btn">顯示更多文章</button>
</div>

<script id="posts-archive-data" type="application/json">[
{%- for post in articles -%}
  {%- assign thumb = post.image.thumbnail | default: post.image | relative_url -%}
  {%- capture thumb -%}{% include imagekit-url.html url=thumb tr='w-320,h-320,fo-auto,f-auto,q-auto' %}{%- endcapture -%}
  {
    "title": {{ post.title | markdownify | strip_html | normalize_whitespace | jsonify }},
    "url": {{ post.url | relative_url | jsonify }},
    "img": {{ thumb | jsonify }},
    "date": {{ post.date | date: "%Y-%m-%d" | jsonify }},
    "dateLabel": {{ post.date | date: date_format | jsonify }},
    "year": {{ post.date | date: "%Y" | jsonify }},
    "tags": {{ post.tags | default: empty | jsonify }},
    "excerpt": {{ post.excerpt | strip_html | normalize_whitespace | truncate: 130 | jsonify }}
  }{% unless forloop.last %},{% endunless %}
{%- endfor -%}
]</script>

<script>
document.addEventListener('DOMContentLoaded', function () {
  var dataEl = document.getElementById('posts-archive-data');
  var listEl = document.getElementById('posts-list');
  var queryEl = document.getElementById('post-filter-query');
  var yearEl = document.getElementById('post-filter-year');
  var tagEl = document.getElementById('post-filter-tag');
  var countEl = document.getElementById('post-filter-count');
  var resetEl = document.getElementById('post-filter-reset');
  var moreEl = document.getElementById('post-load-more');
  if (!dataEl || !listEl) return;

  var items = [];
  try { items = JSON.parse(dataEl.textContent); } catch (e) { return; }

  var PAGE_SIZE = 20;
  var state = { query: '', year: '', tag: '', visible: PAGE_SIZE };
  var topicsBase = {{ '/topics/' | relative_url | jsonify }};
  var tagLabels = {{ site.data.tags | jsonify }};
  function tagLabel(t) { return tagLabels[t] || t; }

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

  function norm(s) { return (s || '').toLowerCase(); }

  function buildCard(it) {
    var article = document.createElement('article');
    article.className = 'entry';

    var wrap = document.createElement('div');
    wrap.className = 'entry-card';

    if (it.img) {
      var thumbWrap = document.createElement('a');
      thumbWrap.className = 'entry-card__thumb';
      thumbWrap.href = it.url;
      thumbWrap.tabIndex = -1;
      thumbWrap.setAttribute('aria-hidden', 'true');
      var img = document.createElement('img');
      img.src = it.img;
      img.alt = '';
      img.loading = 'lazy';
      thumbWrap.appendChild(img);
      wrap.appendChild(thumbWrap);
    }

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

    if (it.dateLabel) {
      var meta = document.createElement('div');
      meta.className = 'entry-meta';
      var tEl = document.createElement('time');
      tEl.className = 'entry-time';
      tEl.setAttribute('datetime', it.date);
      tEl.textContent = it.dateLabel;
      meta.appendChild(tEl);
      body.appendChild(meta);
    }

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

  function render() {
    var filtered = getFiltered();
    var shown = Math.min(state.visible, filtered.length);

    listEl.textContent = '';
    if (!filtered.length) {
      var empty = document.createElement('p');
      empty.className = 'archive-empty';
      empty.textContent = '沒有符合條件的文章，請嘗試其他關鍵字或清除篩選條件。';
      listEl.appendChild(empty);
    } else {
      var frag = document.createDocumentFragment();
      for (var i = 0; i < shown; i++) {
        frag.appendChild(buildCard(filtered[i]));
      }
      listEl.appendChild(frag);
    }

    countEl.textContent = '顯示 ' + shown + ' / ' + filtered.length + ' 篇文章';
    resetEl.hidden = !(state.query.trim() || state.year || state.tag);

    var remaining = filtered.length - shown;
    if (remaining > 0) {
      moreEl.hidden = false;
      moreEl.textContent = '顯示更多文章（還有 ' + remaining + ' 篇）';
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
  yearEl.addEventListener('change', function () { state.year = yearEl.value; state.visible = PAGE_SIZE; render(); });
  tagEl.addEventListener('change', function () { state.tag = tagEl.value; state.visible = PAGE_SIZE; render(); });
  resetEl.addEventListener('click', function () {
    state = { query: '', year: '', tag: '', visible: PAGE_SIZE };
    queryEl.value = ''; yearEl.value = ''; tagEl.value = '';
    render();
  });
  moreEl.addEventListener('click', function () { state.visible += PAGE_SIZE; render(); });

  render();
});
</script>
