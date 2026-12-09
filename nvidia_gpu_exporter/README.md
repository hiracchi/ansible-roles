# nvidia_gpu_exporter Role

`nvidia_gpu_exporter` は `nvidia-smi` のメトリクス（GPU使用率、VRAM使用量、温度、電力等）を Prometheus 形式で公開する Exporter です。本 Role は NVIDIA GPU 搭載ノードにセットアップを行います。

---

## 役割

- `nvidia_gpu_exporter` バイナリのダウンロード・配置
- systemd サービスの作成・起動 (デフォルトポート: `9835`)

---

## 前提条件

- 対象ノードに NVIDIA ドライバーおよび `nvidia-smi` コマンドがインストールされていること。

---

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
| :--- | :--- | :--- |
| `nvidia_gpu_exporter_version` | `"1.2.1"` | インストールする Exporter のバージョン |
| `nvidia_gpu_exporter_port` | `9835` | メトリクス公開用ポート番号 |
| `nvidia_gpu_exporter_user` | `"root"` | 実行ユーザー (`nvidia-smi` 実行のため通常 root) |

---

## Playbook での使用例

```yaml
- name: Setup NVIDIA GPU Exporter
  hosts: nvidia_nodes
  become: true
  roles:
    - role: nvidia_gpu_exporter
```
