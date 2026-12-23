import ctypes, sys, time
u = ctypes.windll.user32
try:
    u.SetProcessDPIAware()
except Exception:
    pass

def find(title_part):
    res = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        if u.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(512)
            u.GetWindowTextW(hwnd, buf, 512)
            if title_part.lower() in buf.value.lower():
                res.append(hwnd)
        return True
    u.EnumWindows(cb, 0)
    return res[0] if res else None

mode = sys.argv[1]
if mode == 'front':
    h = find(sys.argv[2])
    if h:
        u.ShowWindow(h, 5)
        u.SetForegroundWindow(h)
        print('front ok')
    else:
        print('front NOT FOUND')
elif mode == 'click':
    x, y = int(sys.argv[2]), int(sys.argv[3])
    u.SetCursorPos(x, y)
    time.sleep(0.25)
    u.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.09)
    u.mouse_event(0x0004, 0, 0, 0, 0)
    print('clicked', x, y)
elif mode == 'wheel':
    x, y, d = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    u.SetCursorPos(x, y)
    time.sleep(0.15)
    u.mouse_event(0x0800, 0, 0, ctypes.c_uint(d).value, 0)
    print('wheel', d)
elif mode == 'max':
    h = find(sys.argv[2])
    if h:
        u.ShowWindow(h, 3)
        u.SetForegroundWindow(h)
        print('max ok')
    else:
        print('max NOT FOUND')
elif mode == 'key':
    vk = int(sys.argv[2], 0)
    u.keybd_event(vk, 0, 0, 0)
    time.sleep(0.08)
    u.keybd_event(vk, 0, 2, 0)
    print('key sent', vk)
