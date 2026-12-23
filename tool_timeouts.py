"""TOOL TIMEOUTS — Fix Wave 3 (W3-1).

Ek hi table jo client (live_mode) aur server (assistant_app)
dono parhte hain. Usool: client ki deadline hamesha tool ke
andar wale timeout se bari ho - warna jhooti "nakami" banti
hai aur model retry karke duplicate kaam kar deta hai.

Classes (seconds):
  fast 15 - fori jawab wale
  normal 45 - aam kaam
  whatsapp 90 - WhatsApp flows (andar ke intezar samait)
  long 150 - download / update / agent jaisay lambe kaam
Na-maloom tool = DEFAULT 30 (coverage test is par cheekhta
hai - na-maloom tool khamoshi se nahi guzrega).
"""

CLASSES = {
    "fast": 15,
    "normal": 45,
    "whatsapp": 90,
    "long": 150,
}
DEFAULT = 30

_FAST = {
    "get_time", "get_date", "tell_time", "tell_date", "copy_to_usb", "self_test",
    "undo_files", "schedule_task", "permissions", "memory_explain", "lessons", "edition",
    "get_battery", "battery", "get_clipboard", "set_clipboard",
    "volume", "volume_control", "media_key", "mic_mute",
    "recall_memory", "remember_fact", "forget_memory", "battery_health", "set_character",
    "ui_mode", "show_card", "stop_listening",
    "cancel_whatsapp_send", "pc_info", "usb_info",
    "network_info", "list_folder", "list_windows",
    "list_running_apps", "list_browser_profiles",
    "screen_timeout", "set_brightness", "power_plan",
    "lock_pc", "end_live_session", "end_session_summary",
    "ask_muse", "relay_to_claude",
    "ask_status", "get_report", "list_pending",
    "open_note", "list_notes", "add_note", "update_note",
}

_WHATSAPP = {
    "whatsapp_file",
    "whatsapp_message", "confirm_whatsapp_send", "whatsapp_call",
}

_LONG = {
    "download_file", "update_check", "agent_task", "hermes_task",
    "run_powershell", "run_python", "self_review",
}

# Baqi saare maloom tools "normal" me hain - fehrist saaf
# likhi hai taake coverage test har naam gin sake.
_NORMAL = {
    "google_answer", "drag_to", "open_app", "close_app", "open_file", "open_folder",
    "open_url", "open_browser", "focus_window", "close_window",
    "window_control", "click_at", "double_click_at",
    "right_click_at", "press_key", "press_hotkey", "type_text",
    "scroll_screen", "copy_file", "move_file", "rename_file",
    "create_folder", "delete_file", "write_text_file",
    "read_text_file", "find_file", "zip_folder", "unzip_file",
    "set_wallpaper", "take_screenshot", "look_screen",
    "look_zoom", "take_photo", "camera_control", "screen_view", "screen_elements", "use_element", "web_agent", "laptop_map", "send_to_app", "self_check", "mouse", "alerts", "find_files", "memory_review", "app_know", "learn_how", "do_task", "muse", "web_search",
    "youtube_search", "youtube_play", "weather", "news",
    "read_webpage", "calendar_list", "calendar_create",
    "read_email", "email_compose", "google_connect",
    "save_skill", "read_skill", "start_task", "task_update",
    "request_task",
    "set_reminder", "startup_apps", "bluetooth_control",
    "wifi_control", "hotspot_control", "touchpad_control",
    "display_mode", "media_control", "recycle_control",
    "empty_recycle_bin", "disk_cleanup", "force_kill",
    "sleep_pc", "shutdown_pc", "restart_pc", "print_file",
    "pc_slow_reason", "browser_control", "send_email",
}

TOOL_CLASS = {}
for _n in _FAST:
    TOOL_CLASS[_n] = "fast"
for _n in _NORMAL:
    TOOL_CLASS[_n] = "normal"
for _n in _WHATSAPP:
    TOOL_CLASS[_n] = "whatsapp"
for _n in _LONG:
    TOOL_CLASS[_n] = "long"


def deadline(name):
    """Client ki deadline (seconds) is tool ke liye."""
    return CLASSES.get(TOOL_CLASS.get(name, ""), DEFAULT)


def guard_timeout(name):
    """Server worker ki had: client deadline + 15s grace."""
    return deadline(name) + 15


# W3-2: READ lane - sirf parhne wale + parallel-safe.
# Fail-closed: is set me NAHI to EFFECT lane (serial).
# Screenshot wale jaan boojh kar bahar hain (ek hi file
# path par likhte hain).
PARALLEL_SAFE = {
    "get_battery", "battery", "get_time", "get_date",
    "tell_time", "tell_date", "read_text_file", "list_folder",
    "web_search", "google_answer", "weather", "news", "pc_info", "usb_info",
    "network_info", "list_windows", "list_running_apps",
    "list_browser_profiles", "find_file", "recall_memory",
    "read_webpage", "youtube_search", "calendar_list",
    "read_email", "power_plan", "update_check",
    "get_clipboard", "ask_status", "get_report", "list_pending",
    "list_notes",
}

# In tools ki dusri copy jab pehli chal rahi ho to claim
# nahi hogi (single-flight).
SINGLE_FLIGHT = {"update_check"}

# W3-4: in ka dohrana asal duniya me do dafa asar karta
# hai - args-hash dedupe sirf in par lagu hai.
# (write_text_file jaan boojh kar bahar hai - wahi file
# dobara likhna aksar maqsad hota hai.)
NON_IDEMPOTENT = {
    "download_file", "set_reminder", "send_email",
    "confirm_whatsapp_send", "whatsapp_message",
    "whatsapp_call", "start_task", "agent_task", "hermes_task",
}
