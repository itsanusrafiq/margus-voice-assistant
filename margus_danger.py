# margus_danger.py — EK hi danger registry (Fix Wave 1, P1)
# Teen jagah istemal: margus_agent (gate), assistant_app (host safety-net),
# live_mode (prompt fehrist + startup self-check).
# Usool: FAIL-CLOSED — jo naam SAFE me bhi nahi aur kisi class me bhi nahi,
# wo danger ginna jayega. Lists Fix Wave 1 ki parakh table se bhari gayin
# (live_mode TOOLS ke 96 naam + assistant_app dispatch ke naam).
# Sirf stdlib — koi bhaari import nahi.

DANGER_CLASSES = {
    "delete": {
        "delete_file",
        "empty_recycle_bin",
        "forget_memory",
    },
    "send": {
        "send_email",
        "confirm_whatsapp_send",
        "whatsapp_call",
    },
    "power": {
        "shutdown_pc",
        "restart_pc",
        "sleep_pc",
        "lock_pc",
    },
    "move": {
        "move_file",
        "rename_file",
    },
    "system": {
        "disk_cleanup",
        "force_kill",
        # 2026-11-29: click_at / press_key yahan se hataye - screen par
        # kaam (likhna, dhoondna, button) har click par ijazat se ruk
        # jata tha. Asal khatra (bhejna/delete/khareedna) prompt ka
        # qaida + send/delete wale tools ki apni tasdeeq rokti hai.
    },
    "pay": set(),  # abhi tool nahi; class tayyar hai
}

SAFE_TOOLS = {
    # parhna / dekhna / maloomat
    "get_battery", "battery_health", "get_clipboard", "get_date", "get_time", "battery",
    "tell_date", "tell_time", "weather", "news", "google_answer", "pc_info",
    "pc_slow_reason", "network_info", "usb_info", "list_folder",
    "list_running_apps", "list_windows", "list_browser_profiles",
    "find_file", "read_text_file", "read_webpage", "read_email",
    "read_skill", "recall_memory", "look_screen", "look_zoom",
    "click_at", "double_click_at", "right_click_at", "drag_to", "whatsapp_file", "copy_to_usb", "self_test", "press_key", "undo_files", "schedule_task", "permissions", "memory_explain", "lessons", "edition",
    "screen_elements", "use_element", "web_agent", "laptop_map", "send_to_app", "self_check", "mouse", "alerts", "find_files", "memory_review", "app_know", "learn_how", "do_task", "self_review", "muse", "__update_check_real__",
    "take_screenshot", "take_photo", "web_search", "youtube_search",
    "calendar_list",
    # kholna / chalana / aam amal
    "open_app", "open_browser", "open_file", "open_folder", "open_url",
    "close_app", "close_window", "focus_window", "window_control",
    "youtube_play", "media_control", "media_key", "volume_control",
    "volume", "set_brightness", "display_mode", "screen_timeout",
    "power_plan", "set_wallpaper", "scroll_screen", "type_text",
    "press_hotkey", "mic_mute", "camera_control", "screen_view", "wifi_control",
    "bluetooth_control", "hotspot_control", "touchpad_control",
    "browser_control", "recycle_control", "startup_apps",
    "update_check", "stop_listening",
    # likhna / banana (roz-marra, destructive nahi)
    "create_folder", "copy_file", "write_text_file", "zip_folder",
    "unzip_file", "download_file", "print_file", "save_skill",
    "set_clipboard", "remember_fact", "set_reminder", "save_contact",
    # 2026-12-23: bare kaam (Jobs) - apni hifazat (kharch ki hadd, bhejne/kharidne se pehle sawal) brain3 me hai
    "start_job", "job_status", "job_answer", "stop_job",
    "calendar_create", "email_compose", "set_character", "ui_mode",
    "show_card", "google_connect",
    # WhatsApp TAYYAR karna (chat kholo + text likho, bhejo MAT):
    # asal send confirm_whatsapp_send hai, jo danger + apne gate
    # me hai. whatsapp_message ko danger rakhne se 2026-10-29 ko
    # deadlock bana: tayyari gate par ruki, WA_PENDING khaali raha,
    # aur confirm "koi message tayyar nahi" par fail hua.
    "whatsapp_message",
    # nizam / meta
    "agent_task", "hermes_task", "ask_muse", "relay_to_claude", "start_task",
    "task_update", "end_live_session", "end_session_summary",
    "cancel_whatsapp_send",
    # universal execution (apne andar read/write + armed 'system' gate rakhte hain)
    "run_powershell", "run_python",
    # ARB business (Build 13): parhna + sirf REQUESTED darkhwast.
    # Manzori/start in tools me maujood hi nahi hai.
    "ask_status", "get_report", "list_pending", "request_task",
    # Notes (Build 15): Margus ka apna notes store - parhna aur
    # likhna, destructive nahi (delete tool path par hai hi nahi;
    # note delete sirf interface se hota hai).
    "open_note", "list_notes", "add_note", "update_note",
}


def class_of(name):
    """Tool kis danger class me hai — na ho to None."""
    for cls, names in DANGER_CLASSES.items():
        if name in names:
            return cls
    return None


def is_danger(name):
    """Danger hai? Class mile -> True; SAFE me ho -> False;
    DONO me na ho -> True (FAIL-CLOSED)."""
    if class_of(name) is not None:
        return True
    if name in SAFE_TOOLS:
        return False
    return True


def self_check(names):
    """Jo naam dono lists se bahar hon, un ki list wapas karo
    (registry me darj karna baqi hai — wo tools tab tak fail-closed
    danger ginne jayen ge)."""
    known = set(SAFE_TOOLS)
    for names_in_class in DANGER_CLASSES.values():
        known |= names_in_class
    return sorted({n for n in names if n not in known})


def danger_names():
    """Saare danger tools ki sorted list (prompt fehrist ke liye)."""
    out = set()
    for names_in_class in DANGER_CLASSES.values():
        out |= names_in_class
    return sorted(out)
