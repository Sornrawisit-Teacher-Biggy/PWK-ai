# ADR-0002: ใช้เครื่องเดิมเป็น network camera (เส้นทาง A) ก่อน
Status: proposed — รอผล Step 3/4 และการอนุมัติ

Context: PWK-HAI 0.2.1 ทำงานบน Windows แล้ว (ตัวติดตั้งใน repo) เครื่องเดิมมี stream 1080p/480p/MJPEG (ยืนยันจากหน้า System) แต่ยังไม่รู้ RTSP URL, codec และเสียง

Options: A) ดึง stream เข้า PC ไม่แก้เครื่อง; B) โปรแกรมเสริมบน OS เดิมเพื่อใช้ LCD/ลำโพง; C) เปลี่ยน controller เป็น Pi 5/mini PC

Decision (เสนอ): ทำ A เป็นระยะแรก ศึกษา B/C จากผล inventory และการตรวจจอ

Tradeoffs: A ยังไม่ได้ใช้จอ/ลำโพงของเครื่องเดิม ต้องมีจอ/ลำโพงฝั่ง PC ชั่วคราว

Validation: ได้ SDP + ffprobe ของ sub stream, ทดสอบ latency ภาพไป PWK-HAI ≤ 500 ms (เป้าหมาย ยังไม่วัด)

Revisit: เมื่อรู้ interface จอ (H-010) และผล Phase D
