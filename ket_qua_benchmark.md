# KẾT QUẢ BENCHMARK

- Số nhịp mỗi lần chạy: **3000**
- 1 nhịp giao diện ≈ **110 ms**
- Dữ liệu thô: `ket_qua_benchmark.csv`

## Tổng hợp theo số xe

| Vật cản | Xe | Đơn (TB ± σ) | Đơn/1000 nhịp | TG giao TB (nhịp) | Né/lập lại | Va chạm | Chạm VC | RFID OK |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bật | 4 | 199.7 ± 6.2 | 66.6 | 54.4 | 49.0 | 0 | 0 | 599 |
| Bật | 8 | 370.3 ± 14.4 | 123.4 | 59.3 | 94.0 | 0 | 0 | 1111 |
| Bật | 12 | 521.7 ± 1.9 | 173.9 | 63.7 | 122.7 | 0 | 0 | 1565 |
| Bật | 16 | 593.7 ± 6.6 | 197.9 | 74.3 | 153.3 | 0 | 0 | 1781 |
| Tắt | 4 | 352.7 ± 1.7 | 117.6 | 32.8 | 0.0 | 0 | 0 | 1058 |
| Tắt | 8 | 638.7 ± 2.9 | 212.9 | 36.4 | 0.0 | 0 | 0 | 1916 |
| Tắt | 12 | 849.3 ± 4.5 | 283.1 | 41.1 | 0.0 | 0 | 0 | 2548 |
| Tắt | 16 | 1003.0 ± 16.6 | 334.3 | 46.5 | 0.0 | 0 | 0 | 3009 |

## Nhận xét nhanh

- Va chạm và chạm vật cản phải bằng **0** ở mọi cấu hình.
- Khi bật vật cản, số lần lập lại lộ trình tăng nhưng năng suất vẫn giữ được.
- RFID xác nhận đủ số đơn giao, không có đơn lệch thẻ.
