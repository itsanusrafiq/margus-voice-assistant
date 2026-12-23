---
name: interface-design
description: Every new software or panel is a standalone desktop window that looks like a real product — portions, tabs, cards and proper scale, approved by sample first.
---

# Interface Design — apni window, asal product jesa design

## Kab istemal ho
- Naya software, panel ya tool banate waqt.
- Kisi maujooda screen me naya hissa/panel jorte waqt.
- Sample/mockup banate aur User ki mohar lete waqt.

## Pakke usool
1. **Har naya software apni alag desktop window me hoga** — browser page kabhi nahi, jab tak User khud waisa na kahe.
2. **Sirf "chal raha hai" kaafi nahi** — interface DEKHNE me bhi asal product jesa hona chahiye: alag portions/tabs, cards, saaf spacing, sahi tarteeb.
3. **Lambi fehrist wala design reject hai** — settings/cheezein ek lambi list me phenkna design nahi. Hisse banto: tabs, cards, groups.
4. **Sample ki mohar = layout + scale dono** — mohar sirf tartib ki nahi; font size, button size, panel ki chaurai, ek screen par kitni cheezein (density) — ye sab bhi mohar me shamil hai.
5. **Live build sample jesa hi hoga** — sample se bara/chunky ban jaye to wo "wahi cheez" nahi. Deploy se pehle sample aur live ke screenshots aas-paas rakh kar scale milao.
6. **Har action ka nateeja wahi nazar aye** — button chale to us ka natija usi jagah list/soorat me dikhe, aur agla qadam wahi se ho.
7. **Naam har jagah apna** — interface me kisi teesri party ka naam nahi rahega.

## Tareeqa
1. Pehle poora design socho: kaun se portions honge, kya tabs me jayega, kya cards me.
2. Sample/mockup banao — asal scale par (font, button, panel widths asal size ke).
3. User ki mohar lo — layout ke sath scale/density par bhi.
4. Build mohar-shuda sample ke hisaab se karo; apni marzi se scale mat badlo.
5. Deploy se pehle sample aur live ke screenshots aas-paas rakh kar muqabla karo: rows ki tadaad, panel widths, toolbar ki unchai, tabs ki tadaad.
6. Farq mile to pehle theek karo, report baad me.
7. Har action ke sath us ka visible nateeja (list/status/"show" wala rasta) lazmi joro.

## Kabhi nahi
- Browser page ko software/panel bana kar dena.
- Saari settings ek lambi fehrist me daal dena.
- Sample chhota saaf bana kar live build chunky/bara bana dena.
- Baghair mohar ke design apni marzi se badal dena.
- Action ka nateeja chhupa kar "ho gaya" kehna.
- Interface me teesri party ka naam rehne dena.

## Aakhri parakh
- Ye apni alag desktop window hai, browser page nahi?
- Design portions/tabs/cards me banta hai — asal product lagta hai?
- Live ka scale sample se milta hai (screenshots ka muqabla hua)?
- Har action ka nateeja screen par nazar ata hai?

## Margus team me kaun kya kare
- Ye qaide Claude Code / Hermes ke liye jab koi naya software/panel banaye: alag desktop window, sample ki mohar (layout + scale), live build sample jesa.
- Margus ka apna interface (Glass) isi qaide par bana hai.
