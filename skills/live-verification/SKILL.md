---
name: live-verification
description: Verify prices, stock, availability and status from the actual live source — never from stale search results.
---

# Live Verification — asal live source se parakh

## Kab istemal ho
- Kisi cheez ki qeemat, stock, availability ya maujoodgi check karni ho.
- Kisi page/status ka haal janna ho: video public hai ya draft, order gaya ya nahi, cheez site par hai ya nahi.
- Koi purani maloomat par faisla hone wala ho.

## Pakke usool
1. **Live source hi saboot hai** — qeemat/stock/status ka dawa sirf asal live page ya asal system se check karke hoga.
2. **Search results purane ho sakte hain** — search snippet ki qeemat ya "available/sold out" wali baat par kabhi pakka dawa nahi karna.
3. **Platform ki cheez, usi platform ke apne search se** — YouTube ki cheez YouTube ke andar se, kisi site ki cheez usi site ke andar se parkho. Aam web search ka khaali nateeja "nahi hai" ka saboot NAHI hai.
4. **Page ki apni date dekho** — page par jo published/updated date likhi hai, wahi us ki taaza hone ka andaza hai. Aaj kholna matlab aaj ki baat nahi.
5. **Ek dafa fail = khatam nahi** — page na khule ya block aye to dusra tareeqa/source try karo, phir bhi na ho to saaf kaho ke live check nahi ho saka.
6. **Live check na ho sake to dawa bhi nahi** — "check nahi ho saka, ye baat verify karni baqi hai" kehna hai; andaze ko live haal nahi kehna.

## Tareeqa
1. Pehle tay karo ke asal live source kya hai (asal product page, asal dashboard, platform ka apna search).
2. Wahi source kholo aur asal haal parho — qeemat, stock, status, date.
3. Page par dikhne wali date/published stamp note karo.
4. Zaroor ho to dusre live source se cross-check karo.
5. Jawab me saaf likho: kya mila, kis source se, aur wo source kitna taaza hai.
6. Live source na mile to dono koshishon ke baad saaf kaho ke live parakh baqi hai.

## Kabhi nahi
- Search snippet dekh kar "available hai" ya "sold out hai" keh dena.
- Aam web search khaali ane par "ye cheez maujood nahi" kehna.
- Purane cached page ko aaj ka haal kehna.
- Live check fail hone par andaze se status bata dena.
- Ek hi fail par ruk jana — dusra tareeqa lazmi try karna.

## Aakhri parakh
- Dawa asal live source se check karke kiya hai?
- Source ki date/taaza hona jawab me saaf hai?
- Platform wali cheez usi platform ke andar se parakhi hai?
- Agar live check nahi ho saka, to wo baat imaandari se kahi hai?

## Margus team me kaun kya kare
- Teeno par lagu. Taaza fact = `google_answer` (tareekh ke sath) ya asal page `read_webpage`/Doer. Snippet par dawa nahi.
- Fail ho to doosra tareeqa; phir bhi na ho to "live check nahi ho saka".
