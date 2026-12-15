
from tkinter import *  # Membuat tampilan antarmuka aplikasi (GUI)
from tkinter import messagebox  # Menampilkan pesan informasi, peringatan, dan error
from pathlib import Path  # Mengatur lokasi file dan folder
import csv  # Membaca dan menyimpan data dalam file CSV
import re  # Mengolah dan menyesuaikan format teks
from datetime import datetime  # Mengambil tanggal dan waktu konsumsi makanan
import hashlib  # Mengubah kata sandi menjadi hash agar lebih aman
import secrets  # Membuat salt acak untuk meningkatkan keamanan kata sandi
import hmac  # Membandingkan hash kata sandi secara aman saat login

# Menentukan lokasi folder utama aplikasi
folder_utama = Path(__file__).resolve().parent

# Menentukan lokasi folder gambar
folder_foto = folder_utama / "Photo icon"

# Menentukan lokasi CSV untuk menyimpan akun pengguna
file_akun = folder_utama / "data" / "data_akun.csv"

# Menyimpan ID akun pengguna yang sedang login
id_akun_aktif = None

#=================DATA KALORI MAKANAN==================#

# File data_makanan.csv dapat diletakkan sejajar dengan uas.py
# atau di dalam folder data.
KANDIDAT_FILE_MAKANAN = [
    folder_utama / "data_makanan.csv",
    folder_utama / "data" / "data_makanan.csv",
    folder_utama / "data_makanan.csv.csv",
    folder_utama / "data_makanan.csv(1).csv",
]


def normalisasi_nama(nama):
    """Menyamakan huruf besar/kecil dan spasi nama makanan."""
    return re.sub(r"\s+", " ", str(nama or "").strip().lower())


def normalisasi_kolom(nama):
    return str(nama or "").strip().lower().replace(" ", "_").replace("-", "_")


def load_data_kalori():
    """Membaca nama makanan dan kalori per porsi dari CSV."""
    for file_makanan in KANDIDAT_FILE_MAKANAN:
        if not file_makanan.exists():
            continue

        try:
            with open(file_makanan, "r", newline="", encoding="utf-8-sig") as file:
                contoh = file.read(4096)
                file.seek(0)

                try:
                    dialect = csv.Sniffer().sniff(contoh, delimiters=",;")
                except csv.Error:
                    dialect = csv.excel

                pembaca = csv.DictReader(file, dialect=dialect)
                if not pembaca.fieldnames:
                    continue

                kolom = {
                    normalisasi_kolom(nama): nama
                    for nama in pembaca.fieldnames
                    if nama and str(nama).strip()
                }

                kolom_nama = next(
                    (kolom[k] for k in ("nama_makanan", "nama", "makanan", "food_name") if k in kolom),
                    None
                )
                kolom_kalori = next(
                    (kolom[k] for k in ("kalori_kkal", "kalori", "kkal", "kcal", "calories") if k in kolom),
                    None
                )

                if not kolom_nama or not kolom_kalori:
                    continue

                data_kalori = {}
                for baris in pembaca:
                    nama = str(baris.get(kolom_nama, "") or "").strip()
                    nilai = str(baris.get(kolom_kalori, "") or "").strip()
                    angka = re.search(r"-?\d+(?:[.,]\d+)?", nilai)

                    if nama and angka:
                        kalori = float(angka.group().replace(",", "."))
                        if kalori.is_integer():
                            kalori = int(kalori)
                        data_kalori[normalisasi_nama(nama)] = kalori

                # Abaikan CSV yang hanya berisi header tanpa data.
                if data_kalori:
                    print(f"Data kalori berhasil dibaca dari: {file_makanan.name}")
                    return data_kalori

        except (OSError, csv.Error, UnicodeDecodeError) as error:
            print(f"Gagal membaca {file_makanan.name}: {error}")

    print("Peringatan: data_makanan.csv tidak ditemukan atau belum berisi data kalori.")
    return {}


DATA_KALORI = load_data_kalori()

# Beberapa nama pada tampilan berbeda sedikit dari nama di CSV,
# tetapi merujuk pada makanan yang sama.
ALIAS_KALORI = {
    "sate": "sate ayam",
    "sayur kangkung": "tumis kangkung",
    "es teh": "es teh manis",
}


def ambil_kalori(nama_makanan):
    nama_normal = normalisasi_nama(nama_makanan)
    nama_csv = ALIAS_KALORI.get(nama_normal, nama_normal)
    return DATA_KALORI.get(nama_csv)


def format_angka(nilai):
    return f"{nilai:g}"


def konversi_porsi(nilai):
    try:
        return float(str(nilai).strip().replace(",", "."))
    except (TypeError, ValueError):
        return 0


def hitung_total_kalori_pilihan(pilihan):
    total = 0
    belum_ada_data = []

    for nama, porsi in pilihan.items():
        if porsi <= 0:
            continue

        kalori = ambil_kalori(nama)
        if kalori is None:
            belum_ada_data.append(nama)
        else:
            total += kalori * porsi

    return total, belum_ada_data


def hitung_total_kalori_riwayat(data_riwayat, tanggal=None, waktu_makan=None):
    total = 0

    for data in data_riwayat:
        if tanggal and data.get("Tanggal", "") != tanggal:
            continue
        if waktu_makan and data.get("Waktu Makan", "") != waktu_makan:
            continue

        kalori = ambil_kalori(data.get("Nama Makanan", ""))
        porsi = konversi_porsi(data.get("Porsi", 0))

        if kalori is not None:
            total += kalori * porsi

    return total


# Membuat jendela utama aplikasi
window = Tk()
window.title("Mood Calories")
window.geometry("500x800")
window.configure(bg="#FFFFFF")


# Untuk menghapus tampilan halaman sebelumnya
def bersihkan():
    for widget in window.winfo_children():
        widget.destroy()


# Lokasi file untuk menyimpan riwayat makanan
file_riwayat = Path(__file__).resolve().parent / "riwayat_makanan.csv"


# Membaca data riwayat dari file CSV
# Membaca riwayat hanya milik akun yang sedang login
def baca_riwayat():
    if id_akun_aktif is None or not file_riwayat.exists():
        return []

    try:
        with open(file_riwayat, "r", newline="", encoding="utf-8-sig") as file:
            pembaca = csv.DictReader(file)

            if not pembaca.fieldnames or "id_akun" not in pembaca.fieldnames:
                return []

            return [
                data for data in pembaca
                if data.get("id_akun", "").strip() == str(id_akun_aktif)
            ]

    except (OSError, csv.Error, UnicodeDecodeError):
        return []


# Menyimpan riwayat berdasarkan ID akun
def simpan_riwayat(pilihan, waktu_makan):
    if id_akun_aktif is None:
        return False

    makanan_dipilih = []

    for nama, porsi in pilihan.items():
        if porsi > 0:
            makanan_dipilih.append((nama, porsi))

    if len(makanan_dipilih) == 0:
        return False

    kolom = [
        "id_akun",
        "Tanggal",
        "Jam",
        "Waktu Makan",
        "Nama Makanan",
        "Porsi"
    ]

    semua_data = []

    # Membaca data lama agar tidak terhapus
    if file_riwayat.exists():
        try:
            with open(file_riwayat, "r", newline="", encoding="utf-8-sig") as file:
                pembaca = csv.DictReader(file)

                for data in pembaca:
                    semua_data.append({
                        "id_akun": data.get("id_akun", ""),
                        "Tanggal": data.get("Tanggal", ""),
                        "Jam": data.get("Jam", ""),
                        "Waktu Makan": data.get("Waktu Makan", ""),
                        "Nama Makanan": data.get("Nama Makanan", ""),
                        "Porsi": data.get("Porsi", "")
                    })

        except (OSError, csv.Error, UnicodeDecodeError):
            return False

    sekarang = datetime.now()
    tanggal = sekarang.strftime("%d-%m-%Y")
    jam = sekarang.strftime("%H:%M")

    for nama, porsi in makanan_dipilih:
        semua_data.append({
            "id_akun": str(id_akun_aktif),
            "Tanggal": tanggal,
            "Jam": jam,
            "Waktu Makan": waktu_makan,
            "Nama Makanan": nama,
            "Porsi": porsi
        })

    with open(file_riwayat, "w", newline="", encoding="utf-8") as file:
        penulis = csv.DictWriter(file, fieldnames=kolom)
        penulis.writeheader()
        penulis.writerows(semua_data)

    return True


