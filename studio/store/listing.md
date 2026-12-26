# What the Store asks for

Copy each part into Partner Center. The pictures are in this folder, and `logo-300.png` is the 1:1 app tile icon. The package is `nightskill-store` in the last run of the "studio" workflow.

## Properties

| Field | Value |
| --- | --- |
| Category | Productivity |
| Privacy policy | https://nightskill-agent.web.app/docs/privacy/ |
| Website | https://nightskill-agent.web.app/docs/app/ |
| Support | https://github.com/melih-unsal/nightskill/issues |
| Price | Free |
| Accounts | Optional. Everything but the web app works without one |

## English

**Name:** nightskill

**Short description:** Show a boring browser job once. After that it runs by itself.

**Description:**

You type the same things into the same website every day. Show nightskill once and it does that job for you.

A browser opens, you do the job, and nightskill watches. It keeps what you did as a flow of cards that you can read and change. Then run it with new values, for each row of an Excel or CSV file, or every morning at nine.

It runs without AI, so it does the same thing every time. Your passwords, keys and tables stay on your computer.

Do you use Claude, Codex, Cursor or another assistant? It can teach nightskill a job, too, and use your flows.

nightskill is open source.

**What it does:**

- Learns a job in any website by watching you do it once
- Shows each job as a flow of cards that you can change
- Runs a flow for each row of an Excel or CSV file, and says how each row went
- Runs flows by itself, at the time you choose
- Shares a flow as a link, without your logins or values
- Works with the AI assistants that you already use

**Search terms:** automation, web forms, data entry, browser, repetitive tasks, workflow, Excel

## Turkish

**Kısa açıklama:** Tarayıcıdaki sıkıcı işi bir kez göster. Sonra kendi kendine yapsın.

**Açıklama:**

Her gün aynı siteye aynı şeyleri yazıyorsun. nightskill'e bir kez göster, o işi senin yerine yapsın.

Bir tarayıcı açılır, işi yaparsın, nightskill izler. Yaptığını okuyup değiştirebileceğin kartlardan oluşan bir akış olarak saklar. Sonra yeni değerlerle, bir Excel ya da CSV dosyasının her satırı için ya da her sabah dokuzda çalıştırırsın.

Yapay zekâ olmadan çalışır, yani her seferinde aynısını yapar. Şifrelerin, anahtarların ve tabloların bilgisayarında kalır.

Claude, Codex, Cursor ya da başka bir asistan mı kullanıyorsun? O da nightskill'e iş öğretebilir ve akışlarını kullanabilir.

nightskill açık kaynaktır.

**Neler yapar:**

- Herhangi bir sitedeki işi, sen bir kez yaparken izleyerek öğrenir
- Her işi değiştirebileceğin kartlarla gösterir
- Akışı bir Excel ya da CSV dosyasının her satırı için çalıştırır ve her satırın sonucunu yazar
- Akışları seçtiğin saatte kendi kendine çalıştırır
- Akışı giriş bilgilerin ve değerlerin olmadan bağlantı olarak paylaşır
- Kullandığın yapay zekâ asistanlarıyla çalışır

**Arama terimleri:** otomasyon, web formu, veri girişi, tarayıcı, tekrarlayan işler, iş akışı, Excel

## Restricted capabilities

**runFullTrust:** nightskill is a desktop app. It starts Microsoft Edge or Google Chrome on the person's computer to do the jobs that they taught it, and reads the table files that they choose.

**unvirtualizedResources:** When the person presses "Connect" next to an AI assistant, such as Claude Desktop or VS Code, nightskill adds one entry to that assistant's own settings file in AppData. The assistant has to see the change, so it has to be the real file. nightskill keeps a copy of the file first, changes nothing else in it, and takes its entry out again when the person presses "Disconnect".

## Notes for the tester

No account is needed. Google Chrome or Microsoft Edge has to be on the computer. Press "Start", then "Practise first", then "Use the practice page". A browser opens with a made-up customer list. Add a customer there, go back to nightskill and press "I am done". Then run the flow with another name.

## Age rating

The app has no violence, gambling or chat between people, and sells nothing. It opens websites that the person chooses, so the answer to "unrestricted internet access" is yes.
