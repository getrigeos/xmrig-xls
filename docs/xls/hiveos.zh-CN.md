# 用 HiveOS 在 InnovPool 挖 XLS

[开始挖矿](https://xls.innovpool.com/#start) · [兼容域名](https://xls.innovlab.cc/#start) · [公开发行版](https://github.com/getrigeos/xmrig-xls/releases/tag/v6.27.0-xls.3) · [对应源码](https://github.com/getrigeos/xmrig-xls/tree/v6.27.0-xls.3) · [从源码编译](build.md)

矿工和矿池使用 `XLS`，Scruple 主网资产使用 `XSL`。准备一个以 `xsl1p` 或 `xsl1z` 开头的主网收款地址。飞行表只需要公开收款地址。请勿填写私钥或助记词。

## 从矿池导入飞行表

1. 打开[开始挖矿](https://xls.innovpool.com/#start)，选择线路、结算方式和传输协议。常规池选 PPLNS，独立挖矿选 SOLO。优先使用 TLS。
2. 点击 **HiveOS**，再点**一键复制飞行表并打开 HiveOS**。
3. 在 HiveOS 打开 **Flight Sheets → Import from Clipboard**。如果剪贴板不可用，回到矿池下载 JSON，再从文件导入。
4. 选择自己的 XLS 钱包，检查主备线路，保存后应用到目标矿机。模板中的 `%WAL%` 和 `%WORKER_NAME%` 由 HiveOS 填入。
5. 日志中确认收到任务并出现 `accepted`。在矿池用收款地址查询，核对矿工名和 PPLNS 或 SOLO 模式。

## 手工配置 Custom miner

| HiveOS 字段 | 本版填写内容 |
| --- | --- |
| Miner | `Custom` |
| Miner name | `xmrig-xls` |
| Installation URL | [xmrig-xls-6.27.0_xls.3.tar.gz](https://github.com/getrigeos/xmrig-xls/releases/download/v6.27.0-xls.3/xmrig-xls-6.27.0_xls.3.tar.gz) |
| Hash algorithm | `randomx` |
| Wallet and worker template | `%WAL%.%WORKER_NAME%` |
| Pass | `x` |
| Extra config | 首次使用留空，由 XMRig 自动选择 CPU 线程 |

把下列完整直链填进 **Installation URL**。GitHub 的源码压缩包和桌面 Linux 包无法作为这份飞行表的 Custom 安装包。

```text
https://github.com/getrigeos/xmrig-xls/releases/download/v6.27.0-xls.3/xmrig-xls-6.27.0_xls.3.tar.gz
```

在 **Pool URL** 中每行填一条地址。每份飞行表内的主备线路使用同一结算模式和传输协议。密码保持 `x`，SOLO 由独立端口决定。

| 模式 | 主域名 TLS | 兼容域名 TLS |
| --- | --- | --- |
| PPLNS | `stratum+ssl://fast-hk1.innovpool.com:24043` | `stratum+ssl://fast-hk1.innovlab.cc:24043` |
| SOLO | `stratum+ssl://fast-hk1.innovpool.com:24044` | `stratum+ssl://fast-hk1.innovlab.cc:24044` |

例如，选择主域名 PPLNS 时可按此顺序填写三行。

```text
stratum+ssl://fast-hk1.innovpool.com:24043
stratum+ssl://fast-hk2.innovpool.com:24043
stratum+ssl://hk.innovpool.com:24043
```

SOLO 的三条 TLS 地址都用 `24044`。选择明文 TCP 时使用 `stratum+tcp://`，PPLNS 用 `24033`，SOLO 用 `24034`。可在官网直接生成所选线路的完整配置。公开版保留 XMRig 的 1% 开发者抽水，矿池费另计。

## HiveOS 安装包怎么命名

[HiveOS 打包规范](https://github.com/minershive/hiveos-linux/blob/master/hive/miners/custom/README.md#packaging)要求归档内有一个与矿工同名的目录。带版本号时使用 `<矿工名>-<版本号>.tar.gz`，版本号里不能含 `-`。[安装器](https://github.com/minershive/hiveos-linux/blob/72cae73d1f2788b999df30773091cad72e068de7/hive/miners/custom/custom-get#L21-L26)去掉 `.tar.gz` 后按**最后一个短横线**拆分。[配置脚本](https://github.com/minershive/hiveos-linux/blob/72cae73d1f2788b999df30773091cad72e068de7/hive/miners/custom/h-config.sh)会核对解析出的名称和飞行表。

| 本版对象 | 准确值 |
| --- | --- |
| Git 标签 | `v6.27.0-xls.3` |
| 矿工运行版本 | `6.27.0-xls.3` |
| HiveOS 矿工名及 `CUSTOM_NAME` | `xmrig-xls` |
| HiveOS 包版本及 `CUSTOM_VERSION` | `6.27.0_xls.3` |
| 安装包文件名 | `xmrig-xls-6.27.0_xls.3.tar.gz` |
| 包内唯一顶层目录 | `xmrig-xls/` |
| 安装后配置文件 | `/hive/miners/custom/xmrig-xls/config.json` |

矿工名保留短横线。只有版本段中的短横线改成下划线，Git 标签和程序版本保持原样。如果把文件写成 `xmrig-xls-6.27.0-xls.3.tar.gz`，HiveOS 会把矿工名读成 `xmrig-xls-6.27.0`，导致校验失败。不要给文件名追加平台、架构或下载参数。

## 发布前核对

发布者先把协议源码、构建脚本和 HiveOS 集成文件提交到[公开仓库](https://github.com/getrigeos/xmrig-xls)。在干净检出中按[编译说明](build.md)构建，用对应提交创建版本标签并发布 Release。对外提供与标签一致的源码和安装包。验证 GitHub 直链后，再更新官网教程和飞行表。

本版源码提交为 [4a6eea94](https://github.com/getrigeos/xmrig-xls/commit/4a6eea94b8c17388f7dedc1b9b564aff84033cca)。包内的 `h-config.sh`、`h-run.sh`、`h-stats.sh` 和 `xmrig-xls` 都要有执行权限。可在 Linux 或 macOS 的空目录中用 Bash 下载核对。

```bash
set -euo pipefail
tag=v6.27.0-xls.3
pkg=xmrig-xls-6.27.0_xls.3.tar.gz
url="https://github.com/getrigeos/xmrig-xls/releases/download/$tag"
curl -fL "$url/$pkg" -o "$pkg"
curl -fL "$url/SHA256SUMS" -o SHA256SUMS
awk -v key="*$pkg" '$2 == key { print }' SHA256SUMS > hiveos.sha256
test "$(wc -l < hiveos.sha256)" -eq 1
if command -v sha256sum >/dev/null; then
    sha256sum -c hiveos.sha256
else
    shasum -a 256 -c hiveos.sha256
fi
tar -tzf "$pkg" | cut -d/ -f1 | sort -u
tar -xOzf "$pkg" xmrig-xls/h-manifest.conf | grep -E '^CUSTOM_(NAME|VERSION|CONFIG_FILENAME)='
tar -tvzf "$pkg" | grep -E '/(h-(config|run|stats)\.sh|xmrig-xls)$'
```

目录列表应只有 `xmrig-xls`。若提示 `Custom miner name should be`，先核对 **Miner name** 和安装 URL 的最后一段，再检查清单与目录名是否一致。安装链接应直接以本版文件名结束。所有配置核对通过后，再看矿机日志和池端有效份额。

## 从公开源码复现 HiveOS 程序

这一步供自行编译或审计发行版的人使用。普通矿工直接按上面的步骤导入飞行表即可。

本版在全新的 Alpine 3.23.8 x86-64 环境中使用 GCC 15.2.0 和 musl 复验。构建依赖包括 Bash、Git、GNU wget、coreutils、CMake、make、GCC、G++、binutils、autoconf、automake、libtool、Linux 头文件、Perl、OpenSSL、CA 证书和 Python 3。完整环境说明见[编译文档](build.md#reproduce-the-hiveos-executable)。

在一次性构建环境中，准备当前用户可写的空目录 `/work`，将仓库根目录放在这里。使用全新检出，不设置 `XMRIG_DEPS`，脚本会按 XMRig 上游流程下载依赖并核对校验值。以下命令使用 Bash。

```bash
set -euo pipefail
cd /work
git clone --branch v6.27.0-xls.3 --depth 1 https://github.com/getrigeos/xmrig-xls.git .
test "$(git rev-parse HEAD)" = 4a6eea94b8c17388f7dedc1b9b564aff84033cca
unset XMRIG_DEPS
JOBS=3 bash packaging/build.sh linux-static
export XMRIG_XLS="$PWD/build/xls/linux-static/xmrig-xls"
python3 -B tests/xls/test_xls.py -v
expected=2ac9856c85f635668bf7c6a7bad535be29549ace5982cbab45be809bdaafd920
printf '%s  %s\n' "$expected" "$XMRIG_XLS" | sha256sum -c -
```

此处的 SHA-256 是 `xmrig-xls/xmrig-xls` 程序的校验值，外层 `.tar.gz` 使用 Release 中的 `SHA256SUMS` 核对。复测时，同一源码从 `/work/src` 构建通过了测试，但 hwloc 在程序中保留了不同的头文件路径。使用 `/work` 重新构建后，程序与本版 Linux 静态包和 HiveOS 安装包中的程序逐字节一致。其他工具链和编译目录可能产生不同的校验值。
