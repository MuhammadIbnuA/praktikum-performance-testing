"""TiketKampus: aplikasi latihan performance testing. Hanya butuh Python 3.10+.

    python server_tiket.py               build 1.0
    python server_tiket.py --build 1.1   build perbaikan

Hanya melayani komputer ini (127.0.0.1:8000).
"""
import argparse, gzip, json, random, struct, sys, threading, time, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

POOL = 4            # jumlah koneksi "basis data"
BATAS_TUNGGU = 3.0  # detik menunggu koneksi sebelum 503
QUERY_BELI = {'1.0': 0.20, '1.1': 0.04}  # 1.1: query stok memakai indeks

ACARA = [{'id': i, 'nama': f'Konser Kampus #{i}', 'harga': 50000 + i % 10 * 5000} for i in range(1, 201)]


def png(lebar, tinggi, derau):
    acak = random.Random(1)
    baris = bytearray()
    for y in range(tinggi):
        baris.append(0)
        for x in range(lebar):
            d = acak.randrange(derau) if derau else 0
            baris += bytes((40 + x * 120 // lebar + d, 30 + y * 90 // tinggi + d, 120 + d))

    def potong(tipe, isi):
        return struct.pack('>I', len(isi)) + tipe + isi + struct.pack('>I', zlib.crc32(tipe + isi))

    return (b'\x89PNG\r\n\x1a\n' + potong(b'IHDR', struct.pack('>IIBBBBB', lebar, tinggi, 8, 2, 0, 0, 0))
            + potong(b'IDAT', zlib.compress(bytes(baris), 6)) + potong(b'IEND', b''))


def halaman(build):
    lama = build == '1.0'
    skrip = '<script src="/app.js"></script>' if lama else '<script src="/app.js" defer></script>'
    ukuran = '' if lama else ' width="800" height="450"'
    slot = '<div id="promo"></div>' if lama else '<div id="promo" style="min-height:120px"></div>'
    return f'''<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TiketKampus</title>
<style>body{{font-family:sans-serif;max-width:800px;margin:0 auto;padding:16px}}img{{max-width:100%;height:auto}}
.banner{{background:#fde68a;height:120px;box-sizing:border-box;padding:40px;font-weight:bold}}</style>
{skrip}
</head><body>
{slot}
<h1>TiketKampus</h1>
<img src="/hero.png" alt="Panggung konser kampus"{ukuran}>
<p><button id="beli">Beli tiket</button> <span id="hasil" role="status"></span></p>
<ul id="daftar"></ul>
</body></html>'''.encode()


def skrip(build):
    # build 1.0 sengaja memblokir thread utama: sebelum halaman tampil (FCP) dan sesudahnya (TBT)
    blokir = 'function sibuk(){var t=Date.now();while(Date.now()-t<600){}}\nsibuk();\n' if build == '1.0' else ''
    analitik = '  requestAnimationFrame(function () { setTimeout(sibuk, 0); });\n' if build == '1.0' else ''
    return (blokir + '''addEventListener('DOMContentLoaded', function () {
''' + analitik + '''
  setTimeout(function () { document.getElementById('promo').innerHTML = '<div class="banner">Promo: diskon mahasiswa 20%</div>'; }, 1200);
  document.getElementById('beli').onclick = function () {
    fetch('/api/beli', {method: 'POST'}).then(function (r) { return r.json(); })
      .then(function (j) { document.getElementById('hasil').textContent = j.pesan; });
  };
  fetch('/api/acara').then(function (r) { return r.json(); }).then(function (a) {
    document.getElementById('daftar').innerHTML = a.slice(0, 20).map(function (x) { return '<li>' + x.nama + '</li>'; }).join('');
  });
});
''').encode()


class Server(ThreadingHTTPServer):
    request_queue_size = 1024  # agar lonjakan pengguna tidak ditolak di level TCP
    daemon_threads = True

    def __init__(self, alamat, build):
        super().__init__(alamat, Handler)
        self.build = build
        self.pool = threading.Semaphore(POOL)
        self.kunci = threading.Lock()
        self.dipakai = self.antre = 0
        self.aset = {
            '/': ('text/html; charset=utf-8', halaman(build)),
            '/app.js': ('text/javascript', skrip(build)),
            '/hero.png': ('image/png', png(1600, 900, 80) if build == '1.0' else png(800, 450, 0)),
        }

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], ConnectionError):  # klien memutus di akhir uji: wajar
            super().handle_error(request, client_address)

    def hitung(self, antre=0, dipakai=0):
        with self.kunci:
            self.antre += antre
            self.dipakai += dipakai


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *_):
        pass

    def kirim(self, status, tipe, isi):
        kompres = (self.server.build != '1.0' and not tipe.startswith('image')
                   and 'gzip' in self.headers.get('Accept-Encoding', ''))
        if kompres:
            isi = gzip.compress(isi)
        self.send_response(status)
        self.send_header('Content-Type', tipe)
        self.send_header('Content-Length', str(len(isi)))
        self.send_header('Cache-Control', 'no-store')
        if kompres:
            self.send_header('Content-Encoding', 'gzip')
        self.end_headers()
        self.wfile.write(isi)

    def json(self, status, data):
        self.kirim(status, 'application/json', json.dumps(data).encode())

    def do_GET(self):
        jalur, _, kueri = self.path.partition('?')
        s = self.server
        if jalur in s.aset:
            self.kirim(200, *s.aset[jalur])
        elif jalur == '/api/acara':
            self.json(200, ACARA[:50])
        elif jalur == '/api/cari':
            kata = kueri.removeprefix('q=')
            self.json(200, [a for a in ACARA if kata in a['nama']][:20])
        elif jalur == '/api/status':
            self.json(200, {'build': s.build, 'koneksi_dipakai': s.dipakai, 'koneksi_total': POOL, 'antrean': s.antre})
        else:
            self.json(404, {'pesan': 'tidak ditemukan'})

    def do_POST(self):
        self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if self.path != '/api/beli':
            return self.json(404, {'pesan': 'tidak ditemukan'})
        s = self.server
        s.hitung(antre=1)
        dapat = s.pool.acquire(timeout=BATAS_TUNGGU)
        s.hitung(antre=-1)
        if not dapat:
            return self.json(503, {'pesan': 'Server sibuk, coba lagi'})
        s.hitung(dipakai=1)
        try:
            time.sleep(QUERY_BELI[s.build])
        finally:
            s.hitung(dipakai=-1)
            s.pool.release()
        self.json(200, {'pesan': 'Tiket berhasil dipesan'})


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--build', choices=QUERY_BELI, default='1.0')
    build = p.parse_args().build
    server = Server(('127.0.0.1', 8000), build)
    print(f'TiketKampus build {build}: http://127.0.0.1:8000  (Ctrl+C untuk berhenti)')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
