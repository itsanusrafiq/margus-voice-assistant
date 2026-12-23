"""VRM (glb) ki tasveerein chhoti karo: 512 se bari har tasveer aadhi (2048->1024, 1024->512).
2026-12-14: 3D character GPU par 150-270 MB leta tha; stage par chehra ~60 px dikhta hai.
Istemaal: py -3.13 tools/vrm_shrink.py in.vrm out.vrm"""
import io, json, struct, sys
from PIL import Image

def shrink(src, dst, minside=512):
    b = open(src, "rb").read()
    assert b[:4] == b"glTF"
    jl = struct.unpack_from("<I", b, 12)[0]
    js = json.loads(b[20:20 + jl])
    o = 20 + jl
    bl = struct.unpack_from("<I", b, o)[0]
    binb = b[o + 8:o + 8 + bl]
    views = js["bufferViews"]
    datas = [binb[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]] for v in views]
    before = after = 0
    for im in js.get("images", []):
        i = im["bufferView"]
        img = Image.open(io.BytesIO(datas[i]))
        w, h = img.size
        before += w * h
        if max(w, h) > minside:
            img = img.resize((max(1, w // 2), max(1, h // 2)), Image.LANCZOS)
            out = io.BytesIO()
            if im.get("mimeType") == "image/jpeg":
                img.convert("RGB").save(out, "JPEG", quality=90)
            else:
                img.save(out, "PNG", optimize=True)
            datas[i] = out.getvalue()
        after += img.size[0] * img.size[1]
    nb = bytearray()
    for v, d in zip(views, datas):
        while len(nb) % 4:
            nb.append(0)
        v["byteOffset"] = len(nb)
        v["byteLength"] = len(d)
        nb += d
    while len(nb) % 4:
        nb.append(0)
    js["buffers"][0]["byteLength"] = len(nb)
    jb = json.dumps(js, separators=(",", ":")).encode()
    while len(jb) % 4:
        jb += b" "
    total = 12 + 8 + len(jb) + 8 + len(nb)
    with open(dst, "wb") as f:
        f.write(b"glTF" + struct.pack("<II", 2, total))
        f.write(struct.pack("<I", len(jb)) + b"JSON" + jb)
        f.write(struct.pack("<I", len(nb)) + b"BIN\x00" + bytes(nb))
    return before, after

if __name__ == "__main__":
    b, a = shrink(sys.argv[1], sys.argv[2])
    print(f"pixels {b/1e6:.1f}M -> {a/1e6:.1f}M ({100*a/b:.0f}%)")
