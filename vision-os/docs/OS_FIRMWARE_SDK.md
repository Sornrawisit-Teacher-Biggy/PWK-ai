# การวิเคราะห์ OS, โครงสร้างเฟิร์มแวร์, SDK และ Driver

> เนื้อหาส่วน "สิ่งที่คาดว่าจะพบ" เป็น **สมมติฐาน (H)** จากลักษณะทั่วไปของแพลตฟอร์ม HiSilicon
> ใช้เป็นแผนที่ว่าจะต้องตรวจอะไร ไม่ใช่ข้อเท็จจริงของเครื่องนี้ — ผลจริงให้บันทึกใน FACTS_REGISTER

## 1. ลำดับการบูตที่คาดว่าจะพบ (H)
```
BootROM ใน SoC ──► U-Boot (partition แรกของ flash) ──► uImage kernel (Linux 4.9.x)
     │                     │                                  │
  (boot mode UART/USB)   bootargs: mem=, console=ttyAMA0,   rootfs (squashfs/jffs2/ext4)
                          mtdparts= / blkdevparts=            ├─ /etc/init.d/rcS → insmod MPP .ko
                                                              └─ แอปผู้ผลิต (face/temperature/web/RTSP)
```
สิ่งที่ต้องยืนยันจาก boot log/inventory:
| คำถาม | ดูจาก |
|---|---|
| SoC จริง | `hi3516dv300` ใน U-Boot/dmesg, `/proc/cpuinfo` Hardware, `/proc/device-tree/compatible` |
| RAM ที่ Linux ใช้ vs RAM ที่ MPP จองไว้ | `mem=` ใน cmdline (ส่วนที่เหลือคือ MMZ ของวิดีโอ), `MemTotal` |
| flash/partition | `mtdparts=`, `/proc/mtd`, `/proc/partitions` |
| rootfs อ่านอย่างเดียวหรือไม่ | `mount` (ro/rw), ชนิด squashfs = แก้ไม่ได้โดยไม่ rebuild |
| แอปหลักอยู่ที่ใดและเริ่มอย่างไร | `/etc/init.d/rcS`, `ps`, `/proc/<pid>/cmdline` |
| มี watchdog | dmesg `wdt`/`watchdog` — ถ้าฆ่าแอปหลัก เครื่องอาจรีบูต (**ห้าม kill process**) |

## 2. ABI / Toolchain (สำหรับเขียนโปรแกรม C/C++ ทดสอบในอนาคต)
ห้ามเลือก toolchain จากการเดา ให้ตรวจ:
1. `ls -la /lib/ld-*` → `ld-uClibc.so.0` = uClibc, `ld-linux-armhf.so.3` = glibc hard-float, `ld-musl-armhf.so.1` = musl
2. คัดลอก binary ตัวเล็ก (เช่น `/bin/busybox`) ออกมาหลังได้รับอนุญาต แล้ว `readelf -A -h` บน PC → ดู `Tag_ABI_VFP_args`, `Tag_CPU_name`
3. ค่าที่พบบ่อยในตระกูลนี้ (H): `arm-himix200-linux` (glibc) หรือ `arm-himix100-linux` (uClibc) จาก SDK Hi3516CV500 family — ต้องตรงกับ libc ของเครื่อง
4. โปรแกรมทดสอบแรก: static binary "hello" รันจาก `/tmp` (RAM) เท่านั้น ไม่แตะ flash / startup

## 3. SDK และ Driver (HiSilicon MPP) — สิ่งที่ต้องสำรวจ
| โมดูล | ใช้ทำ | ตรวจใน `/proc/umap/*` หรือ `/proc/modules` |
|---|---|---|
| VI / ISP / MIPI_RX | รับภาพจากเซนเซอร์ | `vi`, `isp`, `mipi_rx` → ความละเอียด, จำนวนเซนเซอร์ |
| VPSS / VENC | ย่อขนาด / เข้ารหัส H.264/H.265 | `vpss`, `venc` → stream ที่เปิดอยู่ |
| VO / HIFB / MIPI_TX | แสดงผลจอ LCD | `vo`, `hifb` → interface, ขนาดจอ, layer |
| AI / AO / ACODEC | ไมค์ / ลำโพง | `ai`, `ao`, `acodec` → sample rate, ช่อง |
| NNIE / IVE | AI accelerator / vision เบื้องต้น | `nnie`, `ive` → แอปเดิมใช้ตรวจใบหน้า |

ข้อจำกัดสำคัญ (H): MPP แต่ละอุปกรณ์มักถูกแอปผู้ผลิต "ถือครอง" อยู่ การเปิดซ้ำจากโปรแกรมใหม่อาจชนกันหรือทำให้แอปเดิมล่ม → งานบนบอร์ดต้องทำหลัง Gate ใน BACKUP_RECOVERY_PLAN และควรเริ่มจากการอ่านสถานะอย่างเดียว

แหล่ง SDK: ต้องได้จากผู้ผลิตบอร์ด/OEM หรือแหล่งที่มีสิทธิ์ใช้งาน; โครงการเปิด `OpenIPC/openhisilicon` มี driver ที่ศึกษาได้ — ตรวจ license และรุ่นก่อนใช้

## 4. วิเคราะห์ไฟล์ firmware/อัปเกรด (ออฟไลน์เท่านั้น)
เมื่อได้ไฟล์จากผู้ผลิต (`app.ifu`, `.bin`) หรือจาก backup:
```bash
python -m pwkvos fwscan path/to/file
```
ผลที่ได้: offset ของ uImage (พร้อมตรวจ CRC), squashfs (เวอร์ชัน/การบีบอัด), gzip/xz/lzma, ELF, DTB, กราฟ entropy (ส่วนที่เข้ารหัสจะมี entropy ≈ 8.0 ทั้งก้อน), สตริงรุ่น/เวอร์ชัน/mtdparts
การตัดสินใจ:
- ถ้าไฟล์อัปเกรดมีแค่ "app" (ไม่มี U-Boot/kernel) → updater อาจเขียนเฉพาะ partition แอป (H)
- ถ้า entropy สูงทั้งไฟล์และไม่พบ signature → ไฟล์ถูกเข้ารหัส/เซ็น → **ไม่ใช้สร้าง custom firmware**
- เทียบสตริง `IPA-…`, `V1.04.00-…`, ชื่อเซนเซอร์ กับเครื่องจริง ก่อนพิจารณาไฟล์ใด ๆ ว่าตรงรุ่น

## 5. OpenIPC
- OpenIPC มีหน้าสำหรับ Hi3516DV300 แต่ firmware OpenIPC ออกแบบสำหรับ "กล้อง IP" — ไม่รับประกันว่ารองรับจอ LCD, ไมค์/ลำโพง, relay, เซนเซอร์อุณหภูมิของเครื่องนี้
- **ห้ามแฟลช** จนกว่าจะผ่าน Gate ทั้งหมด (handover §10) — ใช้ OpenIPC เป็นแหล่งศึกษา driver/โครงสร้างเท่านั้นในตอนนี้
