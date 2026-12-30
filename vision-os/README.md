# PWK Vision OS

ดัดแปลงเครื่องสแกนใบหน้าและวัดอุณหภูมิเดิม (IPA-D1B2A8A, firmware V1.04.00-200608) ให้เป็นส่วนหนึ่งของ **PWK AI Smart Assistant** โรงเรียนประสาทวิทยาคาร

**สถานะ:** ระยะสำรวจแบบ read-only — ยังไม่ได้แก้ไขเครื่องจริง (ดู `PROJECT_STATUS.md`)

> ⚠️ ห้ามกด **Submit (Firmware upgrade)**, **Reset (Factory)**, **Reset (Temperature Calibrate)** ในหน้า Advanced
> และห้ามเสียบเครื่องเข้า LAN โรงเรียนระหว่างสำรวจ ใช้สาย LAN ตรงกับคอมพิวเตอร์ทดลองเท่านั้น

## โครงสร้าง
```
vision-os/
├── README.md               วิธีใช้งาน (ไฟล์นี้)
├── AGENTS.md               กฎความปลอดภัยสำหรับผู้พัฒนา/AI
├── PROJECT_STATUS.md       สถานะล่าสุดและงานถัดไป
├── docs/
│   ├── HANDOVER_BASELINE.md   เอกสารส่งมอบต้นฉบับ (ปิดเลขเครื่องบางส่วน)
│   ├── FACTS_REGISTER.md      ข้อเท็จจริง C / สมมติฐาน H / ไม่ทราบ U
│   ├── HARDWARE_INSPECTION.md ขั้นตอนตรวจ flash, UART, USB, ไฟ, จอ, กล้อง
│   ├── OS_FIRMWARE_SDK.md     แผนวิเคราะห์ boot chain, ABI, MPP SDK, ไฟล์ firmware
│   ├── BACKUP_RECOVERY_PLAN.md Phase A–E และ Gate ก่อนแก้ไขเครื่อง
│   ├── BOARD_ANALYSIS.md      ผลอ่านชิป/ขั้วต่อจากภาพบอร์ด
│   ├── PWK_FIRMWARE_ROADMAP.md แผนอัปโหลดโปรแกรมเวอร์ชัน PWK (P0–P4)
│   ├── USB_ANALYSIS.md        เส้นทางเชื่อมต่อ/อัปเกรด/เขียนโปรแกรมผ่าน USB (L0–L5)
│   ├── ARCHITECTURE.md        เส้นทางเชื่อมกับ PWK-HAI + ความเสี่ยง
│   ├── PROGRESS_LOG.md        บันทึกความคืบหน้า
│   └── decisions/             ADR
├── tools/
│   ├── pwkvos/            เครื่องมือ Python (stdlib) แบบ read-only
│   ├── device/inventory.sh สคริปต์อ่านข้อมูลบนเครื่อง (ใช้เมื่อมี shell ที่ได้รับอนุญาต)
│   └── windows/           สคริปต์ PowerShell
├── tests/                 unit tests + fixtures สังเคราะห์
├── evidence/              ผลสำรวจจริง (ไม่ commit)
└── private/               ค่าเต็ม/ภาพ/backup (ไม่ commit)
```

## เตรียมเครื่อง Windows 11
1. ติดตั้ง Python 3.9 ขึ้นไปจาก python.org (ติ๊ก *Add python.exe to PATH*) — ไม่ต้องติดตั้งแพ็กเกจเพิ่ม
2. (ไม่บังคับ) ติดตั้ง FFmpeg เพื่อให้ `ffprobe` ตรวจ stream ได้
3. ตั้ง IP การ์ด LAN เป็น `192.168.1.50 / 255.255.255.0` gateway และ DNS ว่าง แล้วต่อสายตรงกับเครื่อง
4. ดาวน์โหลดโฟลเดอร์ `vision-os` จาก repository นี้

## ขั้นตอนสำรวจ (ทั้งหมดอ่านอย่างเดียว)
เปิด PowerShell ที่โฟลเดอร์ `vision-os\tools` แล้วรันทีละขั้น:

| ขั้น | คำสั่ง | ได้อะไร |
|---|---|---|
| 1 | `python -m pwkvos ports --target 192.168.1.18` | ping + พอร์ตที่เปิด + banner telnet/ftp |
| 2 | `python -m pwkvos http --target 192.168.1.18 --user admin` | สำเนา HTML/JS ของทุกเมนู, รายการฟอร์ม (ไม่ submit), CGI endpoint, ชนิด web server |
| 3 | `python -m pwkvos rtsp --target 192.168.1.18 --user admin --ffprobe` | RTSP path ที่ใช้ได้, codec ภาพ/เสียงจาก SDP |
| 4 | `python -m pwkvos onvif --target 192.168.1.18 --user admin` | ผู้ผลิต/รุ่น/firmware ตาม ONVIF, stream URI |
| สรุป | `python -m pwkvos report` | `evidence\SUMMARY.md` |

หรือรันขั้น 1–4 พร้อมกัน:
```bash
powershell -ExecutionPolicy Bypass -File .\windows\Run-SafeSurvey.ps1 -Target 192.168.1.18 -User admin
```
ถ้ายังไม่มี Python ใช้ `windows\Quick-PortCheck.ps1 -Target 192.168.1.18` ตรวจพอร์ตก่อนได้

รหัสผ่านจะถูกถามตอนรัน (ไม่รับจาก command line) ไม่ถูกบันทึกลงไฟล์ และเครื่องมือจะหยุดส่งรหัสทันทีถ้าล้มเหลวครั้งแรก เพื่อไม่ให้บัญชีถูกล็อก

ขั้นที่ใช้ฮาร์ดแวร์ (UART, flash, USB) ดู `docs/HARDWARE_INSPECTION.md` แล้ววิเคราะห์ boot log ด้วย:
```bash
python -m pwkvos bootlog C:\path\to\bootlog.txt
```

## สิ่งที่ต้องส่งกลับมาวิเคราะห์
- โฟลเดอร์ `vision-os\evidence` (zip) — มีรหัสผ่านถูกลบออกแล้ว แต่มีเลขเครื่อง จึงส่งผ่านช่องทางส่วนตัว **ไม่อัปโหลดขึ้น GitHub**
- ภาพถ่ายด้านหลัง PCB / ชิป flash / รหัสจอ และผลวัดแรงดัน UART/USB

## สำหรับผู้พัฒนา
```bash
cd vision-os
python -m unittest discover -s tests -v
```
