# K8s 迁移 POC 完整复盘文档

> **项目**：向量数据库 Qdrant 从 Podman 容器迁移到 K8s StatefulSet  
> **环境**：VirtualBox VM (Ubuntu 22.04) + kubeadm + Docker + Flannel  
> **时间**：2026-05-28  
> **结果**：✅ 数据零丢失，`second_brain` collection 355 points 完整恢复  

---

## 一、环境搭建时间线

| 时间 | 动作 | 问题 | 解决 |
|------|------|------|------|
| 08:30 | VirtualBox 创建 VM | KVM 半虚拟化导致内核崩溃 | 改为 **VT-x/AMD-V** |
| 08:45 | Ubuntu 22.04 Server 安装 | 无 | 标准安装，勾选 OpenSSH |
| 09:00 | SSH 连接配置 | 初始连接被拒绝 | 确认 SSH 服务启动 |
| 09:15 | K3s 安装尝试 | 网络不通，镜像拉取失败 | **放弃 K3s，改 kubeadm** |
| 09:30 | kubeadm + Docker 安装 | Docker GPG 密钥下载失败 | 用阿里云 apt 源 |
| 10:00 | 阿里云镜像源配置 | containerd 版本不兼容 CRI v1 | **改用 Docker + cri-dockerd** |
| 10:30 | cri-dockerd 配置 | systemd socket 激活失败 | 重写 service 文件，用 **unix socket** |
| 11:00 | kubeadm init | swap 未关闭导致 kubelet 崩溃 | `swapoff -a` + 永久禁用 |
| 11:30 | 端口占用 | 之前尝试残留进程 | `kubeadm reset -f` + 清理 |
| 12:00 | Flannel CNI 安装 | `subnet.env` 文件缺失 | **手动创建 `/run/flannel/subnet.env`** |
| 12:30 | Qdrant 镜像导入 | Docker Hub 被墙，镜像拉取失败 | **WSL2 导出镜像 → VM `docker load`** |
| 13:00 | Qdrant StatefulSet 部署 | 控制平面污点导致 Pod 无法调度 | `kubectl taint nodes --remove` |
| 13:30 | 数据导入 PVC | `kubectl cp` 路径错误 | 确认解压后的 `collections/` 目录结构 |
| 14:00 | 数据验证 | 端口转发随 Pod 重建崩溃 | 重新建立 `kubectl port-forward` |
| **14:30** | **验证成功** | `curl /collections` → `second_brain` ✅ | - |

---

## 二、核心技术栈

```
宿主机 Windows 11
└── VirtualBox 7.2.8
    └── Ubuntu 22.04 Server VM (8G RAM, 4核, 60G磁盘)
        ├── Docker 29.5.2 (with cri-dockerd 0.3.4)
        ├── kubeadm v1.28.0
        ├── kubelet v1.28.2
        ├── kubectl v1.28.2
        ├── Helm 3.21.0
        └── Kubernetes Cluster (单节点控制平面)
            ├── Flannel CNI (v0.28.4)
            ├── Qdrant StatefulSet (v1.18.0)
            │   └── PVC: hostPath PV 1Gi
            └── Service: NodePort 30333
```

---

## 三、关键配置文件归档

### 3.1 kubeadm 初始化配置

```yaml
# init-config.yaml
apiVersion: kubeadm.k8s.io/v1beta3
kind: InitConfiguration
bootstrapTokens:
- groups:
  - system:bootstrappers:kubeadm:default-node-token
  token: abcdef.0123456789abcdef
  ttl: 24h0m0s
  usages:
  - signing
  - authentication
localAPIEndpoint:
  advertiseAddress: 192.168.1.77
  bindPort: 6443
nodeRegistration:
  criSocket: unix:///var/run/cri-dockerd.sock
  name: k3s-lab
  taints: []  # 生产环境保留，测试环境移除
---
apiVersion: kubeadm.k8s.io/v1beta3
kind: ClusterConfiguration
imageRepository: registry.cn-hangzhou.aliyuncs.com/google_containers
kubernetesVersion: v1.28.0
networking:
  dnsDomain: cluster.local
  podSubnet: 10.244.0.0/16
  serviceSubnet: 10.96.0.0/12
---
apiVersion: kubeproxy.config.k8s.io/v1alpha1
kind: KubeProxyConfiguration
mode: ipvs
```

### 3.2 cri-dockerd systemd 服务

