# mall 缺陷记录

本轮共确认 6 个缺陷：5 个由自动化 `xfail` 用例稳定复现，1 个（BUG-MALL-006）为手工发现，为避免污染会员优惠券历史未纳入自动化。

| 编号 | 级别 | 模块 | 现象 | 自动化 |
|---|---|---|---|---|
| BUG-MALL-001 | 高 | 优惠券领取 | 并发领券突破 `perLimit` | CONC-01（xfail） |
| BUG-MALL-002 | 高 | 订单/库存 | 同一购物车并发下单生成多笔订单，库存锁变负 | CONC-02（xfail） |
| BUG-MALL-003 | 高 | 订单 | 会员可越权查看、取消其他会员订单 | SEC-01/02（xfail） |
| BUG-MALL-004 | 中 | 购物车 | 数量可更新为 0/负数 | CART-05（xfail） |
| BUG-MALL-005 | 中 | 购物车 | 不存在的商品/SKU 可加入购物车 | CART-06（xfail） |
| BUG-MALL-006 | 中 | 优惠券/订单 | 删除已领取优惠券后，会员订单确认/下单 NPE | 手工 |

## BUG-MALL-001 并发领取优惠券突破 perLimit

**复现**

1. admin 创建优惠券：`perLimit=1`、`publishCount=100`、`memberLevel=4`，领取时间已开始。
2. 会员 `test` 使用同一 token 并发调用 `POST /member/coupon/add/{couponId}` 10 次。
3. 统计返回 `code=200` 的次数，并查询 `sms_coupon_history`。

**期望**：同一会员最多成功 1 次（`perLimit=1`）。

**实际**：最终回归中 coupon id=60 被 member id=1 领取 **3 次**；更早的 coupon id=33 在 10 并发手工验证中成功 **4 次**。

**证据**

```sql
SELECT c.id,c.name,c.per_limit,COUNT(h.id) claims
FROM sms_coupon c JOIN sms_coupon_history h ON h.coupon_id=c.id
WHERE c.per_limit=1 AND h.member_id=1
GROUP BY c.id,c.name,c.per_limit HAVING COUNT(h.id)>1;
-- 60 autotest-58c196ef 1 3
```

**根因**：`UmsMemberCouponServiceImpl.add` 是“查券 → 查历史 → 插入历史 → 扣券数量”的读改写流程，没有事务、行锁或唯一约束；多个请求同时通过“未领取”检查后都执行了插入。

**修复建议**

- 用事务 + 对会员/优惠券行加悲观锁，或 Redis 分布式锁；
- 用原子 SQL `UPDATE sms_coupon SET count=count-1 WHERE id=? AND count>0` 并校验影响行数；
- 对领取记录增加唯一约束/幂等键（如果业务是每人限领，则可对 `(coupon_id, member_id)` 唯一）；
- 补并发回归用例。

## BUG-MALL-002 同一购物车并发下单生成多笔订单并破坏库存锁

**复现**

1. `test` 会员购物车只保留 1 个 SKU（商品 26 / SKU 110，数量 1）。
2. 5 个线程同时调用 `POST /order/generateOrder`，请求体相同：`cartIds=[该购物车项]`、地址 4、无优惠券。
3. 统计成功订单；再逐笔调用 `cancelUserOrder` 取消。

**期望**：同一购物车只能生成 1 笔订单；取消后库存锁回到原值。

**实际**：

- 5 个线程全部返回“下单成功”，生成 **5 笔不同订单**；
- 多次回归后 `pms_sku_stock.lock_stock` 变为 **-8**（SKU 110，测试后已手工重置为 0）。

**根因**

- `generateOrder` 没有幂等键；多个事务在购物车被删除前都读到了同一购物车项；
- 删除购物车项和锁定库存在事务/行锁层面没有形成“只有一个成功”的约束；
- `lockStock` 是“查库存 → 内存 +数量 → 更新”的读改写，并发下会丢失增量，而取消订单时每笔都执行 `lock_stock - quantity`，最终变成负数。

**修复建议**

- 下单接口引入幂等 token/requestId，或对购物车项加 `SELECT ... FOR UPDATE`；
- 库存锁使用原子更新：`UPDATE pms_sku_stock SET lock_stock=lock_stock+? WHERE id=? AND stock-lock_stock>=?`，并校验影响行数；
- 取消/支付回调同样使用幂等状态机；
- 用数据库事务和唯一索引保证一笔购物车只能生成一笔订单。

