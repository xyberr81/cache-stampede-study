# Binh (slide 1–5, khoảng 2:05)

## Slide 1

Chào mọi người, mình là Binh, nhóm mình gồm ba bạn có MSSV trên slide. Câu hỏi của nhóm: một key nóng trong Redis vừa hết hạn, đúng lúc đó có 50 request cùng tới. Nếu thêm một cái khóa trong Redis thì PostgreSQL bớt được bao nhiêu query, và request bị chậm đi bao nhiêu?

## Slide 2

Ví dụ dùng cho cả bài: trang sản phẩm số 42 đang được nhiều người xem. Trang này cần số đơn, doanh thu, điểm đánh giá, PostgreSQL phải cộng từ bảng 400 nghìn dòng nên khá nặng. Vì vậy hai server Node lưu kết quả vào Redis, kèm TTL. Khi key còn hạn, cả 50 request lấy từ Redis, PostgreSQL không phải làm gì. Vậy lúc TTL về 0 thì sao?

## Slide 3

Lúc này cả 50 request hỏi Redis và đều miss. Request này không biết request kia cũng vừa miss, nên mỗi cái tự gửi một query xuống PostgreSQL. 50 query giống hệt nhau, trong khi chỉ cần một là đủ. Hai server chỉ có tổng cộng 10 kết nối tới PostgreSQL, nên phần lớn phải xếp hàng. Hiện tượng này gọi là cache stampede.

## Slide 4

Cách dễ nghĩ tới là gom request ngay trong Node: ai tới sau thì chờ kết quả của người trước. Nhưng app-1 không thấy RAM của app-2, nên mỗi server vẫn gửi một query. 2 server thì 2 query, 20 server thì 20 query.

Muốn cả hệ thống chỉ gửi một query thì khóa phải nằm ở chỗ server nào cũng thấy. Redis có sẵn rồi, nên đặt ở đó. Khóa dùng chung giữa nhiều server như vậy gọi là distributed lock.

## Slide 5

Khóa thật ra chỉ là một key bình thường, tạo bằng lệnh SET. Quan trọng nhất là NX: chỉ ghi khi key chưa tồn tại. 50 request cùng gọi lệnh này thì chỉ một request nhận OK, 49 request còn lại nhận null. PX 2000 để Redis tự xóa khóa sau 2 giây, phòng khi server giữ khóa bị chết. Còn mã ngẫu nhiên thì lát nữa mở khóa sẽ cần.

Phần tiếp theo, Ngoc sẽ nói cách mở khóa cho đúng và cách tụi mình đo.
