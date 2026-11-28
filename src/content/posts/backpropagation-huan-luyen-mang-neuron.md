---
title: "Backpropagation: mô hình học bằng cách nào — từ loss đến gradient descent"
description: "Bài trước bạn chạy forward pass với weight 'phù phép' cho sẵn. Bài này trả lời câu hỏi còn thiếu: weight đó từ đâu ra — loss đo sai thế nào, gradient descent đi xuống núi ra sao, và backpropagation đổ sai số ngược qua từng layer như thế nào. Kèm code huấn luyện chạy được bằng pure Python."
topic: "generative-ai-llm"
date: "2026-11-24"
cover: "/images/covers/posts/backpropagation-huan-luyen-mang-neuron.jpg"
featured: false
views: 0
faq:
  - q: "Backpropagation và gradient descent khác nhau thế nào?"
    a: "Hai thứ khác vai trò, không phải hai cách huấn luyện thay thế nhau. Backpropagation là thuật toán tính gradient — nó trả lời 'mỗi weight nên đổi bao nhiêu'. Gradient descent là thuật toán cập nhật — nó nhận con số đó và thực sự di chuyển weight: weight -= learning_rate × gradient. Hầu hết quá trình huấn luyện dùng cả hai cùng lúc trong mỗi bước."
  - q: "Learning rate chọn bao nhiêu là hợp lý?"
    a: "Không có con số chung, nhưng với optimizer Adam, 0.001 là điểm khởi đầu quen thuộc; với SGD thuần, người ta thử quanh 0.01-0.1. Cách đo: nếu loss giảm chậm và đều là quá nhỏ, nếu loss nhảy loạn hoặc tăng là quá lớn. Mạng hiện đại dùng scheduler tự giảm learning rate dần khi huấn luyện."
  - q: "Epoch và batch khác nhau thế nào?"
    a: "Một epoch là một lượt mô hình xem qua toàn bộ tập dữ liệu huấn luyện. Một batch là nhóm nhỏ mẫu được xử lý cùng nhau trước một lần cập nhật weight. Dataset 100.000 mẫu với batch 32 thì một epoch có khoảng 3.125 lần cập nhật — mô hình được 'vênh' weight hàng nghìn lần trong mỗi lượt xem hết dữ liệu."
  - q: "Loss giảm trên tập train nhưng kết quả thật tệ là bị gì?"
    a: "Đó là overfitting: mô hình học thuộc lòng đáp án của dữ liệu train thay vì học quy luật, nên gặp dữ liệu mới thì hỏng. Cách chữa: thêm dữ liệu, dùng early stopping (dừng khi loss trên tập validation bắt đầu tăng), regularization (weight decay, dropout), hoặc đơn giản là thu nhỏ mô hình cho vừa dữ liệu."
---

Bài trước bạn đã chạy forward pass: dữ liệu đi qua từng layer, mỗi nơ-ron nhân — cộng — activation, cuối cùng ra kết quả. Nhưng có một khoảng trống lớn trong câu chuyện: toàn bộ weight trong demo đó là **số bịa**. Nếu ai đó phải ngồi gõ từng weight cho một mạng 100 triệu tham số thì deep learning không thể tồn tại. Bài này lấp đúng khoảng trống đó: **mô hình học weight bằng cách nào** — và bạn sẽ thấy ngay trong code tự chạy rằng loss giảm đều từng bước, không cần thư viện nào ngoài Python thuần.

## Loss function: đo mô hình sai bao nhiêu

Trước khi học, mô hình phải có thước đo. Không có thước thì không biết mình đang giỏi hay dở, nên cải thiện về đâu.

> **Loss function** (hàm mất mát) là hàm biến toàn bộ sai sót của mô hình trên dữ liệu thành **một con số duy nhất** — con số càng nhỏ, mô hình càng đúng. Huấn luyện, xét đến cùng, là bài toán giảm con số này xuống mức thấp nhất có thể.

