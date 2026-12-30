# Huong (slide 11–15, khoảng 2:45)

## Slide 11

Mình là Huong, mình sẽ nói phần kết quả. Ở đây tụi mình đặt hai lần chạy cạnh nhau, chung một trục thời gian. Các bạn thấy bên phải chỉ còn đúng một thanh màu cam, tức là chỉ có một query. 49 request còn lại phải chờ, nhưng lại xong sớm hơn nhiều, vì query duy nhất đó không phải giành connection PostgreSQL với ai. p95 giảm từ khoảng 136 xuống còn 28 mili giây, nhanh gần 5 lần. Nghĩa là lúc traffic cao, có lock không chậm hơn mà còn nhanh hơn. Vậy trade-off nằm ở đâu?

## Slide 12

Cái giá thứ nhất là lúc ít người truy cập, key hết hạn nhưng chỉ có đúng một request tới. Có lock thì request đó phải làm thêm ba bước: acquire lock, đọc lại cache phòng khi request trước vừa ghi xong, rồi release lock bằng EVAL, chính là đoạn Lua script lúc nãy. Tức là thêm ba lệnh Redis. Tính theo median thì chỉ chậm hơn 0.7 mili giây, còn nhỏ hơn độ dao động giữa các lần chạy. Nhưng đó là vì Redis chạy trên localhost. Nếu Redis nằm ở máy khác, thì mỗi lệnh lại tốn thêm một network round-trip.

## Slide 13

Cái giá thứ hai thì lớn hơn nhiều. Tụi mình giả lập một lock holder, tức là server vừa acquire lock xong thì bị crash, lock có TTL 500 mili giây. Không còn ai release lock, nên cả 50 request phải đứng chờ tới khi lock tự expire. Sau đó một request acquire được lock mới, gửi một query, và mọi thứ chạy lại bình thường, không có error nào. Nhưng p95 lên tới khoảng 533 mili giây, chậm gần 4 lần so với không dùng lock. Có một lần đo lên tới 747, nhưng đó là do phía client nhận response trễ, còn server vẫn xử lý xong ở khoảng 527. Và nếu đặt lock TTL là 10 giây, thì user sẽ phải chờ 10 giây.

## Slide 14

Vậy khi nào thì nên dùng Redis lock? Khi hệ thống có nhiều server, có hot key, và query nặng. Lúc đặt PX, tức là TTL của lock, thì chỉ nên dài hơn query chậm nhất một chút, vì đó cũng là thời gian mọi người phải chờ nếu lock holder bị crash. Nếu chỉ có vài server, thì gom request ngay trong process, kiểu singleflight, là đủ. Query nhẹ thì không cần lock. Còn nếu data cũ vài giây vẫn chấp nhận được, thì dùng stale-while-revalidate: trả data cũ trước rồi refresh ở background, như vậy không ai phải chờ. Hai cách này tụi mình chưa đo, chỉ suy ra từ cách chúng hoạt động.

## Slide 15

Quay lại câu hỏi ban đầu: Redis lock giảm số query từ 50 xuống còn 1, và p95 từ khoảng 136 xuống 28 mili giây. Đổi lại, nếu lock holder bị crash, thì mọi người phải chờ tới khi lock expire. Kết quả này đo trên một máy, một Redis instance, với 50 request tới cùng lúc, nên khi chạy qua network thật thì số mili giây sẽ khác. Toàn bộ code và log đều có trong repo, chỉ cần chạy một lệnh là đo lại được. Cảm ơn mọi người đã lắng nghe.
