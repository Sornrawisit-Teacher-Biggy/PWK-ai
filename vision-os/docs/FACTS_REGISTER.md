# ทะเบียนข้อเท็จจริง (Facts Register) — PWK Vision OS

> แหล่งความจริงเดียวของโครงการ ทุกข้อมีรหัส สถานะ หลักฐาน และวิธียืนยัน
> ห้ามเลื่อนสถานะ H/U → C จนกว่าจะมีหลักฐานจากเครื่องจริง (ไฟล์ใน `evidence/` พร้อม SHA256 หรือภาพถ่าย)

**สถานะ:** `C` = ยืนยันแล้ว (มีหลักฐานโดยตรง) · `H` = สมมติฐาน (มีเบาะแส แต่ยังไม่ได้พิสูจน์) · `U` = ยังไม่ทราบ · `X` = ถูกหักล้างแล้ว

ปรับปรุงล่าสุด: 18 ธ.ค. 2569 (2026-12-18) — ฉบับแรก สร้างจาก Handover และภาพหน้าจอ 3 ภาพที่ผู้ใช้ส่งมา

---

## 1. ตัวตนของเครื่องและเฟิร์มแวร์

| ID | รายการ | ค่า | สถานะ | หลักฐาน | วิธียืนยัน/ขั้นถัดไป |
|---|---|---|---|---|---|
| F-001 | Product info | IPA-D1B2A8A series | C | ภาพหน้าจอ Web UI › System (2 ภาพ) | — |
| F-002 | Firmware | V1.04.00-200608 | C | ภาพหน้าจอ Web UI | — |
| F-003 | วันที่ build = 8 มิ.ย. 2020 | ตีความจาก `200608` | H | รูปแบบเลขเวอร์ชัน | ยืนยันจาก `Linux version ... #1 ...` ใน boot log (Step 5) |
| F-004 | SerialNum | 071D••••568D (เต็มอยู่ใน `private/`) | C | ภาพหน้าจอ | — |
| F-005 | Device ID | 0420•••••128 (เต็มอยู่ใน `private/`) | C | ภาพหน้าจอ | อาจเป็น P2P/cloud ID → ห้ามเผยแพร่เต็ม |
| F-006 | MAC | 00-2A-2A-••-••-•• | C | ภาพหน้าจอ | — |
| F-007 | OUI 00-2A-2A ระบุผู้ผลิตได้ | ค้นเว็บแล้วไม่พบเจ้าของ | U | การค้นหา 18 ธ.ค. 2569 | ตรวจที่ IEEE registry โดยตรง; OEM ราคาถูกมักใช้ OUI ที่ไม่ได้จดทะเบียน |
| F-008 | ผู้ผลิต OEM จริง | ไม่ทราบ | U | คู่มือ Foscam FFT-02 / LevelOne FCS-7702 ใช้ Product ID เดียวกัน (จาก handover) | Server header (Step 2), ONVIF `GetDeviceInformation` (Step 4), สตริงใน firmware |
| F-009 | ผู้ผลิตเกี่ยวข้องกับ Foscam/LevelOne | — | H | handover §7 (ยังไม่ตรวจลิงก์ซ้ำ) | เทียบหน้า Web UI กับภาพในคู่มือ |
| F-010 | Web UI title | "Megapixel IP Camera" | C | ภาพหน้าจอ | — |
| F-011 | Web UI เป็นตระกูล "hi3510 CGI" (`param.cgi?cmd=get…`) | — | H | หน้าตา/เมนูคล้ายกล้อง OEM จีนหลายยี่ห้อ | Step 2 จะดึง JS และแสดง endpoint ที่อ้างถึงจริง |

## 2. เครือข่ายและการตั้งค่า

| ID | รายการ | ค่า | สถานะ | หลักฐาน |
|---|---|---|---|---|
| N-001 | IP / Mask / Gateway | 192.168.1.18 / 255.255.255.0 / 192.168.1.1 | C | ภาพหน้าจอ |
| N-002 | NTP | 192.168.1.100 | C | ภาพหน้าจอ |
| N-003 | Time zone | GMT+07:00 | C | ภาพหน้าจอ |
| N-004 | Alarm server 1–3 | 0.0.0.0 | C | ภาพหน้าจอ |
| N-005 | เข้า Web UI ผ่านสาย LAN ตรงได้ (PC 192.168.1.50) | ได้ | C | ผู้ใช้ยืนยัน (handover §6) |
| N-006 | ผล ping / port scan | ยังไม่มี | U | → Step 1 |
| N-007 | RTSP URL / codec | ยังไม่มี | U | → Step 3 |
| N-008 | ONVIF | ยังไม่มี | U | → Step 4 (พอร์ต 8899 เป็นพอร์ต ONVIF ที่พบบ่อยในกล้อง OEM HiSilicon = H) |
| N-009 | ไม่มี DHCP บนสายตรง (PC ได้ APIPA 169.254.x) | — | C | handover §6 |

