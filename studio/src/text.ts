import { useSettings } from './settings';

// Every text of the app: English, then Turkish. {x} is filled in.
const TEXT: Record<string, [string, string]> = {
  'nav.home': ['Home', 'Ana sayfa'], 'nav.teach': ['New flow', 'Yeni akış'], 'nav.back': ['Back', 'Geri'], 'nav.agents': ['Assistants', 'Asistanlar'], 'nav.runs': ['History', 'Geçmiş'], 'nav.settings': ['Settings', 'Ayarlar'],
  'demo.bar': ['This is a demo with sample flows. Nothing here opens a real website.', 'Bu bir demo, akışlar örnek. Burada hiçbir gerçek site açılmaz.'],

  'home.title': ['Which boring job should I take over?', 'Hangi sıkıcı işi devralayım?'],
  'home.sub': ['Show it once. After that it runs by itself, as often as you like, without AI and for free.', 'Bir kez göster. Sonra istediğin kadar kendi kendine çalışır, yapay zekâ kullanmadan ve ücretsiz.'],
  'home.flows': ['Your flows', 'Akışların'], 'home.none': ['Not sure yet?', 'Emin değil misin?'],
  'home.none.sub': ['Teach the first one: a form that you fill in often is a good start.', 'İlkini öğret: sık doldurduğun bir form iyi bir başlangıç.'],
  'home.new': ['Teach a new one', 'Yenisini öğret'], 'home.other': ['Other ways to teach', 'Öğretmenin başka yolları'], 'home.where': ['Which website is it on?', 'Hangi sitede?'],
  'home.gallery': ['Try one now', 'Hemen birini dene'], 'home.gallery.sub': ['They only read public pages.', 'Yalnızca herkese açık sayfaları okurlar.'], 'home.add': ['Add', 'Ekle'], 'home.open': ['Open', 'Aç'], 'home.has': ['In your flows', 'Akışlarında'],
  'home.practice': ['Practise first', 'Önce alıştırma yap'], 'home.practice.sub': ['Teach a made-up customer list. Nothing can go wrong there.', 'Uydurma bir müşteri listesinde öğretmeyi dene. Orada bir şey bozulmaz.'],
  'practice.name': ['Add a customer', 'Müşteri ekle'],
  'home.saved': ['about {time} of clicking saved', 'yaklaşık {time} tıklamadan kurtuldun'], 'home.runs': ['Runs: {n}', '{n} çalıştırma'],

  'teach.title': ['How do you want to teach it?', 'Nasıl öğretmek istersin?'],
  'teach.show': ['Show me', 'Göster'], 'teach.show.sub': ['A browser opens. You do the job once and I watch. No AI, no account.', 'Bir tarayıcı açılır. İşi bir kez yaparsın, ben izlerim. Yapay zekâ ve hesap gerekmez.'],
  'teach.agent': ['Let your assistant do it', 'Asistanın yapsın'], 'teach.agent.sub': ['Claude, Codex, Cursor, OpenClaw and others do it once, and I remember it.', 'Claude, Codex, Cursor, OpenClaw ve diğerleri bir kez yapar, ben aklımda tutarım.'],
  'teach.say': ['Say it', 'Söyle'], 'teach.say.sub': ['Write what you want in a sentence. This works with your own AI key.', 'Ne istediğini bir cümleyle yaz. Bu, kendi yapay zekâ anahtarınla çalışır.'],
  'teach.no.web': ['Teaching happens in the app on your computer, where the browser can open.', 'Öğretme, tarayıcının açılabildiği bilgisayarındaki uygulamada olur.'],
  'teach.get': ['Get the app', 'Uygulamayı indir'],

  'show.name': ['What is the job called?', 'İşin adı ne?'], 'show.name.hint': ['For example: Add a customer', 'Örneğin: Müşteri ekle'],
  'show.where': ['On which website do you do it?', 'Hangi sitede yapıyorsun?'], 'show.start': ['Open the browser', 'Tarayıcıyı aç'], 'show.practice': ['Use the practice page', 'Alıştırma sayfasını kullan'],
  'show.now': ['Do the job in the browser that opened', 'Şimdi işi açılan tarayıcıda yap'],
  'show.how1': ['Do it once, exactly as you always do.', 'Her zaman yaptığın gibi, bir kez yap.'],
  'show.how2': ['What you type becomes a field that I ask for next time.', 'Yazdıkların, bir dahaki sefere sana soracağım alanlar olur.'],
  'show.how3': ['Press Done in the bar at the bottom of that window.', 'Bitince o pencerenin altındaki çubukta Bitti\'ye bas.'],
  'show.done': ['I am done', 'Bitirdim'], 'show.cancel': ['Cancel', 'Vazgeç'], 'show.seen': ['Seen so far', 'Şu ana kadar gördüklerim'], 'show.wait': ['Waiting for the first click', 'İlk tıklamayı bekliyorum'],
  'show.secret': ['a password (it stays on this computer)', 'bir şifre (bu bilgisayarda kalır)'],
  'show.made': ['Learned. This is your flow.', 'Öğrendim. Akışın bu.'], 'show.login.password': ['The login is saved on this computer and is not part of the flow.', 'Giriş bilgisi bu bilgisayarda saklandı, akışın içinde yer almıyor.'],
  'show.login.session': ['You stay signed in for this flow. When the site signs you out, I will ask you to sign in again.', 'Bu akış için oturumun açık kalır. Site oturumu kapatırsa yeniden giriş yapmanı isterim.'],
  'show.note.upload': ['You chose a file: flows cannot do that yet, so this step is missing.', 'Bir dosya seçtin: akışlar bunu henüz yapamıyor, o adım eksik.'],
  'show.note.read': ['One value could not be kept, because nothing next to it says what it is.', 'Bir değer alınamadı, çünkü yanında ne olduğunu söyleyen bir yazı yok.'],
  'show.unchecked': ['I did not see the site say that it worked. Add such a text on the right, so that a run can tell.', 'Sitenin "oldu" dediğini görmedim. Sağdan öyle bir yazı ekle ki çalıştırma bunu anlayabilsin.'],

  'say.title': ['What should I do?', 'Ne yapayım?'], 'say.hint': ['On crm.example.com add a new customer: Ada Park, ada@example.com. I do this every day with other customers.', 'crm.example.com sitesinde yeni müşteri ekle: Ada Park, ada@example.com. Bunu her gün başka müşterilerle yapıyorum.'],
  'say.start': ['Do it once', 'Bir kez yap'], 'say.stop': ['Stop', 'Durdur'], 'say.answer': ['Your answer', 'Cevabın'], 'say.send': ['Send', 'Gönder'], 'say.works': ['Working on it', 'Yapıyorum'],
  'say.cost': ['Teaching it cost {usd} with your key. Running it costs nothing.', 'Öğretmek senin anahtarınla {usd} tuttu. Çalıştırmak ücretsiz.'], 'say.noflow': ['It ended without a flow.', 'Bir akış oluşmadan bitti.'],
  'say.real': ['It really does the job once on the site. Give data that may be saved there.', 'İşi sitede gerçekten bir kez yapar. Orada kaydedilebilecek bilgiler ver.'],

  'key.title': ['Your AI key', 'Yapay zekâ anahtarın'], 'key.sub': ['For "Say it", and to find which column of a table goes where. It is kept in the safe of your operating system and goes nowhere but to the provider.', '"Söyle" için ve tablodaki hangi sütunun nereye gideceğini bulmak için. İşletim sisteminin kasasında saklanır, sağlayıcısından başka yere gitmez.'],
  'key.paste': ['Paste a key from Anthropic, OpenAI or Google', 'Anthropic, OpenAI ya da Google anahtarını yapıştır'], 'key.save': ['Check and save', 'Kontrol et ve kaydet'], 'key.works': ['It works: {provider}, {model}', 'Çalışıyor: {provider}, {model}'],
  'key.forget': ['Remove the key', 'Anahtarı sil'], 'key.get': ['Get a key', 'Anahtar al'],
  'key.wrong_key': ['This key is not accepted. Copy it again, all of it.', 'Bu anahtar kabul edilmedi. Tamamını yeniden kopyala.'], 'key.no_credit': ['The key is right, but there is no credit on that account.', 'Anahtar doğru ama o hesapta bakiye yok.'],
  'key.not_a_key': ['This does not look like a key.', 'Bu bir anahtara benzemiyor.'], 'key.offline': ['The provider could not be reached. Is the internet there?', 'Sağlayıcıya ulaşılamadı. İnternet var mı?'],
  'key.too_fast': ['The provider asks to wait a moment.', 'Sağlayıcı biraz beklemeni istiyor.'], 'key.no_model': ['This key has no model that fits.', 'Bu anahtarda uygun bir model yok.'], 'key.provider': ['The provider has a problem right now.', 'Sağlayıcıda şu an bir sorun var.'],

  'agents.title': ['Teach with the assistant that you already use', 'Zaten kullandığın asistanla öğret'],
  'agents.sub': ['Connect it, then ask it for the job as usual. It does it once in my browser, and it becomes a flow.', 'Bağla, sonra işi her zamanki gibi ondan iste. Bir kez benim tarayıcımda yapar ve akışa dönüşür.'],
  'agents.here': ['On this computer', 'Bu bilgisayarda'], 'agents.others': ['Not found here', 'Burada bulunamadı'], 'agents.connect': ['Connect', 'Bağla'], 'agents.disconnect': ['Disconnect', 'Bağlantıyı kes'], 'agents.connected': ['Connected', 'Bağlı'],
  'agents.restart': ['Close {name} fully and open it again.', '{name} uygulamasını tamamen kapatıp yeniden aç.'], 'agents.new': ['Start a new chat in {name}.', '{name} içinde yeni bir sohbet başlat.'],
  'agents.try': ['Then say, for example:', 'Sonra örneğin şunu yaz:'], 'agents.example': ['With nightskill, add Ada Park (ada@example.com) as a customer on {site} and save it as a flow.', 'nightskill ile {site} sitesinde Ada Park\'ı (ada@example.com) müşteri olarak ekle ve akış olarak kaydet.'],
  'agents.show': ['Show the text', 'Metni göster'], 'agents.copy': ['Copy', 'Kopyala'], 'agents.copied': ['Copied', 'Kopyalandı'], 'agents.other': ['Another assistant', 'Başka bir asistan'], 'agents.other.sub': ['Any assistant that knows MCP: paste this into its settings.', 'MCP bilen her asistan olur: bunu onun ayarlarına yapıştır.'],
  'agents.live': ['{agent} is working', '{agent} çalışıyor'], 'agents.live.saved': ['{agent} taught a new flow', '{agent} yeni bir akış öğretti'], 'agents.failed': ['It could not be connected by itself: {why}', 'Kendiliğinden bağlanamadı: {why}'],

  'flow.run': ['Run', 'Çalıştır'], 'flow.table': ['Table', 'Tablo'], 'flow.once': ['Once', 'Bir kez'], 'flow.schedule': ['Schedule', 'Zamanla'], 'flow.share': ['Share', 'Paylaş'], 'flow.history': ['History', 'Geçmiş'],
  'flow.watch': ['Let me watch', 'İzlemek istiyorum'], 'flow.stop': ['Stop', 'Durdur'], 'flow.by': ['Taught by {who}', '{who} öğretti'], 'flow.by.you': ['Taught by you', 'Sen öğrettin'], 'flow.by.link': ['From a link', 'Bir bağlantıdan'],
  'flow.acts': ['Changes something on the site', 'Sitede bir şeyi değiştirir'], 'flow.reads': ['Only reads', 'Yalnızca okur'], 'flow.empty': ['This flow needs nothing from you.', 'Bu akış senden bir bilgi istemiyor.'],
  'flow.example': ['last time: {value}', 'geçen sefer: {value}'], 'flow.list': ['one on each line', 'her satıra bir tane'], 'flow.copy': ['Copy', 'Kopyasını al'], 'flow.remove': ['Delete', 'Sil'], 'flow.remove.sure': ['Delete "{title}"? Its history stays.', '"{title}" silinsin mi? Geçmişi kalır.'],
  'flow.rename': ['Rename', 'Adını değiştir'], 'flow.gone': ['This flow is not there any more.', 'Bu akış artık yok.'], 'flow.start.run': ['When you press Run', 'Çalıştır dediğinde'], 'flow.start.time': ['{days} at {time}', '{days} saat {time}'],
  'flow.start.table': ['For each row of {name}', '{name} dosyasının her satırı için'], 'flow.never': ['Not run yet', 'Henüz çalışmadı'], 'flow.end': ['Done', 'Bitti'], 'flow.end.answer': ['Tells you', 'Sana söyler'], 'flow.each': ['for each of: {name}', 'her biri için: {name}'],

  'card.open': ['Open {site}', '{site} sitesini aç'], 'card.fill': ['Fill in the form', 'Formu doldur'], 'card.type': ['Write {label}', '{label} alanını yaz'], 'card.choose': ['Choose {label}', '{label} seç'], 'card.tick': ['Tick {label}', '{label} kutusu'],
  'card.login': ['Sign in', 'Giriş yap'], 'card.click': ['Click "{label}"', '"{label}" düğmesine tıkla'], 'card.click.input': ['Click the one named', 'Adı bu olana tıkla'], 'card.press': ['Press {key}', '{key} tuşuna bas'], 'card.read': ['Read: {names}', 'Oku: {names}'], 'card.check': ['Make sure it worked', 'Olduğundan emin ol'],
  'card.hover': ['Point at {label}', '{label} üstüne gel'], 'card.script': ['Look something up in the page', 'Sayfada bir şeye bak'], 'card.back': ['Go back', 'Geri dön'], 'card.reload': ['Load the page again', 'Sayfayı yenile'],
  'card.sends': ['this changes the site', 'siteyi değiştirir'], 'card.yes': ['yes', 'evet'], 'card.no': ['no', 'hayır'], 'card.saved.login': ['your saved login', 'kayıtlı girişin'],

  'edit.title': ['This step', 'Bu adım'], 'edit.hint': ['Click a step to change it.', 'Değiştirmek için bir adıma tıkla.'], 'edit.ask': ['Ask me each time', 'Her seferinde bana sor'], 'edit.same': ['Always the same', 'Hep aynı'], 'edit.label': ['What is it called?', 'Adı ne olsun?'],
  'edit.value': ['Text', 'Metin'], 'edit.remove': ['Take this step out', 'Bu adımı çıkar'], 'edit.check': ['The page has to say', 'Sayfada şu yazmalı'], 'edit.check.add': ['Add a check', 'Kontrol ekle'], 'edit.check.hint': ['For example: was saved', 'Örneğin: kaydedildi'],
  'edit.url': ['Address', 'Adres'], 'edit.save': ['Save', 'Kaydet'], 'edit.back': ['Back to Run', 'Çalıştırmaya dön'],

  'table.pick': ['Choose a CSV or Excel file', 'CSV ya da Excel dosyası seç'], 'table.drop': ['or drop it here', 'ya da buraya bırak'], 'table.count': ['{n} rows', '{n} satır'], 'table.match': ['Which column goes where?', 'Hangi sütun nereye?'], 'table.fixed': ['the same for all', 'hepsi için aynı'],
  'table.guessed': ['My guess. Is it right?', 'Benim tahminim. Doğru mu?'], 'table.check': ['Look at the columns that I guessed before you run them all, or try the first row.', 'Hepsini çalıştırmadan önce tahmin ettiğim sütunlara bak ya da ilk satırı dene.'], 'table.thinking': ['Looking which column fits the rest', 'Kalanlara hangi sütun uyuyor, bakıyorum'],
  'table.none': ['choose a column', 'sütun seç'], 'table.done': ['{n} of them are done already and will be skipped.', '{n} tanesi zaten yapılmış, atlanacak.'], 'table.again': ['Do all of them again', 'Hepsini yeniden yap'], 'table.blanks': ['Empty cells are fine', 'Boş hücreler sorun değil'],
  'table.first': ['Try the first row', 'İlk satırı dene'], 'table.run': ['Run all {n} rows', '{n} satırın hepsini çalıştır'], 'table.progress': ['{at} of {of}', '{of} satırdan {at}'], 'table.result': ['Open the result', 'Sonucu aç'], 'table.other': ['Another file', 'Başka dosya'],
  'table.left': ['about {time} left', 'yaklaşık {time} kaldı'], 'table.unsure': ['{n} rows may or may not be on the site. Look there before you run them again.', '{n} satır siteye girmiş de olabilir, girmemiş de. Yeniden çalıştırmadan önce oradan bak.'],

  'run.done': ['Done', 'Oldu'], 'run.failed': ['It did not work', 'Olmadı'], 'run.unsure': ['Not sure whether it worked', 'Olup olmadığı belli değil'], 'run.stopped': ['Stopped', 'Durduruldu'], 'run.partly': ['Partly done', 'Kısmen oldu'], 'run.running': ['Running', 'Çalışıyor'],
  'run.took': ['in {time}', '{time} sürdü'], 'run.rows': ['{done} of {all} rows done', '{all} satırdan {done} tanesi oldu'], 'run.look': ['Look at the site before you run it again: it may have been saved.', 'Yeniden çalıştırmadan önce siteye bak: kaydedilmiş olabilir.'],
  'run.by.you': ['you', 'sen'], 'run.by.schedule': ['by itself', 'kendi kendine'], 'run.by.web': ['from the web', 'web\'den'], 'run.more': ['What exactly happened', 'Tam olarak ne oldu'],

  'reopen.same': ['I opened it again on the site and compared it. As typed: {fields}.', 'Sitede yeniden açıp karşılaştırdım. Yazıldığı gibi: {fields}.'],
  'reopen.unseen': ['I could not compare: {fields}.', 'Karşılaştıramadıklarım: {fields}.'],
  'reopen.lost': ['I could not find it again on the site, so nothing was compared.', 'Sitede yeniden bulamadım, bu yüzden hiçbir şeyi karşılaştıramadım.'],
  'reopen.title': ['Saved, but not as you typed it', 'Kaydedildi ama yazdığın gibi değil'],
  'reopen.empty': ['{field} is empty on the site.', '{field} sitede boş.'],
  'reopen.other': ['{field} is "{is}" on the site.', '{field} sitede "{is}".'],
  'reopen.another': ['{field} is something else on the site. Your computer says what.', '{field} sitede başka. Ne olduğu bilgisayarında yazıyor.'],
  'reopen.gone': ['I do not see {field} on the site.', '{field} sitede görünmüyor.'],
  'reopen.nowhere': ['The site said that it was saved, but the record is not there.', 'Site kaydettiğini söyledi ama kayıt orada yok.'],
  'reopen.typed': ['You typed "{typed}".', 'Sen "{typed}" yazdın.'],
  'reopen.fine': ['That is fine, do not compare it', 'Sorun değil, bunu karşılaştırma'],
  'reopen.rows': ['{n} rows were opened again on the site and are as typed.', '{n} satır sitede yeniden açıldı, yazıldığı gibi.'],
  'reopen.rows.lost': ['{n} rows could not be found again, so they were not compared.', '{n} satır yeniden bulunamadı, bu yüzden karşılaştırılmadı.'],
  'reopen.rows.title': ['{n} of {all} rows are not as typed', '{all} satırdan {n} tanesi yazıldığı gibi değil'],
  'reopen.rows.more': ['And {n} more. The result file has all of them.', 'Ve {n} tane daha. Hepsi sonuç dosyasında.'],
  'reopen.row': ['Row {row}', 'Satır {row}'],
  'reopen.on': ['Open it again after saving and compare', 'Kaydettikten sonra yeniden aç ve karşılaştır'],
  'reopen.on.sub': ['A site can say "Saved" and lose a field. It takes a moment more, and no AI.', 'Bir site "Kaydedildi" deyip bir alanı kaybedebilir. Biraz daha uzun sürer, yapay zekâ kullanmaz.'],
  'problem.differs': ['The site has something else than what you typed.', 'Sitede yazdığından başka bir şey var.'],
  'problem.offline': ['The site could not be reached. Is the internet there?', 'Siteye ulaşılamadı. İnternet var mı?'], 'problem.login': ['The site wants you to sign in again.', 'Site yeniden giriş yapmanı istiyor.'], 'problem.signin': ['Sign in', 'Giriş yap'],
  'problem.password': ['The step would type your login at another place, so it was stopped.', 'Bu adım girişini başka bir yere yazacaktı, bu yüzden durduruldu.'], 'problem.refused': ['The site did not say that it worked.', 'Site "oldu" demedi.'], 'problem.another': ['The site named something else than what you typed.', 'Site, yazdığından başka bir kaydı söyledi.'],
  'problem.values': ['A field is empty.', 'Bir alan boş.'], 'problem.answer': ['The steps worked, but the answer is not on the page where I looked for it. Is what you typed right? If it is, teach me this job once more.', 'Adımlar çalıştı ama cevap sayfada baktığım yerde değil. Yazdığın doğru mu? Doğruysa bu işi bana bir kez daha öğret.'], 'problem.missing': ['Something on the page is not where it was. Show it once more, or change the step.', 'Sayfada bir şey eski yerinde değil. Bir kez daha göster ya da adımı değiştir.'],
  'repair.title': ['Shall I repair this step?', 'Bu adımı onarayım mı?'], 'repair.set': ['Repairing steps', 'Adımları onarma'],
  'repair.guess': ['"{was}" is not on the page any more. It looks like it is called "{now}" now.', 'Sayfada artık "{was}" yok. Şimdi adı "{now}" gibi görünüyor.'],
  'repair.ask': ['"{was}" is not on the page any more. Which one is it now?', 'Sayfada artık "{was}" yok. Şimdi hangisi?'], 'repair.nameless': ['the button', 'düğme'],
  'repair.front': ['Something is in front of the page. Shall I close it with "{now}" whenever it is there?', 'Sayfanın önünde bir şey var. Her çıktığında "{now}" ile kapatayım mı?'],
  'repair.front.ask': ['Something is in front of the page. What closes it?', 'Sayfanın önünde bir şey var. Onu ne kapatıyor?'],
  'repair.why': ['The site changed, and a step does not find its button.', 'Site değişmiş, bir adım düğmesini bulamıyor.'],
  'repair.point': ['Is it another one? Click on it in the picture.', 'Başkası mı? Resimde üstüne tıkla.'], 'repair.which': ['What it is now', 'Şimdiki hali'], 'repair.choose': ['Choose one', 'Birini seç'], 'repair.picture': ['The page when it stopped', 'Durduğu andaki sayfa'],
  'repair.yes': ['Yes, repair it and go on', 'Evet, onar ve devam et'], 'repair.only': ['Yes, repair it', 'Evet, onar'], 'repair.no': ['Not now', 'Şimdi değil'], 'repair.button': ['Repair this step', 'Bu adımı onar'], 'repair.card': ['A step needs a repair', 'Bir adım onarılmalı'],
  'repair.auto': ['Repair by itself, without asking me', 'Bana sormadan kendisi onarsın'], 'repair.auto.sub': ['When a site gives a button another name. It still asks when it is not sure. You can change this in Settings.', 'Bir site bir düğmenin adını değiştirdiğinde. Emin olmadığında yine sorar. Bunu Ayarlar\'dan değiştirebilirsin.'],
  'repair.done': ['Repaired', 'Onarıldı'], 'repair.did': ['Repaired by itself: "{was}" is "{now}" now.', 'Kendisi onardı: "{was}" artık "{now}".'], 'repair.did.front': ['Repaired by itself: "{now}" closes what was in front.', 'Kendisi onardı: öndeki şeyi "{now}" kapatıyor.'], 'repair.undo': ['That was wrong, take it back', 'Yanlış oldu, geri al'],
  'problem.browser': ['I need Google Chrome or Microsoft Edge on this computer.', 'Bu bilgisayarda Google Chrome ya da Microsoft Edge gerekiyor.'], 'problem.other': ['Something went wrong.', 'Bir şey ters gitti.'],
  'problem.away': ['Your computer is not reachable. The app has to be open there.', 'Bilgisayarına ulaşılamıyor. Uygulama orada açık olmalı.'],

  'time.seconds': ['{n} s', '{n} sn'], 'time.minutes': ['{n} min', '{n} dk'], 'time.hours': ['{n} h', '{n} sa'],
  'schedule.add': ['Run it by itself', 'Kendi kendine çalışsın'], 'schedule.at': ['At', 'Saat'], 'schedule.next': ['Next: {when}', 'Sonraki: {when}'], 'schedule.off': ['Off', 'Kapalı'], 'schedule.remove': ['Remove', 'Kaldır'], 'schedule.values': ['With these values', 'Bu bilgilerle'],
  'schedule.note': ['The computer has to be on and the app open. If it was off, it runs when it is back.', 'Bilgisayar açık, uygulama çalışıyor olmalı. Kapalıysa açılınca çalışır.'], 'schedule.missed': ['Missed: {when}', 'Kaçırıldı: {when}'],
  'schedule.every': ['every day', 'her gün'], 'schedule.week': ['on weekdays', 'hafta içi'],

  'share.make': ['Make a link', 'Bağlantı oluştur'], 'share.sub': ['Whoever opens it gets this flow for themselves. Your logins and the values that you typed are not in it.', 'Açan kişi bu akışı kendisi için alır. Girişlerin ve yazdığın bilgiler içinde yoktur.'], 'share.copy': ['Copy the link', 'Bağlantıyı kopyala'],
  'share.copied': ['Copied. Send it to a colleague.', 'Kopyalandı. Bir iş arkadaşına gönder.'],
  'open.title': ['Somebody shared a flow with you', 'Biri seninle bir akış paylaştı'], 'open.sites': ['It works on {sites}.', '{sites} üzerinde çalışır.'], 'open.stranger': ['Take it only from somebody that you know. It is never signed in anywhere for you.', 'Yalnızca tanıdığın birinden al. Senin adına hiçbir yerde oturum açmaz.'],
  'open.keep': ['Keep this flow', 'Bu akışı al'], 'open.paste': ['Have a link? Paste it here', 'Bağlantın mı var? Buraya yapıştır'], 'open.look': ['Look at it', 'Bak'], 'open.broken': ['This link is not whole. Copy all of it, also what comes after the #.', 'Bu bağlantı eksik. # işaretinden sonrası dahil tamamını kopyala.'],

  'runs.none': ['Nothing has run yet.', 'Henüz hiçbir şey çalışmadı.'], 'runs.clear': ['Clear the history', 'Geçmişi temizle'],
  'set.language': ['Language', 'Dil'], 'set.theme': ['Look', 'Görünüm'], 'set.theme.auto': ['Like the computer', 'Bilgisayardaki gibi'], 'set.theme.light': ['Light', 'Açık'], 'set.theme.dark': ['Dark', 'Koyu'], 'set.login': ['Start with the computer', 'Bilgisayarla birlikte başla'],
  'set.login.sub': ['So that flows can run by themselves and from the web.', 'Böylece akışlar kendi kendine ve web\'den çalışabilir.'], 'set.account': ['Account', 'Hesap'], 'set.account.sub': ['Sign in to see and start your flows from any browser or phone.', 'Akışlarını her tarayıcıdan ve telefondan görmek ve başlatmak için giriş yap.'],
  'set.signin': ['Sign in with Google', 'Google ile giriş yap'], 'set.signin.wait': ['Go on in the browser that opened', 'Açılan tarayıcıda devam et'], 'set.signout': ['Sign out', 'Çıkış yap'], 'set.answers': ['Show answers on the web, too', 'Cevapları web\'de de göster'],
  'set.answers.sub': ['What a flow reads then goes to your account. Off, only "done" or "did not work" does.', 'Akışın okudukları hesabına gider. Kapalıyken yalnızca "oldu" ya da "olmadı" gider.'], 'set.away': ['Accounts are not set up in this version yet.', 'Bu sürümde hesaplar henüz açık değil.'],
  'set.delete': ['Delete my account and all that is in it', 'Hesabımı ve içindeki her şeyi sil'], 'set.delete.sure': ['Delete the account? The flows on this computer stay.', 'Hesap silinsin mi? Bu bilgisayardaki akışlar kalır.'],
  'set.logins': ['Saved logins', 'Kayıtlı girişler'], 'set.logins.sub': ['They are on this computer only.', 'Yalnızca bu bilgisayardalar.'], 'set.logins.none': ['No logins are saved.', 'Kayıtlı giriş yok.'], 'set.logins.session': ['signed in', 'oturum açık'], 'set.logins.add': ['Sign in to a site', 'Bir siteye giriş yap'],
  'set.privacy': ['Privacy', 'Gizlilik'], 'set.help': ['Help to make it better', 'Geliştirmeye yardım et'], 'set.help.sub': ['Sends which buttons are used and which kind of step fails. Never what you type, your keys, your tables, pictures of your screen or the names of sites.', 'Hangi düğmelerin kullanıldığını ve ne tür adımların aksadığını gönderir. Yazdıkların, anahtarların, tabloların, ekran görüntün ve site adları asla gönderilmez.'],
  'set.help.once': ['Off is fine. You are asked once more, after your first run that worked, and then never again.', 'Kapalı kalabilir. İlk başarılı çalıştırmandan sonra bir kez daha sorulur, sonra bir daha sorulmaz.'],
  'set.number': ['Your number in the counts: {id}. Name it if you want your counts deleted.', 'Sayımlardaki numaran: {id}. Sayımlarının silinmesini istersen bu numarayı yaz.'],
  'set.privacy.page': ['Read the privacy page', 'Gizlilik sayfasını oku'], 'set.about': ['Version {v}', 'Sürüm {v}'],

  'up.there': ['nightskill {v} is here.', 'nightskill {v} çıktı.'], 'up.go': ['Update', 'Güncelle'], 'up.later': ['Later', 'Sonra'], 'up.getting': ['Getting nightskill {v}: {n}%', 'nightskill {v} indiriliyor: %{n}'],
  'up.waiting': ['A flow is running. The update comes when it is done.', 'Bir akış çalışıyor. Bitince güncellenecek.'], 'up.putting': ['nightskill closes in a moment and opens again. If your computer asks for your password, type it there.', 'nightskill birazdan kapanıp yeniden açılacak. Bilgisayarın şifreni sorarsa oraya yaz.'],
  'up.hand': ['nightskill {v} is open in another window. Quit nightskill, then install it there.', 'nightskill {v} başka bir pencerede açıldı. nightskill\'den çık ve oradan kur.'], 'up.failed': ['The update did not work. nightskill still works as before.', 'Güncelleme olmadı. nightskill eskisi gibi çalışıyor.'], 'up.again': ['Try again', 'Yeniden dene'], 'up.page': ['Get it from the page', 'Sayfadan indir'],
  'up.done': ['Updated. This is nightskill {v}.', 'Güncellendi. Bu, nightskill {v}.'], 'up.look': ['Look for a new version', 'Yeni sürüm var mı, bak'], 'up.newest': ['You have the newest one.', 'En yeni sürüm sende.'], 'up.offline': ['The site could not be reached. Is the internet there?', 'Siteye ulaşılamadı. İnternet var mı?'],
  'up.old': ['{name} has nightskill {v}. {n} is out: open the app there and click Update. If there is no such button yet, download it and install it over the old one.', '{name} bilgisayarında nightskill {v} var. {n} çıktı: uygulamayı orada aç ve Güncelle\'ye bas. Bu düğme henüz yoksa indir ve eskisinin üstüne kur.'], 'up.get': ['Download', 'İndir'],

  'hello.title': ['Show it once. Never do it again.', 'Bir kez göster. Bir daha uğraşma.'], 'hello.sub': ['I learn the jobs that you click through in the browser every day, and then I do them for you.', 'Her gün tarayıcıda tıklaya tıklaya yaptığın işleri öğrenirim, sonra senin yerine ben yaparım.'],
  'hello.start': ['Start', 'Başla'], 'hello.where': ['How did you hear about nightskill?', 'nightskill\'i nereden duydun?'], 'hello.where.friend': ['A friend', 'Bir arkadaş'], 'hello.where.reddit': ['Reddit', 'Reddit'], 'hello.where.search': ['Search', 'Arama'], 'hello.where.video': ['A video', 'Bir video'],
  'hello.where.ai': ['An AI assistant', 'Bir yapay zekâ'], 'hello.where.other': ['Somewhere else', 'Başka yer'], 'hello.p1': ['Your passwords, keys and tables stay on this computer.', 'Şifrelerin, anahtarların ve tabloların bu bilgisayarda kalır.'],
  'hello.p2': ['You see every step and can change it.', 'Her adımı görür ve değiştirebilirsin.'], 'hello.p3': ['It runs without AI, so it does the same thing every time.', 'Yapay zekâ olmadan çalışır, yani her seferinde aynısını yapar.'],

  'web.title': ['Your flows, from anywhere', 'Akışların, her yerden'], 'web.sub': ['Teach a job once in the app on your computer. Then start it here, from any browser or phone.', 'İşi bir kez bilgisayarındaki uygulamada öğret. Sonra buradan, herhangi bir tarayıcı ya da telefondan başlat.'],
  'web.picture': ['A list of customers goes from a spreadsheet into a web form, row by row, by itself.', 'Tablodaki müşteri listesi satır satır, kendi kendine web formuna giriyor.'], 'web.sample': ['Sample data', 'Örnek veri'],
  'web.lead': ['For everyone who types the same things into the same websites. Do it once yourself, let Claude, Codex or Cursor do it, or just say it. nightskill then does the rest of the list.', 'Aynı bilgileri aynı sitelere yazıp duran herkes için. İşi bir kez kendin yap, Claude, Codex ya da Cursor yapsın ya da sadece söyle. Listenin kalanını nightskill yapar.'],
  'web.ways': ['Three ways to teach it', 'Öğretmenin üç yolu'], 'web.ways.sub': ['Whichever you choose, the job runs without AI after that.', 'Hangisini seçersen seç, iş sonrasında yapay zekâ olmadan çalışır.'],
  'web.way1': ['Show it', 'Göster'], 'web.way1.sub': ['A browser opens. You do the job once and nightskill watches. No AI, no account.', 'Bir tarayıcı açılır. İşi bir kez yaparsın, nightskill izler. Yapay zekâ ve hesap gerekmez.'],
  'web.way2': ['Let your assistant do it', 'Asistanın yapsın'], 'web.way2.sub': ['Claude, Codex, Cursor, OpenClaw or another one does it once, and nightskill remembers it.', 'Claude, Codex, Cursor, OpenClaw ya da bir başkası bir kez yapar, nightskill aklında tutar.'],
  'web.way3': ['Say it', 'Söyle'], 'web.way3.sub': ['Write what you want in a sentence. This works with your own AI key.', 'Ne istediğini bir cümleyle yaz. Bu, kendi yapay zekâ anahtarınla çalışır.'],
  'web.free': ['Free. No code. No AI bill.', 'Ücretsiz. Kod yok. Yapay zekâ faturası yok.'],
  'web.jobs': ['Hand over the job you like least', 'En sevmediğin işi devret'],
  'web.job1': ['Type a customer list into the CRM', 'Müşteri listesini CRM\'e gir'], 'web.job1.sub': ['Drop the Excel file. Each row is typed in once, and the file tells you how each one went.', 'Excel dosyasını bırak. Her satır bir kez girilir ve dosya her birinin nasıl gittiğini söyler.'],
  'web.job2': ['Look something up every morning', 'Her sabah bir şeye bak'], 'web.job2.sub': ['A rate, a price, a stock level. Pick the time, and the number is there when you sit down.', 'Bir kur, bir fiyat, bir stok sayısı. Saatini seç, masana oturduğunda sayı orada olsun.'],
  'web.job3': ['Fill in the form that never changes', 'Hiç değişmeyen formu doldur'], 'web.job3.sub': ['Leave, expenses, orders. Type only what is new today, and it does the clicking.', 'İzin, masraf, sipariş. Yalnızca bugün yeni olanı yaz, tıklamayı o yapsın.'],
  'web.steps': ['You see every step before it runs', 'Çalışmadan önce her adımı görürsün'], 'web.steps.sub': ['What it learned becomes a row of cards. Click one to change it. Then run it once, for a whole table or at a set time.', 'Öğrendiği iş bir dizi karta dönüşür. Değiştirmek için karta tıkla. Sonra bir kez, bütün tablo için ya da belli bir saatte çalıştır.'],
  'web.ready': ['Hand over the first one today', 'İlkini bugün devret'], 'web.help': ['Help', 'Yardım'], 'web.dev': ['For developers', 'Geliştiriciler için'],
  'web.promise': ['Your passwords, keys and tables stay on your computer.', 'Şifrelerin, anahtarların ve tabloların kendi bilgisayarında kalır.'],
  'web.demo': ['Try the demo', 'Demoyu dene'], 'web.windows': ['Download for Windows', 'Windows için indir'], 'web.mac': ['Download for Mac', 'Mac için indir'], 'web.ubuntu': ['Download for Ubuntu', 'Ubuntu için indir'], 'web.send': ['Send it to my computer', 'Bilgisayarıma gönder'], 'web.send.sub': ['The app runs on Windows, Mac and Ubuntu. Send yourself the link and open it there.', 'Uygulama Windows, Mac ve Ubuntu\'da çalışır. Linki kendine gönder ve orada aç.'], 'web.send.copied': ['Copied. Paste it into a message or a mail to yourself.', 'Kopyalandı. Kendine bir mesaja ya da e-postaya yapıştır.'], 'web.send.type': ['On your computer, open nightskill.web.app', 'Bilgisayarında nightskill.web.app adresini aç'],
  'web.first': ['Your computer asks once if you trust it. How to open it', 'Bilgisayarın bir kez güvenip güvenmediğini sorar. Nasıl açılır'], 'web.soon': ['The first version is on its way.', 'İlk sürüm yolda.'], 'web.how': ['How it works', 'Nasıl çalışır'],
  'web.on': ['{name} is ready', '{name} hazır'], 'web.off': ['{name} was last there {when}', '{name} en son {when} açıktı'], 'web.none': ['Open the app on your computer and sign in there with the same account.', 'Bilgisayarındaki uygulamayı aç ve orada aynı hesapla giriş yap.'],
  'web.sent': ['Sent to your computer', 'Bilgisayarına gönderildi'], 'web.table': ['Tables stay on your computer, so start them there.', 'Tablolar bilgisayarında kalır, o yüzden orada başlat.'],
  'connect.title': ['Sign in for the app on this computer', 'Bu bilgisayardaki uygulama için giriş yap'], 'connect.sub': ['Only go on if you just pressed "Sign in" in the nightskill app.', 'Yalnızca az önce nightskill uygulamasında "Giriş yap" dediysen devam et.'], 'connect.wrong': ['Start this from the app: Settings, Sign in with Google.', 'Bunu uygulamadan başlat: Ayarlar, Google ile giriş yap.'],

  'ask.help': ['It worked. May nightskill count how it goes?', 'İşe yaradı. nightskill nasıl gittiğini sayabilir mi?'], 'ask.help.sub': ['It shows what to repair first. You can turn it off in Settings at any time.', 'Önce neyin düzeltileceğini gösterir. İstediğin an Ayarlar\'dan kapatabilirsin.'],
  'ask.first': ['Your first flow ran. How was it?', 'İlk akışın çalıştı. Nasıldı?'], 'ask.easy': ['Easy', 'Kolay'], 'ask.ok': ['Fine', 'İdare eder'], 'ask.hard': ['Hard', 'Zor'], 'ask.what': ['What is the job about?', 'İş ne ile ilgili?'], 'ask.thanks': ['Thank you!', 'Teşekkürler!'],
  'ask.crm': ['Customers', 'Müşteriler'], 'ask.shop': ['A shop', 'Mağaza'], 'ask.office': ['Office work', 'Ofis işleri'], 'ask.social': ['Social media', 'Sosyal medya'], 'ask.self': ['My own things', 'Kendi işlerim'],
  'ask.leave': ['What was the reason? You can leave this out.', 'Sebebi neydi? Boş da bırakabilirsin.'], 'ask.leave.need': ['I do not need it', 'İhtiyacım yok'], 'ask.leave.broken': ['It did not work', 'Çalışmadı'], 'ask.leave.hard': ['Too hard', 'Çok zor'], 'ask.leave.trust': ['I do not trust it', 'Güvenmiyorum'], 'ask.leave.missing': ['Something is missing', 'Eksik bir şey var'],
  'ok.yes': ['Yes', 'Evet'], 'ok.no': ['No', 'Hayır'], 'ok.close': ['Close', 'Kapat'], 'loading': ['One moment', 'Bir saniye'],
};
const DAYS: Record<string, string[]> = { en: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], tr: ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz'] };

export type T = ((key: string, more?: Record<string, string | number>) => string) & { lang: 'en' | 'tr'; days: string[] };
export function texts(lang: 'en' | 'tr'): T {
  const t = (key: string, more: Record<string, string | number> = {}) => {
    const found = TEXT[key];
    if (!found) return key;
    return found[lang === 'tr' ? 1 : 0].replace(/\{(\w+)\}/g, (_, name) => String(more[name] ?? ''));
  };
  return Object.assign(t, { lang, days: DAYS[lang] });
}
export const has = (key: string) => key in TEXT;
export const useText = () => texts(useSettings().lang);
export const ALL = TEXT;
