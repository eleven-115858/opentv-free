# 这个版本改了什么

基于 [nexu-io/opentv](https://github.com/nexu-io/opentv) 的提交 `7711ae7a`（2026-12-26）修改，修改日期 2026-12-26。
原项目版权：Copyright 2026 OpenTV Contributors (OpenDesign)，Apache-2.0。

## 去掉的
| 内容 | 改动的主要文件 |
|---|---|
| 登录、账号页、登录状态 | `server/index.ts` `server/providers/opendesign.ts` `web/src/store/useAppStore.ts` `web/src/components/common/LoginButton.tsx` `web/src/components/settings/` `web/src/components/chrome/` |
| 官方托管模型（要登录才能用） | `server/providers/store.ts` |
| 会员、定价、充值入口 | `shared/runtime-config.ts` `web/src/router/index.tsx` `web/src/components/common/AttributedOutboundLink.tsx` |
| 首页横幅、活动公告 | `server/index.ts` `web/src/components/home/HomeView.tsx` |
| 飞书群、Discord、点星按钮 | `web/src/components/common/CommunityChat.tsx`（已删） `web/src/components/chrome/ProjectTabBar.tsx` |
| 使用统计上报 | `shared/tracking-guards.ts` |
| 不开源的 `@powerformer/vela-cli`、`@powerformer/prism-client` | `package.json` `server/pricing-client.ts` |
| 原公司的自动发布流程 | `.github/workflows/`（已删） |
| 原公司的维护人名单、问题模板、投稿和安全联系方式、官方版安装说明 | `.github/` `CONTRIBUTING.md` `CODE_OF_CONDUCT.md` `SECURITY.md` `install.md`（已删） |

## 加上的
- `extras/h3-cloud-gpu/`：云显卡对接工具，单独按 AGPL-3.0 开源。
- `启动.bat`：双击启动网页版。
- 关于页写明原项目、版权方和“非官方修改版”。

## 没动的
`LICENSE` 原样保留；`NOTICE` 原文保留，只在末尾加了一段修改说明。代码里还留着一些不会再用到的付费相关代码。

## 测试
原项目自带的测试没有跟着改。测登录、付费、统计、官方发布流程的那些，在这个版本里会失败。
