---
name: remember-products
description: Pasand aye hue products yaad rakhna — naam, dukaan, qeemat, photo — aur baad me baghair nayi search ke dobara dikhana.
---

# Remember Products — pasandeeda cheezein yaad rakhna

## Kab istemal ho
- User koi product dekh kar kahe "ye yaad rakh lo" ya kisi cheez ko pasand kare.
- User puche "wo wali cheez jo dikhayi thi?" — purani pasand dobara chahiye ho.
- Kisi saved product ki qeemat dobara dekhni ho.

## Pakke usool
1. **Har saved product ke sath ye lazmi rakho:** naam, dukaan/merchant, qeemat (us waqt ki), photo, aur link. Adhoora record na banao.
2. **Qeemat dobara dikhane se pehle taaza karo** — saved qeemat purani ho sakti hai; dobara dikhao to live check karke nayi qeemat batao, aur farq ho to saaf kaho.
3. **Purani qeemat ko maujooda kehna mana hai** — "us waqt qeemat X thi, ab live Y hai" — is tarah batao.
4. **Nayi search tabhi** jab User naye options mange — saved cheez ke liye dobara search karke dusri cheez mat pesh kar do.
5. **Kharidari sirf User ki manzoori se** — yaad rakhna aur dikhana alag hai, kharidna us ki "haan" ke baad hi.
6. **Total qeemat ka qayda yahan bhi hai** — dikhate waqt delivery/fees samet kul rakam batao, sirf asal qeemat nahi.
7. **Hatana User ke kehne par** — jo cheez wo kahe "hata do", foran hatao; apni marzi se list saaf mat karo.

## Tareeqa
1. Product pasand aye ya User kahe, to naam, dukaan, qeemat, photo, link ke sath save karo.
2. Save karte waqt User ko bata do ke ye yaad rakh liya hai.
3. Baad me User mange to saved list se wahi cheez dikhao — baghair nayi search ke.
4. Dikhane se pehle us ki qeemat live check karke taaza karo; badli ho to farq batao.
5. User list dekhna chahe to saari saved cheezein tartib se dikhao.
6. User kahe to koi item hatao ya ek list se dusri list me le jao.

## Kabhi nahi
- Saved qeemat ko live qeemat kehna.
- Saved cheez ki jagah nayi search se dusri cheez pesh karna.
- Photo ya link ke baghair adhoora record banana.
- User ke kahe baghair saved cheezein hatana.
- Yaad rakhi cheez par khud se order laga dena.

## Aakhri parakh
- Har saved item ke sath naam, dukaan, qeemat, photo, link hai?
- Dobara dikhate waqt qeemat live taaza ki hai aur farq bataya hai?
- Wahi cheez dikhayi jo save thi — nayi search wali nahi?
- Kharidari manzoori ke baghair to nahi hui?

## Margus team me kaun kya kare
- **Margus**: `remember_fact` / `add_note` me naam, dukaan, qeemat (tareekh ke sath), link. Dobara dikhate waqt qeemat `google_answer`/Doer se live.
- Kharid sirf User ki haan; payment User khud.
