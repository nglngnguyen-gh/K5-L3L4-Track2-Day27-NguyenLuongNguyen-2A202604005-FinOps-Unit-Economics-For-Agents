# Bài làm Ngày 27 · FinOps

Họ tên: Nguyễn Lương Nguyên
Mã sinh viên: 2A202604005

> Trả lời ngắn gọn, dẫn số liệu bạn chạy được. Câu hỏi đầy đủ nằm trong README của từng bài.

## Bài 1 · Unit economics

Kết quả chạy `python ex01_unit_economics/cost_calculator.py`:

```
Request RAG (Sonnet 5.5, không cache): $0.0214
A · Sonnet: $0.0100/call, $0.1652/resolved ticket
B · Haiku : $0.0005/call, $0.6486/resolved ticket
```

1. **Per call**, B (Haiku) rẻ hơn A (Sonnet) **20 lần**: $0.0005 so với $0.0100. **Per resolved ticket**, B lại đắt hơn
   A khoảng **3.93 lần**: $0.6486 so với $0.1652. Term chiếm phần lớn cost của B là **human escalation**:
   30 ticket × $1.50 = $45.00 trên tổng $45.40 (~99%). Model call chỉ có 100 × 4 × $0.0005 = $0.20, tool cost là $0.20.
   A chỉ tốn $3.00 model + $0.20 tool + 8 × $1.50 = $12.00 escalation = $15.20 cho 92 ticket resolved.
2. Gọi chi phí escalation là `h`. Cost của A là (3.20 + 8h)/92, cost của B là (0.40 + 30h)/70.
   Cho hai vế bằng nhau: 70(3.20 + 8h) = 92(0.40 + 30h) ⇒ 224 + 560h = 36.8 + 2760h ⇒ **h ≈ $0.085**.
   Chỉ khi một lần escalate sang người tốn dưới ~8.5 cent thì B mới rẻ hơn A. Mức đó không thực tế, nên A là lựa chọn
   kinh tế hơn với mọi giả định escalation hợp lý.
3. "Per token" hay "requests served" chỉ đo **input** (tiền trả cho model), không đo **outcome** (vấn đề được giải quyết).
   Các metric này bỏ qua:
   - **Retry/loop**: B cần 4 call/ticket so với 3 của A.
   - **Tool cost**.
   - **Chi phí khi agent thất bại**: escalation sang người, khách rời bỏ.

   Ở đây, nếu tối ưu theo cost per call thì đội sẽ chọn Haiku vì rẻ hơn 20 lần, nhưng thực tế tổng chi phí cho mỗi kết
   quả tăng gần 4 lần. Thêm nữa, "requests served" còn **tăng lên** khi agent kém hơn (nhiều retry hơn), nên một dashboard
   đẹp có thể đang che một hệ thống tệ hơn. Đơn vị đúng là **cost per resolved ticket**.

## Bài 2 · Visibility & attribution

Report đầy đủ trong `showback.md`. Tóm tắt (chỉ prod, tổng $0.3237):

| tenant | Cost | Share |
|---|---:|---:|
| acme | $0.1320 | 40.8% |
| lawfirm | $0.1160 | 35.8% |
| startup_x | $0.0487 | 15.1% |
| (untagged) | $0.0270 | 8.3% |

Log thiếu tag bắt buộc: `req-007` (thiếu `user_id`), `req-008` (thiếu `feature`). Tỉ lệ spend prod thiếu tag bắt buộc: **5.8%**.

1. **Tenant tốn nhất là `acme` với $0.1320 (40.8%)**, đến từ feature `summary` (`req-001`, `req-004`) và `faq_bot`.
   Phần `(untagged)` theo tenant là $0.0270 (8.3%), do `req-012` không có tag `tenant` và `team_id = null`.
   Khoảng cách giữa acme và lawfirm chỉ là $0.0160, **nhỏ hơn** phần untagged ($0.0270). Vì vậy nếu toàn bộ phần untagged
   thực ra thuộc lawfirm thì lawfirm ($0.1430) sẽ vượt acme. Câu trả lời "acme tốn nhất" là đúng với dữ liệu đã tag,
   nhưng **chưa chắc chắn**: cần nêu kèm biên sai số 8.3% khi báo CFO.
   Lưu ý thêm: `req-012` có đủ 3 tag bắt buộc (`user_id`, `feature`, `model`) nên **không** bị tính vào `untagged_share`
   (5.8%). Tức là bộ tag bắt buộc hiện tại **chưa đủ** để trả lời câu hỏi theo tenant: `tenant` cũng nên là tag bắt buộc.
   Ngoài ra, `req-010` không có tag `tenant` nhưng vẫn được gán đúng `lawfirm` nhờ fallback sang `team_id`.
