# Circadian Layers: panduan penggunaan

> **Status:** dalam pengembangan. Ruangan, lampu, dan entitas sudah siap:
> setiap ruangan menampilkan targetnya dan keputusan yang akan diambil. Kendali
> lampu hadir di versi berikutnya. Panduan ini diperbarui di setiap versi.

## Fungsinya

Circadian Layers menerangi setiap ruangan **secukupnya, dengan warna putih yang
tepat, pada waktu yang tepat**. Untuk setiap ruangan, integrasi menghitung target
cahaya yang mengikuti matahari dan rekomendasi tentang cahaya dan tidur (Brown et
al., *PLOS Biology*, 2022), lalu membaginya ke lampu-lampu di ruangan sesuai
keluaran nyata dalam lumen dan lapisannya.

## Konsep utama

### Lapisan

Setiap lampu termasuk dalam satu lapisan:

| Lapisan | Contoh | Kapan dominan |
|---|---|---|
| Plafon | lampu plafon, downlight | matahari tinggi |
| Suasana | lampu lantai dan meja, lampu dinding | matahari rendah dan petang |
| Tugas | lampu meja kerja, lampu bawah kabinet | sesuai ruangan |
| Malam | lampu tidur, strip amber rendah | malam |

Siang hari cahaya datang dari atas, dan pada petang hari turun ke bawah, dengan
transisi yang halus. Jika ruangan tidak punya lampu di suatu lapisan, bagian
lapisan itu dialihkan ke lapisan lain.

### Target cahaya per ruangan

Setiap ruangan punya target dalam lux, ditentukan oleh fungsinya (lorong, ruang
keluarga, dapur, kamar tidur, ruang kerja, kamar mandi, tangga) dan luasnya.
Integrasi mengubahnya menjadi lumen dan membaginya ke lampu sebanding dengan
dayanya, agar cahaya merata. Sebuah lampu dapat ditandai sebagai *lampu utama*
lapisannya: lampu ini dipakai lebih dulu, lampu lain melengkapi. Lampu tidak
pernah diturunkan di bawah tingkat redup minimumnya, tempat banyak lampu
berkedip.

Opsi **penghuni dengan kebutuhan cahaya lebih tinggi** menaikkan target ruangan
sebesar 50 %, misalnya untuk orang dengan penglihatan lemah.

### Profil sirkadian

Pada petang hari, integrasi membatasi cahaya yang mencapai mata, diukur sebagai
*EDI melanopik* (bagian cahaya yang memengaruhi tidur):

| Profil | 3 jam sebelum tidur | 1 jam sebelum tidur | Malam |
|---|---|---|---|
| Ketat | 10 lx | 10 lx | 1 lx di kamar tidur, 10 lx di tempat lain |
| Sedang (bawaan) | 30 lx | 10 lx | 3 lx di kamar tidur, 10 lx di tempat lain |

Dengan profil sedang, lapisan Tugas tidak dibatasi, sehingga permukaan kerja tetap
terlihat. Suhu warna juga turun: 2700 K pada petang hari, 2200 K pada jam
terakhir.

### Fase hari

- **Malam**: dari waktu tidur sampai kehadiran pertama yang terdeteksi setelah
  waktu bangun (bawaan 07.00). Tanpa kehadiran sama sekali, malam berakhir 3 jam
  setelah waktu bangun.
- **Pagi**: setelah bangun, selama matahari masih rendah dan naik.
- **Siang**: sisa hari.
- **Petang**: 3 jam sebelum waktu tidur.

## Pemasangan

1. Di HACS, buka menu (⋮) > **Custom repositories**.
2. Tambahkan `https://github.com/lunarok/ha-circadian-layers` dengan tipe
   **Integration**.
3. Cari **Circadian Layers**, unduh, lalu mulai ulang Home Assistant.

## Konfigurasi

Semua dilakukan di antarmuka, tanpa YAML.

1. **Pengaturan > Perangkat & layanan > Tambah integrasi > Circadian Layers.**
   Masukkan pengaturan rumah: waktu tidur, waktu bangun (malam berakhir pada
   kehadiran pertama yang terdeteksi setelahnya), dan profil sirkadian. Dapat
   diubah nanti melalui **Konfigurasi**.
