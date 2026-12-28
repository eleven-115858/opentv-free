# OpenTV 免费版（非官方修改版）

在自己电脑上做 AI 短剧的无限画布：**剧本 → 分镜 → 出图 → 出视频 → 合成**。
不用登录，没有会员和充值，没有广告。模型用你自己的 API 密钥，或者接自己的显卡。

> **原项目：[nexu-io/opentv](https://github.com/nexu-io/opentv)，版权归 OpenTV Contributors（OpenDesign）/ 上海智启心源人工智能科技有限公司所有，按 Apache-2.0 开源。**
> 这里是个人做的免费修改版，和原公司没有合作或隶属关系，也不是官方版本。“OpenTV”“OpenDesign”的名称和标志归原公司。想用官方版请去原仓库下载。

## 和官方版有什么不同
- 去掉了登录、账号、会员、定价、充值入口，也去掉了只能登录后用的官方托管模型。
- 去掉了首页广告横幅、活动公告、飞书群和 Discord 入口。
- 不向原公司发送使用统计。
- 去掉了两个不开源的组件：`@powerformer/vela-cli`（登录程序）和 `@powerformer/prism-client`（价格程序）。
- 加了 [云显卡对接工具](extras/h3-cloud-gpu/)：把租来的显卡接进来，跑 MiniMax H3 出视频。

改了哪些文件见 [CHANGES.md](CHANGES.md)。画布、智能导演、模板、技能、导出都还在。

## 怎么用（Windows）
1. 点本页绿色的 **Code → Download ZIP**，解压。
2. 双击 `启动.bat`。第一次会自动下载 Node.js、FFmpeg 和组件，再编译，要几分钟，黑窗口别关。好了会自动打开 http://127.0.0.1:41730 。
3. 在设置 → 模型供应商里填自己的 API 密钥。密钥只存在你自己电脑上。

Node.js 和 FFmpeg 只放在解压出来的 `runtime` 文件夹里，不改系统设置；电脑上已经装过就直接用。不想用了，关掉黑窗口，删掉整个文件夹就行（你的项目在 `OpenTVProjects`，设置和密钥在 `.opentv\free`，都在用户文件夹里，要另外删；密钥是明文存的，别把里面的 `config.json` 发给别人）。

Mac / Linux：先装 Node.js 22.19+ 和 FFmpeg，再运行 `npm install && npm run build && npm start`。

**软件免费，模型不一定免费**：用别家的 API 出图、出视频，费用由那一家收。

## 还没做的
- 只在 Windows 上试过从源码启动的网页版。`desktop/` 里的桌面安装包还没改，现在打不出来。

## 遇到问题
这是个人改的版本，原公司不负责，请别去找他们反馈。

## 许可证
沿用原项目的 [Apache-2.0](LICENSE)，原来的版权说明在 [NOTICE](NOTICE)，原来的英文说明在 [README.upstream.md](README.upstream.md)。
`extras/h3-cloud-gpu/` 是单独的程序，按 AGPL-3.0 开源，见那个文件夹里的说明。
