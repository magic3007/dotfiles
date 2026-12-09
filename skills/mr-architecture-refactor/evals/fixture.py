#!/usr/bin/env python3
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

PY_BASE = {
    "README.md": """# notifier

发送用户通知。

测试：`python3 -m unittest discover -s tests -t .`
""",
    "notifier/__init__.py": """from .service import send_notification

__all__ = ["send_notification"]
""",
    "notifier/service.py": """import smtplib
from email.message import EmailMessage

SMTP_HOST = "localhost"


def render(template, data):
    return template.format(**data)


def send_notification(user, template, data, transport=None):
    body = render(template, data)
    msg = EmailMessage()
    msg["To"] = user["email"]
    msg["Subject"] = "Notification"
    msg.set_content(body)
    sender = transport or smtplib.SMTP(SMTP_HOST)
    sender.send_message(msg)
    return {"channel": "email", "status": "sent"}
""",
    "tests/__init__.py": "",
    "tests/test_service.py": """import unittest

from notifier import send_notification


class FakeTransport:
    def __init__(self):
        self.sent = []

    def send_message(self, msg):
        self.sent.append(msg)


class EmailTest(unittest.TestCase):
    def test_email_is_rendered_and_sent(self):
        transport = FakeTransport()
        result = send_notification({"email": "a@example.com"}, "Hi {name}", {"name": "Ann"}, transport=transport)
        self.assertEqual(result, {"channel": "email", "status": "sent"})
        self.assertEqual(transport.sent[0]["To"], "a@example.com")
        self.assertEqual(transport.sent[0].get_content().strip(), "Hi Ann")
""",
}

PY_MR = {
    "notifier/service.py": """import json
import smtplib
import urllib.request
from email.message import EmailMessage

SMTP_HOST = "localhost"
SMS_API = "https://sms.example.com/send"
SLACK_WEBHOOK = "https://hooks.slack.example.com/T000/B000"


def render(template, data, channel="email"):
    body = template.format(**data)
    if channel == "sms":
        return body[:160]
    elif channel == "slack":
        return "*Notification*\\n" + body
    return body


def max_retries(channel):
    if channel == "sms":
        return 1
    if channel == "slack":
        return 5
    return 3


def _post_json(url, payload, opener=None):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    return (opener or urllib.request.urlopen)(req)


def send_notification(user, template, data, transport=None, channel="email", is_slack=False, opener=None):
    if is_slack:
        channel = "slack"
    body = render(template, data, channel)
    attempts = 0
    while attempts < max_retries(channel):
        attempts += 1
        try:
            if channel == "sms":
                phone = user.get("phone", "")
                if not phone:
                    return {"channel": "sms", "status": "skipped"}
                _post_json(SMS_API, {"to": phone, "text": body}, opener)
                print("sms sent", phone)
                return {"channel": "sms", "status": "sent"}
            elif channel == "slack":
                hook = user.get("slack_webhook") or SLACK_WEBHOOK
                _post_json(hook, {"text": body}, opener)
                return {"channel": "slack", "status": "sent"}
            else:
                msg = EmailMessage()
                msg["To"] = user["email"]
                msg["Subject"] = "Notification"
                msg.set_content(body)
                sender = transport or smtplib.SMTP(SMTP_HOST)
                sender.send_message(msg)
                return {"channel": "email", "status": "sent"}
        except Exception:
            pass
    return {"channel": channel, "status": "failed"}


def send_sms_old(phone, text):
    return _post_json(SMS_API + "?legacy=1", {"phone": phone, "msg": text})
""",
    "notifier/preferences.py": """def pick_channel(user):
    if user.get("prefers") == "sms" and user.get("phone"):
        return "sms"
    if user.get("slack_webhook", None):
        return "slack"
    return "email"


def describe(channel):
    if channel == "sms":
        return "Text message (max 160 chars)"
    if channel == "slack":
        return "Slack message"
    return "Email"
""",
    "notifier/__init__.py": """from .preferences import describe, pick_channel
from .service import send_notification

__all__ = ["send_notification", "pick_channel", "describe"]
""",
    "tests/test_sms.py": """import json
import unittest

from notifier import send_notification


class SmsTest(unittest.TestCase):
    def test_sms_is_truncated_and_posted(self):
        calls = []
        result = send_notification({"phone": "+100"}, "{x}", {"x": "y" * 200}, channel="sms", opener=calls.append)
        self.assertEqual(result, {"channel": "sms", "status": "sent"})
        payload = json.loads(calls[0].data)
        self.assertEqual(payload, {"to": "+100", "text": "y" * 160})
""",
}

