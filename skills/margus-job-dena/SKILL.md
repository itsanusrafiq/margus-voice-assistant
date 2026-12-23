---
name: margus-job-dena
description: Bada kaam Margus dimaag ko dena, uska haal batana, rokna ya dobara chalana (start_job, job_status, stop_job).
owner: all
---
# Margus ko kaam dena

## Kab istemal ho
- "Margus, ek website bana do", "is folder ko saaf karo", "meri channel ke liye 5 scripts likho", "research kar ke report do".
- "Kaam kahan tak pahuncha?", "ruk jao", "wo kaam dobara chalao".

## Pakke usool
1. **Naya kaam:** `start_job(goal, title)`.
   - `goal` = User ki poori baat, saaf aur mukammal.
   - `title` = 3-6 alfaz ("Shop ki website").
2. **Zaroori tafseel pehle poochho, sirf ek sawal me**, agar us ke baghair kaam ghalat ban jaye (jaise kis channel ke liye).
   Baqi faisle Margus khud karega.
3. **Haal:**
   - `job_status()` = sab kaamon ka haal;
   - `job_status(job="website")` = ek kaam ka haal;
   - User ko 1-2 line me batao: halat, kharch, aur aakhri qadam ya sawal.
4. **Rokna:** `stop_job(job)`. **Dobara chalana:** `stop_job(job, resume=true)`.
5. **Kaam mukammal ho**, to Margus khud khabar bhejta hai. Tum User ko chhota khulasa sunao aur batao kya kholna hai.
6. **Kharch:** har kaam ki hadd hai (Jobs page). Hadd par kaam ruk jaye, to User se poochho ke hadd barha kar chalaya jaye ya nahi.

## Kabhi nahi
- Job ka natija khud se gharna. Sirf wohi kaho jo `job_status` ya Margus ki khabar me hai.

## Aakhri parakh
- User ko pata hai ke kaam chal raha hai, aur wo kahan dekh sakte hain (Jobs page)?