Ví dụ đơn giản nhất: dự đoán giá nhà. Mô hình nói 5 tỷ, giá thật 7 tỷ → sai 2 tỷ. Nếu chỉ lấy hiệu thì số âm số dương triệt tiêu nhau, nên người ta **bình phương** sai số: (5 − 7)² = 4. Bình phương còn có ý nghĩa hay: sai càng xa bị phạt càng nặng theo cấp số nhân — sai 4 bị phạt 16, không phải 8. Trung bình các bình phương sai số trên cả dataset cho ra **MSE (mean squared error)**, loss function kinh điển cho bài toán dự đoán số.

Với bài toán phân loại (ảnh này là mèo hay chó), loss function khác đi — cross-entropy — nhưng vai trò giống hệt: gộp mọi sai sót thành một con số. Điểm chung cần khắc cốt ghi tâm: **huấn luyện không phải "dạy mô hình thông minh lên", mà là hạ một con số xuống**. Mọi sự "thông minh" xuất hiện đều là sản phẩm phụ của việc hạ con số đó.

## Gradient descent: đi xuống núi từng bước nhỏ

Có loss rồi, làm sao giảm? Hình dung kinh điển: bạn đang đứng trên sườn núi trong sương mù dày, muốn xuống thung lũng thấp nhất. Không nhìn thấy đáy, nhưng bạn cảm nhận được **độ dốc mặt đất dưới chân**. Vậy thì chiến lược hiển nhiên: bước một bước nhỏ theo hướng dốc nhất đi xuống, rồi dừng, cảm nhận lại độ dốc, bước tiếp. Lặp lại đủ lâu, bạn đến gần đáy.

Ánh xạ sang toán học:

- "Độ cao vị trí đứng" chính là **loss**.
- "Độ dốc dưới chân" chính là **gradient** — đạo hàm của loss theo từng weight.
- "Bước một bước xuống dốc" chính là cập nhật: `weight ← weight − learning_rate × gradient`.

Đi **ngược dấu gradient** vì gradient chỉ hướng loss tăng nhanh nhất; muốn giảm thì đi ngược lại. Hệ số tỷ lệ giữa độ dốc và độ dài bước chân gọi là **learning rate** — và nó quyết định cả quá trình huấn luyện sống hay chết:

| Learning rate | Biểu hiện khi train | Kết quả |
|---|---|---|
| Quá nhỏ | Loss giảm cực chậm, phải train hàng nghìn epoch, mô hình có thể kẹt mãi ở điểm không tốt | Wasted compute, có thể không bao giờ tới đích |
| Vừa | Loss giảm đều, nhanh rồi chậm dần, đường loss mượt | Hội tụ tới điểm tốt trong thời gian hợp lý |
| Quá lớn | Loss nhảy loạn, dao động hoặc tăng vọt; overshoot văng qua đáy sang bên dốc bên kia | Không hội tụ, train "nổ" loss thành NaN |

Chạy trực tiếp bằng pure Python. Hàm thử nghiệm đơn giản nhất có đáy rõ ràng: f(x) = x². Đạo hàm của nó là 2x. Lưu thành `ha_nui.py` rồi chạy `python3 ha_nui.py`:

```python
# ha_nui.py — gradient descent hạ núi f(x) = x^2
# Đạo hàm f'(x) = 2x cho biết mặt đất đang dốc về hướng nào

def f(x):
    return x * x          # "độ cao" — càng nhỏ càng tốt

def gradient(x):
    return 2 * x          # "độ dốc" tại vị trí x

x = 8.0   # xuất phát xa đỉnh núi
lr = 0.1  # learning rate — độ dài mỗi bước

print(f"{'bước':>5} | {'x':>10} | {'loss f(x)':>12}")
print("-" * 34)
for step in range(1, 11):
    loss = f(x)
    print(f"{step:>5} | {x:>10.4f} | {loss:>12.4f}")
    x = x - lr * gradient(x)   # đi ngược hướng dốc
```

Kết quả:

```
bước |          x |    loss f(x)
----------------------------------
    1 |     8.0000 |      64.0000
    2 |     6.4000 |      40.9600
    3 |     5.1200 |      26.2144
    4 |     4.0960 |      16.7772
    5 |     3.2768 |      10.7374
    6 |     2.6214 |       6.8719
    7 |     2.0972 |       4.3980
    8 |     1.6777 |       2.8147
    9 |     1.3422 |       1.8014
   10 |     1.0737 |       1.1529
```

