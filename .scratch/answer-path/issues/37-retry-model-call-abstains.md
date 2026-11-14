# 37: Chạy lại các câu abstain do lỗi model_call (endpoint offline)

**What to build:** Lượt chạy `train_shards run` trên shard 2 bị ngrok offline (`ERR_NGROK_3200`) giữa chừng. 1150 câu bị ghi `stage: model_call` rồi abstain. `answered_ids` chỉ thử lại stage trong `RETRY_STAGES`, mà trước đó tập này chỉ có `gold_build`, nên các câu này bị coi là đã trả lời và sẽ không chạy lại.

**Đã làm:** thêm `model_call` vào `RETRY_STAGES` trong `scripts/experiments/answer_path/public_shards.py`. `merge` cho lượt sau thắng nên đáp án mới sẽ thay abstain cũ.

**Chưa làm:** chạy lại shard 2 (1150 câu) và tiếp shard 1 (còn khoảng 1145 câu, dừng ở 355/1500).

**Status:** in progress

- [x] Xác nhận nguyên nhân: `model_call` 1150 dòng trong `shard2/result/attempt-20261114T080552Z`
- [x] Thêm `model_call` vào `RETRY_STAGES`
- [ ] Chạy lại shard 2
- [ ] Chạy tiếp shard 1 (cần URL endpoint)
- [ ] `merge` và `score`

## Comments

- 2026-11-14: Mở ticket trước khi sửa code, theo quy ước repo.