2. Đề xuất luật ở gateway, chạy theo hai giai đoạn để không chặn nhầm:
   - **Tự điền trước khi kiểm**: `model` lấy từ request; `tenant` lấy từ `team_id` của API key; `user_id` lấy từ
     `end_user` / JWT của session nếu client không gửi. Phần lớn trường hợp thiếu tag (như `req-007`, `req-010`) được
     xử lý ở bước này mà không cần client sửa gì.
   - **Chặn có điều kiện**: chỉ reject (HTTP 400, nêu rõ tag thiếu) khi `env=prod` **và** sau khi tự điền vẫn thiếu
     `user_id` / `feature` / `tenant`. Với dev/staging thì chỉ cảnh báo, gắn `(untagged)` và cho đi qua.
   - **Rollout**: chạy chế độ *log-only* 1–2 tuần, đo xem client nào sẽ bị chặn và báo cho từng team, rồi mới bật
     *enforce*. Mỗi API key gắn với một danh sách `feature` hợp lệ để tránh tag rác như `broken-tag`.
3. **Bắt đầu bằng showback.** Lý do: dữ liệu attribution chưa sạch (8.3% spend prod chưa xác định tenant, tag `feature`
   còn thiếu), nên dùng số này để tính tiền ngay sẽ gây tranh cãi. Showback cho các team thấy chi phí, tạo động lực tự
   tag đầy đủ, và cho thời gian hiệu chỉnh cách phân bổ phần chi phí chung (dev/staging, `internal`). Chỉ chuyển sang
   chargeback khi `untagged_share` ổn định gần 0.
   **Rủi ro:** showback không có hệ quả tài chính, nên các team có thể **xem rồi bỏ qua** và chi phí không giảm. Cách
   giảm rủi ro: đặt budget/alert cho từng tenant và công bố ngày chuyển sang chargeback từ đầu.

## Bài 3 · Routing & cascade theo Pareto

Kết quả chạy `python ex03_cascade_pareto/cascade.py` (1.000 ticket giả lập, gate 90%, `human_cost_usd=0`), dữ liệu đầy
đủ trong `pareto.csv`:

| th | escalate | resolution | $/resolved | gate |
|---:|---:|---:|---:|:-:|
| 0.0–0.3 | 0.0% | 81.8% | $0.00049 | FAIL |
| 0.4 | 5.6% | 84.7% | $0.00101 | FAIL |
| 0.5 | 10.7% | 87.4% | $0.00145 | FAIL |
| **0.6** | **17.4%** | **90.5%** | **$0.00199** | **PASS** |
| 0.7 | 24.0% | 93.8% | $0.00249 | PASS |
| 0.8 | 42.0% | 97.1% | $0.00388 | PASS |
| 0.9 | 70.7% | 98.0% | $0.00620 | PASS |
| 1.0 | 100.0% | 98.3% | $0.00860 | PASS |
| Sonnet-only | – | 98.3% | $0.00819 | PASS |

Biểu đồ Pareto (`python ex03_cascade_pareto/plot_pareto.py` sinh từ `pareto.csv`):

![Đường Pareto cascade Haiku → Sonnet](pareto.svg)

1. Với gate 90%, ngưỡng được chọn là **0.6**: resolution 90.5%, $0.00199/resolved. So với gọi thẳng Sonnet
   ($0.00819/resolved), mức này **tiết kiệm 75.6%** cost per resolved ticket. Chỉ 17.4% ticket phải escalate lên Sonnet,
   còn 82.6% được Haiku xử lý với giá rẻ hơn ~20 lần. Đổi lại, resolution giảm từ 98.3% xuống 90.5%, vừa đủ qua gate.
   Mọi ngưỡng đều nằm trên đường Pareto (cost và resolution cùng tăng theo ngưỡng), nên gate là thứ quyết định chọn điểm
   nào. Các ngưỡng 0.0–0.3 cho kết quả giống hệt nhau vì confidence thấp nhất của Haiku là 0.30, nên không ticket nào
   bị escalate.