Nhìn cột loss: 64 → 40.96 → 26.21 → ... cứ nhân với 0.64 mỗi bước. Đó là gradient descent đang làm việc — càng gần đáy, gradient 2x càng nhỏ, bước chân tự động ngắn lại. Mô hình "biết" giảm tốc ở gần đích mà không ai lập trình điều đó: nó nằm sẵn trong công thức.

Sửa thử một dòng để cảm nhận learning rate: đổi `lr = 0.1` thành `lr = 1.1` rồi chạy lại — loss tăng vọt 64 → 84.48 → ... và trôi dần ra vô cùng. Đó đúng là cột "quá lớn" trong bảng trên, và đây là lý do những lần đầu train model mà loss bùng nổ thành NaN, thủ phạm số một gần như luôn là learning rate.

## Backpropagation: sai số đổ ngược về từng weight

Có một mảnh ghép còn thiếu. Ở ví dụ hạ núi, chúng ta có sẵn công thức đạo hàm 2x. Nhưng với mạng nơ-ron hàng triệu weight xếp chồng thành chuỗi hàm lồng nhau, không ai viết nổi đạo hàm cho từng weight bằng tay. Thuật toán giải việc đó là **backpropagation**.

Ý tưởng nền là quy tắc chuỗi (chain rule) của đạo hàm. Nếu output là kết quả của chuỗi các phép biến đổi A → B → C → D, và bạn muốn biết biến A nên đổi bao nhiêu để cuối cùng ít sai hơn, thì phải nhân "độ nhạy" của từng mắt xích với nhau: D nhạy cỡ nào với C, nhân với C nhạy cỡ nào với B, nhân với B nhạy cỡ nào với A. Mắt xích nào có "độ nhạy" gần 0 thì dù bạn đổi nó, kết quả cuối gần như không đổi — và backpropagation chỉ ra điều đó bằng tính toán thay bằng đoán.

> **Backpropagation** là thuật toán tính gradient của loss theo từng weight trong mạng, bằng cách cho sai số **đổ ngược** từ output layer về phía input, đi qua từng layer theo chiều ngược của forward pass. Tại mỗi weight, thuật toán trả lời một câu hỏi: "weight này góp phần bao nhiêu vào tổng sai số?" — và phần góp vào đó chính là gradient dùng để cập nhật.

Trực quan hơn nữa: layer cuối "biết" mình sai bao nhiêu (vì so trực tiếp với đáp án). Nó gửi trách nhiệm ngược về layer trước theo đúng tỷ lệ mỗi kết nối đã góp phần — kết nối nào đẩy mạnh theo hướng sai thì nhận trách nhiệm nhiều, kết nối nào ít đóng góp nhận ít. Layer trước nhận trách nhiệm rồi tiếp tục đẩy ngược lên layer trước nữa, đến tận input layer. Một lượt đổ ngược, mọi weight đều nhận được phần của mình.

Chạy thử trên bài toán "mô hình tự tìm quy luật". Dữ liệu giả tuân theo y = 2x, nhưng mô hình **không được biết trước** — nó chỉ nhìn được các cặp (x, y) và phải tự mò ra w:

```python
# fit_duong_thang.py — dạy mô hình tự tìm w trong y = w * x
# Mô hình KHÔNG được biết trước quy luật y = 2x, chỉ nhìn được dữ liệu

data = [(1.0, 2.0), (2.0, 4.0), (3.0, 6.0), (4.0, 8.0)]

w = 0.0    # đoán mò khởi điểm
lr = 0.01  # learning rate

def predict(x, w):
    return w * x

def loss(w):
    # Trung bình bình phương sai số (MSE)
    return sum((predict(x, w) - y) ** 2 for x, y in data) / len(data)

print(f"{'epoch':>5} | {'w':>8} | {'loss':>10}")
print("-" * 30)
for epoch in range(1, 41):
    # Gradient của loss theo w: đạo hàm qua từng mẫu rồi lấy trung bình
    grad = sum(2 * (w * x - y) * x for x, y in data) / len(data)
    w = w - lr * grad
    if epoch in (1, 8, 16, 24, 32, 40):
        print(f"{epoch:>5} | {w:>8.4f} | {loss(w):>10.4f}")

print(f"\nSau 40 epoch, mô hình học được: y = {w:.4f} * x  (quy luật thật: y = 2x)")
```

