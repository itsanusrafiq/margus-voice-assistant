---
name: media-output-gate
description: Judge a finished dub, render or edited video by measuring the actual output file against its source — never by the process log alone.
---

# Media Output Gate — bani hui file ko naap kar "ready" kaho

## Kab istemal ho
- Koi dub, render, edit ya export "ready/mukammal" kehne se pehle.
- Kisi bhi pipeline ke output ki quality parakhni ho (awaaz, sync, subtitles, music, lambaai).

## Pakke usool
1. **Asal file parkho, process ki baat nahi** — "job complete" ya log ki line saboot nahi. Output file khud kholo aur naapo.
2. **Source se muqabla lazmi hai** — output ko us ke source ke samne rakho: lambaai, awaaz ki mojoodgi, sync, subtitles ki jagah.
3. **Naap numbers me ho** — duration, file size, awaaz hai ya khamoshi, Chinese awaaz reh to nahi gayi — jo naapa ja sakta hai, naapo.
4. **Chinese awaaz ki parakh auto-detect se** — source Chinese hai to check ke liye hamesha auto-detect istemal karo; language pin karke check karna jhoote results deta hai.
5. **Ek namoona poori file ka saboot nahi** — shuru, darmiyan aur aakhir — teen jagah se parkho.
6. **Kaan-parakh aakhri mohar User ki hai** — apni naap ke baad bhi asal stamp User ke kaan hain. Us se pehle output ko "final ready" na kaho, "naap pass, tumhari parakh baqi" kaho.

## Tareeqa
1. Output file ki asal jagah aur size confirm karo — file asal me bani hai ya adhoori hai.
2. Duration naapo aur source ki duration se milao — farq ki wajah samjho.
3. Awaaz check karo: boli mojood hai, khamoshi to nahi, ghalat zaban (Chinese) to nahi reh gayi.
4. Sync parkho: boli apni jagah par hai ya aage/peeche sarki hui hai.
5. Subtitles/music jo lagna tha, wo asal output me hai ya nahi — teen jagah (shuru/darmiyan/aakhir) dekho.
6. Nateeja report karo: naap ke numbers ke sath pass/fail, aur jo masla mile us ki asal jagah (time ke sath).

## Kabhi nahi
- Sirf job ke "complete" hone par output ko ready keh dena.
- File khole baghair quality ka dawa karna.
- Chinese check ke liye language pin karke ASR chalana.
- Sirf shuru ke chand seconds dekh kar poori file pass karna.
- User ki kaan-parakh se pehle "final" ka dawa karna.

## Aakhri parakh
- Output file khud khol kar naapi hai?
- Duration aur awaaz source se milaye hain?
- Teen jagah (shuru/darmiyan/aakhir) parakh hui hai?
- Chinese awaaz ki check auto-detect se hui hai?
- Report me numbers hain, aur User ki parakh baqi saaf likha hai?

## Margus team me kaun kya kare
- **Hermes** (terminal, ffprobe/ffmpeg): output vs source - duration, awaaz, shuru/darmiyan/aakhir teen jagah; Chinese awaaz check auto-detect ASR se.
- Report me "naap pass, User ki kaan-parakh baqi" - final nahi.
