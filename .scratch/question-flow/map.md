# Wayfinder map: Luồng chuẩn hoá câu hỏi cho bản nộp 16/11

## Destination

Một bộ ticket triển khai (implementation tickets) đủ rõ để code ngay trên `tuan/preprocessing` luồng MVP: **từ điển viết tắt → LLM viết lại câu có guard → (handoff runtime) gợi ý kiểu đáp án trước prompt, k = 2 đọc câu viết lại + câu gốc, vòng bổ sung ngữ cảnh đã có**. Map xong khi không còn quyết định nào chặn việc viết code, kể cả phần bàn giao cho team nối vào runtime.

## Notes

- Domain: DataMate (Zalo AI Challenge 2026). Đọc `AGENTS.md` theo thứ tự bắt buộc; tài liệu official thắng tài liệu team.
- Skill mỗi phiên: `grilling` + `domain-modeling`; `prototype` cho ticket prototype.
- Tracker: local markdown (thư mục này), một nhánh `tuan/preprocessing`, không tạo nhánh khác.
- Quyết định khi lập map (2026-11-14, với driver):
  - **Phạm vi MVP kịp nộp 16/11.** Bản đầy đủ của spec Phase 1 (biến thể đảo ngược được, Telex/VNI, refine theo search evidence) để sau hạn nộp.
  - **Code chỉ trên `tuan/preprocessing`.** Nhánh `feature/integrate-datamate-preprocessing` đã merge vào đây (commit 2d8f0c5), nên runtime và `query/*` sửa trực tiếp. Package `src/datamate/question_preprocessing/` chỉ import `contracts` và `values`.
  - **k = 2:** lượt 0 đọc câu viết lại, lượt 1 đọc câu gốc, rồi bỏ phiếu bằng cơ chế `normalized_question` đã có trong `answer_question`.
  - **LLM viết lại mọi câu, gom theo cửa hàng** trong một lượt `generate_many` trước khi trả lời. Dùng chính LLM của image (không thêm model: Qwen3-14B đã chiếm 14,8B / 15B).
  - **Gợi ý kiểu đáp án do code (regex `expected_answer_type`), không gọi thêm LLM.** Cùng hàm dùng trước prompt (gợi ý) và sau khi chạy (kiểm trong vòng bổ sung ngữ cảnh, ticket answer-path 25).
  - Kế thừa từ map Phase 1: giữ câu gốc; từ điển chỉ từ train + biến thể tự sinh đã kiểm, không mine public test, ViSoLex chưa được duyệt; từ nhiều nghĩa không tự thay (ticket Phase 1 #09).
- Sơ đồ luồng: [docs/diagrams/datamate_so_do_he_thong.html](../../docs/diagrams/datamate_so_do_he_thong.html), tab 01 và 02 (các ô nhãn "kế hoạch").

## Decisions so far

<!-- one line per closed ticket -->

- [Đào ứng viên từ điển từ cặp câu train](issues/01-dao-ung-vien-tu-dien-tu-train.md): gộp vào ticket triển khai 10.
- [Từ điển MVP nhận mục nào, theo luật gì](issues/02-tu-dien-mvp-nhan-muc-nao.md): token một nghĩa (≥ 3 lần, ≥ 2 cửa hàng, ≥ 90%), không chứa số, driver duyệt.
- [Guard và giao diện của package chuẩn hoá câu hỏi](issues/03-guard-va-giao-dien-package.md): package thuần; giữ token có số, tên đã khớp, độ dài; vi phạm thì dùng câu sau từ điển.
- [Prototype prompt viết lại câu](issues/04-prototype-prompt-viet-lai.md): gộp vào ticket triển khai 12, driver xem mẫu ở ticket 16.
- [Gợi ý kiểu đáp án trước prompt](issues/05-goi-y-kieu-dap-an-truoc-prompt.md): một dòng gợi ý, không thu hẹp enum, regex đọc câu gốc.
- [Bàn giao nối luồng vào runtime](issues/06-ban-giao-noi-runtime.md): không còn bàn giao sau merge; cờ `--normalize`, batch mỗi cửa hàng, k = 2 khi bật.
- [Đo luồng trước khi bật mặc định](issues/07-do-luong-truoc-khi-bat-mac-dinh.md): đo offline, bật chỉ khi `eval_train` tăng điểm.
- [Viết ticket triển khai](issues/08-viet-ticket-trien-khai.md): ticket 09–16 bên dưới.

## Implementation tickets (làm theo thứ tự)

| # | Ticket | Chờ | Ai |
|---|---|---|---|
| 09 | [Package chuẩn hoá câu hỏi và áp dụng từ điển](issues/09-package-va-ap-dung-tu-dien.md) | — | agent |
| 10 | [Đào ứng viên từ điển từ cặp câu train](issues/10-dao-ung-vien-tu-dien.md) | — | agent |
| 14 | [Gợi ý kiểu đáp án trong prompt](issues/14-goi-y-kieu-dap-an.md) | — | agent |
| 12 | [Prompt viết lại câu và guard](issues/12-prompt-viet-lai-va-guard.md) | 09 | agent |
| 11 | [Driver duyệt từ điển](issues/11-duyet-tu-dien.md) | 09, 10 | bạn |
| 13 | [Nối luồng chuẩn hoá vào runtime](issues/13-noi-runtime.md) | 09, 12 | agent |
| 15 | [Đo offline từ điển và guard](issues/15-do-offline.md) | 11, 12 | agent |
| 16 | [eval_train và quyết định bật mặc định](issues/16-eval-train-va-bat-mac-dinh.md) | 11, 13, 14 | bạn (GPU) |

## Not yet specified

- Có nên đưa thêm tín hiệu "câu viết lại khác câu gốc" (hay số chỗ sửa) cho calibrator không; phụ thuộc kết quả đo của [Đo luồng trước khi bật mặc định](issues/07-do-luong-truoc-khi-bat-mac-dinh.md).
- Thời gian thật của lượt viết lại trên GPU chấm (giây/câu) và việc có cần tắt viết lại khi gần hết giờ hay không; chỉ rõ được khi có số từ ticket đo.

## Out of scope

- Biến thể Telex/VNI, refine câu hỏi theo search evidence, contract search evidence với nhóm khác ([phase1-implementation 11](../phase1-implementation/issues/11-prepare-question-variants.md), [12](../phase1-implementation/issues/12-refine-questions-from-search-evidence.md), [18](../phase1-implementation/issues/18-agree-search-evidence-contract.md)): bản đầy đủ của spec Phase 1, để sau 16/11 theo lựa chọn phạm vi MVP.
- Model chuẩn hoá riêng (< 1B) hay fine-tune model chuẩn hoá: image chỉ ship một LLM ([07 §10](../../docs/research/07_paper_research.md)).
- Chọn few-shot theo dạng câu (answer-path 23): cần pool nhãn, không thuộc luồng chuẩn hoá.
