---
name: mr-architecture-refactor
description: "把一个快速 vibe 出来的 MR/PR 按成熟架构模式重构，行为不变：新功能搬进独立目录、if/switch 分叉收敛成一次分派、flag 参数拆开、边界处解析成强类型、纯逻辑与 IO 分离、重复常量与类型归一、外部依赖走适配器、删除死代码与过度兜底。先扫描 diff 出诊断与重构计划，用户确认后在独立 worktree 里分步执行，每步跑项目检查。Use whenever the user says 这个 MR/PR 代码太乱、vibe 出来的代码要重构、架构不好、到处是 if 分支、新功能塞进了旧文件、合并前把这个分支的代码整理一下、refactor this PR、clean up the architecture of this branch, or asks to restructure the code a feature branch introduced — even if they do not say 'architecture'. Not for summarising a PR (analyze-pr), cleaning a whole repository (repo-industrialize), or only rewriting commit history (git-rebuild-history)."
---

# MR 架构重构

vibe 代码的问题通常不在某一行，而在**新功能寄生在旧代码里**：往已有的大函数里加一个 `if`，往中心文件的 `switch` 里加一个 `case`，给旧函数加一个布尔参数让它走新路径。每一次都是局部最省事的改法，累积起来功能边界消失，下一个功能只能继续寄生。

重构目标只有两条，后面每一步都为它服务：

1. **新功能有自己的家**。它的代码在一个目录里，旧代码只通过一个窄入口知道它存在。
2. **分叉只发生一次**。"按类型走不同逻辑"在边界处分派一次，之后的代码不再判断类型。

行为不变是硬约束。重构中发现的 bug 单独记下，单独修（带测试），不混进结构改动——否则 review 的人分不清哪处 diff 改了行为。

## 和相邻 skill 的分工

| 需求 | 用 |
| --- | --- |
| 理解或总结一个 PR | analyze-pr |
| 整个仓库的清理与规范沉淀 | repo-industrialize |
| 只整理提交历史 | git-rebuild-history（本 skill 完成后可以接上） |
| 重构 MR 引入的代码结构 | 本 skill |

## 阶段 0：定范围、建基线

**范围**是 MR 相对合并目标的 diff，加上 diff 直接接入的调用点（新功能挂进去的那个旧函数、注册它的那个入口）。范围外的旧坏味道只记录，不动——MR 重构变成全仓重构，review 就做不完了。

```bash
BASE_REF=""
for ref in origin/main main origin/master master; do
  git rev-parse --verify -q "$ref" >/dev/null && { BASE_REF=$ref; break; }
done
BASE=$(git merge-base HEAD "$BASE_REF")
git diff --stat "$BASE"...HEAD
```

- `BASE` 用合并目标分支的 merge-base，不用 `@{upstream}`：后者是本分支自己的远端，merge-base 会等于 `HEAD`，diff 为空且不报错。stacked branch 手动把 `BASE_REF` 设成下层特性分支。
- 从 Makefile / package.json / pyproject / CI 配置读出项目的检查命令，记为 `CHECK`，实跑一次。原本就红的用例列出来，后面只要求"不比基线更红"。
- 分清两种接口：合并目标里**已有**的公共接口（函数签名、返回结构、导出名）必须保持；**MR 自己新引入**的接口还没被任何人依赖，重构可以改它（比如把新加的 `isMember: boolean` 换成选项对象），在报告里列出即可。为新接口保留兼容层（旧参数照收、旧函数转发）只会把 vibe 的形状固化下来。
- 重构在新分支、独立 worktree 里做，不在用户当前 checkout 里切分支：

  ```bash
  git worktree add ../<repo>-refactor -b <mr-branch>-refactor HEAD
  ```

  结束时 `git worktree remove ../<repo>-refactor`，分支留着。

## 阶段 1：扫描

```bash
python3 ~/.agents/skills/mr-architecture-refactor/scripts/mr_scan.py --base "$BASE"
```

脚本只看 `.ts/.tsx/.js/.jsx/.py`，给出线索：

| 段落 | 含义 |
| --- | --- |
| Discriminators | 同一个判别字段（`kind`、`type`、`channel`…）在多个文件里和字符串比较——同一个分叉散在多处 |
| Branches added to existing files | 旧文件里新增的 `if/elif/case`——新功能寄生的位置 |
| Flag parameters | 新增的布尔参数 |
| Repeated literals | 改动文件里重复出现的字符串字面量——缺单一定义源 |
| Defensive / debug | 吞异常、`?? ''` 类兜底、`print`/`console.log` |
| Touched directories | 一个功能散落到几个目录 |

