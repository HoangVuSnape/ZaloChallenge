# 16: eval_train và quyết định bật mặc định

**Blocked by:** 11, 13, 14

**Status:** ready-for-human

**What to build:**

Chạy `eval_train` (model thật, GPU) trên cùng split theo shop: (a) `--normalize off --k 1 --no-type-hint`; (b) `--normalize full --k 2` có type hint; nếu kịp thêm (c) `--normalize dict --k 1`.

- [ ] So điểm (đúng − sai), số câu sai, số câu bỏ trống, giây/câu; driver xem 20 câu viết lại mẫu.
- [ ] Bật trong `predict.sh` (`--normalize full --k 2`) chỉ khi (b) tăng điểm so với (a) và giây/câu × 500 câu vẫn trong 6 giờ; không thì giữ `off`, ghi lý do.
- [ ] Ghi kết quả vào ticket và một dòng vào Decisions so far của map.
