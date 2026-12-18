> สำเนาเอกสารส่งมอบต้นฉบับ (baseline) — ไม่แก้เนื้อหา ยกเว้นปิดเลขประจำเครื่องบางส่วน เพราะ repository นี้เป็นสาธารณะ ค่าเต็มเก็บที่ `private/` (ไม่ถูก commit)

# PWK Vision OS — Project Handover

วันที่จัดทำ: 18 ธันวาคม 2569 | สถานะ: สำรวจฮาร์ดแวร์และเฟิร์มแวร์เดิม (ยังไม่ได้แฟลช)

## 1. เป้าหมาย
ดัดแปลงเครื่องสแกนใบหน้าและวัดอุณหภูมิเดิมเป็น PWK AI Smart Assistant สำหรับโรงเรียนประสาทวิทยาคาร โดยพยายามรักษากล้อง จอ LCD ไมโครโฟน ลำโพง และ LAN เดิม ใช้ AI Server ภายนอกสำหรับงานหนัก ตรวจจับใบหน้าและการขยับปาก รับเสียงภาษาไทย ตอบคำถามจากฐานข้อมูลโรงเรียน และแสดงอวตารพร้อมเสียงตอบกลับ โดยไม่จำเป็นต้องระบุตัวบุคคลหรือบันทึกข้อมูลชีวมิติ

## 2. ข้อมูลยืนยันจากหน้าจอและ Web Management
| รายการ | ค่า |
|---|---|
| Product info | IPA-D1B2A8A series |
| Firmware | V1.04.00-200608 |
| SerialNum | 071D••••568D (ปิดบางส่วน — repo สาธารณะ) |
| Device ID | 0420•••••128 (ปิดบางส่วน — อาจเป็น P2P ID) |
| MAC | 00-2A-2A-••-••-•• (OUI 00-2A-2A คงไว้เพื่อระบุผู้ผลิต) |
| IP | 192.168.1.18 |
| Subnet | 255.255.255.0 |
| Gateway | 192.168.1.1 |
| Time zone | GMT+07:00 |
| NTP | 192.168.1.100 |
| Alarm server 1–3 | 0.0.0.0 ทั้งหมด |
| Web UI | Megapixel IP Camera |
| หน้าจอเครื่อง | Forehead Area, ภาพกล้องสด, ID, Ver, IP |

เครื่องเปิดติดและเข้าหน้าจัดการผ่าน LAN ได้แล้ว รหัส 200608 อาจเป็นวันที่ build 8 มิ.ย. 2020 แต่ยังไม่ยืนยันผู้ผลิต

## 3. ฮาร์ดแวร์จากภาพถ่าย
| ส่วนประกอบ | ข้อมูลจากภาพ / ข้อจำกัด |
|---|---|
| Mainboard | PCB สีดำ มี SoC BGA, RAM 2 ตัว, Ethernet, USB, LCD, Audio, Relay; ยังไม่พบรหัสรุ่น PCB หลักที่ชัดเจน |
| SoC | HiSilicon Hi3516DV300 ตามการอ่านภาพก่อนหน้า (ควรยืนยันด้วย boot log หรือ /proc/cpuinfo) |
| RAM | Micron 2 ตัว มี marking 9VE72 / D9PXW / QP38 ตามภาพ; ยังไม่ยืนยันความจุหรือชนิด DDR |
| Ethernet magnetics | PPT PM44-11BP, marking 20120 |
| Relay | NEXEM JAPAN UD2-4.5NU, marking 4A1944F; มีป้าย COM / NO บน PCB |
| บอร์ดกล้อง/เซนเซอร์ | รหัสที่อ่านได้ใกล้เคียง HC909-SM-S327-REV1.0 850E (ควรถ่ายยืนยันอักษรอีกครั้ง) |
| Marking PCB ย่อย | RoHS, KCD, E498693, KM-003, 94V-0, 2014; เป็น marking บอร์ด/การผลิต ไม่ใช่รุ่น CPU |
| จุดวัดไฟบอร์ดย่อย | 1V2, 1V8, 2V9 ตาม silkscreen |
| สายแพ | FFC เชื่อมบอร์ดย่อยกับบอร์ดหลัก มีเลขกำกับ 20/40 บน PCB; ต้องนับขาและวัด pitch ก่อนซื้อสาย |
| จอ | LCD ต่อสายแพสีน้ำตาล; ความละเอียดจอและรุ่น panel ยังไม่ทราบ (1080p เป็นความละเอียดวิดีโอ ไม่ใช่จอ) |
| Touch | ตำแหน่ง CTP บน PCB ดูเหมือนไม่ได้ติดตั้งคอนเนกเตอร์; ยังไม่ยืนยันว่าจอสัมผัสได้ |
| กล้อง/ด้านหน้า | มีช่องเลนส์/เซนเซอร์หลายตำแหน่งและแผ่นไฟสี่เหลี่ยมสองจุด; ยังไม่ทราบรุ่นเซนเซอร์หรือชนิด IR |
| Audio | SPK_L, SPK_R, MIC บน PCB; มีลำโพงภายใน |
| USB | ป้าย USB และ G, DM, DP, V; มีสาย USB ออกภายนอกตามที่ผู้ใช้แจ้ง; ยังไม่ทราบ Host/Device และแรงดันจริง |
| Power | ป้าย 12V / GND บน Mainboard; ยังไม่ทราบกระแสที่ต้องการ |
| Debug | แพด T/R/G ใกล้ MIC และ CPU มีแนวโน้มเป็น UART แต่ต้องตรวจสอบ pinout และระดับ logic |
| สายภายนอก | RJ45 แบบกันน้ำ, terminal block สีเขียว มี marking คล้าย WG, G, 12V, D1; ต้องตรวจสอบสายจริงก่อนจ่ายไฟ |
| ตัวถัง | โลหะพร้อมขาตั้งและสายผ่านแกนยึด |
| Flash storage | ยังไม่ทราบรุ่น/ชนิด/ขนาด ต้องตรวจด้านหลัง PCB หรืออ่านระบบ |

