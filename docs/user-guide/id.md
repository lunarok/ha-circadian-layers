# Circadian Layers: panduan penggunaan

> **Status:** versi 1.0. Nilai bawaan mengikuti referensi di bawah dan
> pemakaian nyata; sesuaikan untuk rumah Anda dengan intensitas rumah, geseran
> warna malam, dan pengaturan tiap ruangan. Panduan ini diperbarui di setiap
> versi.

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
| Tugas | lampu meja kerja, lampu bawah kabinet | saat dinyalakan, atau di adegan Bekerja |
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

Tiga intensitas, dalam % dari target bawaan, mengatur banyaknya cahaya:
**Intensitas pagi** (setelah bangun, selama matahari masih rendah; menyatu
dengan intensitas siang sebelum pagi berakhir), **Intensitas siang**, dan
**Intensitas malam**. Ketiganya adalah pengaturan rumah (opsi integrasi, bawaan
100 %) dan boleh di atas 100 % untuk cahaya lebih terang. Setiap ruangan dapat
mengganti salah satunya dengan nilainya sendiri di pengaturannya; kosongkan
kolom ruangan untuk memakai nilai rumah. Pada malam hari batas sirkadian tetap
berlaku, sehingga intensitas malam yang tinggi bisa dipangkas.

Opsi integrasi juga memiliki **Geseran warna malam** dalam kelvin: menggeser
batas atas warna malam dan warna malam hari semua ruangan, sehingga −300 K
membuat semua malam lebih hangat.

**Putih paling dingin** (opsional, di opsi integrasi) membatasi suhu warna
semua ruangan, misalnya 4000 K bagi yang merasa 5000 K di siang hari terlalu
dingin; ruangan dapat memiliki batasnya sendiri di pengaturannya. Kosong: tanpa
batas.

Ruangan juga dapat memiliki **waktu tidur** sendiri (opsional, misalnya kamar
anak). Jika diisi, malam, warna, dan mode malam ruangan mengikutinya; jika tidak,
ruangan mengikuti waktu tidur rumah. Mode tidur, fase rumah, dan layanan waktu
tidur tetap berlaku untuk seluruh rumah.

Target mengikuti hari. Target mulai turun saat matahari terbenam (70 % jalan
menuju nilai malam di akhir senja) dan mencapai nilai malam 1 jam sebelum
waktu tidur. Di malam hari cahaya turun: saat lampu ambien menyala penuh, lampu
langit-langit semakin sedikit menutupi kekurangannya, dan tidak sama sekali
pada jam terakhir sebelum tidur; ruangan menjadi lebih redup alih-alih diterangi
dari atas.

### Profil sirkadian

Pada petang hari, integrasi membatasi cahaya yang mencapai mata, diukur sebagai
*EDI melanopik* (bagian cahaya yang memengaruhi tidur):

| Profil | 3 jam sebelum tidur | 1 jam sebelum tidur | Malam |
|---|---|---|---|
| Ketat | 10 lx | 10 lx | 1 lx di kamar tidur, 10 lx di tempat lain |
| Sedang (bawaan) | 30 lx | 10 lx | 3 lx di kamar tidur, 10 lx di tempat lain |

Dengan profil sedang, lapisan Tugas tidak dibatasi, sehingga permukaan kerja tetap
terlihat. Suhu warna juga turun: paling tinggi 2400 K 3 jam sebelum tidur,
dan 2200 K mulai satu jam sebelumnya. Begitu langit gelap, suhu warna sudah
mengikuti matahari hingga 2200 K.

Kehadiran tidak pernah menyalakan lampu Tugas: lampu meja kerja hanya menyala
saat seseorang menyalakannya (lampu lalu mengikuti kecerahan dan warna ruangan
dan padam bersamanya), atau di adegan Bekerja dan Bersih-bersih.

Satu pengecualian: di ruangan dengan lampu Plafon dan Tugas tetapi tanpa lampu
Suasana, lampu Tugas menggantikan lampu Suasana yang tidak ada pada malam hari.
Kehadiran lalu ikut menyalakannya, secara perlahan: tidak sama sekali sebelum
malam, lalu bagian cahaya yang makin besar menjelang waktu tidur, sementara
plafon meredup (misalnya lampu bawah kabinet yang menggantikan lampu sorot
dapur). Hal yang sama berlaku untuk cahaya redup ruangan yang terhubung dan
pada malam hari tanpa lampu tidur. Cahaya ini tetap di bawah batas malam,
bahkan dengan profil sedang. Di sensor keputusan ruangan, `share_from`
menunjukkan untuk setiap lampu bagian cahaya yang dibawanya untuk lapisan yang
tidak ada di ruangan (misalnya `ambient: 0.4`).

Profil ketiga, **Kustom**, memakai nilai Anda sendiri: batas cahaya 3 jam dan
1 jam sebelum tidur, putih terdingin pada kedua saat itu, batas malam (kamar
tidur dan ruangan lain), warna malam, dan apakah lampu tugas dikecualikan.
Pilih di pengaturan rumah; nilainya ditanyakan di halaman berikutnya dan dimulai
dari nilai profil moderat. Sebuah ruangan dapat memakai profil lain dari profil
rumah di pengaturannya (kosong: milik rumah).

### Fase hari

- **Malam**: dari waktu tidur sampai kehadiran pertama yang terdeteksi setelah
  waktu bangun (bawaan 07.00). Tanpa kehadiran sama sekali, malam berakhir 3 jam
  setelah waktu bangun.
- **Pagi**: setelah bangun, selama matahari masih rendah dan naik.
- **Siang**: sisa hari.
- **Petang**: 3 jam sebelum waktu tidur.

### Malam dan bangun

Rumah punya satu waktu tidur dan satu waktu bangun. Ruangan boleh punya sendiri
(**Waktu tidur ruangan**, **Waktu bangun ruangan**), tetap atau dibaca dari
entitas; kolom kosong mengikuti rumah. Cahaya ruangan, pengaturan sensornya
menurut periode, dan opsi di bawah semuanya memakai waktu ruangan.

