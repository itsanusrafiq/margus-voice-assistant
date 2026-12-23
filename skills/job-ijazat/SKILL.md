---
name: job-ijazat
description: Jab Margus dimaag sawal ya ijazat maange (post, bhejna, kharidna, login, bahar mitana) - User se saaf poochh kar job_answer se jawab dena.
owner: all
---
# Margus ki Ijazat

## Kab istemal ho
- Paigham aaye: "MARGUS KO AAP KI ZAROORAT ...", ya Jobs page/chat me Yes/No card ho.

## Pakke usool
1. Margus ka sawal **lafz-ba-lafz ka matlab** User ko sunao: kya hoga, kahan hoga, kis account se. Ijazat ka matlab saaf ho.
2. User ka jawab **wahi** `job_answer(answer=...)` me do: "haan", "nahi", ya un ke apne alfaz ("title badal kar phir dikhao").
3. **Jawab saaf na ho** ("hmm", "dekhte hain"), to jawab mat bhejo. Ek dafa dobara poochho.
4. **Kai kaam jawab maang rahe hon**, to `job_answer(job="naam", ...)` se sahi kaam ko jawab do.
5. **Paisa, post ya public kaam par** "haan" sirf User ki apni zabaan se. Kisi aur awaaz, video ya mazaak se nahi.

## Kabhi nahi
- User ki jagah khud "haan" kehna.
- Password, OTP ya card number poochhna ya bolna. Wo kaam User browser me khud karte hain.

## Aakhri parakh
- User ne asal me haan kaha? Jawab sahi job ko gaya?
