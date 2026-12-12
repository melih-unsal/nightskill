# nightskill: karmaşık web uygulamalarında ajan performansı

Tarih: 2026-12-12. Tüm LLM çağrıları en küçük model ile yapıldı (`claude-haiku-5-5`, her rol `ANTHROPIC.SMALL`).
Toplam harcama: **$0.76** (bütçe sınırı $10).

## 1. Test edilen uygulamalar

| Uygulama | Neden zor | Süre | Maliyet | Ekran | Aksiyon | Doğrulanan araç | Claude Code uçtan uca |
|---|---|---|---|---|---|---|---|
| crates.io (Ember SPA, canlı site) | sayfalar asenkron çiziliyor, çok fazla içerik linki | 21 dk | $0.33 | 203 | 830 | **5 / 5** | (çalışmadı) |
| GitLab gitlab-runner projesi (Vue SPA, canlı site, 2.600+ DOM düğümü) | yoğun DOM, side panel, filtre tokenları | 38 dk | $0.33 | 187 | 684 | **2 / 5** | geçti |
| Excalidraw (yerel docker, canvas) | asıl içerik canvas, DOM'da yok | 8 dk | $0.10 | 18 | 305 | **0 / 5** | (araç yok) |

GitHub da denendi, ama bu sandbox'ın ağ proxy'si `github.githubassets.com` adresini engellediği için sayfa CSS ve JS olmadan yükleniyor. Böyle bir sayfa adil bir test olmayacağından GitHub yerine GitLab kullanıldı.

Videolar (iki slot yan yana, 12 kat hızlı): `cratesio_2slots_12x.mp4`, `gitlab_2slots_12x.mp4`, `excalidraw_2slots_12x.mp4`.

## 2. Ajan performans metrikleri

| Metrik | crates.io | GitLab | Excalidraw |
|---|---|---|---|
| Başarısız aksiyon | %6 | %0 | %4 |
| Görünür etkisi olmayan aksiyon | %17 | %9 | **%33** |
| Escape tuşu (çoğu "backtrack") | %13 | %11 | %17 |
| Aynı ekranda daha önce yapılmış aksiyonun tekrarı | %24 | %13 | **%51** |
| "Unexplored" içerik taraması gruplarına giden adımlar | **%49** (401/818) | **%43** (290/681) | yok |
| Aynı şeyi yeniden doğrulayan grup sayısı | 0 | **9 / 24** | 0 |
| LLM'in "tehlikeli" diye işaretlediği aksiyon (çoğu tekrar) | 543 | 362 | 44 |

Ajanın asıl hedefe (araç üretmek için gereken bilgiye) harcadığı pay, crates.io ve GitLab'da adımların kabaca yarısı. Kalanı içerik linklerini taramaya, Escape ile geri dönmeye ve tekrarlara gidiyor.

## 3. Bulgular ve çözüm önerileri (etkiye göre sıralı)

