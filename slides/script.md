# Script: Khóa Redis khi cache hết hạn

# Người 1

## 1. Khóa Redis khi cache hết hạn (0:00, 16 giây)

Chào mọi người. Câu hỏi của nhóm: một key nóng trong Redis vừa hết hạn, đúng lúc đó có 50 request cùng tới. Nếu thêm một cái khóa trong Redis thì PostgreSQL bớt được bao nhiêu query, và request bị chậm đi bao nhiêu?

## 2. Lúc cache còn hạn (0:16, 25 giây)

Ví dụ dùng cho cả bài: trang sản phẩm số 42 đang được nhiều người xem. Trang này cần số đơn, doanh thu, điểm đánh giá, PostgreSQL phải cộng từ bảng 400 nghìn dòng nên khá nặng. Vì vậy hai server Node lưu kết quả vào Redis, kèm TTL. Khi key còn hạn, cả 50 request lấy từ Redis, PostgreSQL không phải làm gì. Vậy lúc TTL về 0 thì sao?

## 3. Key hết hạn đúng lúc đông người (0:41, 23 giây)

Lúc này cả 50 request hỏi Redis và đều miss. Request này không biết request kia cũng vừa miss, nên mỗi cái tự gửi một query xuống PostgreSQL. 50 query giống hệt nhau, trong khi chỉ cần một là đủ. Hai server chỉ có tổng cộng 10 kết nối tới PostgreSQL, nên phần lớn phải xếp hàng. Hiện tượng này gọi là cache stampede.

## 4. Chặn ngay trong Node được không? (1:04, 30 giây)

Cách dễ nghĩ tới là gom request ngay trong Node: ai tới sau thì chờ kết quả của người trước. Nhưng app-1 không thấy RAM của app-2, nên mỗi server vẫn gửi một query. 2 server thì 2 query, 20 server thì 20 query. 
Bấm. Muốn cả hệ thống chỉ gửi một query thì khóa phải nằm ở chỗ server nào cũng thấy. Redis có sẵn rồi, nên đặt ở đó. Khóa dùng chung giữa nhiều server như vậy gọi là distributed lock.

## 5. Lấy khóa bằng một lệnh SET (1:34, 25 giây)

Khóa thật ra chỉ là một key bình thường, tạo bằng lệnh SET. Quan trọng nhất là NX: chỉ ghi khi key chưa tồn tại. 50 request cùng gọi lệnh này thì chỉ một request nhận OK, 49 request còn lại nhận null. PX 2000 để Redis tự xóa khóa sau 2 giây, phòng khi server giữ khóa bị chết. Còn mã ngẫu nhiên thì lát nữa mở khóa sẽ cần.

# Người 2

## 6. Một request đi lấy, 49 request chờ (1:59, 24 giây)

Request lấy được khóa thì chạy query, ghi kết quả vào Redis, rồi mở khóa. 49 request kia chờ 10 mili giây rồi đọc lại Redis, chưa có thì chờ tiếp. Trong các lần đo của tụi mình, request nào cũng chờ đúng hai lượt. Nên chúng chậm hơn request giữ khóa một chút, nhưng không gửi query nào. Chỗ dễ sai nhất là bước mở khóa.

## 7. Mở khóa thế nào cho đúng? (2:23, 47 giây)

Khóa chỉ là một key, nên muốn mở khóa thì xóa key đó đi. Redis có lệnh DEL để xóa key. Nhưng gọi thẳng DEL thì có lúc xóa nhầm. Giả sử request A chạy query lâu hơn 2 giây. Redis tự xóa khóa của A, và B lấy được khóa mới. Lúc này A mới xong và gọi DEL, nó xóa luôn khóa của B, rồi request khác lại chui vào được. 
Bấm. Đây là lúc cần mã ngẫu nhiên. Tài liệu Redis dùng một đoạn Lua ngắn: đọc khóa, đúng mã của mình thì mới xóa. Redis chạy cả đoạn này một lần, không ai chen vào giữa được. Từ Redis 8.4 thì có sẵn lệnh DELEX làm việc này, tụi mình dùng bản 7.4 nên vẫn cần Lua.

## 8. Tụi mình đo thế nào? (3:10, 25 giây)

Hai bên chỉ khác một chỗ: khi miss thì hỏi PostgreSQL luôn, hay lấy khóa trước. Còn lại giống hệt nhau: cùng hai process Node, cùng dữ liệu, cùng 50 request. Trước mỗi lần đo, tụi mình chờ key hết hạn thật trong Redis. Đo 7 lần, đổi thứ tự để không bên nào được lợi vì chạy sau. Số query thì lấy từ thống kê của chính PostgreSQL.

