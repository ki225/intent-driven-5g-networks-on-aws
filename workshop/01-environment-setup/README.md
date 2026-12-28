[課程首頁](../README.md)　／　01 · 10 分鐘

# 準備 AWS 實驗環境

你將在一台 Amazon EC2 上同時執行核心網、基地台、攝影機與接收端。本章先確認主機具備建立 5G 通道的能力，避免到發送流量時才發現核心模組沒有載入。

## 1. 取得實驗主機

若參加工作坊，請向主辦單位取得 AWS 區域、執行個體 ID 與實驗帳號。自行練習時，請使用一台符合以下條件的專用主機。這份教材從已備妥的主機開始，主機建置時間另計。

| 項目 | 本次實驗使用的環境 |
| --- | --- |
| 作業系統 | x86_64 Linux，Bash，具備 sudo 權限，兩個終端機使用同一個帳號 |
| 核心功能 | 與目前核心相容的 gtp5g、SCTP、TUN，並啟用 IPv4 封包轉送 |
| 容器 | Docker Engine 與 Compose v2 或相容版本，實驗帳號能執行 Docker |
| 工具 | Git、iproute2、nsenter、支援 `--bind-dev` 的 iperf3、curl |
| 連線 | 可透過 AWS Systems Manager Session Manager 登入，主機可下載 GitHub 程式碼與 Docker Hub 映像 |
| 網段 | 實驗保留 `10.100.200.0/24`、`10.60.0.0/16`、`10.61.0.0/16`，不得與現有路由或 Docker 網路重疊 |

核對 [free5GC Compose v4.3.0 的環境要求](https://github.com/free5gc/free5gc-compose/tree/v4.3.0#prerequisites) 與 [gtp5g 安裝說明](https://github.com/free5gc/gtp5g)。一般 Linux 映像可能需要先安裝匹配的核心標頭與模組。請勿在已承載其他核心網的主機上練習。

## 2. 開啟兩個終端機

在 AWS 管理主控台選擇正確區域。進入 **EC2 → Instances**，選取指定執行個體，再選 **Connect → Session Manager → Connect**。重複一次，將兩個分頁分別標為 A 與 B。

- **終端機 A** 用來部署、啟動 UE 與傳送流量。
- **終端機 B** 留給第 04 章的接收端。

在兩個分頁分別執行 `hostname` 和 `whoami`。兩邊應顯示相同主機與帳號。請勿為此實驗對公網開放 Webconsole 或 iperf3 連接埠。

## 3. 在終端機 A 檢查環境

如目前使用其他 shell，先輸入 `bash`。下列命令會要求 Linux 載入已安裝的模組。

```bash
uname -rm
docker info --format '{{.ServerVersion}}'
docker compose version
command -v git ip nsenter curl iperf3
iperf3 --help | grep -- --bind-dev
sudo modprobe gtp5g
sudo modprobe sctp
sudo modprobe tun
test -c /dev/net/tun && echo "TUN ready"
sysctl net.ipv4.ip_forward
ip -4 route
docker network ls
```

**預期結果**　Docker 回傳版本，五個工具均有路徑，iperf3 支援介面綁定，模組載入時沒有錯誤，最後能看到 `TUN ready` 和 `net.ipv4.ip_forward = 1`。若主機已有自訂 Docker 網路，用 `docker network inspect 網路名稱` 檢查其子網。

> [!IMPORTANT]
> 如果 `modprobe gtp5g` 顯示找不到模組，請核對 `uname -r` 與已安裝模組對應的核心版本。完成主機準備後再繼續。Docker 能執行仍不足以保證 UPF 能建立資料路徑。

## 4. 準備 Webconsole 連線

第 03 章要在瀏覽器建立一筆測試訂戶。使用活動提供的私有入口，或在**自己的電腦**準備已設定的 AWS CLI、[Session Manager 外掛](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) 與該執行個體的連接埠轉送權限。實際轉送命令在第 03 章。

## 想一想

主機可以下載映像、Docker 也正常，為什麼還要檢查 `/dev/net/tun`？

<details>
<summary>查看解答</summary>

UERANSIM 會為資料工作階段建立 TUN 介面。缺少它時，容器仍可能啟動，但應用程式沒有對應的 UE 通道可用。

</details>

**完成檢查**　兩個終端機連到同一台主機，預檢結果符合要求，並已確認實驗網段可用。

[← 上一章](../00-introduction/README.md)　·　[下一章　部署 5G 核心網與基地台 →](../02-deployment/README.md)
