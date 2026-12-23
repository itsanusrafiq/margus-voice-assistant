---
name: usb-transfer
description: File ya folder USB (pendrive) me copy karna - naam se khud dhoond kar, peeche chalta hai, khatam par khabar.
owner: margus
---
# USB me Copy

## Kab istemal ho
- "Ye file USB me daal do", "<folder> pendrive me copy karo".

## Pakke usool
1. `copy_to_usb(path ya sirf naam, folder?)` - file khud dhoondta hai (Desktop/Documents/Downloads/Pictures/Videos ke andar tak). User se "file kahan hai" MAT poochho.
2. Copy peeche chalti hai: natija "SHURU ho gayi" aata hai - User ko "shuru ho gayi" kaho, "ho gaya" NAHI. Khatam hone par khabar khud aati hai.
3. USB na laga ho / jagah kam ho - tool saaf batata hai; wohi User ko kaho.
4. Copy hai, move nahi - asal file apni jagah rehti hai.
5. USB se laptop par laana ho to `copy_file(source=D:\\..., destination=Desktop)`.

## Kabhi nahi
- Pehle hi "ho gaya" kehna.
- USB par kuch delete karna.

## Aakhri parakh
- "USB copy mukammal" wali khabar aayi? Size aur waqt bataya?
