# AGENTS.md — กฎสำหรับผู้พัฒนา/AI ที่ทำงานต่อใน vision-os/

1. อ่านตามลำดับก่อนเริ่ม: `PROJECT_STATUS.md` → `docs/FACTS_REGISTER.md` → `docs/HANDOVER_BASELINE.md` → ADR ใน `docs/decisions/`
2. **ห้าม** แฟลช, อัปเกรด, factory reset, temperature-calibrate reset, `setenv/saveenv`, `sf erase/write`, kill process, แก้ startup, สร้าง/แก้บัญชี หรือเปลี่ยนค่าใด ๆ บนอุปกรณ์ จนกว่า Gate ใน `docs/BACKUP_RECOVERY_PLAN.md` ครบและเจ้าของโครงการอนุมัติเป็นลายลักษณ์อักษร
3. เครื่องมือใหม่ต้องเป็น read-only, ใช้ `common.check_target` และ `common.Evidence`, ไม่เดารหัสผ่าน และมี unit test ที่พิสูจน์ว่าไม่ทำสิ่งที่ห้าม
4. แยก C/H/U ทุกครั้ง: ข้อมูลจากเครื่องจริงเท่านั้นที่เลื่อนเป็น C พร้อมอ้างโฟลเดอร์ evidence; fixture ใน `tests/fixtures` เป็นข้อมูลสังเคราะห์ ห้ามอ้างเป็นหลักฐาน
5. repository เป็นสาธารณะ: ห้าม commit `evidence/`, `private/`, dump, รหัสผ่าน, Serial/Device ID เต็ม, ภาพใบหน้า
6. Python 3.9+ stdlib only (ให้รันบน Windows ได้โดยไม่ต้องติดตั้งแพ็กเกจ)
7. ทดสอบก่อน commit: `python -m unittest discover -s tests` (รันจาก `vision-os/`)
8. จบงานทุกครั้ง: อัปเดต `PROJECT_STATUS.md` และ `docs/PROGRESS_LOG.md`
