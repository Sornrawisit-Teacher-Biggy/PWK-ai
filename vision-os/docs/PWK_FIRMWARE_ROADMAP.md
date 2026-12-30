# แผนอัปโหลดโปรแกรม "เวอร์ชัน PWK" เข้าเครื่อง

> อ้างอิงฮาร์ดแวร์ที่ยืนยันแล้ว: Hi3516DV300 + Ethernet PHY IP101GR (`docs/BOARD_ANALYSIS.md`)
> **ทุกขั้นที่เขียนลง flash ต้องผ่าน Gate ใน `BACKUP_RECOVERY_PLAN.md` และได้รับอนุมัติแยก** — เอกสารนี้เป็นแผน ยังไม่ได้ทำ

## 1. ช่องทางเข้าถึงที่มีบนบอร์ดนี้

| ช่องทาง | ใช้ทำอะไร | หลักฐาน | ความเสี่ยง |
|---|---|---|---|
| **UART (T/R/G)** | ดู boot log, เข้า U-Boot/shell, โหมดเบิร์นของ BootROM | แพดมีป้ายชัด | ต่ำ (ฟังอย่างเดียว) → สูงขึ้นเมื่อส่งคำสั่ง |
| **Ethernet (IP101GR)** | Web updater เดิม, RTSP, TFTP จาก U-Boot, ส่งไฟล์ใน Linux | PHY มาตรฐาน | ต่ำ (อ่าน) / สูง (เขียน) |
| **USB 2.0** | แฟลชไดรฟ์ (ถ้าเป็น Host), gadget (ถ้าเป็น Device) | ป้าย G/DM/DP/V | รอผลทดสอบ U-1/U-2 |
| **eMMC 16 GB** (Samsung KLMAG1JETD) | ที่เก็บ OS ทั้งหมด; มีพื้นที่ว่างพอวาง PWK แบบพาร์ทิชันแยก | ภาพด้านหลัง (C) | ไม่มีคลิป SPI; อ่านระดับต่ำได้ทาง U-Boot หรือ ISP |

## 2. รูปแบบ "PWK Vision OS" ที่เสนอ

```
┌──────────────────────── Hi3516DV300 (บนเครื่อง) ────────────────────────┐
│ Linux 4.9 + HiSilicon MPP driver (VI/ISP, VPSS, VENC, VO/HIFB, AI/AO, NNIE)│
│                                                                          │
│ pwk-vision-agent (C/C++)                                                 │
│  ├─ capture  : เซนเซอร์ → VPSS → ตรวจใบหน้า/ปากด้วย NNIE (ไม่เก็บภาพ)          │
│  ├─ audio-in : ไมค์ → PCM 16 kHz → ส่งไป AI Server เมื่ออยู่ใน session         │
│  ├─ stream   : H.264 sub stream (เลือกได้) ไป AI Server ผ่าน LAN               │
│  ├─ display  : รับเฟรมอวตาร/UI จาก server → VO/HIFB บนจอ LCD เดิม             │
│  ├─ audio-out: รับเสียง TTS → ลำโพง                                         │
│  └─ io       : รีเลย์/Wiegand (ปิดไว้เป็นค่าเริ่มต้น)                            │
└──────────────────────────────────────────────────────────────────────────┘
                 ▲ WebSocket/RTP บน LAN (ไม่ออกอินเทอร์เน็ตโดยตรง)
┌───────────── AI Server (PC/Pi 5: PWK-HAI) ─────────────┐
│ STT → LLM + ฐานความรู้โรงเรียน → TTS → เรนเดอร์อวตาร       │
└────────────────────────────────────────────────────────┘
```

## 3. เส้นทางติดตั้ง เรียงตามความเสี่ยง

| ขั้น | วิธี | เขียน flash? | เงื่อนไข |
|---|---|---|---|
| P0 | ใช้ firmware เดิมเป็นกล้อง IP ให้ PWK-HAI (RTSP) | ไม่ | ผล Step 3 |
| P1 | รัน `pwk-vision-agent` จาก RAM/USB ผ่าน shell บน OS เดิม (ปิดแอปเดิมไม่ได้ → ใช้เฉพาะส่วนที่ไม่ชน) | ไม่ | มี shell + toolchain ตรง libc + อนุมัติ |
| P2 | บูต kernel+rootfs ของ PWK เข้า RAM ผ่าน U-Boot `tftpboot` (Ethernet) แล้ว `bootm` — flash เดิมไม่ถูกแตะ | ไม่ | หยุด U-Boot ได้ (ต้องอนุมัติการต่อ TX) + backup ครบ |
| P3 | เขียน rootfs/app ของ PWK ลง**พื้นที่ว่างของ eMMC** (dual-boot) โดยไม่แตะพาร์ทิชันเดิม, เก็บ U-Boot และค่า calibration เดิม | ใช่ (บางส่วน) | Gate 7 ข้อ + พิสูจน์ recovery |
| P4 | เขียน image PWK ทั้งชุด | ใช่ (ทั้งหมด) | Gate + recovery อย่างน้อย 2 ทาง |

**P2 คือหัวใจของการพัฒนา:** ทดสอบ OS ของ PWK ได้ไม่จำกัดครั้ง รีบูตแล้วเครื่องกลับเป็นระบบเดิมเสมอ

## 4. ส่วนประกอบซอฟต์แวร์ที่ต้องเตรียม

| ส่วน | แหล่ง | ข้อควรระวัง |
|---|---|---|
| Toolchain | ตรงกับ libc ของเครื่อง (ดู `OS_FIRMWARE_SDK.md` §2) หรือ toolchain ของ OpenIPC สำหรับ hi3516dv300 | ห้ามเดา ABI |
| Kernel + MPP driver | OpenIPC (`openhisilicon`) หรือ SDK ของ HiSilicon ที่มีสิทธิ์ใช้ | ตรวจ license |
| Sensor driver | ระบุรุ่นเซนเซอร์จาก boot log / `/proc/umap/vi` ก่อน | เซนเซอร์ผิด = ไม่มีภาพ |
| LCD init sequence | ดึงจาก firmware เดิม (backup) — คำสั่งเริ่มต้นจอ MIPI-DSI/RGB | **ทำไม่ได้จนกว่าจะมี backup**; ผิดลำดับ = จอดำ |
| Audio codec | ACODEC ภายใน SoC (H) | ตรวจขา SPK_L/R/MIC |
| ค่าเฉพาะเครื่อง | MAC, serial, calibration อุณหภูมิ | ต้องคงไว้ |

## 5. ลำดับงานถัดไป (ทำได้ทันทีโดยไม่เสี่ยง)
1. ~~ระบุชิป flash~~ → eMMC 16 GB (เสร็จ)
2. บันทึก boot log (A-001) → ยืนยัน U-Boot, kernel, partition, เซนเซอร์, จอ
3. ทดสอบ USB (A-002)
4. ตั้ง build environment ฝั่ง PC: toolchain + โปรแกรม "hello" ARMv7 (ทำใน repo ได้เลย ไม่แตะเครื่อง)
5. ร่าง `pwk-vision-agent` ฝั่ง AI Server (โปรโตคอล WebSocket) และตัวจำลองบน PC เพื่อทดสอบก่อนมีบอร์ด
6. เมื่อได้ boot log และ backup → ขออนุมัติ P2 (ต่อ TX ของ UART เพื่อหยุด U-Boot)