### สเปก SoC เบื้องต้น (ไม่ใช่ผลตรวจเครื่องจริง)
หากเป็น Hi3516DV300 จริง: ARM Cortex-A7 dual-core 32-bit, ความถี่ประมาณ 900 MHz, NNIE accelerator ระดับประมาณ 1 TOPS, ระบบประมวลผลภาพและเข้ารหัสวิดีโอ H.264/H.265, Ethernet และ USB 2.0 ตามข้อมูลแพลตฟอร์มที่เคยศึกษา ต้องตรวจ datasheet และ SDK revision ก่อนใช้เป็นข้อกำหนดการพัฒนา ความจุ RAM จริงและ OS ยังไม่ทราบ

## 4. ค่าวิดีโอจากหน้า System
| Parameter | ค่า |
|---|---|
| Brightness | 150 |
| Contrast | 128 |
| Saturation | 128 |
| Sharpness | 128 |
| Main stream | 1920×1080, 25 FPS, VBR upper limit 3072 Kbps, I/P rate 50 |
| Sub stream | 640×480, 25 FPS, VBR upper limit 512 Kbps, I/P rate 50 |
| MJPEG | 1280×720, 1 FPS |

ยังไม่ยืนยัน codec, RTSP URL, audio codec, การส่งเสียงกลับ หรือการใช้งานกล้องแต่ละตัว

## 5. เมนูเว็บที่พบ
Browse; Setting; System (System / Time / Advanced); Network; Camera; Video&Audio; Manage Users; Log; Face Detection.

หน้า Advanced ยืนยันว่ามี Firmware upgrade (เลือกไฟล์ + Submit), Keep current config unchanged (ติ๊กไว้), Factory settings + Keep current IP unchanged (ติ๊กไว้), Temperature Calibrate Reset, Reboot และ Auto Maintenance (Enable ไม่ได้ติ๊ก, Sun., 03:00:00).

การรักษาค่า config ไม่ใช่การสำรอง firmware และยังไม่ยืนยันว่า updater รองรับ custom firmware หรืออัปเดต partition ใด

## 6. การเชื่อมต่อที่ทำสำเร็จ
Windows Ethernet เดิมได้ APIPA 169.254.203.212 / 255.255.0.0 เนื่องจากไม่มี DHCP; แนะนำตั้ง Static IP 192.168.1.50 / 255.255.255.0, gateway และ DNS ว่าง สำหรับสาย LAN ตรง แล้วเข้า http://192.168.1.18 ซึ่งผู้ใช้ยืนยันว่าเข้าเว็บได้แล้ว ยังไม่มีผล ping หรือ port scan ที่ส่งกลับมา

## 7. แหล่งอ้างอิงสำหรับศึกษาต่อ (ยังไม่ยืนยันไฟล์ตรงรุ่น)
- Foscam FFT-02 manual: https://www.foscam.com/Uploads/usermanual/2020-08-05/User%20Manual%20for%20FFT-02%20V1.1_Enghish.pdf
- LevelOne FCS-7702 manual: https://download.level1.info/Project/Manual/FCS-7702%20Manual.pdf
- LevelOne firmware repository: https://download.level1.info/firmware/
- Foscam downloads: https://www.foscam.com/downloads/index.html
- OpenIPC: https://openipc.org/cameras/vendors/hisilicon/socs/hi3516dv300
- https://github.com/OpenIPC/firmware/releases
- https://github.com/OpenIPC/openhisilicon
- https://github.com/openhisilicon/HIVIEW
- https://github.com/openhisilicon/PRODUCT/blob/master/hi3516dv300-som-en.md

การค้นหาก่อนหน้าพบคู่มือที่ใช้ Product ID เดียวกันและ version V1.04.00-200628 รวมถึงแนวทาง app.ifu ผ่านเว็บ และ .bin ผ่าน IPWizardIII แต่ยังไม่มีไฟล์ที่ยืนยันว่าตรงกับ PCB เครื่องนี้ ไม่ยืนยันว่า Foscam หรือ LevelOne เป็นผู้ผลิตเครื่องจริง และยังไม่ได้ตรวจลิงก์ซ้ำในการจัดทำไฟล์นี้