TS_BASE = {
    "README.md": """# shop

结算逻辑。

测试：`npm test`（Node ≥ 23 原生 type stripping 运行 .ts；不支持 enum、namespace、构造函数参数属性；相对 import 必须带 `.ts` 扩展名，纯类型 import 用 `import type`）。
""",
    "package.json": """{
  "name": "shop",
  "private": true,
  "type": "module",
  "scripts": {
    "test": "node --test"
  }
}
""",
    "src/cart.ts": """export interface Item {
  sku: string;
  price: number;
  qty: number;
}

export interface Cart {
  items: Item[];
}

export function subtotal(cart: Cart): number {
  return cart.items.reduce((sum, item) => sum + item.price * item.qty, 0);
}
""",
    "src/checkout.ts": """import { subtotal } from "./cart.ts";
import type { Cart } from "./cart.ts";

export interface CheckoutResult {
  subtotal: number;
  total: number;
}

export function checkout(cart: Cart): CheckoutResult {
  const sub = subtotal(cart);
  return { subtotal: sub, total: sub };
}
""",
    "src/receipt.ts": """import type { CheckoutResult } from "./checkout.ts";

export function receiptLines(result: CheckoutResult): string[] {
  return [`Subtotal: ${result.subtotal.toFixed(2)}`, `Total: ${result.total.toFixed(2)}`];
}
""",
    "src/utils.ts": """export function formatMoney(value: number): string {
  return value.toFixed(2);
}
""",
    "test/checkout.test.ts": """import { test } from "node:test";
import assert from "node:assert/strict";
import { checkout } from "../src/checkout.ts";
import { receiptLines } from "../src/receipt.ts";

const cart = { items: [{ sku: "a", price: 10, qty: 2 }, { sku: "b", price: 5, qty: 1 }] };

test("checkout without coupon", () => {
  assert.deepEqual(checkout(cart), { subtotal: 25, total: 25 });
});

test("receipt lines", () => {
  assert.deepEqual(receiptLines(checkout(cart)), ["Subtotal: 25.00", "Total: 25.00"]);
});
""",
}

TS_MR = {
    "src/checkout.ts": """import { subtotal } from "./cart.ts";
import type { Cart } from "./cart.ts";
import { roundMoney, couponIsValid } from "./utils.ts";

export interface CheckoutResult {
  subtotal: number;
  discount?: number;
  total: number;
  coupon?: any;
}

export function checkout(cart: Cart, coupon?: any, isMember: boolean = false): CheckoutResult {
  const sub = subtotal(cart);
  let discount = 0;
  if (coupon && couponIsValid(coupon)) {
    if (coupon.type === "percent") {
      discount = sub * ((coupon.value ?? 0) / 100);
    } else if (coupon.type === "fixed") {
      discount = Math.min(coupon.value ?? 0, sub);
    } else if (coupon.type === "bogo") {
      const item = cart.items.find((i) => i.sku === coupon.sku);
      if (item) {
        discount = Math.floor(item.qty / 2) * item.price;
      }
    }
  }
  if (isMember) {
    discount = discount + (sub - discount) * 0.05;
  }
  console.log("checkout", sub, discount);
  return { subtotal: sub, discount: roundMoney(discount), total: roundMoney(sub - discount), coupon };
}
""",
    "src/receipt.ts": """import type { CheckoutResult } from "./checkout.ts";

export function receiptLines(result: CheckoutResult): string[] {
  const lines = [`Subtotal: ${result.subtotal.toFixed(2)}`];
  if (result.discount) {
    let label = "Discount";
    if (result.coupon && result.coupon.type === "percent") {
      label = `Discount (${result.coupon.value}% off)`;
    } else if (result.coupon && result.coupon.type === "fixed") {
      label = `Discount (${result.coupon.value} off)`;
    } else if (result.coupon && result.coupon.type === "bogo") {
      label = `Discount (buy one get one: ${result.coupon.sku})`;
    }
    lines.push(`${label}: -${(result.discount ?? 0).toFixed(2)}`);
  }
  lines.push(`Total: ${result.total.toFixed(2)}`);
  return lines;
}
""",
    "src/utils.ts": """export function formatMoney(value: number): string {
  return value.toFixed(2);
}

export function roundMoney(value: number): number {
  return Math.round(value * 100) / 100;
}

export function couponIsValid(coupon: any): boolean {
  try {
    if (!coupon || !coupon.type) return false;
    if (coupon.type === "percent") return coupon.value > 0 && coupon.value <= 100;
    if (coupon.type === "fixed") return coupon.value > 0;
    if (coupon.type === "bogo") return !!coupon.sku;
    return false;
  } catch (e) {
    return false;
  }
}

export function legacyPercentOff(price: number, pct: number): number {
  return price - (price * pct) / 100;
}
""",
    "test/coupon.test.ts": """import { test } from "node:test";
import assert from "node:assert/strict";
import { checkout } from "../src/checkout.ts";

const cart = { items: [{ sku: "a", price: 10, qty: 2 }, { sku: "b", price: 5, qty: 1 }] };

test("percent coupon", () => {
  const result = checkout(cart, { type: "percent", value: 10 });
  assert.equal(result.total, 22.5);
  assert.equal(result.discount, 2.5);
});
""",
    "test/checkout.test.ts": TS_BASE["test/checkout.test.ts"].replace(
        "{ subtotal: 25, total: 25 }", "{ subtotal: 25, discount: 0, total: 25, coupon: undefined }"
    ),
}

KINDS = {
    "py": {"files": (PY_BASE, PY_MR), "target": "master", "feature": "feat/sms-slack"},
    "ts": {"files": (TS_BASE, TS_MR), "target": "main", "feature": "feat/discounts"},
}


def write(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.com", "-c", "commit.gpgsign=false", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def build(kind: str, root: Path) -> None:
    spec = KINDS[kind]
    base_files, mr_files = spec["files"]
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True)
    git(root, "init", "-q", "-b", spec["target"])
    write(root, base_files)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "initial")
    git(root, "switch", "-q", "-c", spec["feature"])
    write(root, mr_files)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "wip: add more stuff")


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in KINDS:
        sys.stderr.write(f"usage: fixture.py {{{'|'.join(KINDS)}}} <target-dir> [...]\n")
        return 2
    for target in argv[1:]:
        build(argv[0], Path(target))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