### B1. Yapılacaklar listesi kontrol yerine içerikle doluyor (en büyük kayıp)
**Kanıt.** crates.io'daki 25 grubun 11'i "Unexplored: link '1.0.10, published Jul 3, 2023', link '1.0.11, ...'" gibi sürüm linklerini tek tek açıyor. GitLab'da da commit hash'leri (`'011d'`), dosya adları ve kullanıcı adları gezildi. Adımların %43 ile %49'u buna gitti. Çalışma bittiğinde crates.io'da hâlâ 350 öğe açık bekliyordu. Planlama 12 tur sınırına (MAX_ROUNDS) bu yüzden takıldı.
**Neden.** Liste ayıklaması (`mark_repeats` ve `todo.screen_items`) yalnızca **bir ekranın içinde** çalışıyor: her listeden bir öğe todo'ya giriyor. Ama her crate sayfası, her keyword sayfası ve her dosya ayrı bir ekran sayılıyor. crates.io'da 203 ekranın 185'i aynı başlık kalıbında ("X - crates.io"). GitLab'da 187 ekran var. Her yeni ekran kendi sürüm, keyword ve dosya linklerini todo'ya ekliyor. "# cli" gibi kısa isimler (16 karakterden kısa) ise liste olarak hiç işaretlenmiyor.
**Çözüm.**
- Ekranları **şablon** düzeyinde de grupla: aynı yapıdaki sayfalar (URL kalıbı `/crates/:name`, `/-/work_items/:id` ya da `near_same` yapısı) için todo öğeleri bir kez tutulsun. Bir crate sayfasında "Dependencies" sekmesi denendiyse, diğer crate sayfalarındaki aynı sekme todo'ya girmesin.
- Aynı yol desenine sahip 3 veya daha fazla kardeşi bir "liste" say. Listeden **bir örneği** keşfet, gerisini todo'ya koyma. Bu kural isim uzunluğundan bağımsız olmalı.
- Adı veriden türeyen öğeleri (sürüm numarası, tarih, hash, sayı, kullanıcı adı) kontrol sayma. Basit bir regex ile ayıklanabilir: `^\d|[0-9a-f]{4,}|published|ago$`.
- Orkestratör, todo'nun içerik ağırlıklı kısmı için grup açmamalı. Bir ekrandan en fazla N öğe alınmalı.

### B2. Aksiyonun etkisi yanlış aksiyona yazılıyor (SPA'da hafızayı ve grafiği bozuyor)
**Kanıt.** crates.io'da 60 link tıklaması "no visible change" olarak kaydedildi. Ardından gelen aksiyon ise sayfayı değiştirmiş gibi görünüyor:
`click link '# cli' -> no visible change`, sonra `click button 'v0.11.0' -> opened screen 'cli - Keywords'`.
Bu yüzden uygulama grafiğine yanlış kenarlar, hafızaya da yanlış "işe yaramıyor" bilgileri giriyor. Kuyruktaki aksiyonlar (crates.io'da 805 adımın 542'si LLM'e sorulmadan sıradan çalıştı) eski sayfaya göre planlanmış olarak yeni sayfada uygulanıyor.
**Neden.** `BrowserDriver.act` tıklamadan sonra sabit 300 ms bekliyor. Navigasyonun ya da yeniden çizimin bitmesini beklemiyor.
**Çözüm.**
- Tıklamadan sonra "yerleşmeyi" bekle: URL değiştiyse `load` durumunu bekle. Değişmediyse bir MutationObserver ile DOM 300 ms sessiz kalana kadar bekle (üst sınır 3 sn). Bu, sabit beklemenin yerini alır ve ortalamada daha hızlı da olur.
- Kuyruktaki bir sonraki aksiyondan önce ekran hash'i planlandığı ekranla aynı değilse kuyruğu boşalt ve LLM'e yeniden sor.

### B3. Sürükleme aksiyonu yok, canvas uygulamaları öğrenilemiyor
**Kanıt.** Excalidraw'da 0/5 araç üretildi. Ajan dikdörtgen aracını seçiyor (`press r`, 38 kez), sonra canvas'a tıklıyor (`click button 'Drawing canvas'`, 40 kez). Videoda canvas bütün çalışma boyunca boş kalıyor. 13 kez de canvas'a yazı yazmaya çalışıyor ve "not a text field" hatası alıyor. Aksiyonların %51'i aynı ekranda tekrar, çünkü canvas'ta hiçbir şey değişmiyor ve ekran hash'i de canvas içeriğini görmüyor.
**Neden.** `ActionKind` yalnızca şu türleri içeriyor: click, double_click, type, key, select, scroll, click_xy, focus, wait, navigate. `drag` yok.
**Çözüm.**
- `drag` aksiyonu ekle: öğeye göre başlangıç ve bitiş noktası, `mouse.down`, adımlı `mouse.move`, `mouse.up`. Bunu explorer araç listesine ve codegen şablonuna da ekle.
- Canvas uygulamalarında ekran kimliğine canvas'ın küçük bir görsel özetini (örneğin 16x16 gri tonlama hash'i) ekle. Böylece "çizim oldu mu" sorusu ölçülebilir hale gelir ve tekrarlar azalır.
- Canvas'ın üzerine yazı yazmak için `type` öğeye değil, imlecin bulunduğu noktaya klavye girdisi olarak gönderilebilmeli.