**Bangun saat gerakan pertama** (opsi ruangan, bawaan mati) cocok untuk kamar
tidur. Tanpa opsi ini, radar kehadiran kembali ke mode siang begitu malam
berakhir, melihat orang yang masih tidur, lalu menyalakan ruangan. Dengan opsi
ini, sejak waktu bangun:

- ruangan keluar dari malam untuk target cahayanya seperti biasa, tetapi
  detektornya tetap memakai nilai malam dan kehadiran tidak menyalakannya
  (**Keputusan** menampilkan *Menunggu gerakan pertama*);
- deteksi **baru** yang pertama membangunkan ruangan: nilai siang dikirim dan
  kehadiran kembali menyalakan lampu. Deteksi yang sudah berlangsung pada waktu
  bangun tidak dihitung. Orang tidur yang berbalik badan dihitung: beri radar
  mode atau sensitivitas malam yang mengabaikan gerakan kecil;
- tanpa gerakan sama sekali, ruangan tetap bangun setelah **Jeda maksimum tanpa
  gerakan** (bawaan 3 jam);
- ruangan yang sudah menyala pada waktu bangun mempertahankan cahaya malamnya
  sampai saat itu.

Opsi ini juga berfungsi tanpa pengaturan sensor menurut periode: ruangan hanya
menunggu deteksi baru. Lampu yang dinyalakan manual berfungsi seperti biasa.
Memulai ulang selama menunggu tidak membangunkan ruangan.

**Waktu dari jadwal.** Setiap waktu tidur dan waktu bangun menerima
`input_datetime` atau sensor waktu, misalnya satu jadwal untuk rumah dan satu per
ruangan, dengan hari kerja dan liburan. Selama memberi jam, nilainya didahulukan
dari waktu tetap; jika tidak, waktu tetap ruangan yang berlaku, lalu waktu rumah.
Entitas yang tidak tersedia lebih dari satu jam dilaporkan di Perbaikan. Dengan
sensor yang memberi tanggal dan jam (alarm berikutnya), nilai untuk hari
berikutnya baru berlaku sejak waktu tidur sebelumnya.

Saat ruangan dengan opsi ini bangun, Home Assistant memicu peristiwa
`circadian_layers_room_awake`, dengan `room`, `area_id`, `at` (jam), dan `cause`
(motion atau max_delay).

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
   fungsinya, dan luas lantai, serta jeda pemadamannya sendiri bila perlu
   (kosong: jeda rumah, bawaan 2 menit). Sensor kehadiran (gerak,
   okupansi, kehadiran) dan sensor cahaya yang ditemukan di area sudah dipilih.
   Dua opsi: **penghuni dengan kebutuhan cahaya lebih tinggi** dan apa yang
   dilakukan **pada malam hari tanpa lampu tidur** (cahaya suasana redup atau
   tanpa cahaya).
3. **Lampu** dipasang otomatis: semua lampu di area bergabung ke ruangan. Lampu
   yang fluksnya ditemukan di perangkat (misalnya "806 lumen" pada model
   Zigbee2MQTT, atau "ceiling" di namanya) langsung dipakai otomatisasi; lampu
   tersembunyi (LED status) atau yang fluksnya tidak diketahui dipasang tetapi
   dibiarkan mati. Periksa di **Ubah ruangan > Lampu**: ✓ = dipakai
   otomatisasi, ✗ = dibiarkan. Untuk setiap lampu: **Dipakai otomatisasi**,
   lapisan, fluks dalam lumen (atau watt dan jenis lampu untuk
   memperkirakannya), **lampu utama** lapisannya, **tingkat minimum**, dan
   **kurva peredupan**. Lampu di luar area juga dapat dipasang. Lampu yang
   dimatikan tidak pernah dinyalakan, tidak dibandingkan dengan Adaptive
   Lighting, dan tidak disarankan lagi.

Daftarkan grup lampu atau anggotanya, jangan keduanya: integrasi menolak yang
kedua, karena setiap lampu akan menerima dua perintah.

Pengaturan ruangan opsional: **Nyala otomatis mulai / sampai** (rentang harian,
boleh lewat tengah malam) dan **Hanya saat ini menyala** (sensor biner,
pembantu, sakelar, atau jadwal, misalnya "rutinitas pagi selesai"). Di luar itu,
kehadiran tidak menyalakan ruangan; ruangan yang sudah menyala tetap menyala
sampai kosong. Opsi lampu: **Merah, bukan putih hangat, di malam hari**, untuk
lampu berwarna.

**Lampu yang tidak bisa diredupkan** (relai atau modul sakelar, mode warna
`onoff`) hanya menerima nyala dan mati, tidak pernah kecerahan atau warna. Lampu
yang bisa diredupkan di lapisannya dipakai lebih dulu; lampu nyala/mati hanya
menyala penuh jika kebutuhan yang tersisa mencapai **kebutuhan minimum**-nya
(seluruh keluarannya secara bawaan), sehingga tidak pernah memberi lebih banyak
cahaya dari yang dibutuhkan; turunkan untuk menerima sedikit kelebihan. Jika tidak, lampu tetap mati dan
bagiannya pindah ke lapisan lain: cermin besar tetap mati pada malam yang redup. Lampu yang bisa diredupkan tanpa suhu warna
tidak pernah menerima warna. **Jumlah lampu**: untuk grup lampu yang identik,
masukkan keluaran satu lampu dan jumlah lampunya (dihitung otomatis untuk grup
lampu Home Assistant). Lampu yang tidak merespons (tidak tersedia) dikeluarkan
dari rencana sampai kembali: lampu lain menggantikannya.

