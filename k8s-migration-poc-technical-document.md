# K8s 云迁移实战 POC 技术文档

> **项目背景**：为礼来制药（Lilly）AWS→阿里云 K8s 迁移岗位做技术储备  
> **核心目标**：验证向量数据库从单机容器到 K8s StatefulSet 的迁移可行性，确保数据零丢失  
> **实验环境**：WSL2 Ubuntu 22.04 + Podman (rootful) + K3s v1.29.4  
> **执行时间**：2026-05-26  
> **执行人**：[你的名字]

---

## 一、环境架构

```
┌─────────────────────────────────────────────────────────────┐
│  Windows 11 宿主机                                          │
│  Intel Core i9-14900KF / 32GB RAM / AMD RX 7900 XTX         │
├─────────────────────────────────────────────────────────────┤
│  WSL2 Ubuntu 22.04                                          │
│  ├─ Podman (rootful mode, systemd 集成)                    │
│  │   ├─ K3s Server (v1.29.4-k3s1)                         │
│  │   │   ├─ containerd (CRI)                              │
│  │   │   ├─ kubelet                                       │
│  │   │   └─ kube-proxy (iptables/ipvs)                   │
│  │   │                                                      │
│  │   └─ 实验容器栈 (已停止)                                │
│  │       ├─ Dify 1.14.0 (docker-compose project=docker)    │
│  │       ├─ Qdrant (latest)                               │
│  │       ├─ Milvus 2.6.9 + Attu                           │
│  │       ├─ Xinference                                    │
│  │       ├─ OpenClaw                                      │
│  │       └─ Hermes Agent                                  │
│  │                                                          │
│  └─ Ollama (宿主机二进制，未容器化)                        │
│      └─ Qwen2.5:7b / Qwen3 / Qwen3-coder / Qwen3.6        │
└─────────────────────────────────────────────────────────────┘
```

---

## 二、迁移对象清单

| 服务 | 类型 | 数据量级 | 持久化方式 | 迁移优先级 |
|------|------|----------|-----------|-----------|
| **Qdrant** | 向量数据库 | 3.5M | bind mount (/root/qdrant_data) | **P0** |
| Dify | LLM 编排平台 | 310M | bind mount (/var/lib/dify) | P1 |
| Milvus | 向量数据库 | 待确认 | bind mount | P1 |
| OpenClaw | Agent 框架 | 104M | Podman volume | P2 |
| Xinference | 模型推理 | 待确认 | 容器内（未持久化） | P2 |
| Hermes Agent | Agent 框架 | 7.5M | Podman volume + C盘 bind | P2 |

---

## 三、备份策略与执行

### 3.1 备份目录结构

```
/mnt/f/backup/k8s-lab-20260526/
├── volumes/
│   ├── dify-all.tar.gz              (77M)   # Dify 全栈数据
│   ├── dify-weaviate.tar.gz         (2.1M)  # Weaviate 向量数据
│   ├── qdrant.tar.gz                (3.5M)  # Qdrant 向量库
│   ├── milvus.tar.gz                (122K)  # Milvus 数据
│   ├── milvus-configs.tar.gz        (285B)  # Milvus 配置
│   ├── openclaw-podman_openclaw-data.tar.gz    (104M)
│   ├── openclaw-podman_openclaw-workspace.tar.gz (88B)
│   ├── hermes-agent-opt-data.tar.gz (7.5M)
│   └── hermes-agent-c-drive.tar.gz  (0B)    # 空，无需关注
├── configs/
│   ├── docker-docker-compose.yaml   (77K)   # Dify 编排文件
│   ├── embedEtcd.yaml               (180B)  # Milvus etcd 配置
│   ├── user.yaml                    (47B)   # Milvus 用户配置
│   └── k3s-kubeconfig.yaml          (2.9K)  # K3s 集群凭证
└── BACKUP-README.md                        # 备份清单说明
```

### 3.2 关键发现：匿名卷 vs Bind Mount