Kết quả:

```
epoch |        w |       loss
------------------------------
    1 |   0.3000 |    21.6750
    8 |   1.4550 |     2.2275
   16 |   1.8515 |     0.1654
   24 |   1.9595 |     0.0123
   32 |   1.9890 |     0.0009
   40 |   1.9970 |     0.0001

Sau 40 epoch, mô hình học được: y = 1.9970 * x  (quy luật thật: y = 2x)
```

Đây là khoảnh khắc đáng nhớ nhất của cả chủ đề: **mô hình xuất phát từ w = 0 (biết đúng bảy cái không) và tự mò ra quy luật y ≈ 2x chỉ nhờ lặp đi lặp lại bốn phép tính**. Không ai nói cho nó biết đáp án là 2; con số 1.9970 là sản phẩm thuần túy của gradient descent. Trong mạng thật, quy trình này diễn ra với hàng triệu weight cùng lúc — đó là lúc backpropagation tính gradient song song cho toàn bộ mạng trong một lượt đổ ngược.

## Training loop hoàn chỉnh: bốn bước lặp đi lặp lại

Gộp tất cả lại, quá trình huấn luyện một mạng nơ-ron là một vòng lặp bốn bước, chạy hàng nghìn đến hàng triệu vòng:

<figure class="fig">
<svg class="fig-svg" viewBox="-135 -14 755 291" role="img" aria-label="Vòng lặp huấn luyện: dự đoán → đo loss → tính gradient → cập nhật weight, lặp đến hết epoch">
  <defs><marker id="fg1-a" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path class="svg-arrowhead" d="M0 0L10 5L0 10z"/></marker></defs>
  <path class="svg-line" d="M 288 26 L 332 26" marker-end="url(#fg1-a)"/>
  <path class="svg-line" d="M 469 52 L 469 72 Q 469 80 461 80 L 155 80 Q 147 80 147 88 L 147 108" marker-end="url(#fg1-a)"/>
  <path class="svg-line" d="M 294 134 L 338 134" marker-end="url(#fg1-a)"/>
  <path class="svg-line" d="M 436 160 L 436 180 Q 436 188 428 188 L 78 188 Q 70 188 70 196 L 70 216" marker-end="url(#fg1-a)"/>
  <path class="svg-line svg-line--back" d="M 70 263 L 70 88 Q 70 80 78 80 L 136 80 Q 144 80 144 72 L 144 52" marker-end="url(#fg1-a)"/>
  <path class="svg-line" d="M 141 240 L 185 240" marker-end="url(#fg1-a)"/>
  <rect class="svg-labelmask" x="-121" y="156" width="113" height="32"/>
  <text class="svg-edgelabel" x="-65" y="166" text-anchor="middle">chưa — quay lại bước</text>
  <text class="svg-edgelabel" x="-65" y="180" text-anchor="middle">1</text>
  <rect class="svg-labelmask" x="150" y="230" width="27" height="19"/>
  <text class="svg-edgelabel" x="163" y="241" text-anchor="middle">rồi</text>
  <rect class="svg-box" x="0" y="0" width="288" height="52" rx="8"/>
  <text x="144" y="15" text-anchor="middle">1 · DỰ ĐOÁN</text>
  <text class="svg-sub" x="144" y="32" text-anchor="middle">forward pass: dữ liệu → qua từng layer → dự đoán</text>
  <rect class="svg-box" x="332" y="0" width="274" height="52" rx="8"/>
  <text x="469" y="15" text-anchor="middle">2 · ĐO LOSS</text>
  <text class="svg-sub" x="469" y="32" text-anchor="middle">so dự đoán với đáp án thật → loss (một con số)</text>
  <rect class="svg-box" x="0" y="108" width="294" height="52" rx="8"/>
  <text x="147" y="123" text-anchor="middle">3 · TÍNH GRADIENT</text>
  <text class="svg-sub" x="147" y="140" text-anchor="middle">backprop: sai số đổ ngược → gradient từng weight</text>
  <rect class="svg-box" x="338" y="108" width="196" height="52" rx="8"/>
  <text x="436" y="123" text-anchor="middle">4 · CẬP NHẬT</text>
  <text class="svg-sub" x="436" y="140" text-anchor="middle">weight ← weight − lr × gradient</text>
  <polygon class="svg-box--accent" points="70,216 141,240 70,263 0,240"/>
  <text x="70" y="236" text-anchor="middle" style="font-size:11.5px">hết epoch chưa?</text>
  <rect class="svg-box" x="185" y="221" width="150" height="37" rx="8"/>
  <text x="260" y="236" text-anchor="middle">Mô hình hoàn thành</text>
