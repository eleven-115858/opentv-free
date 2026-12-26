# 云显卡对接：用租来的显卡给 OpenTV 出 H3 视频

OpenTV 的"本地视频 H3"只认本机的 ComfyUI。这个小程序在本机假装成一台 ComfyUI，把任务转给你租的显卡，跑完再把片子交回画布。

```
OpenTV → gpu_adapter.py（只有本机能连，8188）→ h3-bridge 连显卡（16006）→ 云显卡上的 ComfyUI 跑 H3
```

## 怎么用
1. 装 Python 3.11 或更新、Git、FFmpeg。
2. 双击 `启动.bat`。第一次会把 [h3-bridge](https://github.com/eleven-115858/h3-bridge) 下载到这个文件夹。
3. 按 h3-bridge 的说明租显卡，再双击 `h3-bridge\连显卡.bat` 连上。
4. OpenTV：设置 → 本地视频 H3 → ComfyUI → 测试并接入。
5. 视频模型选 **Ref2VA（参考图版）**，每个镜头接一张分镜图。

## 要知道的
- 画面描述写英文，台词写中文。中文描述可能会被念出来。
- 每段 4 到 15 秒。OpenTV 一个镜头最多等 15 分钟，排队也算，一次别点太多。
- 只接了参考图版，首尾帧版用不了。
- 片子都留在 `data\任务号\out.mp4`，OpenTV 超时了也找得回。
- 租显卡要花钱，用完记得关机。

**测试情况**：用假显卡测过（`py -3.11 selftest.py`），从 OpenTV 点运行到片子回画布也走通过；**通过 OpenTV 连真显卡还没跑过**。

## 许可证
AGPL-3.0，见 [LICENSE](LICENSE)。它是单独运行的程序，和 OpenTV 之间只用网络接口通信，不改变 OpenTV 本身的 Apache-2.0。
它运行时要用 h3-bridge（AGPL-3.0），那边用到的别人的东西写在它自己的 NOTICE 里。