```ini
# /etc/systemd/system/cri-docker.service
[Unit]
Description=CRI Docker Adapter
After=network.target docker.service
Requires=docker.service

[Service]
Type=simple
ExecStart=/usr/local/bin/cri-dockerd   --container-runtime-endpoint unix:///var/run/cri-dockerd.sock   --network-plugin=cni   --pod-infra-container-image=registry.cn-hangzhou.aliyuncs.com/google_containers/pause:3.9
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

### 3.3 Qdrant StatefulSet (带 PVC)

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: qdrant
spec:
  serviceName: qdrant
  replicas: 1
  selector:
    matchLabels:
      app: qdrant
  template:
    metadata:
      labels:
        app: qdrant
    spec:
      containers:
      - name: qdrant
        image: qdrant/qdrant:v1.18.0
        imagePullPolicy: Never
        ports:
        - containerPort: 6333
        - containerPort: 6334
        volumeMounts:
        - name: data
          mountPath: /qdrant/storage
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: qdrant-data
---
apiVersion: v1
kind: Service
metadata:
  name: qdrant
spec:
  type: NodePort
  selector:
    app: qdrant
  ports:
  - port: 6333
    targetPort: 6333
    nodePort: 30333
```

### 3.4 手动 PV/PVC

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: qdrant-pv
spec:
  capacity:
    storage: 1Gi
  accessModes:
    - ReadWriteOnce
  hostPath:
    path: /var/lib/qdrant-data
  storageClassName: ""
  claimRef:
    name: qdrant-data
    namespace: default
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: qdrant-data
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: ""
  volumeName: qdrant-pv
```

---

## 四、数据迁移流程

```
WSL2 Podman 环境                    VirtualBox K8s 环境
    │                                    │
    ├─ qdrant/qdrant:latest             ├─ qdrant/qdrant:v1.18.0 (docker load)
    │   (v1.18.0)                       │
    ├─ /root/qdrant_data/               ├─ /var/lib/qdrant-data (hostPath PV)
    │   ├── collections/                │   ├── collections/
    │   │   └── second_brain/         │   │   └── second_brain/
    │   ├── aliases/                   │   ├── aliases/
    │   └── raft_state.json            │   └── raft_state.json
    │                                    │
    └─ podman save → tar.gz            └─ docker load + kubectl cp
```

---

## 五、验证结果

```bash
# 集群状态
kubectl get nodes
# NAME      STATUS   ROLES           AGE   VERSION
# k3s-lab   Ready    control-plane   4h    v1.28.2

# Qdrant Pod
kubectl get pods
# NAME       READY   STATUS    RESTARTS   AGE
# qdrant-0   1/1     Running   0          2h

# 数据验证
curl http://localhost:6333/collections
# {"result":{"collections":[{"name":"second_brain"}]},"status":"ok"}

curl http://localhost:6333/collections/second_brain
# points_count: 355, vectors_size: 1024, distance: Cosine
```

---

## 六、踩坑清单（面试素材）

| 序号 | 问题 | 根因 | 解决方案 | 面试话术 |
|------|------|------|---------|---------|
| 1 | K3s 离线镜像导入繁琐 | containerd 镜像管理复杂 | 改用 kubeadm + Docker | "评估后选择更成熟的方案" |
| 2 | containerd CRI v1 不兼容 | 版本太旧 | 升级到 cri-dockerd | "容器运行时版本兼容性检查" |
| 3 | kubelet 因 swap 崩溃 | K8s 默认禁用 swap | swapoff -a | "了解 K8s 的系统要求" |
| 4 | 控制平面污点阻止调度 | 安全机制 | 测试环境移除污点 | "区分生产与测试环境配置" |
| 5 | Flannel subnet.env 缺失 | CNI 初始化顺序 | 手动创建文件 | "网络插件的底层原理" |
| 6 | Docker Hub 被墙 | 网络策略 | WSL2 镜像导出导入 | "离线环境的镜像管理策略" |
| 7 | 端口转发随 Pod 重建崩溃 | 容器 ID 变化 | 重新建立或改用 NodePort | "K8s 服务暴露方式的选择" |

---

## 七、生产环境差异（礼来场景）

| 维度 | 本地 VM 测试 | 阿里云 ACK 生产 |
|------|-------------|----------------|
| 容器运行时 | Docker + cri-dockerd | containerd（阿里云优化版） |
| 网络 | Flannel + NodePort | Terway（阿里云 VPC CNI）+ SLB |
| 存储 | hostPath PV | 阿里云云盘 CSI / NAS |
| 镜像仓库 | 离线导入 | ACR（企业版）+ 镜像扫描 |
| 高可用 | 单节点 | 多可用区 + Master 三副本 |
| 监控 | 无 | ARMS + Prometheus + Grafana |

---

*文档生成时间：2026-05-28 20:51*  
*适用场景：礼来制药二面技术演示 + 项目复盘*
