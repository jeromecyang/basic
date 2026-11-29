---
layout: page
title: 主題索引
permalink: /topics/
image: https://ik.imagekit.io/bg6mlrw7i/travelwok/banner-main.png
---

{%- assign date_format = site.date_format | default: "%Y年%-m月%-d日" -%}
{%- assign loc_map = site.data.locations -%}

<p>依照區域、歷史文化與旅行主題探索《旅行熱炒店》的所有單集、文章與地圖。點選下方任一標籤或輸入關鍵字，即可篩選主題與內容：</p>

<div class="archive-controls" aria-label="主題與內容篩選">
  <div class="archive-controls__row">
    <input type="search" id="topic-filter-input" class="archive-search-input" placeholder="篩選主題標籤，或搜尋單集、文章、地圖內容（例如：台灣、馬雅、冰河…）" aria-label="篩選主題或搜尋內容">
    <button type="button" id="topic-show-all" class="archive-reset-btn" hidden>顯示全部主題</button>
  </div>
  <div id="topics-search-status" class="archive-status" hidden></div>
  <div id="topics-cloud" class="topics-cloud" role="list" aria-label="所有主題標籤"></div>
</div>

<div id="topics-content" class="topics-content"></div>

<script id="topics-data" type="application/json">{
  "posts": [
{%- assign first_post = true -%}
{%- for post in site.posts -%}
  {%- if post.tags and post.tags.size > 0 -%}
    {%- unless first_post -%},{%- endunless -%}
    {%- assign first_post = false -%}
    {%- capture search_extra -%}
      {%- if post.locations -%}
        {%- for loc_id in post.locations -%}
          {%- assign loc_obj = loc_map | where: "location", loc_id | first -%}
          {%- if loc_obj -%}{{ loc_obj.zh-tw }} {{ loc_obj.en }} {% endif -%}
        {%- endfor -%}
      {%- endif -%}
      {%- if post.guests -%}
        {%- for g_slug in post.guests -%}
          {%- assign g_obj = site.guests | where: "slug", g_slug | first -%}
          {%- if g_obj -%}{{ g_obj.title }} {{ g_obj.subtitle }} {% endif -%}
        {%- endfor -%}
      {%- endif -%}
      {%- if post.timeline -%}
        {%- for pt in post.timeline -%}{{ pt.text }} {% endfor -%}
      {%- endif -%}
      {{ post.excerpt | default: post.content | strip_html | normalize_whitespace | truncate: 240 }}
    {%- endcapture -%}
    {
      "title": {{ post.title | markdownify | strip_html | normalize_whitespace | jsonify }},
      "url": {{ post.url | relative_url | jsonify }},
      "type": {{ post.layout | default: "post" | jsonify }},
      "date": {{ post.date | date: "%Y-%m-%d" | jsonify }},
      "dateLabel": {{ post.date | date: date_format | jsonify }},
      "duration": {{ post.duration | default: "" | jsonify }},
      "tags": {{ post.tags | jsonify }},
      "search": {{ search_extra | strip_html | normalize_whitespace | jsonify }}
    }
  {%- endif -%}
{%- endfor -%}
  ]
}</script>