**问题**：`podman volume ls` 显示大量匿名卷（哈希名），命名卷极少  
**根因**：docker-compose 默认使用匿名卷，除非显式声明顶层 `volumes:` 配置  
**影响**：备份脚本必须基于容器 `inspect` 的 `Mounts` 信息动态提取 bind mount 源路径，不能依赖 `podman volume` 命令  
**教训**：生产环境应强制使用命名卷或 CSI 存储类，避免匿名卷管理混乱

### 3.3 备份命令核心逻辑

```bash
# 动态提取 bind mount 源路径
for container in docker_db_postgres_1 docker_redis_1 qdrant milvus-standalone; do
  SRC=$(podman inspect $container --format '{{range .Mounts}}{{if eq .Type "bind"}}{{.Source}}{{end}}{{end}}')
  tar czf backup/${container}.tar.gz -C "$SRC" .
done

# 命名卷备份（Podman volume）
podman run --rm -v <volume_name>:/data -v $PWD:/backup alpine   tar czf /backup/volume.tar.gz -C /data .
```

---

## 四、K3s 集群搭建

### 4.1 容器化运行 K3s

```bash
# 初始创建（单节点，6443 端口映射）
podman run -d --name k3s-server   --privileged   --systemd=true   -p 6443:6443   -v k3s-server:/var/lib/rancher/k3s   rancher/k3s:v1.29.4-k3s1 server
```

### 4.2 离线镜像管理（核心难点）

**问题**：K3s 容器内无法访问外网拉取镜像，所有 kube-system Pod 卡在 `ImagePullBackOff`  
**根因**：WSL2 网络代理未传递到 K3s 容器内的 containerd  
**解决方案**：宿主机拉取 → 保存 tar → 复制进 K3s 容器 → `ctr import`

```bash
# 宿主机拉取
podman pull rancher/mirrored-pause:3.6
podman pull rancher/local-path-provisioner:v0.0.26
podman pull rancher/mirrored-library-busybox:1.36.1
podman pull qdrant/qdrant:latest

# 保存并导入 K3s containerd
podman save <image> > /mnt/f/k3s-images/<image>.tar
podman cp <tar> k3s-server:/tmp/
podman exec k3s-server /bin/ctr -n k8s.io images import /tmp/<tar>
```

**关键教训**：
- 必须匹配精确镜像标签（`v1.7.0` vs `latest`）
- `ctr -n k8s.io` 是 K3s 的 containerd 命名空间
- 所有自定义 Pod 需设置 `imagePullPolicy: Never`

### 4.3 kubeconfig 配置

```bash
# 导出 K3s 内置 kubeconfig
podman exec k3s-server cat /etc/rancher/k3s/k3s.yaml > ~/.kube/k3s-config.yaml
sed -i 's/127.0.0.1/localhost/' ~/.kube/k3s-config.yaml

# kubectl 通过 podman exec 代理（避免宿主机安装）
alias kubectl='podman exec k3s-server kubectl'
```

---

## 五、存储迁移：PV/PVC 手动管理

### 5.1 问题：local-path-provisioner 离线失败

**现象**：PVC 一直 Pending，helper Pod `ErrImagePull`  
**根因**：provisioner 创建 helper Pod 需要 busybox 镜像，但离线环境未预导入  
**决策**：放弃 dynamic provisioning，改用 **手动 hostPath PV**

### 5.2 手动 PV/PVC 方案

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
    path: /var/lib/rancher/k3s/storage/qdrant
  storageClassName: ""          # 空字符串禁用 dynamic provisioning
  claimRef:                     # 预绑定到指定 PVC
    name: qdrant-data
    namespace: rag-lab
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: qdrant-data
  namespace: rag-lab
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: ""          # 匹配 PV 的空 storageClass
  volumeName: qdrant-pv         # 显式绑定到手动 PV
```

**关键教训**：
- `storageClassName: ""` 必须显式设置，否则默认 StorageClass 会介入
- `claimRef` 预绑定确保 PV 不被其他 PVC 抢占
- hostPath 仅适用于单节点测试，生产环境需用 CSI（阿里云云盘 CSI）

---

## 六、Qdrant 迁移：核心案例

### 6.1 迁移流程

```
Podman Qdrant (latest)          K3s Qdrant (latest)
    /root/qdrant_data    ──→    PV: /var/lib/rancher/k3s/storage/qdrant
         │                            │
         │    tar czf backup           │    临时 Pod 解压
         └────────────────────────────┘
                            │
                    StatefulSet + Service
                            │
                    验证: curl /collections