2. Với `human_cost_usd=1.5`, ngưỡng tối ưu nhảy từ 0.6 lên **1.0** (escalate 100%, $0.03454/resolved), và đường Pareto
   chỉ còn đúng một điểm là 1.0. Lý do: mỗi ticket không giải quyết được giờ tốn $1.50, gấp ~500 lần một call Sonnet
   (~$0.003). Chi phí escalation sang người áp đảo tiền model, nên mỗi điểm resolution tăng thêm đều đáng tiền hơn bất
   kỳ khoản tiết kiệm call nào. Ví dụ, ở ngưỡng 0.6 có 95 ticket thất bại × $1.50 = $142.5, trong khi cả tập chỉ tốn
   $1.80 tiền model. Thậm chí **mọi** ngưỡng cascade đều đắt hơn Sonnet-only ($0.03413/resolved): ngưỡng 1.0 đắt hơn
   1.2% vì trả thêm tiền Haiku mà không được gì. Cấu hình tối ưu thực sự là bỏ cascade và gọi thẳng Sonnet. Đây là bài
   học giống Bài 1: chọn model theo cost per call mà bỏ qua chi phí thất bại thì sẽ chọn sai.
3. Với `human_cost_usd=0`, cascade ở **ngưỡng 1.0** đắt hơn Sonnet-only: $0.00860 so với $0.00819/resolved (+5%). Ở
   ngưỡng này 100% ticket bị escalate, nên mỗi ticket trả **cả hai lần call**: Haiku (~5% giá Sonnet) rồi Sonnet, nhưng
   vẫn chỉ dùng câu trả lời của Sonnet. Resolution bằng đúng Sonnet-only (98.3%), nên tiền Haiku là chi phí thuần. Tổng
   quát: gọi `c` là tỉ lệ giá Haiku/Sonnet (~0.05) và `e` là escalation rate, thì tiền model của cascade là
   `c + e` (tính theo đơn vị giá Sonnet). Cascade chỉ rẻ hơn khi `e < 1 − c ≈ 95%`, chưa kể resolution thấp hơn làm
   mẫu số nhỏ đi. Khi confidence của Haiku không phân biệt tốt ticket dễ và khó, escalation rate cao và cascade mất lợi
   thế. Khi có chi phí escalation sang người ($1.5), mọi ngưỡng đều đắt hơn (xem câu 2).
4. Trước khi đưa ngưỡng vào production, cần kiểm thêm:
   - **Eval trên traffic thật**: lấy mẫu ticket thật có nhãn đúng/sai, không dùng phân phối giả lập 70/30. Tỉ lệ ticket
     khó thực tế có thể khác xa.
   - **Calibration của confidence**: kiểm tra confidence của Haiku có thực sự tương quan với độ đúng trên dữ liệu thật
     không (reliability diagram). Nếu calibration lệch, ngưỡng 0.6 sẽ không cho 90.5%.
   - **Biên an toàn**: 90.5% chỉ vượt gate 0.5 điểm. Cần khoảng tin cậy (bootstrap) và có thể chọn 0.7 (93.8%) để có
     dư địa.
   - **Kết quả theo từng phân khúc** (tenant, feature, ngôn ngữ, ticket nhạy cảm): resolution trung bình đạt nhưng một
     nhóm khách quan trọng có thể bị giảm mạnh.
   - **Latency**: ticket bị escalate chịu hai call nối tiếp, nên p95 latency và TTFT tăng. Cần kiểm theo gate của Bài 7.
   - **Chi phí escalation sang người thật** (câu 2 cho thấy nó đổi hẳn kết luận), và **theo dõi drift** sau khi
     triển khai: shadow mode hoặc canary, cùng alert khi resolution hay escalation rate lệch khỏi eval.

## Bài 4 · Prompt caching

Kết quả chạy `python ex04_prompt_caching/caching.py` (Sonnet 5.5, prefix 8.000 tokens, suffix 200, output 500,
100k request/ngày):

