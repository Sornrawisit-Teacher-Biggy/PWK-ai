# แผนสำรองและกู้คืนระบบเดิม (Backup & Recovery Plan)

> หลักการ: **ไม่มีการเขียนลงอุปกรณ์จนกว่าจะผ่านทุก Gate และเจ้าของโครงการอนุมัติเป็นลายลักษณ์อักษร**
> การ "Keep current config unchanged" ในหน้า Advanced **ไม่ใช่การสำรอง firmware**

## Phase ภาพรวม

| Phase | งาน | เขียนลงอุปกรณ์? | ต้องอนุมัติ? | สถานะ |
|---|---|---|---|---|
| A | สำรวจแบบ read-only (Step 1–5): พอร์ต, Web UI, RTSP, ONVIF, boot log | ไม่ | ไม่ (เป็นงานที่สั่งไว้แล้ว) | **พร้อมรัน** |
| B | สำรองเชิงตรรกะผ่าน shell: อ่าน `/dev/mtdN` (หรือ `/dev/mmcblk0`) ส่งเข้า PC + hash | ไม่ (อ่านอย่างเดียว) แต่ต้องมี shell | **ใช่** | รอผล A |
| C | สำรองเชิงกายภาพ: อ่านชิป SPI ด้วยเครื่องโปรแกรม (CH341A/คลิป SOIC-8) | ไม่ (อ่าน) แต่มีความเสี่ยงทางไฟฟ้า | **ใช่** | ทางเลือก/สำรองซ้อน |
| D | พิสูจน์เส้นทางกู้คืน (recovery drill) โดยไม่แก้ flash | ไม่ | **ใช่** | รอ B/C |
| E | ทดลองแก้ไขใด ๆ (ติดตั้งโปรแกรม, เปลี่ยน startup, แฟลช) | **ใช่** | **ใช่ + ต้องผ่าน Gate ทั้งหมด** | ยังไม่เริ่ม |

## Phase B — สำรองผ่าน shell (เมื่อได้รับอนุญาต)

ก่อนเริ่ม: บันทึกผล `inventory.sh` (มี `/proc/mtd`, `/proc/partitions`, `df`) เพื่อรู้จำนวนและขนาด partition จริง

บน PC (Windows, โฟลเดอร์ `vision-os/tools`):
```bash
python -m pwkvos backup receive --port 9100 --out ../private/backup/mtd0_boot.bin --expect-from 192.168.1.18
```
บนอุปกรณ์ (ตัวอย่าง — ปรับชื่อ mtd ตาม `/proc/mtd` จริง; เครื่องต้องมี `nc` ใน busybox):
```sh
cat /dev/mtd0 | nc 192.168.1.50 9100
md5sum /dev/mtd0        # หรือ sha256sum ถ้ามี — คัดลอกผลจากหน้าจอเก็บไว้
```
ทำซ้ำทีละ partition (เปลี่ยนชื่อไฟล์ `--out` ทุกครั้ง; เครื่องมือปฏิเสธการเขียนทับ) แล้วตรวจ:
```bash
python -m pwkvos backup verify ../private/backup --device-hashes hashes.txt --proc-mtd proc_mtd.txt
python -m pwkvos backup manifest ../private/backup
python -m pwkvos fwscan ../private/backup/mtd0_boot.bin
```

ทางเลือกเมื่อไม่มี `nc`: `tftp -p` (ถ้ามี) หรือ ftp client ของ busybox; หรือคัดลอกลง USB/SD ถ้าเครื่องมี mount อยู่แล้ว (**ห้าม format/mount ใหม่โดยไม่อนุมัติ**)

ทางเลือกผ่าน U-Boot (ช้ามาก แต่ไม่ต้องมี Linux shell): `sf probe 0` → `sf read <ram> 0 <size>` → `md.b` dump ทาง serial — ทำได้ก็ต่อเมื่อขัดจังหวะ U-Boot ได้ และอนุมัติแล้ว; **ห้ามใช้ `sf erase/write`, `saveenv`, `setenv`**

> **อัปเดต 2026-12-30:** บอร์ดนี้ใช้ eMMC 16 GB (H-004 = C) ไม่ใช่ SPI → Phase C แบบคลิป SOIC-8 **ใช้ไม่ได้** ให้ใช้ Phase C-eMMC ด้านล่างแทน และใน Phase B ให้อ่าน `/proc/partitions` แล้วสำรอง `/dev/mmcblk0` (ทั้งก้อน) + `mmcblk0boot0/1` แทน `/dev/mtdN`

