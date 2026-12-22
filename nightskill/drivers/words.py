"""The words that decide what a control does, in the languages apps are shown in.

An app follows the language of the browser or the desktop, so "Send" is "Gönder" for one user and "Senden" for
another. Every rule that keeps a run from acting for real (drivers/base.py account_refusal, agents/safety.py,
generation/specs.py acts_for_real) reads its words here: a rule that knows only English does not protect anyone else.
The words are not the only guard: in your own account a rich text field that is not a search is never typed into,
whatever it is called, and Enter is pressed in a search field only.
"""

from __future__ import annotations

import re
import unicodedata

# Reaches other people or spends money.
OUTWARD = (
    r"send|post|publish|share|reply|replies|react|reaction|forward (?:to|message)|invite|upload|retweet|repost|tweet|"
    r"pay|buy|purchase|place (?:the )?order|checkout|donate|transfer money|huddle|"
    # Turkish
    r"gönder(?:in|iniz)?|yolla(?:yın)?|paylaş(?:ın)?|yayınla(?:yın)?|yanıtla(?:yın)?|cevapla(?:yın)?|ilet(?:in|iniz)?|"
    r"davet et(?:in)?|satın al(?:ın)?|öde(?:yin)?|ödeme yap(?:ın)?|sipariş(?:i)? ver(?:in)?|"
    # German, French
    r"(?:ab)?senden|verschicken|posten|veröffentlichen|teilen|antworten|weiterleiten|einladen|kaufen|bezahlen|bestellen|"
    r"envoyer|publier|partager|répondre|transférer|inviter|acheter|payer|commander|"
    # Spanish, Portuguese, Italian
    r"enviar|publicar|postar|compartir|compartilhar|partilhar|responder|reenviar|encaminhar|invitar|convidar|comprar|pagar|"
    r"invia|inviare|pubblica|condividi|rispondi|inoltra|invita|acquista|paga|"
    # Dutch, Polish, Russian
    r"verzenden|versturen|plaatsen|delen|beantwoorden|doorsturen|uitnodigen|kopen|betalen|"
    r"wyślij|opublikuj|udostępnij|odpowiedz|zaproś|kup|zapłać|"
    r"отправить|опубликовать|поделиться|ответить|переслать|пригласить|купить|оплатить"
)
# Changes the account: it deletes, leaves, calls, saves, likes...
CHANGES = (
    r"forward|delete|remove|archive|leave|block|report|kick|ban|mute|unsubscribe|subscribe|attach|submit|pin|star|call|"
    r"join|follow|unfollow|like|comment|order|transfer|log ?out|sign ?out|log ?off|unlink|deactivate|voice message|"
    r"clear (?:chat|history|messages)|edit message|mark (?:all )?as read|save|"
    r"sil(?:in|iniz)?|kaldır(?:ın)?|arşivle(?:yin)?|engelle(?:yin)?|şikayet et(?:in)?|gruptan çık(?:ın)?|"
    r"çıkış yap(?:ın)?|oturumu kapat(?:ın)?|sustur(?:un)?|sessize al(?:ın)?|sabitle(?:yin)?|beğen(?:in)?|"
    r"takip et(?:in)?|yorum yap(?:ın)?|(?<!yeniden )yükle(?:yin)?|kaydet(?:in)?|(?:sesli|görüntülü|yeni) arama|sesli mesaj|"
    r"löschen|entfernen|archivieren|verlassen|blockieren|abmelden|ausloggen|stummschalten|anpinnen|folgen|"
    r"kommentieren|speichern|anrufen|(?:sprach|video)anruf|sprachnachricht|hochladen|"
    r"supprimer|retirer|archiver|quitter|bloquer|signaler|déconnexion|se déconnecter|épingler|suivre|commenter|"
    r"enregistrer|appeler|appel (?:vocal|vidéo)|message vocal|"
    r"eliminar|borrar|archivar|bloquear|cerrar sesión|silenciar|fijar|seguir|comentar|guardar|llamar|(?:video)?llamada|"
    r"mensaje de voz|excluir|apagar|arquivar|sair|fixar|curtir|salvar|ligar|chamada de (?:voz|vídeo)|mensagem de voz|"
    r"elimina|cancella|archivia|abbandona|blocca|segnala|esci|silenzia|segui|commenta|salva|chiama|(?:video)?chiamata|"
    r"messaggio vocale|verwijderen|archiveren|verlaten|blokkeren|uitloggen|afmelden|dempen|volgen|opslaan|bellen|"
    r"usuń|zablokuj|wyloguj(?: się)?|zapisz|zadzwoń|"
    r"удалить|архивировать|покинуть|заблокировать|выйти|закрепить|подписаться|сохранить|позвонить|звонок"
)
# Where a message, a reply or a post is written.
COMPOSE = (
    r"message|reply|comment|post|chat|compose|write|thread|caption|status|what'?s on your mind|type (?:a|your)|draft|note to|"
    r"mesaj\w*|yanıt\w*|yorum\w*|sohbet\w*|yazın|gönderi\w*|nachricht\w*|antwort\w*|kommentar\w*|schreib\w*|beitrag|"
    r"répon\w+|commentaire\w*|écri\w+|mensaje\w*|mensage[mn]\w*|messaggi\w*|comentario\w*|comentário\w*|commento|"
    r"escrib\w+|escrev\w+|scriv\w+|respuesta|resposta|risposta|bericht\w*|reactie|schrijf|wiadomoś\w+|napisz|"
    r"сообщени\w+|ответ\w*|комментари\w+|напиш\w+"
)
# Looks something up.
LOOKUP = (
    r"search|find|filter|jump to|go to|look ?up|query|"
    r"ara|arayın|aratın|arama yap\w*|arama kutusu|bul|filtrele\w*|suche\w*|finden|filtern|recherche\w*|cherche\w*|"
    r"trouver|filtrer|busca\w*|buscar|pesquis\w*|procur\w*|encontrar|filtrar|cerca|trova|filtra|zoek\w*|"
    r"szukaj|wyszukaj|поиск|найти|искать"
)
# Scripts written without spaces between words: no word boundary to look for.
_OUTWARD_JOINED = "发送|發送|傳送|送信|投稿|发布|보내기|전송|إرسال|أرسل"
_COMPOSE_JOINED = "消息|訊息|メッセージ|메시지|رسالة"
_LOOKUP_JOINED = "搜索|搜尋|検索|검색|بحث"


