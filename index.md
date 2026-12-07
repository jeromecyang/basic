---
# Feel free to add content and custom Front Matter to this file.
# To modify the layout, see https://jekyllrb.com/docs/themes/#overriding-theme-defaults

layout: home
alt_title: 旅行熱炒店：世界地理人文探索頻道
actions:
  - label: "Spotify"
    url: "https://open.spotify.com/show/4ax4pKjk6P2GvPgXvJ3n85"
  - label: "Apple Podcasts"
    url: "https://podcasts.apple.com/tw/podcast/id1518914711"
  - label: "YouTube"
    icon: youtube
    url: "https://www.youtube.com/@travelwok"
  - label: "Facebook"
    icon: facebook
    url: "https://facebook.com/travel.wok"
  - label: "Instagram"
    icon: instagram
    url: "https://instagram.com/travel.wok"
  - label: "Threads"
    icon: threads
    url: "https://www.threads.net/@travel.wok"
---

一個聊旅行的 PODCAST 節目。不只分享旅行故事，更重要的是：**在旅行中認識各地的地理、歷史、人文與社會議題**。 >> [更多關於旅行熱炒店](/about/) <<

歡迎訂閱、留言，或透過[FB](https://www.facebook.com/travel.wok)、[IG](https://www.instagram.com/travel.wok)、Email與[匿名表單](https://forms.gle/4v9Xc5PJz4geQp7K7)與我聯繫，我會親自回覆！（本節目不接業配、不幫忙打書，若有此類需求請勿聯繫，謝謝。）

<div class="archive-more-wrap">
  <a href="https://forms.gle/2kgrxzydsVNWUV268" class="archive-more-btn" target="_blank">休息之後，繼續前進：旅行熱炒店 2026/2027 年講座與聽友小聚</a>
</div>

## 地圖索引

{% include area-map.html %}

## 最新單集

<div class="entries">
  {% assign latest_episodes = site.posts | where: "layout", "episode" %}
  {% for post in latest_episodes limit:10 %}
    {% include entry.html %}
  {% endfor %}
</div>

<div class="archive-more-wrap">
  <a href="{{ '/episodes/' | relative_url }}" class="archive-more-btn">前往全部單集，尋找更多內容！</a>
</div>
