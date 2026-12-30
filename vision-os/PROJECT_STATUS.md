# PWK Vision OS — Project Status
- Updated: 2026-12-30
- Active phase: **Phase A — สำรวจแบบ read-only** (ยังไม่ได้รันกับเครื่องจริง)
- Approvals: A-001 ต่อ UART ฟังอย่างเดียว (RX+GND); A-002 เสียบแฟลชไดรฟ์เปล่าระหว่างบันทึก UART — 2026-12-18 (`docs/APPROVALS.md`)
- Git: branch `claude/blissful-meitner-wr4xv0`, โฟลเดอร์ `vision-os/`
- Runtime: Python 3.9+ stdlib (ทดสอบใน Linux Python 3.13 แล้ว; ยังไม่ได้ทดสอบบน Windows จริง)

## ทำเสร็จและตรวจสอบแล้ว
- จัดโครงสร้างโครงการ, เอกสาร baseline (ปิดเลขเครื่องบางส่วนเพราะ repo สาธารณะ)
- ทะเบียนข้อเท็จจริง C/H/U (`docs/FACTS_REGISTER.md`) — ยืนยันค่าหน้า System/Advanced จากภาพหน้าจอ 3 ภาพ
- เครื่องมือ `pwkvos`: ports, http, rtsp, onvif, bootlog, fwscan, backup (receive/verify/manifest), report
- สคริปต์ `tools/device/inventory.sh` (อ่านอย่างเดียว, ตรวจ syntax `sh -n` ผ่าน — ยังไม่ได้รันบนเครื่อง)
- สคริปต์ Windows `Run-SafeSurvey.ps1`, `Quick-PortCheck.ps1`, `Capture-UartLog.ps1` (รับอย่างเดียว) — ยังไม่ได้ทดสอบบน Windows จริง
- `bootlog` รายงานสัดส่วนอักขระที่อ่านได้ และเตือนเมื่อ baud ผิด
- แผนตรวจฮาร์ดแวร์, แผนสำรอง/กู้คืน + Gate 7 ข้อ, แผนวิเคราะห์ OS/SDK, สถาปัตยกรรม, ADR 3 ฉบับ

- วิเคราะห์เส้นทาง USB 2.0 (`docs/USB_ANALYSIS.md`) พร้อมขั้นตอน U-2 — ยังไม่ได้ทดสอบกับเครื่อง
- `Capture-UartLog.ps1` มีปุ่ม I/R/M ทำเครื่องหมายเวลาเสียบ/ถอดฝั่ง PC; `bootlog` สรุป `usb_role_hint`

- วิเคราะห์ภาพบอร์ด 13 ภาพ: **SoC = Hi3516DV300 (C)**, PHY = IP101GR (C), แผนผังขั้วต่อ (`docs/BOARD_ANALYSIS.md`)
- ด้านหลังบอร์ด: **storage = eMMC Samsung KLMAG1JETD 16 GB (C)** → ปรับแผน backup จาก SPI เป็น eMMC
- แผนอัปโหลดโปรแกรมเวอร์ชัน PWK P0–P4 (`docs/PWK_FIRMWARE_ROADMAP.md`)

- **ADR-0004: เลือกใช้มินิพีซีขับจอ LCD และลำโพงเดิม** บอร์ดเดิมเป็นกล้อง RTSP อย่างเดียว ไม่แฟลช

## Tests
- `python -m unittest discover -s tests -v` → 21 tests OK (mock HTTP/RTSP/TCP บน 127.0.0.1)
- ครอบคลุม: ปฏิเสธ IP สาธารณะ, ไม่เคย POST, ไม่เรียก URL reboot/upgrade/reset/calibrate/set*, ฟอร์มอันตรายถูก flag รวมถึง hidden `cmd=sysreset`, RTSP digest auth + หยุดส่งรหัสหลังล้มเหลว, ONVIF ปฏิเสธ operation ที่ไม่ใช่ Get*, parse boot log/mtdparts, uImage CRC/squashfs, backup receive+verify

## ยังไม่ได้ทำ / ข้อจำกัด
- ยังไม่มีผลจากเครื่องจริงใด ๆ (เครื่องอยู่ในเครือข่ายโรงเรียน ไม่สามารถเข้าถึงจาก cloud session)
- endpoint CGI และ RTSP path ใน CANDIDATE_PATHS เป็นสมมติฐาน
- ซอร์สโค้ด PWK-HAI ไม่อยู่ใน repo จึงยังไม่เชื่อมเส้นทาง A

## สิ่งที่ต้องการจากเจ้าของโครงการ
1. รันขั้น 1–4 (`Run-SafeSurvey.ps1`) แล้วส่ง zip ของ `evidence/` ผ่านช่องทางส่วนตัว
2. ป้ายขั้ว I/O 10 ขาแบบตรงหน้า, สาย LCD + ป้ายหลังจอ, ด้านหน้าบอร์ดกล้อง
3. ผลวัดแรงดันแพด T/R/G และขา V ของ USB (`docs/HARDWARE_INSPECTION.md` §2–3)
4. วัดแรงดันแพด T/R แล้วบันทึก boot log ด้วย `Capture-UartLog.ps1` (อนุมัติแล้ว A-001) และทดสอบ U-1/U-2 ตาม `docs/USB_ANALYSIS.md` §6 (A-002) ส่งโฟลเดอร์ `evidence/<…>_uart_*` กลับมา

## Next 3 tasks
1. วิเคราะห์ evidence ขั้น 1–4 → อัปเดต FACTS (OEM, RTSP, codec, เสียง, shell)
2. อ่าน boot log ผ่าน UART → ยืนยัน SoC/flash/partition/OS
3. ร่างคำสั่ง Phase B (backup) ตาม `/proc/mtd` จริง เพื่อขออนุมัติ
