---
name: whatsapp-message
description: WhatsApp par message ya file (photo, video, pdf) kisi contact ko bhejna - User ki installed WhatsApp Desktop app se, seconds me, screen-click ke baghair.
owner: margus
---
# WhatsApp - Message aur File

## Kab istemal ho
- User kahe: "<naam> ko WhatsApp pe <baat> bhej do / likh do", "<naam> ko ye file / photo bhej do".
- "Khud ko" / "apne aap ko" = User ka apna number (contact: "User (khud)").

## Pakke usool
1. **Seedha tool, screen nahi:** message = `whatsapp_message(name, message, send)`, file = `whatsapp_file(name, path, caption, send)`. Doer/click ki zaroorat nahi.
2. **Bhejne ka qayda (User ka faisla 2026-12-08):** User ne ISI baat me khud "bhej do / send kar do / भेज दो" kaha ho to `send=true` - foran jaye, dobara mat poochho. Sirf "likho / tayyar karo" kahe, ya receiver/baat saaf na ho, to tayyar karo aur poochho "send kar dun?".
3. Code ki hifazat: jo matn bhejna hai wo User ke apne "bhej" wale jumle me hona chahiye - warna (jaise peeche chalti video ke alfaaz) code khud rok kar poochhwata hai.
4. Naam waisa hi do jaisa User ne kaha ("Ali bhai", "khud") - tool khud contacts me dhoondta hai. Do contact milen to User se poochho, andaza kabhi nahi.
5. Message lafz-ba-lafz wohi jo User ne bola - chhota/badla hua nahi.
6. File ka sirf naam kaafi hai - tool Desktop/Documents/Downloads/Pictures/Videos me khud dhoondta hai.

## Tareeqa
1. Naam + matn (ya file) pakka karo.
2. "bhej do" kaha → `send=true`; warna tayyar karke poochho, haan par `confirm_whatsapp_send`, na par `cancel_whatsapp_send`.
3. Tool ka natija User ko sach batao: "bhej diya (tasdeeq)" ya "nahi gaya - wajah".

## Kabhi nahi
- WhatsApp Web kholna jab Desktop app maujood hai.
- Andaze se contact chunna.
- "Bhej diya" kehna jab tool ne tasdeeq na di ho.
- Kisi teesre bande ko TEST message - test hamesha "khud" (User ki apni chat) me.

## Aakhri parakh
- Tool ne `[[OK]]`/tasdeeq di? (message box khaali = gaya)
- Sahi contact, poora matn?
- File ho to chat me file nazar aa rahi hai (screenshot)?
