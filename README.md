# mall 商城接口自动化测试

GitHub：[YYX-hzwz/mall-autotest](https://github.com/YYX-hzwz/mall-autotest)

被测系统：[macrozheng/mall](https://github.com/macrozheng/mall)（`master` 分支，Spring Boot 3.5.14，Java 17 编译，本机用 JDK 21 运行）。

测试范围：

- `mall-admin`（后台管理，端口 8080）：登录、商品、优惠券、订单
- `mall-portal`（前台商城，端口 8085）：登录、首页、商品、优惠券领取、购物车、下单、取消订单
- 业务链路：商品 → 购物车 → 确认订单 → 使用优惠券下单 → 后台查单 → 取消订单 → 优惠券恢复
- 测试类型：接口功能、状态一致性、越权访问、并发/幂等、参数校验

## 测试结果

```text
36 条自动化测试：30 passed, 6 xfailed
```

6 条 xfail 是已复现的真实缺陷（不是环境问题）：

| 用例 | 缺陷 | 现象 |
|---|---|---|
| CONC-01 | BUG-MALL-001 | 并发领券突破 `perLimit`，最终回归同一会员领取 3 次 |
| CONC-02 | BUG-MALL-002 | 同一购物车 5 并发下单生成 5 笔订单，取消后库存锁变负 |
| SEC-01 | BUG-MALL-003 | 会员可查看其他会员订单详情 |
| SEC-02 | BUG-MALL-003 | 会员可取消其他会员未支付订单 |
| CART-05 | BUG-MALL-004 | 购物车数量更新为 -1 成功并落库 |
| CART-06 | BUG-MALL-005 | 加入不存在的商品/SKU 也返回成功并写入购物车 |

另外手工确认 1 个问题：删除已领取的优惠券后，会员优惠券历史变成孤儿数据，导致订单确认/下单 NPE（BUG-MALL-006，详见 [docs/defects.md](docs/defects.md)）。

## 环境

| 组件 | 用途 | 本机方式 |
|---|---|---|
| MySQL 5.7 | mall 数据库 | 本机服务，端口 3306，root/root，库 `mall` |
| Redis | 购物车、登录、首页缓存 | 本机服务，端口 6379 |
| MongoDB 4.4 | mall-portal 会员收藏/浏览/关注 | Docker 容器 `mall-mongo`，端口 27017 |
| RabbitMQ 3.9 | 订单超时取消等消息 | Docker 容器 `mall-rabbit`，端口 5672/15672，用户 `mall/mall`，vhost `/mall` |
| 测试框架 | Python + requests + pytest | Python 3.14，pytest-html 生成报告 |

`mall-admin` 只需要 MySQL + Redis；`mall-portal` 额外需要 MongoDB + RabbitMQ。本次没有启动 `mall-search`（需要 Elasticsearch），也没有测支付宝回调。

## 启动被测系统

### 1. 数据库

```powershell
mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS mall DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
mysql -uroot -proot --default-character-set=utf8mb4 mall < C:\Users\HP\mall\document\sql\mall.sql
```

### 2. MongoDB / RabbitMQ（Docker）

有 Docker Desktop 时，可以直接运行仓库自带的脚本（幂等，容器已存在会复用）：

```powershell
Set-Location C:\Users\HP\mall-autotest
powershell -ExecutionPolicy Bypass -File .\scripts\start-deps.ps1
```

脚本等价于下面的手动命令：

```powershell
docker run -d --name mall-mongo -p 27017:27017 mongo:4
docker run -d --name mall-rabbit -p 5672:5672 -p 15672:15672 rabbitmq:3.9.11-management
docker exec mall-rabbit rabbitmqctl add_user mall mall
docker exec mall-rabbit rabbitmqctl add_vhost /mall
docker exec mall-rabbit rabbitmqctl set_permissions -p /mall mall ".*" ".*" ".*"
```

如果容器已经存在，只需 `docker start mall-mongo mall-rabbit`。

### 3. 构建并启动后端

```powershell
$env:JAVA_HOME = "C:\Program Files\JetBrains\IntelliJ IDEA Community Edition 2025.2.6.1\jbr"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
Set-Location C:\Users\HP\mall

mvn -B -s .mvn-settings.xml -pl mall-admin -am -DskipTests "-Ddocker.skip=true" package
mvn -B -s .mvn-settings.xml -pl mall-portal -am -DskipTests "-Ddocker.skip=true" package

java -jar mall-admin\target\mall-admin-1.0-SNAPSHOT.jar
java -jar mall-portal\target\mall-portal-1.0-SNAPSHOT.jar
```

`-Ddocker.skip=true` 用于跳过原项目里的 Docker 镜像构建（插件默认连一个不存在的远程 Docker 地址）。

### 4. 运行测试

```powershell
Set-Location C:\Users\HP\mall-autotest
C:\Users\HP\AppData\Local\Python\pythoncore-3.14-64\python.exe -m pytest -q
```

也可以使用脚本：`powershell -ExecutionPolicy Bypass -File .\scripts\run-tests.ps1 -Python "C:\Users\HP\AppData\Local\Python\pythoncore-3.14-64\python.exe"`。

报告生成在 [reports/report.html](reports/report.html)，仓库中保留最近一次回归的报告。

## 测试账号与数据

- 后台：`admin` / `macro123`
- 前台会员：`test` / `123456`（另一会员 `windy` / `123456` 用于越权用例）
- 商品：id 26 / SKU 110，收货地址 id 4（都来自 `mall.sql` 种子数据）
- 配置在 `.env`，模板见 [.env.example](.env.example)

注意：

- 测试会创建新的优惠券；为避免 BUG-MALL-006，**不会删除已经被领取的优惠券**，所以库里会保留少量 `autotest-*` 测试券。
- 测试会清空 `test` 会员购物车、取消并删除自己生成的订单。
- BUG-MALL-002 的并发用例会破坏 SKU 110 的 `lock_stock`，回归后需手工重置：

```sql
UPDATE pms_sku_stock SET lock_stock = 0 WHERE id = 110;
```

## 目录结构

```text
mall-autotest/
├── conftest.py              # 登录、购物车清理、优惠券工厂
├── framework/
│   ├── settings.py          # .env 配置
│   ├── client.py            # admin/portal 双端 API 客户端
│   ├── assertions.py        # code=200 / 401/403 断言
│   └── helpers.py           # 商品、SKU、购物车、优惠券、订单操作
├── tests/
│   ├── test_01_auth.py      # 双端登录与 token 隔离
│   ├── test_02_catalog.py   # 商品/首页/搜索/分类
│   ├── test_03_coupon.py    # 优惠券 CRUD 与领取
│   ├── test_04_cart.py      # 购物车增删改查 + 两个参数校验缺陷
│   ├── test_05_order.py     # 确认订单、下单、后台查单、取消恢复优惠券
│   ├── test_06_security.py  # 订单越权
│   └── test_07_concurrency.py # 并发领券、并发下单
├── docs/
│   ├── test_plan.md
│   ├── test_cases.md
│   ├── defects.md
│   ├── test_report.md
│   └── interview-qa.md
├── scripts/
│   ├── start-deps.ps1      # 启动/初始化 MongoDB、RabbitMQ
│   └── run-tests.ps1
├── docker-compose.yml      # Mongo/RabbitMQ 依赖容器
└── reports/report.html
```

## 相关文档

- [测试方案](docs/test_plan.md)
- [测试用例](docs/test_cases.md)（36 条自动化 + 15 条手工）
- [缺陷记录](docs/defects.md)
- [测试报告](docs/test_report.md)
- [面试问答](docs/interview-qa.md)
