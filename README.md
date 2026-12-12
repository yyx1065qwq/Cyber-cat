# 🐱 Cyber Cat v2.0 (终端赛博猫)

> 注：本项目为消耗额度所做。

一个运行在 Windows 终端里的模块化 ASCII 互动桌面宠物。基于双时钟渲染架构（主画布 30 FPS / 8~10 FPS 本体帧解耦，4K 音游 60 FPS 低延迟），融合 5 区 `78×19` 防破损 2D 帧缓冲、全局 1ms 高精度帧控、DEC 2026 防撕裂输出与多项第四面墙互动能力。

## ✨ 五大核心系统

1. **多皮肤高密度动画引擎 (`animations.py`)**
   - 内置 **6 套赛博猫皮肤**（**经典赛博猫**、**黑客墨镜猫**、**修仙黑眼圈猫**、**机械义体猫**、隐藏款**电子怨灵猫**、彩蛋款**哈吉米-双子星**）。
   - 每套皮肤均包含 8~12 帧细腻 ASCII 动画，覆盖 25 种状态（待机呼吸、摸鱼打盹、狂敲代码、红温过载、电源炸毛、干饭喂食、呼噜抚摸、神秘彩蛋、番茄监工、高光庆祝、灭火救灾、举牌罢工、Bongo 敲键/极速火星、扑激光笔、晕猫转圈、深度思考剧场、秒滑跪、吃醋、同门认亲、挥手告别及 4 种自主动作）。
2. **零外部依赖 8-bit 芯片音效合成器 (`audio.py`)**
   - 仅使用 Python 标准库（`math`、`wave`、`struct`、`io`、`winsound`）在启动时预合成并内存缓存全部 11 种 16-bit 22050Hz 单声道方波/脉冲波/三角波 PCM WAV 音效，主循环零阻塞异步播放。
   - 4K 音游采用 `winmm.dll` `waveOutGetPosition(TIME_BYTES)` 作为硬件主音频时钟（初始化异常时优雅降级为 `winsound` + `perf_counter`）。
3. **赛博街机游乐厅：接小鱼干 & 4K 赛博音游 (`minigame.py` + `rhythm_game.py`)**
   - 按 `G` 键进入左侧游乐厅菜单：`[1]` 启动 20 秒《终端接小鱼干》，`[2]` 进入低延迟 **4K 下落式终端音游**。
   - **4K 音游引擎 (`rhythm_game.py`)**：严格绑定 `D` / `F` / `J` / `K` 四轨，舞台上方联动猫猫左右爪拍桌；内置 3 首 20~25s 纯数据曲谱（`Easy 112 BPM 致爱丽丝变奏`、`Normal 138 BPM 土耳其进行曲`、`Hard 168 BPM 狂暴电子木鱼狂想曲`），判定支持 Perfect (`+/-55ms`, `+300`)、Great (`+/-110ms`, `+150`)、Miss (`>150ms`) 与双押同时判定；支持 `[C]` 8 拍 120 BPM 自动延迟校准与游玩中 `[` / `]` 实时微调 `+/-5ms`。
4. **系统通感监控、状态机调度与番茄钟 (`monitor_and_save.py` + `pet.py`)**
   - **有限状态机收敛**：所有状态严格按 `BOSS_KEY (100) > GAME_MODE (90) > STRIKE (80) > OVERLOAD (70) > INTERACT_SPECIAL (60) > FOURTH_WALL (40) > BASE_IDLE (10)` 优先级抢占与回退，杜绝状态打架。
   - **系统通感**：后台守护线程通过 `psutil`（未安装时平滑降级模拟正弦负载）读取 CPU、内存与电源插入状态，30 FPS 主渲染循环零阻塞 I/O。
   - **高网感弹幕池 & 番茄钟**：内置程序员、修仙、Gemini 梗与分时段彩蛋气泡，支持 `T` 键开启/取消 25 分钟番茄钟监工倒计时。
