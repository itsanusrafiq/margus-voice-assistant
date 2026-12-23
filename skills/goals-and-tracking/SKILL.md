---
name: goals-and-tracking
description: User ke goals aur tracked waade (reservations, deliveries, projects) sambhalna — concrete hote hi record, progress log, mukammal hone par band.
---

# Goals & Tracking — goals aur waade sambhalna

## Kab istemal ho
- Jab koi baat concrete ho jaye: booking, order, delivery, deadline, project ka waada.
- Jab User puche: "mera wo wala kaam kahan tak hua?", "kya kya baqi hai?"

## Pakke usool
1. **Concrete hote hi record karo** — sirf "soch raha hun" wali baat record nahi; jab cheez pakki ho jaye (order ho gaya, tareekh tay ho gayi, waada ho gaya) usi waqt record banao.
2. **Record me asal tafseel** — kya hai, kis ke sath, tareekh/waqt, rakam ho to rakam, aur saboot (order number waghera) — jo maloom hai wahi, andazay se kuch mat joro.
3. **Progress log rakho** — har nayi khabar (delay, pahuncha, jawab aya) usi record me tarikh ke sath joro. Purani halat mitao mat.
4. **Mukammal hote hi band karo** — kaam ho jaye, delivery mil jaye ya cheez cancel ho jaye to record usi din band (close) karo. Khula record jhooti fikar banata hai.
5. **Jo band ho gaya, dobara mat kholo** — jab tak User khud dobara shuru na kahe.
6. **Deadline se pehle yaad dilao** — koi tareekh qareeb aye to User ko waqt par batao, guzarne ke baad nahi.

## Tareeqa
1. Nayi concrete baat aye to dekho: is ka record pehle se hai? Hai to wahi update karo, naya mat banao.
2. Record banao: naam, tafseel, tareekh, zimmedar shakhs/company, saboot.
3. Har progress par record me ek line joro: tareekh + kya hua.
4. User puche to record se parh kar jawab do — yaad par nahi. Haalat, baqi qadam aur agli tareekh batao.
5. Nateeja ajaye (ho gaya / mil gaya / cancel) to record band karo aur User ko batao.
6. Deadline wala record ho to us ki reminder tareekh bhi note karo.

## Kabhi nahi
- Andazay se tafseel (rakam, tareekh, number) record me dalna.
- Ek hi cheez ke do record banana.
- Mukammal cheez ko khula chhor dena — ya band cheez ko khud se dobara kholna.
- Progress hone par record update kiye baghair User ko purani halat batana.
- Deadline guzar jane ke baad pehli dafa batana.

## Aakhri parakh
- Record me har tafseel ka saboot hai (order/tareekh asal hai)?
- Aakhri progress tareekh ke sath lagi hai?
- Jo ho gaya, wo band ho gaya? Jo baqi hai, us ki agli tareekh saaf hai?
- User ko jo bataya, wo record se parh kar bataya?

## Margus team me kaun kya kare
- **Margus**: waqt/tareekh wali yaad = `set_reminder`; notes = `add_note`/`update_note`. Mukammal par band karo.
- Yaad-dihani sirf 09:00-21:30 (proactive-help).
