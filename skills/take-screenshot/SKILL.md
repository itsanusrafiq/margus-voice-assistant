---
name: take-screenshot
description: Screen dekhna aur samajhna - screenshot, live screen, kisi hisse ko bara karke dekhna, aur screen ke buttons ki numbered fehrist.
owner: margus
---
# Screen Dekhna

## Kab istemal ho
- "Meri screen dekho", "screenshot lo", "ye kya likha hai", "is button par kya hai".
- Doer/Margus ko click se pehle jagah pakki karni ho.

## Pakke usool
1. Ek dafa dekhna = `look_screen` (tasveer model ko jati hai). Save karna = `take_screenshot` - file **Pictures > Margus Screenshots** me jati hai aur natije me poora raasta aata hai; User poochhe 'kahan hai' to wahi batao ya `open_file` se khol do. Poori disk me dhoondna kabhi nahi.
2. Lagataar dekhna = `screen_view(on)`; kaam khatam par `screen_view(off)`.
3. Chhota likha / pakki jagah = `look_zoom(x, y, box)`.
4. Click se pehle `screen_elements` - numbered fehrist (Desktop ke icons bhi). Number ya NAAM se click/drag karo, andaze ke x,y se nahi.
5. Margus ki kinaron wali chamak (glow) screenshot me nahi aati - jaan boojh kar.

## Tareeqa
1. Sawal ho → `look_screen` → jawab.
2. Kaam ho → `screen_elements` → `use_element(number)`; fehrist khaali ho tab hi `look_zoom` + `click_at`.

## Kabhi nahi
- Bina dekhe "screen par X hai" kehna.
- Andaze ke coordinates par baar baar click (2 dafa fail = tareeqa badlo).

## Aakhri parakh
- Jawab tasveer/fehrist se aaya?
- Click ke baad nayi tasveer se tasdeeq hui?
