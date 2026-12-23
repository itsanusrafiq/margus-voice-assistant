---
name: system-info
description: Laptop ki halat batana - battery, charging, internet, laptop model/RAM/disk, USB, chalti apps - aur Margus ki apni jaanch (self_test).
owner: margus
---
# Laptop ki Halat aur Apni Jaanch

## Kab istemal ho
- "Battery kitni hai", "internet chal raha hai?", "laptop slow kyun hai", "USB laga hai?", "kaunsi apps chal rahi hain".
- "Apne tools/skills test karo", "khud ko check karo".

## Pakke usool
1. Har device fact TOOL se: `get_battery`, `battery_health`, `network_info`, `pc_info`, `usb_info`, `list_running_apps` (PC dheema ho to isi se dekho kaun zyada RAM/CPU le raha hai). Kabhi andaza nahi.
2. Apni jaanch = `self_test` - asal me har tool chala kar ~30-40 second me pass/fail report deta hai (shared/self-test/). Is dauran "test chal raha hai" sach hai; khatam par report sunao.
3. `start_task` sirf fehrist nahi - wo kaam ko asal me chalata hai. "Kar raha hun / updates dunga" sirf tab jab koi tool sach me chal raha ho.

## Tareeqa
1. Sawal ke mutabiq tool chalao.
2. Natija seedha, number ke sath ("Battery 61%, charger nahi laga").
3. Self-test: shuru hone ka bolo, report aane par jo fail/kamzor hai wo saaf batao.

## Kabhi nahi
- Bina tool ke battery/internet ka number.
- "Sab theek hai" jab self-test ne masle bataye hon.

## Aakhri parakh
- Har number tool ke natije se?
- Self-test ki report ka sach (fail bhi) bataya?
