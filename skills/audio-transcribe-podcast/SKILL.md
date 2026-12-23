---
name: audio-transcribe-podcast
description: Audio/video recordings ko hisso me transcribe karna (ruke to wahi se aage), podcast ya audio briefing banana, aur text ko awaaz me parh kar bhejna.
---

# Audio, Transcribe aur Podcast — sunna, likhna, sunana

## Kab istemal ho
- User koi recording, voice note, video ya meeting ki audio de aur us ka text chahiye ho.
- Kisi topic par podcast episode, briefing ya narrated khulasa banana ho.
- Likha hua text awaaz me parh kar voice note/audio file ki soorat me bhejna ho.

## Pakke usool
1. **Lambi recording hisso (chunks) me** — poori file ek sath nahi. Har hisse ka text alag mehfooz karo, phir joro.
2. **Ruk jaye to WAHEEN se dobara** — jo hissa ho gaya wo dobara nahi hoga. Bookmark rakho: kitne minute tak ho gaya.
3. **Transcript me apni baat mat milao** — jo bola gaya wahi likho. Samajh na aye to [samajh nahi aya] likho, khud se lafz mat bharo.
4. **Bolne wale alag rakho** — do ya zyada log hon to kaun bol raha hai, jahan pata chale wahan nishan lagao; shak ho to andaza mat lagao.
5. **Podcast pehle research, phir script** — topic par pehle sahi maloomat, phir script, phir awaaz. Script User ko dikhana ho to pehle dikha do.
6. **Bani hui cheez file ki soorat me wapas do** — transcript file + audio file, dono. Sirf "ho gaya" nahi.
7. **Awaaz saaf aur qudrati** — parh kar bhejni ho to jumle chhote rakho taake awaaz me saans aur waqfa sahi aye.

## Tareeqa
1. File ki lambai dekho. Chhoti ho to ek hisse me, lambi ho to chunks ka plan banao aur bookmark file rakho.
2. Har chunk transcribe karo, text usi waqt file me save karo — memory me mat rakho.
3. Beech me ruk jaye to bookmark se aage wala chunk chalao, peeche wala dobara nahi.
4. Saare chunks jor kar ek saaf transcript banao — timestamps rakhne hon to har chunk ke sath time likho.
5. Podcast/briefing ho to: research → script → User ki manzoori (agar manga ho) → awaaz record → file.
6. Text parh kar bhejna ho to text ko bolne wale jumlo me todo, awaaz banao, sun kar parakho, phir bhejo.
7. Aakhir me do: transcript/audio file + ek chhota khulasa chat me.

## Kabhi nahi
- Ruki hui transcription ko shuru se dobara chalana jab ho chuka hissa mehfooz ho.
- Na samajh ane wali baat khud se bana kar transcript me likhna.
- Bolne wale ka naam andaze se lagana.
- Script/research ke baghair seedha podcast ki awaaz bana dena.
- Audio bani hai to sirf "ho gaya" kehna — file wapas do.

## Aakhri parakh
- Transcript asal boli hui baat hai — meri taraf se kuch nahi mila?
- Ruka hua kaam bookmark se aage barha, shuru se nahi?
- Transcript aur audio — dono files User ko mil gayi?
- Awaaz sun kar parakhi — saaf aur samajh ane wali hai?

## Margus team me kaun kya kare
- **Hermes** (terminal): lambi audio ko ffmpeg se hisson me todna, har hisse ka text file me (bookmark ke sath). Margus ke paas offline whisper.cpp maujood hai (installed Margus\whispercpp).
- Awaaz banana: Hermes ka text_to_speech (Edge TTS, free). Script pehle User ko (agar manga ho).
- Bani hui transcript/audio files Desktop par ek folder me, raasta User ko; khulasa chat me.
