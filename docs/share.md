---
title: Share a job as a link
description: "Claude Code does a job in the browser once. Send the job as a link: others run it with one command, with no agent, no API key and no model."
---

# Share a job

<div data-ns-share hidden></div>
<div data-ns-share-docs markdown>

Your agent did something in a website once, and nightskill [made a command of it](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser).
Send that command to others. They need no Claude, no API key and no account:

```bash
nightskill job share city-forecast        # prints a link
nightskill run LINK city="Austin, TX"     # on any other computer
```

In the [app](app.md) it needs no command: **Share** on a flow makes the link, and **New flow**, **Open a link** takes it.

Before the first run they see what the job does and are asked. After that its name is enough: `nightskill run city-forecast city="Boise, ID"`.

<video class="ns-video" src="../videos/share.mp4" poster="../videos/posters/share.jpg" controls muted loop playsinline preload="none"
       aria-label="Real runs: Claude Code looks up a forecast on weather.gov once, in 15 seconds for $0.009; nightskill job share makes a link of it; a second, clean install with no Claude and no API key opens the link, sees the steps, says yes and gets the forecast for another city in 5 seconds for $0, then for the 10 stops of trip.csv in 31 seconds"></video>

Real runs, sped up where it says so. Claude Code with Haiku 5.5 does the job once, in 15 seconds for $0.009. A second, clean install without Claude and
without a key runs it from the link: 5 seconds for one city, 31 seconds for the 10 stops of a `trip.csv`, $0. Both installs are on the same machine.

## Try one

Three jobs that Claude Code did once and that anybody can run. Click one to see what is in it:

