# booker-qa

restful-booker 接口自动化测试套件。本地 docker 构建被测系统，pytest + httpx + jsonschema，
串行执行，CI 两级门禁，Allure 报告发布至 gh-pages。

## 快速开始

```bash
docker compose up -d --wait      # 构建并启动被测系统，等 healthcheck 通过
pip install -r requirements.txt
pytest -m smoke                  # 冒烟门禁（5 条）
pytest -m "not smoke"            # 全量回归（排除冒烟，避免重复执行）
```

被测系统监听 `127.0.0.1:3001`。换地址用环境变量：

```bash
BOOKER_URL=http://127.0.0.1:3002 pytest
```

## 目录

```
booker-qa/
├── docker-compose.yml           # 被测系统编排 + healthcheck
├── Dockerfile                   # 基于 sut/ 构建，用 alpine 变体
├── sut/                         # 上游源码，锁 commit 619d031
├── conftest.py                  # 会话级 client / token / 自建自删 fixture
├── pytest.ini                   # marker 声明、durations、allure 输出
├── tests/
│   ├── factories.py             # 数据工厂（唯一 lastname + KEY_FIELDS）
│   ├── schemas.py               # jsonschema 契约
│   ├── test_health.py           # 2 条
│   ├── test_auth.py             # 2 条
│   ├── test_create.py           # 2 条
│   ├── test_read.py             # 4 条
│   ├── test_update.py           # 3 条
│   ├── test_delete.py           # 2 条
│   └── test_defects.py          # 14 条（8 个缺陷，strict xfail 固化）
├── probe_baseline.py            # 缺陷验证脚本（第一轮）
├── probe_baseline2.py           # 边界探测脚本（第二轮）
└── .github/workflows/api.yml    # CI：buildx 缓存 + 两级门禁 + Allure 发布
```

## 可自证指标

以下数字全部来自实际运行输出，不含估算：

| 指标 | 值 | 来源 |
|---|---|---|
| 覆盖模块 | 6 个（健康检查 / 鉴权 / 创建 / 查询 / 更新 / 删除） | 测试文件数 |
| 用例总数 | 29 | `pytest --co -q` → `29 tests collected` |
| 冒烟子集 | 5 | `pytest -m smoke` → `5 passed` |
| 全量结果 | 15 passed, 14 xfailed | `pytest` 输出 |
| 单轮耗时 | 2.2s（含 pytest 启动约 3.6s） | `pytest` 输出 `in 2.23s` |
| 确认缺陷 | 8 个，14 条用例固化 | 缺陷表条目数 |
| 数据残留 | 连跑 3 轮，记录数恒定 10（种子数据），零残留 | 三轮后 `GET /booking` 计数 |

## 设计取舍

### 为什么串行执行，不用 `-n 4`

restful-booker 是内存存储（lokijs）+ 全局共享数据，没有"每个用户自己的数据"这个概念，
鉴权只有一个固定管理员账号，不存在 `create_user` 这类隔离手段。

并行跑会让不同 worker 在同一批数据上读写，结果是随机失败。29 条用例串行 2.2 秒，
**不值得为并行的好看牺牲稳定性**——随机失败的套件比没有套件更糟，因为它会让你开始忽略红灯。

### 数据隔离怎么做

没有用户体系，隔离只能靠两条：

1. **自建自删**：`booking` fixture 每条用例自己 POST 一条，用例结束 DELETE 掉
2. **唯一 lastname**：`Auto{uuid4().hex[:8]}` 后缀，使过滤查询能精确摘出自己这条

断言只碰自己创建的 id，绝不引用 `/booking/1` 这种固定 id。

过滤查询的断言用 `== [own_id]` 而不是 `in`：

```python
ids = [item["bookingid"] for item in body]
assert ids == [booking["id"]]
```

`in` 无法发现"过滤参数被服务端忽略、返回了全库"这种情况；`==` 可以。

### 为什么 teardown 用 404 回查，而不看 DELETE 状态码

DELETE 成功返回 201（不是 204），而且**对不存在的 id 返回 405 而非 404**（DEF-008）。
返回码本身携带的信息不足以证明"删掉了"，所以 teardown 必须用详情接口回查：

```python
api.delete(f"/booking/{record['id']}", headers=auth_headers)
assert api.get(f"/booking/{record['id']}").status_code == 404
```

如果清理失败，这条断言会红，而不是让脏数据静默留到后续用例。实测连跑 3 轮，
记录数恒定 10（种子数据），证明清理有效。

### 为什么锁上游 commit

被测系统锁在 `619d03162c050baae7d22fdcf983a22f9da6faed`（2026-10-23）。

`strict xfail` 的语义是"上游修复则套件变红"。如果被测对象版本漂移，无关改动
（依赖升级、字段顺序、默认值变化）也会触发变红，届时无法区分"缺陷修复"与"版本漂移"。
**锁版本是为了让 strict 的语义可控**——测试套件的可信度依赖被测对象的确定性。

`sut/` 目录内容与该 commit 完全一致，未做任何修改。构建用根目录的 `Dockerfile`
（alpine 变体，体积约为上游 Debian 版的 1/8），不改动 `sut/`。

### 为什么 healthcheck 用 `http` 模块而非 `fetch`

`fetch` 是 node 18+ 的全局对象。上游 Dockerfile 当前用 `node:24`，但它在
2026-10-23 的那次提交里才刚从低版本升上来（commit message: "Updated dockerfile node version"）。
用 `require('http')` 不依赖运行时版本，是更稳的选择。

### 为什么不用整字典相等

