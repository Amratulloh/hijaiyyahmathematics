# Usulan Revisi Ilmiah Buku — Halaman 262, 299, 305, 306, dan 325

> **Catatan integritas:** Berkas PDF buku tidak diubah secara langsung (sesuai instruksi proyek dan `.gitignore`). Dokumen ini adalah usulan revisi ilmiah terstruktur untuk penyuntingan naskah sumber, dengan **tetap mempertahankan hasil historis sebelum perbaikan** sebagai catatan historis eksperimental.

---

## Ringkasan Perubahan Fakta Empiris

- **Keadaan Historis (Pasca-`halt_squash` commit `208bf5ce`, sebelum perbaikan `RET`):**
  - `HALT` lalu `PRINT 5`: diam di Interpreter, RTL, dan Tang Nano 20K.
  - `RET` gagal (`HC-05`, return stack kosong) lalu `PRINT 5`: berhenti di Interpreter, namun **masih mencetak `5`** di RTL HCPU dan di papan Tang Nano 20K (dan `1234` diikuti `5` pada uji sentinel `RET-011`).
- **Keadaan Terkini (Pasca-perbaikan `ex_fault_halt` → `halt_squash`):**
  - `HALT` lalu `PRINT 5`: tetap diam di semua jalur (`RET-026` lulus).
  - `RET` gagal (`HC-05`) lalu `PRINT 5`: berhenti dan **diam** di Model Referensi, Interpreter, HVM, RTL Icarus Verilog, Verilator 5.055, dan Tang Nano 20K (dengan sentinel `RET-011` hanya mencetak `1234`).
  - `CALL` luber (`HC-04`) dan `HLOAD` indeks ilegal (`HC-01`) turut disinkronkan melalui mekanisme squash yang sama.
  - Dibuktikan secara formal melalui **Lean 3.51.1** (10/10 teorema `P1`–`P10`, nol `sorry`), **SymbiYosys + Bitwuzla/Z3 k-induction tak terbatas**, full-top BMC, cover reachability, dan negative control pada RTL lama.

---

## Usulan Revisi per Halaman

### 1. Halaman 262 — Tabel Semantik & Kontrak Instruksi `CALL` (`0x2E`) / `RET` (`0x2F`)
- **Bagian yang diselaraskan:** Deskripsi perilaku `RET` pada tumpukan kembali kosong (`HC-05`) dan `CALL` pada tumpukan penuh (`HC-04`).
- **Usulan teks ilmiah:**
  - Tegaskan secara eksplisit kontrak keadaan arsitektural $S = (\text{PC}, R, H, \text{RAM}, \text{RS}, \text{SP}, \text{FLAGS}, \text{UART}, \text{HALTED}, \text{FAULT})$ dengan `RA_DEPTH = 32` yang terpisah dari data stack `PUSH`/`POP`.
  - Nyatakan bahwa ketika `SP = 0`, `RET` memicu `HC-05` (`HALTED' = true`, `SP' = 0` tanpa wraparound) dan **membatalkan seluruh instruksi lebih muda (`PC+1`, `PC+2`, ...) pada siklus Execute yang sama**, sembari tetap menyelesaikan instruksi lebih tua yang sah.
  - Bedakan secara tegas antara status fault logis (`HC-01`, `HC-04`, `HC-05`) dan indikator fisik pada silikon saat ini (`halted = 1` tanpa register MMIO `FAULT` terpisah).

### 2. Halaman 299 — Arsitektur Pipeline 5-Tahap & Pengendalian `halt_squash`
- **Bagian yang diselaraskan:** Mekanisme squash/flush ketika terjadi penghentian prosesor di tahap Decode dan Execute.
- **Usulan teks ilmiah:**
  - Catat sejarah teknis secara jujur: revisi `halt_squash` awal (`208bf5ce`) menghubungkan `id_is_halt` dan `ex_is_halt` ke `hcpu_controller`, sehingga menutup bayangan satu instruksi di belakang `HALT`, tetapi belum mencakup fault sinkron yang baru terdeteksi kombinasional di tahap Execute (`ra_underflow`, `ra_overflow`, `hload_fault`).
  - Jelaskan perbaikan arsitektural: ekspor sinyal kombinasional `ex_fault_halt = ra_fault || hload_fault` dari `hcpu_execute.v` ke masukan `id_is_halt` pada `hcpu_controller` di `hcpu_top.v` (`+0 DFF`), ditambah gerbang `!wb_halt && !halted` pada FSM `print_state`, sehingga `if_flush`, `id_flush`, dan `pc_stall` aktif pada siklus Execute yang sama.