```

### 6.2 版本兼容性灾难（关键面试点）

**现象**：Qdrant Pod `CrashLoopBackOff`，日志显示：
```
Panic: Can't read collection config due to Service internal error:
Json error: invalid type: null, expected usize at line 1 column 491
at ./storage/collections/second_brain
```

**根因**：
- Helm Chart 默认锁定 `qdrant/qdrant:v1.7.0`
- 备份数据来自 Podman 的 `qdrant/qdrant:latest`（实际为 v1.12+）
- v1.7.0 无法解析新版 collection 配置的 JSON 字段

**解决方案**：
```bash
# 升级 StatefulSet 镜像标签
kubectl patch statefulset qdrant -n rag-lab   --type='json' -p='[{"op": "replace", "path": "/spec/template/spec/containers/0/image", "value":"docker.io/qdrant/qdrant:latest"}]'
```

**面试话术**：
> "跨版本迁移时，我首先验证了数据格式兼容性。发现 Helm Chart 默认的 v1.7.0 无法读取新版 collection 配置，于是升级到 latest 版本，成功恢复 `second_brain` 集合。这提醒我在生产迁移中，必须提前做版本兼容性测试，必要时使用 Qdrant 的 snapshot API 做格式转换。"

### 6.3 最终部署 YAML

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: qdrant
  namespace: rag-lab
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
        image: docker.io/qdrant/qdrant:latest
        imagePullPolicy: Never           # 离线环境强制使用本地镜像
        ports:
        - containerPort: 6333
          name: http
        - containerPort: 6334
          name: grpc
        volumeMounts:
        - name: data
          mountPath: /qdrant/storage
      volumes:
      - name: data
        persistentVolumeClaim:
          claimName: qdrant-storage-qdrant-0  # Helm 生成的 PVC 名
---
apiVersion: v1
kind: Service
metadata:
  name: qdrant
  namespace: rag-lab
spec:
  type: NodePort
  selector:
    app: qdrant
  ports:
  - port: 6333
    targetPort: 6333
    nodePort: 30333
    name: http
```

### 6.4 数据验证结果

```bash
# 从 K3s 容器内访问 NodePort
curl http://10.88.0.2:30768/healthz
# → healthz check passed

curl http://10.88.0.2:30768/collections
# → {"result":{"collections":[]},"status":"ok"}  # 初始空

# 恢复备份后
curl http://10.88.0.2:30768/collections
# → {"result":{"collections":[{"name":"second_brain"}]},"status":"ok"}

kubectl logs -n rag-lab qdrant-0 | grep "Recovered"
# → INFO collection::shards::local_shard: Recovered collection second_brain: 1/1 (100%)
```

---

## 七、网络暴露限制与解决方案

### 7.1 问题清单

| 问题 | 根因 | 影响 |
|------|------|------|
| NodePort 不通 | K3s 容器内 kube-proxy 的 iptables 规则在 Podman 嵌套环境下失效 | 宿主机无法通过 `localhost:30333` 访问 |
| HostPort 不通 | kubelet 未正确监听 10250 端口，hostPort 绑定失败 | 同上 |
| kubectl port-forward 崩溃 | `podman exec` 代理不稳定，stdin/stdout 管道中断 | 临时调试手段失效 |
| 宿主机 curl 不通 | WSL2 + Podman rootful 的端口转发链断裂 | 外部访问阻断 |

### 7.2 生产环境解决方案

```
┌─────────────────────────────────────────┐
│  阿里云 ACK 生产环境                     │
│                                         │
│  ┌─────────────┐    ┌──────────────┐   │
│  │  Ingress    │───→│  Qdrant SVC  │   │
│  │  Controller │    │  ClusterIP   │   │
│  └─────────────┘    └──────┬───────┘   │
│                             │           │
│                    ┌────────┴────────┐   │
│                    │  Qdrant Pod    │   │
│                    │  + ESSD PV     │   │
│                    └───────────────┘   │
└─────────────────────────────────────────┘
```

