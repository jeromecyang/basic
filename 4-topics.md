---
layout: page
title: 主題索引
permalink: /topics/
image: https://ik.imagekit.io/bg6mlrw7i/travelwok/banner-main.png
---

{%- assign date_format = site.date_format | default: "%Y年%-m月%-d日" -%}

<p>依照區域、歷史文化與旅行主題探索《旅行熱炒店》的所有單集與文章。點選下方任一標籤即可篩選內容：</p>

<div class="archive-controls" aria-label="主題篩選">
  <div class="archive-controls__row">
    <input type="search" id="topic-filter-input" class="archive-search-input" placeholder="篩選主題名稱（例如：台灣、中亞、前蘇聯…）" aria-label="篩選主題">
    <button type="button" id="topic-show-all" class="archive-reset-btn" hidden>顯示全部主題</button>
  </div>
  <div id="topics-cloud" class="topics-cloud" role="list" aria-label="所有主題標籤"></div>
</div>

<div id="topics-content" class="topics-content"></div>

<script id="topics-data" type="application/json">{
{%- for tag_pair in site.tags -%}
  {%- assign tag_name = tag_pair[0] -%}
  {%- assign tag_posts = tag_pair[1] -%}
  {{ tag_name | jsonify }}:[
  {%- for post in tag_posts -%}
    {
      "title": {{ post.title | markdownify | strip_html | normalize_whitespace | jsonify }},
      "url": {{ post.url | relative_url | jsonify }},
      "type": {{ post.layout | default: "post" | jsonify }},
      "date": {{ post.date | date: "%Y-%m-%d" | jsonify }},
      "dateLabel": {{ post.date | date: date_format | jsonify }},
      "duration": {{ post.duration | default: "" | jsonify }}
    }{% unless forloop.last %},{% endunless %}
  {%- endfor -%}
  ]{% unless forloop.last %},{% endunless %}
{%- endfor -%}
}</script>

<script>
document.addEventListener('DOMContentLoaded', function () {
  var dataEl = document.getElementById('topics-data');
  var cloudEl = document.getElementById('topics-cloud');
  var contentEl = document.getElementById('topics-content');
  var filterInput = document.getElementById('topic-filter-input');
  var showAllBtn = document.getElementById('topic-show-all');
  if (!dataEl || !cloudEl || !contentEl) return;

  var raw = {};
  try { raw = JSON.parse(dataEl.textContent); } catch (e) { return; }

  var TYPE_LABELS = { episode: 'PODCAST', map: 'MAP', post: 'POST' };
  var tagLabels = {{ site.data.tags | jsonify }};
  function tagLabel(name) {
    return tagLabels[name] || name;
  }
  function matchesTagQuery(name, q) {
    if (!q) return true;
    return name.toLowerCase().indexOf(q) !== -1 || tagLabel(name).toLowerCase().indexOf(q) !== -1;
  }
  var tagNames = Object.keys(raw).sort(function (a, b) {
    return raw[b].length - raw[a].length || tagLabel(a).localeCompare(tagLabel(b), 'zh-Hant-TW');
  });

  var selectedTag = '';

  function getHashTag() {
    if (!window.location.hash || window.location.hash.length < 2) return '';
    try {
      var decoded = decodeURIComponent(window.location.hash.slice(1));
      if (raw[decoded]) return decoded;
      // Case-insensitive English key or zh-TW display label fallback
      var lower = decoded.toLowerCase();
      for (var i = 0; i < tagNames.length; i++) {
        if (tagNames[i].toLowerCase() === lower || tagLabel(tagNames[i]).toLowerCase() === lower) {
          return tagNames[i];
        }
      }
    } catch (e) {}
    return '';
  }

  function renderCloud() {
    var q = (filterInput.value || '').trim().toLowerCase();
    cloudEl.textContent = '';
    var frag = document.createDocumentFragment();
    tagNames.forEach(function (name) {
      if (!matchesTagQuery(name, q)) return;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'filter-chip' + (selectedTag === name ? ' is-active' : '');
      btn.setAttribute('data-topic', name);
      btn.textContent = '#' + tagLabel(name) + ' (' + raw[name].length + ')';
      frag.appendChild(btn);
    });
    cloudEl.appendChild(frag);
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

  function renderContent() {
    contentEl.textContent = '';
    showAllBtn.hidden = !selectedTag;

    var frag = document.createDocumentFragment();
    if (selectedTag && raw[selectedTag]) {
      frag.appendChild(buildTopicSection(selectedTag, raw[selectedTag]));
    } else {
      var q = (filterInput.value || '').trim().toLowerCase();
      var visibleTags = tagNames.filter(function (n) {
        return matchesTagQuery(n, q);
      });
      if (!visibleTags.length) {
        var empty = document.createElement('p');
        empty.className = 'archive-empty';
        empty.textContent = '找不到符合的主題標籤。';
        frag.appendChild(empty);
      } else {
        visibleTags.forEach(function (name) {
          frag.appendChild(buildTopicSection(name, raw[name]));
        });
      }
    }
    contentEl.appendChild(frag);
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
    renderCloud();
    renderContent();
  }

  cloudEl.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-topic]');
    if (!btn) return;
    selectTag(btn.getAttribute('data-topic'), true);
  });

  showAllBtn.addEventListener('click', function () {
    selectedTag = '';
    history.replaceState(null, '', window.location.pathname);
    renderCloud();
    renderContent();
  });

  filterInput.addEventListener('input', function () {
    selectedTag = '';
    renderCloud();
    renderContent();
  });

  window.addEventListener('hashchange', function () {
    selectedTag = getHashTag();
    renderCloud();
    renderContent();
  });

  selectedTag = getHashTag();
  renderCloud();
  renderContent();
});
</script>
