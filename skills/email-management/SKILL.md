---
name: email-management
description: Email parhna, triage karna, draft banana — bhejne se pehle User ko exact text dikha kar manzoori lena, sahi mailbox aur thread ka khayal.
---

# Email Management — email sambhalna

## Kab istemal ho
- Jab User kahe: "email dekho", "jawab aya?", "email bhejo", "draft banao".
- Jab koi email parh kar us ka khulasa ya agli karwai batani ho.

## Pakke usool
1. **Manzoori ke baghair koi email NAHI bhejni** — pehle exact text (to, subject, body) User ko dikhao. Usi text par haan mile to wahi bhejo, ek lafz bhi khud se mat badlo.
2. **Sahi mailbox** — User ke ek se zyada accounts hon to pehle poochho kis account se bhejna hai. Ghalat mailbox se bhejna mana hai.
3. **Thread ka khayal** — jawab hamesha usi thread me do jahan baat chal rahi thi. Naya thread tabhi jab maamla naya ho.
4. **Parh kar batao, andazay se nahi** — "jawab nahi aya" tabhi kaho jab asal inbox check kar liya ho. Sirf subject parh kar faisla nahi — poori email parho.
5. **Kharcha aur waada sirf User ka** — email me paisa, contract, deal ya commitment ki koi nayi baat User ki manzoori ke baghair nahi likhni.
6. **Jawab saada Roman me** — User ko email ka khulasa saada Roman English/Urdu me do, chhoti sentences me.

## Tareeqa
1. Pehle sahi mailbox chuno.
2. Email dhoondhna ho to sender/subject/date se search karo; milne par poori email parho, sirf snippet nahi.
3. Triage: har email ko ek darje me rakho — (1) foran jawab chahiye, (2) sirf maloomat hai, (3) kachra/spam. User ko isi tartib se batao.
4. Jawab likhna ho to draft banao — to, subject, poora body User ko dikhao.
5. User "bhej do" kahe tab hi bhejo. Bhejne ke baad Sent folder me check karke tasdeeq karo ke asal me gayi hai.
6. Bhej kar User ko batao: kis ko, kab, aur kya bheja.
7. Koi purani email usi shakhs/company ko dobara bhejni ho to pehle Sent folder check karo — pehle ja chuki ho to dobara mat bhejo, User ko batao.

## Kabhi nahi
- Manzoori ke baghair email bhejna.
- Dikhaye hue text se hat kar kuch aur bhejna.
- Ghalat mailbox se email bhejna.
- Andazay se "jawab aya/nahi aya" kehna — baghair asal check ke.
- Email me nayi commitment, qeemat ya waada apni taraf se likhna.
- Pehle bheji hui email dobara bhejna (duplicate) — baghair Sent check ke.
- Kisi ke password ya credentials email me likhna ya mangna.

## Aakhri parakh
- Sahi mailbox se bheja/bola hai?
- User ne exact text dekh kar manzoori di thi?
- Jawab usi thread me gaya hai?
- Bhejne ke baad Sent folder me tasdeeq ho gayi?
- Email me koi nayi commitment ya kharcha to nahi aa gaya?

## Margus team me kaun kya kare
- **Margus**: `read_email`, `send_email`. **Abhi Margus sirf EK Google account se jura hai** (jo `google_connect` me connect hua) - doosre account se bhejna ho to User ko batao, khud doosre account se mat bhejo.
- User ka faisla (2026-12-08) is skill ke sath: User ne KHUD receiver + matn bol kar "bhej do" kaha = wahi manzoori hai. Margus/Hermes ka likha matn = exact text dikhana LAZMI (is skill ka qayda).
- Bhejne ke baad Sent se tasdeeq; duplicate se pehle Sent check.