## 9. Không khóa: 50 request mất bao lâu? (3:35, 27 giây)

Đây là một lần chạy không khóa. Mỗi thanh là một request, xếp từ nhanh tới chậm. Màu cam nghĩa là request đó có gửi query, ở đây là cả 50. p50 là mốc mà một nửa số request đã xong, khoảng 80 mili giây. p95 là mốc mà 95 phần trăm đã xong, khoảng 136. Tụi mình nhìn p95, vì khi phải xếp hàng thì người cuối hàng mới là người chờ lâu nhất.

## 10. Chạy đo thật (4:02, 36 giây)

Demo: mở clip chạy npm run demo, khoảng 15 giây. Một lệnh này chạy đủ 7 lần. Cột NO LOCK lần nào cũng 50 query, cột REDIS LOCK lần nào cũng đúng 1. Cột cuối là trường hợp server giữ khóa bị chết, lát nữa tụi mình quay lại. Bên dưới là trung vị của 7 lần, trong ngoặc là lần thấp nhất và cao nhất.

# Người 3

## 11. Có khóa: 50 query còn 1 (4:38, 25 giây)

Đặt hai bên cạnh nhau, cùng thang thời gian. Bên phải chỉ còn một thanh cam: một query. 49 request kia phải chờ, nhưng vẫn xong sớm hơn nhiều, vì query duy nhất đó không phải tranh PostgreSQL với ai. p95 giảm từ khoảng 136 xuống 28 mili giây, gần 5 lần. Vậy trong lúc đông, khóa không làm chậm mà còn nhanh hơn. Thế cái giá nằm ở đâu?

## 12. Lúc vắng, khóa tốn thêm 3 lệnh Redis (5:03, 28 giây)

Cái giá đầu tiên là lúc vắng, chỉ có một request miss. Có khóa thì phải lấy khóa, đọc lại cache phòng khi người trước vừa ghi xong, rồi mở khóa bằng EVAL, tức là đoạn Lua lúc nãy. Thêm ba lệnh. Trung vị chỉ chậm hơn 0.7 mili giây, nằm trong khoảng dao động giữa các lần chạy. Nhưng đó là vì Redis nằm cùng máy. Ở máy khác thì cộng thêm ba lượt đi về.

## 13. Nếu server giữ khóa bị chết? (5:31, 38 giây)

Cái giá thứ hai lớn hơn. Tụi mình giả lập một server lấy khóa xong thì chết, khóa có hạn 500 mili giây. Không ai mở khóa, nên cả 50 request đứng chờ tới khi khóa tự hết hạn. Sau đó một request lấy khóa mới, gửi một query, và mọi thứ chạy lại, không có lỗi nào. Nhưng p95 là khoảng 533 mili giây, chậm gần 4 lần so với không khóa. Có một lần đo lên tới 747, vì phía gửi request nhận trả lời trễ, server vẫn xong ở khoảng 527. Nếu để hạn 10 giây thì người dùng chờ 10 giây.

## 14. Khi nào nên dùng khóa Redis? (6:09, 33 giây)

Vậy khi nào nên dùng? Khi có nhiều server, key nóng và query nặng. Nhớ đặt PX dài hơn query chậm nhất một chút thôi, vì đó là thời gian mọi người phải chờ nếu server chết. Nếu chỉ có một vài server thì gom trong RAM là đủ. Query nhẹ thì khỏi cần khóa. Còn nếu dữ liệu cũ vài giây vẫn dùng được, thì trả bản cũ rồi làm mới phía sau, không ai phải chờ. Hai cách này tụi mình không đo, chỉ suy ra từ cách chúng hoạt động.

## 15. Kết luận (6:42, 28 giây)

Trả lời câu hỏi đầu bài: khóa Redis giảm từ 50 query còn 1, và p95 từ khoảng 136 xuống 28 mili giây. Đổi lại, nếu server giữ khóa chết thì mọi người chờ hết hạn khóa. Kết quả này đo trên một máy, một Redis, và 50 request tới cùng lúc. Qua mạng thật thì số mili giây sẽ khác. Code và log nằm trong repo, chạy một lệnh là đo lại được. Cảm ơn mọi người.

Tổng: khoảng 7:10, giới hạn 8:00