## 8. ขั้นตอนต่อไปสำหรับ Codex
1. ใช้เครือข่ายทดลองแยกจากระบบโรงเรียน ตรวจพอร์ต TCP 21,22,23,80,90,443,554,8000,8080,8899,34567 แบบไม่แก้ไขข้อมูล
2. เก็บภาพเมนู Network, Video&Audio, Face Detection และอ่าน HTML/JS ของหน้า Advanced ผ่าน DevTools โดยไม่กด Submit
3. ตรวจรุ่น Flash ด้านหลังบอร์ด และ UART T/R/G ด้วยมัลติมิเตอร์/logic analyzer ก่อนต่อ USB-TTL; อ่าน boot log โดยต่อเฉพาะ GND และ RX ของอะแดปเตอร์ไป TX ที่ยืนยันแล้ว ไม่ต่อ VCC; 115200 8N1 เป็นค่าเริ่มต้นทดลองเท่านั้น
4. หากมี shell ที่ได้รับอนุญาต ให้อ่าน uname -a, /proc/cpuinfo, /proc/meminfo, /proc/mtd, /proc/cmdline, /proc/partitions, df -h, mount, ps และ ls /dev เพื่อระบุ OS/ABI/partition/driver
5. สำรอง firmware, bootloader, kernel, rootfs, config และข้อมูล calibration ตามชนิด storage จริง ตรวจ hash และเตรียม recovery ที่ทดสอบได้ก่อนเขียน Flash; ปกป้องข้อมูลส่วนบุคคลใน backup
6. ตรวจ SDK, toolchain, libc และ driver แล้วทดลองโปรแกรม C/C++ แบบไม่แก้ startup หรือ flash ก่อน
7. ทดสอบ RTSP/SDK/API เดิมเพื่อดึงภาพและเสียง; ตรวจความสามารถส่งเสียงกลับและแสดงผล LCD โดยไม่ทำลายระบบเดิม
8. เลือกสถาปัตยกรรมและพัฒนาเป็นระยะ พร้อม rollback

## 9. สถาปัตยกรรมเสนอ
```mermaid
flowchart LR
  A[Original Vision Terminal] <-->|LAN: protocol to verify| B[PC or Raspberry Pi 5]
  B --> C[Face and lip detection / VAD]
  C --> D[Speech to Text]
  D --> E[LLM + School knowledge]
  E --> F[Text to Speech + Avatar]
  F --> B
```

ให้ AI Server ทำ STT, LLM, TTS, avatar rendering; บอร์ดเดิมทำ capture/display/audio เท่าที่ driver อนุญาต หากจอเดิมไม่รองรับการแสดงผลที่ต้องการ ให้พิจารณา controller หรือ SBC แยกหลังทราบรุ่น panel. ใช้ C/C++ สำหรับ embedded, Python สำหรับ AI Server; ไม่สันนิษฐานว่าเป็น Android หรือรองรับ ADB

## 10. ข้อกำหนดด้านความปลอดภัยและเกณฑ์สำเร็จ
- ห้ามแฟลช OpenIPC หรือ firmware ข้ามรุ่นจนกว่าจะยืนยัน hardware revision, sensor, LCD, flash layout และ recovery
- ห้าม Factory Reset หรือ Temperature Calibrate Reset โดยไม่จำเป็น
- ติด heatsink กลับก่อนทดสอบต่อเนื่อง; ไม่จ่ายไฟเข้าพอร์ตที่ยังไม่ทราบ pinout
- ไม่เปิดบริการจัดการอุปกรณ์ออกอินเทอร์เน็ตโดยตรง
- ตรวจจับการมีบุคคลและการพูดโดยไม่ต้องเก็บใบหน้าหรือเสียงถาวร; ใช้ข้อมูลโรงเรียนที่ได้รับอนุญาต
- เกณฑ์สำเร็จระยะแรก: อ่านข้อมูลระบบและดึงภาพได้โดยเครื่องเดิมยังทำงานครบ; ระยะถัดไป: สำรองและกู้คืนได้; ระยะสุดท้าย: สนทนาภาษาไทยและแสดงอวตารได้เสถียร

## 11. สถานะส่งต่องาน
ยืนยันแล้ว: เครื่องเปิดติด, จอและภาพกล้องทำงาน, LAN/Web UI เข้าได้, มีเมนูอัปเกรด, Product ID และ firmware version ทราบแล้ว.
ยังไม่ยืนยัน: ผู้ผลิต OEM, CPU จากระบบจริง, RAM, flash, OS, port scan, RTSP, USB mode, UART voltage, SDK ที่ตรงรุ่น, firmware ที่ดาวน์โหลดได้และ recovery.

คำสั่งเริ่มต้นสำหรับ Codex: ใช้เอกสารนี้เป็น baseline ของโครงการ PWK Vision OS แยกข้อมูลยืนยันออกจากสมมติฐาน เริ่มจากการสำรวจแบบ read-only และรายงานผลก่อนเปลี่ยนแปลงอุปกรณ์จริง ห้ามแฟลชหรือรีเซ็ตจนกว่าผู้ใช้อนุมัติและมีแผนกู้คืนที่ตรวจสอบแล้ว