# Lokasi file CSV untuk menyimpan data profil pengguna
file_profil = Path(__file__).resolve().parent / "profil_pengguna.csv"

# Data profil sementara sebelum dibaca dari file CSV
profil_pengguna = {
    "nama": "",
    "umur": "",
    "tinggi": "",
    "berat": ""
}


# Membaca data profil dari file CSV
# Jika file belum tersedia, gunakan data profil kosong

# Membaca profil berdasarkan ID akun yang sedang login
def baca_profil():
    profil_kosong = {
        "nama": "",
        "umur": "",
        "tinggi": "",
        "berat": ""
    }

    if id_akun_aktif is None or not file_profil.exists():
        return profil_kosong.copy()

    try:
        with open(file_profil, "r", newline="", encoding="utf-8-sig") as file:
            pembaca = csv.DictReader(file)

            for data in pembaca:
                if data.get("id_akun") == str(id_akun_aktif):
                    return {
                        "nama": data.get("Nama Lengkap", ""),
                        "umur": data.get("Umur", ""),
                        "tinggi": data.get("Tinggi Badan", ""),
                        "berat": data.get("Berat Badan", "")
                    }

    except (OSError, csv.Error, UnicodeDecodeError):
        pass

    return profil_kosong.copy()


# Menyimpan profil tanpa menghapus profil akun lain
def simpan_profil():
    if id_akun_aktif is None:
        return

    semua_data = []

    if file_profil.exists():
        with open(file_profil, "r", newline="", encoding="utf-8-sig") as file:
            semua_data = list(csv.DictReader(file))

    data_baru = {
        "id_akun": str(id_akun_aktif),
        "Nama Lengkap": profil_pengguna["nama"],
        "Umur": profil_pengguna["umur"],
        "Tinggi Badan": profil_pengguna["tinggi"],
        "Berat Badan": profil_pengguna["berat"]
    }

    diperbarui = False

    for i, data in enumerate(semua_data):
        if data.get("id_akun") == str(id_akun_aktif):
            semua_data[i] = data_baru
            diperbarui = True
            break

    if not diperbarui:
        semua_data.append(data_baru)

    with open(file_profil, "w", newline="", encoding="utf-8") as file:
        kolom = [
            "id_akun",
            "Nama Lengkap",
            "Umur",
            "Tinggi Badan",
            "Berat Badan"
        ]

        penulis = csv.DictWriter(file, fieldnames=kolom)
        penulis.writeheader()
        penulis.writerows(semua_data)



# Membaca profil saat aplikasi pertama kali dijalankan
profil_pengguna = baca_profil()
#=================DATABASE AKUN==================#

# Membuat hash kata sandi
def hash_password(password):
    salt = secrets.token_hex(16)

    hasil = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        600000
    ).hex()

    return salt + "$" + hasil


# Memeriksa kecocokan kata sandi
def cek_password(password, password_hash):
    try:
        salt, hash_lama = password_hash.split("$")

        hasil = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            bytes.fromhex(salt),
            600000
        ).hex()

        return hmac.compare_digest(hasil, hash_lama)

    except ValueError:
        return False


# Membaca data akun dari CSV
def baca_akun():
    if not file_akun.exists():
        return []

    with open(file_akun, "r", newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


# Menyimpan akun baru ke CSV
def simpan_akun(username, password):
    data = baca_akun()

    # Memeriksa username yang sudah terdaftar
    for akun in data:
        if akun["username"].lower() == username.lower():
            return None

    # Membuat ID akun secara otomatis
    id_baru = max(
        (int(akun["id_akun"]) for akun in data),
        default=0
    ) + 1

    # Membuat folder data jika belum tersedia
    file_akun.parent.mkdir(parents=True, exist_ok=True)

    file_baru = not file_akun.exists() or file_akun.stat().st_size == 0

    # Menyimpan data akun
    with open(file_akun, "a", newline="", encoding="utf-8") as file:
        penulis = csv.writer(file)

        if file_baru:
            penulis.writerow([
                "id_akun",
                "username",
                "password_hash"
            ])

        penulis.writerow([
            id_baru,
            username,
            hash_password(password)
        ])

    return str(id_baru)


# Memeriksa akun saat login
def cek_login(username, password):
    for akun in baca_akun():
        if akun["username"].lower() == username.lower():
            if cek_password(password, akun["password_hash"]):
                return akun["id_akun"]

    return None

#=================DATABASE AKUN==================#

# Membuat hash kata sandi agar lebih aman
def hash_password(password):
    salt = secrets.token_hex(16)

    hasil = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        bytes.fromhex(salt),
        600000
    ).hex()

    return salt + "$" + hasil


#=================LOGIN==================#

