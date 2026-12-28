[課程首頁](../README.md)　／　02 · 15 分鐘

# 部署 5G 核心網與基地台

路口設備還沒上線。先把核心網和基地台接起來，讓下一章的攝影機有地方註冊。本章的驗收點是 **gNB 收到 AMF 的 NG Setup 回應**。

## 1. 取得實驗設定

在終端機 A 下載 [free5GC Compose v4.3.0](https://github.com/free5gc/free5gc-compose/tree/v4.3.0)。這個標籤固定了實驗的設定檔。若已下載，直接進入原目錄。

```bash
cd "$HOME"
git clone --depth 1 --branch v4.3.0 https://github.com/free5gc/free5gc-compose.git
cd "$HOME/free5gc-compose"
docker compose config --services
docker compose config --images
```

找出 `free5gc-amf`、`free5gc-smf`、`free5gc-upf`、`free5gc-webui` 和 `ueransim`。前三個處理接取、工作階段與封包轉送，後兩個分別提供訂戶管理及無線端模擬。Compose 標籤與各映像的版本號可以不同，請保留實際使用的映像清單。

> [!NOTE]
> 這份設定會在主機發布 Webconsole 等服務的連接埠。請使用隔離的實驗主機，確認安全群組未向外部開放這些服務。只需透過 Session Manager 操作。

## 2. 啟動核心網

本次只啟動模擬 5G 無線接取需要的服務，略過其他接取方式。Compose 會一併啟動相依的資料庫及網路功能。

```bash
docker compose up -d db free5gc-nrf free5gc-webui free5gc-upf
docker compose up -d free5gc-amf free5gc-smf free5gc-ausf free5gc-udm free5gc-udr free5gc-nssf free5gc-pcf free5gc-chf free5gc-nef
docker compose ps -a
curl -sS -o /dev/null -w 'Webconsole HTTP %{http_code}\n' http://127.0.0.1:5000/
```

等服務啟動後再檢查一次。預期能看到選定的服務持續執行，Webconsole 回傳 2xx 或重新導向。若容器退出，先讀取對應日誌。

```bash
docker compose logs --tail=50 free5gc-nrf free5gc-amf free5gc-smf free5gc-upf
```

如果 UPF 無法建立 GTP 介面，請先回到 [01 的核心模組檢查](../01-environment-setup/README.md)。如果核心網功能在 NRF 就緒前退出，確認 NRF 已正常執行，再重跑上方啟動命令。

## 3. 讓基地台接入核心網

```bash
docker compose up -d ueransim
docker compose logs --tail=40 ueransim
docker compose logs --tail=40 free5gc-amf
docker compose images
```

在 gNB 日誌尋找 `NG Setup procedure is successful` 或同義訊息，並在 AMF 日誌對照同一時間收到的 NG Setup 請求。訊息文字可能隨映像版本略有差異。

| 觀察結果 | 下一步 |
| --- | --- |
| gNB 完成 NG Setup | 記下時間，繼續第 03 章 |
| gNB 持續重試 SCTP 連線 | 確認主機支援 SCTP、AMF 正常執行，並核對 `config/gnbcfg.yaml` 的 AMF 位址 |
| AMF 已就緒但 gNB 先前連線失敗 | 在啟動 UE 前執行 `docker compose restart ueransim`，重查本次日誌 |

## 想一想

現在所有容器都在執行，為什麼還看不到攝影機的 IP？

<details>
<summary>查看解答</summary>

目前 `ueransim` 服務只啟動了 `nr-gnb`。基地台與 AMF 已能交換控制訊息，攝影機端的 `nr-ue` 要到下一章才會啟動。

</details>

**完成檢查**　Webconsole 可連線，gNB 已完成 NG Setup。保留容器並讓終端機 A 停在 `$HOME/free5gc-compose`。

[← 上一章](../01-environment-setup/README.md)　·　[下一章　確認 UE 註冊與 PDU 工作階段 →](../03-5g-connectivity/README.md)