**Ruangan luar** (penggunaan **Luar ruangan**: taman, teras, fasad, parkir)
tidak mengikuti kurva sirkadian. Formulir kedua menanyakan: apa yang
menyalakannya (**Deteksi**, **Jadwal**, atau **Jadwal dan deteksi**: tingkat
dikurangi selama jadwal, penuh saat deteksi), **tingkat** (60 % keluaran tiap
lampu secara bawaan, tetap sepanjang malam), **tingkat dikurangi** yang dipakai
setelah jam opsional (misalnya 23:00) dan selama jadwal tanpa deteksi, **suhu
warna** tetap (2700 K secara bawaan, 2200 sampai 3000 K), dan ambang gelap.
Ruangan ini hanya menyala saat gelap: sensor cahaya di bawah 20 lx (terang lagi
di atas 50 lx) atau, tanpa sensor, matahari di bawah −2°. Jadwal berjalan dari
**Jadwal mulai** (kosong: begitu gelap) sampai **Jadwal sampai** (kosong: sampai
terang), apa pun kehadiran atau jeda saat tidak di rumah; di akhir jadwal lampu
dimatikan. Luas dan pengaturan malam diabaikan di luar, dan tidak ada EDI
melanopik.

**Sensor cahaya cadangan.** Ruangan membaca, sesuai urutan ini: sensor cahayanya
sendiri; **sensor cahaya cadangan**-nya (misalnya sensor dapur untuk pintu
masuk); lalu rantai rumah yang diatur di **Konfigurasi > Sensor cahaya
cadangan** (misalnya stasiun cuaca, tutupan awan, lalu `sun.sun`), kecuali
ruangan mematikan **Pakai sensor cadangan rumah**. Sensor pertama yang menjawab
dipakai; sensor yang tidak tersedia, tidak diketahui, atau diam selama 30 menit
(pengaturan rumah) dilewati sampai melapor lagi. Setiap sensor rantai
menentukan cara nilainya menjadi lux: lux (dengan faktor dan offset), iradiansi
dalam W/m² (sekitar 120 lx per W/m²), level 0-100 % (dua titik), tutupan awan
digabung dengan matahari, atau hanya matahari. Sensor rantai mengukur cahaya
luar: ruangan dalam hanya menerima **cahaya luar yang masuk ke ruangan** (2 %
secara bawaan). Sensor yang juga melihat lampu ruangan lain (dipinjam, atau
dipakai bersama beberapa ruangan) hanya menentukan kapan menyala: selama lampu
ruangan itu menyala, nilai sebelumnya dipertahankan, paling lama 30 menit, lalu
sumber berikutnya dipakai. Tingkat lampu tidak pernah diperiksa dengan sensor.
Sensor **Keputusan** menampilkan sumber yang dipakai (`measured_lux_source`:
entitas, peringkat 0 untuk sensor ruangan, 1 untuk cadangannya, 2 dan
seterusnya untuk rantai, serta apakah nilainya ditahan), `measured_lux_raw`,
`measured_lux`, dan `fallback_since`. Dengan rantai kosong, tidak ada yang
berubah untuk ruangan yang sudah ada.

**Ruang terbuka.** Ruangan yang membentuk satu ruang (ruang keluarga, meja makan,
beranda) ditautkan dengan **Ruang terbuka yang sama dengan** di pengaturan
salah satunya. Lampu ruangan tertaut tidak dihitung sebagai cahaya siang di
sensor ruangan ini: selama menyala, nilai sebelumnya dipertahankan, seperti
sensor bersama. Dan selama ruangan tertaut berpenghuni dan menyala, ruangan
kosong dan gelap di ruang yang sama mendapat **Cahaya di samping ruangan
tertaut yang berpenghuni** (20 % dari targetnya secara bawaan, pada lampu
ambien; 0 mematikannya), dan mati bersama ruangan itu. Sensor **Keputusan**
lalu menampilkan "Ruangan tertaut menyala".

**Beberapa sudut dalam satu ruangan.** Satu ruangan dapat memiliki beberapa
zona, misalnya ruang keluarga dengan sudut makan dan sudut baca, masing-masing
dengan lampu, sensor, dan pengaturannya sendiri, tanpa membuat area Home
Assistant untuk setiap sudut. Pilih **Tambah ruangan**, area yang sama, beri
nama zona, lalu pilih **Lampu zona**; isi luas sudut itu, bukan luas seluruh
ruangan. Ruangan tanpa nama zona adalah zona utama: entitasnya tetap, begitu
juga semua lampu yang tidak diambil zona lain. Satu lampu hanya milik satu zona
dan mempertahankan pengaturannya saat berpindah zona; lampu atau sensor yang
ditambahkan ke area kemudian disarankan untuk zona utama. Menghapus zona
mengembalikan lampunya ke zona utama.

Setiap zona memiliki perangkat sendiri dengan namanya, di area ruangan
(`switch.living_room_dining_corner_automation`), dan kartu dasbor menampilkannya
sebagai "Ruang keluarga · Sudut makan". Kehadiran hanya berpengaruh pada zonanya
sendiri. Karena semua zona berbagi satu ruang, lampu zona lain tidak dihitung
sebagai cahaya siang pada sensor cahaya suatu zona: selama lampu itu menyala,
nilai yang dibaca sebelumnya dipertahankan, seperti pada ruangan yang ditautkan.
Untuk cahaya lembut di sudut kosong di sebelah sudut yang terisi, tautkan juga
dengan **Ruang terbuka yang sama dengan**. Untuk mengubah nama atau lampunya: **Ubah
ruangan > Lampu zona**.

Tindakan **Atur adegan**, **Kembalikan lampu ke otomatis**, dan **Kalibrasi
ulang lampu** berlaku untuk semua zona di area yang dipilih; kolom `zone`
membatasinya ke zona tertentu, menurut namanya (`main` untuk zona utama).
Peristiwa `circadian_layers_manual_control` dan `circadian_layers_room_awake`
memiliki kunci `zone`, kosong untuk zona utama. Perbaikan melaporkan lampu zona
yang keluar dari area (lampu dikeluarkan dari zona), atau yang dihapus,
dinonaktifkan, atau diganti namanya.

