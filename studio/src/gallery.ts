// Flows to start with. Each only reads a public page. Written by studio/gallery.py, which runs each of them first.
export type Sample = { id: string; title: { en: string; tr: string }; about: { en: string; tr: string }; hosts: string[]; link: { en: string; tr: string } };
export const GALLERY: Sample[] = [
 {
  "id": "euro-rate",
  "title": {
   "en": "Euro rate",
   "tr": "Euro kuru"
  },
  "about": {
   "en": "The euro in any currency, from the European Central Bank.",
   "tr": "Euronun istediğin para birimindeki karşılığı, Avrupa Merkez Bankasından."
  },
  "hosts": [
   "www.ecb.europa.eu"
  ],
  "link": {
   "en": "https://melih-unsal.github.io/nightskill/share/#1.ZZLBTsMwDIZfJfKFDUoK11KKxNgdATutYzKtt0Zr0yhx1U2j705StgPsFDvfH-d3nCNobAgSoM62txaZIIKSXGGVYdVqTz4qEoEKpQXqgyg6a0kXh0hsbNsI9njusSHUYkaaLdbiGfVO-kpOcSje972k4kuGMgb9EhCTcZAsAXtULAxuSW5bbidXFbNxSRxfnIodI7vYtLUqDmvU5Zr2RYV6S-vg3MVBuba0oWCQ_tOKmzpWuqS9JC1DdjV9gFUElrAMVo6jKUjuIjDITDa0_1krvRM5pOm58e_OGLJZlkOe687WiZDXPiqorv1ykvutSzwGJ8Hk6TUNvrJlnpcyWt1Mc4DBu0HterL-5nsxX7yJR5H-6jJxacG_o9KmY-_-CGcY4r8jnJ1JBLTHxtRhKIv3FxiGCFjxmIchivEHDD8",
   "tr": "https://melih-unsal.github.io/nightskill/share/#1.ZVLBTtxADP2VkS9ASRN6DcuiVuJYCaH2UBFYmcTsjpJ1Rh4PWbrdb-Eb9h_CfzGzgCrYk-15z_azPWtgXBKUQEH6r4JKkEFDvhbr1PYckYuIcGBjvVJjxyfLxqGgubNil5Ybaq1pUZ6fxm03bsdoMvP9QYJD85Okpb_mB3KLftxyg5zH-t5qajkMQ071XZ5aO4wmQUrOQ3kNOKDV2GhO-bzX_vBgoep8WRR7WYVXVF-4vrP14wy5mdGqXiDPaZbm8UVizoTuSYhr-owudNkVaYxVTpyn6ODoFG4yEMImSVnvREF5koFDVZK0lNvOcmsqmEzqIKnu47_gHMl0WkFVcZCuNPmX6NXUddG80ePTPrxz3giH55eTpGt6XVVNnt0cH1UAm6gG2Q8ksfM3c_H7ypyZyStvavYlxD1adkGj-jW8g8n_eNjL_1eMGbTCpevSXX5d_YHNJgO1uovTBzBtkACbFw"
  }
 },
 {
  "id": "weather",
  "title": {
   "en": "Weather now",
   "tr": "Şu anki hava"
  },
  "about": {
   "en": "The weather in a city, from wttr.in.",
   "tr": "Bir şehirdeki hava, wttr.in sitesinden."
  },
  "hosts": [
   "wttr.in"
  ],
  "link": {
   "en": "https://melih-unsal.github.io/nightskill/share/#1.VZBBasMwEEWvImbRJI2wDd2prgPNBbIIdFG3MI0nscCWhDTGLa7vXsk1ha4GnkaP_2cCgz2BgpGQW_IgoaFw8dqxtibyc0tifRPaCBQXzV9SXL3txcjsM22y-CloXiy_JAEmF0C9Ao6oWTi8UXazbLebltkFlefrbl6WSfk9-K6qDlfre-Snh7t-s3uENwmesEmeaTGCKiQ4ZCafwr1vD6dyTVdleyWy-7pu9nUd4hyK4qM47mCOFjRhjOUUlH_rVQypjRs42idIEdL8X_6YqAT6xN51qd8z-S7Wm2cJrHlBL-txjB1h_gE",
   "tr": "https://melih-unsal.github.io/nightskill/share/#1.VZBBTsMwEEWvYs2CtjRKIrEzIRVwAfYEpKEZmlEbx7InBBRylXKa3Au7VEhdjfzn--n_GcFgS6BhIJSGHCRQk986tsKdCfoDOzX_UMOupj2rBj8wUYOIS9koz0KeTU0mDR_jK5L-llEQsh70M-CALMrijtJdJ91y0YhYr7Ps7M2KYsvy9d27Q1lu3jvXotzdXLWL1S28JOAI68gZT0TQeQIWRcjFgK_LzVNxTl-ma63S66qq11Xlw-zz_C1_XMEUKGj8EApqKP7tZQjJxvYS6CPECHFeHmA-xvLBSJ_Y2kNseG_26BCmKQFhOUnzsVdozgeC6Rc"
  }
 },
 {
  "id": "find-books",
  "title": {
   "en": "Find books",
   "tr": "Kitap ara"
  },
  "about": {
   "en": "The first five books about something, from Open Library.",
   "tr": "Bir konudaki ilk beş kitap, Open Library'den."
  },
  "hosts": [
   "openlibrary.org"
  ],
  "link": {
   "en": "https://melih-unsal.github.io/nightskill/share/#1.XZHBTsMwDIZfJfJlG5QNCXEpXXfjhAQHbsuQ0tVro6VJSNzBNPruON04sEvk_La_-I9PYFWHkMNO2_qucm4fIYMa4zZoT9pZTr23KHY6ROLzgGIsEqpyPYnoOqRW2yYTu-A68erRihddBRWOcwZFTQnuWDYX1YUmJQh9hHwN6ktpEl41OG8cuemkJfIxXyyuehYRVdi2q89lUZDzevvjTR_LcjJ7gk0GAVWdeKeRDPl9Bl4RYUgGPlrO8pBCyrXBA5rlg5QbKZlv90LCdPVWkCaD5fx2JoETfTC5mN9wVB3_16meWhfOheyjU_YIOYUeMzC608TPPcKwSTebrBcXcpmJ4q-55EZtfU888QlGNym4-vVRzgC_VedNQjUq1GjZBwxDBiOW1Wde3HknMPwC",
   "tr": "https://melih-unsal.github.io/nightskill/share/#1.XZBBTsMwEEWvYs2mLYQUCbEJaSqxQyDBvi7SpDHJKI5t7AlQlZ6F03Av7BYWZTfW__95_uzA4KCggBcyzUVtbR8gg0aFjSfHZE2UbsmL3pqxwZ4E6V7U6vtL9MToMvHolBEPVHv020mjTB7jgTghbZT0Ucmtb5PAygUoVoDvSCwctipvLdvppGN2oZjP_2XmQaHfdMvXRVmydbT5dHoMVTWZ3cA6A6-wSbzdgQzFZQYOmZVPaz93USXTCilXWr0pvbiSci1l5JteSJgun0om1qrKz2cSojB6XYj8LE719tSHI3fWH42xx4BmCwX7UWWgaSCO313Dfp1eJlUvf8lVJsq_cBWDZNzIceMdHNqk4fTW9_HO0ac-cHA6ke4Co6lHDft9BgdocqXbC_QI-x8"
  }
 },
 {
  "id": "tech-headlines",
  "title": {
   "en": "Tech headlines",
   "tr": "Teknoloji başlıkları"
  },
  "about": {
   "en": "The first ten titles of Hacker News.",
   "tr": "Hacker News'in ilk on başlığı."
  },
  "hosts": [
   "news.ycombinator.com"
  ],
  "link": {
   "en": "https://melih-unsal.github.io/nightskill/share/#1.bZC9bsMwDIRfheCQH8Sx01W1nbVT0aFblQKqzcRCZEmQ6BpBkHevZBTo0kkkiO90d3e0aiQUyNQN-4FUb7SliAX2FLugPWtn0_l9IDjrEBmYLLBmQxHcGV5Ud6UArzTHMkFRcxazeb11bvzSVrELZRrzlclHFB-oZqUZvLpQeXHsNuuB2UdRVf-B1Xr7jKcCQzKX6fuig-JQoFfMFLK_zykYAd-OScqj7hsp-91qcHMz-VX-osnKUtqOjElPCnkFiZvjW71kacvdVmKyOCp7Q8FhogKNHjUn7acDPk55tTlbXdu2LaH-BdsELVMuKXUIfx0-fgA",
   "tr": "https://melih-unsal.github.io/nightskill/share/#1.bZBBboMwEEWvYs0iJAqFdEuBbLuquuiuTiUHRmGKsZEZiqIoZ8kZuAO9V-2o3XU1M_p-f_74AkZ1CBkwVs1Dg6rWZHCAGGocKkc9kzVeflZVi0684DREZATpVlgjjur7ppd5uS1z4pGBOFgZ_yg5V7Y7klFsXeLboDL2A2TvoCZFLHp1wuRk2a6jhrkfsjT9D0yjzRMcYnA-WqAvdx_IdjH0ihldSPcxOp2JL8so5Z7qQsp6u2rsVIz9KqwogrOUpkKtffEntkLCev-aM7HGMtluJPiInTJnyNiNGIOmjth7P-7gegijCbfluSnLROS_YOmhe-elN2yN1faT_r6l1cotM1x_AA"
  }
 }
];
