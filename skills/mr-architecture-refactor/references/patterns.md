# 模式目录

每个条目：识别信号 → 为什么坏 → 目标形态（TS / Python）→ 不适用 → 改完怎么确认。诊断时"不适用"一节和"目标形态"同样重要：用错模式比不用更糟，因为它把结构噪音也写成了约定。

1. [新功能独立目录](#1-新功能独立目录)
2. [分叉收敛成一次分派](#2-分叉收敛成一次分派)
3. [拆掉 flag 参数](#3-拆掉-flag-参数)
4. [边界处解析，内部不再校验](#4-边界处解析内部不再校验)
5. [纯逻辑核心，IO 外壳](#5-纯逻辑核心io-外壳)
6. [常量与类型的单一定义源](#6-常量与类型的单一定义源)
7. [外部依赖走端口与适配器](#7-外部依赖走端口与适配器)
8. [删除死代码、兜底和单调用 helper](#8-删除死代码兜底和单调用-helper)

---

## 1. 新功能独立目录

**信号**

- 一个功能的代码分布在按技术分层的多个目录里：`controllers/x.ts`、`services/x.ts`、`utils.ts` 末尾追加的几个函数。
- 功能名（`sms`、`invoice`、`export`）出现在很多文件里。
- `utils`/`helpers`/`common` 文件被 MR 追加了只有这个功能用的函数。

**为什么坏**：改这个功能要跳 N 个目录，删这个功能删不干净；别人看不出哪些代码属于它。

**目标形态**：按功能（vertical slice）组织。目录内部可以再分层，对外只有一个入口。

```text
src/notifications/
  index.ts          # 唯一公共入口：export { send } from "./send"; export type { Channel } from "./types"
  types.ts
  send.ts
  channels/
    email.ts
    sms.ts
```

```python
# notifications/__init__.py —— 唯一公共入口
from .send import send
from .types import Channel

__all__ = ["send", "Channel"]
```

外部代码只写 `import { send } from "@/notifications"` / `from notifications import send`。

**不适用**

- 改动只是给已有功能加一个字段、一个分支——它属于已有功能的目录，不是新功能。
- 仓库整体按技术分层且团队明确要保持（看已有功能怎么放的）。这时遵从现有布局，只把散落的代码归拢到该布局里对应的位置，不引入第二种组织方式。

**确认**：功能目录外 `grep` 不到对其内部文件的 import；删掉目录加上一处注册，功能就完全消失。能加边界 lint 就加：

```js
// eslint.config.js
{ rules: { "no-restricted-imports": ["error", { patterns: [{ group: ["**/notifications/*"], message: "从 notifications/index 引用" }] }] } }
```

```toml
# pyproject.toml，import-linter
[[tool.importlinter.contracts]]
name = "notifications 只通过包入口访问"
type = "forbidden"
source_modules = ["app"]
forbidden_modules = ["notifications.channels"]
```

## 2. 分叉收敛成一次分派

**信号**

- 同一个判别字段在多个函数里比较：`format()` 里 `if (channel === "sms")`，`retryPolicy()` 里又一次，`send()` 里又一次。
- MR 往已有的 `if/elif` 链或 `switch` 里追加分支。
- 新增一种类型需要改多个文件。

**为什么坏**：每加一种类型要找齐所有分叉点，漏一处就是 bug，而且不报错。

**目标形态**：判别字段只在入口处使用一次，之后拿到的是"知道自己是谁"的对象。

判别多处 → 每种类型一个对象，行为挂在对象上（策略 / 多态），用注册表查找：

```ts
// before
function format(channel: string, msg: Msg) {
  if (channel === "sms") return msg.body.slice(0, 160);
  else if (channel === "email") return `<p>${msg.body}</p>`;
}
function maxRetries(channel: string) {
  if (channel === "sms") return 1;
  return 3;
}

// after
interface ChannelHandler {
  format(msg: Msg): string;
  maxRetries: number;
}
const sms: ChannelHandler = { format: (m) => m.body.slice(0, 160), maxRetries: 1 };
const email: ChannelHandler = { format: (m) => `<p>${m.body}</p>`, maxRetries: 3 };

export const CHANNELS = { sms, email } satisfies Record<string, ChannelHandler>;
export type Channel = keyof typeof CHANNELS;
```

```python
class ChannelHandler(Protocol):
    max_retries: int
    def format(self, msg: Msg) -> str: ...

CHANNELS: dict[Channel, ChannelHandler] = {"sms": Sms(), "email": Email()}
```

判别只在一处、分支逻辑很短 → 不必拆对象，用判别联合 + 穷尽检查，让编译器替你找漏掉的分支：

```ts
type Shape = { kind: "circle"; r: number } | { kind: "square"; side: number };
function area(s: Shape): number {
  switch (s.kind) {
    case "circle": return Math.PI * s.r ** 2;
    case "square": return s.side ** 2;
    default: { const _exhaustive: never = s; throw new Error(String(_exhaustive)); }
  }
}
```

```python
def area(s: Shape) -> float:
    match s:
        case Circle(r=r): return math.pi * r * r
        case Square(side=side): return side * side
        case _: assert_never(s)
```

**选择**：同一判别出现在 ≥2 处，或类型数量会增长 → 注册表 + 对象。只出现在一处 → 穷尽 switch/match。

**不适用**

- 两个分支、表达的是真实业务条件（`if amount > limit`），不是"按类型选实现"。
- 分支体只有一两行且不会增长——注册表的间接性比 if 更难读。

**确认**：判别字段的字符串比较只剩入口一处（或零处）；新增一种类型只需要加一个文件 / 一个表项，并且漏实现某个方法时类型检查报错。

## 3. 拆掉 flag 参数

**信号**：`send(msg, isSlack: boolean)`、`render(data, mode: "new" | "old")`、`def export(rows, legacy=False)`——参数决定函数走哪条路径，函数体内部 `if (flag)` 把它劈成两半。

**为什么坏**：调用点 `send(m, true)` 看不出意思；两条路径共享一个函数签名，改一条要顾及另一条。

**目标形态**

```ts
// before
function send(msg: Msg, isSlack: boolean) { if (isSlack) { ... } else { ... } }
send(m, true);

// after
function sendSlack(msg: Msg) { ... }
function sendEmail(msg: Msg) { ... }
```

两条路径共享大部分步骤时，把差异部分作为参数传入（一个函数或一个第 2 条里的 handler），而不是传布尔值。

**不适用**：flag 是真正的数据而不是路径选择（`includeArchived: boolean` 只是查询条件）。Python 里 keyword-only 的数据型布尔参数（`*, dry_run: bool`）可读性已足够。

**确认**：调用点不再出现裸 `true/false` 字面量实参；函数体里不再有顶层的 `if (flag)` 二分。

## 4. 边界处解析，内部不再校验

（Parse, don't validate）

**信号**

- 同一个字段在多个函数里判空：`if (!user || !user.email) return`、`cfg.get("timeout") or 30` 出现多次。
- 可选链与默认值层层叠：`data?.items?.[0]?.price ?? 0`。
- `isinstance` / `typeof` 判断散在业务逻辑里。

**为什么坏**：每个函数都要防御"万一不合法"，合法性的定义散落各处、互相不一致；默认值吞掉了本应报错的输入。

**目标形态**：在系统边界（HTTP handler、CLI 参数、读配置、读外部 API 响应）一次性把原始输入解析成强类型；解析失败就在边界报错。内部函数参数是解析后的类型，不再判空。

```ts
import { z } from "zod";
const Order = z.object({ id: z.string(), items: z.array(z.object({ price: z.number() })).min(1) });
type Order = z.infer<typeof Order>;

export function handle(raw: unknown) {
  const order = Order.parse(raw);
  return total(order);
}
function total(order: Order) {
  return order.items.reduce((s, i) => s + i.price, 0);
}
```

```python
@dataclass(frozen=True)
class Order:
    id: str
    items: tuple[Item, ...]

    @classmethod
    def parse(cls, raw: dict) -> "Order":
        items = tuple(Item(price=float(i["price"])) for i in raw["items"])
        if not items:
            raise ValueError("order has no items")
        return cls(id=str(raw["id"]), items=items)
```

项目已有 pydantic / zod / valibot 就用它；没有时用 dataclass / 手写类型守卫，不为一个 MR 引入新依赖，除非用户同意。

**不适用**：输入确实可选且缺省是业务定义（`page ?? 1`）——这是规范，不是防御；保留，但只在边界写一次。

**确认**：内部函数里对已解析字段的判空和默认值消失；非法输入在边界抛出明确错误，并有一条测试。

## 5. 纯逻辑核心，IO 外壳

（Functional core, imperative shell）

**信号**

- 一个函数里交替出现：读数据库 → 判断 → 调 HTTP → 再判断 → 写日志。
- 测试需要 mock 三四个对象才能测一条业务规则。

**为什么坏**：业务规则无法单独测试和复用；IO 失败处理和业务判断纠缠在一起。

**目标形态**：决策提成纯函数（输入数据，输出决定），外壳负责取数据、调纯函数、执行决定。

```ts
// core：纯函数，直接测
export function planReminders(invoices: Invoice[], today: Date): Reminder[] {
  return invoices.filter((i) => !i.paid && daysBetween(i.due, today) >= 7).map(toReminder);
}

// shell：只做 IO
export async function runReminders(db: Db, mailer: Mailer) {
  const reminders = planReminders(await db.unpaidInvoices(), new Date());
  for (const r of reminders) await mailer.send(r);
}
```

**不适用**：函数本身就只是一次 IO 的薄包装，没有决策可提。

**确认**：核心函数的测试不需要 mock；外壳函数里没有业务条件判断。

## 6. 常量与类型的单一定义源

**信号**

- 同一个字符串字面量（`"pending"`、`"sms"`）出现在多个文件。
- 同一形状的 interface / TypedDict / dataclass 在两个文件里各定义一份。
- 魔法数字（`160`、`3`）散在逻辑里。

**为什么坏**：改名或加值时漏改一处，类型系统不报错。

**目标形态**：值只定义一次，类型从值派生；或类型只定义一次，校验器从类型派生。

```ts
export const CHANNELS = ["email", "sms", "slack"] as const;
export type Channel = (typeof CHANNELS)[number];
```

```python
class Channel(StrEnum):
    EMAIL = "email"
    SMS = "sms"
    SLACK = "slack"
```

和第 2 条的注册表一起用时，注册表本身就是定义源：`type Channel = keyof typeof CHANNELS`。

**不适用**：只出现一次的字面量不需要提常量；测试里的期望值不需要引用常量（引用了反而测不出常量被改错）。

**确认**：`grep` 该字面量只剩定义处和测试；重复的类型定义只剩一份。

## 7. 外部依赖走端口与适配器

（Ports & adapters / hexagonal）

**信号**：业务逻辑里直接 `fetch("https://api.twilio...")`、`requests.post(...)`、`boto3.client(...)`、`new OpenAI()`；测试只能 monkeypatch 第三方库。

**为什么坏**：换供应商要改业务代码；测试和网络耦合；第三方的错误类型泄漏进业务逻辑。

**目标形态**：业务侧定义自己需要的最小接口（端口），适配器实现它并封装第三方 SDK；组装点（入口、工厂、DI 容器）把适配器传进来。

```ts
// 端口：属于业务侧，按业务需要命名
export interface SmsGateway { send(to: string, text: string): Promise<void>; }

// 适配器：属于基础设施侧
export class TwilioSms implements SmsGateway {
  constructor(private http: typeof fetch, private token: string) {}
  async send(to: string, text: string) { /* fetch twilio */ }
}
```

```python
class SmsGateway(Protocol):
    def send(self, to: str, text: str) -> None: ...

class TwilioSms:
    def __init__(self, session: requests.Session, token: str) -> None: ...
    def send(self, to: str, text: str) -> None: ...
```

**不适用**

- 内部模块之间——给自己的代码套接口只是多一层跳转。
- 项目已有统一的 HTTP client / SDK 封装层：接到它上面，不另起一套。

**确认**：业务模块不再 import 第三方 SDK；业务测试用一个手写的假实现，不 monkeypatch 第三方库。

## 8. 删除死代码、兜底和单调用 helper

**信号**

- 没有调用者的函数、导出；`_old`、`_v2`、`legacy` 副本；注释掉的代码块。
- `try { ... } catch {}`、`except Exception: pass`、`catch (e) { return null }`——吞掉错误让调用方以为成功。
- `print` / `console.log` 调试输出。
- 只被调用一次、名字没有比内联代码更能说明意图的私有 helper。

**为什么坏**：死代码让读者误以为它有用；吞异常把错误推迟到更远、更难查的地方；单调用 helper 让人多跳一层却没有获得抽象。

**目标形态**：删除。吞异常改为让它抛出，或在真正知道如何处理的那一层处理（重试、转成领域错误、返回明确的失败结果）。调试输出删掉，需要可观测性就用项目已有的 logger。单调用 helper 内联回调用点。

**不适用**

- "没有调用者"但被反射、路由表、插件机制、公共 API 消费者使用——删除前 `grep` 字符串形式的引用，确认不是对外 API。
- helper 只调用一次，但名字承担了解释复杂表达式的作用，且有独立测试价值——保留。

**确认**：删除后 `CHECK` 绿；`mr_scan.py` 的 Defensive / debug 段为空或每条都有理由。
