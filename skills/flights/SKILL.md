---
name: flights
description: Find and compare flights by total price and travel time, book only with User's approval, and check live status, delays and gates for booked flights.
---

# Flights — dhoondhna, book karna, status check

## Kab istemal ho
- User flight dhoondhne, compare karne ya book karne ko kahe.
- Booked flight ka status, delay, gate ya cancellation check karna ho.

## Pakke usool
1. **Booking/payment sirf User ki manzoori se** — pehle poora option dikhao (airline, waqt, total qeemat), haan mile to hi book karo.
2. **Muqabla total qeemat par** — sirf base fare nahi: taxes, baggage, seat aur baqi charges mila kar asal total. Sasti dikhne wali flight aksar aakhir me mehngi nikalti hai.
3. **Waqt bhi ginna hai** — kul safar ka waqt, layover ki lambai, aur raat bhar ki pareshani. Behtareen option = total qeemat + waqt dono ka hisaab.
4. **Availability aur qeemat LIVE check** — asal airline/booking page se. Search snippet par faisla kabhi nahi.
5. **Dates/weekday calendar se verify** — rawangi aur wapsi ki date, weekday ke sath.
6. **Timezone wazeh** — har waqt us shehar ke local time me likho aur shehar ka naam sath do (masalan "depart 09:15 Dubai local time"). Date badalne wali (raat wali) flights par khaas dhyan.
7. **Booked flight ka status LIVE check** — delay, gate, terminal — airline ke asal source se, purani khabar par nahi.
8. **Passenger details bilkul durust** — naam ki spelling ID/passport jesi hi. Ek harf ki ghalti bhi masla ban sakti hai.

## Tareeqa
1. Zaroorat samjho: kahan se kahan, date (calendar verify), kitne passengers, cabin, baggage ki zaroorat.
2. Options dhoondo — airline ki apni site ko tarjeeh do, sath 1-2 aur sources.
3. Har option ka LIVE total nikalo: fare + taxes + baggage + charges.
4. Behtareen 2-3 options table me dikhao: airline, departure/arrival (local time + timezone), duration, layover, total qeemat.
5. User pasand kare to booking se pehle ek dafa saari tafseel dohra kar sunao/dikhao — naam, date, waqt, qeemat.
6. Manzoori ke baad book karo aur confirmation (PNR/booking reference) foran darj karke User ko do.
7. Safar ke din (ya User kahe to) live status check karo: on time/delay, gate, terminal — aur koi tabdeeli ho to foran batao.

## Kabhi nahi
- Baghair manzoori book ya pay karna.
- Sirf base fare dikha kar "sasti flight" kehna.
- Snippet wali qeemat par option final karna.
- Timezone ke baghair departure/arrival likhna.
- Layover ka waqt chhupana ya kul duration ghalat batana.
- Naam ki spelling andaze se likhna — document se mila kar likho.
- Purani status khabar ko live keh kar batana.

## Aakhri parakh
- Har option ki qeemat LIVE aur TOTAL hai (baggage/taxes samet)?
- Dates aur weekday calendar se verify hain?
- Har waqt local time + shehar ke sath likha hai?
- Booking se pehle User ko poori tafseel dikha kar manzoori li?
- Confirmation/PNR darj hai aur User ko mil gaya?
- Status bataya hai to wo abhi ka LIVE check hai?

## Margus team me kaun kya kare
- **Hermes**: options dhoondhna aur total (taxes+baggage) + kul waqt ka muqabla, timezone ke sath.
- **Doer**: chuna hua option asal airline/booking site par live check, passenger details bharna (naam document se). Book/pay se pehle `ask_user`.
- Card/bank/payment ki details Margus KABHI nahi bharega - aakhri payment ka qadam User khud karega (Doer saara option tayyar karke ruk jata hai).
