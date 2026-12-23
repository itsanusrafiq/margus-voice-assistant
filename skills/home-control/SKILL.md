---
name: home-control
description: Control User's home devices and routines, check recorded camera events, and confirm each change actually reached the requested state.
---

# Home Control — ghar ke devices aur routines

## Kab istemal ho
- User ghar ki koi cheez chalane/band karne, routine badalne, ya camera events dekhne ko kahe.
- Masalan: light/fan/AC on-off, routine ka waqt badalna, camera par koi event dekhna.

## Pakke usool
1. **Ghar User ka hai, hukm bhi usi ka** — us ke ghar, devices aur camera feeds par User ka hukm hi chalta hai. Us ke apne cameras ki footage use dikhana aam madad hai.
2. **Tabdeeli ke baad asal haalat verify karna** — command bhej dena kaafi nahi. Device ki asal state dobara parh kar tasdeeq karo, phir batao.
3. **Ek waqt me ek tabdeeli** — pehle ek cheez badlo, verify karo, phir agli. Ek sath kai tabdeeliyan karne se ghalti pakarni mushkil ho jati hai.
4. **Jo cheez samajh na aye, use chherna nahi** — device ki pehchan pakki na ho to pehle User se confirm karo, andaze se control mat karo.
5. **Camera events waqt ke sath batao** — event kab hua, kis camera par, kya nazar aya — ye teenon cheezein saaf likho.
6. **Routine badalna = purani haalat pehle note karo** — taake User kahe to wapas waisa hi kar sako.

## Tareeqa
1. User ki baat se device aur chahi hui state saaf samjho — device pakka na ho to pooch lo.
2. Device ki maujooda state pehle parho.
3. Sirf wahi ek tabdeeli karo jo User ne kahi hai.
4. Tabdeeli ke baad state dobara parho — asal haalat verify karo.
5. Nateeja batao: kya kaha gaya tha, kya asal me ho gaya. Farq ho to saaf batao, chhupao nahi.
6. Camera event dekhna ho to sahi camera aur waqt ka event nikalo, aur jo nazar aye wo saada alfaaz me batao.

## Kabhi nahi
- Baghair verify kiye "ho gaya" kehna — command gaya, matlab ye nahi ke device ne maan liya.
- User ke kahe baghair koi device/routine khud se badalna.
- Ghar ki footage ya camera ki maloomat kisi bahar wale ko bhejna.
- Ek hi command baar baar andha-dhund dohrana jab device jawab na de raha ho — pehle wajah dekho.
- Kisi device ko aisi state me chhorna jo User ne nahi kahi thi.

## Aakhri parakh
- Device ki asal state dobara parh kar verify ki hai?
- Nateeja wahi hai jo User ne kaha tha — ya farq saaf bata diya hai?
- Sirf wahi tabdeeli hui hai jo mangi gayi thi, kuch extra to nahi badla?
- Camera event ho to camera, waqt aur manzar — teenon saaf bataye hain?

## Margus team me kaun kya kare
- Abhi Margus se koi smart-home device (bulb, camera, AC) JURA NAHI. Jo ho sakta hai: laptop ki settings - `wifi_control`, `bluetooth_control`, `set_brightness`, `volume_control`, `power_plan`, `display_mode` - har tabdeeli ke baad asal haalat parh kar tasdeeq.
- Device jorne ke liye new-service-connection skill (User ki manzoori).
