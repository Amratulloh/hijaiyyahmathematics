# Usulan Revisi Ilmiah Buku — Halaman 262, 299, 305, 306, dan 325

> **Catatan integritas:** Berkas PDF buku tidak diubah secara langsung (sesuai aturan proyek dan `.gitignore`). Dokumen ini menyediakan **naskah revisi ilmiah siap-salin** untuk penyuntingan naskah sumber buku, dengan **tetap mempertahankan hasil historis sebelum perbaikan** sebagai catatan eksperimental.

---

## 0. Identitas Bukti Acuan (Pasca-Validasi Penuh)

- **Commit dasar repo kerja:** `4d39c29f84da9229f1236d560e14c54bb7390776` + patch bedah `evidence/ret/after/ret_fix.patch`
- **RTL produksi pasca-perbaikan:**
  - `rtl/hcpu_execute.v` (`SHA-256: 6f6dc836b69c750728b66f9aca5ac0c5825de3319eb1afa8e7a6283acbb2e144`)
  - `rtl/hcpu_top.v` (`SHA-256: ebfaf3e8dd30366daa63277b68148318b39665caa13ac47cad0cab0b001fcad5`)
- **Bitstream Tang Nano 20K (`GW2AR-LV18QN88C8/I7`, SRAM volatil `-m`):**
  - **Historis (sebelum perbaikan `RET`):** `hcpu_loader_print32.fs` (`SHA-256: 087e3023631b3344051222e3eff9e8bbf3c25235b15c835c7c479210a5a5f053`)
  - **Pasca-perbaikan `ex_fault_halt`:** `loader_ret_fixed.fs` (`SHA-256: b1d257dc077f6f0c4360cd3ad22ceca038540a8395ede5492e1eddd7585c1cfd`, STA *post-route* **`30,83 MHz` PASS pada target `27,00 MHz`**, `LUT4 15.885/20.736 (76%)`, `DFF 5.129/15.552 (32%)`, `BSRAM 18/46 (39%)`)
- **Paket Bukti Tervalidasi:** `evidence/ret/HCPU-RET-Verification-Evidence.zip` (diterbitkan pada `Amratulloh/hijaiyyahmathematics` di `evidence/ret/`).

---

## 1. Halaman 262 — Kontrak Semantik Formal `CALL` (`0x2E`) dan `RET` (`0x2F`)

### Bagian yang Diselaraskan
Definisi semantik arsitektural subrutin `CALL` dan `RET`, isolasi tumpukan kembali (*return stack*) terhadap tumpukan data (`PUSH`/`POP`), serta perlakuan kesalahan `HC-04` dan `HC-05`.

### Usulan Naskah Revisi (Siap-Salin)
> Keadaan arsitektural HCPU pada setiap titik komit dimodelkan sebagai tupel
> $$S = (\text{PC}, R, H, \text{RAM}, \text{RS}, \text{SP}, \text{FLAGS}, \text{UART}, \text{HALTED}, \text{FAULT})$$
> dengan tumpukan alamat kembali $\text{RS}$ berkapasitas tetap $\text{RA\_DEPTH} = 32$ dan penunjuk $\text{SP} \in [0, 32]$ yang terpisah penuh dari tumpukan data `PUSH`/`POP`.
>
> 1. **`RET` sah ($\text{SP} > 0$):** mengambil alamat pemanggil teratas $\text{PC}' = \text{RS}[\text{SP} - 1]$ dan menurunkan penunjuk tepat satu langkah $\text{SP}' = \text{SP} - 1$.
> 2. **`RET` gagal / underflow ($\text{SP} = 0$, kode `HC-05`):** mesin berhenti ($\text{HALTED}' = \text{true}$, $\text{FAULT}' = \text{HC-05}$), penunjuk tetap $\text{SP}' = 0$ tanpa *wraparound*, cabang tidak diambil, seluruh instruksi lebih muda (`PC+1`, `PC+2`, ...) dibatalkan sehingga tidak menghasilkan efek arsitektural apa pun (GPR, H-Reg, RAM, tumpukan kembali, maupun UART), sedangkan instruksi lebih tua yang sah tetap diselesaikan sesuai urutan program.
> 3. **`CALL` luber / overflow ($\text{SP} = 32$, kode `HC-04`):** mesin berhenti ($\text{HALTED}' = \text{true}$, $\text{FAULT}' = \text{HC-04}$), isi $\text{RS}$ dan $\text{SP}' = 32$ tetap utuh tanpa penimpaan ilegal, serta seluruh instruksi lebih muda dibatalkan dengan mekanisme yang sama.
>
> *Catatan observabilitas perangkat keras:* pada RTL produksi saat ini, status `FAULT` (`HC-01`, `HC-04`, `HC-05`) merupakan klasifikasi fault logis yang dipetakan ke penghentian sinkron `halted = 1` (belum ada register MMIO `FAULT` terpisah yang dibaca perangkat lunak).