<script>
document.addEventListener('DOMContentLoaded', function () {
  var dataEl = document.getElementById('topics-data');
  var cloudEl = document.getElementById('topics-cloud');
  var contentEl = document.getElementById('topics-content');
  var statusEl = document.getElementById('topics-search-status');
  var filterInput = document.getElementById('topic-filter-input');
  var showAllBtn = document.getElementById('topic-show-all');
  if (!dataEl || !cloudEl || !contentEl) return;

  var payload = {};
  try { payload = JSON.parse(dataEl.textContent); } catch (e) { return; }
  var allPosts = payload.posts || [];

  var TYPE_LABELS = { episode: 'PODCAST', map: 'MAP', post: 'POST' };
  var tagLabels = {{ site.data.tags | jsonify }};
  function tagLabel(name) {
    return tagLabels[name] || name;
  }
  function norm(str) {
    if (!str) return '';
    return str.normalize ? str.normalize('NFKC').toLowerCase() : str.toLowerCase();
  }

  // Build normalized search haystack per post and group posts by tag
  var raw = {};
  allPosts.forEach(function (post) {
    var tagSearch = (post.tags || []).map(function (t) {
      return t + ' ' + tagLabel(t);
    }).join(' ');
    post._hay = norm(post.title + ' ' + tagSearch + ' ' + (post.search || ''));
    (post.tags || []).forEach(function (t) {
      if (!raw[t]) raw[t] = [];
      raw[t].push(post);
    });
  });

  var tagNames = Object.keys(raw).sort(function (a, b) {
    return raw[b].length - raw[a].length || tagLabel(a).localeCompare(tagLabel(b), 'zh-Hant-TW');
  });

  var selectedTag = '';

  function getTerms() {
    return norm(filterInput.value).trim().split(/\s+/).filter(Boolean);
  }

  function tagNameMatchesTerms(name, terms) {
    if (!terms.length) return true;
    var hay = norm(name + ' ' + tagLabel(name));
    for (var i = 0; i < terms.length; i++) {
      if (hay.indexOf(terms[i]) === -1) return false;
    }
    return true;
  }

  function postMatchesTerms(post, terms) {
    for (var i = 0; i < terms.length; i++) {
      if (post._hay.indexOf(terms[i]) === -1) return false;
    }
    return true;
  }

  function getFilteredTagMap(terms) {
    var result = {};
    tagNames.forEach(function (name) {
      var posts = raw[name];
      if (!terms.length) {
        result[name] = posts;
      } else if (tagNameMatchesTerms(name, terms)) {
        result[name] = posts;
      } else {
        var matched = posts.filter(function (p) { return postMatchesTerms(p, terms); });
        if (matched.length) result[name] = matched;
      }
    });
    return result;
  }

  function getHashTag() {
    if (!window.location.hash || window.location.hash.length < 2) return '';
    try {
      var decoded = decodeURIComponent(window.location.hash.slice(1));
      if (raw[decoded]) return decoded;
      var lower = norm(decoded);
      for (var i = 0; i < tagNames.length; i++) {
        if (norm(tagNames[i]) === lower || norm(tagLabel(tagNames[i])) === lower) {
          return tagNames[i];
        }
      }
    } catch (e) {}
    return '';
  }

  function buildTopicSection(name, posts) {
    var sec = document.createElement('section');
    sec.className = 'topic-section';

    var h2 = document.createElement('h2');
    h2.className = 'topic-section__title';
    h2.textContent = '#' + tagLabel(name);
    var countBadge = document.createElement('span');
    countBadge.className = 'topic-section__count';
    countBadge.textContent = posts.length + ' 篇';
    h2.appendChild(countBadge);
    sec.appendChild(h2);

    var ul = document.createElement('ul');
    ul.className = 'topic-item-list';

    posts.forEach(function (item) {
      var li = document.createElement('li');
      li.className = 'topic-item';

      var badge = document.createElement('span');
      var typeKey = TYPE_LABELS[item.type] ? item.type : 'post';
      badge.className = 'search-badge search-badge--' + typeKey;
      badge.textContent = TYPE_LABELS[typeKey];
      li.appendChild(badge);

      var link = document.createElement('a');
      link.className = 'topic-item__link';
      link.href = item.url;
      link.textContent = item.title;
      li.appendChild(link);

      var meta = document.createElement('span');
      meta.className = 'topic-item__meta';
      meta.textContent = item.duration ? (item.dateLabel + ' · ' + item.duration) : item.dateLabel;
      li.appendChild(meta);

      ul.appendChild(li);
    });

    sec.appendChild(ul);
    return sec;
  }

  function render() {
    var terms = getTerms();
    var filteredMap = getFilteredTagMap(terms);

    // If a selected tag has no matches for the current query, clear selection so matches show
    if (selectedTag && !filteredMap[selectedTag]) {
      selectedTag = '';
      history.replaceState(null, '', window.location.pathname);
    }

    // Order visible tags: exact/name matches first when searching, then by matched count desc
    var visibleTags = Object.keys(filteredMap).sort(function (a, b) {
      if (terms.length) {
        var aNameHit = tagNameMatchesTerms(a, terms) ? 1 : 0;
        var bNameHit = tagNameMatchesTerms(b, terms) ? 1 : 0;
        if (bNameHit !== aNameHit) return bNameHit - aNameHit;
      }
      return filteredMap[b].length - filteredMap[a].length || tagLabel(a).localeCompare(tagLabel(b), 'zh-Hant-TW');
    });

    // Render tag cloud
    cloudEl.textContent = '';
    var cloudFrag = document.createDocumentFragment();
    visibleTags.forEach(function (name) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'filter-chip' + (selectedTag === name ? ' is-active' : '');
      btn.setAttribute('data-topic', name);
      btn.textContent = '#' + tagLabel(name) + ' (' + filteredMap[name].length + ')';
      cloudFrag.appendChild(btn);
    });
    cloudEl.appendChild(cloudFrag);

    // Update reset button & search status
    if (selectedTag) {
      showAllBtn.hidden = false;
      showAllBtn.textContent = '顯示全部主題';
    } else if (terms.length) {
      showAllBtn.hidden = false;
      showAllBtn.textContent = '清除搜尋';
    } else {
      showAllBtn.hidden = true;
    }

    if (statusEl) {
      if (terms.length) {
        var seenUrls = {};
        var displayTags = selectedTag ? [selectedTag] : visibleTags;
        displayTags.forEach(function (t) {
          filteredMap[t].forEach(function (p) { seenUrls[p.url] = true; });
        });
        var uniqueCount = Object.keys(seenUrls).length;
        statusEl.hidden = false;
        statusEl.textContent = selectedTag
          ? ('在 #' + tagLabel(selectedTag) + ' 中找到 ' + uniqueCount + ' 篇符合內容')
          : ('共找到 ' + uniqueCount + ' 篇符合內容，分佈於 ' + visibleTags.length + ' 個主題');
      } else {
        statusEl.hidden = true;
        statusEl.textContent = '';
      }
    }

    // Render sections
    contentEl.textContent = '';
    var contentFrag = document.createDocumentFragment();
    if (selectedTag && filteredMap[selectedTag]) {
      contentFrag.appendChild(buildTopicSection(selectedTag, filteredMap[selectedTag]));
    } else if (!visibleTags.length) {
      var empty = document.createElement('p');
      empty.className = 'archive-empty';
      empty.textContent = '找不到符合的主題或內容，請嘗試其他關鍵字。';
      contentFrag.appendChild(empty);
    } else {
      visibleTags.forEach(function (name) {
        contentFrag.appendChild(buildTopicSection(name, filteredMap[name]));
      });
    }
    contentEl.appendChild(contentFrag);
  }

  function selectTag(name, updateHash) {
    selectedTag = selectedTag === name ? '' : name;
    if (updateHash) {
      if (selectedTag) {
        history.replaceState(null, '', '#' + encodeURIComponent(selectedTag));
      } else {
        history.replaceState(null, '', window.location.pathname);
      }
    }
    render();
  }

  cloudEl.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-topic]');
    if (!btn) return;
    selectTag(btn.getAttribute('data-topic'), true);
  });

  showAllBtn.addEventListener('click', function () {
    if (selectedTag) {
      selectedTag = '';
      history.replaceState(null, '', window.location.pathname);
    } else {
      filterInput.value = '';
    }
    render();
  });

  var timer;
  filterInput.addEventListener('input', function () {
    clearTimeout(timer);
    timer = setTimeout(render, 120);
  });

  window.addEventListener('hashchange', function () {
    selectedTag = getHashTag();
    render();
  });

  selectedTag = getHashTag();
  render();
});
</script>
