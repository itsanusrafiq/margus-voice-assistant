"""SPEAKER METER (2026-12-08). Laptop ke speaker par ABHI kitni awaaz chal rahi hai
(0.0 - 1.0 peak), Windows Core Audio (IAudioMeterInformation) se - koi naya
package nahi, sirf comtypes (jo uiautomation ke sath pehle se hai).

Kyun: hamesha-sunne wala Margus laptop par chalti video/gaane ki awaaz ko User ki
baat samajh leta tha (test: pravachan ke alfaaz WhatsApp message me chale gaye).
live_mode is se jaanta hai ke 'koi aur awaaz chal rahi hai' - tab sirf naam
(Margus/Anadia) ya likhi baat par jawab.
"""
import ctypes
import threading
import time
from ctypes import POINTER, c_float, c_uint, c_void_p

_STATE = {"peak": 0.0, "at": 0.0, "ok": None, "err": ""}


def _make():
    import comtypes
    from comtypes import GUID, IUnknown, COMMETHOD, HRESULT, CLSCTX_ALL

    class IAudioMeterInformation(IUnknown):
        _iid_ = GUID("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
        _methods_ = [COMMETHOD([], HRESULT, "GetPeakValue",
                               (["out"], POINTER(c_float), "pfPeak"))]

    class IMMDevice(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_ = [COMMETHOD([], HRESULT, "Activate",
                               (["in"], POINTER(GUID), "iid"),
                               (["in"], c_uint, "dwClsCtx"),
                               (["in"], c_void_p, "pActivationParams"),
                               (["out"], POINTER(POINTER(IUnknown)), "ppInterface"))]

    class IMMDeviceEnumerator(IUnknown):
        _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        _methods_ = [
            COMMETHOD([], HRESULT, "EnumAudioEndpoints",
                      (["in"], c_uint, "dataFlow"), (["in"], c_uint, "dwStateMask"),
                      (["out"], POINTER(c_void_p), "ppDevices")),
            COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint",
                      (["in"], c_uint, "dataFlow"), (["in"], c_uint, "role"),
                      (["out"], POINTER(POINTER(IMMDevice)), "ppEndpoint")),
        ]

    comtypes.CoInitialize()
    en = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"),
                                   IMMDeviceEnumerator, CLSCTX_ALL)
    dev = en.GetDefaultAudioEndpoint(0, 1)          # eRender, eMultimedia
    unk = dev.Activate(ctypes.byref(IAudioMeterInformation._iid_), CLSCTX_ALL, None)
    return unk.QueryInterface(IAudioMeterInformation)


def _loop():
    meter = None
    last_make = 0.0
    while True:
        try:
            if meter is None and time.time() - last_make > 10:
                last_make = time.time()
                meter = _make()
                _STATE["ok"] = True
            if meter is not None:
                _STATE["peak"] = float(meter.GetPeakValue())
                _STATE["at"] = time.time()
        except Exception as e:                      # speaker badla / band - dobara banao
            meter = None
            _STATE["ok"] = False
            _STATE["err"] = str(e)[:120]
        time.sleep(0.25)


_started = [False]


def start():
    if not _started[0]:
        _started[0] = True
        threading.Thread(target=_loop, daemon=True, name="speaker-meter").start()


def peak():
    """Taza peak (0-1); meter na chale to None."""
    if _STATE["ok"] and time.time() - _STATE["at"] < 2:
        return _STATE["peak"]
    return None


if __name__ == "__main__":
    start()
    time.sleep(1.5)
    for _ in range(12):
        print(round(peak() or -1, 3), end=" ", flush=True)
        time.sleep(0.25)
    print("\nerr:", _STATE["err"])