---

## 2. Halaman 299 — Pipeline 5-Tahap dan Mekanisme `halt_squash` untuk Fault Tahap Execute

### Bagian yang Diselaraskan
Uraian pengendali bahaya (*hazard controller*) `hcpu_controller.v` dan jalur pembatalan instruksi lebih muda di belakang instruksi penghenti.

### Usulan Naskah Revisi (Siap-Salin)
> Pada revisi `halt_squash` awal (commit `208bf5ce`), sinyal `id_is_halt` (Decode) dan `ex_is_halt` (terdaftar di Execute/MEM) disambungkan ke `hcpu_controller` untuk meniadakan bayangan satu instruksi di belakang `HALT` (`0x01`). Pengujian lintas-mesin selanjutnya menunjukkan bahwa mekanisme tersebut belum mencakup fault sinkron yang baru terdeteksi secara kombinasional di tahap Execute — yakni `ra_underflow` (`HC-05`), `ra_overflow` (`HC-04`), dan `hload_fault` (`HC-01`). Pada siklus ketika `RET` gagal berada di tahap Execute (siklus ke-3 pada program uji `RET-002`), `id_is_halt` dan `ex_is_halt` masih bernilai `0`, sehingga `if_flush` dan `id_flush` tidak bangkit dan instruksi lebih muda di `PC+1` sempat masuk ke tahap Execute serta memicu `PRINT`, `STORE`, `MOVI`, atau `CALL`.
>
> Perbaikan arsitektural dilakukan secara minimal (`+0 DFF`): `hcpu_execute.v` mengekspor sinyal kombinasional `ex_fault_halt = ra_fault || hload_fault` sekaligus menggerbang `ex_gpr_we` dan `ex_hreg_we` dengan `~ex_fault_halt`. Di `hcpu_top.v`, masukan pengendali menjadi `id_is_halt | ex_fault_halt` sehingga `halt_squash`, `pc_stall`, `if_flush`, dan `id_flush` aktif pada siklus Execute yang sama. Sebagai pertahanan berlapis, FSM pencetak UART di `P_IDLE` turut digerbang oleh `!wb_halt && !halted`.

---

## 3. Halaman 305 — Tabel Perbandingan Paritas Interpreter, Simulasi RTL, dan Tang Nano 20K

### Bagian yang Diselaraskan
Tabel hasil eksperimen perbandingan `HALT lalu PRINT` versus `RET gagal lalu PRINT` (mempertahankan baris historis sebelum perbaikan dan menambahkan hasil terukur pasca-perbaikan).

### Usulan Tabel Revisi (Siap-Salin)

