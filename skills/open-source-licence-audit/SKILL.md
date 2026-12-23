---
name: open-source-licence-audit
description: Audit an open-source tool's licence from its actual LICENSE file before lifting or selling it — code licence, trademark and dependencies are separate questions.
---

# Open-Source Licence Audit — uthane/bechne se pehle licence ki parakh

## Kab istemal ho
- Koi open-source tool/repo uthane, apne software me lagane ya bechne ka sochne se pehle.
- Koi reel/video kisi tool ko "free/open-source" keh kar pesh kare aur us par amal karna ho.

## Pakke usool
1. **Licence asal LICENSE file se parho** — README ka dawa, video ki baat ya kisi ki summary saboot nahi. Repo ke andar ki asal LICENSE file hi faisla hai.
2. **Code licence aur naam/trademark alag hain** — code istemal ki ijazat ka matlab product ka NAAM istemal ki ijazat nahi. Apna brand lazmi hai, asal naam kahin nahi rahega.
3. **Har hisse ka licence alag ho sakta hai** — code ek licence, docs/spec dusra, model weights teesra. Teeno alag alag parkho.
4. **Dependencies bhi parkho** — asal tool saaf ho lekin us ki dependency copyleft (GPL/AGPL) ho to masla ban sakta hai. Project ke NOTICE/credits bhi dekho.
5. **"Open-source" marketing par bharosa nahi** — kuch projects khud ko open-source kehte hain lekin licence me pabandiyan hoti hain (branding, multi-tenant, commercial). Asal mutan parho.
6. **Verdict saboot ke sath** — licence ka naam, file ki jagah, aur shartein (notices rakhna waghera) report me lazmi hon.
7. **Band/proprietary cheez bina ijazat nahi** — jo open-source nahi, use uthana mana hai; ijazat User khud lega.

## Tareeqa
1. Asal repo/site par jao aur LICENSE file kholo — poora mutan parho.
2. Licence ki qisam tay karo: permissive (MIT/Apache) hai ya copyleft/pabandi wali.
3. Naam/logo/trademark ki shartein alag se dekho.
4. Docs, spec aur model weights ke licences alag check karo.
5. Dependencies/NOTICE par ek nazar — copyleft ghusa hua to nahi.
6. Verdict banao: saaf hai / shartein ke sath saaf hai / mana hai — saboot (file + shartein) ke sath.
7. Shartein hon (masalan LICENSE/NOTICE rakhna) to wo amal ki fehrist me saaf likho.

## Kabhi nahi
- README ya video ke "open-source hai" kehne par uthana shuru kar dena.
- Kisi aur ki audit summary par andha bharosa — asal file khud parho.
- Asal product ka naam/logo apne software me rakhna.
- Weights/docs ka licence check kiye baghair code wala verdict sab par lagana.
- Band (proprietary) cheez bina ijazat uthana.

## Aakhri parakh
- Asal LICENSE file khud parhi hai?
- Naam/trademark ki baat alag se check hui hai?
- Docs/weights/dependencies ke licences bhi dekhe hain?
- Verdict saboot aur shartein ke sath likha hai?

## Margus team me kaun kya kare
- **Hermes**/Claude Code: repo ki asal LICENSE file, dependencies, trademark - report saboot ke sath. Margus kuch install nahi karta.
