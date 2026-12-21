# Praktikum 9: Performance Testing

Pengujian Perangkat Lunak, pertemuan 12. Langkah lengkap bergambar, kriteria lulus, dan rubrik ada di
**Praktikum 9 - Modul Performance Testing.docx**. Isian dicatat di **Praktikum 9 - Lembar Kerja.xlsx**.

Butuh Python 3.10+ dan Google Chrome.

```
python -m pip install locust
python server_tiket.py
```

Di terminal kedua:

```
python -m locust -f locustfile.py --headless -u 10 -r 20 -t 90s --reset-stats --html hasil_1.0_010.html
```

Uji beban hanya boleh diarahkan ke aplikasi ini di komputer sendiri (http://127.0.0.1:8000).
