---
name: file-organize
description: Files aur folders ka kaam - dhoondna, move, copy, naam badalna, naya folder, zip/unzip, folder kholna - seedhe tools se, tasdeeq ke sath.
owner: margus
---
# Files aur Folders

> Is kaam ke ASAL qaide User ki skill 'notes-and-files-organization' me hain - wo pehle aur upar. Ye skill sirf Margus ke tools ka tareeqa batati hai; takraao ho to 'notes-and-files-organization' jeetegi.

## Kab istemal ho
- "X file Done folder me daal do", "naam badal do", "naya folder banao", "zip kar do", "Downloads ki saari pdf ek folder me", "folder kholo".

## Pakke usool
1. Pehle `find_file(naam)` - sab andar ke folders tak, 1 second se kam. Poori drive par PowerShell search KABHI nahi (atakti hai).
2. Raaste: "Desktop/X", "Downloads/X" ya poora raasta - teeno chalte hain. Windows username wohi jo context me likha hai - koi naam mat ghado.
3. Move/rename/copy/create/zip = seedhe tools (`move_file`, `rename_file`, `copy_file`, `create_folder`, `zip_folder`, `unzip_file`). User ka goal hi move/rename ki ijazat hai.
4. Folder dikhana = `open_file(raasta)` (Explorer me) - browser me KABHI nahi.
5. Delete = sirf User ki boli hui haan (Recycle Bin me jata hai).
6. Bohat si files (darjanon/saikron) ya koi pattern (sab mp4 compress, sab ka naam badlo) = Hermes ka kaam.
7. Tasdeeq chupke se: `list_folder` se dekho; sirf dekhne ke liye Explorer window mat chhodo.
8. Mouse se drag sirf jab zaroori (upload page) - file move ke liye `move_file` pakka aur tez hai.

## Kabhi nahi
- Andaze ka raasta; poori drive search; bina haan delete.

## Aakhri parakh
- `list_folder` me file nayi jagah/naye naam se nazar aayi?