| Pengujian | Revisi / Bitstream | Model Referensi & Interpreter / HVM | Simulasi RTL (`iverilog` & Verilator 5.055) | Papan Fisik Tang Nano 20K (`COM7`, SRAM `-m`) |
|---|---|---|---|---|
| `HALT` lalu `PRINT 5` (`RET-026`) | Historis (`208bf5ce`, `087e3023...`) | Diam (`""`) | Diam (`""`) | Diam (`""`) |
| `RET` gagal (`HC-05`) lalu `PRINT 5` (`RET-002`) | Historis (`208bf5ce`, `087e3023...`) | Berhenti (Diam) | **Mencetak `5\n`** *(divergen)* | **Mencetak `5\n`** *(divergen)* |
| `PRINT 1234` → `RET` gagal → `PRINT 5` (`RET-011`) | Historis (`208bf5ce`, `087e3023...`) | Hanya `1234\n` | **Mencetak `1234\n5\n`** *(divergen)* | **Mencetak `1234\n5\n`** *(divergen)* |
| `HALT` lalu `PRINT 5` (`RET-026`) | **Pasca-perbaikan (`b1d257dc...`)** | **Diam (`""`)** | **Diam (`""`)** | **Diam (`""`, 10/10)** |
| `RET` gagal (`HC-05`) lalu `PRINT 5` (`RET-002`) | **Pasca-perbaikan (`b1d257dc...`)** | **Berhenti (Diam)** | **Berhenti (Diam)** | **Berhenti (Diam, 10/10)** |
| `PRINT 1234` → `RET` gagal → `PRINT 5` (`RET-011`) | **Pasca-perbaikan (`b1d257dc...`)** | **Hanya `1234\n`** | **Hanya `1234\n`** | **Hanya `1234\n` (10/10)** |
| `CALL` valid → `RET` (`RET-012`) & bersarang LIFO (`RET-013`) | **Pasca-perbaikan (`b1d257dc...`)** | **`15\n` / `1113\n`** | **`15\n` / `1113\n`** | **`15\n` (10/10) / `1113\n` (10/10)** |
| `CALL` batas 32 (`RET-016`), luber 33 (`RET-017`, `HC-04`), `HLOAD 0` (`RET-032`, `HC-01`) | **Pasca-perbaikan (`b1d257dc...`)** | **`32\n` / Diam / Diam** | **`32\n` / Diam / Diam** | **`32\n` (5/5) / Diam (5/5) / Diam (5/5)** |

---

## 4. Halaman 306 — Pembahasan Bukti Formal, Uji Diferensial, dan Validasi Harness

### Bagian yang Diselaraskan
Uraian mengenai metode verifikasi yang menutup cacat bayangan `RET` serta pemisahan tegas tingkat bukti epistemik.

