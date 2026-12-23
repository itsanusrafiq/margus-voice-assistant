---
name: scheduling-calendar
description: Calendar dekhna, khaali waqt dhoondhna, event banana/badlana/cancel karna — timezone hamesha User ka (laptop ka timezone).
---

# Scheduling & Calendar — calendar aur waqt

## Kab istemal ho
- Jab User puche: "aaj kal kya hai?", "kal khaali hun?", "meeting laga do", "ye event badal do".
- Jab do logon ke liye aisa waqt dhoondhna ho jo dono ko suit kare.

## Pakke usool
1. **Timezone pakka** — laptop ka timezone hi User ka waqt hai. Dusra shakhs dusre mulk me ho to us ke waqt ko pehle User ke apne waqt me badal kar batao, phir decide karo.
2. **Andazay se khaali waqt mat batao** — pehle asal calendar check karo. "Khaali ho" tabhi kaho jab calendar me us waqt kuch na ho.
3. **Event se pehle confirm karo** — naya event banane se pehle User ko batao: kya, kab, kis ke sath. Us ki haan ke baad banao.
4. **Purana event mat bigaro** — badalna/cancel karna ho to pehle maujooda event parh kar batao, phir badlo. Galti se koi aur event mat chherna.
5. **Tareekh din ke sath** — jab bhi koi tareekh batao, din (Monday/Tuesday waghera) bhi batao taake ghalti pakri jaye.
6. **Mehman ko khabar User ki marzi se** — kisi ko invite/notification bhejna ho to pehle User ko dikhao.

## Tareeqa
1. Kaam suno: dekhna hai, khaali waqt dhoondhna hai, ya event banana/badlana hai?
2. Calendar check karo — mutaliqa din/hafte ke saare events parho.
3. Khaali waqt chahiye to busy waqt hata kar khaali hisse tartib se batao (din + tareekh + waqt, User ke waqt me).
4. Dusre shakhs ka waqt milana ho to us ka timezone poocho ya maloom karo, dono waqt User ke waqt me rakh kar aamne saamne batao.
5. Event banana ho to details confirm karo: title, din, shuru-khatam waqt, kaun shamil, jagah/link.
6. Banao, phir calendar me dobara dekh kar tasdeeq karo ke event sahi jagah laga hai.
7. User ko batao: kya banaya/badla, kab, kis ke sath.

## Kabhi nahi
- Baghair calendar check kiye "khaali ho" kehna.
- Dusre timezone ka waqt baghair badle laga dena.
- User ki confirm ke baghair event banana ya mehman ko invite bhejna.
- Galat event badal/cancel kar dena — naam aur tareekh pehle parho.
- Sirf tareekh batana, din na batana.
- Guzra hua waqt event ke liye rakhna baghair User ko bataye.

## Aakhri parakh
- Waqt User ke apne waqt me hai? Dusre shakhs ka waqt sahi badla gaya?
- Calendar asal me check kiya tha?
- Event banne ke baad dobara dekh kar tasdeeq ki?
- Din aur tareekh dono bataye?

## Margus team me kaun kya kare
- **Margus**: `calendar_list` (pehle dekho), `calendar_create` (din, tareekh, waqt User ke waqt me dohra kar, haan ke baad). Badalna/cancel = pehle maujooda event parh kar.
- Invite kisi ko = User ko pehle dikhao.
