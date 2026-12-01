# -*- coding: utf-8 -*-
"""Robot doc so lieu kenh TikTok PG OPPO Mien Nam.
Chi lam viec voi ten kenh (@), khong chua ho ten PG.
Moi sang: lay danh sach kenh (channels.json + kenh moi Trainer luu tren web),
doc 30 video gan nhat cua tung kenh, ghi moi khu vuc 1 file data/<MaKhuVuc>.json
"""
import datetime
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import yt_dlp

PROJECT = "miennam-tiktok-pg"
API_KEY = "AIzaSyBioy4LxarGprQ4nrPZiechn8vVttt5Ouo"
NGAY_BAT_DAU = os.environ.get("NGAY_BAT_DAU", "2026-12-01")
SO_VIDEO = int(os.environ.get("SO_VIDEO", "30"))
SO_LUONG = int(os.environ.get("SO_LUONG", "4"))
VN = datetime.timezone(datetime.timedelta(hours=7))
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THU_MUC_DATA = os.path.join(GOC, "data")


def bo_dau(s):
    s = (s or "").replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def ma_khu_vuc(ten):
    return "".join(w[:1].upper() + w[1:].lower() for w in re.split(r"[^A-Za-z0-9]+", bo_dau(ten)) if w)


def hashtag(ten):
    return "#OPPO" + ma_khu_vuc(ten)


def chuan_kenh(s):
    s = (s or "").strip()
    m = re.search(r"@([A-Za-z0-9_.\-]+)", s)
    if m:
        s = m.group(1)
    s = s.strip().lstrip("@").strip("/").lower()
    return s if re.fullmatch(r"[a-z0-9_.\-]{2,40}", s) else ""


def doc_danh_sach_goc():
    p = os.path.join(GOC, "channels.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        ds = json.load(f).get("kenh", [])
    return {chuan_kenh(x.get("kenh")): x.get("khu_vuc") for x in ds if chuan_kenh(x.get("kenh")) and x.get("khu_vuc")}


def doc_kenh_moi_tren_web():
    """Doc kenh Trainer moi luu tren web (bang kenh_cong_khai: chi co ten kenh + khu vuc)."""
    kq, token = {}, ""
    base = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents/kenh_cong_khai"
    try:
        while True:
            q = {"pageSize": "300", "key": API_KEY}
            if token:
                q["pageToken"] = token
            with urllib.request.urlopen(base + "?" + urllib.parse.urlencode(q), timeout=30) as r:
                data = json.load(r)
            for d in data.get("documents", []):
                f = d.get("fields", {})
                k = chuan_kenh(f.get("kenh", {}).get("stringValue", ""))
                kv = f.get("khu_vuc", {}).get("stringValue", "")
                if k and kv:
                    kq[k] = kv
            token = data.get("nextPageToken", "")
            if not token:
                break
        print(f"Doc duoc {len(kq)} kenh tu web")
    except Exception as e:  # khong lam hong ca lan quet
        print("Khong doc duoc kenh tu web:", e)
    return kq


def quet_kenh(kenh):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "playlistend": SO_VIDEO,
        "skip_download": True,
        "socket_timeout": 30,
    }
    loi = ""
    for lan in range(3):
        try:
            time.sleep(random.uniform(1, 3))
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f"https://www.tiktok.com/@{kenh}", download=False)
            videos = []
            for e in (info or {}).get("entries") or []:
                if not e or not e.get("id"):
                    continue
                ts = e.get("timestamp") or 0
                videos.append({
                    "id": str(e["id"]),
                    "ts": ts,
                    "ngay": datetime.datetime.fromtimestamp(ts, VN).strftime("%Y-%m-%d") if ts else "",
                    "view": e.get("view_count") or 0,
                    "tim": e.get("like_count") or 0,
                    "binh_luan": e.get("comment_count") or 0,
                    "chia_se": e.get("repost_count") or 0,
                    "mo_ta": (e.get("description") or "")[:200],
                })
            return {"trang_thai": "ok", "videos": videos[:SO_VIDEO]}
        except Exception as ex:
            loi = re.sub(r"\x1b\[[0-9;]*m", "", str(ex))[:200]
            time.sleep(5 * (lan + 1))
    return {"trang_thai": "loi", "loi": loi, "videos": []}


def co_hashtag(mo_ta, ten_kv):
    t = bo_dau(mo_ta).lower()
    return ("#oppo" + ma_khu_vuc(ten_kv).lower()) in t


def main():
    ds = doc_danh_sach_goc()
    ds.update(doc_kenh_moi_tren_web())
    if not ds:
        print("Chua co kenh nao")
    os.makedirs(THU_MUC_DATA, exist_ok=True)
    bay_gio = datetime.datetime.now(VN).strftime("%Y-%m-%d %H:%M")

    theo_kv = {}
    for k, kv in ds.items():
        theo_kv.setdefault(kv, []).append(k)

    tat_ca = sorted(ds)
    print(f"Bat dau quet {len(tat_ca)} kenh")
    with ThreadPoolExecutor(SO_LUONG) as ex:
        ket_qua = dict(zip(tat_ca, ex.map(quet_kenh, tat_ca)))

    tong_hop = {"cap_nhat": bay_gio, "ngay_bat_dau": NGAY_BAT_DAU, "khu_vuc": []}
    for kv, cac_kenh in sorted(theo_kv.items()):
        ma = ma_khu_vuc(kv)
        p = os.path.join(THU_MUC_DATA, ma + ".json")
        cu = {}
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as f:
                    cu = json.load(f).get("kenh", {})
            except Exception:
                cu = {}
        out = {"cap_nhat": bay_gio, "khu_vuc": kv, "ma": ma, "hashtag": hashtag(kv),
               "ngay_bat_dau": NGAY_BAT_DAU, "kenh": {}}
        so_ok = 0
        for k in sorted(cac_kenh):
            r = ket_qua.get(k, {"trang_thai": "loi", "loi": "", "videos": []})
            gop = {v["id"]: v for v in cu.get(k, {}).get("videos", [])}
            for v in r["videos"]:
                v["hashtag"] = co_hashtag(v["mo_ta"], kv)
                gop[v["id"]] = v
            videos = sorted((v for v in gop.values() if v.get("ngay", "") >= NGAY_BAT_DAU),
                            key=lambda v: v.get("ts", 0), reverse=True)
            muc = {"trang_thai": r["trang_thai"], "lan_quet": bay_gio,
                   "so_video_doc": len(r["videos"]), "videos": videos}
            if r["trang_thai"] == "ok":
                so_ok += 1
                muc["lan_ok_cuoi"] = bay_gio
            else:
                muc["loi"] = r.get("loi", "")
                muc["lan_ok_cuoi"] = cu.get(k, {}).get("lan_ok_cuoi", "")
            out["kenh"][k] = muc
        with open(p, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
        tong_hop["khu_vuc"].append({"ten": kv, "ma": ma, "hashtag": hashtag(kv),
                                    "so_kenh": len(cac_kenh), "doc_duoc": so_ok})
        print(f"{kv}: {so_ok}/{len(cac_kenh)} kenh doc duoc")

    with open(os.path.join(THU_MUC_DATA, "tong_hop.json"), "w", encoding="utf-8") as f:
        json.dump(tong_hop, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    sys.exit(main())
