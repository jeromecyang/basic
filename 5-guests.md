---
layout: page
title: 來賓
permalink: /guests/
image: https://ik.imagekit.io/bg6mlrw7i/travelwok/banner-main.png
---

<p>感謝曾經來到《旅行熱炒店》分享故事與專業見解的所有來賓（共 {{ site.guests.size }} 位）。點選任一來賓卡片可閱讀簡介並瀏覽所有參與單集：</p>

<div class="archive-controls" aria-label="來賓篩選工具">
  <div class="archive-controls__row">
    <input type="search" id="guest-filter-query" class="archive-search-input" placeholder="搜尋來賓姓名、頭銜或簡介關鍵字…" aria-label="搜尋來賓">
    <select id="guest-sort" class="archive-select" aria-label="排序方式">
      <option value="recent">依最新參與日期</option>
      <option value="count">依參與集數</option>
      <option value="name">依名稱排序</option>
    </select>
  </div>
  <div class="archive-controls__row archive-controls__row--meta">
    <div class="archive-status">
      <span id="guest-filter-count">共 {{ site.guests.size }} 位來賓</span>
    </div>
  </div>
</div>

<div id="guest-grid" class="guest-grid"></div>

<script id="guests-directory-data" type="application/json">[
{%- for guest in site.guests -%}
  {%- assign ep_count = 0 -%}
  {%- assign latest_date = "" -%}
  {%- for post in site.posts -%}
    {%- if post.guests contains guest.slug -%}
      {%- assign ep_count = ep_count | plus: 1 -%}
      {%- if latest_date == "" -%}
        {%- assign latest_date = post.date | date: "%Y-%m-%d" -%}
      {%- endif -%}
    {%- endif -%}
  {%- endfor -%}
  {
    "title": {{ guest.title | default: guest.slug | strip_html | normalize_whitespace | jsonify }},
    "subtitle": {{ guest.subtitle | default: "" | strip_html | normalize_whitespace | jsonify }},
    "url": {{ guest.url | relative_url | jsonify }},
    "img": {{ guest.image | default: "" | jsonify }},
    "bio": {{ guest.content | strip_html | normalize_whitespace | truncate: 90 | jsonify }},
    "count": {{ ep_count }},
    "latest": {{ latest_date | jsonify }}
  }{% unless forloop.last %},{% endunless %}
{%- endfor -%}
]</script>

<script>
document.addEventListener('DOMContentLoaded', function () {
  var dataEl = document.getElementById('guests-directory-data');
  var gridEl = document.getElementById('guest-grid');
  var queryEl = document.getElementById('guest-filter-query');
  var sortEl = document.getElementById('guest-sort');
  var countEl = document.getElementById('guest-filter-count');
  if (!dataEl || !gridEl) return;

  var items = [];
  try { items = JSON.parse(dataEl.textContent); } catch (e) { return; }

  function norm(s) { return (s || '').toLowerCase(); }

  function buildCard(g) {
    var a = document.createElement('a');
    a.className = 'guest-card';
    a.href = g.url;

    var avatar = document.createElement('div');
    avatar.className = 'guest-card__avatar';
    if (g.img) {
      var img = document.createElement('img');
      img.src = g.img;
      img.alt = g.title;
      img.loading = 'lazy';
      avatar.appendChild(img);
    } else {
      var fb = document.createElement('span');
      fb.className = 'guest-avatar-fallback';
      fb.setAttribute('aria-hidden', 'true');
      fb.textContent = (g.title || '?').slice(0, 1);
      avatar.appendChild(fb);
    }

    var body = document.createElement('div');
    body.className = 'guest-card__body';

    var top = document.createElement('div');
    top.className = 'guest-card__top';

    var name = document.createElement('h3');
    name.className = 'guest-card__name';
    name.textContent = g.title;
    top.appendChild(name);

    if (g.count > 0) {
      var badge = document.createElement('span');
      badge.className = 'guest-card__count';
      badge.textContent = g.count + ' 集';
      top.appendChild(badge);
    }
    body.appendChild(top);

    if (g.subtitle) {
      var sub = document.createElement('p');
      sub.className = 'guest-card__subtitle';
      sub.textContent = g.subtitle;
      body.appendChild(sub);
    }

    if (g.bio) {
      var bio = document.createElement('p');
      bio.className = 'guest-card__bio';
      bio.textContent = g.bio;
      body.appendChild(bio);
    }

    a.appendChild(avatar);
    a.appendChild(body);
    return a;
  }

  function render() {
    var terms = norm(queryEl.value).trim().split(/\s+/).filter(Boolean);
    var mode = sortEl.value;

    var filtered = items.filter(function (g) {
      if (!terms.length) return true;
      var hay = norm(g.title + ' ' + g.subtitle + ' ' + g.bio);
      for (var i = 0; i < terms.length; i++) {
        if (hay.indexOf(terms[i]) === -1) return false;
      }
      return true;
    });

    filtered.sort(function (a, b) {
      if (mode === 'count') {
        return (b.count - a.count) || (b.latest || '').localeCompare(a.latest || '') || a.title.localeCompare(b.title);
      }
      if (mode === 'name') {
        return a.title.localeCompare(b.title, 'zh-Hant');
      }
      return (b.latest || '').localeCompare(a.latest || '') || (b.count - a.count);
    });

    gridEl.textContent = '';
    if (!filtered.length) {
      var empty = document.createElement('p');
      empty.className = 'archive-empty';
      empty.textContent = '找不到符合條件的來賓。';
      gridEl.appendChild(empty);
    } else {
      var frag = document.createDocumentFragment();
      filtered.forEach(function (g) { frag.appendChild(buildCard(g)); });
      gridEl.appendChild(frag);
    }
    countEl.textContent = '顯示 ' + filtered.length + ' / ' + items.length + ' 位來賓';
  }

  var timer;
  queryEl.addEventListener('input', function () {
    clearTimeout(timer);
    timer = setTimeout(render, 120);
  });
  sortEl.addEventListener('change', render);

  render();
});
</script>