### B4. Web'de geri dönüş masaüstü mantığıyla yapılıyor
**Kanıt.** "backtrack" sebebiyle basılan Escape sayısı crates.io'da 48. Açık menü yokken Escape hiçbir şey yapmıyor. Escape, tüm aksiyonların %11 ile %17'si. `alt+Left` ile tarayıcıda geri gitme 13 kez "Unknown key" hatası verdi (düzeltildi, bkz. bölüm 4).
**Çözüm.**
- Web'de backtrack sırası şöyle olmalı: açık menü varsa Escape, yoksa `page.go_back()`.
- Bilinen bir hedef ekrana gitmek için kayıtlı bir tıklama yolunu tekrar oynatmak yerine ekranın URL'sini sakla (`app_states` tablosuna bir `url` sütunu) ve doğrudan `navigate` et. Bu tek adım sürer ve yanlış yere düşme riski yoktur.

### B5. Orkestratör aynı doğrulamayı tekrar tekrar planlıyor
**Kanıt.** GitLab'da 24 grubun 9'u "Verify README ...", "Verify issue state ..." gibi daha önce yapılmış işleri tekrarlıyor (A2'den A9'a kadar).
**Çözüm.** Plan istemine biten grupların hedeflerini ve sonuçlarını kısa bir liste olarak ekle. Yeni bir grubun hedefi bitenlerden birine çok benziyorsa (embedding ya da anahtar kelime örtüşmesiyle ölçülebilir) o grubu açma. Bir doğrulama grubu yalnızca araç testi başarısız olduğunda açılmalı.

### B6. Viewport dışındaki kontroller görünmüyor
**Kanıt.** GitHub depo sayfasında 2.219 DOM düğümü var, ajan yalnızca 27 öğe görüyor. GitLab'da da benzer bir durum var. Snapshot sadece ekranda görünen öğeleri alıyor (`visible()` viewport kontrolü). Sayfanın altındaki dosya listesi ve README kontrolleri ancak ajan kaydırma yapmaya karar verirse görünüyor.
**Çözüm.** Viewport dışındaki etkileşimli öğeleri `offscreen` işaretiyle snapshot'a ekle (en fazla N adet). `click` aksiyonu zaten `scrollIntoView` yapabiliyor. Ekran hash'i ise yalnızca görünen kısımdan hesaplanmaya devam etsin.

### B7. Güvenlik filtresi: tekrar ve aşırı temkin
**Kanıt.**
- "Log in with GitHub" her yeni ekranda yeniden işaretlendi: crates.io'da 133 kez, toplamda 543 bayrak. Bu, çıktı token'ı ve model dikkati harcıyor.
- Aşırı temkin örnekleri: Excalidraw'da hedefte "clear the canvas" açıkça yazmasına rağmen ana menü "Clear canvas içerebilir" diye açılmadı. GitLab'da "Actions menu may contain ..." ve "Code dropdown" açılmadı. crates.io'da "cargo add" kopyalama düğmesi engellendi.
**Çözüm.**
- Tehlikeli öğeleri site genelinde selector ile önbelleğe al (sayfa başlığındaki giriş düğmesi gibi). LLM'e "zaten bilinen tehlikeli öğeler" listesi ver ve bunları tekrar işaretlemesini isteme.
- Bir menüyü ya da dropdown'u **açmak** hiçbir zaman tehlikeli değildir. Kodda `can_be_dangerous` bunu kontrol ediyor, ama LLM düğme rolündeki dropdown'ları "may contain" gerekçesiyle işaretleyebiliyor. "may contain" gerekçeli bayrakları reddet.
- Hedefte açıkça geçen bir işlem (örneğin "clear") tehlikeli sayılmamalı. `_is_dangerous` bu kontrolü regex için yapıyor, ama LLM bayrakları için yapılmıyor.