**面试话术**：
> "在 WSL2 + Podman 嵌套容器环境下，K3s 的网络层（kube-proxy/CNI）存在已知限制，NodePort 和 HostPort 无法正确绑定到宿主机。这属于本地实验环境的特殊约束。在生产环境（阿里云 ACK）中，我计划使用 **Ingress Controller + ClusterIP** 或 **云厂商 LoadBalancer** 做服务暴露，这是标准化做法。本地验证的重点是 **数据持久化和 StatefulSet 编排** 的正确性。"

---

## 八、故障排查时间线

| 时间 | 问题 | 排查手段 | 根因 | 解决方案 |
|------|------|---------|------|---------|
| 21:18 | `dify` 容器不存在 | `podman ps -a` | 容器名前缀是 `docker_` 不是 `dify` | 修正容器名 |
| 21:28 | 备份无 volume | `podman volume ls` | 全是匿名卷，命名卷极少 | 改用 `inspect` 提取 bind mount |
| 21:29 | `no objects passed to apply` | heredoc 调试 | alias + podman exec 的 stdin 转发问题 | 改用文件 + `podman cp` |
| 22:00 | PVC Pending | `describe pvc` | local-path-provisioner 离线拉取 busybox 失败 | 手动创建 hostPath PV |
| 22:30 | `ErrImagePull` | `describe pod` | K3s 容器内无网络，镜像未预导入 | 宿主机拉取 + `ctr import` |
| 23:00 | alpine 镜像导入后仍拉取失败 | `ctr images ls` | kubelet 默认 `imagePullPolicy: Always` | Pod spec 显式设置 `Never` |
| 23:10 | Qdrant `CrashLoopBackOff` | `logs --previous` | v1.7.0 无法解析新版 collection JSON | 升级到 `latest` 镜像 |
| 23:17 | NodePort/HostPort 不通 | `ss -tlnp` / `inspect` | kube-proxy 在嵌套容器内 iptables 失效 | 记录为环境限制，生产用 Ingress |

---

## 九、面试高频问题准备

### Q1: "AWS EKS 迁移到阿里云 ACK，存储怎么切？"

> "首先评估有状态组件。以 Qdrant 为例，它是向量数据库，必须保证数据零丢失。我的方案是：
> 1. **源端备份**：AWS 侧用 Velero 做全量备份，同时触发 EBS 快照
> 2. **目标端预配**：阿里云 ACK 预配同规格 ESSD 云盘，通过 CSI 动态供给
> 3. **数据迁移**：Qdrant 提供 snapshot API，我先用 `POST /snapshots` 创建一致性快照，上传到 OSS，再在 ACK 侧恢复
> 4. **验证窗口**：并行运行新旧集群，用脚本对比向量检索准确率（Recall@K）
> 5. **回滚预案**：Velero 快速恢复 + DNS 权重切回
> 
> 药企的 GxP 合规要求备份可审计、可回滚，所以每一步都有日志和 checksum 校验。"

### Q2: "Podman 和 Docker 在 K8s 场景下什么区别？"

> "核心区别在于守护进程架构：
> - Docker 是 client-server 模式，dockerd 守护进程以 root 运行，存在安全风险
> - Podman 是无守护进程的 fork/exec 模型，支持 rootless，更符合药企安全合规
> 
> 在 K8s CRI 层面：
> - Docker 通过 dockershim（已废弃）或 cri-dockerd 对接 kubelet
> - Podman 通过 CRI-O 或 `podman-docker` 兼容层对接
> - 镜像格式都是 OCI 标准，互通无阻碍
> 
> 我的实战经验：WSL2 下用 Podman rootful 模式跑 K3s，熟悉 cgroup v2 和 systemd 集成排障。"

### Q3: "RAG 服务在 K8s 上怎么保证高可用？"