5. **5 区 2D 帧缓冲拆家物理与「打破第四面墙」 (`renderer.py` + `fourth_wall.py`)**
   - **5 区 78×19 帧缓冲 (`renderer.py`)**：严格使用 `unicodedata.east_asian_width()` 锁死全角对齐并过滤歧义宽字符（支持 Windows Terminal Unicode 细线框与传统 `conhost` ASCII 边框自动切换），配合同行 ANSI 颜色合并与行级脏差分 `DirtyDiffRenderer` 消除撕裂。
   - **第四面墙交互 (`fourth_wall.py`)**：前台窗口识别（含 Gemini/Antigravity 同门与跨模型吃醋分支）、`food_bowl\` 投喂安全归档至 `digested\` 并按 MD5 吐运势、鼠标激光笔追踪与 3 秒晃晕 `@_@`、赛博猫薄荷 3 连喂彩虹漂浮、黑客 Matrix 底纹雨，以及按需开启的全局 Bongo APM 统计与剪贴板读心。

## 🎮 快捷键说明

| 按键 | 功能 | 说明 |
| :---: | :---: | :--- |
| **`F`** | 喂食 (`Feed`) | 投喂小鱼干，播放上升音效并累计喂食次数 |
| **`P`** | 撸猫 (`Pet`) | 轻抚猫头触发呼噜低频脉冲与爱心动画 |
| **`G`** | 游乐厅 (`Game`) | 打开游乐厅菜单：`[1]` 接小鱼干 / `[2]` 4K 赛博音游（音游用 `D/F/J/K`、`[/]` 调偏移、`ESC` 退出） |
| **`R`** | 神秘彩蛋 (`Random`) | 触发高密度彩蛋动画或随机自主动作 |
| **`T`** | 番茄钟 (`Timer`) | 开启或取消 25 分钟番茄钟监工倒计时 |
| **`C`** | 换肤 (`Costume`) | 在已解锁皮肤间循环切换 |
| **`B`** | 同步敲键 (`Bongo`) | 开启/关闭全局 APM 同步 Bongo Cat（高 APM 触发火星残影） |
| **`M`** | 静音 (`Mute`) | 全局开启/关闭 8-bit 芯片音效 |
| **`X`** | 老板键 (`Boss`) | 瞬间静音清屏并伪装输出 Verilog/PyTorch 编译日志，再按恢复 |
| **`Q`** | 退出 (`Quit`) | 存档并播放 8 帧挥手拜拜动画与告别音效 |

## 🐾 皮肤图鉴与解锁条件

| 皮肤 ID | 皮肤名称 | 解锁条件 |
| :--- | :--- | :--- |
| `classic` | 经典赛博猫 | 默认解锁 |
| `hacker` | 黑客墨镜猫 | 累计喂食 `>= 5` 次 **且** 累计抚摸 `>= 5` 次 |
| `cultivator` | 修仙黑眼圈猫 | 累计陪伴 `>= 600` 秒 **或** 完成 `>= 1` 次番茄钟 **或** 凌晨 `00:00~05:59` 触发陪伴 |
| `cyborg` | 机械义体猫 | 《终端接小鱼干》历史最高分 `>= 150` 分 |
| `wraith` | 电子怨灵猫（隐藏） | 安抚并恢复 1 次「举牌罢工」状态（拒吃 `[F]` 时连按 3 次 `[P]`） |
| `gemini` | 哈吉米-双子星（彩蛋） | 前台识别到 `Gemini`/`Antigravity`/`AI Studio` 窗口，或向 `food_bowl\` 投喂含 `gemini`/`banana` 文件名的文件 |

## 🔒 隐私与安全声明

Cyber Cat 坚持本地桌面玩具最小权限原则：
- **100% 离线运行，零联网行为**：源码与打包产物不含任何 HTTP/Socket 网络请求或遥测上报逻辑，所有数据仅保存在程序同级目录的 `cyber_pet_save.json`。
- **敏感 Win32 感知默认关闭**：首次启动时，**全局键盘 APM 采样（`GetAsyncKeyState`）**与**剪贴板读取（`GetClipboardData`）**均处于**关闭状态**，不会触发对应 Win32 API。仅在用户主动按下 `[B]`、在命令行显式传入 `--enable-sensors`，或在存档中保存开启状态后才会启用。
- **严禁记录具体按键字符**：启用 Bongo 模式时仅累加时间戳计数以计算 APM，不记录、不打印、不落盘任何具体键位或文本。
- **剪贴板最小范围读取**：仅在显式启用后读取纯文本格式（`CF_UNICODETEXT`），超过 `10KB` 立即跳过，仅本地计算 SHA-256 去重与正则分类，`finally` 保证释放剪贴板句柄。
- **赛博饭碗零删除保证**：拖入 `food_bowl\` 的文件仅通过 `pathlib.Path` 安全移动归档至 `digested\`（重名自动追加时间戳防覆盖），**绝不执行文件删除**。
- **目录模式防杀软误报**：默认提供 `--onedir` 打包方案（`.\build.ps1`），避免 PyInstaller `--onefile` 运行时向临时目录自解压 EXE 引发的误报。

## 🔊 零依赖 8-bit 音效原理

`audio.py` 不携带任何外部音频资源，启动时由纯 Python 计算离散波形采样：
1. **方波 (`square` / `pulse25`)** 与 **三角波 (`triangle`)** 按音符频率与时长生成 16-bit 有符号整数 PCM 采样序列（22050 Hz 单声道），并加入短包络避免爆音。
2. 使用标准库 `wave` + `io.BytesIO` 在内存中封装标准 RIFF/WAVE 头并缓存于 `SoundEngine._cache`。
3. 播放时直接调用 Windows 原生接口 `winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)`，实现毫秒级零阻塞异步发声。

## 🚀 运行与打包

### 1. 安装依赖（可选）
```powershell
pip install -r requirements.txt
```
> 即使未安装 `pyfiglet` 与 `psutil`，程序也会自动优雅降级并正常运行。

### 2. 源码运行与隐藏调试参数
```powershell
# 正常启动桌面宠物（默认关闭全局键盘与剪贴板轮询）
python pet.py

# 显式启用全局敏感传感器（Bongo APM + 剪贴板读心）
python pet.py --enable-sensors

# 快速全链路自检（含 FSM 混沌跳变、全皮肤宽度门禁与 30 FPS 压测）
python pet.py --self-test

# 解锁全部皮肤运行（可配合 --self-test）
python pet.py --unlock-all

# 立即演示拆家物理（拍落 CPU # 方块、翻墙趴番茄钟与边框 Glitch）
python pet.py --demo-chaos
```

### 3. Windows 原生打包（推荐 `--onedir`）
```powershell
# 默认生成目录版 dist\cyber-pet\cyber-pet.exe（启动更快、降低杀软误报）
.\build.ps1

# 如确需单文件版，可传入 -OneFile 生成 dist\cyber-pet.exe
.\build.ps1 -OneFile
```
打包产物默认位于 `dist\cyber-pet\cyber-pet.exe`，脱离 Python 环境双击或命令行即可运行，并在 `cyber-pet.exe` 同级目录生成 `cyber_pet_save.json` 存档文件。
