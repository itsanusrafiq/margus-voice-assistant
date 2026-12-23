---
name: telegram-web
description: Telegram par message ya file bhejna - laptop par Telegram Desktop nahi, is liye User ke browser me web.telegram.org se (Doer).
owner: doer
---
# Telegram (Web)

## Kab istemal ho
- "<naam> ko Telegram pe <baat/file> bhej do".

## Pakke usool
1. Pehle `open_app("Telegram")` - install ho to wohi. Na ho to `open_url("https://web.telegram.org/k/")` User ke browser me.
2. Login na ho (QR code dikhe) → `ask_user`: "Telegram me login chahiye - phone se QR scan kar dein". Code/password Margus kabhi nahi daalega.
3. Contact: upar-baayen search box → naam → sahi chat (do milen to `ask_user`).
4. Message box me matn → Enter. File: paperclip icon → "Photo or Video"/"File" → Explorer me raasta + Enter → caption → Send.
5. Bhejne ka qayda WhatsApp jaisa: User ne khud "bhej do" kaha = bhejo; warna tayyar karke poochho.
6. Bhejne ke baad chat me message/file nazar aaye - `look_screen` se tasdeeq.

## Kabhi nahi
- Galat chat me bhejna; login details daalna; group me bina hukm.

## Aakhri parakh
- Sahi chat? Message/file nazar aa raha hai?