```
Không cache: $0.02140/req -> $64,200/tháng
Cache hit 80%: $0.01004/req -> $30,120/tháng
Hit rate hoà vốn (Sonnet, TTL 5m): 20.8%; TTL 1h: 51.3%
prefix ổn định trước  : 9 hit / 1 miss
order ID lên đầu      : 2 hit / 8 miss
```

1. Giải `h × read + (1 − h) × write = 1` được `h = (write − 1) / (write − read)`.
   - **TTL 5 phút** (write 1.25×, read 0.05×): h = 0.25 / 1.20 = **20.8%**.
   - **TTL 1 giờ** (write 2.0×, read 0.05×): h = 1.00 / 1.95 = **51.3%**.

   Dưới các mức này, cache **đắt hơn** không cache. Ví dụ hit 20% với TTL 5m tốn $0.02156/req, cao hơn $0.02140 khi không
   cache. Tại cùng hit 80%, TTL 1h tốn $0.01244/req so với $0.01004 của TTL 5m.
   **Nên trả thêm cho TTL 1h khi** traffic thưa hoặc ngắt quãng: khoảng cách giữa hai request dùng chung prefix thường
   lớn hơn 5 phút nhưng nhỏ hơn 1 giờ (ví dụ tool nội bộ ít người dùng, ban đêm, agent chạy batch theo giờ, hoặc
   user nghỉ giữa các lượt chat). Khi đó TTL 5m gần như luôn hết hạn trước khi được dùng lại, khiến hit rate thực tế rơi
   dưới 20.8%. TTL 1h giữ được hit rate trên 51.3% nên vẫn có lời. Nếu traffic đều (≥ 1 request mỗi 5 phút cho mỗi
   prefix) thì TTL 5m luôn rẻ hơn, vì mỗi lần hit đã tự làm mới TTL.
2. Prompt cache khớp **theo prefix từ token đầu tiên**: chỉ cần một token khác là mọi thứ phía sau không dùng lại được.
   Khi đặt order ID (20 tokens, khác nhau theo từng đơn) lên đầu, khoá cache là `(order, system, policy, tools)`, nên
   mỗi order ID mới tạo một entry mới. 8.000 tokens system/policy/tools vốn giống hệt nhau giữa mọi request cũng bị
   cache lại riêng cho từng đơn. Kết quả chỉ **2/10 hit**, và đó đều là những order lặp lại (A1, B2), so với **9/10** khi
   đặt phần ổn định lên trước (`shared_prefix_tokens` = 8.000 so với 0). Mỗi miss vẫn **ghi** prefix vào cache với giá
   1.25× (hoặc 2× với TTL 1h), nên trả write premium cho các entry gần như không bao giờ được đọc lại. Hit rate 20% thấp
   hơn mức hoà vốn 20.8%, tức là layout này **tốn hơn cả không cache**. Quy tắc: phần ổn định (system → policy → tools)
   đặt trước, phần thay đổi (order ID, câu hỏi) đặt sau cache breakpoint.
3. Ở hit 80%, request tốn $0.01004, trong đó:
   - **Output** 500 × $10/MTok = $0.0050, chiếm **~49.8%**.
   - Prefix $0.00464 (~46%): phần lớn trong số này là tiền **ghi** cache cho 20% miss ($0.0040), còn đọc cache chỉ
     $0.00064.
   - Suffix $0.0004 (~4%).

   Trước khi cache, output chỉ chiếm 23% ($0.005/$0.0214). Cache đã cắt mạnh phần input, nên output trở thành khoản lớn
   nhất. **Đòn bẩy tiếp theo** nhắm vào output và phần miss:
   - Giảm output tokens: giới hạn `max_tokens`, yêu cầu câu trả lời ngắn hoặc dạng cấu trúc, tránh lặp lại câu hỏi,
     tắt hoặc giới hạn reasoning khi không cần.
   - Route ticket dễ sang Haiku (Bài 3): output rẻ hơn 20 lần.
   - Dùng Batch API (−50%) cho tác vụ không cần realtime.
   - Tăng hit rate trên 80% (warm cache, gom traffic về cùng prefix) để giảm tiền ghi cache.