# Menampilkan halaman login
def halaman_login(event=None):
    bersihkan()

    # Judul aplikasi
    Label(window, text="Mood Calories", font=("Arial", 28, "bold"), fg="#244E3B", bg="#FFFFFF").pack(pady=(50, 10))

    # Foto logo
    logo = PhotoImage(file=str(folder_foto / "logo.gif.png")).subsample(8, 8)
    foto = Label(window, image=logo, bg="#FFFFFF")

    # Menyimpan referensi gambar agar tidak hilang
    foto.image = logo
    foto.pack(pady=10)

    # Tagline aplikasi
    Label(window, text="Awali hidup sehat dari piringmu.", font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(pady=10)

    # Frame formulir
    form = Frame(window, bg="#FFFFFF")
    form.pack(fill="x", padx=50, pady=20)

    # Nama Pengguna
    Label(form, text="Nama Pengguna", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    username = Entry(form, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B")
    username.pack(fill="x", ipady=8, pady=(5, 15))

    # Kata Sandi
    Label(form, text="Kata Sandi", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    password = Entry(form, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B", show="*")
    password.pack(fill="x", ipady=8, pady=(5, 15))

    # Tombol Masuk
    masuk = Label(form, text="Masuk", font=("Arial", 16, "bold"), bg="#386B49", fg="#FFFFFF", cursor="hand2")
    masuk.pack(fill="x", ipady=10)

    # Berpindah ke halaman beranda ketika Masuk diklik
        # Memproses login pengguna
    def proses_login(event=None):
        global id_akun_aktif, profil_pengguna

        # Mengambil data dari formulir login
        nama_user = username.get().strip()
        kata_sandi = password.get()

        # Memeriksa apakah kolom masih kosong
        if not nama_user or not kata_sandi:
            messagebox.showwarning("Peringatan", "Nama pengguna dan kata sandi wajib diisi!")
            return

        # Memeriksa akun yang tersimpan dalam CSV
        try:
            id_user = cek_login(nama_user, kata_sandi)

        except (OSError, ValueError, KeyError, csv.Error):
            messagebox.showerror("Error", "Data akun gagal dibaca!")
            return

        # Menolak login jika akun tidak ditemukan
        if id_user is None:
            messagebox.showerror("Login Gagal", "Nama pengguna atau kata sandi salah!")
            return

        # Menyimpan ID akun yang sedang login
        id_akun_aktif = id_user

        # Membaca profil sesuai akun yang berhasil login
        profil_pengguna = baca_profil()

        # Membuka halaman beranda setelah login berhasil
        halaman_beranda()

    # Menghubungkan tombol Masuk dengan proses login
    masuk.bind("<Button-1>", proses_login)

    # Pendaftaran akun
    daftar = Frame(window, bg="#FFFFFF")
    daftar.pack()

    Label(daftar, text="Belum memiliki akun?", font=("Arial", 12), fg="#000000", bg="#FFFFFF").pack(side=LEFT)

    link_daftar = Label(daftar, text="Daftar", font=("Arial", 12, "bold"), fg="#336B2E", bg="#FFFFFF", cursor="hand2")
    link_daftar.pack(side=LEFT)

    # Berpindah ke halaman register ketika Daftar diklik
    link_daftar.bind("<Button-1>", halaman_register)


#=================REGISTER==================#

# Untuk menampilkan halaman pendaftaran
def halaman_register(event=None):
    bersihkan()

    # Tombol kembali
    kembali = Label(window, text="←", font=("Arial", 24), fg="#244E3B", bg="#FFFFFF", cursor="hand2")
    kembali.pack(anchor="w", padx=30, pady=(10, 0))

    # Kembali ke halaman login
    kembali.bind("<Button-1>", halaman_login)

    # Foto logo
    logo = PhotoImage(file=str(folder_foto / "logo.gif.png")).subsample(8, 8)
    foto = Label(window, image=logo, bg="#FFFFFF")
    foto.image = logo
    foto.pack(pady=5)

    # Judul halaman pendaftaran
    Label(window, text="Buat Akun Baru", font=("Arial", 28, "bold"), fg="#244E3B", bg="#FFFFFF").pack(pady=5)

    # Tagline aplikasi
    Label(window, text="Awali hidup sehat dari piringmu.", font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(pady=5)

    # Frame formulir
    form = Frame(window, bg="#FFFFFF")
    form.pack(fill="x", padx=50, pady=15)

    # Nama Pengguna
    Label(form, text="Nama Pengguna", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    username = Entry(form, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B")
    username.pack(fill="x", ipady=8, pady=(5, 15))

    # Kata Sandi
    Label(form, text="Kata Sandi", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    password = Entry(form, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B", show="*")
    password.pack(fill="x", ipady=8, pady=(5, 15))

    # Konfirmasi Kata Sandi
    Label(form, text="Konfirmasi Kata Sandi", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    konfirmasi = Entry(form, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B", show="*")
    konfirmasi.pack(fill="x", ipady=8, pady=(5, 15))

    # Tombol Daftar Akun
    daftar_akun = Label(form, text="Daftar Akun", font=("Arial", 16, "bold"), bg="#386B49", fg="#FFFFFF", cursor="hand2")
    daftar_akun.pack(fill="x", ipady=10)

    
       # Memproses pendaftaran akun baru
    def proses_daftar(event=None):
        global id_akun_aktif, profil_pengguna

        # Mengambil data dari formulir
        nama_user = username.get().strip()
        kata_sandi = password.get()
        ulang_sandi = konfirmasi.get()

        # Memeriksa kelengkapan data
        if not nama_user or not kata_sandi or not ulang_sandi:
            messagebox.showwarning("Peringatan", "Semua kolom wajib diisi!")
            return

        # Memeriksa panjang kata sandi
        if len(kata_sandi) < 8:
            messagebox.showwarning("Peringatan", "Kata sandi minimal 8 karakter!")
            return

        # Memeriksa kesamaan kata sandi
        if kata_sandi != ulang_sandi:
            messagebox.showwarning("Peringatan", "Konfirmasi kata sandi tidak sesuai!")
            return

        # Menyimpan akun ke CSV
        try:
            id_baru = simpan_akun(nama_user, kata_sandi)

        except (OSError, ValueError, KeyError, csv.Error):
            messagebox.showerror("Error", "Data akun gagal disimpan!")
            return

        # Memeriksa apakah username sudah digunakan
        if id_baru is None:
            messagebox.showwarning("Peringatan", "Nama pengguna sudah digunakan!")
            return

        # Menyimpan ID akun yang sedang aktif
        id_akun_aktif = id_baru

        # Membaca profil untuk akun yang baru dibuat
        profil_pengguna = baca_profil()

        # Menampilkan pesan berhasil
        messagebox.showinfo("Berhasil", "Akun berhasil dibuat!")

        # Berpindah ke halaman data diri
        halaman_data_diri()

    # Menghubungkan tombol dengan proses pendaftaran
    daftar_akun.bind("<Button-1>", proses_daftar)

    # Frame untuk kembali ke halaman login
    login = Frame(window, bg="#FFFFFF")
    login.pack()

    Label(login, text="Sudah memiliki akun?", font=("Arial", 12), fg="#000000", bg="#FFFFFF").pack(side=LEFT)

    link_masuk = Label(login, text="Masuk", font=("Arial", 12, "bold"), fg="#336B2E", bg="#FFFFFF", cursor="hand2")
    link_masuk.pack(side=LEFT)

    # Kembali ke halaman login ketika Masuk diklik
    link_masuk.bind("<Button-1>", halaman_login)


#=================DATA DIRI DAN EDIT PROFIL==================#

# Menampilkan halaman pengisian data diri atau edit profil
# edit=False berarti pengguna baru mengisi data diri
# edit=True berarti pengguna sedang mengubah profil yang sudah ada
def halaman_data_diri(event=None, edit=False):
    bersihkan()

    # Tombol kembali
    kembali = Label(window, text="←", font=("Arial", 24), fg="#244E3B", bg="#FFFFFF", cursor="hand2")
    kembali.pack(anchor="w", padx=30, pady=(10, 0))

    # Arah tombol kembali menyesuaikan halaman yang dibuka
    if edit:
        kembali.bind("<Button-1>", halaman_profil)
    else:
        kembali.bind("<Button-1>", halaman_register)

    # Foto ikon pengguna
    icon = PhotoImage(file=str(folder_foto / "Icon penguna.png")).subsample(8, 8)
    foto = Label(window, image=icon, bg="#FFFFFF")
    foto.image = icon
    foto.pack(pady=5)

    # Judul halaman menyesuaikan mode
    if edit:
        judul = "Edit Profil"
        keterangan = "Perbarui informasi data dirimu."
        teks_tombol = "Simpan Perubahan"
    else:
        judul = "Lengkapi Data Diri"
        keterangan = "Kenali tubuhmu untuk memulai hidup sehat."
        teks_tombol = "Lanjutkan"

    Label(window, text=judul, font=("Arial", 28, "bold"), fg="#244E3B", bg="#FFFFFF").pack(pady=5)
    Label(window, text=keterangan, font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(pady=5)

    # Frame formulir
    form = Frame(window, bg="#FFFFFF")
    form.pack(fill="x", padx=50, pady=15)

    # Nama Lengkap
    Label(form, text="Nama Lengkap", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    nama = Entry(form, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B")
    nama.pack(fill="x", ipady=8, pady=(5, 15))

    # Umur
    Label(form, text="Umur (tahun)", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    umur = Entry(form, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B")
    umur.pack(fill="x", ipady=8, pady=(5, 15))

    # Frame untuk menempatkan tinggi dan berat badan berdampingan
    ukuran = Frame(form, bg="#FFFFFF")
    ukuran.pack(fill="x")

    # Frame kiri untuk tinggi badan
    kiri = Frame(ukuran, bg="#FFFFFF")
    kiri.pack(side=LEFT, fill="x", expand=True, padx=(0, 5))

    # Frame kanan untuk berat badan
    kanan = Frame(ukuran, bg="#FFFFFF")
    kanan.pack(side=RIGHT, fill="x", expand=True, padx=(5, 0))

    # Tinggi Badan
    Label(kiri, text="Tinggi Badan (cm)", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    tinggi = Entry(kiri, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B", width=1)
    tinggi.pack(fill="x", ipady=8, pady=(5, 15))

    # Berat Badan
    Label(kanan, text="Berat Badan (kg)", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5", anchor="w").pack(fill="x")
    berat = Entry(kanan, font=("Arial", 14), bg="#FFFFFF", fg="#244E3B", width=1)
    berat.pack(fill="x", ipady=8, pady=(5, 15))

    # Jika pengguna sedang mengedit profil, tampilkan data sebelumnya
    if edit:
        nama.insert(0, profil_pengguna.get("nama", ""))
        umur.insert(0, profil_pengguna.get("umur", ""))
        tinggi.insert(0, profil_pengguna.get("tinggi", ""))
        berat.insert(0, profil_pengguna.get("berat", ""))

    # Menyimpan data yang diisi pengguna
    def simpan_data(event=None):
        nama_baru = nama.get().strip()
        umur_baru = umur.get().strip()
        tinggi_baru = tinggi.get().strip().replace(",", ".")
        berat_baru = berat.get().strip().replace(",", ".")

        # Memastikan seluruh kolom sudah diisi
        if nama_baru == "" or umur_baru == "" or tinggi_baru == "" or berat_baru == "":
            messagebox.showwarning("Data Belum Lengkap", "Silakan lengkapi semua data diri terlebih dahulu.")
            return

        # Memeriksa agar umur, tinggi, dan berat berupa angka
        try:
            nilai_umur = int(umur_baru)
            nilai_tinggi = float(tinggi_baru)
            nilai_berat = float(berat_baru)

            if nilai_umur <= 0 or nilai_tinggi <= 0 or nilai_berat <= 0:
                messagebox.showwarning("Data Tidak Valid", "Umur, tinggi, dan berat badan harus lebih dari 0.")
                return

        except ValueError:
            messagebox.showwarning("Data Tidak Valid", "Umur harus berupa bilangan bulat, sedangkan tinggi dan berat harus berupa angka.")
            return

        # Memperbarui data profil pengguna
        profil_pengguna["nama"] = nama_baru
        profil_pengguna["umur"] = str(nilai_umur)
        profil_pengguna["tinggi"] = tinggi_baru
        profil_pengguna["berat"] = berat_baru

        # Menyimpan profil agar tidak hilang saat aplikasi ditutup
        try:
            simpan_profil()
        except OSError:
            messagebox.showerror("Gagal", "Data profil tidak dapat disimpan.")
            return

        messagebox.showinfo("Berhasil", "Data profil berhasil disimpan.")

        # Setelah menyimpan, tampilkan halaman yang sesuai
        if edit:
            halaman_profil()
        else:
            halaman_beranda()

    # Tombol simpan atau lanjutkan
    lanjut = Label(form, text=teks_tombol, font=("Arial", 16, "bold"), bg="#386B49", fg="#FFFFFF", cursor="hand2")
    lanjut.pack(fill="x", ipady=10)
    lanjut.bind("<Button-1>", simpan_data)


#=================HALAMAN PROFIL==================#

# Menampilkan informasi profil pengguna
def halaman_profil(event=None):
    bersihkan()
    # Memproses pengguna keluar dari akun
    def proses_logout(event=None):
        global id_akun_aktif

        # Menampilkan konfirmasi keluar akun
        konfirmasi_keluar = messagebox.askyesno(
            "Keluar Akun",
            "Apakah kamu yakin ingin keluar dari akun?"
        )

        # Mengakhiri sesi akun pengguna
        if konfirmasi_keluar:
            id_akun_aktif = None

            # Kembali ke halaman login
            halaman_login()

    # Membuat tombol keluar akun
    logout = Label(
        window,
        text="Keluar",
        font=("Arial", 12, "bold"),
        fg="#B84242",
        bg="#FBEAEA",
        cursor="hand2",
        padx=10,
        pady=5
    )

    # Menempatkan tombol di pojok kanan atas
    logout.place(relx=1.0, x=-20, y=25, anchor="ne")

    # Menghubungkan tombol dengan fungsi logout
    logout.bind("<Button-1>", proses_logout)
    # Navigasi bawah
    navigasi = Frame(window, bg="#F1F5EB")
    navigasi.pack(side=BOTTOM, fill="x")

    menu_beranda = Label(navigasi, text="⌂\nBeranda", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_beranda.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_beranda.bind("<Button-1>", halaman_beranda)

    menu_makanan = Label(navigasi, text="🍴\nMakanan", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_makanan.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_makanan.bind("<Button-1>", halaman_makanan)

    menu_riwayat = Label(navigasi, text="◷\nRiwayat", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_riwayat.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_riwayat.bind("<Button-1>", halaman_riwayat)

    Label(navigasi, text="👤\nProfil", font=("Arial", 12, "bold"), fg="#244E3B", bg="#C9D8A5").pack(side=LEFT, fill="both", expand=True, ipady=10)

    # Judul halaman profil
    Label(window, text="Mood Calories", font=("Arial", 22, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25, pady=(20, 5))
    Label(window, text="Profil Saya", font=("Arial", 26, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25)
    Label(window, text="Informasi data diri pengguna.", font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(anchor="w", padx=25, pady=5)

    # Foto profil pengguna
    foto_area = Frame(window, bg="#FFFFFF")
    foto_area.pack(pady=15)

    try:
        icon = PhotoImage(file=str(folder_foto / "Icon penguna.png")).subsample(8, 8)
        foto = Label(foto_area, image=icon, bg="#FFFFFF")
        foto.image = icon
        foto.pack()
    except TclError:
        Label(foto_area, text="👤", font=("Arial", 55), bg="#FFFFFF", fg="#386B49").pack()

    # Nama pengguna
    nama_tampil = profil_pengguna.get("nama") or "Nama belum diisi"
    Label(window, text=nama_tampil, font=("Arial", 20, "bold"), fg="#244E3B", bg="#FFFFFF").pack(pady=(0, 15))

    # Kartu yang menampilkan data diri
    kartu = Frame(window, bg="#F0F5E9", highlightbackground="#C9D8A5", highlightthickness=1)
    kartu.pack(fill="x", padx=25, pady=5)

    # Menampilkan satu baris informasi profil
    def baris_profil(label, nilai, satuan):
        baris = Frame(kartu, bg="#F0F5E9")
        baris.pack(fill="x", padx=15, pady=12)
        Label(baris, text=label, font=("Arial", 12), fg="#758676", bg="#F0F5E9").pack(side=LEFT)

        if nilai == "":
            teks_nilai = "Belum diisi"
        else:
            teks_nilai = str(nilai) + satuan

        Label(baris, text=teks_nilai, font=("Arial", 12, "bold"), fg="#244E3B", bg="#F0F5E9").pack(side=RIGHT)

    baris_profil("Nama Lengkap", profil_pengguna.get("nama", ""), "")
    baris_profil("Umur", profil_pengguna.get("umur", ""), " tahun")
    baris_profil("Tinggi Badan", profil_pengguna.get("tinggi", ""), " cm")
    baris_profil("Berat Badan", profil_pengguna.get("berat", ""), " kg")

    # Tombol untuk mengubah informasi profil
    edit = Label(window, text="Edit Profil", font=("Arial", 15, "bold"), fg="#FFFFFF", bg="#386B49", cursor="hand2")
    edit.pack(fill="x", padx=25, pady=15, ipady=10)

    def buka_edit_profil(event=None):
        halaman_data_diri(edit=True)

    edit.bind("<Button-1>", buka_edit_profil)


#=================RIWAYAT==================#

# Menampilkan halaman riwayat konsumsi makanan
def halaman_riwayat(event=None):
    bersihkan()

    #=================NAVIGASI BAWAH==================#

    navigasi = Frame(window, bg="#F1F5EB")
    navigasi.pack(side=BOTTOM, fill="x")

    # Menu Beranda
    menu_beranda = Label(navigasi, text="⌂\nBeranda", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_beranda.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_beranda.bind("<Button-1>", halaman_beranda)

    # Menu Makanan
    menu_makanan = Label(navigasi, text="🍴\nMakanan", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_makanan.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_makanan.bind("<Button-1>", halaman_makanan)

    # Menu Riwayat yang sedang dibuka
    Label(navigasi, text="◷\nRiwayat", font=("Arial", 12, "bold"), fg="#244E3B", bg="#C9D8A5").pack(side=LEFT, fill="both", expand=True, ipady=10)

    # Menu Profil
    menu_profil = Label(navigasi, text="👤\nProfil", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_profil.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_profil.bind("<Button-1>", halaman_profil)

    #=================JUDUL HALAMAN==================#

    Label(window, text="Mood Calories", font=("Arial", 22, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25, pady=(20, 5))
    Label(window, text="Riwayat Konsumsi", font=("Arial", 26, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25)
    Label(window, text="Daftar makanan yang pernah kamu catat.", font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(anchor="w", padx=25, pady=5)

    #=================DAFTAR RIWAYAT==================#

    # Frame utama untuk menampung daftar riwayat
    area = Frame(window, bg="#FFFFFF")
    area.pack(fill="both", expand=True, padx=25, pady=10)

    # Canvas dan Scrollbar agar riwayat dapat digulir
    canvas = Canvas(area, bg="#FFFFFF", highlightthickness=0)
    canvas.pack(side=LEFT, fill="both", expand=True)

    scrollbar = Scrollbar(area, orient=VERTICAL, command=canvas.yview)
    scrollbar.pack(side=RIGHT, fill="y")
    canvas.configure(yscrollcommand=scrollbar.set)

    isi = Frame(canvas, bg="#FFFFFF")
    tempat = canvas.create_window((0, 0), window=isi, anchor="nw")

    # Mengatur area gulir sesuai isi riwayat
    def atur_scroll(event=None):
        canvas.configure(scrollregion=canvas.bbox("all"))

    # Menyesuaikan lebar isi dengan lebar Canvas
    def atur_lebar(event):
        canvas.itemconfigure(tempat, width=event.width)

    isi.bind("<Configure>", atur_scroll)
    canvas.bind("<Configure>", atur_lebar)

    # Membaca seluruh riwayat dari CSV
    data_riwayat = baca_riwayat()

    if len(data_riwayat) == 0:
        # Tampilan jika belum ada makanan yang disimpan
        Label(isi, text="Belum ada riwayat konsumsi.", font=("Arial", 14, "bold"), fg="#244E3B", bg="#FFFFFF").pack(pady=(45, 5))
        Label(isi, text="Makanan yang kamu simpan akan muncul di sini.", font=("Arial", 11), fg="#758676", bg="#FFFFFF").pack()

    else:
        # Mengelompokkan makanan berdasarkan tanggal, jam, dan waktu makan
        kelompok = {}

        for data in data_riwayat:
            kunci = (data.get("Tanggal", ""), data.get("Jam", ""), data.get("Waktu Makan", ""))

            if kunci not in kelompok:
                kelompok[kunci] = []

            kelompok[kunci].append(data)

        # Menampilkan kelompok terbaru terlebih dahulu
        for kunci in reversed(list(kelompok.keys())):
            tanggal, jam, waktu = kunci
            daftar = kelompok[kunci]

            # Kartu untuk satu sesi makan
            kartu = Frame(isi, bg="#F0F5E9", highlightbackground="#C9D8A5", highlightthickness=1)
            kartu.pack(fill="x", pady=6)

            # Bagian tanggal dan jam
            Label(kartu, text=tanggal + "  •  " + jam, font=("Arial", 10), fg="#758676", bg="#F0F5E9").pack(anchor="w", padx=12, pady=(10, 3))

            # Jenis waktu makan
            Label(kartu, text=waktu, font=("Arial", 15, "bold"), fg="#244E3B", bg="#F0F5E9").pack(anchor="w", padx=12, pady=(0, 5))

            # Menampilkan setiap makanan, porsi, dan jumlah kalorinya
            total_kalori_sesi = 0
            makanan_tanpa_kalori = []

            for data in daftar:
                baris = Frame(kartu, bg="#F0F5E9")
                baris.pack(fill="x", padx=12, pady=3)

                nama_makanan = data.get("Nama Makanan", "-")
                porsi = konversi_porsi(data.get("Porsi", "0"))
                kalori = ambil_kalori(nama_makanan)

                Label(baris, text=nama_makanan, font=("Arial", 12), fg="#244E3B", bg="#F0F5E9").pack(side=LEFT)

                if kalori is None:
                    teks_kalori = format_angka(porsi) + " porsi • kalori belum tersedia"
                    makanan_tanpa_kalori.append(nama_makanan)
                else:
                    subtotal = kalori * porsi
                    total_kalori_sesi += subtotal
                    teks_kalori = format_angka(porsi) + " porsi • " + format_angka(subtotal) + " kkal"

                Label(baris, text=teks_kalori, font=("Arial", 10, "bold"), fg="#386B49", bg="#F0F5E9").pack(side=RIGHT)

            Label(kartu, text="Total kalori sesi: " + format_angka(total_kalori_sesi) + " kkal", font=("Arial", 12, "bold"), fg="#244E3B", bg="#F0F5E9").pack(anchor="e", padx=12, pady=(6, 2))

            if makanan_tanpa_kalori:
                Label(kartu, text="Belum termasuk: " + ", ".join(makanan_tanpa_kalori), font=("Arial", 9), fg="#758676", bg="#F0F5E9", wraplength=390, justify=LEFT).pack(anchor="w", padx=12, pady=(0, 5))

            # Memberi jarak di bagian bawah kartu
            Label(kartu, text="", bg="#F0F5E9").pack(pady=2)

        # Memperbarui ukuran area gulir
        isi.update_idletasks()
        atur_scroll()

    # Keterangan sumber perhitungan kalori
    Label(window, text="Kalori dihitung berdasarkan data_makanan.csv. Makanan yang belum ada di CSV akan ditandai.", font=("Arial", 9), fg="#758676", bg="#FFFFFF", wraplength=440).pack(padx=20, pady=(0, 5))

    #=================HAPUS RIWAYAT==================#

    # Fungsi untuk menghapus seluruh riwayat
    def hapus_riwayat(event=None):
        if messagebox.askyesno("Hapus Riwayat", "Apakah kamu yakin ingin menghapus semua riwayat makanan?"):
            try:
                with open(file_riwayat, "w", newline="", encoding="utf-8") as file:
                    penulis = csv.writer(file)
                    penulis.writerow(["Tanggal", "Jam", "Waktu Makan", "Nama Makanan", "Porsi"])

                messagebox.showinfo("Berhasil", "Semua riwayat berhasil dihapus.")
                halaman_riwayat()

            except OSError:
                messagebox.showerror("Gagal", "Riwayat tidak dapat dihapus.")

    # Tombol hapus riwayat
    hapus = Label(window, text="Hapus Riwayat", font=("Arial", 11, "bold"), fg="#B33A3A", bg="#FFFFFF", cursor="hand2")
    hapus.pack(pady=(0, 8))
    hapus.bind("<Button-1>", hapus_riwayat)


#=================BERANDA==================#

# Fungsi untuk menampilkan halaman beranda
def halaman_beranda(event=None):
    bersihkan()

    # Menghitung kalori dari riwayat yang tersimpan pada hari ini
    tanggal_hari_ini = datetime.now().strftime("%d-%m-%Y")
    data_riwayat_hari_ini = baca_riwayat()
    total_kalori_hari_ini = hitung_total_kalori_riwayat(
        data_riwayat_hari_ini, tanggal=tanggal_hari_ini
    )

    #=================NAVIGASI BAWAH==================#

    # Frame untuk mengelompokkan menu navigasi
    navigasi = Frame(window, bg="#F1F5EB")

    # side=BOTTOM untuk menempatkan navigasi di bawah window
    navigasi.pack(side=BOTTOM, fill="x")

    # Menu Beranda
    Label(navigasi, text="⌂\nBeranda", font=("Arial", 12, "bold"), fg="#244E3B", bg="#C9D8A5", cursor="hand2").pack(side=LEFT, fill="both", expand=True, ipady=10)

    # Menu Makanan
    menu_makanan = Label(navigasi, text="🍴\nMakanan", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_makanan.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_makanan.bind("<Button-1>", halaman_makanan)

    # Menu Riwayat
    menu_riwayat = Label(navigasi, text="◷\nRiwayat", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_riwayat.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_riwayat.bind("<Button-1>", halaman_riwayat)

    # Menu Profil
    menu_profil = Label(navigasi, text="👤\nProfil", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_profil.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_profil.bind("<Button-1>", halaman_profil)

    #=================HEADER==================#

    # Frame bagian atas
    header = Frame(window, bg="#FFFFFF")
    header.pack(fill="x", padx=25, pady=20)

    # Judul aplikasi
    Label(header, text="Mood Calories", font=("Arial", 22, "bold"), fg="#244E3B", bg="#FFFFFF").pack(side=LEFT)

    # Foto ikon pengguna
    icon = PhotoImage(file=str(folder_foto / "Icon penguna.png")).subsample(25, 25)
    foto = Label(header, image=icon, bg="#FFFFFF", cursor="hand2")
    foto.image = icon
    foto.pack(side=RIGHT)
    foto.bind("<Button-1>", halaman_profil)

    # Sapaan pengguna menggunakan nama yang tersimpan di profil
    nama_sapaan = profil_pengguna.get("nama") or "Pengguna"
    Label(window, text="Halo, " + nama_sapaan + "!", font=("Arial", 24, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25)

    # Tagline beranda
    Label(window, text="Yuk, ketahui kalori makananmu hari ini.", font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(anchor="w", padx=25, pady=5)

    #=================TOTAL KALORI==================#

    # Frame untuk menampilkan total kalori
    kalori = Frame(window, bg="#386B49")
    kalori.pack(fill="x", padx=25, pady=15)

    # Ikon kalori
    Label(kalori, text="🔥", font=("Arial", 30), bg="#386B49").pack(pady=(15, 5))

    # Judul total kalori
    Label(kalori, text="Total Kalori Hari Ini", font=("Arial", 14), fg="#FFFFFF", bg="#386B49").pack()

    # Total kalori berdasarkan makanan yang sudah disimpan hari ini
    Label(kalori, text=format_angka(total_kalori_hari_ini) + " kkal", font=("Arial", 36, "bold"), fg="#FFFFFF", bg="#386B49").pack(pady=5)

    Label(kalori, text="Total kalori makanan yang dikonsumsi", font=("Arial", 12), fg="#FFFFFF", bg="#386B49").pack(pady=(5, 15))

    #=================CATAT MAKANAN==================#

    # Judul catat makanan
    Label(window, text="Catat Makanan", font=("Arial", 18, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25)

    # Frame untuk mengelompokkan waktu makan
    makanan = Frame(window, bg="#FFFFFF")
    makanan.pack(fill="x", padx=25, pady=10)

    # columnconfigure digunakan untuk mengatur ukuran kolom
    # weight=1 memberikan ruang tambahan pada kolom
    # uniform digunakan agar kedua kolom memiliki ukuran yang sama
    makanan.columnconfigure(0, weight=1, uniform="makanan")
    makanan.columnconfigure(1, weight=1, uniform="makanan")

    #=================SARAPAN==================#

    sarapan = Frame(makanan, bg="#C9D8A5", cursor="hand2")

    # grid digunakan untuk menempatkan komponen berdasarkan baris dan kolom
    # sticky="nsew" agar frame memenuhi ruang yang tersedia
    sarapan.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=5)

    Label(sarapan, text="🍚", font=("Arial", 25), bg="#C9D8A5").pack(anchor="w", padx=15, pady=(10, 0))
    Label(sarapan, text="Sarapan", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5").pack(anchor="w", padx=15)
    Label(sarapan, text=format_angka(hitung_total_kalori_riwayat(data_riwayat_hari_ini, tanggal=tanggal_hari_ini, waktu_makan="Sarapan")) + " kkal", font=("Arial", 12), fg="#386B49", bg="#C9D8A5").pack(anchor="w", padx=15, pady=(0, 10))

    # Membuka pilihan makanan sesuai waktu makan
    def buka_sarapan(event=None):
        halaman_makanan(waktu="Sarapan")

    sarapan.bind("<Button-1>", buka_sarapan)
    for widget in sarapan.winfo_children():
        widget.bind("<Button-1>", buka_sarapan)

    #=================MAKAN SIANG==================#

    siang = Frame(makanan, bg="#C9D8A5", cursor="hand2")
    siang.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=5)

    Label(siang, text="🥘", font=("Arial", 25), bg="#C9D8A5").pack(anchor="w", padx=15, pady=(10, 0))
    Label(siang, text="Makan Siang", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5").pack(anchor="w", padx=15)
    Label(siang, text=format_angka(hitung_total_kalori_riwayat(data_riwayat_hari_ini, tanggal=tanggal_hari_ini, waktu_makan="Makan Siang")) + " kkal", font=("Arial", 12), fg="#386B49", bg="#C9D8A5").pack(anchor="w", padx=15, pady=(0, 10))

    # Membuka pilihan makanan sesuai waktu makan
    def buka_siang(event=None):
        halaman_makanan(waktu="Makan Siang")

    siang.bind("<Button-1>", buka_siang)
    for widget in siang.winfo_children():
        widget.bind("<Button-1>", buka_siang)

    #=================MAKAN MALAM==================#

    malam = Frame(makanan, bg="#C9D8A5", cursor="hand2")
    malam.grid(row=1, column=0, sticky="nsew", padx=(0, 5), pady=5)

    Label(malam, text="🍲", font=("Arial", 25), bg="#C9D8A5").pack(anchor="w", padx=15, pady=(10, 0))
    Label(malam, text="Makan Malam", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5").pack(anchor="w", padx=15)
    Label(malam, text=format_angka(hitung_total_kalori_riwayat(data_riwayat_hari_ini, tanggal=tanggal_hari_ini, waktu_makan="Makan Malam")) + " kkal", font=("Arial", 12), fg="#386B49", bg="#C9D8A5").pack(anchor="w", padx=15, pady=(0, 10))

    # Membuka pilihan makanan sesuai waktu makan
    def buka_malam(event=None):
        halaman_makanan(waktu="Makan Malam")

    malam.bind("<Button-1>", buka_malam)
    for widget in malam.winfo_children():
        widget.bind("<Button-1>", buka_malam)

    #=================CAMILAN==================#

    camilan = Frame(makanan, bg="#C9D8A5", cursor="hand2")
    camilan.grid(row=1, column=1, sticky="nsew", padx=(5, 0), pady=5)

    Label(camilan, text="🍦", font=("Arial", 25), bg="#C9D8A5").pack(anchor="w", padx=15, pady=(10, 0))
    Label(camilan, text="Camilan", font=("Arial", 14, "bold"), fg="#244E3B", bg="#C9D8A5").pack(anchor="w", padx=15)
    Label(camilan, text=format_angka(hitung_total_kalori_riwayat(data_riwayat_hari_ini, tanggal=tanggal_hari_ini, waktu_makan="Camilan")) + " kkal", font=("Arial", 12), fg="#386B49", bg="#C9D8A5").pack(anchor="w", padx=15, pady=(0, 10))

    # Membuka pilihan makanan sesuai waktu makan
    def buka_camilan(event=None):
        halaman_makanan(waktu="Camilan")

    camilan.bind("<Button-1>", buka_camilan)
    for widget in camilan.winfo_children():
        widget.bind("<Button-1>", buka_camilan)

    # Tombol tambah makanan
    tambah = Label(window, text="+ Tambah Makanan", font=("Arial", 16, "bold"), fg="#FFFFFF", bg="#386B49", cursor="hand2")
    tambah.pack(fill="x", padx=25, ipady=10)
    tambah.bind("<Button-1>", halaman_makanan)

    #=================KONSUMSI TERAKHIR==================#

    terakhir = Frame(window, bg="#FFFFFF")
    terakhir.pack(fill="x", padx=25, pady=10)

    # Judul konsumsi terakhir
    Label(terakhir, text="Konsumsi Terakhir", font=("Arial", 16, "bold"), fg="#244E3B", bg="#FFFFFF").pack(side=LEFT)

    # Tulisan untuk membuka seluruh riwayat
    lihat_semua = Label(terakhir, text="Lihat semua", font=("Arial", 11), fg="#386B49", bg="#FFFFFF", cursor="hand2")
    lihat_semua.pack(side=RIGHT)
    lihat_semua.bind("<Button-1>", halaman_riwayat)

    # Menampilkan beberapa catatan makanan terbaru
    data_terakhir = baca_riwayat()

    if len(data_terakhir) == 0:
        Label(window, text="Belum ada makanan yang dicatat.", font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(pady=5)
    else:
        for data in reversed(data_terakhir[-3:]):
            teks = data.get("Nama Makanan", "-") + "  •  " + str(data.get("Porsi", "0")) + " porsi"
            Label(window, text=teks, font=("Arial", 11), fg="#386B49", bg="#FFFFFF").pack(anchor="w", padx=25, pady=2)


#=================PEMILIHAN MAKANAN==================#

# Menampilkan halaman makanan dengan pilihan waktu makan
def halaman_makanan(event=None, waktu="Sarapan"):
    bersihkan()

    # Daftar nama, kategori, dan nama file gambar
    daftar_makanan = [
        ["Nasi Putih", "Karbohidrat", "nasi.png"],
        ["Nasi Goreng", "Karbohidrat", "nasi goreng.png"],
        ["Mie Goreng", "Karbohidrat", "mie goreng.png"],
        ["Mie Kuah", "Karbohidrat", "mie kuah.png"],
        ["Bubur Ayam", "Karbohidrat", "bubur ayam.png"],
        ["Roti Tawar", "Karbohidrat", "roti tawar.png"],
        ["Ayam Goreng", "Protein", "ayam goreng.png"],
        ["Ayam Krispy", "Protein", "ayam krispy.png"],
        ["Ikan Goreng", "Protein", "ikan goreng.png"],
        ["Sate", "Protein", "sate.png"],
        ["Rendang", "Protein", "rendang.png"],
        ["Tahu Goreng", "Protein", "tahu goreng.png"],
        ["Tempe Goreng", "Protein", "tempe goreng.png"],
        ["Capcay", "Sayuran", "capjay.png"],
        ["Sayur Bayam", "Sayuran", "sayur asem.png"],
        ["Sayur Asem", "Sayuran", "sop.png"],
        ["Sayur Sop", "Sayuran", "sayur sop.png"],
        ["Sayur Kangkung", "Sayuran", "sayur kangkung.png"],
        ["Apel", "Buah", "apel.png"],
        ["Jeruk", "Buah", "jeruk.png"],
        ["Mangga", "Buah", "mangga.png"],
        ["Pepaya", "Buah", "pepaya.png"],
        ["Pisang", "Buah", "pisang.png"],
        ["Semangka", "Buah", "semangka.png"],
        ["Dadar Jagung", "Camilan", "dadar jagung.png"],
        ["Donat", "Camilan", "donat.png"],
        ["Martabak Manis", "Camilan", "martabak manis.png"],
        ["Pisang Goreng", "Camilan", "pisang goreng.png"],
        ["Risol", "Camilan", "risol.png"],
        ["Air Putih", "Minuman", "air putih(1).png"],
        ["Susu", "Minuman", "air susu.png"],
        ["Es Jeruk", "Minuman", "es jeruh.png"],
        ["Es Teh", "Minuman", "esteh.png"],
        ["Kopi", "Minuman", "kopi.png"],
    ]

    # Menyimpan porsi setiap makanan selama halaman terbuka
    pilihan = {}
    kategori = StringVar(value="Semua")
    waktu_makan = StringVar(value=waktu)

    #=================NAVIGASI BAWAH==================#
    navigasi = Frame(window, bg="#F1F5EB")
    navigasi.pack(side=BOTTOM, fill="x")

    menu_beranda = Label(navigasi, text="⌂\nBeranda", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_beranda.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_beranda.bind("<Button-1>", halaman_beranda)

    Label(navigasi, text="🍴\nMakanan", font=("Arial", 12, "bold"), fg="#244E3B", bg="#C9D8A5").pack(side=LEFT, fill="both", expand=True, ipady=10)

    menu_riwayat = Label(navigasi, text="◷\nRiwayat", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_riwayat.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_riwayat.bind("<Button-1>", halaman_riwayat)

    menu_profil = Label(navigasi, text="👤\nProfil", font=("Arial", 12), fg="#386B49", bg="#F1F5EB", cursor="hand2")
    menu_profil.pack(side=LEFT, fill="both", expand=True, ipady=10)
    menu_profil.bind("<Button-1>", halaman_profil)

    #=================RINGKASAN PILIHAN==================#
    # Dikemas lebih awal agar bagian bawah tidak terpotong
    ringkasan = Frame(window, bg="#244E3B")
    ringkasan.pack(side=BOTTOM, fill="x", padx=25, pady=10)

    informasi = Frame(ringkasan, bg="#244E3B")
    informasi.pack(side=LEFT, padx=12, pady=10)
    Label(informasi, text="Makanan Dipilih", font=("Arial", 12), fg="#C9D8A5", bg="#244E3B").pack(anchor="w")
    jumlah_pilihan = Label(informasi, text="0 porsi", font=("Arial", 24, "bold"), fg="#FFFFFF", bg="#244E3B")
    jumlah_pilihan.pack(anchor="w")
    total_kalori_pilihan = Label(informasi, text="Total: 0 kkal", font=("Arial", 11, "bold"), fg="#C9D8A5", bg="#244E3B")
    total_kalori_pilihan.pack(anchor="w")

    # Memperbarui jumlah porsi dan total kalori yang dipilih
    def update_pilihan():
        jumlah_pilihan.configure(text=str(sum(pilihan.values())) + " porsi")
        total, belum_ada_data = hitung_total_kalori_pilihan(pilihan)

        if belum_ada_data:
            teks_total = "Total terdata: " + format_angka(total) + " kkal*"
        else:
            teks_total = "Total: " + format_angka(total) + " kkal"

        total_kalori_pilihan.configure(text=teks_total)

    def lihat_pilihan(event=None):
        rincian = ""
        for nama in pilihan:
            if pilihan[nama] > 0:
                kalori = ambil_kalori(nama)
                porsi = pilihan[nama]

                if kalori is None:
                    rincian += nama + " : " + str(porsi) + " porsi (kalori belum tersedia)\n"
                else:
                    subtotal = kalori * porsi
                    rincian += nama + " : " + str(porsi) + " x " + format_angka(kalori) + " = " + format_angka(subtotal) + " kkal\n"

        if rincian == "":
            messagebox.showinfo("Makanan Pilihan", "Belum ada makanan yang dipilih.")
        else:
            total, belum_ada_data = hitung_total_kalori_pilihan(pilihan)
            rincian += "\nTotal kalori terdata: " + format_angka(total) + " kkal"
            if belum_ada_data:
                rincian += "\nBelum termasuk: " + ", ".join(belum_ada_data)
            messagebox.showinfo("Makanan Pilihan", waktu_makan.get() + "\n\n" + rincian)

    hasil = Label(ringkasan, text="Lihat Pilihan", font=("Arial", 11, "bold"), fg="#244E3B", bg="#C9D8A5", cursor="hand2")
    hasil.pack(side=RIGHT, padx=(4, 8), ipadx=7, ipady=10)
    hasil.bind("<Button-1>", lihat_pilihan)

    # Fungsi untuk menyimpan pilihan makanan ke riwayat
    def simpan_pilihan(event=None):
        try:
            berhasil = simpan_riwayat(pilihan, waktu_makan.get())

            if not berhasil:
                messagebox.showinfo("Makanan Pilihan", "Pilih makanan terlebih dahulu sebelum menyimpan.")
                return

            messagebox.showinfo("Berhasil", "Pilihan makanan berhasil disimpan ke riwayat.")
            halaman_riwayat()

        except OSError:
            messagebox.showerror("Gagal", "Pilihan makanan tidak dapat disimpan.")

    # Tombol untuk menyimpan makanan yang dipilih
    simpan = Label(ringkasan, text="Simpan", font=("Arial", 11, "bold"), fg="#FFFFFF", bg="#386B49", cursor="hand2")
    simpan.pack(side=RIGHT, padx=4, ipadx=8, ipady=10)
    simpan.bind("<Button-1>", simpan_pilihan)

    #=================HEADER==================#
    Label(window, text="Mood Calories", font=("Arial", 22, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25, pady=(15, 5))
    Label(window, text="Pilih Makanan", font=("Arial", 26, "bold"), fg="#244E3B", bg="#FFFFFF").pack(anchor="w", padx=25)
    Label(window, text="Apa yang kamu makan hari ini?", font=("Arial", 12), fg="#758676", bg="#FFFFFF").pack(anchor="w", padx=25, pady=5)

    # OptionMenu untuk memilih waktu makan
    frame_waktu = Frame(window, bg="#FFFFFF")
    frame_waktu.pack(fill="x", padx=25, pady=3)
    Label(frame_waktu, text="Waktu makan", font=("Arial", 12), fg="#244E3B", bg="#FFFFFF").pack(side=LEFT)
    OptionMenu(frame_waktu, waktu_makan, "Sarapan", "Makan Siang", "Makan Malam", "Camilan").pack(side=RIGHT, fill="x", expand=True, padx=(12, 0))

    #=================PENCARIAN==================#
    Label(window, text="Cari nama makanan", font=("Arial", 11), fg="#758676", bg="#FFFFFF").pack(anchor="w", padx=25)
    cari = Entry(window, font=("Arial", 14), fg="#244E3B", bg="#FFFFFF")
    cari.pack(fill="x", padx=25, pady=(2, 5), ipady=5)

    #=================KATEGORI==================#
    frame_kategori = Frame(window, bg="#FFFFFF")
    frame_kategori.pack(fill="x", padx=25, pady=5)
    daftar_kategori = ["Semua", "Karbohidrat", "Protein", "Sayuran", "Buah", "Camilan", "Minuman"]
    tombol_kategori = []

    # cget membaca tulisan tombol yang diklik
    def ganti_kategori(event):
        kategori.set(event.widget.cget("text"))

        for tombol in tombol_kategori:
            if tombol.cget("text") == kategori.get():
                tombol.configure(bg="#386B49", fg="#FFFFFF")
            else:
                tombol.configure(bg="#EAF0E3", fg="#386B49")

        tampilkan_makanan()

    for i in range(len(daftar_kategori)):
        tombol = Label(frame_kategori, text=daftar_kategori[i], font=("Arial", 11, "bold"), fg="#386B49", bg="#EAF0E3", cursor="hand2")
        tombol.grid(row=i // 4, column=i % 4, sticky="ew", padx=3, pady=3, ipady=5)
        tombol.bind("<Button-1>", ganti_kategori)
        tombol_kategori.append(tombol)

    for i in range(4):
        frame_kategori.columnconfigure(i, weight=1)

    tombol_kategori[0].configure(bg="#386B49", fg="#FFFFFF")

    #=================AREA SCROLL==================#
    area = Frame(window, bg="#FFFFFF")
    area.pack(fill="both", expand=True, padx=25, pady=5)

    # Canvas dan Scrollbar memungkinkan daftar makanan digulir
    canvas = Canvas(area, bg="#FFFFFF", highlightthickness=0)
    canvas.pack(side=LEFT, fill="both", expand=True)

    scrollbar = Scrollbar(area, orient=VERTICAL, command=canvas.yview)
    scrollbar.pack(side=RIGHT, fill="y")
    canvas.configure(yscrollcommand=scrollbar.set)

    isi = Frame(canvas, bg="#FFFFFF")
    tempat = canvas.create_window((0, 0), window=isi, anchor="nw")

    def atur_scroll(event=None):
        canvas.configure(scrollregion=canvas.bbox("all"))

    def atur_lebar(event):
        canvas.itemconfigure(tempat, width=event.width)

    isi.bind("<Configure>", atur_scroll)
    canvas.bind("<Configure>", atur_lebar)
    isi.columnconfigure(0, weight=1, uniform="kartu")
    isi.columnconfigure(1, weight=1, uniform="kartu")

    # Menyimpan foto agar pencarian tidak membaca ulang semua file
    foto_makanan = {}

    #=================KARTU MAKANAN==================#
    def buat_kartu(nama, gambar, baris, kolom):
        kartu = Frame(isi, bg="#F0F5E9", highlightbackground="#C9D8A5", highlightthickness=1)
        kartu.grid(row=baris, column=kolom, sticky="nsew", padx=5, pady=5)

        # Membuka foto PNG dan memperkecil sesuai ukuran kartu
        try:
            foto_tampil = foto_makanan.get(gambar)

            if foto_tampil is None:
                path_gambar = folder_foto / gambar
                photo = PhotoImage(file=str(path_gambar))

                ukuran = max(
                    1,
                    (max(photo.width(), photo.height()) + 119) // 120
                )

                foto_tampil = photo.subsample(ukuran, ukuran)
                foto_makanan[gambar] = foto_tampil

            foto = Label(kartu, image=foto_tampil, bg="#FFFFFF")
            foto.image = foto_tampil
            foto.pack(fill="x", padx=8, pady=8)

        except (TclError, KeyError, TypeError, OSError):
            Label(
                kartu,
                text="Foto belum tersedia",
                font=("Arial", 10),
                bg="#FFFFFF",
                height=6
            ).pack(fill="x", padx=8, pady=8)

        Label(kartu, text=nama, font=("Arial", 14, "bold"), fg="#244E3B", bg="#F0F5E9", wraplength=165, justify=LEFT).pack(anchor="w", padx=10)

        # Menampilkan kalori per porsi yang dibaca dari data_makanan.csv
        kalori_per_porsi = ambil_kalori(nama)
        if kalori_per_porsi is None:
            teks_kalori = "Kalori belum tersedia / porsi"
        else:
            teks_kalori = format_angka(kalori_per_porsi) + " kkal / porsi"

        Label(kartu, text=teks_kalori, font=("Arial", 12), fg="#386B49", bg="#F0F5E9").pack(anchor="w", padx=10, pady=3)

        kontrol = Frame(kartu, bg="#F0F5E9")
        kontrol.pack(fill="x", padx=10, pady=8)

        # Menambah atau mengurangi porsi makanan
        def tambah(event=None):
            pilihan[nama] = pilihan.get(nama, 0) + 1
            tampilkan_kontrol()
            update_pilihan()

        def kurang(event=None):
            pilihan[nama] = max(0, pilihan.get(nama, 0) - 1)
            tampilkan_kontrol()
            update_pilihan()

        # Jika belum dipilih, tampilkan + Tambah; jika sudah, tampilkan - angka +
        def tampilkan_kontrol():
            for widget in kontrol.winfo_children():
                widget.destroy()

            if pilihan.get(nama, 0) == 0:
                tombol = Label(kontrol, text="+ Tambah", font=("Arial", 12, "bold"), fg="#FFFFFF", bg="#386B49", cursor="hand2")
                tombol.pack(fill="x", ipady=3)
                tombol.bind("<Button-1>", tambah)

            else:
                minus = Label(kontrol, text="−", font=("Arial", 12, "bold"), fg="#244E3B", bg="#C9D8A5", cursor="hand2")
                minus.pack(side=LEFT, fill="both", expand=True, ipady=3)
                minus.bind("<Button-1>", kurang)

                Label(kontrol, text=pilihan[nama], font=("Arial", 12, "bold"), fg="#244E3B", bg="#C9D8A5").pack(side=LEFT, fill="both", expand=True, ipady=3)

                plus = Label(kontrol, text="+", font=("Arial", 12, "bold"), fg="#244E3B", bg="#C9D8A5", cursor="hand2")
                plus.pack(side=LEFT, fill="both", expand=True, ipady=3)
                plus.bind("<Button-1>", tambah)

        tampilkan_kontrol()

    #=================MENAMPILKAN MAKANAN==================#
    def tampilkan_makanan(event=None):
        for widget in isi.winfo_children():
            widget.destroy()

        posisi = 0
        pencarian = cari.get().lower().strip()

        for nama, jenis, gambar in daftar_makanan:
            if kategori.get() == "Semua" or kategori.get() == jenis:
                if pencarian in nama.lower():
                    # // menentukan baris, % menentukan kolom
                    buat_kartu(nama, gambar, posisi // 2, posisi % 2)
                    posisi += 1

        if posisi == 0:
            Label(isi, text="Makanan tidak ditemukan.", font=("Arial", 12), fg="#758676", bg="#FFFFFF").grid(row=0, column=0, columnspan=2, pady=20)

        isi.update_idletasks()
        atur_scroll()
        canvas.yview_moveto(0)

    # KeyRelease membuat hasil pencarian berubah saat pengguna mengetik
    cari.bind("<KeyRelease>", tampilkan_makanan)
    tampilkan_makanan()


#=================PROGRAM UTAMA==================#

# Menampilkan halaman login saat aplikasi dibuka
halaman_login()

# Menjaga aplikasi tetap berjalan
window.mainloop()