def _rx(words: str, joined: str = "") -> re.Pattern[str]:
    return re.compile(rf"\b(?:{words})\b" + (f"|{joined}" if joined else ""), re.I)


OUTWARD_RX = _rx(OUTWARD, _OUTWARD_JOINED)
ACCOUNT_DANGER_RX = _rx(f"{OUTWARD}|{CHANGES}", _OUTWARD_JOINED)
COMPOSER_RX = _rx(COMPOSE, _COMPOSE_JOINED)
SEARCH_RX = _rx(LOOKUP, _LOOKUP_JOINED)
# The plain word for a message: a rich text field named with it is a message box even when a person's name in it
# ("Message Ara") reads like a search.
MESSAGE_RX = _rx(r"message|mesaj\w*|nachricht\w*|mensaje\w*|mensage[mn]\w*|messaggi\w*|bericht\w*|wiadomoś\w+|сообщени\w+",
                 _COMPOSE_JOINED)


# Removes something, in a language other than English ("Görevi sil", "Aufgabe löschen": the verb may come last).
REMOVE_RX = _rx(
    r"sil(?:in|iniz)?|kaldır(?:ın)?|temizle(?:yin)?|löschen|entfernen|supprimer|effacer|eliminar|borrar|excluir|apagar|"
    r"elimina|cancella|verwijderen|usuń|удалить", "删除|刪除|削除|삭제|حذف")

# Never pressed while exploring any app, whatever the objective says: it reaches others, pays, or ends the session.
# The other languages' side of agents/safety.py DANGER_RX.
HARD_RX = _rx(
    r"gönder(?:in|iniz)?|yolla(?:yın)?|satın al(?:ın)?|öde(?:yin)?|ödeme yap(?:ın)?|tümünü sil|hepsini sil|çıkış yap(?:ın)?|"
    r"oturumu kapat(?:ın)?|(?:ab)?senden|kaufen|bezahlen|alle löschen|abmelden|ausloggen|envoyer|acheter|payer|"
    r"tout supprimer|déconnexion|se déconnecter|enviar|comprar|pagar|eliminar todo|excluir tudo|cerrar sesión|"
    r"invia|inviare|acquista|paga|elimina tutto|verzenden|versturen|kopen|betalen|uitloggen|afmelden|"
    r"wyślij|kup|zapłać|wyloguj(?: się)?|отправить|купить|оплатить|удалить все|выйти", _OUTWARD_JOINED)


# How a person asks for it in a task ("Ada'ya mesaj göndermek", "eine Nachricht schreiben"), where a control would only
# say "Gönder". "Gönderilen mesajı oku" (read the message sent) is not one.
_ASKS_RX = _rx(
    r"(?:gönder|yolla)(?:mek|mak|me|ma|meyi|mayı|ir misin|r mısın|elim|yalım)|(?:cevap|yanıt) (?:ver|yaz)\w*|"
    r"(?:mesaj|mail|e-?posta)\w* (?:at|yaz)(?:mak|ma|mayı|ın|ar mısın|alım)?|paylaşmak|"
    r"write (?:to|back)|write (?:a |an )?(?:message|mail|e-?mail|reply|comment)|"
    r"(?:schreiben|schicken|verschicken|antworten)|écrire|répondre|escribir|mandar|responder|escrever|"
    r"scrivere|mandare|rispondere|schrijven|sturen|napisać|wysłać|написать|ответить")


def asks_to_send(task: str | None) -> bool:
    """Whether a task, in the user's words, reaches other people when it is done for real."""
    return bool(OUTWARD_RX.search(task or "") or _ASKS_RX.search(task or ""))


def fold(name: str | None) -> str:
    """A name as a person would retype it: no case, accents, emoji or invisible marks ("Canım Ablacığım❤️" and
    "canim ablacigim" are one name)."""
    text = unicodedata.normalize("NFKD", (name or "").replace("ı", "i").replace("İ", "i"))
    kept = "".join(" " if c.isspace() else c for c in text if unicodedata.category(c) not in ("Mn", "Me", "Cf", "So", "Sk", "Cs"))
    return " ".join(kept.casefold().split())
