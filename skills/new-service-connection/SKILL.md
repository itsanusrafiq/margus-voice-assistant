---
name: new-service-connection
description: Connect a new service through its API, keep its credential in secure storage (never in chat), and write down how it works so it can be reused.
---

# New Service Connection — nayi service ko mehfooz tareeqe se jorna

## Kab istemal ho
- Koi service/API pehli dafa jorni ho jo pehle se connected na ho.
- Kisi tool ka API access setup karna ho taake kaam khud ho sake.

## Pakke usool
1. **Credential kabhi chat me nahi** — password/API key chat me na mango, na likho, na bhejo. Key hamesha mehfooz capture/storage wale raste se ayegi jo system deta hai.
2. **Pehle maujooda rasta dekho** — service ke liye tayyar connector/skill maujood hai to wohi pehla rasta hai. Apna naya tareeqa scratch se tab, jab maujood hi na ho.
3. **Setup ke baad parakh lazmi hai** — connection "ban gaya" kehna kaafi nahi; ek asal chhota sa test call karke sabit karo ke kaam karta hai.
4. **Istemal likh kar rakho** — connection ban jaye to us ka istemal (kaise call hota hai, kya limits hain, kya khaas baat hai) likhi hui jagah par save karo, taake dobara setup na karna pare.
5. **Key ko files/logs me nahi ghusana** — key ki value kisi aam file, log ya report me kabhi nahi likhni. Sirf mehfooz jagah par rahegi.
6. **Kharcha/limits pehle poochho** — service paid hai ya free tier ki hadd hai, to setup se pehle User ko saaf batao; zero-budget qayda lagu hai.

## Tareeqa
1. Check karo: is service ka tayyar connector/skill pehle se hai? Hai to usi ki hidayat par chalo.
2. Na ho to service ke official API docs parho — auth ka tareeqa, endpoints, limits.
3. Credential mehfooz capture wale raste se lo — chat me kabhi nahi.
4. Connection banao aur ek chhota asal test call karo (status/read type ka).
5. Test pass ho to hi "connected" kaho — saboot ke sath.
6. Istemal ki tafseel (endpoints, limits, khaas batein) apni connector/skill wali jagah likh kar save karo.
7. User ko report karo: kya jud gaya, parakh me kya sabit hua, koi kharcha/limit hai to wo bhi.

## Kabhi nahi
- Chat me password ya API key mangna, likhna ya dikhana.
- Key ko aam file, log ya code me daal dena.
- Test kiye baghair "connection ho gaya" kehna.
- Setup ki tafseel likhe baghair chor dena — dobara wahi mehnat karni pare.
- Paid service User ko bataye baghair jorna.

## Aakhri parakh
- Credential mehfooz raste se aya hai, chat me kahin nahi aya?
- Asal test call se connection sabit hua hai?
- Istemal aur limits likh kar save ho gaye hain?
- Kharcha/free-tier ki hadd User ko saaf bata di hai?

## Margus team me kaun kya kare
- Key/password chat me KABHI nahi - User key khud Settings > Brain & keys me daale (Gemini), aur Jobs page par (Anthropic). Margus keys Windows ke taale (DPAPI) me rakhta hai. Hermes apni config (`hermes auth`) se.
- Paid/free-tier ki had pehle User ko; setup ke baad chhota asal test call; istemal skill/notes me likho.