| Job | What it gives |
| --- | --- |
| [hn-top-stories](share.md#1.fVPBUtswEP2VHR2IPQinHLiYxExvvbTDFG4YOoq9iTXIkpHWDZ6Qf-_KGEjaDr54tat97-1qdyesalHkorFn5LqzQM5rDEKKGkPldUfaWQ7fNggch2-qekQPP3AbYLoLbg3E4U4FgtZZamDtPCjYOl9LWA3QOW0p5ECaDMrpCMrWYLR9zJgsaHoVkSmzcUarrHJt9BN2QeR3Qm2VJqbYYLZx5JJZQ9SFfD4_Tplf1Yrwp7IbXEY936Ock6ce_bBcLMZ_UZwE52m5Gq5d1xvlNQ0nNHS4jPUMs_SSeQ_o8LcyPYMmsySFZQF3WZbVrupbtJSNiDdosOLcr8YkZTnLbiIOG-l9FoyuMPkizy_SrFVdEiLCDipnuVcKlhCOIT7yf43NAhVxLqeEjrv2WUqLpGCytV07CQeBVyCP1HvLEkb4HNRVpq1Ff4vPJKHxuB590ZAQ03JIPieMuAcgLy_siL7MY2cUVz8v-bPzjWQvvECMwf4S9mls9b0UHlUd33g3vrbIz6XoFBH6OHelGIWWIodSJFfXi_FY3D2U4v40LYUsLfBXiqj441acq_9cGvW-X3qdw6Is69N0Gkp--lbZQeTke5TC6FYTq1gsKtdbKgqxZ8HKhi36uBS8EG9LEEe-FO8zVgpYe9f-tRhH2xAQx7DRgeIOsGYcuWxRZLCYKi1yNielxZQr2TVWWHCatl3PwvOdGKmjcby6kSOg8lUzbaQKEOe9Bm3hILhyzxKM49IqFZCR8Vm1nYmawpOJC7qXYuzDvxyN20Js3Fs7mARs3664TYc4F2K_3_8B) | the top Hacker News stories of the past month for a word |
| [city-forecast](share.md#1.rVJNb9swDP0rhC52MM897OYFHrCPW7ENS4Yd6hZgbNYRYkuCxMQxAv_3UW4SpMWOO1Hix-Mj-U7KYE-qULXm8f2z9VRjYJWphkLttWNtjUTvrd0F2DvgLcF3jF7s4A-h_D2syB90TeCsNgwXkPgAhN8riNiApoFWHyjABuvdDPQqk7DeQm17bVpocMyFQ9AcqQ3DkA8vrfLWHmKAyQVVPCgcUDM4bEkibNNky-xCcXf3piZZfJSy22ziz-Mv21GaMB15Y49JBieIyyggube1jHeltxmhUl9kiAxWXKkEpkX-rLsuTZbLOFtZ_n985ymENPlmmPy_0deCe8sgrztd71LJfcyUJ2zihk7zrlTxIVMOWbDiNXXfQlVVKv30cymrLh-eivh9fLcoIPouxCRw9kcjFHo0oyrY72mSHmjCQF7w1m9veSGVxUvG8cQUUt9pEw-6nLuWheRdW5US1sbtWVifZjVG-1qFUTNXLQVGJsAAPDpqQJtZUoHQi45k3xmcN7rOXvR1xN51BF_JHMhL9Id0PDsF-8Y9TdNf) | the forecast of the National Weather Service for a city in the US |
| [exchange-rate](share.md#1.nVJNj9owEP0rIx92YckHbKUeUgiqSo-rVu1yaAmqhmQ2sQp2ZE8KLOK_13Z3W6DbS3Ow43meN2_G7yAUbkhkgnZlg6qm2CCTiERFtjSyZamVQ-8bAg-AfgCtCMrOGFLlHrBGqSwDKs0NGQcCQoV7f3GvOwNlo2VJETwYvYFdYLdJqTeJq2El-9Lb7TY5QTzA1FqRLQRuUTK0WFNSa9a964a5tVmaXuSkjbSsjSxxnU59qcl4vEJL356F5vkVbnSneDK6qlyWw_2W59f9N2IZCUNY-YqHUFtkw0i0yEzGd_-HHHxSUajeNGPa8UrvMlgURRUvBy7an_amH8eWcdPmi7fxV4wflwNw8CAKa1iy8De_f9f_xZPc-Myb6Vqq71AIz-Dbyj1tshz0C-HwzqwzSGuDbZMWxb86ZO2CjKYmPgmLo-sPld2Scb18UPDcegQj-IsEVrqrG3ZAUJHDC4yAZalNJVUNrC8fVaq2YzfKg_BVwn5mJWcTb5AI0MIX98V3d_FsFgHvW6pAKsfor1zM3MnaOZP5CwH2lgCsKkPWuqK0czNfezPdDm9fx6NRPHwljpE4a-5lLdwYonhN_rGh1FXwuAd-e5wbZJA2BD1hkP6k40lCsPdk_nl2psWfnYiL-f23DO3i6gcZDlM6VRG8417__fzTmQB_Ph6PPwE) | the rate of a currency on a day in the past |

Each page has the command to copy. nightskill itself you install once: `uv tool install "nightskill[lite]"`. The first run also downloads a browser, about 210 MB.

## What is in a link

The job itself: its steps, its inputs and what it reads from the page. It is packed into the part after the `#`, which a browser does not send to a
server. So nothing is uploaded, and there is nothing to delete later. A link has 600 to 1,000 characters. For a chat that cuts it off, put the job
into a file:

```bash
nightskill job share city-forecast --out city-forecast.yaml
nightskill run https://gist.github.com/ada/1a2b3c     # a gist, a file on GitHub, or any https address of that file
```

What is never in it:

- **Your logins and sessions.** The job says that a login is needed, and others use their own: `nightskill credentials set SITE`.
- **The values you used**, when the job sends or saves something, since they are often about a person. `--examples` puts them in, and
  `--no-examples` leaves them out of a job that only looks something up.
- **A key.** When something in the job looks like a key or a token, no link is made.

Your command prints all that goes along, so look at it before you send the link. A name that Claude typed as a fixed part of the job is a part of it.

## When you get a link

A link is written by somebody else, so nightskill takes no word of it for granted. It is data that is checked, never code that is started on your
computer, and before the first run you see this:

```text
city-forecast, a job from a link

  it says  Looks up the National Weather Service point forecast for a US city and gives back the forecast for each coming day.
  opens    www.weather.gov
  changes  no step says that it sends or saves something
  login    none. It runs in a window of its own, where you are signed in nowhere
  input    city=Denver, CO  the city and state as typed in the search box

    1. goto('https://www.weather.gov')
    ...
Keep it and run it? [y/N]
```

- **You are signed in nowhere.** It runs in a browser window of its own. Your saved sessions are not in it.
- **A login stays at its site.** A job that signs in gets the login that you saved for exactly that site. It is typed on that site only, and the password
  only into a password field. Such a job may not run a script in the page.
- **It is told when it sends something.** That is read from the names of the buttons it clicks, not from what the link says about itself. A button without
  a clear name, or a script in the page, can still do more than you see here, but nowhere as you.
- **No agent gets it.** Claude is not offered a job from a link, and a request [in your own words](jobs.md#in-your-own-words) does not pick one, since its
  description is a stranger's text. You run it by its name.
- **No script says yes for you.** Without a person at the keyboard it is not run. `nightskill job add LINK --yes` is for links that you made yourself.

This does not make a bad job good. A job that signs in can do what you can do on that site, so read its steps as you would read a script. Once you have
read it and want it to be like your own, with your sessions and for your agent, delete the line `shared:` in its file. `nightskill job show NAME` names the file.

## What cannot be shared yet

Jobs that go through [learned desktop apps](jobs.md#new-data-new-result) stay on your computer for now: others would need the same apps with the same tools.
A job in a website works for others as long as the site shows them the same pages. When a step does not fit, the job
[stops or gets help](jobs.md#without-a-lesson-what-your-agent-does-in-its-browser), as your own do.

</div>