</svg>
  <figcaption>Vòng lặp huấn luyện: dự đoán → đo loss → tính gradient → cập nhật weight, lặp đến hết epoch</figcaption>
</figure>

Bốn bước — dự đoán, đo loss, tính gradient, cập nhật weight — lặp đi lặp lại. Ba thuật ngữ ghim lại để đọc tài liệu không lạc:

- **Epoch**: một lượt mô hình xem qua toàn bộ dataset. "Train 50 epoch" nghĩa là toàn bộ dữ liệu được duyệt 50 lần.
- **Batch**: nhóm nhỏ mẫu xử lý chung trước một lần cập nhật weight. Batch 32 nghĩa là tính loss trên 32 mẫu rồi cập nhật một lần — vừa nhanh hơn cập nhật từng mẫu, vừa ít nhiễu hơn.
- **Iteration (bước cập nhật)**: một vòng bốn bước trên một batch. Dataset 10.000 mẫu, batch 32 thì một epoch có khoảng 312 iterations.

Một chi tiết thực tế đáng biết: với mạng lớn, loss giảm chủ yếu trong những epoch đầu, sau đó đường loss phẳng dần — đây là lý do huấn luyện LLM tốn kém phần lớn nằm ở giai đoạn đầu, và cũng là lý do người ta monitor loss theo từng bước thay vì đợi hết epoch.

## Overfitting: khi mô hình học thuộc lòng

Một cảnh báo ngắn nhưng bắt buộc trước khi rời chủ đề huấn luyện. Loss giảm đều là tín hiệu tốt, nhưng **loss giảm trên dữ liệu train không đồng nghĩa mô hình giỏi**. Nếu mô hình đủ mạnh mà dữ liệu quá ít, nó có thể học thuộc lòng từng mẫu — giống học sinh giải được đúng những đề đã luyện nhưng gặp đề mới là chết đứng.

Dấu hiệu kinh điển: loss trên tập train tiếp tục giảm, nhưng loss trên tập **validation** (dữ liệu mô hình chưa từng thấy, dùng để kiểm tra) bắt đầu tăng. Đó là overfitting. Các biện pháp phổ biến: thêm dữ liệu, early stopping (dừng train ngay khi validation loss tăng), regularization ép weight giữ nhỏ, hoặc thu nhỏ mô hình. Quy tắc thực hành: luôn giữ một phần dữ liệu để kiểm tra, và luôn tin con số trên dữ liệu chưa thấy hơn con số trên dữ liệu train.

Muốn đi tiếp theo hướng thực hành: khóa [fastai Practical Deep Learning](/bai-viet/fastai-practical-deep-learning) dạy bạn train mạng thật chỉ sau vài bài học đầu; nếu muốn nền lý thuyết chắc theo hướng có bài tập, [Deep Learning Specialization của Andrew Ng](/bai-viet/deep-learning-specialization-andrew-ng) là lựa chọn kinh điển. Phần định hướng tổng thể về ML trước khi vào deep learning có sẵn ở bài [Machine Learning khác Generative AI thế nào](/bai-viet/machine-learning-khac-generative-ai).

### Bài tập

**Làm theo** — Chạy lại `ha_nui.py` với ba giá trị learning rate: `0.01`, `0.1`, `1.1`. Ghi lại loss ở bước 10 của mỗi lần chạy và xếp loại từng giá trị vào đúng hàng của bảng learning rate trong bài.

**Tự sửa** — Trong `fit_duong_thang.py`, đổi `w = 0.0` thành `w = 50.0` (xuất phát "xa đỉnh núi" theo hướng khác). Chạy lại: mô hình có hội tụ về 2 không? Sau đó giảm `lr` xuống `0.001` và xem cần bao nhiêu epoch để w đạt 1.99 — bạn đang cảm nhận trực tiếp trade-off của learning rate.