4. (tuỳ chọn) Chưa thực hiện: cần dựng llama.cpp server cục bộ. Dự đoán: layout prefix ổn định trước sẽ có TTFT thấp
   hơn rõ rệt ở các request sau request đầu, vì KV cache của 8.000 tokens prefix được tái sử dụng và chỉ cần prefill
   ~200 tokens mới. Layout order ID lên đầu phải prefill lại toàn bộ ~8.200 tokens mỗi lần.

## Bài 5 · Semantic-cache trap

Kết quả chạy `python ex05_semantic_cache_trap/trap.py` (16 cặp: 8 near-miss, 8 paraphrase; embedding character trigram):

| ngưỡng | hits | true hits | false hits | false-hit rate | với entity guard |
|---:|---:|---:|---:|---:|---|
| 0.80 | 11 | 3 | 8 | 73% | 3 hits, 0 false |
| 0.85 | 8 | 1 | 7 | **88%** | 1 hit, 0 false |
| 0.90 | 7 | 1 | 6 | 86% | 1 hit, 0 false |
| 0.95 | 0 | 0 | 0 | 0% | 0 hits |

1. Ở ngưỡng 0.85, cache trả 8 hit nhưng **7 hit là sai** (false-hit rate **88%**). Chỉ 1/8 paraphrase được phục vụ
   đúng từ cache. Cả 7 near-miss có similarity 0.89–0.93 đều lọt qua, vì chúng chỉ khác 1–2 chữ số (#48213 và #48291,
   SALE50 và SALE20). Hậu quả với khách hàng là nhận **câu trả lời của người khác**, với giọng điệu tự tin:
   - Báo sai trạng thái giao hàng hoặc hoàn tiền ("đơn đã giao" trong khi đơn của họ chưa giao).
   - Báo sai phí ship, hoặc nói mã giảm giá SALE20 còn dùng được trong khi chỉ SALE50 còn.
   - Tệ nhất là **lộ dữ liệu cá nhân**: hỏi "số 0903123465 đã đặt đơn nào?" lại nhận lịch sử đơn của số 0903123456. Đây
     là sự cố bảo mật và vi phạm quy định bảo vệ dữ liệu.

   Mọi trường hợp đều làm mất niềm tin, sinh thêm ticket khiếu nại hoặc escalation tốn hơn nhiều so với tiền LLM tiết
   kiệm được.
2. Lên 0.95 thì false hit về 0, nhưng **hit cũng về 0**: cache không còn phục vụ được câu nào, nên toàn bộ lợi ích tiết
   kiệm biến mất trong khi vẫn tốn chi phí embedding và lưu trữ. Ngay ở 0.90, false-hit rate vẫn 86%. Vấn đề gốc là
   **thang similarity không tách được hai nhóm**: near-miss (0.83–0.93) có điểm **cao hơn** phần lớn paraphrase
   (0.51–0.92). Câu khác ý chỉ đổi vài ký tự nên rất giống về bề mặt, còn câu cùng ý lại diễn đạt khác nhiều. Không có
   ngưỡng nào vừa giữ paraphrase vừa loại near-miss. Ngoài ra, ngưỡng tối ưu trên 16 cặp này sẽ không bền khi gặp dữ
   liệu thật. Cần một tín hiệu **khác** similarity, chẳng hạn entity guard.
3. Entity guard chỉ so các token **có chữ số**, nên sẽ bỏ sót mọi khác biệt về nghĩa không nằm trong chữ số:
   - **Phủ định / có–không**: "Tôi muốn hủy đơn #55501" và "Tôi **không** muốn hủy đơn #55501" có similarity **0.862**
     (vượt 0.85) và cùng entity {55501}, nên guard cho qua. Đây là false hit với hậu quả ngược hoàn toàn.
   - **Ngày tháng, số lượng viết bằng chữ**: "giao ngày mười lăm" và "giao ngày hai mươi" có entity rỗng ở cả hai, nên
     guard cho qua.
   - **Thực thể không có chữ số**: "chủ nhật" và "thứ bảy" (similarity 0.733), tên sản phẩm, thành phố, size (M/L),
     màu, phương thức thanh toán, mã chỉ toàn chữ (VD "FREESHIP" và "FREEGIFT").
   - **Ngữ cảnh người dùng**: "đơn của tôi đang ở đâu?" không có mã đơn, nhưng mỗi user có đơn khác nhau. Câu giống hệt
     nhau vẫn phải có đáp án khác. Cache key phải gồm `user_id`/`tenant`, hoặc chỉ cache câu hỏi **không phụ thuộc
     người dùng** (FAQ, chính sách).
   - **Thời gian**: đáp án đúng hôm qua có thể sai hôm nay (tồn kho, khuyến mãi), nên cần TTL và invalidation.

   Cách giảm thiểu: chỉ bật semantic cache cho intent FAQ tĩnh; dùng NER/slot extraction đầy đủ thay cho regex chữ số;
   kiểm tra từ phủ định; dùng reranker / cross-encoder hoặc LLM rẻ để xác nhận "cùng đáp án" trước khi trả cache.
