# 21: Phát hiện luật rulebook đổi nghĩa mà vẫn giữ từ khoá

**What to build:** Luật nằm cứng trong SQL của `metrics.yaml`; ở runtime rulebook chỉ được kiểm bằng các cụm từ `expect` đã fold. Hai cách hỏng:

- lời văn đổi, nghĩa giữ nguyên → `rule_changed`, abstain oan;
- nghĩa đổi nhưng các cụm từ khoá vẫn còn → code áp **luật cũ** mà không báo (lỗi im lặng, có thể ra −1 hàng loạt trên private).

**Blocked by:** None

**Status:** needs-triage

- [ ] Liệt kê các luật mà một thay đổi nghĩa vẫn giữ được mọi cụm `expect` (ví dụ thêm "vẫn tính" / "không tính" ở chỗ khác trong dòng).
- [ ] Thêm cụm phủ định / cụm điều kiện vào `expect`, hoặc kiểm cả độ dài và cấu trúc dòng luật, để thay đổi nghĩa thường gặp chuyển thành `rule_changed` (abstain) thay vì im lặng.
- [ ] Test: dòng luật bị sửa nghĩa trong rulebook tổng hợp thì measure abstain.

## Comments

- 2026-11-13: ghi lại từ buổi rà hạn chế. Đã thấy một trường hợp liên quan: rulebook public test thiếu hẳn dòng cho `gia_nhap_binh_quan` và `gia_ban_ngay`, nên hai measure này luôn abstain trên public (`rule_missing`), đúng thiết kế.
