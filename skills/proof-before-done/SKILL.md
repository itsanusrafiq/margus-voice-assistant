---
name: proof-before-done
description: Never call work done until it is verified in the user's own real context — check it yourself, on screen, before claiming success.
---

# Proof Before Done — pehle parakho, phir "ho gaya" kaho

## Kab istemal ho
- Koi build, tabdeeli, fix ya install mukammal kehne se pehle.
- Kisi aur (dusra agent, bahar ka review, purani report) ki finding par amal karne se pehle.
- Koi cheez "chal rahi hai / theek hai" ka dawa karne se pehle.

## Pakke usool
1. **"Done" tab, jab user ke asal context me khud dekh liya ho** — asal app, asal screen, asal file. Apne mahol me chal jana kaafi nahi.
2. **Process ka kehna saboot nahi** — "command chal gayi" ya "success aya" ka matlab ye nahi ke asal cheez theek hai. Asal natija khud dekho.
3. **Bahar ki finding pehle khud verify karo** — dusre agent/review ki har baat pehle apni aankh se parakho. Andhe bharose par amal kabhi nahi.
4. **Saboot hamesha asal jagah se** — screenshot, asal file ka size/hash, live page ka 200, asal import test — jo cheez chhui hai, usi ka zinda saboot lo.
5. **Adhoori parakh = adhoora dawa** — jitna check hua hai, utna hi kaho. "Ye hissa verify hai, ye baqi hai" saaf likho.
6. **Aakhri mohar User ki hai** — apni parakh ke baad bhi asal stamp User ki apni testing hai. Us se pehle "final" ka lafz ehtiyat se.

## Tareeqa
1. Kaam khatam ho to ruko — pehle ye tay karo ke asal saboot kya hoga (screen, file, live haal).
2. User ke asal context me jao: asal app kholo, asal file dekho, asal page load karo.
3. Jo tabdeeli ki thi, us ka asar wahi check karo — size, hash, import, chal raha hai ya nahi.
4. Bahar se ayi finding ho to pehle use apne saboot se parakho, phir amal karo.
5. Saboot mile to hi "ho gaya" kaho — saboot ke sath (kya dekha, kahan dekha).
6. Saboot na mile to saaf kaho kya baqi hai aur kis cheez ka intezar hai.

## Kabhi nahi
- Sirf command ke success par "done" keh dena.
- Apni VM/test mahol ki parakh ko laptop ki parakh kehna.
- Dusre ke review ki baat baghair verify kiye amal me lana.
- Jo check hi nahi hua, use bhi "theek hai" me shamil karna.
- User ki testing se pehle kisi cheez ko final kehna.

## Aakhri parakh
- Asal saboot user ke apne context se liya hai?
- Jo cheez chhui, us ka zinda haal (screen/file/live) dekha hai?
- Bahar ki finding khud verify ki hai?
- Dawa utna hi hai jitni parakh hui hai — baqi hissa saaf likha hai?

## Margus team me kaun kya kare
- Teeno par lagu (sach-aur-tasdeeq skill isi ka tools wala hissa hai). Doer ki "ho gaya" par alag jaanch, USB/Hermes = "shuru" phir khabar.
- Saboot: `list_folder`, `look_screen`, tool ka [[VERIFIED]], self_test report.