Untuk mengubah area Home Assistant yang terpisah menjadi zona dalam satu
ruangan:

1. Catat pengaturan ruangan yang akan digabungkan (sensor, tingkat, pengaturan
   sensor menurut periode).
2. Pindahkan perangkatnya ke area Home Assistant milik ruangan utama.
3. Tambahkan ruangan pada area itu: beri nama zona, pilih lampunya, dan aktifkan
   **Pindahkan lampu dari zona lainnya**, agar pengaturannya tetap. Lalu isi
   pengaturan yang sudah dicatat.
4. Hapus ruangan lama, yang kini dilaporkan Perbaikan tidak punya lampu aktif.

**Grup lampu** (grup Zigbee2MQTT, deCONZ, atau Home Assistant): lihat
*Jaringan Zigbee dan grup* di *Kendali lampu*.

**Lampu dengan cahaya aksen** (cincin RGB di sekitar panel putih lampu
langit-langit, misalnya AwoX): warna menyalakan cincin, bukan panelnya. Opsi
lampu **Hanya putih** hanya mengirim suhu warna, dibatasi pada yang paling
hangat, tidak pernah warna (juga tidak merah di malam hari). Opsi ini aktif
secara bawaan untuk produsen yang dikenal.

**Strip LED yang tetap gelap saat dinyalakan.** Beberapa pengendali strip LED
tidak menyala saat dinyalakan dari mati dengan transisi ke tingkat rendah: Home
Assistant menampilkannya menyala, dengan kecerahan yang benar, tetapi tetap
gelap. Opsi lampu **Nyalakan tanpa transisi** mengirim perintah penyalaan tanpa
transisi sama sekali, juga saat lampu dinyalakan dari aplikasi, tombol, atau
asisten suara; adaptasi bertahap dan pemadaman tetap memakai transisinya. Untuk
lampu yang tidak langsung menyala pada tingkat rendah bahkan tanpa transisi,
**tingkat awal** (kosong secara bawaan) menyalakannya dulu pada tingkat itu,
lalu menurunkannya ke target 1,5 detik kemudian. Setelah menyala, lampu turun
sampai tingkat minimumnya seperti biasa.

**Sensor yang hanya melaporkan perubahan.** Banyak sensor kehadiran hanya
mengirim tingkat cahaya saat berubah: di ruangan gelap dan kosong, sensor bisa
diam berjam-jam padahal berfungsi. Sensor cahaya hanya dianggap macet jika baik
sensor itu maupun sensor lain pada perangkat yang sama (okupansi, terakhir
terlihat…) tidak melapor selama batas waktu. Setiap ruangan dapat menetapkan
batas waktunya sendiri (**Sensor cahaya dianggap macet setelah**, kosong: milik
rumah); 0 berarti tidak pernah macet: hanya sensor yang tidak tersedia yang
memindahkan ruangan ke sensor cadangannya.

**Pengaturan sensor menurut periode.** Banyak radar kehadiran punya mode,
sensitivitas, atau jeda yang cocok di siang hari tetapi tidak di malam hari:
mode "kehadiran" mendeteksi orang yang diam di sofa, tetapi di malam hari membuat
ruangan tetap terisi berjam-jam karena orang tidur atau hewan peliharaan yang
tidur. **Ubah ruangan > Pengaturan sensor menurut periode** memberi entitas
`select` atau `number` (nol, satu, atau beberapa baris) **nilai siang** dan
**nilai malam**, misalnya `general_model` di siang hari dan `basic_detection` di
malam hari. Nilai malam dikirim saat ruangan masuk malamnya (waktu tidurnya,
atau mode tidur), nilai siang saat malam berakhir (kehadiran pertama setelah
waktu bangun); masing-masing dikirim ulang sekali 30 detik kemudian, karena
banyak pengaturan ini hanya bisa ditulis dan entitas menampilkan nilai terakhir
yang dikirim, bukan nilai di perangkat. Formulir hanya menerima opsi dari
`select`, atau angka dalam batas `number`. Pengaturan yang diubah manual tetap
berlaku sampai pergantian berikutnya. Saat mulai dan setelah integrasi dimulai
ulang, nilai periode saat ini hanya dikirim jika berbeda dari nilai terakhir yang
dikirim. Entitas yang tidak tersedia menerima nilainya saat kembali (peringatan
di log). Sensor **Keputusan** menampilkan `sensor_settings`: periode saat ini dan
pergantian terakhir (waktu, dan per entitas `ok`, `failed`, atau `waiting`).
Kehadiran tetap dihitung dari detektor yang sama. Perhatikan bahwa malam dimulai
pada waktu tidur: di ruang keluarga, orang yang diam menonton TV setelah waktu
itu tidak lagi terdeteksi dalam mode gerakan saja; jika perlu, beri ruangan itu
waktu tidur yang lebih larut.
Dengan **Bangun saat gerakan pertama**, nilai siang menunggu gerakan itu (lihat *Malam dan bangun*).

Perubahan pada pengaturan, ruangan, atau lampu berlaku 2 detik setelah
perubahan terakhir disimpan: integrasi lalu dimulai ulang sekali, dan
entitasnya sebentar tidak tersedia. Beberapa perubahan berturut-turut hanya
memicu satu kali mulai ulang.

## Entitas

Setiap ruangan mendapat perangkat **Circadian Layers** yang ditempatkan di
areanya, sehingga nama entitas diawali nama ruangan.

