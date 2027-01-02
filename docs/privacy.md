---
title: Privacy
description: "What the nightskill app keeps on your computer, what an account holds, what is counted when you allow it, and how to delete all of it."
---

# Privacy

This page is about the nightskill app, its web app and the command line. It was last changed on January 1, 2027. [Turkish version below](#turkce)

## On your computer, and nowhere else

- **Passwords and saved sessions** of the sites that your flows use.
- **Your AI key**, in the safe of your operating system. It is sent to the provider it belongs to, and to nobody else.
- **Your tables** and the result files.
- **What was typed the first time** when you taught a flow.
- **The picture of a page** on which a step did not find its button or the answer was somewhere else, and its text. They are deleted when that is repaired or the flow works
  again. The answers that you pointed at can be taken back, so the last such page is kept until the flow is changed or removed.

The app opens the sites in your flows from your computer, just as you would. Those sites see a visit from you.

## The command line

`nightskill` in a terminal, and the tools it makes for your agent, count nothing and send nothing about you. There is no switch for it, because there is nothing to
switch off. [This list](https://github.com/melih-unsal/nightskill/blob/main/SECURITY.md#what-it-sends) names every place it talks to, such as the provider of
your AI key while it learns.

## Looking for a new version

Every few hours the app reads a small file on nightskill.web.app that names the newest version. It sends nothing about you or your flows, and no number that stands
for you. The new version itself comes from GitHub, after you clicked Update. Both see the address of your internet connection, as every site does.

## When you use an AI

"Say it" sends your sentence and the text of the pages that it works on to the provider of your key: Anthropic, OpenAI or Google. Their terms apply. When an
assistant such as Claude or Cursor teaches a flow, it sees the pages it works on in the same way. Showing a job and the steps of a flow use no AI.

When you choose a table and the app cannot tell which column belongs to a field, it asks that provider, if you saved a key. It sends the name of the flow, the names
of the open fields and of the columns that are left, and what kind of value they hold, such as "date". No row of the table is sent. Without a key nothing is asked.

When you turn on the [copilot](copilot.md), nightskill reads the sessions that Claude Code, Codex, Gemini CLI and OpenClaw keep on your computer. To write its notes on a project, it
gives the steps of those sessions to the model of your key, or, without one, to the small model of Claude Code, Codex or Gemini CLI through your own login. Lines that look like they hold a password or a
key are left out. It is off until you turn it on.
While it is on and you work with a larger model, the small one of the same agent looks into a request first: Haiku, GPT-6 Luna or Gemini Flash-Lite, and in OpenClaw the utility model that you set there. It gets your request and
reads files of the project, through your own login, as the agent does itself. In Cursor no small model is asked. `nightskill copilot no-ahead` turns that off.
To find the place for a request, it also reads the code and the git history of the project, and remembers what you asked there before. That memory is a file on your computer
and is not sent anywhere. `nightskill copilot check` reads your sessions on your computer too, and says "hi" to Haiku twice to see how much is sent with a step.

When you match two lists, such as payments and open invoices, both files are read on your computer. Nothing of them is sent, with or without a key.

When a flow does not find its answer on a page and cannot tell where it is, the app can ask that provider, if you saved a key. It sends what the flow does, what
you typed for that run and the text of that page. It does so by itself only for a flow that you made with "Say it". For all others it asks when you press the button.

## When you sign in

An account is only there for the web app. It is kept at Google Firebase and holds:

- your name and e-mail address from Google
- for each computer: its name, the app's version, and when it was last there
- your flows: the sites they open, the names of their buttons and fields, and values that you made a fixed part of them. Not the values of the first time
- your last 60 runs: which flow, when, and whether it worked. After a record was opened again, also the names of the fields that were compared, not their
  values. What a flow read is in it only when you turned that on
- the times at which flows run by themselves
- a run that you start on the web, with what you typed for it, until it is done. It is deleted after that, and after half a minute when your computer does not answer
- when you repair a step on the web: the names of the buttons on that page, or its short texts when you are asked where an answer is, until you chose one. The picture of the page is not sent

Nobody but you can read this through the app. The people who run nightskill can reach the database, and do so only to keep it working.

The people who run nightskill also see how many accounts there are and when each was last used.

Google handles the sign-in in the United States. It keeps the IP address of a sign-in for a few weeks.

**Delete it:** Settings, Account, Delete account. All of it leaves the app at once, and the backups of Google within 180 days. Signing out on a computer
takes away what that computer stored.

## When you help to make it better

The app asks at the first start. If you leave it off, it asks once more after your first run that worked, and never again. The web app asks once. Nothing is
counted before you say yes, and you can change your mind in Settings at any time. nightskill works the same either way. What is counted, with a random number
in place of your name:

- which parts of the app are used: teaching started, a flow made, a run ended, a schedule set
- how it went: done or not, and which kind of step failed, such as "login", and whether a step was repaired
- which kind of site a flow is for, such as "CRM" or "shop". Never which site
- your answers to the short questions of the app
- the app's version, the operating system and the language

Never: what you type, keys, passwords, tables, what a flow read, pictures of your screen, addresses of pages, your e-mail address. The app sends only what is in
[this list](https://github.com/melih-unsal/nightskill/blob/main/studio/src/analytics.ts). The numbers are kept at PostHog in the EU for one year, without your IP address. They are there
to see what to repair and how many people use nightskill. They are not sold, and not used for ads.

Settings shows your random number. Send it to the address below and what was counted under it is deleted. Without it nobody can tell which counts are yours.

## Links that you share

A shared link holds the flow itself after the `#`, which a browser does not send to a server. Whoever has the link can see the steps.

## Your rights and questions

What is in your account is used because you asked for the account. What is counted is used because you said yes, and only as long as you do.

nightskill is made by Melih Unsal. You can ask what is stored about you, have it corrected or deleted, and complain to the data protection authority of
your country. Write to [melihunsal.ai@gmail.com](mailto:melihunsal.ai@gmail.com).

<h2 id="turkce">Gizlilik (Türkçe)</h2>

**Yalnızca bilgisayarında kalanlar:** sitelerin şifreleri ve oturumları, yapay zekâ anahtarın, tabloların ve sonuç dosyaların, bir akışı öğretirken ilk
yazdıkların ve bir adımın düğmesini ya da cevabı bulamadığı sayfanın resmi ve yazısı (bu onarılınca ya da akış yeniden çalışınca silinir). Anahtarın yalnızca ait olduğu sağlayıcıya gider.

**Komut satırı:** terminaldeki `nightskill` ve yapay zekâ asistanın için yaptığı araçlar hiçbir şey saymaz ve seninle ilgili hiçbir şey göndermez. Bağlandığı bütün adresler
[bu listede](https://github.com/melih-unsal/nightskill/blob/main/SECURITY.md#what-it-sends).

**Yeni sürüme bakarken:** uygulama birkaç saatte bir nightskill.web.app'teki, en yeni sürümü yazan küçük bir dosyayı okur. Seninle ya da akışlarınla ilgili hiçbir şey
ve seni gösteren bir numara göndermez. Yeni sürümün kendisi sen Güncelle'ye basınca GitHub'dan gelir. İkisi de her site gibi internet bağlantının adresini görür.

**Yapay zekâ kullanırsan:** "Söyle" cümleni ve üzerinde çalıştığı sayfaların metnini anahtarının sağlayıcısına (Anthropic, OpenAI ya da Google) gönderir.
Asistanın öğretirse o da çalıştığı sayfaları görür. Göstererek öğretmek ve akış çalıştırmak yapay zekâ kullanmaz. Bir tablo seçtiğinde uygulama hangi sütunun hangi
alana ait olduğunu anlayamazsa ve kayıtlı bir anahtarın varsa o sağlayıcıya sorar: akışın adını, açık kalan alanların ve sütunların adlarını ve içlerindeki değerin türünü
("tarih" gibi) gönderir. Tablonun hiçbir satırı gönderilmez. Bir akış cevabı sayfada bulamazsa ve kayıtlı bir anahtarın varsa akışın ne yaptığını, o çalıştırmada yazdıklarını
ve o sayfanın yazısını aynı sağlayıcıya sorabilir. Bunu yalnızca söyleyerek yaptırdığın akışlarda kendisi yapar, diğerlerinde düğmeye basman gerekir. Anahtar yoksa hiçbir şey sorulmaz.

**[Copilot](copilot.md)'u açarsan:** nightskill; Claude Code, Codex, Gemini CLI ve OpenClaw'un bilgisayarında tuttuğu oturumları okur. Proje notlarını yazmak için bu oturumların
adımlarını anahtarının modeline, anahtar yoksa kendi girişinle Claude Code, Codex ya da Gemini CLI'ın küçük modeline verir. Şifre ya da anahtar içerir gibi görünen satırlar dışarıda bırakılır. Sen açmadan çalışmaz.
Açıkken daha büyük bir modelle çalışıyorsan isteğine önce aynı ajanın küçük modeli bakar: Haiku, GPT-6 Luna ya da Gemini Flash-Lite, OpenClaw'da ise orada ayarladığın utility model.
İsteğini alır ve projenin dosyalarını okur; bunu ajanın kendisi gibi senin girişinle yapar. Cursor'da küçük bir modele sorulmaz.
`nightskill copilot no-ahead` bunu kapatır.
İstediğin işin yerini bulmak için projenin kodunu ve git geçmişini de okur ve orada daha önce ne istediğini hatırlar. Bu hafıza bilgisayarında bir dosyadır, hiçbir yere
gönderilmez. `nightskill copilot check` de oturumlarını bilgisayarında okur; her adımda ne kadar gönderildiğini görmek için Haiku'ya iki kez "hi" der.

**Giriş yaparsan:** hesap yalnızca web uygulaması içindir ve Google Firebase'de tutulur. İçinde adın ve e-posta adresin, bilgisayarının adı, akışların
(açtıkları siteler, düğme ve alan adları, sabit yaptığın değerler) ve son 60 çalıştırman (hangi akış, ne zaman, oldu mu; kayıt yeniden açıldıysa karşılaştırılan alanların adları, değerleri değil) ve
kendi kendine çalışma saatlerin bulunur. Akışın okudukları yalnızca
sen açarsan gider. Web'den başlattığın bir çalıştırmada yazdıkların iş bitince silinir. Web'de bir adımı onarırken o sayfadaki düğmelerin adları (cevabın yeri soruluyorsa kısa yazıları) sen seçene kadar hesabından geçer, sayfanın resmi gönderilmez. nightskill'i yapanlar
kaç hesap olduğunu ve her birinin en son ne zaman kullanıldığını da görür. Girişi Google Amerika Birleşik Devletleri'nde işler ve giriş yapılan IP adresini
birkaç hafta tutar. Ayarlar, Hesap, Hesabı sil dersen hepsi uygulamadan hemen, Google'ın yedeklerinden 180 gün içinde silinir.

**Geliştirmeye yardım edersen:** uygulama ilk açılışta sorar. Kapalı bırakırsan ilk başarılı çalıştırmandan sonra bir kez daha sorar, sonra bir daha sormaz.
Web uygulaması bir kez sorar. Evet demeden hiçbir şey sayılmaz, istediğin an kapatabilirsin; nightskill iki durumda da aynı çalışır. Adın yerine rastgele bir numarayla
hangi bölümlerin kullanıldığı, işin olup olmadığı, hangi tür adımın aksadığı ve onarılıp onarılmadığı, sitenin türü ("CRM" gibi, adı asla), kısa sorulara cevapların, sürüm, işletim
sistemi ve dil gönderilir. Yazdıkların, anahtarların, şifrelerin, tabloların, ekran görüntün, sayfa adresleri ve e-posta adresin asla gönderilmez. Sayılar AB'deki
PostHog'da bir yıl durur, IP adresin kaydedilmez. Neyin düzeltileceğini ve nightskill'i kaç kişinin kullandığını görmek içindir; satılmaz, reklamda
kullanılmaz. Rastgele numaran Ayarlar'da yazar: aşağıdaki adrese gönderirsen o numarayla sayılanlar silinir.

**Neden işlenir:** hesabındakiler hesabı istediğin için, sayımlar evet dediğin için ve yalnızca evet dediğin sürece işlenir.

**Hakların:** hakkında ne tutulduğunu sorabilir, düzeltilmesini ya da silinmesini isteyebilir, Kişisel Verileri Koruma Kurumuna şikâyette bulunabilirsin.
nightskill'i Melih Unsal yapar. Yazmak için: [melihunsal.ai@gmail.com](mailto:melihunsal.ai@gmail.com).
