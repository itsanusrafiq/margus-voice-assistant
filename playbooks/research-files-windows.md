# Research reports, file work, Windows tasks

## Research reports
1. Turn the question into 3-6 sub-questions. Search each (WebSearch). Read primary sources with WebFetch: official pages, docs, filings, platform help centers.
2. Cross-check numbers in at least 2 sources. Mark anything unverified as UNVERIFIED.
3. Write `report.md`:
   - **Summary:** 5 bullet points in Roman Urdu.
   - **Findings:** a table where it helps.
   - **Recommendation:** with reasons.
   - **Sources:** every link.
4. Give prices in the user's local currency (from the city/country in PROFILE or memory; ask once if unknown) and in USD, and consider what is available where they live (local payment methods, local couriers).

## File organizing (Downloads, Desktop, drives)
- **Plan first.** Scan with sizes and dates. Propose a folder scheme, then `ask_user` once with the plan.
  Example: Documents/PDFs, Images, Videos, Installers (.exe/.msi), Archives, Other.
- **Move, don't delete.**
  - Duplicates: compare by hash, then move to `_Duplicates/`.
  - Old installers: move to `_Old Installers/`.
  - Delete only on User's explicit yes, and only to the Recycle Bin.
- **Undo log:** keep `moves.csv` (from, to) so everything can be undone. Report counts and sizes freed.
- Never touch Windows, Program Files, AppData or other system folders.

## Windows tasks
- **`laptop` tool first.** It has apps, windows, volume, brightness, wifi, bluetooth, power plan, startup apps, printing, USB copy and screenshots.
  Call `laptop_tools` to see the exact names.
- **PowerShell** for read-only checks: disk, battery report, processes, installed apps.
  Changing system settings, the registry, services or startup needs User's yes.
- **Installing software:** only from the official vendor site, after User's yes. Name the file, the source and the size when asking.

## Excel/Docs/PDF
- **Libraries** (install in the job venv): openpyxl (xlsx), python-docx (docx), reportlab or fpdf2 (pdf), pandas (data).
- **Output:** a clean format with headers, number formats, and totals where useful.
- **Check:** open the result again to confirm it.
