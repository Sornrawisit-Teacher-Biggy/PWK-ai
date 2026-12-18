# ADR-0001: สำรวจแบบ read-only ก่อนทุกการเปลี่ยนแปลง
Status: accepted (ตามคำสั่งเจ้าของโครงการ 18 ธ.ค. 2569)

Context: ยังไม่ทราบ OEM, flash, OS และไม่มีไฟล์ firmware ตรงรุ่นหรือเส้นทางกู้คืน เครื่องมีปุ่ม Upgrade/Factory Reset/Temperature Calibrate Reset ที่อาจทำให้เสียหายถาวร

Decision: เครื่องมือทั้งหมดใน `tools/pwkvos` ใช้เฉพาะ TCP connect, HTTP GET/HEAD, RTSP OPTIONS/DESCRIBE, ONVIF Get*, และการวิเคราะห์ไฟล์ออฟไลน์ เป้าหมายต้องเป็น IP ภายใน ไม่เดารหัสผ่าน หยุดส่งรหัสหลังล้มเหลวครั้งแรก กฎเหล่านี้บังคับในโค้ดและมี unit test

Tradeoffs: endpoint บางตัวที่จริง ๆ อ่านอย่างเดียวจะถูกข้าม (conservative) — แก้โดยให้ผู้ใช้ตรวจใน DevTools หรือใช้ `--try-readonly-cgi` เฉพาะ cmd=get*

Validation: `python -m unittest discover -s tests` (mock server ยืนยันว่าไม่เคยมี POST และไม่เรียก URL อันตราย)

Revisit: เมื่อผ่าน Gate ใน BACKUP_RECOVERY_PLAN และเจ้าของโครงการอนุมัติ Phase E