2. **Tambah ruangan** dari halaman integrasi. Pilih area Home Assistant, lalu
   fungsinya, luas lantai, dan jeda pemadaman. Sensor kehadiran (gerak,
   okupansi, kehadiran) dan sensor cahaya yang ditemukan di area sudah dipilih.
   Dua opsi: **penghuni dengan kebutuhan cahaya lebih tinggi** dan apa yang
   dilakukan **pada malam hari tanpa lampu tidur** (cahaya suasana redup atau
   tanpa cahaya).
3. **Tambah lampu** untuk setiap lampu. Pilih lampunya, lalu ruangan, lapisan,
   dan fluks cahaya dalam lumen. Jika hanya tahu dayanya, masukkan watt dan
   jenis lampu: lumen akan diperkirakan. Nilai yang ditemukan di perangkat
   (misalnya "806 lumen" pada model Zigbee2MQTT, atau "plafon" pada nama) sudah
   diisi. Tentukan juga apakah ini **lampu utama** lapisannya, **tingkat
   minimum**, dan **kurva peredupan**.

Daftarkan grup lampu atau anggotanya, jangan keduanya: integrasi menolak yang
kedua, karena setiap lampu akan menerima dua perintah.

## Entitas

Setiap ruangan mendapat perangkat **Circadian Layers** yang ditempatkan di
areanya, sehingga nama entitas diawali nama ruangan.

- **Otomasi**: apakah integrasi mengelola ruangan ini.
- **Detektor: …**: satu sakelar per sensor kehadiran, di bagian konfigurasi.
  Matikan untuk mengabaikan sensor itu, misalnya sensor yang juga melihat
  lorong.
- **Kehadiran**: menyala selama sensor mendeteksi seseorang, lalu selama jeda
  mati setelah deteksi terakhir. Sensor yang sudah mati saat Home Assistant
  dimulai tidak dihitung sebagai kehadiran baru.
- **Target iluminansi**, **Target suhu warna**, **EDI melanopik**, dan **Lumen
  yang diminta**: apa yang harus diterima ruangan saat ini.
- **Lumen yang kurang** (diagnostik): cahaya yang tidak dapat dihasilkan lampu.
  Di atas nol, lampu terlalu lemah untuk targetnya.
- **Keputusan**: mengapa ruangan diterangi atau tidak. Atributnya memberi
  tingkat terukur, ambang, dan keluaran yang direncanakan untuk setiap lampu.
- **Adegan**: normal, bersih-bersih (semua lampu penuh), bioskop (cahaya ambien
  redup), tidur (pencahayaan malam), atau kerja (tingkat siang tetap di malam
  hari, lebih banyak cahaya tugas). Efek ini masih sementara.

Entitas rumah: **Mode tidur** (malam di mana-mana), **Jeda saat tidak di rumah**, dan
**Fase sirkadian**, yang atributnya memberi jam menuju waktu tidur, elevasi
matahari, dan porsi tiap lapisan.

Tanpa sensor cahaya, ruangan dianggap gelap setiap kali ada orang.

## Nilai bawaan

Iluminansi horizontal rata-rata, dalam lux. Nilai-nilai ini masih sementara.

| Ruangan | Siang | Petang | Malam |
|---|---|---|---|
| Lorong atau bordes | 100 | 50 | 3 |
| Tangga | 100 | 75 | 5 |
| Ruang keluarga | 150 | 75 | 3 |
| Dapur | 300 | 150 | 5 |
| Kamar tidur | 100 | 50 | 1 |
| Ruang kerja | 300 | 150 | mati |
| Kamar mandi | 200 | 100 | 3 |

## Pemecahan masalah

Sensor **Keputusan** memberi alasan keputusan terakhir: otomasi mati, belum
diizinkan, dijeda saat tidak di rumah, tidak ada orang, tidak ada cahaya yang
direncanakan, sudah cukup terang, matahari cukup tinggi, atau cahaya diperlukan.
Sensor **lumen yang kurang** menunjukkan saat lampu di sebuah ruangan tidak cukup
kuat untuk targetnya.

## Referensi

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 dan CIE TN 015:2023 (EDI melanopik).
- IES Lighting Handbook, edisi ke-10, dan EN 12464-1:2021 (tingkat iluminansi).
