# Huong (slide 11–15, khoảng 2:35)

## Slide 11

Mình là Huong. Đặt hai bên cạnh nhau, cùng thang thời gian. Bên phải chỉ còn một thanh cam: một query. 49 request kia phải chờ, nhưng vẫn xong sớm hơn nhiều, vì query duy nhất đó không phải tranh PostgreSQL với ai. p95 giảm từ khoảng 136 xuống 28 mili giây, gần 5 lần. Vậy trong lúc đông, khóa không làm chậm mà còn nhanh hơn. Thế cái giá nằm ở đâu?

## Slide 12

Cái giá đầu tiên là lúc vắng, chỉ có một request miss. Có khóa thì phải lấy khóa, đọc lại cache phòng khi người trước vừa ghi xong, rồi mở khóa bằng EVAL, tức là đoạn Lua lúc nãy. Thêm ba lệnh. Trung vị chỉ chậm hơn 0.7 mili giây, nằm trong khoảng dao động giữa các lần chạy. Nhưng đó là vì Redis nằm cùng máy. Ở máy khác thì cộng thêm ba lượt đi về.

## Slide 13

Cái giá thứ hai lớn hơn. Tụi mình giả lập một server lấy khóa xong thì chết, khóa có hạn 500 mili giây. Không ai mở khóa, nên cả 50 request đứng chờ tới khi khóa tự hết hạn. Sau đó một request lấy khóa mới, gửi một query, và mọi thứ chạy lại, không có lỗi nào. Nhưng p95 là khoảng 533 mili giây, chậm gần 4 lần so với không khóa. Có một lần đo lên tới 747, vì phía gửi request nhận trả lời trễ, server vẫn xong ở khoảng 527. Nếu để hạn 10 giây thì người dùng chờ 10 giây.

## Slide 14

Vậy khi nào nên dùng? Khi có nhiều server, key nóng và query nặng. Nhớ đặt PX dài hơn query chậm nhất một chút thôi, vì đó là thời gian mọi người phải chờ nếu server chết. Nếu chỉ có một vài server thì gom trong RAM là đủ. Query nhẹ thì khỏi cần khóa. Còn nếu dữ liệu cũ vài giây vẫn dùng được, thì trả bản cũ rồi làm mới phía sau, không ai phải chờ. Hai cách này tụi mình không đo, chỉ suy ra từ cách chúng hoạt động.

## Slide 15

Trả lời câu hỏi đầu bài: khóa Redis giảm từ 50 query còn 1, và p95 từ khoảng 136 xuống 28 mili giây. Đổi lại, nếu server giữ khóa chết thì mọi người chờ hết hạn khóa. Kết quả này đo trên một máy, một Redis, và 50 request tới cùng lúc. Qua mạng thật thì số mili giây sẽ khác. Code và log nằm trong repo, chạy một lệnh là đo lại được. Cảm ơn mọi người.
