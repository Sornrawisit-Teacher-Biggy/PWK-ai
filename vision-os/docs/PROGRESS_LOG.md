# Progress Log

## 2026-12-18 — เริ่มโครงการ vision-os
- อ่าน `PWK_Vision_OS_Project_Handover.md` ทุกหัวข้อ และ `PWK_HAI_CODEX_HANDOFF.md` (ส่วนที่เกี่ยวกับเครื่องสแกน §3.2, สถาปัตยกรรม, ความเป็นส่วนตัว)
- เทียบภาพหน้าจอ 3 ภาพกับ handover: ค่าหน้า System และเมนู Advanced ตรงกันทุกข้อ → สถานะ C
- พบว่า repo `pwk-ai` เป็นสาธารณะ → ปิด Serial/Device ID/MAC บางส่วน (ADR-0003); ค่าเต็มเก็บใน `private/`
- เพิ่มข้อมูลไขว้: adapter SW-025 12 V 2 A 24 W (จาก PWK-HAI handover) → H-015
- ค้น OUI 00-2A-2A ไม่พบเจ้าของ → F-007 = U
- สร้างเครื่องมือสำรวจ read-only + tests 19 รายการผ่าน
- ยังไม่มีการเชื่อมต่อเครื่องจริง ไม่มีการแก้ไขอุปกรณ์

## 2026-12-18 — อนุมัติ UART ฟังอย่างเดียว (A-001)
- เจ้าของโครงการอนุมัติการต่อ UART แบบ RX+GND เท่านั้น → บันทึกใน `docs/APPROVALS.md`
- เพิ่ม `tools/windows/Capture-UartLog.ps1`: เปิด COM port แบบรับอย่างเดียว (ไม่เรียก Write, DTR/RTS ปิด), บันทึก raw + text + SHA256SUMS ลง `evidence/`, เตือนเมื่อ baud น่าจะผิด
- `bootlog` เพิ่ม `printable_ratio` + คำเตือน; tests 20 รายการผ่าน
- ยังไม่มี boot log จากเครื่องจริง

## 2026-12-18 — วิเคราะห์ USB 2.0
- ผู้ใช้ยืนยันว่ามีพอร์ต USB 2.0 → H-013 บางส่วนเป็น C
- เพิ่ม `docs/USB_ANALYSIS.md`: บทบาท Host/Device, U-Boot, เส้นทางอัปเกรด L0–L5, การทดสอบ U-1..U-4, ข้อห้าม
- เสนอ A-002 (เสียบ USB stick เปล่าระหว่างบันทึก UART) รออนุมัติ

## 2026-12-18 — อนุมัติ A-002 (USB stick เปล่าระหว่างบันทึก UART)
- บันทึก A-002 ใน `docs/APPROVALS.md` พร้อมสิ่งที่ไม่ครอบคลุม
- `Capture-UartLog.ps1`: ปุ่ม I/R/M ใส่เครื่องหมายเวลาใน log + `marks.csv` (ฝั่ง PC เท่านั้น)
- `bootlog`: จับ usb hotplug/usb-storage/scsi/FAT-fs และสรุป `usb_role_hint`; tests 21 รายการผ่าน
- เพิ่มขั้นตอน U-2 และตารางอ่านผลใน `docs/USB_ANALYSIS.md` §6

## 2026-12-30 — วิเคราะห์อัลบั้มภาพบอร์ด
- เพิ่มโดเมน Google Photos ใน environment (ผู้ใช้อนุมัติ) และดาวน์โหลดภาพ 13 ภาพ (เก็บนอก git)
- อ่าน marking SoC `Hi3516 DRBCV300` → H-001 เป็น C; พบ PHY IP101GR
- ไม่พบชิป flash ด้านบน; ป้ายขั้ว I/O อ่านได้บางส่วน
- เพิ่ม `docs/BOARD_ANALYSIS.md` และ `docs/PWK_FIRMWARE_ROADMAP.md`
- ภาพด้านหลังบอร์ด: eMMC Samsung KLMAG1JETD-B041 16 GB, ฟุตพริ้นต์ SPI ว่าง, ชื่อบอร์ด HC909-SM-MAIN-REV1.0 → H-004 เป็น C; ปรับ BACKUP_RECOVERY_PLAN (Phase C-eMMC) และ roadmap
- 2026-12-30: บันทึก A-003 (อนุมัติหลักการแฟลชระยะไกล มีผลเมื่อผ่าน Gate); ตรวจช่องทางรีโมต: มีเพียง MacBook ที่ไม่ได้อยู่วง LAN ของเครื่อง → ยังเข้าถึงเครื่องไม่ได้
- 2026-12-30: เจ้าของโครงการเลือกใช้มินิพีซีขับจอและลำโพงเดิม → ADR-0004; งานถัดไปคือระบุรุ่นแผงจอเพื่อหาบอร์ดแปลง HDMI