## Phase C-eMMC — สำรองระดับต่ำ (ไม่ผ่าน Linux เดิม)
1. ผ่าน U-Boot: `mmc dev 0` → `mmc read <ram> <blk> <cnt>` ทีละช่วง → ส่งออกทาง TFTP/USB (ต้องได้รับอนุมัติต่อ TX ของ UART; ห้ามใช้ `mmc write`/`saveenv`)
2. ISP (ทางสุดท้าย): ต่อ CMD/CLK/DAT0/VCCQ/GND ไปเครื่องอ่าน eMMC ขณะ SoC ถูกตรึงไว้ — ต้องหาจุดทดสอบก่อนและมีความเสี่ยงทางไฟฟ้า
3. ตรวจ hash ให้ตรงกันอย่างน้อย 2 รอบ

## Phase C — สำรองจากชิปโดยตรง (SPI NOR เท่านั้น — ไม่ตรงกับบอร์ดนี้)
- ใช้เมื่อ Phase B ทำไม่ได้ หรือเพื่อสำรองซ้อนอีกชั้น
- การหนีบคลิปขณะชิปอยู่บนบอร์ดอาจจ่ายไฟเข้า SoC ทั้งบอร์ด → อ่านไม่เสถียร/เสี่ยง; ทางที่ปลอดภัยกว่าคือให้ช่างถอดชิปออกมาอ่าน
- อ่าน **อย่างน้อย 3 ครั้ง** ให้ได้ hash ตรงกันทั้ง 3 ครั้ง ก่อนถือว่าสำเร็จ
- ใช้โปรแกรมอ่าน (flashrom/NeoProgrammer) โหมด **Read เท่านั้น**

## Phase D — Recovery drill (ต้องพิสูจน์ก่อน Phase E)
| เส้นทาง | สิ่งที่ต้องพิสูจน์โดยไม่เขียน flash | สถานะ |
|---|---|---|
| R1 Web updater เดิม | ไม่มีไฟล์ firmware ตรงรุ่น → ใช้เป็นเส้นทางกู้คืนไม่ได้ในตอนนี้ | ไม่พร้อม |
| R2 U-Boot console | เข้าถึง prompt ได้, มี `tftp`/`sf` (ดูจาก `help`) | ยังไม่ทดสอบ |
| R3 HiSilicon BootROM UART/USB burn (HiTool หรือ OpenIPC `burn`) | **H** — SoC ตระกูลนี้มี boot mode จาก ROM; ต้องยืนยันว่ารองรับ Hi3516DV300 และต้องรู้ค่า DDR/U-Boot ที่ถูกต้อง | ยังไม่ทดสอบ |
| R4 เขียนชิปกลับด้วย SPI programmer จาก dump Phase C | ต้องมี dump ที่ hash ตรงกัน 3 ครั้ง | ยังไม่ทดสอบ |

## Gate ก่อนอนุญาต Phase E (ต้องครบทุกข้อ)
1. [ ] FACTS: SoC, flash type/size, partition layout, kernel, libc ยืนยันแล้ว (C)
2. [ ] มี backup ทุก partition ครบขนาดตาม `/proc/mtd` และ hash ตรงกับที่อุปกรณ์คำนวณ
3. [ ] สำเนา backup อย่างน้อย 2 ที่ (PC + สื่อแยก) เข้ารหัส/จำกัดสิทธิ์ เพราะอาจมีข้อมูลใบหน้า/ล็อก
4. [ ] `fwscan` ของ backup แสดงโครงสร้างสมเหตุสมผล (uImage CRC ok, squashfs/jffs2 พบ)
5. [ ] พิสูจน์เส้นทางกู้คืนได้อย่างน้อย 1 ทาง (R2/R3/R4) **โดยไม่เขียน**
6. [ ] ค่าที่ไม่ซ้ำต่อเครื่อง (MAC, serial, calibration อุณหภูมิ) ระบุตำแหน่งใน dump ได้
7. [ ] เจ้าของโครงการอนุมัติแผนเปลี่ยนแปลงที่ระบุคำสั่งทุกบรรทัด + แผน rollback

## ข้อมูลส่วนบุคคลใน backup
เครื่องสแกนใบหน้าอาจเก็บ: ภาพใบหน้า, template ใบหน้า, ประวัติอุณหภูมิ, ล็อกเข้าออก ให้ถือว่า backup ทุกไฟล์เป็น **ข้อมูลอ่อนไหว**:
- เก็บใน `vision-os/private/` (ถูก `.gitignore`) — **ห้าม commit / ห้ามอัปโหลดขึ้น cloud สาธารณะ**
- เมื่อต้องการวิเคราะห์ให้ส่งเฉพาะผล `fwscan` (มีแต่โครงสร้าง/offset/สตริงระบบ)
- หากต้องลบข้อมูลใบหน้าเดิม ให้ทำตามนโยบายโรงเรียนและหลังสำรองตามที่ผู้บริหารเห็นชอบ