> ข้อสังเกต: Gateway/NTP เดิมชี้ไปที่ 192.168.1.1/.100 แปลว่าเครื่องเคยอยู่ในเครือข่ายหนึ่งมาก่อน **ห้ามเสียบเข้า LAN โรงเรียน** ระหว่างสำรวจ (IP อาจชน และเครื่องอาจพยายามติดต่อ cloud)

## 3. วิดีโอ (จากหน้า System)

| ID | รายการ | ค่า | สถานะ |
|---|---|---|---|
| V-001 | Brightness/Contrast/Saturation/Sharpness | 150/128/128/128 | C |
| V-002 | Main stream | 1920×1080, 25 fps, VBR ≤3072 kbps, I/P 50 | C |
| V-003 | Sub stream | 640×480, 25 fps, VBR ≤512 kbps, I/P 50 | C |
| V-004 | MJPEG | 1280×720, 1 fps | C |
| V-005 | Codec main/sub เป็น H.264 หรือ H.265 | — | U → Step 3 (SDP) |
| V-006 | มีเสียงใน stream / codec เสียง | — | U → Step 3 (SDP `m=audio`) |
| V-007 | ส่งเสียงกลับ (talkback) ได้ | — | U |
| V-008 | กล้องหลายตัว (RGB + IR/thermal) แยก stream | — | U |

## 4. เมนูและฟังก์ชันอันตรายใน Web UI

| ID | รายการ | สถานะ | หมายเหตุ |
|---|---|---|---|
| W-001 | เมนู: Browse, Setting, System(System/Time/Advanced), Network, Camera, Video&Audio, Manage Users, Log, Face Detection | C | ภาพหน้าจอ |
| W-002 | Advanced: Firmware upgrade (เลือกไฟล์+Submit), Keep current config ✔ | C | ภาพหน้าจอ — **ห้ามกด Submit** |
| W-003 | Factory settings: Reset, Keep current IP ✔ | C | **ห้ามกด** |
| W-004 | Temperature Calibrate: Reset | C | **ห้ามกด** — อาจลบค่า calibration ที่ทำจากโรงงานและกู้คืนไม่ได้ |
| W-005 | Reboot | C | กดได้เฉพาะเมื่อจำเป็น |
| W-006 | Auto Maintenance: Enable ☐, Sun., 03:00:00 | C | ปล่อยไว้ตามเดิม |
| W-007 | updater รองรับไฟล์ `app.ifu` | H | คู่มือรุ่นใกล้เคียง V1.04.00-200628 (handover §7) |
| W-008 | updater ตรวจลายเซ็น/รุ่นของไฟล์ | U | ตรวจจาก JS (Step 2) + วิเคราะห์ไฟล์ด้วย `fwscan` เท่านั้น |

## 5. ฮาร์ดแวร์

