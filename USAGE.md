# 梅花易数插件使用说明

本地运行版。DSH 原生插件和标准 MCP 客户端共用计算引擎及规则。一次接入选择一个入口，避免同名工具重复注册。解读模型由客户端提供。

## 运行准备

建议使用 Node.js 22 和 Python 3.12。在插件仓库根目录单独安装依赖。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm install
export MEIHUA_PYTHON="$PWD/.venv/bin/python"
export MEIHUA_PROFILE="personal"
```

从图形界面启动客户端时，在该客户端的环境变量中填写解释器绝对路径。若没有设置 MEIHUA_PYTHON，插件优先查找自身目录下的 .venv，随后尝试 python3。请为每个本地账号使用单独的 MEIHUA_PROFILE。

## 接入方式

- DSH 原生入口为 `index.mjs`，插件描述和加载配置见 `package.json` 及 `cordis.patch.yml`。接口取自 DSH 0.2.1-rc.5 和 0.3.0-rc.2。安装到其他位置后，把 MEIHUA_PYTHON 指向已安装 Python 依赖的独立解释器。原生入口从宿主会话读取用户原文。
- 标准 MCP 入口为 `mcp.mjs`，通过标准输入输出通信。以下为客户端配置示例，请替换绝对路径。

```json
{
  "mcpServers": {
    "meihua": {
      "command": "node",
      "args": ["/absolute/path/dsh-plugin-meihua/mcp.mjs"],
      "env": {
        "MEIHUA_PYTHON": "/absolute/path/dsh-plugin-meihua/.venv/bin/python",
        "MEIHUA_PROFILE": "personal"
      }
    }
  }
}
```

标准 MCP 客户端可在 `user_text` 提供本轮原话。具体事项缺省时沿用 `question`，泛问须提供原话。读取原盘并追问应期时也需要提供本轮原话。MCP 服务无法独立确认这段文字是否与用户在客户端输入的内容一致。同一轮的重复调用可传相同的 `turn_id`。未传时每次起卦调用均按新轮处理。

## 工具

| 名称 | 用途 |
| --- | --- |
| meihua__cast | 时间、两数、三数起卦，按用户意图处理序号、加数和场景，返回卦盘及应期依据 |
| meihua__read | 用 message_id 和 cast_id 读取原盘，支持补充场景、角色、日辰和应期 |
| meihua__result_read | 按 result_meta.source_record 和 JSON Pointer 读取已保存快照，支持多路径、成员目录和长文本续读 |
| meihua__evidence | 按本盘编号与规则类别读取本地《梅花易数》原文节选和白话释义 |
| meihua__check_reply | 按本盘检查拟回复中的部分术语、应期与过度肯定表达，返回修订文本 |

标准 MCP 的两数起卦参数示例

```json
{
  "user_text": "用12、18两个数起卦，问这份合同能否谈成。",
  "matter_scope": "specific_matter",
  "question": "这份合同能否谈成",
  "method": "number_pair",
  "numbers": [12, 18],
  "question_scene": "事业",
  "timezone": "Asia/Shanghai"
}
```

同题追问优先读取原盘。详细规则见 [取法说明](skills/method.md)。应期候选只在对应条件下适用。回复检查需要宿主或模型主动调用，插件无法保证自动改写最终输出。古籍工具只支持随包提供的规则节选。

## 存储与隔离

- 本地 SQLite 保存明文问事内容、卦盘、应期依据和结果快照。默认目录为 `~/.local/share/dsh-plugin-meihua/<分区摘要>/history.sqlite3`，可通过 `MEIHUA_DATA_DIR` 更改根目录。请勿把数据目录放在代码仓库中。
- DSH 按 MEIHUA_PROFILE、DSH_PROFILE、会话编号依次选择首个可用标识。未设置固定标识时，不同会话可能分开计数。标准 MCP 使用 MEIHUA_PROFILE 或 local。两个入口的分区互相隔离。同一分区共享历史和同一时辰的序号，请勿跨用户复用。
- 支持本地单用户使用。未接入远程鉴权、原有业务库、公司模型网关、Web 历史或自动回复改写服务。使用旧系统的编号无法读取本地新库中的卦盘。
- 数据不会自动清除。移除插件不影响已有历史，清理数据前请先备份。

## 兼容与回读

`meihua__read` 返回 `data.schema_version = "hecrs-meihua-message-v1"` 和 `data.results`。新盘的 `rule_version` 为 `hecrs-meihua.calendar-v2`。已有盘保留起卦时的版本，同一时辰的复用和序号延续不受影响。按快照编号读取时保留原始响应。

原有调用无需开关。应期候选池默认开启。设置 `HECRS_HORARY_TIMING_CANDIDATES=0` 或 `HECRS_MEIHUA_TIMING=0` 可关闭候选池。未设置对应的主项目开关时，仍识别 `MEIHUA_TIMING_CANDIDATES` 和 `MEIHUA_TIMING`。

DSH 的 `result_meta.source_record` 指向当前会话的 `rp_` 快照，按 `pointer`、`pointers` 或字符串 `selection` 读取。分页文件保存在插件数据目录的 `result-pages` 下。旧插件的 SQLite 记录仍可用原编号读取，标准 MCP 保留本地分页格式。不同安装和会话之间不能直接混用记录编号。

DSH 在同一会话的同一轮中按宿主调用编号识别起卦重试。相同编号和相同入参返回首次成功的快照。相同编号但入参改变时返回 `CALL_CONFLICT`，新请求请使用新的调用编号。无需在工具参数中填写调用编号。标准 MCP 可传已有的 `turn_id`，同一轮、相同原话及相同参数可复用结果，未传时按新轮处理。升级前未记录调用编号的请求仍按原盘编号回读。

附加结果在 `additional_analysis.analysis` 中。多盘按 `additional_analysis_by_result` 的索引对应原盘。超长内容按 `additional_analysis_ref` 的编号和路径续读。旧记录可以没有附加字段。



## DSH 原有会话的历史回读

DSH 原生入口沿用原有工具名和参数。分页优先读插件自己的记录。只有本地文件不存在时，才按 DSH 当前会话授权信息，从原工作目录的 `.hecrs-results` 只读加载对应的 `rp_` 快照。插件校验会话、工具和内容摘要，保留原分页路径。跨机器使用需要宿主能访问原会话目录。单独复制编号或修改插件数据目录无法共享历史。

梅花按原消息编号和盘号读取历史。时间起卦会核对当前会话同一时辰的本地卦盘和主项目旧快照，沿用原有事项、换日和序号规则。命中主项目原盘时交回原服务核验和处理。

自动查找历史时，插件逐个校验快照，每批最多 512 个文件、合计最多 64 MiB。超过任一批次上限会复核当前会话授权并继续读取，所有批次检查完毕后再选择原盘。单个快照仍不得超过 64 MiB。

业务请求只在主项目托管的 DSH 会话中使用已有的 Hub 配置。会话的 `index.json` 必须有效，地址与宿主 `HECRS_HUB_URL` 一致。通过既有 `/plugins/invoke` 发送请求参数和本轮授权，由原服务执行业务校验。Hub 拒绝或不可用时不自动改为新起盘。独立安装无需配置公司服务，标准 MCP 直连仍使用本地存储。没有原会话文件和授权时无法访问主项目历史。

## 私有资料与只读挂载

计算需要单独安装的资料包，默认从仓库同级的 `mcp-data/meihua/v1.0.0/` 读取。请保留清单和各子目录的相对位置。
启动 DSH 或 MCP 客户端时可给插件进程设置 `MCP_DATA_ROOT`，指向三个资料目录的共同上级绝对路径。
指定路径后不会回退。资料缺失、版本或校验不符将停止相关读取。运行记录和数据库应使用单独的可写目录。
容器示例中，宿主机通过 `PRIVATE_DATA_DIR` 指定资料根目录。容器用户需要目录遍历和文件读取权限。

```yaml
environment:
  MCP_DATA_ROOT: /app/mcp-data
volumes:
  - type: bind
    source: ${PRIVATE_DATA_DIR:?set PRIVATE_DATA_DIR}/meihua
    target: /app/mcp-data/meihua
    read_only: true
    bind:
      create_host_path: false
```

解读文案及方法示例由同版本的 `rules/reading-copy.json` 提供。请将此文件与 `manifest.json` 随资料包一并部署。更新资料时同步更新清单并重启插件。仅在受信任的环境运行，查证结果、解读输入和历史记录可能包含受限内容。
