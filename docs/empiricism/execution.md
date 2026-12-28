<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Authorized local repairs · 授权本地整改

The [executor](../../scripts/authorized_repair.py) runs separately from Core, the CLI package, GUI and hosted observers. It can prepare one local review commit in a dedicated bare clone and retract its own ref. Its sole recipe appends a link to the existing security policy in `README.md`. The [reviewed inventory](../../policy/observation-scope.json) and the recipe must both match. Only specific input blobs from `matsh` and `Entomarium` qualify. The tool has no push, PR, merge, installation, alert, permission, license or policy editing operation. The [existing owner-side reconciler](../automation.md#controlled-repairs) retains its separate recipes and native checks.

[执行器](../../scripts/authorized_repair.py)独立于 Core、客户端分发包、GUI 和线上观察器。在专用裸仓内创建本地待审提交，可撤回自己创建的引用。唯一动作是在 `README.md` 末尾追加已有安全政策的链接。需同时满足[观察清单](../../policy/observation-scope.json)和执行器内独立限定的仓库及文件版本。仅适用于 `matsh`、`Entomarium` 已审阅的输入。执行器没有推送、创建或合并 PR、安装、处理告警、修改权限、许可或政策的能力。[原有维护工具](../automation.md#controlled-repairs)的授权与原生检查保持独立。

## Operator setup · 运行边界

Use Python 3.11+, Git and OpenSSH with `ssh-keygen -Y`. Run trusted code from a protected operator account with trusted tools, clock, environment and a private persistent directory outside the source tree. Set `PFGAV_REPAIR_HOME` to that absolute directory. Use a fresh bare clone and a single writer. Keep the operator's SSH allowed signers file at `$PFGAV_REPAIR_HOME/allowed_signers`, controlled independently of repository content. It must already authorize principal `styayur` for the dedicated namespace `pfgav-local-repair-v1`. No key is enrolled by this procedure. Keep the signing key with the authorized principal or delegated policy service. A caller who controls this account or trust file controls local authorization. Protect the directory and back it up with its replay records.

使用 Python 3.11 以上版本、Git 和支持 `ssh-keygen -Y` 的 OpenSSH。由受保护的运维账户运行可信版本，确保工具、时钟、环境可信。将 `PFGAV_REPAIR_HOME` 设为源码目录外独立持久目录的绝对路径。使用新建裸仓和单一写入方。在该目录中独立保管 `allowed_signers`，与目标仓库内容隔离。其既有信任配置须允许主体 `styayur` 在专用命名空间 `pfgav-local-repair-v1` 签名。流程不登记密钥。私钥保留在获授权主体或独立策略服务中。控制本机运维账户或信任文件即可控制本地授权，因此应保护目录并连同防重放记录一并备份。

## Rehearsal and operation · 预演与运行

Run the offline rehearsal with `python -m pytest -q tests/test_authorized_repair.py`. It uses temporary bare repositories and ephemeral keys without a GitHub credential. For a live preview of an eligible revision, run the following shell commands from a trusted PFGAV checkout.

在可信 PFGAV 工作区执行 `python -m pytest -q tests/test_authorized_repair.py` 可使用临时裸仓和一次性测试密钥完成离线演练，无需 GitHub 凭据。对符合条件的实时版本可按以下命令预演。

```sh
git clone --bare --single-branch --no-tags https://github.com/styayur/matsh.git "$PFGAV_REPAIR_HOME/matsh.git"
python -I scripts/authorized_repair.py matsh
```

1. **Observe / 观察** — Anonymous HTTPS reads check the owner and repository IDs, public status, protected main and exact commit against the clone. 匿名核对所有者和仓库 ID、公开状态、主分支保护与裸仓提交。
2. **Plan / 计划** — Preview writes only the operator journal and `REQUEST.json` under the protected directory. Inspect the exact appended line, input and output hashes, workspace, candidate, action and expiry. 预演仅记录日志和授权请求，不写 Git 对象或引用。请核对追加内容、输入输出摘要、工作区、待审提交、动作及有效期。
3. **Authorize / 授权** — The independent signer reviews the canonical request bytes and returns `REQUEST.json.sig` beside the file. Use OpenSSH detached signing with `ssh-keygen -Y sign -f KEY -n pfgav-local-repair-v1 REQUEST.json` on the signer only. Requests expire after 600 seconds. Each signature covers one request and one action. 独立签名方核验规范化请求原文并返回同名分离签名。仅在签名端使用私钥。每次授权限一个请求、一个动作，600 秒到期。
4. **Execute / 执行** — Replace `REQUEST` with the printed 32-character request ID. Run `python -I scripts/authorized_repair.py matsh --execute REQUEST`. The executor reconstructs the plan, checks the signature, refreshes live scope, records durable intent and creates `refs/pfgav/security-link` only when absent and main still matches. 用输出中的 32 位请求编号替换占位符。执行前重算计划、验签、刷新线上身份和版本、持久化操作意图。仅当目标引用不存在且主分支版本一致时原子创建引用。
5. **Verify / 复验** — Require `VERIFIED`, check the one-file diff, exact content digest and unchanged main. Inspect the unsigned local proposal with `git -C "$PFGAV_REPAIR_HOME/matsh.git" diff main refs/pfgav/security-link`. Any subsequent publication uses an independently authorized PR and the product's own checks. 核对已验证状态、单文件差异、内容摘要及未变的主线。该本地提案提交未签名。后续发布须另走获授权的 PR 与产品原生检查。
6. **Rollback / 回滚** — Preview with `python -I scripts/authorized_repair.py matsh --rollback REQUEST`. Obtain a distinct signature on the resulting `UNDO.json`, then use `python -I scripts/authorized_repair.py matsh --rollback REQUEST --execute UNDO`. Require `ROLLED_BACK`. Only the matching local ref is removed. Objects and receipts remain. 先用原执行请求号预演撤回。新请求需独立签名。仅删除完全匹配的本地专用引用，保留对象和回执，复核回滚结果。

On any error stop and reconcile `repairs.jsonl`, the request, `.used` intent and current ref before further action. A consumed request stays spent after an interruption or rollback. A timeout can leave a local change. A changed base, mismatched ref, unavailable read or expired grant blocks the operation. Preserve evidence and review any conflict independently. Logs are local operator records, without tamper-proof storage or public attestation. Never publish the directory.

遇错即停。复核 `repairs.jsonl`、请求、`.used` 意图记录与实际引用。中断或回滚后也不得复用已消耗的请求。超时可能留下本地变更。主线漂移、引用冲突、读取失败或授权过期时停止，保留证据并独立复查。日志为本地运维记录，不提供防篡改存储或公开证明。请勿发布运行目录。
