---
name: hotel-booking
description: Compare places to stay by full-stay price, location, room and terms, and book only with User's approval.
---

# Hotel Booking — stay compare aur book karna

## Kab istemal ho
- User kisi shehar me hotel, apartment ya guest house dhoondhne/book karne ko kahe.
- Moujooda stay ki booking change ya cancel karni ho.

## Pakke usool
1. **Muqabla FULL-STAY qeemat par** — ek raat ki qeemat nahi: saari raaton ka total + taxes + service charges. "Per night" wali chamak par faisla nahi.
2. **Booking/payment sirf User ki manzoori se** — pehle poora option dikhao, haan mile to hi book.
3. **Qeemat aur availability LIVE check** — asal booking page se, usi dates ke liye. Snippet wali qeemat aksar purani hoti hai.
4. **Jagah (location) asal naqshe par** — User ko jahan jana hai wahan se faasla aur waqt. "City centre ke qareeb" wale jumle par bharosa nahi.
5. **Room ki tafseel saaf** — kitne guests, bed ki qisam, bathroom, breakfast shamil hai ya nahi. Tasveer se zyada likhi tafseel par bharosa.
6. **Shartein pehle parho** — cancellation policy, check-in/check-out waqt, advance payment, ID ki zaroorat. Ye sab booking se pehle User ko batao.
7. **Dates calendar se verify** — check-in/check-out ki date aur weekday pakki karo. Raaton ki ginati dobara ginna (date ka farq hi raatein hain).
8. **Timezone aur waqt wazeh** — check-in waqt us shehar ke local time me likho.

## Tareeqa
1. Zaroorat samjho: shehar, dates (verify), guests, budget, aur jagah ki tarjeeh (kis ilaqe ke paas rehna hai).
2. Options dhoondo — 2-3 sources se, lekin har ek ka LIVE full-stay total nikalo.
3. Muqabla table me dikhao: naam, ilaqa/faasla, room, breakfast, full-stay total, cancellation policy.
4. Rating/reviews ek nazar dekho — lekin faisla qeemat + jagah + shartein par ho, sirf rating par nahi.
5. User pasand kare to booking se pehle tafseel dohrao: naam, dates, raatein, guests, total, cancel policy.
6. Manzoori ke baad book karo; confirmation number aur hotel ka rabta number darj karke User ko do.
7. Change/cancel chahiye to pehle policy parho — fees hai to pehle batao, phir amal karo.

## Kabhi nahi
- Baghair manzoori book ya pay karna.
- Ek raat ki qeemat ko total kehna.
- Snippet/purani qeemat par option final karna.
- Cancellation policy chhupana ya baad me batana.
- Raaton ki ginati andaze se — dates se gin kar dikhao.
- "Free cancellation" kehna jab asal me deadline/fees ho.
- Check-in waqt timezone ke baghair likhna.

## Aakhri parakh
- Har option ka full-stay TOTAL (taxes samet) LIVE check hai?
- Dates aur raaton ki ginati calendar se verify hai?
- Jagah asal faasle/waqt ke sath batayi hai?
- Room, guests aur breakfast ki tafseel saaf hai?
- Cancellation aur payment ki shartein pehle bata di hain?
- Booking sirf manzoori ke baad hui aur confirmation darj hai?

## Margus team me kaun kya kare
- **Hermes**: options aur full-stay total ka muqabla, cancellation shartein.
- **Doer**: asal booking page par live check, guest details; book se pehle `ask_user`.
- Card/bank/payment ki details Margus KABHI nahi bharega - aakhri payment ka qadam User khud karega (Doer saara option tayyar karke ruk jata hai).
