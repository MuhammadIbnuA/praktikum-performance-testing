"""Model beban: 50% lihat acara, 30% cari, 20% beli, think time 1-2 detik."""
import random

from locust import HttpUser, between, task


class Penonton(HttpUser):
    host = 'http://127.0.0.1:8000'  # hanya aplikasi latihan di komputer sendiri
    wait_time = between(1, 2)

    @task(5)
    def lihat_acara(self):
        self.client.get('/api/acara')

    @task(3)
    def cari(self):
        self.client.get(f'/api/cari?q={random.randint(1, 200)}', name='/api/cari')

    @task(2)
    def beli(self):
        self.client.post('/api/beli')
