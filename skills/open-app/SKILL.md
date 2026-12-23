---
name: open-app
description: Laptop par installed koi bhi app kisi bhi naam se kholna - angrezi, Chinese ya pinyin (WeChat = 微信, Baidu = 百度网盘) - app index se, icon dhoondhne ke baghair.
owner: margus
---
# App Kholna (kisi bhi zubaan ke naam se)

## Kab istemal ho
- "<app> kholo / chalao / open karo" - CapCut, WhatsApp, WeChat, Baidu, VLC, Calculator... koi bhi.
- Folder ya file kholni ho to ye skill nahi - `open_file(raasta ya naam)` (Explorer me khulta hai).

## Pakke usool
1. Hamesha `open_app(naam)` - Desktop ka icon dhoondh kar click KABHI nahi (pehle isi se ghalat jagah click hote the).
2. App index har app ke kai naam jaanta hai: Start Menu naam, Desktop shortcut, exe naam, exe ka folder naam (wechat-desktop), aur Chinese apps ke pinyin/angrezi naam. User jo naam bole wohi do.
3. "Nahi mila" kehne se pehle `laptop_map(naam)` - wo bhi har zubaan samajhta hai aur asal exe ka raasta deta hai.
4. Uninstaller/setup/updater kabhi nahi khulte - index unhein khud nikaal deta hai.
5. App-first: jo software installed hai wohi khule; website sirf tab jab app hai hi nahi.

## Tareeqa
1. `open_app(naam)`.
2. Natija `[[VERIFIED]] ... window nazar aa rahi hai` = khul gayi. `[[OK]]` bina window = shayad der laga rahi hai - 3-5 second baad `list_windows`.
3. Na mile → `laptop_map(naam)` → asal naam se dobara `open_app`.
4. Phir bhi na mile → User se poochho "ye app kis naam se install hai?".

## Kabhi nahi
- Icon par andaze se click / double-click.
- Milta-julta doosra app khol dena (chup chaap).
- Bina dekhe "khul gayi" kehna.

## Aakhri parakh
- Window nazar aayi (VERIFIED)?
- Wahi app khuli jo User ne kahi (naam ka milaan natije me likha hota hai, jaise 'wechat' = 微信)?