Sakelar ruangan adalah entitas konfigurasi: mematikan seluruh area ("matikan
kamar tidur" lewat asisten suara, aplikasi, atau tombol) mematikan lampunya
tetapi membiarkan sakelar-sakelar ini seperti semula.

- **Otomasi**: apakah integrasi mengelola ruangan ini. Saat mati, semua lampu
  dibiarkan, termasuk lampu yang dinyalakan manual. Untuk mematikan hanya
  penyalaan berdasarkan kehadiran, matikan **Nyala saat ada gerakan**.
- **Adopsi penyalaan eksternal**, **Nyala saat ada gerakan**, dan **Pelacakan
  sirkadian**: tiga sakelar, menyala secara bawaan, yang dapat diubah oleh
  skenario. Lihat Kendali lampu.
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
  tingkat terukur, ambang, keluaran yang direncanakan untuk setiap lampu dan
  cara lampu dikendalikan (`kind`: onoff, brightness, color_temp, atau color),
  lampu yang tidak merespons (`unavailable_lamps`), dan apa yang mencegah
  ruangan menyala saat tidak diizinkan (`not_allowed_by`: allow_entity atau
  schedule).
- **Fase sirkadian** (diagnostik): fase ruangan, dengan waktu tidurnya
  (`bedtime`), waktu bangunnya (`wake_time`), dan `wake_pending` (benar antara
  waktu bangun dan gerakan pertama).
- **Adegan**: normal, bersih-bersih (semua lampu penuh), bioskop (cahaya ambien
  redup), tidur (pencahayaan malam), atau kerja (tingkat siang tetap di malam
  hari, lebih banyak cahaya tugas).
- **Intensitas** (10 hingga 200 %, bawaan 100 %): langsung menskalakan target
  ruangan, tanpa memulai ulang integrasi, untuk skenario (tamu, sakit kepala)
  atau kenop. Batas sirkadian tetap berlaku di malam hari.
- **Penyesuaian** (konfigurasi): kecerahan dan warna (bawaan), hanya
  kecerahan, atau hanya warna. Bagian yang tidak disertakan tidak pernah
  dikirim, dan mengubahnya secara manual bukan kontrol manual.

Hanya pemilih **Adegan** dan **Intensitas** yang merupakan entitas biasa. Sensor (target, lumen,
kehadiran, keputusan) adalah entitas diagnostik dan sakelar adalah entitas
konfigurasi: Home Assistant tidak menampilkannya di kartu area dan dasbor yang
dibuat otomatis, sedangkan otomasi, skrip, dan halaman perangkat tetap
memakainya seperti biasa.

Entitas rumah: **Mode tidur** (malam di mana-mana), **Jeda saat tidak di rumah**, dan
**Fase sirkadian**, yang atributnya memberi jam menuju waktu tidur, elevasi
matahari, dan porsi tiap lapisan.

Nilai dibulatkan (1 lx, atau 0,1 lx untuk EDI melanopik
di bawah 10 lx; 10 K; 10 lm) dan hanya dipublikasikan bila berubah
setidaknya 2 % (setidaknya sekali setiap 15 menit), agar basis data riwayat tetap
kecil. Lampu tetap mengikuti perhitungan yang tepat. Atribut rinci **Keputusan**
(tingkat terukur, ambang, lampu) dan **Fase sirkadian** (jam menuju waktu tidur,
matahari, porsi lapisan) hanya menampilkan keadaan saat ini dan tidak disimpan
dalam riwayat, dan dapat terlambat hingga satu menit. Statusnya sendiri selalu
langsung dipublikasikan.

Tanpa sensor cahaya, ruangan dianggap gelap setiap kali ada orang.

**Sensor cahaya yang tidak memberi nilai lux.** Sensor numerik apa pun dapat
dipilih, termasuk "luminance" sensor kehadiran seperti Tuya TS0601, yang memakai
satuannya sendiri dan menunjukkan nilai jauh di atas nol saat gelap. Kalibrasi
dari **Ubah ruangan > Kalibrasi sensor cahaya**: asisten mematikan lampu
ruangan, lalu menyalakannya 40 % dan 100 %, menunggu sensor stabil, dan
menampilkan nilainya setiap kali. Masukkan nilai luxmeter di samping sensor
(aplikasi ponsel sudah cukup), atau biarkan kosong: tanpa nilai luxmeter, hanya
latar ruangan gelap yang dikurangi. Layar hasil menampilkan koreksi
`lux = (nilai − offset) × faktor` dan linearitasnya (R²; di bawah 0,95 sensor
tidak linear dan koreksinya hanya perkiraan) sebelum disimpan. Lakukan di malam
hari atau dengan tirai tertutup; lampu kembali seperti semula. Sensor
**Keputusan** menampilkan nilai mentah `sensor_value` dan nilai terkoreksi
`measured_lux`. Mengganti sensor di pengaturan ruangan menghapus kalibrasinya.
Ruangan yang memakai sensor ruangan lain, sebagai sensor utama atau cadangan,
memakai kalibrasi yang dibuat di ruangan itu, kecuali ruangan ini
mengkalibrasinya sendiri.

## Kartu dasbor

Integrasi ini menyertakan kartu untuk dasbor. Kartu dimuat sendiri: tidak ada
sumber daya yang perlu ditambahkan. Edit dasbor, pilih **Tambah kartu** lalu
**Circadian Layers**, atau tulis `type: custom:circadian-layers-card` di kartu
manual. Jika kartu tidak muncul setelah pemasangan atau pembaruan, muat ulang
halaman (di aplikasi pendamping: Pengaturan > Aplikasi pendamping > Debugging >
Reset cache frontend).

Kartu menampilkan:

- di bagian atas, **Fase sirkadian** dan waktu tidur, dengan sakelar
  **Mode tidur** dan **Jeda saat tidak di rumah**;
- untuk setiap ruangan: bohlam yang menyala saat integrasi menerangi ruangan,
  **Keputusan**, ikon kehadiran, target iluminansi dan suhu warna (dengan titik
  berwarna putih tersebut), sakelar **Otomasi** dan **Nyala saat ada gerakan**,
  penggeser **Intensitas**, dan **Adegan**.

Ketuk nama ruangan untuk membuka **Keputusan**-nya, dengan keluaran yang
direncanakan untuk setiap lampu, atau ketuk fase untuk melihat jam menuju waktu
tidur dan porsi setiap lapisan. Label mengikuti bahasa pengguna Home Assistant.

Opsi, di YAML kartu:

| Opsi | Bawaan | Kegunaan |
|---|---|---|
| `title` | tidak ada | Judul di atas kartu |
| `rooms` | semua ruangan | Id area atau nama ruangan yang ditampilkan, dalam urutan ini |
| `show_household` | `true` | Tampilkan fase, waktu tidur, dan sakelar rumah |

## Kendali lampu

- **Menyalakan**: saat ada orang dan ruangan lebih gelap dari targetnya, lampu
  menyala pada tingkat dan warna yang direncanakan (transisi 1 detik).
- **Mengikuti hari**: selama ruangan terang, lampu mengikuti rencana setiap
  menit dengan transisi lambat (bawaan 30 detik). Perintah hanya dikirim jika
  perubahannya terlihat.
- **Tetap menyala**: setelah dinyalakan, ruangan tetap terang selama ada orang,
  walaupun sensor cahaya melihat cukup cahaya, karena sensor melihat lampu itu
  sendiri.
- **Mematikan**: saat ruangan kosong (setelah jeda mati), selama jeda saat tidak
  di rumah, atau saat tidak ada cahaya yang direncanakan (malam hari di ruangan
  tanpa lampu malam).
- **Warna**: dalam kelvin untuk lampu putih. Di bawah putih terhangat sebuah
  lampu, lampu berwarna mendapat putih hangat yang sama sebagai warna; lampu
  yang hanya putih tetap pada putih terhangatnya.
- **Penyalaan dari luar**: perintah nyala, mati, atau alihkan biasa dari
  aplikasi, asisten suara, tombol, atau sakelar dinding diikuti (**Adopsi
  penyalaan eksternal** aktif). Lampu yang dinyalakan dengan cara ini mendapat
  kecerahan dan warna ruangan dan mati bersama ruangan; lampu itu juga tetap
  menyala di ruangan tanpa sensor kehadiran. Lampu yang dimatikan di ruangan
  yang terang tetap mati.
- **Kendali manual**: perintah yang mengatur kecerahan, warna, atau efek (atau
  perintah apa pun saat **Adopsi penyalaan eksternal** mati) membiarkan lampu
  itu. Lampu kembali ke otomatis setelah jeda yang diatur di pengaturan rumah
  (**Kembali ke otomatis setelah**, bawaan 60 menit) atau saat ruangan kosong.
  Mematikan sakelar **Otomasi** sebuah ruangan membiarkan lampunya apa adanya.
  Menyalakannya kembali mengadopsi lampu yang dinyalakan sementara itu (jika
  **Adopsi penyalaan eksternal** menyala).
- **Nyala saat ada gerakan** mati: kehadiran tidak lagi menyalakan atau
  mematikan ruangan. Lampu yang sudah menyala tetap menyala dan terus mengikuti
  hari.
- **Pelacakan sirkadian** mati: lampu hanya dinyalakan dan dimatikan, tanpa
  kecerahan atau warna yang dihitung.
- **Menyalakan lewat Home Assistant**: perintah menyalakan biasa dari
  aplikasi, asisten suara, atau tombol mendapat kecerahan dan warna ruangan
  sebelum dikirim: lampu langsung menyala dengan benar, dalam satu perintah,
  alih-alih sesaat menampilkan pengaturan terakhirnya. Grup mendapat kecerahan
  dengan cara ini, lalu warnanya sesaat kemudian.
- **Yang diambil alih perubahan manual**: hanya yang berubah (pengaturan rumah
  **Perubahan manual mengambil alih**). Lampu yang diredupkan manual tetap
  mengikuti warna ruangan; lampu yang diberi warna lain tetap mendapat bagian
  kecerahannya dan padam bersama ruangan. Pilih **Seluruh lampu** untuk
  menyerahkan seluruh lampu, seperti sebelumnya.
- **Perubahan di luar Home Assistant** (peredup, aplikasi pabrikan) pada lampu
  yang menyala juga dianggap kontrol manual, setelah transisi lampu selesai.
  Lampu yang melaporkan warna yang sama dalam mode lain (suhu warna dibaca
  ulang sebagai xy) tidak dianggap berubah.
- **Mode tidur** mengembalikan lampu yang diubah manual ke otomatis: lampu
  mengikuti malam.
- **Lampu yang menyala sendiri lagi** setelah tidak tersedia (listrik padam,
  jaringan putus) dimatikan di ruangan yang dinyalakan oleh kehadiran jika tidak
  ada yang meminta cahaya di sana; di ruangan yang menyala, atau jika sudah
  diadopsi, lampu mendapat cahaya ruangan.

Layanan:

- **Mulai waktu tidur** (`circadian_layers.bedtime`): mode tidur sekarang, atau
  pada jam tertentu. Mode tidur berakhir sendiri pada kehadiran pertama setelah
  jam bangun.
- **Kembalikan lampu ke otomatis** (`circadian_layers.reset_manual`): untuk area
  tertentu atau untuk semua ruangan.
- **Atur adegan** (`circadian_layers.set_scene`): menempatkan ruangan dari
  beberapa area ke adegan yang sama sekaligus, misalnya `cinema` untuk ruang
  keluarga dan meja makan bersama. `normal` kembali ke perilaku biasa.
- **Serahkan lampu ke pengguna** (`circadian_layers.set_manual`): menjadikan
  lampu (atau hanya kecerahan atau warnanya) kontrol manual, seolah diubah
  manual, atau mengembalikannya ke otomatis dengan **Manual** mati.
- **Kalibrasi ulang lampu** (`circadian_layers.recalibrate`): mengukur apa
  yang ditambahkan setiap lampu di ruangan ke sensor cahaya milik ruangan.
  Semua lampu dimatikan, lalu masing-masing sendirian menyala penuh sebentar,
  kemudian dikembalikan seperti semula. Sebaiknya setelah gelap. Kompensasi
  cahaya siang lalu dapat langsung dimulai. Dengan **Lupakan**, ruangan justru
  melupakan apa yang telah dipelajari.

Saat lampu masuk kontrol manual, Home Assistant memicu peristiwa
`circadian_layers_manual_control`, dengan `entity_id`, `room`, `area_id`, dan
`parts` (brightness, color), untuk otomasi.

**Waktu tidur yang berubah setiap hari.** Waktu tidur mengatur malam hari
(cahaya diturunkan selama 3 jam sebelumnya) dan awal malam. Di pengaturan rumah,
**Waktu tidur dari entitas** menerima `input_datetime` atau sensor waktu
(misalnya waktu salat ditambah 30 menit, atau alarm ponsel): selama memberi jam,
nilainya menggantikan waktu tidur tetap, dan sensor **Fase sirkadian**
menampilkan waktu yang dipakai. Layanan **Mulai waktu tidur** berbeda: layanan
ini tidak menggeser waktu tidur, melainkan menyalakan mode tidur (malam di
mana-mana) sekarang atau pada jam yang diberikan, untuk satu malam.

### Kompensasi cahaya siang

Mati secara bawaan. Di **Konfigurasi > Kompensasi cahaya siang (loop
tertutup)**, nyalakan untuk rumah dan atur **jeda awan** (bawaan 5 menit).
Sebuah ruangan dapat menyalakan atau mematikannya untuk dirinya sendiri di
pengaturannya (kosong: pengaturan rumah).

Saat aktif, lampu di ruangan yang menyala hanya menambah apa yang tidak
diberikan cahaya siang: langsung naik saat cahaya siang berkurang, dan baru
turun setelah cahaya siang tetap lebih tinggi selama jeda awan, agar awan yang
lewat tidak membuatnya naik-turun. Selama ruangan menyala, lampu tidak pernah
turun di bawah 10 % dari target. Malam serta adegan Bioskop, Bersih-bersih dan
Tidur tidak dikompensasi.

Hanya memakai sensor cahaya **milik** ruangan itu sendiri. Sensor pinjaman dari
ruangan lain, atau rantai cadangan, tetap hanya dipakai untuk memutuskan kapan
menyala.

Sebelum mulai, ruangan mempelajari apa yang ditambahkan setiap lampunya ke
sensor. Setelah langit gelap, setiap pembacaan stabil (lampu tidak berubah
selama 90 detik) adalah sampel; kompensasi mulai setelah 3 pembacaan dengan
keluaran lampu yang berbeda, biasanya setelah beberapa malam,
atau langsung dengan layanan **Kalibrasi ulang lampu**. Sensor diagnostik
ruangan menampilkan `daylight_compensation` (off, no_own_sensor, learning atau
active), `daylight_lux` (cahaya siang yang tidak perlu diberikan lampu) dan,
untuk setiap lampu, `sensor_lux_per_1000_lm`.

### Jaringan Zigbee dan grup

Perintah ke **grup** Zigbee (Zigbee2MQTT, deCONZ) adalah broadcast: perintah
itu melintasi seluruh jaringan, dan koordinator Zigbee hanya menampung sedikit
broadcast sekaligus, masing-masing selama beberapa detik. Terlalu banyak
sekaligus (beberapa grup disesuaikan pada detik yang sama, kecerahan dan warna
dikirim bersamaan) dan koordinator kehilangan sebagian: Zigbee2MQTT lalu
mencatat galat `dataRequestExt` dan lampu melewatkan satu langkah.

Circadian Layers mengatur ritme perintahnya:

- grup dikenali dari daftar anggotanya (`group_entities`, `entity_id`) atau
  dari model perangkatnya ("Group" di Zigbee2MQTT); opsi lampu **Grup lampu**
  memaksa pilihan ke salah satu arah;
- grup menerima kecerahan, lalu warna setelah setengah transisi berlalu, dan
  hanya properti yang berubah secara terlihat (5/255 untuk kecerahan, 100 K
  untuk warna);
- semua perintah rumah melewati satu antrean: minimal 300 ms antara dua
  perintah, paling banyak 4 perintah grup per 10 detik, menyalakan dan
  mematikan lebih dulu;
- penyesuaian bertahap tiap ruangan digeser dengan jeda tetap (0 sampai 45
  detik), agar ruangan tidak mengirim pada detik yang sama; lampu yang masih
  dalam transisi tidak menerima perintah baru, kecuali keputusannya berubah
  (menyalakan, mematikan, adegan, mode tidur).

Pengaturan, di **Konfigurasi > Perintah ke lampu**: transisi penyesuaian
(30 detik; 30 sampai 45 detik cocok untuk grup), jeda tambahan antara
kecerahan dan warna (0 ms), selang minimal antara dua perintah (300 ms), dan
perintah grup per 10 detik (4). Jika galat masih muncul, perpanjang transisi,
turunkan batas grup, atau kendalikan bohlam satu per satu alih-alih grupnya
(setiap perintah lalu hanya mencapai satu lampu, tanpa broadcast). Diagnostik
integrasi (**Unduh diagnostik**) menampilkan perintah yang dikirim, ditahan,
diganti, dan ditolak, serta lonjakan terbesar dalam 10 detik.

Ada dua pengaturan lain di sana: **Lengkapi perintah menyalakan** (nyala
secara bawaan, lihat Kendali lampu) dan **Deteksi perubahan di luar Home
Assistant** (nyala secara bawaan). Matikan yang kedua jika lampu melaporkan
nilai sendiri dan keliru dianggap kontrol manual. Diagnostik juga mencantumkan
setiap lampu: apa yang dilaporkannya, apa yang terakhir diminta, dan apakah
lampu itu manual atau diadopsi.

## Nilai bawaan

Iluminansi horizontal rata-rata, dalam lux.

| Ruangan | Siang | Petang | Malam |
|---|---|---|---|
| Lorong atau bordes | 100 | 40 | 3 |
| Tangga | 100 | 60 | 5 |
| Ruang keluarga | 150 | 60 | 3 |
| Dapur | 300 | 100 | 5 |
| Kamar tidur | 100 | 25 | 1 |
| Ruang kerja | 300 | 150 | mati |
| Kamar mandi | 200 | 80 | 3 |

## Pemecahan masalah

Sensor **Keputusan** memberi alasan keputusan terakhir: otomasi mati, nyala saat ada gerakan mati, belum
diizinkan, dijeda saat tidak di rumah, tidak ada orang, tidak ada cahaya yang
direncanakan, sudah cukup terang, matahari cukup tinggi, atau cahaya diperlukan.
Sensor **lumen yang kurang** menunjukkan saat lampu di sebuah ruangan tidak cukup
kuat untuk targetnya.

Ruangan luar menambah dua alasan: terang di luar, dan di luar jadwal.

Mulai ulang Home Assistant menyimpan semuanya: sakelar, adegan, lampu manual
atau yang diadopsi, ruangan yang menyala, mode tidur, dan waktu tidur yang
dijadwalkan.

**Perbaikan** (Pengaturan > Perbaikan) memperingatkan saat sebuah lampu juga
ada di Adaptive Lighting (keduanya akan berebut), dan menyarankan lampu atau
sensor yang ditambahkan ke area ruangan tetapi belum dikonfigurasi. Saran yang
diabaikan hanya muncul lagi jika daftarnya berubah. Konflik hilang begitu lampu
dikeluarkan dari Adaptive Lighting, dan entitas tersembunyi (misalnya LED
status) tidak pernah disarankan.

Perbaikan juga menandai pengaturan yang dibutuhkan otomatisasi: lampu tanpa
keluaran, ruangan tanpa lampu aktif atau tanpa sensor kehadiran, sensor cahaya
yang tidak melaporkan lux atau tidak pernah mendekati 0 dalam 24 jam (perlu
dikalibrasi), sensor cahaya yang tidak tersedia lebih dari satu jam, lampu yang
tidak tersedia lebih dari 24 jam, dan entitas waktu tidur atau waktu
bangun yang sudah tidak ada atau tidak memberi jam (entitas waktu
punya 5 menit setelah Home Assistant mulai sebelum dilaporkan tidak ditemukan).
Setiap peringatan hilang sendiri setelah diperbaiki; abaikan yang memang Anda
inginkan (misalnya ruangan yang sengaja tanpa sensor kehadiran).

**Cahaya terukur saat lampu mati, atau lampu menyala tanpa efek.** Jika
ruangan memiliki sensor cahaya sendiri dan integrasi sudah mempelajari apa yang
ditambahkan setiap lampu (lihat *Kompensasi cahaya siang*), integrasi
membandingkan, saat langit sudah gelap, cahaya terukur dengan cahaya yang
seharusnya diberikan lampu. Jika ruangan kosong, semua lampu melaporkan dirinya
mati dan sensor masih mengukur jauh lebih banyak daripada cahaya sebelumnya
(lebih dari 3 kali dan lebih dari 20 lx, selama sedikitnya 2 menit), lampu dalam
grup mungkin melewatkan perintah mati: perintah dikirim ulang ke semua lampu
ruangan, paling banyak dua kali, berselang beberapa menit. Jika cahaya tetap
ada, Perbaikan menampilkan **Cahaya terukur saat semua lampu mati**, dan tidak
ada lagi yang dikirim sampai ruangan dinyalakan lagi. Setelah penyalaan dari
gelap, kenaikan yang jauh di bawah perkiraan menampilkan **Lampu menyala tanpa
efek terukur** (coba **Nyalakan tanpa transisi** pada lampu itu). Tidak ada
pemeriksaan pada siang hari, dengan sensor pinjaman atau sensor rumah, selama
lampu di area yang tidak dikendalikan ruangan menyala, atau selama ruangan
tertaut atau ruangan lain yang menerangi sensor menyala. Sensor **Keputusan**
menampilkan `anomaly`, `anomaly_lamps`, `anomaly_details`, dan
`switch_off_retries`.

**Cara lampu tanpa efek dikenali.** Hanya pada malam hari (matahari lebih dari
6° di bawah cakrawala). Acuannya adalah median pembacaan saat semua lampu mati
selama 10 menit terakhir: lonjakan singkat sensor tidak dihitung, kenaikan yang
bertahan dihitung. Pembacaan saat lampu menyala adalah median selama sekitar
satu menit, diambil 90 detik setelah penyalaan. Perbaikan baru menampilkan
pemberitahuan setelah dua penyalaan berturut-turut tanpa efek, dengan lampu yang
sama; yang pertama hanya dicatat di log (tingkat info) dan diagnostik, dan satu
penyalaan normal menghapus semuanya. Pemberitahuan memuat acuan, pembacaan,
kenaikan terukur, dan kenaikan yang diharapkan: acuan yang jauh di atas tingkat
biasa ruangan saat gelap menunjuk ke sensor, bukan ke lampu.

Pengaturan ruangan **Periksa efek lampu** menyalakan atau mematikan pemeriksaan
ini. Jika kosong, pemeriksaan aktif, kecuali jika sensor cahaya termasuk area
lain dari ruangan: lampu lalu menambahkan terlalu sedikit cahaya padanya untuk
perbandingan yang andal. Matikan jika sensor tidak stabil. Pemeriksaan cahaya
saat semua lampu mati tidak terpengaruh.

## Referensi

- Brown T.M. et al., *Recommendations for daytime, evening, and nighttime indoor
  light exposure to best support physiology, sleep, and wakefulness in healthy
  adults*, PLOS Biology, 2022.
- CIE S 026:2018 dan CIE TN 015:2023 (EDI melanopik).
- IES Lighting Handbook, edisi ke-10, dan EN 12464-1:2021 (tingkat iluminansi).
