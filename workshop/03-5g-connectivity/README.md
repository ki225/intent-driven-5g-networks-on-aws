[課程首頁](../README.md)　／　03 · 15 分鐘

# 確認 UE 註冊與 PDU 工作階段

路口 A 的攝影機準備上線了。你會先建立測試訂戶，再啟動 UE，最後找出攝影機要用的資料通道。請記下介面名稱與 IP，第 04 章會用它們發送流量。

## 1. 開啟 free5GC Webconsole

如已有活動提供的私有入口，直接前往步驟 2。否則在**自己電腦的 Bash 終端機**設定區域與執行個體 ID，啟動 [Session Manager 連接埠轉送](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-sessions-start.html#sessions-start-port-forwarding)。

```bash
read -rp 'AWS Region: ' REGION
read -rp 'EC2 instance ID: ' INSTANCE_ID
aws ssm start-session --region "$REGION" --target "$INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["5000"],"localPortNumber":["15000"]}'
```

保留這個終端機，在本機瀏覽器開啟 [http://127.0.0.1:15000](http://127.0.0.1:15000)。使用本次實驗的管理帳號登入。若自行建立全新環境，請參閱 [free5GC 的 Webconsole 指南](https://free5gc.org/guide/Webconsole/Create-Subscriber-via-webconsole/)。

## 2. 建立路口攝影機的訂戶資料

在 **Subscribers** 搜尋 `208930000000001`。已有相同訂戶時先核對資料，避免重複建立。若沒有，選 **Create**，依 [本版本的 UE 設定](https://github.com/free5gc/free5gc-compose/blob/v4.3.0/config/uecfg.yaml) 填寫。

| 表單欄位 | 本次實驗的值 |
| --- | --- |
| PLMN | MCC `208`、MNC `93` |
| UE ID / SUPI | `imsi-208930000000001`。若欄位已加上前綴，只輸入缺少的部分 |
| Authentication | 與本機 `config/uecfg.yaml` 的 `key`、`opType`、`op`、`amf` 一致。此範例使用 OPc |
| S-NSSAI | SST `1`，分別加入 SD `010203` 與 `112233` |
| DNN | 兩個切片均使用 `internet`，允許 IPv4 |

其餘欄位沿用實驗預設，確認上行速率上限能容納 1.2 Mbit/s，然後儲存。只使用實驗訂戶資料，不要將認證欄位放入截圖或實驗報告。

## 3. 啟動一台 UE

在 **EC2 終端機 A** 執行。讓 UE 在容器內背景運行，將它的輸出與基地台日誌分開。每個容器只啟動一次這個 UE。

```bash
cd "$HOME/free5gc-compose"
docker compose exec -d ueransim sh -c 'exec ./nr-ue -c ./config/uecfg.yaml > /tmp/camera.log 2>&1'
docker compose exec -T ueransim tail -n 35 /tmp/camera.log
```

等待幾秒再執行最後一行。依序尋找以下證據。

| 日誌關鍵字或同義訊息 | 代表什麼 |
| --- | --- |
| `Registration accept` 或 `Registration is successful` | 核心網接受這台 UE 註冊 |
| `PDU Session Establishment Accept` | 資料工作階段已建立 |
| `TUN interface` 與 IPv4 位址 | 應用程式可透過該介面送出封包 |

## 4. 選出正確的資料通道

```bash
docker compose exec -T ueransim ip -o -4 addr show
```

預設 UE 請求兩個工作階段。依 [SMF 位址池設定](https://github.com/free5gc/free5gc-compose/blob/v4.3.0/config/smfcfg.yaml)，這次使用 SD `010203` 對應的 `10.60.0.0/16`。請按位址找介面，介面編號可能不同。

```text
示意輸出，實際位址由核心網分配
2: eth0       inet 10.100.200.9/24
3: uesimtun0  inet 10.60.0.1/32
4: uesimtun1  inet 10.61.0.1/32
```

這個例子要記錄 `uesimtun0` 和 `10.60.0.1`。如果只有 `eth0`，請先檢查 UE 日誌。註冊被拒時核對訂戶與認證設定。註冊成功卻沒有 `10.60.x.x` 時，檢查 DNN、切片與 SMF 日誌。修正後可在這台專用主機重啟 `ueransim`、確認 gNB 重新接入，再執行步驟 3。

## 想一想

為什麼不直接用 `eth0` 測試交通中心的 IP？

<details>
<summary>查看解答</summary>

`eth0` 直接連到容器網路。即使測試成功，封包也可能繞過 UE 通道與 UPF。使用 [UERANSIM 的 TUN 介面](https://github.com/aligungr/UERANSIM/wiki/Usage) 才能驗證指定工作階段。

</details>

**完成檢查**　你已取得註冊成功的證據，並記下屬於本輪的 `10.60.x.x` 位址與 TUN 介面。請保持 UE 運行。

[← 上一章](../02-deployment/README.md)　·　[下一章　發送城市情境流量 →](../04-city-traffic/README.md)
