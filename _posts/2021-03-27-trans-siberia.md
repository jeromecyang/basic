---
date: 2021-03-27
title: 我在火車上待了128小時：橫貫歐亞大陸旅行
image: https://ik.imagekit.io/bg6mlrw7i/travelwok/map-trans-siberia.png
layout: map
permalink: map/trans-siberia
tags:
- Eastern Europe
- Central Asia
- Soviet
- Grand Trip
- Rail
---

![](https://ik.imagekit.io/bg6mlrw7i/travelwok/map-trans-siberia.png)

EP44裡分享的西伯利亞鐵路旅行，事實上是我2018年橫貫歐亞大陸旅行的其中一部份；加上解鎖地球EP60與EP61分享的中亞段、以及還未分享過的中國段，就是這趟旅程的全貌。因此既然要配合節目內容畫地圖，那就乾脆全程都畫出來好了～

為什麼看似簡單的一張圖，卻被我拖了整整快三年才出來呢？問題出在「投影法」。

現在由於網路地圖的普及，一般人只要在Google Maps或MyMaps上面拉一拉、三兩下一張圖就出來了！然而，因為網路地圖通常是使用「麥卡托投影」，它的天生缺點是高緯度地區會被嚴重放大；小範圍的地圖基本上還OK，但像西伯利亞鐵路這種大範圍、緯度又高的就很不適合了！因此改用其他投影法是絕對必要的。

只是，離開GIS公司之後我手邊就一直沒有能夠調整投影法的製圖工具，一直到最近為了節目的其他地圖，終於下定決心在電腦上裝了QGIS（不好意思老東家Esri，我背叛你們了，誰叫你們不支援Mac XD），也解決了製作這張圖最關鍵的問題。

因此，聽完節目的大家，不妨利用這張圖來複習一下節目中所介紹的地方，並且對其地理位置有個概念吧！

🛠️ 本圖製作的技術細節——

- 投影法為「蘭伯特正形圓錐投影」（Lambert conformal conic projection），參數： Standard parallels: 15°N, 65°N; False origin: 60°E, 30°N

- 旅行路線是我自己在ArcGIS Online裡面套疊Open Street Map的鐵路圖層，手動拉出向量資料。

- 底圖為ArcGIS Online上的National Geographic Style Base Map，直接使用在QGIS裡與向量資料套疊。

- 圖上地名及其他標記為出圖後在Canva內加工而成。

📓 附註：

- 「128個小時」僅計算從滿洲里到赫爾辛基（俄羅斯段）的部分，若加上烏茲別克以及中國段，在火車上的總時間近200小時。

- 為什麼要這樣繞一大圈？因為絲路和西伯利亞鐵路都想走，乾脆就把它們串起來。最後到6月才去俄羅斯的原因，是為了配合2018年世界盃足球賽期間，購買門票者可以免簽入境俄羅斯（據說那年有一堆背包客都利用這個方法入境俄羅斯）。