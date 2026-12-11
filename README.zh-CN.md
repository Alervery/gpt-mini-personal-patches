[English](README.md) | [简体中文](README.zh-CN.md)

<div align="center">

<img src="./docs/images/app-icon.png" width="100" alt="GPT Mini 个人改造补丁（公开版）项目图标" />

# GPT Mini 个人改造补丁（公开版）

</div>

针对 **CoimgRain 的 Codex Mini / GPT Mini 桌面版 5.11.1（v5.11.1a）** 的可回滚改造层。保留上游账号、会员、授权、原有连接与聊天逻辑，补充项目路径归一、分组公平分页、折叠屏双栏和用户自备的线路入口。

这是补丁源码与工具包，**不是完整 GPT Mini 安装程序**。采用上游的非商业源码许可，不能称为 MIT 或不限制商业使用的开源项目。请先阅读 [LICENSE](LICENSE) 与 [上游说明](UPSTREAM.md)。

## 下载和首次使用

1. 从 [CoimgRain/Codex-Mini 官方发行页](https://github.com/CoimgRain/Codex-Mini/releases/tag/codex-mini-v5.11.1) 自行安装并配置 GPT Mini；账号和授权按上游方式办理。
2. 从[本仓库 Releases](https://github.com/Alervery/gpt-mini-personal-patches/releases/latest)下载补丁 ZIP，用 `SHA256SUMS` 校验，解压到独立目录。需要 Python 3.10+ 与 Node.js（本次使用本机 Node 语法检查）。
3. 先关闭要修改的 GPT Mini，再在补丁目录执行只读检查和隔离构建。`--root` 是你自己的安装目录，不是补丁目录。

```powershell
$miniRoot = Join-Path $env:LOCALAPPDATA 'Programs/GPT Mini'
python patch.py check --root $miniRoot
python patch.py build --root $miniRoot
```

检查通过后，用 `apply` 安装到指定目录：

```powershell
python patch.py apply --root $miniRoot
```

输出会给出本次快照目录。**保留该目录**，它用于恢复你自己的原版文件，不要上传。重新打开 GPT Mini 后，按上游正常方式授权，在同一服务上打开 `/codex/foldable-ui`，沿用自己的授权信息。补丁不会替你登录，也不提供作者的服务或账号。

折叠屏/宽屏达到 600×480 CSS 像素时显示可拖动项目双栏，可恢复左右各半；窄屏回到原有浮层布局。实际铰链、不同 Android WebView 与远程账号流程没有在本次发行重新验收。

## 可选：填写自己的三条线路

默认线路配置为空。若已有自己管理的 Mini 服务入口，复制 `routes.example.json` 到私人目录，为需要的 `local`、`relay`、`ipv6` 填 `baseUrl` 和 `enabled:true`，再让 **GPT Mini 服务进程**读取环境变量 `GPT_MINI_PUBLIC_ROUTES_FILE` 指向该文件。

入口须是你自己控制、能验证同一授权信息的服务。IPv6 栏只接受 HTTPS；示例没有 DDNS、证书、地址、令牌或端口转发配置。补丁不启动代理、不改防火墙、不申请证书，不检测到一个地址就假装已经连通。

使用 `?transport=ipv6` 时，页面请求限制在当前 HTTPS 来源，并拒绝静默回退中转。默认不进入该模式。线路切换会沿用当前授权，所以不要填写不受信任的第三方地址。公开版从不预置作者电脑或私人服务器。

## 升级、回滚和卸载

未知版本、锚点数量变化或已有私人部署集成时会拒绝修改。请等待适配；不要为通过检查而改版本号，不能用旧整份 `server.js` 覆盖新版。

回滚时退出 GPT Mini，使用 `apply` 输出的快照路径：

```powershell
python patch.py rollback --root $miniRoot --snapshot <本次快照目录>
```

工具会检查当前文件哈希。文件若已被上游升级或其他补丁修改，会拒绝覆盖。恢复完成后重启 GPT Mini；补丁目录可删除，私人设置与真实聊天从未被本工具复制或清理。不要丢弃仍可能需要的快照。

## 与上游及私人版的区别

| 上游/私人能力 | 本公开补丁 |
| --- | --- |
| 上游的聊天、登录、授权、会员、模型与连接 | 继续使用，不改成自己的实现 |
| 项目列表 | Windows 路径大小写/斜杠归一；按项目轮流分页，置顶优先 |
| 手机会话浮层 | 增加宽屏双栏、拖动分隔与窄屏退回 |
| 个人家用网络集成 | 改为用户自填入口；无作者服务器、DDNS、证书或自启动看护 |
| 私人启动、通知和 Android 定制签名 | 不随本版发行；上游 Android 安装包由用户自行获取 |
| 升级维护 | 只适配 5.11.1a，先构建和检查，再应用；哈希保护回滚 |

这是原私人改造中可独立复用的公开子集，不宣称包含私人版所有远程控制、通知和原生 Android 功能。Alervery 的贡献与原上游能力分别列出，开发有 AI 辅助。[CHANGELOG](CHANGELOG.md) 记录本次变化。

## 验证与限制

```powershell
python -m unittest -v test_patch.py
```

8 项测试通过。另在独立的 5.11.1a 文件副本上完成 `check → build → apply → rollback`，恢复后文件哈希一致，真实安装未修改。JS 语法检查通过。没有为发行读取真实聊天、凭据或启动用户的远程会话；也没有把此结果当作所有上游功能或实物折叠屏验收。详情见 [验证记录](docs/VERIFICATION.md)。

本版暂未提供新的已登录运行截图，以免复用私人会话画面。源码中的布局资产和生成结果可用于自行验收，后续可补充脱敏的真实截图。

## 上游与许可

上游作者 **CoimgRain**，项目 [Codex-Mini](https://github.com/CoimgRain/Codex-Mini)。原许可 **Codex Mini Source-Available Non-Commercial License 1.0** 原样保留。商业用途应按其条款取得书面许可；本仓库不转授商业或商标权。这里只发行改造层，不冒充完整上游原创或官方版本。
