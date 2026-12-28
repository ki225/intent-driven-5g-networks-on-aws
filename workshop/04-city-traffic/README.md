[課程首頁](../README.md)　／　04 · 15 分鐘

# 發送城市情境流量

交通中心要驗收路口 A 的攝影機。現在它已經取得 UE 位址，你要讓它傳送 30 秒的模擬影像流量，再用交通中心收到的數據決定能否驗收。

**本輪條件**　使用 UDP 上行，目標發送速率為 1.2 Mbit/s。接收端全程平均速率至少達到 1.0 Mbit/s 才算達標。用 [iperf3](https://software.es.net/iperf/invoking.html) 產生定速封包，不需要攝影機或影片檔。

```text
終端機 A                                                        終端機 B
攝影機 → UE 的 TUN 介面 → 模擬 gNB → UPF → 主機的 br-free5gc → 交通中心
         10.60.x.x                                      UDP 5201
```

## 1. 讓交通中心開始接收

在 **EC2 終端機 B** 執行。接收端只監聽本次實驗的 Docker 橋接位址。先看位址是否存在，再啟動伺服器。

```bash
ip -4 addr show dev br-free5gc
DN_IP=$(ip -o -4 addr show dev br-free5gc | awk 'NR==1 {split($4,a,"/"); print a[1]}')
echo "$DN_IP"
```

預設通常是 `10.100.200.1`。如果沒有位址，回到第 02 章檢查 Compose 網路。記下實際位址，再執行以下命令。

```bash
iperf3 -s -B "${DN_IP:?Missing bridge address}" -p 5201
```

看到 `Server listening on 5201` 後，讓終端機 B 保持開啟。iperf3 使用 TCP 建立測試控制連線，測試資料使用 UDP，兩者都須能從實驗網路抵達接收端。

## 2. 將發送端綁定到攝影機

回到 **EC2 終端機 A**。輸入第 03 章記下的介面、UE 位址和步驟 1 的接收端位址。IP 不含 `/32` 或 `/24`。

```bash
cd "$HOME/free5gc-compose"
read -rp 'UE interface (e.g. uesimtun0): ' UE_IF
read -rp 'UE IPv4 (10.60.x.x): ' UE_IP
read -rp 'Receiver IPv4 (e.g. 10.100.200.1): ' DN_IP
UE_PID=$(docker inspect -f '{{.State.Pid}}' "$(docker compose ps -q ueransim)")
sudo nsenter -t "${UE_PID:?UE container missing}" -n ip -4 addr show dev "$UE_IF"
sudo nsenter -t "$UE_PID" -n ip route get "$DN_IP" from "$UE_IP" oif "$UE_IF"
```

`nsenter -n` 讓主機上的工具使用 UERANSIM 容器的網路。核對第一段輸出有你輸入的 UE 位址，第二段路由的 `dev` 指向同一個 `uesimtun` 介面。若路由不可達或介面不符，請先查下方排錯表。

## 3. 發送一輪上行流量

在 **終端機 A** 執行一次，切換到 **終端機 B** 觀察每秒收到的資料。保留兩邊完整輸出。

```bash
date -u
sudo nsenter -t "$UE_PID" -n iperf3 -c "$DN_IP" -p 5201 \
  -B "$UE_IP" --bind-dev "$UE_IF" \
  -u -b 1200K -l 1200 -t 30 -i 1 --get-server-output
```

| 參數 | 在本次實驗的用途 |
| --- | --- |
| `-B`、`--bind-dev` | 指定 UE 位址與通道，避免直接走一般容器網路 |
| `-u -b 1200K` | 產生目標速率為 1,200,000 bit/s 的 UDP 流量 |
| `-l 1200` | 每個 UDP 資料報使用 1,200 bytes |
| `-t 30 -i 1` | 持續 30 秒，每秒顯示一次統計 |
| `--get-server-output` | 測試結束時將接收端輸出帶回終端機 A |

## 4. 驗收這次服務

先確認終端機 A 的本機來源位址與 UE 位址一致，再到終端機 B 看完整 30 秒的摘要。UPF 會進行來源位址轉換，因此接收端可能看到 UPF 的位址。請用測試時間與連接埠對照同一輪紀錄。

以下為簡化的示意輸出，實測數字會隨環境改變。

```text
Interval          Bitrate         Jitter      Lost/Total Datagrams
0.00-30.00 sec    1.20 Mbits/sec  0.000 ms      0/3750 (0%)      sender
0.00-30.00 sec    1.19 Mbits/sec  0.340 ms     30/3750 (0.8%)    receiver
```

這一輪的 **receiver 為 1.19 Mbit/s，達標**。第 00 章只設定了速率門檻，仍應記錄遺失率與抖動，供後續分析。不要用 `sender` 數值或某一秒的峰值代表整輪結果。

將本次數據填入下表。若輸出使用 Kbit/s，1,000 Kbit/s 等於 1 Mbit/s。

| 測試時間 UTC | UE 位址 / 介面 | 發送速率 | 接收速率 | 遺失率 | 判定與理由 |
| --- | --- | ---: | ---: | ---: | --- |
| 自行填寫 | | | | | |

## 想一想

三台攝影機都設定為 1.2 Mbit/s。依照同一個驗收條件，哪些可以簽收？

| 路口 | 發送端 | 接收端 | 觀測期間 |
| --- | ---: | ---: | --- |
| A | 1.20 Mbit/s | 1.00 Mbit/s | 完整 30 秒 |
| B | 1.20 Mbit/s | 950 Kbit/s | 完整 30 秒 |
| C | 1.20 Mbit/s | 無摘要 | 只取得發送端紀錄 |

<details>
<summary>查看解答</summary>

A 剛好達標。B 的接收速率換算後為 0.95 Mbit/s，低於門檻。C 缺少接收端證據，先標為「無法判定」並重測。缺少紀錄和量到零流量是兩種不同狀況。

</details>

## 遇到問題時

| 現象 | 檢查方式 |
| --- | --- |
| 找不到介面、來源位址或 PID | UE 重啟後可能改變。回到第 03 章重查，再從步驟 2 取得新的 PID |
| 只有 `eth0` 或路由查詢失敗 | 確認對應的 PDU 工作階段仍存在，檢查 UERANSIM 的通道及路由設定，保留介面綁定 |
| 連線被拒或逾時 | 核對 B 的監聽位址、連接埠與 UPF 轉送狀態。先確認 TCP 控制連線能建立 |
| 發送端有數據但接收端無摘要 | 等測試結束，核對 B 的 UDP 統計及測試時間，再檢查 UPF 和主機防火牆是否允許實驗網段的流量 |

**完成檢查**　你已從 UE 通道送出情境流量，並能用當輪接收端的證據說明結果。未達標也是有效的實驗結果，請保留原始紀錄。

在終端機 B 按 `Ctrl+C` 停止接收端。若要重測，從步驟 1 再次開始。完成本次工作坊後，請回課程首頁執行清理。

[← 上一章](../03-5g-connectivity/README.md)　·　[結束實驗並清理資源 →](../README.md#暫停與清理)