跨接口一致性断言逐字段比较 `KEY_FIELDS`（firstname / lastname / totalprice /
depositpaid / bookingdates），不用 `fetched == payload`。

整字典相等会在三种情况下假红：服务端补默认字段、trim 空白、`additionalneeds`
缺省为 null。逐字段比较只锁业务关键项。

## 缺陷表

全部经 `probe_baseline.py` / `probe_baseline2.py` 在基线上实测确认，
每条都有对应的 `strict xfail` 用例。上游修复后这些用例会变红。

| ID | 标题 | 期望 | 实际 | 严重级 | 固化用例 |
|---|---|---|---|---|---|
| DEF-001 | checkin 晚于 checkout 仍创建成功 | 400 | 200 + bookingid | 中 | `test_def001_*` |
| DEF-002 | 非法日期格式被转成 `0NaN-aN-aN` 落库 | 400 | 200，脏数据入库且可被查询命中 | **高** | `test_def002_*` |
| DEF-003 | totalprice 接受负数 | 400 | 200 | 中 | `test_def003_*` |
| DEF-004 | totalprice 传字符串 `'abc'` 被静默转成 `null` | 400 | 200，totalprice=null | 中 | `test_def004_*` |
| DEF-005 | firstname 无长度上限（5000 字符通过） | 400 | 200 | 低 | `test_def005_*` |
| DEF-006 | 缺失必填字段返回 500 而非 400 | 400 | 500 Internal Server Error | **高** | `test_def006_*`（5 个参数） |
| DEF-007 | 错误凭据返回 200 + reason 而非 401 | 401 | 200 `{"reason":"Bad credentials"}` | 中 | `test_def007_*` |
| DEF-008 | 对不存在资源做 PUT/PATCH/DELETE 返回 405 而非 404 | 404 | 405 Method Not Allowed | 低 | `test_def008_*`（3 个方法） |

### 复现方式

```bash
# 单条复现
pytest tests/test_defects.py::test_def002_malformed_date_should_be_rejected -v

# 全部缺陷一次性验证（看 xfail 是否都成立）
pytest -m defect -v

# 手工 curl 复现 DEF-002
curl -s -X POST http://127.0.0.1:3001/booking \
  -H 'Content-Type: application/json' \
  -d '{"firstname":"QA","lastname":"T","totalprice":120,"depositpaid":true,
       "bookingdates":{"checkin":"not-a-date","checkout":"2026-12-03"}}'
# 实际返回 200，bookingdates.checkin 变成 "0NaN-aN-aN"
```

### 两个值得讲的

**DEF-002（最严重）**：非法日期不是被拒绝，而是被 `date-and-time` 解析成
`0NaN-aN-aN` 后落库。这类脏数据一旦进存储，下游按日期区间统计入住天数会得到
`NaN`，而且它**能被过滤查询命中**——意味着脏数据会污染正常业务查询。

**DEF-006**：缺必填字段返回 500 而非 400。这不只是状态码不准确，是
**客户端输入错误被上报成服务端故障**。生产环境里这会让错误率监控失真——
用户少填一个字段，你的 5xx 告警就响一次。

### 关于根因

读过 `sut/` 源码后确认：

- `DEF-001/002`：`models/booking.js` 的日期校验只判断字段存在与能否被 `date-and-time`
  解析，没有区间顺序判断，也没有解析失败的兜底
- `DEF-006`：`routes/booking.js` 直接对请求体做属性访问，缺字段时抛 TypeError，
  Express 默认错误处理返回 500

## CI

两级门禁，冒烟失败即短路，报告 step 用 `if: always()` 保证失败也有产物：

```
buildx 缓存构建 → docker compose up --wait → pytest -m smoke
                                            → pytest -m "not smoke"
                                            → Allure → gh-pages
```

`--clean-alluredir` 特意**没有**放在 `pytest.ini` 的 `addopts` 里：
两段跑会互相清空，导致冒烟结果丢失。CI 里显式 `rm -rf allure-results` 一次，
allure 每次写新的 UUID 文件，追加不冲突，两段结果合并成一份报告。

## 已知局限

- **只有接口层，没有 UI/E2E**。restful-booker 没有界面，硬塞 E2E 需要再引入一套被测系统，
  两个系统的就绪判据、数据模型、清理方式完全不同，混在一个 conftest 里只会变垃圾场。
- **业务复杂度有限**。5 个接口，没有微服务、消息队列、异步任务。
  这套东西证明的是"能独立搭可运行、可验证的测试工程"，不是"能测复杂业务系统"。
- **变异测试未做**。曾计划对基线正确行为注入变异体评估套件捕获能力
  （首轮捕获率 → 存活变异体暴露盲区 → 补用例），需要 fork 源码 + patch 管理，
  本次未纳入。前置条件已探测：`additionalneeds` 在详情接口确实回显，M2 类变异体可观测。

## 下一步（如果要继续做）

1. **变异测试**：`mutants/` 下放 patch，`docker-compose.mutant.yml` 用独立项目名
   `-p mutant` 和独立端口 3002，靠 `BOOKER_URL` 切过去；`grep` 必须同时匹配
   `FAILED` 和 `ERROR`（fixture 异常记 ERROR，漏了会把 killed 误判成 survived）
2. **E2E 独立成仓库**：SauceDemo 3 条冒烟，不要塞进本仓库
3. **加 `pytest-rerunfailures` 前先想清楚**：重跑是掩盖 flaky 的临时手段，
   必须先分类根因（时序 / 数据 / 环境 / 第三方）

## 上游

[mwinteringham/restful-booker](https://github.com/mwinteringham/restful-booker) @ `619d031`
