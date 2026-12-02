"""
Uji black box backend DocuGuard (untuk Tabel 9 / komentar reviewer C33).

Jalankan saat backend aktif (uvicorn main:app --host 0.0.0.0 --port 8000):

    pip install requests
    python uji_blackbox.py --url http://localhost:8000 \
        --dokumen-bagus  path/foto_kartu_latar_gelap.jpg \
        --dokumen-ramai  path/foto_kartu_latar_ramai.jpg \
        --dokumen-scan   path/hasil_camscanner.jpg

Gunakan dokumen spesimen (mis. citra MIDV-2020 atau kartu milik sendiri). Skrip hanya mencetak
kode status, pesan, dan angka — tidak menyimpan atau mengirim gambar ke mana pun selain backend lokal.
"""
import argparse
import os
import statistics
import tempfile
import time

import requests


def post(url, filename, data, content_type, timeout=60):
    start = time.perf_counter()
    response = requests.post(f"{url}/analyze", files={"file": (filename, data, content_type)}, timeout=timeout)
    elapsed = time.perf_counter() - start
    try:
        body = response.json()
    except ValueError:
        body = {"raw": response.text[:200]}
    return response.status_code, body, elapsed


def ringkas(body):
    if "detail" in body:
        return f"detail: {body['detail']}"
    keys = ["prediction", "forged_probability", "threshold", "document_rectified", "rectification_mode"]
    return ", ".join(f"{k}={body.get(k)}" for k in keys if k in body)


def cek(no, skenario, harapan_status, status, body, elapsed):
    lulus = status == harapan_status
    print(f"{no:6s} | {'LULUS' if lulus else 'GAGAL':5s} | harapan {harapan_status}, didapat {status} "
          f"| {elapsed * 1000:7.0f} ms | {skenario}\n         {ringkas(body)}")
    return lulus


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--dokumen-bagus", required=True, help="foto dokumen di latar kontras, 4 sudut terlihat")
    ap.add_argument("--dokumen-ramai", help="foto dokumen di latar ramai / sudut tertutup jari")
    ap.add_argument("--dokumen-scan", help="hasil pindaian yang sudah terpotong pada tepi dokumen")
    ap.add_argument("--ulang", type=int, default=10, help="jumlah pengulangan untuk latensi")
    a = ap.parse_args()

    hasil = []
    print("=== Kesehatan server ===")
    h = requests.get(f"{a.url}/health", timeout=10).json()
    print(h)

    print("\n=== Validasi masukan ===")
    hasil.append(cek("BB-06", "Berkas bukan gambar (teks biasa)",
                     415, *post(a.url, "catatan.txt", b"bukan gambar", "text/plain")))
    hasil.append(cek("BB-07", "Berkas gambar kosong (0 byte)",
                     400, *post(a.url, "kosong.jpg", b"", "image/jpeg")))
    big = os.urandom(10 * 1024 * 1024 + 1024)
    hasil.append(cek("BB-08", "Berkas lebih dari 10 MB",
                     413, *post(a.url, "besar.jpg", big, "image/jpeg")))
    hasil.append(cek("BB-09", "Berkas berekstensi .jpg tetapi rusak",
                     400, *post(a.url, "rusak.jpg", b"\xff\xd8\xff" + os.urandom(2048), "image/jpeg")))

    print("\n=== Deteksi dokumen ===")
    with open(a.dokumen_bagus, "rb") as f:
        bagus = f.read()
    hasil.append(cek("BB-11", "Foto dokumen di latar kontras",
                     200, *post(a.url, os.path.basename(a.dokumen_bagus), bagus, "image/jpeg")))
    if a.dokumen_ramai:
        with open(a.dokumen_ramai, "rb") as f:
            hasil.append(cek("BB-10", "Foto dokumen di latar ramai / sudut tertutup",
                             400, *post(a.url, "ramai.jpg", f.read(), "image/jpeg")))
    if a.dokumen_scan:
        with open(a.dokumen_scan, "rb") as f:
            hasil.append(cek("BB-12", "Hasil pindaian terpotong (full_frame)",
                             200, *post(a.url, "scan.jpg", f.read(), "image/jpeg")))

    print(f"\n=== Latensi & konsistensi ({a.ulang}x dokumen yang sama) ===")
    waktu, prob = [], set()
    for _ in range(a.ulang):
        status, body, elapsed = post(a.url, "ulang.jpg", bagus, "image/jpeg")
        if status == 200:
            waktu.append(elapsed)
            prob.add(body.get("forged_probability"))
    if waktu:
        print(f"BB-16  | latensi /analyze: rerata {statistics.mean(waktu):.2f} s, SD {statistics.pstdev(waktu):.2f} s, "
              f"min {min(waktu):.2f} s, maks {max(waktu):.2f} s (n={len(waktu)}, perangkat: {h.get('device')})")
        print(f"BB-17  | konsistensi: {len(prob)} nilai probabilitas berbeda dari {len(waktu)} permintaan "
              f"-> {'LULUS (deterministik)' if len(prob) == 1 else 'PERIKSA'}")

    print("\n=== Server tidak terjangkau ===")
    try:
        requests.get("http://localhost:65530/health", timeout=3)
        print("BB-13  | port uji ternyata aktif, lewati")
    except requests.exceptions.RequestException as e:
        print(f"BB-13  | koneksi gagal seperti diharapkan ({type(e).__name__}); cek tampilan pesan di aplikasi")

    print(f"\nRingkasan: {sum(hasil)}/{len(hasil)} skenario backend sesuai harapan.")


if __name__ == "__main__":
    main()