| ID | รายการ | ค่า | สถานะ | วิธียืนยัน |
|---|---|---|---|---|
| H-001 | SoC | HiSilicon Hi3516DV300 (marking `Hi3516 DRBCV300 DP9BG2015 2016-CN 07`) | **C** | ภาพถ่ายอัลบั้ม 2026-12-30 (`docs/BOARD_ANALYSIS.md`); ยืนยันซ้ำด้วย boot log |
| H-002 | CPU | Cortex-A7 dual-core ~900 MHz, NNIE ~1 TOPS | H | ขึ้นกับ H-001 |
| H-003 | RAM | Micron 2 ตัว, marking 9VE72 / D9PXW / QP38 | C (marking) / U (ความจุ/ชนิด) | ถอดรหัส FBGA ที่เว็บ Micron; ยืนยันด้วย `DRAM:` ใน U-Boot และ `MemTotal` |
| H-004 | Storage | **Samsung KLMAG1JETD-B041 eMMC 5.1 16 GB** (ด้านหลังบอร์ด); ฟุตพริ้นต์ SPI 8 ขาไม่ได้ติดตั้ง | **C** | ภาพด้านหลัง 2026-12-30; ยืนยันพาร์ทิชันด้วย boot log / `/proc/partitions` |
| H-005 | Ethernet magnetics | PPT PM44-11BP (20120) | C | ภาพ PCB |
| H-006 | Relay | NEXEM UD2-4.5NU, COM/NO | C | ภาพ PCB (น่าจะใช้สั่งประตู/ไม้กั้น) |
| H-007 | บอร์ดกล้อง | ใกล้เคียง HC909-SM-S327-REV1.0 850E | H | ถ่ายภาพยืนยันตัวอักษรอีกครั้ง; "850" อาจหมายถึง IR 850 nm (H) |
| H-008 | จุดไฟบอร์ดย่อย | 1V2, 1V8, 2V9 | C | silkscreen |
| H-009 | สายแพ FFC 20/40 | — | C (silkscreen) / U (pitch, pinout) | นับขา + วัด pitch |
| H-010 | จอ LCD | FFC สีน้ำตาล ต่อตรงกับ SoC (ไม่มีชิปแปลงสัญญาณ) → MIPI-DSI หรือ RGB | H | นับขา FFC + `/proc/umap/vo` |
| H-011 | Touch | คอนเนกเตอร์ CTP ไม่ติดตั้ง | H | ตรวจด้วยตา + `/dev/input` |
| H-012 | Audio | SPK_L, SPK_R, MIC, ลำโพงภายใน | C (silkscreen) | `/proc/umap/ai`, `/proc/umap/ao` |
| H-013 | USB | พอร์ต USB 2.0 ออกภายนอก (ผู้ใช้ยืนยัน), ป้าย G/DM/DP/V | C (มีพอร์ต) / U (Host/Device, แรงดัน, driver) | วัด V ตอนเปิดเครื่อง; `/sys/class/udc`; ดู `docs/USB_ANALYSIS.md` |
| H-014 | Power | 12V/GND บนบอร์ด | C | silkscreen |
| H-015 | Adapter | SW-025, 12 V 2 A, 24 W | C | ภาพป้าย adapter (อ้างใน PWK-HAI handover §3.2) |
| H-016 | UART | แพด T/R/G ใกล้ MIC/CPU | H | วัดแรงดัน (ดู HARDWARE_INSPECTION.md §2) |
| H-017 | ระดับ logic UART | 3.3 V หรือ 1.8 V | U | วัด TX idle เทียบ G |
| H-018 | Terminal block: WG, G, 12V, D1 | Wiegand + 12V | H | WG = Wiegand (ระบบประตู) — ห้ามจ่ายไฟเข้าจนรู้ pinout |
| H-020 | Ethernet PHY | IC Plus IP101GR (QFN-32) | **C** | ภาพถ่าย 2026-12-30 |
| H-023 | ชื่อบอร์ดหลัก | `HC909-SM-MAIN-REV1.0 849B` | **C** | ภาพด้านหลัง |
| H-024 | DRAM | DDR3 (แพดไฟ 1V5) | H | boot log ของ U-Boot |
| H-025 | ชิ้นกลมสายแดงดำ ด้านหลัง | แบตเตอรี่ RTC หรือบัซเซอร์ | H | วัดแรงดันขณะปิดเครื่อง |
| H-021 | ขั้ว I/O 10 ขา | GND, AL?, GND, ?A, ?E, D0?, D1, NC, COM, NO (alarm / RS-485? / Wiegand / รีเลย์) | H | ป้ายบางตัวถูกบัง |
| H-022 | ลำโพง | กล่องสีดำมุมล่างซ้ายตัวถัง สายแดงดำ | H | ภาพ |
| H-019 | Heatsink | ต้องติดกลับก่อนเปิดใช้นาน | C | handover §10 |

## 6. ระบบปฏิบัติการ / ซอฟต์แวร์

| ID | รายการ | สถานะ | วิธียืนยัน |
|---|---|---|---|
| S-001 | OS เป็น Embedded Linux (ไม่ใช่ Android) | H | SoC ตระกูลนี้มักใช้ HiSilicon Linux SDK; ยืนยันด้วย boot log; **ห้ามสันนิษฐานว่ามี ADB** |
| S-002 | Kernel / libc / ABI | U | `uname -a`, `ls /lib/ld-*`, `readelf -h` ของ binary |
| S-003 | Bootloader U-Boot และขัดจังหวะได้ | U | boot log (`Hit any key to stop autoboot`) |
| S-004 | มี shell (telnet/UART) | U | Step 1 (port 23/9527) + UART |
| S-005 | MPP SDK (Hi3516CV500 family) และ driver `.ko` | H | `/proc/modules`, `/proc/umap`, `ls /ko` |
| S-006 | partition layout | U | `/proc/mtd`, `mtdparts=` |
| S-007 | เก็บข้อมูลใบหน้า/บันทึกการเข้าออกในเครื่อง | H | Web UI มี Face Detection/Log → **ถือว่ามีข้อมูลส่วนบุคคลจนกว่าจะพิสูจน์ว่าไม่มี** |

## 7. ประวัติการเปลี่ยนสถานะ

| วันที่ | ID | จาก → ถึง | หลักฐาน |
|---|---|---|---|
| 2026-12-18 | ทั้งหมด | สร้างทะเบียน | Handover + ภาพหน้าจอ 3 ภาพ |
| 2026-12-30 | H-001 | H → C | ภาพ marking SoC |
| 2026-12-30 | H-020 | ใหม่ → C | ภาพ IP101GR |
| 2026-12-30 | H-004 | U → C | ภาพ eMMC KLMAG1JETD |
| 2026-12-18 | H-013 | U → C (มีพอร์ต USB 2.0) | ผู้ใช้แจ้ง |