**Mở rộng** — Thêm bias vào mô hình: dự đoán thành `y = w * x + b`. Viết gradient của loss theo cả `w` và `b` (hai dòng đạo hàm), cập nhật cả hai trong cùng train loop. Đây chính là mô hình tuyến tính đầy đủ — và là bản thu nhỏ đúng nghĩa của việc huấn luyện một layer nơ-ron.

## Lỗi thường gặp

**Tưởng backpropagation và gradient descent là hai phương án thay thế nhau.** Rất nhiều người mới hiểu nhầm theo hướng "học bằng backprop hoặc học bằng gradient descent". Thực tế chúng làm hai việc khác nhau trong cùng một bước: backpropagation **tính** gradient (độ dốc theo từng weight), gradient descent **dùng** con số đó để cập nhật weight. Bỏ backprop thì không biết đi hướng nào; bỏ gradient descent thì có bản đồ mà không bước chân.

**Đánh giá mô hình bằng loss trên tập train.** Train loss giảm đến gần 0 nghe như thành công, nhưng có thể là mô hình đã học thuộc lòng dữ liệu (overfitting) và sẽ hỏng trên dữ liệu thật. Cách sửa: luôn chừa một tập validation không cho mô hình "nhìn" khi học, và lấy số liệu trên đó làm tiêu chí quyết định dừng train hay chọn model.

**Kệ learning rate, để mặc định rồi train.** Learning rate sai là nguyên nhân số một của hai bệnh ngược nhau: train mãi không giảm loss (quá nhỏ) và loss bùng nổ thành NaN (quá lớn). Cách sửa: bắt đầu từ giá trị phổ biến của optimizer đang dùng (0.001 với Adam), nhìn biểu đồ loss vài trăm bước đầu — giảm mượt thì tiếp tục, nhảy loạn thì hạ xuống 10 lần.

**Tưởng huấn luyện là một lần chạy duy nhất.** Trong thực tế, một mô hình được train thử nhiều lần với cấu hình khác nhau (learning rate, kiến trúc, lượng dữ liệu), so validation loss giữa các lần rồi mới chọn. Quá trình đó gọi là experimentation — và chi phí compute thật của dự án AI thường nằm ở đó, không nằm ở lần train cuối cùng.

## Tài liệu gốc

- [Neural Networks and Deep Learning — chương 2: How the backpropagation algorithm works](http://neuralnetworksanddeeplearning.com/) — Michael Nielsen. Chương 2 là bản giải thích kỹ nhất về backpropagation bằng toán sơ cấp, kèm bài tập tự làm.
- [3Blue1Brown — series Neural networks](https://www.youtube.com/playlist?list=PLZHQObOWTQDNU6R1_67000Dx_ZCJB-3pi) — tập 3 (gradient descent) và tập 4 (backpropagation) là các video trực quan chuẩn nhất cho chủ đề này.
- [Efficient BackProp](http://yann.lecun.com/exdb/publis/pdf/lecun-98b.pdf) — LeCun et al. (1998). Paper kinh điển về thực hành huấn luyện: chuẩn hóa input, chọn learning rate, khởi tạo weight.
- Bài liên quan trong lộ trình: [fastai Practical Deep Learning](/bai-viet/fastai-practical-deep-learning) và [Deep Learning Specialization — Andrew Ng](/bai-viet/deep-learning-specialization-andrew-ng).

---

Bạn giờ đã trả lời được câu hỏi trung tâm của chủ đề: mô hình "học" = hạ loss bằng gradient descent, và gradient đến từ backpropagation. Nhưng một câu hỏi mới xuất hiện ngay: tại sao mô hình nhỏ fit 4 điểm dữ liệu chỉ cần 40 epoch, còn GPT cần cả cluster GPU hàng tháng để "học" từ hàng nghìn tỷ token? Câu trả lời nằm ở **dữ liệu** — đề tài của bài kế tiếp: [Vì sao mô hình AI cần nhiều dữ liệu và sức mạnh tính toán](/bai-viet/vi-sao-mo-hinh-can-nhieu-du-lieu).
