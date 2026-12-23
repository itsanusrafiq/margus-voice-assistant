"""APP PLAYBOOK (2026-12-09, roadmap 4): mashhoor apps/websites ka PAKKA tareeqa - seedhe URL,
shortcuts, aur kaunsa tez tool. Doer ko goal ke mutabiq milta hai, taake wo andaze se
click na kare. (User: "isse har cheez ka knowledge ho, har cheez chalani aaye")"""

PLAYBOOK = [
    (("whatsapp", "watsapp", "wa "),
     "WHATSAPP: message = whatsapp_message(name, message, send); file/photo/pdf = whatsapp_file(name, path, "
     "caption, send) - dono seconds me, screen-click ki zaroorat nahi. Call = whatsapp_call. Contact ka naam "
     "waisa hi do jaisa User ne kaha ('khud' = User ka apna number)."),
    (("telegram",),
     "TELEGRAM: Desktop app na ho to open_url https://web.telegram.org/k/ (User ke browser me). Upar-baayen "
     "search box -> contact ka naam -> Enter -> neeche message box me likho -> Enter. File: paperclip icon ya "
     "file ko chat par drag_to. Login na ho to ask_user (QR wo khud scan kare)."),
    (("youtube studio", "studio", "upload video", "video upload"),
     "YOUTUBE STUDIO: open_url https://studio.youtube.com -> 'Create' (upar-daayen) -> 'Upload videos' -> "
     "'Select files' (Explorer khulega: raasta type karo + Enter). Title/description bharo -> Next x3 -> "
     "Visibility. PUBLISH dabana bahar ka kaam hai: goal me saaf na kaha ho to ask_user. "
     "Sahi channel upar-daayen avatar se chuno."),
    (("youtube", "video chala", "gaana", "song"),
     "YOUTUBE: chalana = youtube_play(naam) seedha; dhoondna = youtube_search. Browser me: open_url "
     "https://www.youtube.com/results?search_query=<lafz>."),
    (("gmail", "email", "mail"),
     "GMAIL: naya email = send_email tool (tez). Browser se: open_url "
     "https://mail.google.com/mail/?view=cm&to=<pata>&su=<subject>&body=<matn> - compose bhara hua khulta hai. "
     "Inbox parhna = read_email."),
    (("drive", "google drive"),
     "GOOGLE DRIVE: open_url https://drive.google.com -> 'New' -> 'File upload' (Explorer: raasta + Enter). "
     "Ya file ko Drive page par drag_to. Link: file par right_click -> Share -> Copy link."),
    (("canva",),
     "CANVA: open_url https://www.canva.com -> 'Create a design' ya search box. Download: upar-daayen 'Share' -> "
     "'Download'."),
    (("facebook", "fb ", "meta business", "page"),
     "FACEBOOK: open_url https://www.facebook.com ; page ke kaam = https://business.facebook.com . Post karna "
     "public kaam hai - goal me saaf hukm na ho to ask_user."),
    (("instagram", "insta"),
     "INSTAGRAM: open_url https://www.instagram.com ; naya post = left menu 'Create'. Post/DM bhejna bahar ka "
     "kaam - goal me saaf hukm chahiye."),
    (("tiktok",),
     "TIKTOK: open_url https://www.tiktok.com/tiktokstudio/upload -> 'Select video'. Post karna bahar ka kaam."),
    (("chrome", "brave", "edge", "browser", "website", "site", ".com", "http"),
     "BROWSER: open_url(url) User ke browser me (us ke logins wahan). Nayi tab ctrl+t, address bar ctrl+l, "
     "peeche alt+left, tab band ctrl+w. Sirf parhna ho to read_webpage/web_agent (tez, chhupa)."),
    (("folder", "file", "explorer", "desktop", "downloads", "documents"),
     "FILES: find_file(naam) sab folders me 1 second me; move_file/copy_file/rename_file/create_folder/"
     "zip_folder/unzip_file seedhe. Folder kholna = open_file(raasta) (Explorer me). Explorer me: ctrl+l raasta, "
     "F2 naam, ctrl+shift+n naya folder. Delete = sirf User ki haan se."),
    (("usb", "pendrive", "flash"),
     "USB: copy_to_usb(path ya naam) - peeche chalta hai; USB na ho to User ko bolo lagaye."),
    (("setting", "bluetooth", "wifi", "wi-fi", "display", "brightness", "sound", "volume", "update"),
     "WINDOWS SETTINGS: seedhe tools pehle - wifi_control, bluetooth_control, set_brightness, volume_control, "
     "display_mode, power_plan. Settings page: open_url ms-settings:bluetooth / ms-settings:network-wifi / "
     "ms-settings:display / ms-settings:sound / ms-settings:windowsupdate."),
    (("word", "excel", "powerpoint", "office", "docx", "xlsx"),
     "OFFICE: file kholna = open_file(raasta). Naya: open_app word/excel -> ctrl+n. Save ctrl+s (Save As F12: "
     "raasta likho + Enter)."),
    (("notepad", "note likh", "text file"),
     "TEXT: write_text_file(path, content) seedha (Notepad kholne ki zaroorat nahi); parhna read_text_file."),
    (("claude", "chatgpt", "gemini", "copilot", "muse", "meta ai"),
     "AI APPS: send_to_app(app, text, send) - app dhoond kar message box me likhta hai aur tasdeeq karta hai."),
    (("screenshot", "screen shot"),
     "SCREENSHOT: take_screenshot tool; kisi hisse ko qareeb se = look_zoom."),
]


def for_goal(goal, limit=4):
    low = " " + str(goal or "").lower() + " "
    out = []
    for keys, text in PLAYBOOK:
        if any(k in low for k in keys):
            out.append(text)
            if len(out) >= limit:
                break
    return out