### 3. Halaman 305 — Tabel Perbandingan Paritas Interpreter, Simulasi RTL, dan Tang Nano 20K
- **Bagian yang diselaraskan:** Tabel perbandingan `HALT lalu PRINT` vs `RET gagal lalu PRINT`.
- **Usulan revisi tabel (pertahankan baris historis + tambahkan baris pasca-perbaikan):**

| Pengujian | Revisi | Interpreter | Simulasi RTL | Tang Nano 20K |
|---|---|---|---|---|
| `HALT` lalu `PRINT 5` | Historis (`208bf5ce`) | Diam | Diam | Diam |
| `RET` gagal (`HC-05`) lalu `PRINT 5` | Historis (`208bf5ce`, sebelum perbaikan `RET`) | Berhenti (Diam) | Mencetak `5` | Mencetak `5` |
| `RET` gagal (`HC-05`) lalu `PRINT 5` | **Pasca-perbaikan `ex_fault_halt`** | **Berhenti (Diam)** | **Berhenti (Diam)** | **Berhenti (Diam, 10/10)** |
| `PRINT 1234` lalu `RET` gagal lalu `PRINT 5` | **Pasca-perbaikan `ex_fault_halt`** | **Hanya `1234`** | **Hanya `1234`** | **Hanya `1234` (10/10)** |

### 4. Halaman 306 — Pembahasan Cacat Bayangan `RET` & Cakupan Pembuktian Formal
- **Bagian yang diselaraskan:** Penjelasan mengapa perbedaan `RET` sebelumnya terjadi dan bagaimana penutupannya dibuktikan.
- **Usulan teks ilmiah:**
  - Rangkum hasil reproduksi 32 kasus deterministik (`10/32` lulus sebelum perbaikan → `32/32` lulus setelah perbaikan), pembuktian 4-jalur (`RefModel`, `HISAMachine`, `HVM`, `Icarus Verilog`, `Verilator 5.055`), uji diferensial acak (`10,000` program perangkat lunak + `1,000` program RTL + sapuan kedalaman `0..33` dengan `0` divergensi).
  - Pisahkan dengan tegas tingkat bukti epistemik: bukti mesin Lean 3.51.1 (`RetSemantics.lean`), induksi-k tak terbatas pada subsistem pipeline (`ret_inductive_prove.sby`), BMC terbatas depth 12 pada `hcpu_top` penuh (`ret_top_bmc.sby`), saksi reachability cover, dan kontrol negatif yang menangkap cacat asli pada langkah ke-6.

### 5. Halaman 325 — Lampiran Status Verifikasi & Keterbatasan Terbuka
- **Bagian yang diselaraskan:** Daftar status verifikasi akhir dan ruang lingkup klaim.
- **Usulan teks ilmiah:**
  - Perbarui status cacat terbuka `RET` (`HC-05`) dari *terbuka* menjadi **CLOSED / VERIFIED** untuk cakupan `CALL`/`RET`/`HALT` dan fault Execute (`HC-01`/`HC-04`/`HC-05`), lengkap dengan rujukan SHA-256 bitstream baru dan laporan `HCPU-RET-Verification-Evidence.zip`.
  - Cantumkan batasan ilmiah yang jujur: penutupan cacat `RET` tidak menyatakan seluruh HCPU, seluruh kompiler LISAN, atau seluruh perangkat lunak/FPGA terbukti formal secara menyeluruh; klaim verifikasi formal dibatasi secara ketat pada properti `P1`–`P10` yang benar-benar dibuktikan.
