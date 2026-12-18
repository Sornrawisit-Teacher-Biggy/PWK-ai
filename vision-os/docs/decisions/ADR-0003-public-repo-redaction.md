# ADR-0003: ปิดเลขประจำเครื่องและเก็บหลักฐานดิบนอก git
Status: accepted

Context: repository `pwk-ai` เป็นสาธารณะ เอกสารส่งมอบมี Serial, Device ID (อาจเป็น P2P ID) และ MAC เต็ม หลักฐานจากเครื่อง (HTML, boot log, dump) อาจมีข้อมูลส่วนบุคคลหรือรหัส

Decision: เอกสารใน git แสดงค่าแบบปิดบางส่วน ค่าเต็ม ภาพถ่าย และ backup อยู่ใน `private/`; ผลสำรวจอยู่ใน `evidence/` — ทั้งสองถูก `.gitignore` เครื่องมือ redact รหัสผ่านจากทุกไฟล์ที่บันทึก

Revisit: หากย้ายไป repository ส่วนตัว