4. (tuỳ chọn) Chưa đo được vì không có `GEMINI_API_KEY`. Lập luận: embedding thật hiểu nghĩa, nên paraphrase sẽ có điểm
   cao hơn (≥ 0.85), hit rate hợp lệ tăng, và cache trông "hiệu quả" hơn. Nhưng embedding thật cũng coi "đơn #48213" và
   "đơn #48291" là **gần như đồng nghĩa**, vì mã số mang rất ít nghĩa ngữ nghĩa. Near-miss vì vậy vẫn ở mức ~0.95+,
   thường còn cao hơn trigram. Bẫy **nặng thêm**: hai nhóm vẫn chồng lên nhau ở vùng điểm cao, và đội vận hành dễ chủ
   quan vì thấy paraphrase hit tốt rồi hạ ngưỡng, khiến near-miss lọt nhiều hơn. Embedding tốt hơn không thay thế được
   entity guard.

## Bài 6 · Log sampling

Kết quả chạy `python ex06_log_sampling/sampler.py` (5.000 trace × 10 log):

```
Tổng log: 50,000 -> giữ 8,538 (giảm 5.9x)
ERROR giữ được: 98/98
1M log/ngày, 4 KB/log: $2.10/ngày -> $0.36/ngày sau sampling
```

Phân tích thêm: 567 trace (11.3%) thuộc nhóm phải giữ 100%: 369 trace có WARN/ERROR, 176 trace chậm > 10s, 45 trace
cost > $1 (có trùng lặp giữa các nhóm). 567 trace này đóng góp 5.670 log, tức **66% số log được giữ**. 4.433 trace bình
thường chỉ đóng góp 2.868 log.

1. Volume giảm **5.9×** (50.000 xuống 8.538 log), cost log giảm từ $2.10 xuống $0.36/ngày cho mỗi 1M log. Mức này thấp
   hơn "10–100×" trên slide vì **tập giả lập có tỉ lệ trace bất thường rất cao**: 11.3% trace bị giữ nguyên 100%. Kể cả
   khi bỏ hết trace bình thường, mức giảm tối đa cũng chỉ là 50.000 / 5.670 ≈ **8.8×**. Riêng phần trace bình thường
   giảm 15.5× (44.330 xuống 2.868 log), đúng trong khoảng của slide. Ở production thật, tỉ lệ lỗi, WARN và trace chậm
   thường dưới 1%, và INFO/DEBUG chiếm phần lớn volume (nhiều hơn 10 log/request với agent nhiều bước), nên mức giảm sẽ
   gần 10–100×. **Mức giảm thực tế do tỉ lệ trace bất thường quyết định, không do tỉ lệ sample.**
2. Dùng chung `bucket(trace_id)` khiến quyết định giữ hay bỏ **nhất quán theo cả trace**. Một trace bình thường hoặc
   được giữ trọn (bucket < 1%: đủ INFO và DEBUG; bucket < 10%: đủ mọi INFO), hoặc bị bỏ trọn. Trong 4.433 trace bình
   thường, 448 trace được giữ, và mỗi trace giữ được là một câu chuyện **đầy đủ** từ bước đầu đến bước cuối của agent
   loop. Nếu tung đồng xu riêng cho từng log, mỗi trace sẽ thành các mảnh rời rạc, ví dụ giữ bước 3 và 7 nhưng mất các
   bước còn lại, nên không thể debug được. Xác suất giữ đủ cả 6 INFO của một trace chỉ là 0.1⁶ = 10⁻⁶ (mô phỏng: 0/4.433
   trace). Ngoài ra, hash theo `trace_id` là **deterministic**: mọi service hay agent xử lý cùng một trace đều đưa ra
   cùng một quyết định mà không cần phối hợp với nhau, và kết quả có thể tái lập.