> "基于我的 Qdrant + Dify 实验栈，高可用分三层：
> 1. **向量数据库层**：Qdrant 用 StatefulSet + Headless Service 部署分片集群，每个 shard 有副本，PV 用 ESSD 多可用区复制
> 2. **Embedding 服务层**：模型推理用 HPA 基于 GPU 利用率自动伸缩，我熟悉 ROCm/PyTorch 的 GPU 调度
> 3. **LLM 网关层**：Dify 的 API/worker 分离部署，用 Deployment + Service 做无状态水平扩展，配置 External Secrets Operator 对接阿里云 KMS
> 
> 跨云迁移时，关键是 **配置漂移检测**——用 Helm 统一管理所有 YAML，避免 AWS 和阿里云的环境差异导致故障。"

### Q4: "这次 POC 遇到的最大挑战是什么？"

> "最大挑战是 **离线环境下的镜像管理**。K3s 在 Podman 容器内无法访问外网，所有 kube-system 组件（coredns、traefik、metrics-server）都卡在 ImagePullBackOff。
> 
> 我的解决过程：
> 1. 先用 `kubectl describe pod` 定位到 sandbox 镜像 `rancher/mirrored-pause:3.6` 拉取失败
> 2. 发现 K3s 使用 containerd 作为 CRI，需要 `ctr -n k8s.io images import` 导入
> 3. 批量导入 7 个基础镜像后，kube-system 全 Running
> 4. 但 Qdrant 部署时又遇到 Helm Chart 的 busybox Init Container 也需要导入
> 5. 最终我建立了 **离线镜像清单**，所有镜像预先在宿主机拉取、保存 tar、导入 containerd
> 
> 这个经验直接对应礼来场景：药企内网通常是离线的，镜像仓库迁移（AWS ECR → 阿里云 ACR）需要类似的批量迁移和签名验证流程。"

---

## 十、后续行动计划

| 优先级 | 任务 | 时间 | 产出 |
|--------|------|------|------|
| P0 | 阿里云 ACK 免费试用，部署同一套 Qdrant + 验证数据 | 1-2 天 | 云环境迁移对比文档 |
| P1 | 将 Dify 全栈 Helm 化（PostgreSQL + Redis + Weaviate + API + Web + Worker） | 2-3 天 | 可复用的 Helm Chart |
| P2 | 练习 Velero 备份恢复 + 镜像仓库切换脚本 | 1 天 | 迁移流水线脚本 |
| P3 | 阿里云 ACR 镜像推拉 + RAM 策略配置 | 0.5 天 | ACR 操作手册 |
| P4 | 整理本文档为 Markdown + 生成 PDF 简历附件 | 0.5 天 | 面试项目材料 |

---

## 附录：关键命令速查

### 备份
```bash
# 动态提取 bind mount
SRC=$(podman inspect <container> --format '{{range .Mounts}}{{if eq .Type "bind"}}{{.Source}}{{end}}{{end}}')
tar czf backup.tar.gz -C "$SRC" .

# 命名卷备份
podman run --rm -v <vol>:/data -v $PWD:/backup alpine tar czf /backup/out.tar.gz -C /data .
```

### K3s 镜像导入
```bash
podman save <img> > img.tar
podman cp img.tar k3s-server:/tmp/
podman exec k3s-server /bin/ctr -n k8s.io images import /tmp/img.tar
```

### PV/PVC 手动管理
```bash
# 创建 hostPath PV
kubectl apply -f - <<EOF
apiVersion: v1
kind: PersistentVolume
metadata:
  name: manual-pv
spec:
  capacity: {storage: 1Gi}
  accessModes: [ReadWriteOnce]
  hostPath: {path: /var/lib/rancher/k3s/storage/manual}
  storageClassName: ""
  claimRef: {name: manual-pvc, namespace: default}
EOF
```

### 数据恢复
```bash
# 临时 Pod 挂载 PVC 导入数据
kubectl run importer --rm -i --restart=Never --image=alpine --overrides='
{"spec":{"volumes":[{"name":"data","persistentVolumeClaim":{"claimName":"qdrant-data"}}],"containers":[{"name":"importer","image":"alpine","volumeMounts":[{"name":"data","mountPath":"/data"}]}]}}' -- sh
# 在容器内: cd /data && tar xzf /tmp/backup.tar.gz
```

---

*文档生成时间：2026-05-26 23:23*  
*适用岗位：礼来制药 RAG + 云迁移工程师（AWS→阿里云 ACK）*
