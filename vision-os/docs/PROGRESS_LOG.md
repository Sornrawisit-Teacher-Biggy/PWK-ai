# Progress Log

## 2026-12-18 — เริ่มโครงการ vision-os
- อ่าน `PWK_Vision_OS_Project_Handover.md` ทุกหัวข้อ และ `PWK_HAI_CODEX_HANDOFF.md` (ส่วนที่เกี่ยวกับเครื่องสแกน §3.2, สถาปัตยกรรม, ความเป็นส่วนตัว)
- เทียบภาพหน้าจอ 3 ภาพกับ handover: ค่าหน้า System และเมนู Advanced ตรงกันทุกข้อ → สถานะ C
- พบว่า repo `pwk-ai` เป็นสาธารณะ → ปิด Serial/Device ID/MAC บางส่วน (ADR-0003); ค่าเต็มเก็บใน `private/`
- เพิ่มข้อมูลไขว้: adapter SW-025 12 V 2 A 24 W (จาก PWK-HAI handover) → H-015
- ค้น OUI 00-2A-2A ไม่พบเจ้าของ → F-007 = U
- สร้างเครื่องมือสำรวจ read-only + tests 19 รายการผ่าน
- ยังไม่มีการเชื่อมต่อเครื่องจริง ไม่มีการแก้ไขอุปกรณ์