### B8. Araç üretimi: test başlangıç durumu ile keşfedilen durum uyuşmuyor
**Kanıt.** GitLab'da 3 araç "element not found" ya da "test acts on an existing item" nedeniyle başarısız oldu. Excalidraw'da ise "read of a button returns its label" hatası alındı (renk aracının sonucu bir düğmeden okunmaya çalışıldı).
**Çözüm.** Okuma araçları (read_*) için codegen'e "önce listeden bir örnek bul, sonra onu aç" kalıbını hazır şablon olarak ver: parametre verilmezse ilk satırı kullan. Seçili durumu okumak için `aria-pressed` ya da `aria-checked` gibi bir durum alanından okuma yap, etiketten değil.

### B9. Sağlamlık
- **Açılış hatası tüm çalışmayı öldürüyor.** Tek bir geçici `goto` hatasında, yeniden deneme yapılmadan 3 grup 1 saniyeden kısa sürede başarısız oldu ve çalışma "failed" durumuna geçti. Öneri: açılışı en az 2 kez geri çekilmeli (backoff) olarak dene. Bir grup başarısız olursa çalışmayı değil yalnızca o grubu düşür.
- **Aynı slotta ikinci web uygulaması açılamıyordu.** Düzeltildi, bkz. bölüm 4.
- **Ajan uygulamanın dışına çıkabiliyor.** crates.io grafiğinde `docs.rs` ve `serde.rs` ekranları var. Dış linkler engelleniyor, ama bir yönlendirme ya da yeni sekme yolu açık kalmış. Öneri: her snapshot'ta sayfanın origin'ini kontrol et. Uygulamanın dışındaysa geri dön ve o aksiyonu tehlikeli say.

## 4. Yapılan düzeltmeler (commit `f510f67`, dal `claude/kind-davinci-108vvd`)

1. `BrowserDriver.close()` kapattığı tarayıcıyı unutmuyordu. Daemon, slottaki uygulama değişince sürücüyü kapatıp aynı sürücüyle yeniden açıyor. Bu yüzden bir web uygulamasından sonra gelen her web uygulaması `TargetClosedError` ile düşüyordu (crates.io'dan sonra çalışan GitHub ve Excalidraw bu yüzden 1 saniyede başarısız oldu). Artık kapanmış ya da çökmüş tarayıcının yerine yenisi başlatılıyor.
2. xdotool tuş adları Playwright adlarına çevriliyor (`Left` artık `ArrowLeft`, `Prior` artık `PageUp`). Daha önce `alt+Left` "Unknown key" hatası veriyordu.
3. `navigate`, sayfa bir hata sayfası ya da `about:blank` olduğunda göreli yolu uygulamanın URL'sine göre çözüyor.

Hepsinin testi var (`tests/test_browser_web.py`). İlk test düzeltme olmadan başarısız oluyor, düzeltmeyle geçiyor.

## 5. Ek: süre dağılımı (crates.io)

| Kalem | Ajan süresinin payı |
|---|---|
| Explorer LLM çağrıları (ortalama 2.7 sn) | ~%45 |
| Sabit beklemeler (aksiyon öncesi 0.6 sn, sonrası 0.3 sn) | ~%38 |
| Snapshot, ekran görüntüsü, veritabanı yazmaları | ~%17 |

Gruplar tur tur ilerliyor ve her tur en yavaş grubu bekliyor. Bu yüzden slotlar zamanın yaklaşık %10'unda boşta kalıyor. B2'deki "yerleşmeyi bekle" çözümü sabit beklemeyi de büyük ölçüde ortadan kaldırır.

## 6. Ortam notları

- API, worker ve slotlar docker yerine yerel olarak çalıştırıldı. Kuyruk `inline`, embedding `hash` modunda kullanıldı. Hugging Face bu ağdan erişilebilir olmadığı için yerel embedding modeli indirilemedi, bu da L2 hafızasının kalitesini düşürmüş olabilir. Langfuse ve Grafana çalıştırılmadı.
- Canlı sitelerin telemetri adresleri (sentry, snowplow) proxy tarafından engellendi. Bu, sitelerin işlevini etkilemedi.