### Usulan Naskah Revisi (Siap-Salin)
> Perbaikan `ex_fault_halt` diuji melalui lima lapis bukti dengan tingkat epistemik yang dipisahkan secara eksplisit:
>
> 1. **Pembuktian matematis terperiksa mesin (Lean 3.51.1, `formal/ret/RetSemantics.lean`):** 10 dari 10 teorema (`P1`–`P10`) lulus (`exit 0`) untuk sembarang program dan panjang eksekusi, dengan **nol `sorry`**, **nol `admit`**, dan hanya aksioma standar `propext`.
> 2. **Induksi-k tak terbatas pada RTL (`formal/ret/ret_inductive_prove.sby`, SymbiYosys + Bitwuzla):** membuktikan sifat keamanan tumpukan kembali dan *squash* untuk seluruh siklus $t \ge 0$ pada gabungan modul produksi `hcpu_decode + hcpu_execute + hcpu_controller` (`successful proof by k-induction`, 0 peringatan kabel tak terhubung).
> 3. **Bounded Model Checking & Cover pada `hcpu_top` penuh (`ret_top_bmc.sby`, `ret_top_cover.sby`, depth 12):** lulus tanpa counterexample dengan `imem_data` 32-bit tak terkekang, disertai 5 saksi *cover* pada langkah pipeline nyata (`5, 5, 5, 8, 9`). Sebagai kontrol negatif, properti identik dijalankan pada RTL pra-perbaikan (`ret_top_neg_control.sby`) dan menangkap cacat asli pada **langkah ke-6** (`hcpu_ret_top_props.vh:109`). *Catatan metodologis:* harness prototipe awal (`hcpu_ret_formal.sv`) yang memakai referensi bertitik lintas-modul sempat menimbulkan 3 kegagalan palsu pada langkah ke-2 karena Yosys `-formal` memperlakukan referensi bertitik sebagai kabel tanpa penggerak (*undriven wire*); harness tersebut diganti dengan port `` `ifdef FORMAL `` eksplisit dan gerbang validasi log nol-peringatan otomatis.
> 4. **Simulasi RTL deterministik & diferensial acak:** matriks `RET-001`..`RET-032` meningkat dari **10/32 lulus (22 gagal)** sebelum perbaikan menjadi **32/32 lulus (0 gagal)** di Model Referensi independen, `HISAMachine`, `HVM`, Icarus Verilog, dan decoder UART kabel (serta **18/18 lulus** identik bit-per-bit di Verilator 5.055). Pengujian diferensial acak dengan *seed* tetap (`SEED_SW=2026122201`, `SEED_RTL=2026122202`) mencatat **34/34** sapuan kedalaman `0..33`, **10.000/10.000** program acak perangkat lunak, dan **1.000/1.000** program acak RTL tanpa satu pun divergensi.
> 5. **Pengujian fisik Tang Nano 20K (`COM7`):** **73/73** eksekusi berulang pada bitstream `loader_ret_fixed.fs` (dimuat ke SRAM volatil `-m` saja, STA `30,83 MHz` lulus target `27,00 MHz`) cocok 100% terhadap keluaran yang diharapkan, termasuk `BSM-112` (`‖بسم‖² = 112`).

---

## 5. Halaman 325 — Lampiran Status Verifikasi dan Batasan Ilmiah Terbuka

### Bagian yang Diselaraskan
Ringkasan status akhir cacat terbuka `RET` (`HC-05`) serta batas klaim ilmiah yang jujur.

### Usulan Naskah Revisi (Siap-Salin)
> - **Status cacat `RET` (`0x2F`) / `HC-05`:** **TERTUTUP — TERVERIFIKASI DALAM CAKUPAN (`SCOPED VERIFIED`)** untuk semantik `CALL`/`RET`/`HALT` dan properti `P1`–`P10`, dengan paritas penuh pada Model Referensi, Interpreter, HVM, simulasi RTL (Icarus Verilog & Verilator 5.055), pembuktian formal (Lean 3.51.1 + SymbiYosys), dan papan fisik Tang Nano 20K (`73/73` eksekusi). Seluruh berkas sumber, patch, gelombang VCD, log formal, dan `SHA256SUMS` diarsipkan dalam `HCPU-RET-Verification-Evidence.zip`.
> - **Status regresi:** seluruh pengujian inti lulus (`39/39` testbench RTL `make all`, `769` pengujian H-ISA/RET/subrutin, `139` pengujian LISAN, `68` pengujian GUI HOM ID+EN, `Simulation.lean` mesin Minsky, dan konstanta kanonik HM-28: `‖بسم‖² = 112`, `ΣΘ̂ = 89`, `Σ‖v‖² = 480`). Pengujian model turunan NUI (`tests/test_ai/test_nui_parity.py`) mencatat `20/25` lulus dan `5` gagal karena berkas turunan `NUI/parity_model.json` masih mematok sidik jari SHA-256 RTL pra-perbaikan dan dicatat terbuka menunggu rekonsiliasi NUI terpisah.
> - **Batasan klaim ilmiah (apa yang TIDAK diklaim):** penutupan cacat `RET` tidak menyatakan bahwa seluruh prosesor HCPU, seluruh kompiler LISAN, seluruh subsistem periferal (SDIO/HDMI/trap), ataupun perangkat lunak toolchain pihak ketiga telah terbukti formal secara universal. Klaim pembuktian formal dibatasi secara ketat pada model dan properti `P1`–`P10` yang benar-benar diverifikasi.
