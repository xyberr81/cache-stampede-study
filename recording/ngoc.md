# Ngoc (slide 6–10, khoảng 2:40)

## Slide 6

Mình là Ngoc, mình nói tiếp. Request lấy được khóa thì chạy query, ghi kết quả vào Redis, rồi mở khóa. 49 request kia chờ 10 mili giây rồi đọc lại Redis, chưa có thì chờ tiếp. Trong các lần đo của tụi mình, request nào cũng chờ đúng hai lượt. Nên chúng chậm hơn request giữ khóa một chút, nhưng không gửi query nào. Chỗ dễ sai nhất là bước mở khóa.

## Slide 7

Khóa chỉ là một key, nên muốn mở khóa thì xóa key đó đi. Redis có lệnh DEL để xóa key. Nhưng gọi thẳng DEL thì có lúc xóa nhầm. Giả sử request A chạy query lâu hơn 2 giây. Redis tự xóa khóa của A, và B lấy được khóa mới. Lúc này A mới xong và gọi DEL, nó xóa luôn khóa của B, rồi request khác lại chui vào được.

Đây là lúc cần mã ngẫu nhiên. Tài liệu Redis dùng một đoạn Lua ngắn: đọc khóa, đúng mã của mình thì mới xóa. Redis chạy cả đoạn này một lần, không ai chen vào giữa được. Từ Redis 8.4 thì có sẵn lệnh DELEX làm việc này, tụi mình dùng bản 7.4 nên vẫn cần Lua.

## Slide 8

Hai bên chỉ khác một chỗ: khi miss thì hỏi PostgreSQL luôn, hay lấy khóa trước. Còn lại giống hệt nhau: cùng hai process Node, cùng dữ liệu, cùng 50 request. Trước mỗi lần đo, tụi mình chờ key hết hạn thật trong Redis. Đo 7 lần, đổi thứ tự để không bên nào được lợi vì chạy sau. Số query thì lấy từ thống kê của chính PostgreSQL.

## Slide 9

Đây là một lần chạy không khóa. Mỗi thanh là một request, xếp từ nhanh tới chậm. Màu cam nghĩa là request đó có gửi query, ở đây là cả 50. p50 là mốc mà một nửa số request đã xong, khoảng 80 mili giây. p95 là mốc mà 95 phần trăm đã xong, khoảng 136. Tụi mình nhìn p95, vì khi phải xếp hàng thì người cuối hàng mới là người chờ lâu nhất.

## Slide 10

Số trên slide là lần đo nhóm dùng trong báo cáo. Còn đây là clip mình chạy lại phép đo đó trên máy mình bằng lệnh npm run demo, chưa tới 20 giây, đủ 7 lần. Máy khác nên số mili giây cũng khác. Cột NO LOCK gần như lần nào cũng 50 query. Lần nào ít hơn là do vài request đọc Redis trễ, lúc đó đã có request khác ghi kết quả vào cache rồi. Còn cột REDIS LOCK thì lần nào cũng đúng 1. Cột cuối là trường hợp server giữ khóa bị chết, lát nữa tụi mình quay lại. Bên dưới là trung vị của 7 lần, trong ngoặc là lần thấp nhất và cao nhất.

Còn khóa giúp được bao nhiêu và cái giá phải trả là gì, Huong sẽ trình bày.