3. **Head sampling** quyết định ở **đầu** request, khi chưa biết latency, cost hay request có lỗi hay không. Với tỉ lệ
   10%, head sampling sẽ **bỏ khoảng 90% các trace chậm > 10s và các trace cost > $1**. Đây chính là những trace cần nhất
   để điều tra p95/p99 latency và để tìm request "đốt tiền" (agent bị loop, retry vô hạn, context phình to). Trong dữ
   liệu này, khoảng 158/176 trace chậm và 40/45 trace đắt sẽ biến mất. Lỗi sinh ra ở giữa trace cũng mất tương tự. Vì
   latency và cost chỉ biết khi trace **kết thúc**, cần **tail sampling**: buffer toàn bộ log của trace rồi quyết định
   sau. Đổi lại phải tốn bộ nhớ và độ trễ của collector (ví dụ OpenTelemetry tail_sampling processor).
4. Một số cách điều chỉnh mà vẫn giữ ngân sách:
   - **Giữ trọn một tỉ lệ nhỏ trace bình thường** (ví dụ 1–2% trace có đủ INFO và DEBUG) thay vì giữ 10% INFO rải đều.
     Policy hiện tại đã làm vậy ở 1% nhờ dùng chung bucket. Có thể nâng lên 2% trong thời gian debug.
   - **Sampling có mục tiêu và thời hạn**: tăng tỉ lệ chỉ cho feature, tenant hoặc model version đang điều tra, bật bằng
     feature flag và tự tắt sau 24–72h.
   - **Dynamic / rate-limited sampling**: giữ tối đa N trace bình thường mỗi phút cho mỗi route, nên volume không tăng
     theo traffic.
   - **Tách ingest và index**: đưa DEBUG vào kho rẻ (S3 hoặc archive, chỉ trả ingest $0.10/GB, không index $1.70/1M
     event) và rehydrate khi cần. Ở mức 4 KB/log, index chiếm ~81% cost ($1.70 trên $2.10).
   - **Chuyển pattern sang metric**: số bước, số tool call, token, latency mỗi bước được ghi thành metric hoặc histogram
     cho 100% request (rẻ, cardinality thấp), và chỉ dùng log cho các trace mẫu.
   - Đặt **budget alert** cho log cost để quay về policy mặc định khi vượt ngân sách.

## Bài 7 · Cut-validation gate

Kết quả chạy gate với 4 ứng viên (đầy đủ trong `gate_results.txt`). SLO: eval ≥ 0.90, giảm ≤ 0.02, p95 latency
≤ 4000 ms, p95 TTFT ≤ 800 ms.

| Ứng viên | eval | p95 latency | p95 TTFT | cost | Kết quả |
|---|---:|---:|---:|---:|---|
| Cascade ngưỡng 0.6 | 0.905 | 3900 ms | 700 ms | −76% | **PASS** (exit 0) |
| 100% Haiku | 0.818 | 1900 ms | 300 ms | −94% | FAIL: `eval_below_min`, `eval_regression` |
| Prompt cache, order ID lên đầu | 0.920 | 3350 ms | 560 ms | **+11%** | FAIL: `no_savings` |
| Scale-to-zero ban đêm | 0.920 | 9400 ms | 8900 ms | −17% | FAIL: `latency_p95`, `ttft_p95` |

1. **Rẻ nhất là 100% Haiku**: $0.00049/resolved, rẻ hơn baseline 94%. Ứng viên này bị loại vì chất lượng: eval score
   0.818, thấp hơn ngưỡng tối thiểu 0.90 (`eval_below_min`) và giảm 0.102 so với baseline 0.92, gấp 5 lần mức cho phép
   0.02 (`eval_regression`). Tức là khoảng 18% ticket không được giải quyết đúng. Như Bài 1 và Bài 3 đã cho thấy, các
   ticket thất bại sẽ bị escalate sang người hoặc làm mất khách. Khoản tiết kiệm $0.0077/ticket tiền model là không
   đáng so với chi phí đó, nên "rẻ nhất per call" không phải là "rẻ nhất per outcome". Cascade 0.6 giữ được 76% khoản
   tiết kiệm mà eval vẫn qua gate.