## BUG-MALL-003 会员可越权查看、取消其他会员订单

**复现**

1. `test` 会员（id=1）创建一笔待支付订单（自动化中自动完成）。
2. 用另一会员 `windy`（id=3）的 token 访问 `GET /order/detail/{orderId}`。
3. 用 `windy` token 调用 `POST /order/cancelUserOrder?orderId={orderId}`。

**期望**：返回 403/404，不能看到/取消别人的订单。

**实际**：详情接口返回 `code=200`；取消接口返回 `code=200`，订单状态由 0 变为 4。手工验证中 `windy` 成功查看了 `test` 的订单 83 并将其取消。

**根因**：订单详情/取消服务只按 `orderId` 查询和更新，没有把当前登录会员的 `memberId` 加入查询条件；控制器也没有做归属校验。

**修复建议**

- `detail`/`cancelUserOrder`/`deleteOrder`/`confirmReceiveOrder` 等所有会员订单接口都必须带 `andMemberIdEqualTo(currentMember.getId())`；
- 更稳妥的做法是先查当前会员订单，再按订单 id 操作；越权返回 404/403；
- 增加“同会员正常访问、另一会员访问被拒绝”的权限矩阵用例。

## BUG-MALL-004 购物车数量允许 0/负数

**复现**

1. `test` 会员加购商品 26 / SKU 110，数量 1。
2. 调用 `GET /cart/update/quantity?id={id}&quantity=-1`。

**期望**：返回校验错误，数量保持 1。

**实际**：返回 `code=200`，购物车列表中的数量变为 **-1**。

**根因**：`OmsCartItemController.updateQuantity` 只把数量传给 service，没有校验 `quantity > 0`；数据库字段也没有非负约束。

**修复建议**：在 Controller/DTO 层做 `@Min(1)` 校验，service 二次校验；返回 400；补数量为 0、负数、超大值的用例。

## BUG-MALL-005 不存在的商品/SKU 可加入购物车

**复现**

1. 调用 `POST /cart/add`，`productId=987654321`、`productSkuId=987654321`、`quantity=1`。
2. 查询 `GET /cart/list`。

**期望**：返回“商品不存在/SKU 不存在”，不写购物车。

**实际**：返回 `code=200`，购物车中新增一条 `productId=987654321`、名称为空的记录。

**根因**：购物车添加逻辑没有校验商品/SKU 是否存在、是否属于同一商品、是否上架；直接按请求参数写入了 `oms_cart_item`。

**修复建议**：校验商品存在且上架、SKU 属于该商品且有库存；校验失败不落库；补无效商品、无效 SKU、SKU 与商品不匹配的用例。

## BUG-MALL-006 删除已领取优惠券后会员下单 NPE（手工）

**发现过程**：自动化测试清理测试优惠券时，错误地删除了已经被 `test` 会员领取的测试券；随后会员调用 `/order/generateConfirmOrder` / `/order/generateOrder` 时，服务端抛出异常。

**复现**

1. 会员领取一张优惠券。
2. admin 调用 `/coupon/delete/{couponId}` 删除该券。
3. 会员加购商品后进入订单确认或下单。

**日志证据**

```text
ERROR ... Servlet.service() ... threw exception
java.lang.NullPointerException: Cannot invoke "com.macro.mall.model.SmsCoupon.getUseType()"
because the return value of "com.macro.mall.portal.domain.SmsCouponHistoryDetail.getCoupon()" is null
at ... OmsPortalOrderServiceImpl.generateOrder ...
```

**根因**：`sms_coupon_history` 仍保留已领取记录，但 `sms_coupon` 行被物理删除；`UmsMemberCouponServiceImpl.listCart` 遍历历史时直接访问 `coupon.getUseType()`，没有判空/过滤。

**修复建议**

- 后台删除优惠券时校验是否存在领取记录，存在则禁止物理删除，改为软删除/失效；
- 如允许删除，需级联处理领取历史，或在查询中 `INNER JOIN`/过滤 coupon 为空的历史；
- 为优惠券/历史表建立外键或明确的数据归档策略。

**说明**：为避免该缺陷污染测试会员历史，自动化用例改为不删除已被领取的测试券；这条缺陷通过手工复现并保留日志证据。