线索不是结论。然后**完整读一遍 diff**，把每处改动归成三类：新功能本体、对旧行为的修改、把新功能接进旧代码的胶水。胶水最该消失或收窄。

## 阶段 2：诊断与计划（停下来等确认）

逐条线索查 [references/patterns.md](references/patterns.md)，对应到一个目标模式，或者写明为什么不动。模式只在它解决的问题真实存在时才用：两分支、不会再增长的 `if` 是正常逻辑；只有一个实现、也不对接外部系统的接口是噪音。每个模式条目都有"不适用"一节，诊断时逐条过。

计划用这个结构交给用户：

```markdown
## 现状
<一句话：这个 MR 做了什么，新功能现在寄生在哪>

## 诊断
| # | 位置 | 坏味道 | 证据 | 目标模式 | 不做会怎样 |
|---|---|---|---|---|---|

## 目标结构
<改前 / 改后的目录树，只画涉及的部分>

## 步骤
1. 锁定行为：<补哪些测试，打在哪个入口>
2. ...

## 不做
<范围外或收益不够的坏味道，及理由>

## 发现的行为问题
<重构中不修，单独处理>
```

计划较长时写进 `.tmp/docs/mr-refactor-plan.md`，对话里给摘要。写之前用 `git check-ignore -q .tmp/docs/x` 确认它被忽略，没被忽略就把 `.tmp/` 加进 `.git/info/exclude`——工作文档进了提交，review 的人会把它当成交付物。**确认前不改代码**：重构的方向（目录怎么分、分派用注册表还是多态）是团队约定，用户可能有你看不到的理由。用户已明确说"直接改"时跳过等待，但计划照样写出来。

## 阶段 3：锁定行为

动结构前，确认受影响的每条行为路径都有测试。缺的就补**特征测试**（characterization test：记录代码当前的输出，不判断对错）。

测试打在**重构后仍然存在的入口**上——MR 对外暴露的函数、HTTP handler、CLI 命令。打在即将被搬走或拆开的内部函数上，测试会和代码一起被删，等于没锁。

新功能的每个分支（每种 kind、每个 flag 取值）至少一条用例。跑 `CHECK`，全绿再往下走。

## 阶段 4：分步执行

按这个顺序，每步结束跑 `CHECK`。用户同意提交时每步一个提交，review 的人能一步一步看懂，出错能单步回滚。

1. **搬家**：建功能目录，把新功能代码原样搬进去，补入口文件，改 import。这一步只移动，不改逻辑，diff 应当几乎全是 rename。
2. **收敛分叉**：把散在各处的 `if kind == ...` 换成一次分派（注册表、判别联合 + 穷尽检查、策略对象）。新增一种 kind 应当只需要加一个文件或一个表项。
3. **拆 flag、定类型**：布尔参数拆成独立函数；在边界处把外部输入解析成强类型，删掉内部重复的判空和类型判断。
4. **分离 IO**：业务决策提成纯函数，IO 留在外壳；外部 SDK/HTTP 调用收进适配器。
5. **归一与删除**：重复的字面量和类型定义收成一个源；删死代码、单调用且无抽象价值的 helper、吞异常的兜底、调试输出。

某一步做完 `CHECK` 变红，先回到这一步的起点想清楚，不要在红的状态上叠下一步。

## 阶段 5：验收与报告

- `CHECK` 绿，且合并目标里已有的测试没有被改写（被改写说明已有公共接口变了，要在报告里点名并说明用户已同意）。
- 做一次差分核对：准备一组覆盖每种 kind / flag 取值和失败路径的输入，分别在 MR 原始 head 和重构分支上跑同一个入口，输出逐条比对。测试只覆盖写了断言的点，差分能抓到断言之外的漂移（字段多了少了、默认值变了）。
- 在重构分支上再跑一次 `mr_scan.py --base "$BASE"`，和阶段 1 对比：旧文件新增分支、多文件判别字段、flag 参数、重复字面量应下降。没下降的项在报告里解释。
- 能加的边界检查就加上，让结构不回潮：TS 用 ESLint `no-restricted-imports` 禁止从功能目录外部引用其内部文件，Python 用 import-linter 的 contract。项目没有 lint 设施时只在报告里建议，不强行引入工具链。

报告结构：

```markdown
## 结果
<一句话：新功能现在在哪，旧代码怎么接入它>

## 对照
| 坏味道 | 处理 | 位置 |
|---|---|---|

## 指标
| 指标 | 重构前 | 重构后 |
|---|---|---|

## 验证
<跑过的命令与结果>

## 未处理
<不做的项、发现的行为问题>
```