2. Scale-to-zero giữ nguyên chất lượng nhưng **cold start** khiến 2/20 request đầu ca có TTFT 8.9–9.3s, gấp ~11 lần
   SLO 800 ms. Với 10% request bị cold start, p95 rơi đúng vào vùng cold start. Cách giữ phần lớn khoản tiết kiệm:
   - **Scale-to-one thay vì scale-to-zero**: giữ 1 replica nhỏ (min replicas = 1) ban đêm, và autoscale lên khi traffic
     tăng. Phần lớn tiết kiệm đến từ việc tắt N−1 GPU; giữ lại 1 GPU chỉ tốn thêm một phần nhỏ.
   - **Pre-warm theo lịch**: dựa vào forecast traffic, bật GPU trước giờ cao điểm sáng khoảng 10–15 phút, để khách đầu
     tiên không phải chịu cold start.
   - **Fallback khi cold**: trong lúc replica đang khởi động, route request sang API Sonnet (trả theo token). Chi phí
     chỉ phát sinh cho vài request ban đêm, còn TTFT vẫn đạt SLO.
   - Giảm thời gian cold start: cache model weights trên local NVMe, dùng snapshot/checkpoint của container, dùng model
     nhỏ hơn hoặc lượng tử hoá.

   Sau khi đổi, phải chạy lại gate để xác nhận p95 TTFT ≤ 800 ms.
3. Ứng viên order ID lên đầu giữ nguyên chất lượng và latency, nhưng cost per resolved **tăng 11%** ($0.0091 so với
   $0.00819). Như Bài 4 đã phân tích, mỗi request đều miss cache và vẫn phải trả write premium 1.25×. Gate phải fail vì:
   - Mục đích của một "lần cắt cost" là **giảm cost**. Nếu không giảm thì thay đổi đó chỉ thêm rủi ro (cấu hình mới, độ
     phức tạp, khả năng sinh bug) mà không có lợi ích gì.
   - Nếu chỉ kiểm chất lượng và latency, thay đổi này sẽ **lọt lên production âm thầm**, vì mọi dashboard chất lượng
     đều xanh. Chỉ đến khi hoá đơn cuối tháng tăng thì đội mới phát hiện. Gate bắt được ngay trước khi ship.
   - Dùng `>=` (cost bằng nhau cũng fail) để buộc mỗi thay đổi phải chứng minh được lợi ích, không chấp nhận "không hại
     gì". Nó cũng bắt các giả định sai trong thiết kế, ví dụ tưởng bật cache là sẽ rẻ.
4. Vị trí gắn script vào quy trình:
   - **CI của repo cấu hình** (router, prompt template, model mapping, cache config, autoscaling): mọi PR thay đổi các
     file này chạy offline eval, rồi chạy `gate.py baseline.json candidate.json`. Exit code 1 thì chặn merge
     (required status check).
   - **Trước khi đổi cấu hình router hoặc feature flag ở runtime**: control plane gọi gate trước khi áp cấu hình mới,
     không cho đổi trực tiếp trên console.
   - **Canary / shadow**: sau khi merge, chạy gate lần hai trên số liệu thật của 1–5% traffic (p95 thật, eval online),
     tự động rollback nếu FAIL.
   - **Chạy định kỳ** (hằng tuần) với baseline mới để phát hiện drift, vì giá model và traffic thay đổi theo thời gian.

   **Quyền override**: không cho tác giả PR tự override. Override cần **hai người phê duyệt**: một người sở hữu chất
   lượng hoặc SLO của sản phẩm (Product/Eng lead của service, hoặc on-call SRE với lỗi latency) và một người thuộc FinOps
   (với lỗi `no_savings`). Lý do override phải ghi lại trong PR, có thời hạn hết hạn và kế hoạch khắc phục. Riêng
   `eval_below_min` nên là **hard block**: chỉ owner của sản phẩm (hoặc VP Eng) được override, vì nó ảnh hưởng trực
   tiếp tới khách hàng. Mọi override đều được log và xem lại trong buổi FinOps review.
