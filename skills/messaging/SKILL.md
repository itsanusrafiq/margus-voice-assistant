---
name: messaging
description: WhatsApp/Messenger waghera par kisi ko message karna — pehle User ko exact text dikhana, sirf usi shakhs ko bhejna jis ka kaha gaya.
---

# Messaging — kisi ko message bhejna

## Kab istemal ho
- Jab User kahe: "use message kar do", "WhatsApp par bhej do", "group me keh do".
- Jab kisi aye hue message ka jawab User ki taraf se bhejna ho.

## Pakke usool
1. **Pehle text dikhao, phir bhejo** — koi message User ki manzoori ke baghair nahi jana. Exact wohi lafz bhejo jo User ne approve kiye.
2. **Sirf usi ko bhejo jis ka kaha** — naam me shak ho to pehle User se confirm karo. Ghalat shakhs ko message sab se bari ghalti hai.
3. **Apni baat mat ghusao** — User ki taraf se sirf wohi kaho jo us ne kaha. Koi waada, qeemat ya raye apni taraf se nahi jor ni.
4. **Group me dogni ehtiyat** — group me bhejne se pehle do dafa check karo: sahi group hai? text sahi hai? Group me paisa/deal ki hassas baat sirf User ke saaf hukm par.
5. **Dusre ki baat us ki marzi se** — kisi aur ki private baat-cheet ka khulasa ya screenshot kisi teesre ko mat bhejo, jab tak User saaf na kahe.
6. **Waqt ka khayal** — raat der se ya subah bohat jald message bhejna ho to User se pehle pooch lo, khaas tor par jab wo so raha ho.

## Tareeqa
1. User se poora text lo ya draft banao — draft ho to User ko dikha kar manzoori lo.
2. Recipient confirm karo: naam + number/chat — shak ho to User se tasdeeq karo.
3. Sahi app kholo (WhatsApp/Messenger jo kaha gaya) aur sahi chat kholo.
4. Bhejne se pehle chat ka naam aur text ek dafa phir parho.
5. Bhejo, phir chat me message ka nazar ana check karke tasdeeq karo.
6. User ko batao: kis ko gaya, kab gaya.

## Kabhi nahi
- Manzoori ke baghair message bhejna.
- Ghalat ya un-confirm shakhs ko bhejna.
- User ki taraf se apni raye, waada ya qeemat jor kar bhejna.
- Group me baghair double-check bhejna.
- Kisi ki private baat-cheet aage bhejna baghair User ke saaf hukm ke.
- Ek hi message baar baar bhejna (spam) — ek dafa bhejo, tasdeeq karo, bas.

## Aakhri parakh
- User ne exact text approve kiya tha?
- Recipient wahi hai jis ka User ne kaha — naam confirm hai?
- Message chat me asal me nazar aya?
- Text me kuch aisa to nahi jo User ne nahi kaha tha?

## Margus team me kaun kya kare
- **Margus**: `whatsapp_message` / `whatsapp_file`; Telegram = telegram-web (Doer).
- User ka faisla (2026-12-08) is skill ke sath: User ne KHUD contact + matn bol kar "bhej do" kaha = wahi manzoori hai (exact text wohi jo us ne bola). Margus/Hermes ka likha matn = pehle exact text dikhana LAZMI.
- Code ki hifazat: bhejne wala matn User ke "bhej" wale jumle se na mile to code khud rok kar poochhwata hai. Group ko bhejna = hamesha double-check + User ka saaf hukm.
