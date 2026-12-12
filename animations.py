"""Multi-skin 8-12 frame high-density ASCII animation library for Cyber Cat."""

from __future__ import annotations

STAGE_WIDTH = 34
STAGE_HEIGHT = 10

AUTO_ACTIONS = ["butterfly", "knead", "tilt", "doze"]
SKIN_ORDER = ["classic", "hacker", "cultivator", "cyborg", "wraith", "gemini"]
GEMINI_STARS: tuple[str, ...] = ("*", "+", "x", "o")

SKINS = {
    "classic": {
        "id": "classic",
        "name": "经典赛博猫",
        "short_name": "经典",
        "accent_color": "\033[96m",
        "unlock_desc": "默认解锁",
        "tagline": "霓虹终端里的初代原住民",
    },
    "hacker": {
        "id": "hacker",
        "name": "黑客墨镜猫",
        "short_name": "黑客",
        "accent_color": "\033[92m",
        "unlock_desc": "累计喂食 >= 5 次 且 累计抚摸 >= 5 次",
        "tagline": "戴上像素墨镜，Root 一切终端",
    },
    "cultivator": {
        "id": "cultivator",
        "name": "修仙黑眼圈猫",
        "short_name": "修仙",
        "accent_color": "\033[95m",
        "unlock_desc": "累计陪伴 >= 600 秒 或 完成 1 次番茄钟 或 凌晨陪伴(00-05点)",
        "tagline": "左爪符箓右爪冰美式，渡劫写代码",
    },
    "cyborg": {
        "id": "cyborg",
        "name": "机械义体猫",
        "short_name": "义体",
        "accent_color": "\033[93m",
        "unlock_desc": "《终端接小鱼干》最高分 >= 150 分",
        "tagline": "光学目镜 + 钛合金爪，满载超频中",
    },
    "wraith": {
        "id": "wraith",
        "name": "电子怨灵猫",
        "short_name": "怨灵",
        "accent_color": "\033[97m",
        "unlock_desc": "安抚并恢复 1 次「举牌罢工」状态",
        "tagline": "由死机蓝屏与未保存代码凝聚的赛博幽灵",
    },
    "gemini": {
        "id": "gemini",
        "name": "哈吉米-双子星",
        "short_name": "双子",
        "accent_color": "\033[94m",
        "unlock_desc": "前台识别到 Gemini/Antigravity/AI Studio 窗口，或投喂文件名含 gemini/banana 的文件",
        "tagline": "头顶双子四角星，2M Context 深度思考中",
    },
}

STATE_LABELS = {
    "idle": "待机呼吸",
    "slack": "摸鱼打盹",
    "coding": "狂敲代码",
    "overload": "红温过载",
    "power_shock": "电源炸毛",
    "eat": "干饭时刻",
    "pet": "呼噜贴贴",
    "easter_egg": "神秘彩蛋",
    "pomodoro": "番茄监工",
    "celebrate": "高光庆祝",
    "bye": "挥手告别",
    "butterfly": "扑蝶玩耍",
    "knead": "波浪踩奶",
    "tilt": "歪头疑惑",
    "doze": "小鸡啄米",
    "firefighter": "灭火救灾",
    "strike": "举牌罢工",
    "bongo": "Bongo敲键",
    "bongo_fast": "极速火星",
    "laser_chase": "扑激光笔",
    "dizzy": "晕猫转圈",
    "thinking": "深度思考",
    "apology": "秒滑跪认错",
    "jealous": "醋精吃醋",
    "gemini_kin": "同门认亲",
}

ALL_STATES = list(STATE_LABELS.keys())

_RAINBOW = [
    "\033[91m",
    "\033[93m",
    "\033[92m",
    "\033[96m",
    "\033[94m",
    "\033[95m",
]


def normalize_frame(
    raw_frame: str | list[str],
    width: int = STAGE_WIDTH,
    height: int = STAGE_HEIGHT,
) -> list[str]:
    """Normalize an ASCII frame into exactly `height` lines of `width` chars."""
    if isinstance(raw_frame, str):
        lines = raw_frame.splitlines()
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
    else:
        lines = list(raw_frame)

    normalized: list[str] = []
    for line in lines[:height]:
        clean = line.replace("\t", "    ")
        if len(clean) > width:
            clean = clean[:width]
        else:
            clean = clean.ljust(width)
        normalized.append(clean)

    blank = " " * width
    while len(normalized) < height:
        normalized.append(blank)
    return normalized


def _compose_scene(
    top: str,
    ears: str,
    face: str,
    body: str,
    feet: str,
    desk: str = "",
    status: str = "",
    left_pad: int = 8,
    y_offset: int = 2,
) -> list[str]:
    """Build a 10-line scene around a cat silhouette."""
    lines = [""] * STAGE_HEIGHT
    indent = " " * max(0, left_pad)
    rows = [top, ears, face, body, feet, desk, status]
    for idx, content in enumerate(rows):
        row_idx = y_offset + idx
        if 0 <= row_idx < STAGE_HEIGHT and content:
            lines[row_idx] = indent + content
    return normalize_frame(lines)


def _skin_parts(skin_id: str) -> dict[str, dict[str, str]]:
    """Return unmistakable ASCII parts for each skin."""
    if skin_id == "hacker":
        return {
            "ears": "  /\\_/\\  ",
            "ears_alert": " /!\\_/!\\ ",
            "ears_tilt": "   /\\_/\\ ",
            "faces": {
                "normal": " ([===]) ",
                "blink": " ([---]) ",
                "happy": " ([^w^]) ",
                "shock": " ([O_O]) ",
                "sleep": " ([-.-]) ",
                "angry": " ([>_<]) ",
                "focus": " ([o=o]) ",
                "eat": " ([^O^]) ",
                "tilt": " ([O.o]) ",
            },
            "body_norm": "  > ^ <  ",
            "body_wide": " /( ^ )\\ ",
            "body_knead_a": " (_/ \\_) ",
            "body_knead_b": " (\\_ /_) ",
            "body_curl": "  (___)  ",
            "tag": "[01]",
        }
    if skin_id == "cultivator":
        return {
            "ears": "  /\\_/\\  ",
            "ears_alert": " /|\\_/|\\ ",
            "ears_tilt": "   /\\_/\\ ",
            "faces": {
                "normal": " ( @.@ ) ",
                "blink": " ( u.u ) ",
                "happy": " ( ^w^ ) ",
                "shock": " ( Q_Q ) ",
                "sleep": " ( =.= ) ",
                "angry": " ( >_< ) ",
                "focus": " ( @_@ ) ",
                "eat": " ( *w* ) ",
                "tilt": " ( @.o ) ",
            },
            "body_norm": "  >~^~<  ",
            "body_wide": " /( ~ )\\ ",
            "body_knead_a": " (_/ \\_) ",
            "body_knead_b": " (\\_ /_) ",
            "body_curl": "  (___)  ",
            "tag": "[FU]",
        }
    if skin_id == "cyborg":
        return {
            "ears": "  /|_|\\  ",
            "ears_alert": " /!|_|!\\ ",
            "ears_tilt": "   /|_|\\ ",
            "faces": {
                "normal": " [o==*]  ",
                "blink": " [-==-]  ",
                "happy": " [^==^]  ",
                "shock": " [!==!]  ",
                "sleep": " [_==_]  ",
                "angry": " [>==#]  ",
                "focus": " [*==*]  ",
                "eat": " [^==O]  ",
                "tilt": " [O==?]  ",
            },
            "body_norm": "  {=^=}  ",
            "body_wide": " /{=*=}\\ ",
            "body_knead_a": " {_/ \\_} ",
            "body_knead_b": " {\\_ /_} ",
            "body_curl": "  {___}  ",
            "tag": "[MK]",
        }
    if skin_id == "wraith":
        return {
            "ears": "  /~_~\\  ",
            "ears_alert": " /!~_~!\\ ",
            "ears_tilt": "   /~_~\\ ",
            "faces": {
                "normal": " ( X_X ) ",
                "blink": " ( v_v ) ",
                "happy": " ( ^w^ ) ",
                "shock": " ( @.@ ) ",
                "sleep": " ( -.- ) ",
                "angry": " ( >_< ) ",
                "focus": " ( *_* ) ",
                "eat": " ( ^O^ ) ",
                "tilt": " ( X.? ) ",
            },
            "body_norm": "  ~>^<~  ",
            "body_wide": " /~(*)~\\ ",
            "body_knead_a": " ~_/ \\_~ ",
            "body_knead_b": " ~\\_ /_~ ",
            "body_curl": "  ~___~  ",
            "tag": "[ERR]",
        }
    if skin_id == "gemini":
        return {
            "ears": "  /\\*/\\  ",
            "ears_alert": " /!\\x/!\\ ",
            "ears_tilt": "   /\\+/\\ ",
            "faces": {
                "normal": " ( *.* ) ",
                "blink": " ( +.+ ) ",
                "happy": " ( *w* ) ",
                "shock": " ( x_x ) ",
                "sleep": " ( +-+ ) ",
                "angry": " ( o_o ) ",
                "focus": " ( *_* ) ",
                "eat": " ( *O* ) ",
                "tilt": " ( *.? ) ",
            },
            "body_norm": "  >*^*<  ",
            "body_wide": " /( * )\\ ",
            "body_knead_a": " (_/*\\_) ",
            "body_knead_b": " (\\_+/_) ",
            "body_curl": "  (*_*)  ",
            "tag": "*+",
        }
    # classic
    return {
        "ears": "  /\\_/\\  ",
        "ears_alert": " /!\\_/!\\ ",
        "ears_tilt": "   /\\_/\\ ",
        "faces": {
            "normal": " ( o.o ) ",
            "blink": " ( -.- ) ",
            "happy": " ( ^w^ ) ",
            "shock": " ( O_O ) ",
            "sleep": " ( =.= ) ",
            "angry": " ( >_< ) ",
            "focus": " ( o_o ) ",
            "eat": " ( ^O^ ) ",
            "tilt": " ( O.o ) ",
        },
        "body_norm": "  > ^ <  ",
        "body_wide": " /(   )\\ ",
        "body_knead_a": " (_/ \\_) ",
        "body_knead_b": " (\\_ /_) ",
        "body_curl": "  (___)  ",
        "tag": " ~~ ",
    }


def _build_skin_animations(skin_id: str) -> dict[str, list[list[str]]]:
    """Generate all 15 animation states (8-12 frames each) for a given skin."""
    p = _skin_parts(skin_id)
    f = p["faces"]
    ears = p["ears"]
    ears_alert = p["ears_alert"]
    ears_tilt = p["ears_tilt"]
    body = p["body_norm"]
    tag = p["tag"]

    anims: dict[str, list[list[str]]] = {}

    # 1. idle (12 frames) - smooth breathing + continuous tail sway + blink
    idle_seq = [
        ("normal", "  /  ", "  ~  ", 0),
        ("normal", " /   ", "  ~  ", 0),
        ("normal", " |   ", " ~   ", 0),
        ("normal", "  |  ", "  ~  ", 0),
        ("normal", "   \\ ", "   ~ ", 0),
        ("blink",  "    \\", "   ~ ", 0),
        ("blink",  "   \\ ", "   ~ ", 0),
        ("normal", "  |  ", "  ~  ", 0),
        ("normal", "  /  ", "  ~  ", 0),
        ("normal", " /   ", " ~   ", 0),
        ("normal", "  /  ", "  ~  ", 0),
        ("normal", "  |  ", "  ~  ", 0),
    ]
    anims["idle"] = [
        _compose_scene(
            top=f"   {tag}        {aura}",
            ears=ears,
            face=f[face_k] + aura,
            body=body + tail,
            feet="  u   u  ",
            desk="  _____________________  ",
            left_pad=5,
            y_offset=2 + dy,
        )
        for face_k, tail, aura, dy in idle_seq
    ]

    # 2. slack (10 frames) - cozy slacking with tea / daydream bubbles
    slack_seq = [
        ("normal", "  c[_]       ", "  .  ", 0),
        ("blink",  "  c[_]  ~    ", "  o  ", 0),
        ("sleep",  "  c[_]  ~~   ", "  z  ", 0),
        ("sleep",  "  c[_]  ~~   ", "  zZ ", 0),
        ("sleep",  "  c[_]   ~   ", " zZz ", 1),
        ("sleep",  "  c[_]   ~   ", " zZz ", 1),
        ("happy",  "  c[_]  slurp", "  ~  ", 0),
        ("happy",  "  c[_]  mmm~ ", "  *  ", 0),
        ("blink",  "  c[_]       ", "  .  ", 0),
        ("normal", "  c[_]       ", "     ", 0),
    ]
    anims["slack"] = [
        _compose_scene(
            top=f"   {tag}  [SLACK]  {bubble}",
            ears=ears,
            face=f[face_k] + "  " + bubble,
            body=body + "   ",
            feet=cup,
            desk="  ======[ TEA ]======  ",
            left_pad=5,
            y_offset=1 + dy,
        )
        for face_k, cup, bubble, dy in slack_seq
    ]

    # 3. coding (12 frames) - fluid keyboard typing cadence & code sparks
    code_sparks = [
        "<>   { }",
        " ;  def ",
        "if()  =>",
        "0xFF  []",
        "git!  OK",
        "++i  /**/",
        "try:  !=",
        "&&   || ",
        "BUG? NO!",
        "FIX>> ! ",
        "TEST  OK",
        "RUN>> OK",
    ]
    kb_frames = [
        " [==*===]  tap! ",
        " [===*==]  clack",
        " [====*=]  TAP! ",
        " [===*==]  clack",
        " [==*===]  FAST!",
        " [=*====]  TYPE!",
        " [*====*]  CODE!",
        " [=*====]  PUSH!",
        " [==**==]  BUILD",
        " [===**=]  LINK!",
        " [====*=]  SYNC!",
        " [======]  DONE!",
    ]
    paw_cycle = (" /|   |\\  ", " _|   |\\  ", " /|   |_  ", " \\|   |/  ")
    anims["coding"] = [
        _compose_scene(
            top=f"  {code_sparks[i]}   {tag}",
            ears=ears,
            face=f["focus" if i % 4 else "angry"] + (" *" if i % 2 == 0 else " +"),
            body=paw_cycle[i % len(paw_cycle)],
            feet=kb_frames[i],
            desk=" +-------------------+ ",
            status="   >>> CODING MODE <<< ",
            left_pad=5,
            y_offset=1,
        )
        for i in range(12)
    ]

    # 4. overload (10 frames) - red-hot overheating, steam, shake
    steam_rows = [
        "  ~   ~   ~   ",
        "   ~   ~   ~  ",
        "  ~~  ~~  ~~  ",
        " ~~~ ~~~ ~~~  ",
        "  !HOT! ~ !HOT!",
        " ~ !OVERHEAT! ",
        "  ~~~  !! ~~~ ",
        " ~~~  FAN! ~~~",
        "  ~~  99C  ~~ ",
        "   ~  COOL ~  ",
    ]
    anims["overload"] = [
        _compose_scene(
            top=steam_rows[i],
            ears=ears_alert,
            face=f["angry" if i % 2 == 0 else "shock"] + (" !!" if i % 2 == 0 else " ??"),
            body=p["body_wide"] + ("~" if i % 2 == 0 else "!"),
            feet="  /   \\  SMOKE!",
            desk=" [====TEMP:99C====] ",
            status="  !! CPU OVERLOAD !!  ",
            left_pad=4 + (1 if i % 2 == 0 else 0),
            y_offset=1,
        )
        for i in range(10)
    ]

    # 5. power_shock (8 frames) - power plug/unplug fur bristling
    shock_seq = [
        ("normal", ears,       "  [PWR] ", 1, "  steady...    "),
        ("shock",  ears_alert, " ZAP!!  ", 0, " *\\|/_\\|/*     "),
        ("shock",  ears_alert, " BZZT!  ", 0, "  \\|/ \\|/  !!  "),
        ("angry",  ears_alert, " *ZAP*  ", 1, " /\\/\\ BRISTLE! "),
        ("shock",  ears_alert, " !404!  ", 0, "  \\|/ \\|/      "),
        ("tilt",   ears,       "  ...   ", 1, "  static...    "),
        ("blink",  ears,       "  whew  ", 1, "  fur calm     "),
        ("normal", ears,       "  [OK]  ", 1, "  reconnected  "),
    ]
    anims["power_shock"] = [
        _compose_scene(
            top=f"   {spark}   {tag}",
            ears=er,
            face=f[fk] + spark,
            body=fur,
            feet="  u   u   ",
            desk=" ====[ POWER ]==== ",
            left_pad=5,
            y_offset=1 + dy,
        )
        for fk, er, spark, dy, fur in shock_seq
    ]

    # 6. eat (10 frames) - lunge at incoming fish, chomp bounce with crumbs, paw-licking
    eat_seq = [
        ("normal", ears,       "            <>< ", body,            "  [o]   ", 0, 0),
        ("shock",  ears_alert, "         <>< !  ", body,            "  [o]   ", 1, 0),
        ("shock",  ears_alert, "      <><  !!   ", p["body_wide"],  "  [o]   ", 2, -1),
        ("eat",    ears_alert, "   <>< *NOM!*   ", p["body_wide"],  " *CRUNCH", 3, -1),
        ("eat",    ears,       "   *CHOMP!*  .  ", body,            " * . *  ", 2, 0),
        ("happy",  ears,       "   ~yummy~  *   ", p["body_wide"],  "  <3    ", 2, 0),
        ("happy",  ears,       "  _p ~mlem~  +  ", body,            "  <3 *  ", 1, 0),
        ("happy",  ears,       "  _q ~purr~  *  ", body,            "  ~ <3  ", 1, 0),
        ("blink",  ears,       "  ~satisfied~   ", body,            "  burp~ ", 1, 0),
        ("normal", ears,       "  more? <><     ", body,            "        ", 0, 0),
    ]
    anims["eat"] = [
        _compose_scene(
            top=f"  {tag}  {fx}",
            ears=er,
            face=f[fk] + item,
            body=bd,
            feet="  u   u  " + ("~" if dx % 2 else " "),
            desk="   [==== BOWL ====]  ",
            left_pad=4 + dx,
            y_offset=2 + dy,
        )
        for fk, er, item, bd, fx, dx, dy in eat_seq
    ]

    # 7. pet (10 frames) - descending hand, head-squish purr wiggle, rising <3 burst
    pet_seq = [
        ("normal", ears,       "      \\__     ", "          ", body,           0, 0),
        ("normal", ears,       "     \\___/    ", "          ", body,           0, 0),
        ("blink",  ears_tilt,  "    [=====]   ", "  ~purr~  ", body,           0, 1),
        ("happy",  ears_tilt,  "    [=====]   ", "  <3      ", p["body_wide"], 1, 1),
        ("happy",  ears,       "     \\___/    ", "  <3 <3   ", p["body_wide"], 0, 0),
        ("happy",  ears_tilt,  "    [=====]   ", " <<3>>    ", p["body_wide"], -1, 1),
        ("happy",  ears,       "      \\_/     ", "  <3 ~ <3 ", body,           0, 0),
        ("blink",  ears,       "              ", "  ~purr~~ ", body,           1, 0),
        ("happy",  ears,       "              ", "  <3  *   ", body,           0, 0),
        ("normal", ears,       "              ", "  ~       ", body,           0, 0),
    ]
    anims["pet"] = [
        _compose_scene(
            top=f"   {hand} {hearts}",
            ears=er,
            face=f[fk] + hearts,
            body=bd,
            feet="  u   u  " + ("~" if dx != 0 else " "),
            desk="  ~~~~~~~~~~~~~~~~~~~ ",
            left_pad=5 + dx,
            y_offset=2 + dy,
        )
        for fk, er, hand, hearts, bd, dx, dy in pet_seq
    ]

    # 8. easter_egg (12 frames) - charge crouch -> cyber levitation -> dual laser sweep
    egg_seq = [
        ("focus",  ears,       "  .  [CHARGE]  .  ", body,           "  u   u  ", " ================ ", 2, 0),
        ("angry",  ears_alert, "  *  [POWER!]  *  ", p["body_wide"], " _/   \\_ ", " ==[READY]======= ", 2, 0),
        ("shock",  ears_alert, "  << LEVITATION >>", p["body_wide"], " ~FLOAT~ ", "   *   *   *   *  ", 1, 0),
        ("happy",  ears_alert, " *  [01010101]  * ", p["body_wide"], " ~FLOAT~ ", "  +   *   +   *   ", 0, -1),
        ("eat",    ears_alert, " ===>>> LASER! ===", p["body_wide"], " ~FLOAT~ ", "  >>>>  *  >>>>   ", 0, 1),
        ("eat",    ears_alert, " ===<<< LASER! <<<", p["body_wide"], " ~FLOAT~ ", "  <<<<  *  <<<<   ", 0, -1),
        ("focus",  ears_alert, " * << OVERDRIVE >>", p["body_wide"], " ~FLOAT~ ", "  *  [MATRIX]  *  ", 0, 0),
        ("happy",  ears_alert, "  \\  \\  |  /  /   ", p["body_wide"], " ~FLOAT~ ", " *   \\  |  /   *  ", 0, 1),
        ("eat",    ears_alert, "  * [CYBER BEAM] *", p["body_wide"], " ~FLOAT~ ", "  ===  \\|/  ===   ", 0, 0),
        ("happy",  ears,       "   *  \\ | /  *    ", body,           " ~LAND~  ", " * * * * * * * *  ", 1, 0),
        ("happy",  ears,       "  ! [SHOCKWAVE] ! ", p["body_wide"], "  u   u  ", " <==============> ", 2, 0),
        ("blink",  ears,       "   ~  PEACE  ~    ", body,           "  u   u  ", " ================ ", 2, 0),
    ]
    anims["easter_egg"] = [
        _compose_scene(
            top=aura,
            ears=er,
            face=f[fk] + (" *" if i % 2 == 0 else " +"),
            body=bd,
            feet=ft,
            desk=dk,
            status=f"  {tag} EASTER EGG ",
            left_pad=5 + dx,
            y_offset=y_off,
        )
        for i, (fk, er, aura, bd, ft, dk, y_off, dx) in enumerate(egg_seq)
    ]

    # 9. pomodoro (10 frames) - Pomodoro supervisor with [FOCUS] board
    pomo_seq = [
        ("focus",  " [FOCUS!]  ", 0, "  staring... "),
        ("focus",  " [FOCUS!]  ", 0, "  no slack!  "),
        ("angry",  " [WORK!!]  ", 0, "  keep going "),
        ("focus",  " [TIMER ]  ", 1, "  patrol ->  "),
        ("focus",  " [TIMER ]  ", 2, "  patrol ->  "),
        ("normal", " [BREATH]  ", 1, "  good pace! "),
        ("happy",  " [NICE! ]  ", 0, "  paw cheer! "),
        ("focus",  " [DEEP  ]  ", 0, "  stay sharp "),
        ("blink",  " [FOCUS ]  ", 0, "  blink...   "),
        ("focus",  " [FOCUS!]  ", 0, "  watching u "),
    ]
    anims["pomodoro"] = [
        _compose_scene(
            top=f"  {board}  {tag}",
            ears=ears,
            face=f[fk] + "  |",
            body=" /|   |\\  " if fk == "angry" else body,
            feet="  u   u  " + note,
            desk=" +-------------------+ ",
            left_pad=4 + dx,
            y_offset=2,
        )
        for fk, board, dx, note in pomo_seq
    ]

    # 10. celebrate (10 frames) - jump arc + confetti bursts + golden trophy fish
    celeb_seq = [
        ("happy", "*   +   *   +  ", body,           "  \\o/    ", 2, 0),
        ("eat",   " + *  WIN! * + ", p["body_wide"], " \\(^)/ * ", 1, -1),
        ("happy", "*  + <><* +  * ", p["body_wide"], "  \\o/  + ", 0, 0),
        ("eat",   " + * [GOLD] * +", p["body_wide"], " \\(^)/ * ", 1, 1),
        ("happy", "*  +  GG!  +  *", body,           "  \\o/    ", 2, 0),
        ("eat",   " + *  NICE * + ", p["body_wide"], " \\(^)/ * ", 0, -1),
        ("happy", "*   +   *   +  ", p["body_wide"], "  \\o/  + ", 1, 1),
        ("eat",   " + * MEOW! * + ", p["body_wide"], " \\(^)/ * ", 1, 0),
        ("happy", "  *   +   *    ", body,           "  / \\    ", 2, 0),
        ("blink", "   ~cheers~    ", body,           "  u   u  ", 2, 0),
    ]
    anims["celebrate"] = [
        _compose_scene(
            top=confetti,
            ears=ears_alert if dy == 0 else ears,
            face=f[fk] + (" !" if dy < 2 else " ~"),
            body=bd,
            feet=feet,
            desk="  * * * * * * * * *  ",
            left_pad=5 + dx,
            y_offset=1 + dy,
        )
        for fk, confetti, bd, feet, dy, dx in celeb_seq
    ]

    # 11. bye (8 frames) - waving goodbye then curling to sleep
    bye_seq = [
        ("normal", ears,       "          ", body,             "  u   u  "),
        ("happy",  ears,       " / Bye~   ", body,             "  u   u  "),
        ("happy",  ears,       " \\ Bye~!  ", body,             "  u   u  "),
        ("happy",  ears,       " / Bye~   ", body,             "  u   u  "),
        ("happy",  ears,       " \\ Bye~!  ", body,             "  u   u  "),
        ("blink",  ears,       "   ~      ", body,             "  u   u  "),
        ("sleep",  ears,       "   zZ     ", body,             "  (___)  "),
        ("sleep",  ears,       "   zZz... ", p["body_curl"],   "         "),
    ]
    anims["bye"] = [
        _compose_scene(
            top=f"   {tag}",
            ears=er,
            face=f[fk] + msg,
            body=bd,
            feet=ft,
            left_pad=6,
            y_offset=2,
        )
        for fk, er, msg, bd, ft in bye_seq
    ]

    # 12. butterfly (8 frames) - figure-8 lunge chasing a cyber butterfly
    bf_seq = [
        ("normal", ears,       "          8   ", "        / ", body,           0, 1),
        ("shock",  ears_alert, "        8     ", "      /   ", body,           1, 1),
        ("eat",    ears_alert, "     8    !   ", "    /     ", p["body_wide"], 2, 0),
        ("angry",  ears_alert, "   8          ", "   \\      ", p["body_wide"], 3, 0),
        ("angry",  ears_alert, " 8            ", "    \\     ", p["body_wide"], 4, 1),
        ("shock",  ears,       "8             ", "    ~     ", body,           2, 1),
        ("happy",  ears,       "   8          ", "   *      ", body,           1, 1),
        ("normal", ears,       "         ~    ", "          ", body,           0, 1),
    ]
    anims["butterfly"] = [
        _compose_scene(
            top=f"  {bf}",
            ears=er,
            face=f[fk] + trail,
            body=bd,
            feet="  u   u  ",
            left_pad=4 + dx,
            y_offset=1 + dy,
        )
        for fk, er, bf, trail, bd, dx, dy in bf_seq
    ]

    # 13. knead (8 frames) - alternating paws with cushion squish
    knead_seq = [
        ("normal", p["body_knead_a"], "     ", "  =========  ", 0),
        ("blink",  p["body_knead_b"], "  ~  ", "  .=======.  ", 1),
        ("blink",  p["body_knead_a"], "  ~~ ", "  =========  ", 0),
        ("happy",  p["body_knead_b"], " <3  ", "  .=======.  ", 1),
        ("happy",  p["body_knead_a"], "  ~  ", "  =========  ", 0),
        ("happy",  p["body_knead_b"], " * ~ ", "  .=======.  ", 1),
        ("blink",  p["body_knead_a"], "  ~  ", "  =========  ", 0),
        ("normal", p["body_knead_b"], "     ", "  .=======.  ", 0),
    ]
    anims["knead"] = [
        _compose_scene(
            top=f"   {tag}  {note}",
            ears=ears,
            face=f[fk] + note,
            body=bd,
            feet=cushion,
            left_pad=7,
            y_offset=2 + dy,
        )
        for fk, bd, note, cushion, dy in knead_seq
    ]

    # 14. tilt (8 frames) - curious head tilt
    tilt_seq = [
        ("normal", ears,      "     ", 1),
        ("tilt",   ears_tilt, " ?   ", 2),
        ("tilt",   ears_tilt, " ??  ", 3),
        ("tilt",   ears_tilt, " ??? ", 2),
        ("tilt",   ears,      " ??  ", 1),
        ("shock",  ears,      " ??? ", 0),
        ("shock",  ears,      " ??  ", 0),
        ("normal", ears,      " ?   ", 1),
    ]
    anims["tilt"] = [
        _compose_scene(
            top=f"   {tag}",
            ears=er,
            face=f[fk] + qm,
            body=body,
            feet="  u   u  ",
            left_pad=5 + dx,
            y_offset=2,
        )
        for fk, er, qm, dx in tilt_seq
    ]

    # 15. doze (8 frames) - nodding off & waking suddenly
    doze_seq = [
        ("normal", "     ", 0),
        ("blink",  "     ", 0),
        ("blink",  " z   ", 0),
        ("sleep",  " zZ  ", 1),
        ("sleep",  " zZz ", 1),
        ("sleep",  " zZzZ", 2),
        ("shock",  " !!  ", 0),
        ("normal", " !   ", 0),
    ]
    anims["doze"] = [
        _compose_scene(
            top=f"   {tag}  {zz}",
            ears=ears,
            face=f[fk] + zz,
            body=body,
            feet="  u   u  ",
            left_pad=7,
            y_offset=2 + dy,
        )
        for fk, zz, dy in doze_seq
    ]

    # 16. firefighter (10 frames) - holding extinguisher spraying foam on [ERR!]
    fire_seq = [
        ("shock",  " [ERR!]   !!  ", " [EXT]==       ", "       "),
        ("angry",  " [ERR!]  FIRE ", " [EXT]===>     ", " ~     "),
        ("focus",  " [ERR!]   ~   ", " [EXT]====*    ", " ~~    "),
        ("focus",  " [ERR]  * ~ * ", " [EXT]====**   ", " ~~~   "),
        ("angry",  " [ER!]  **~** ", " [EXT]====***  ", " ~~~~  "),
        ("focus",  " [E!]   ~***~ ", " [EXT]====***  ", " ~~~   "),
        ("happy",  " [OK!]  * * * ", " [EXT]===>     ", " ~~    "),
        ("happy",  " [SAFE]   ~   ", " [EXT]==       ", " ~     "),
        ("blink",  " [CLEAN]      ", " [EXT]         ", "       "),
        ("normal", " [SAFE!]  whew", "               ", "       "),
    ]
    anims["firefighter"] = [
        _compose_scene(
            top=f"   {tag}  {err}",
            ears=ears_alert if i < 6 else ears,
            face=f[fk] + foam,
            body=ext,
            feet="  u   u   ",
            desk="  +------------------+ ",
            left_pad=4,
            y_offset=2,
        )
        for i, (fk, err, ext, foam) in enumerate(fire_seq)
    ]

    # 17. strike (10 frames) - holding protest placard demanding 3 pets
    strike_seq = [
        ("angry", "  [NO WORK!]  ", "  |         ", 0),
        ("angry", "  [NO WORK!]  ", "  |  hmph!  ", 1),
        ("shock", "  [STRIKE!!]  ", "  |  NO [F] ", 0),
        ("angry", "  [PET x3!!]  ", "  |  MEOW!  ", 1),
        ("angry", "  [NO CODE!]  ", "  |  hmph!  ", 0),
        ("focus", "  [UNION !!]  ", "  |  PET ME ", 1),
        ("angry", "  [STRIKE!!]  ", "  |  PRESS  ", 0),
        ("angry", "  [PET x3!!]  ", "  |   [P]!  ", 1),
        ("shock", "  [NO FISH!]  ", "  |  hmph!  ", 0),
        ("angry", "  [STRIKE!!]  ", "  |  >:(    ", 1),
    ]
    anims["strike"] = [
        _compose_scene(
            top=f" {sign}  {tag}",
            ears=ears_alert,
            face=f[fk] + pole,
            body=body + "  |",
            feet="  u   u   =",
            desk="  [==== PROTEST ====]  ",
            left_pad=4 + dx,
            y_offset=2,
        )
        for fk, sign, pole, dx in strike_seq
    ]

    # 18. bongo (12 frames) - lift -> strike -> impact -> rebound alternating paws
    bongo_seq = [
        ("normal", "  \\     /  ", "   o    o   ", "  ready "),
        ("normal", "  ^\\    /  ", "   o    o   ", "  lift! "),
        ("happy",  "  _\\    /  ", "  [X]   o   ", "  TAP!  "),
        ("happy",  "  =\\    /  ", "  [*]   o   ", "  left! "),
        ("normal", "  \\     /  ", "   o    o   ", "        "),
        ("normal", "  \\    /^  ", "   o    o   ", "  lift! "),
        ("happy",  "  \\    /_  ", "   o   [X]  ", "  TAP!  "),
        ("happy",  "  \\    /=  ", "   o   [*]  ", "  right!"),
        ("normal", "  \\     /  ", "   o    o   ", "        "),
        ("blink",  "  _\\    /  ", "  [X]   o   ", "  bongo "),
        ("normal", "  \\     /  ", "   o    o   ", "        "),
        ("happy",  "  \\    /_  ", "   o   [X]  ", "  bongo!"),
    ]
    anims["bongo"] = [
        _compose_scene(
            top=f"   {tag}   {note}",
            ears=ears,
            face=f[fk],
            body=paws,
            feet=pads,
            desk=" +-------------------+ ",
            left_pad=5,
            y_offset=2,
        )
        for fk, paws, pads, note in bongo_seq
    ]

    # 19. bongo_fast (12 frames) - high-APM blazing afterimage sparks
    fast_seq = [
        ("eat",   " \\\\  //  * + ", " * [X] [X] * ", " APM++! "),
        ("angry", " ==  \\\\  + ! ", " ! [*] [X] ! ", " FIRE!! "),
        ("eat",   " //  \\\\  ! * ", " * [X] [*] * ", " FAST!! "),
        ("shock", " \\\\  ==  * + ", " + [X] [X] + ", " MAX!!  "),
        ("eat",   " //  \\\\  + * ", " * [*] [*] * ", " SPARK! "),
        ("angry", " \\\\  //  ! + ", " ! [X] [X] ! ", " ZOOM!! "),
        ("eat",   " ==  ==  * ! ", " * [*] [X] * ", " TURBO! "),
        ("happy", " //  \\\\  + ! ", " + [X] [*] + ", " COMBO! "),
        ("eat",   " \\\\  //  * + ", " * [X] [X] * ", " HYPER! "),
        ("angry", " //  \\\\  + ! ", " ! [*] [*] ! ", " BLAZE! "),
        ("eat",   " \\\\  //  ! * ", " * [X] [X] * ", " OVER!! "),
        ("happy", " //  \\\\  + ! ", " + [*] [*] + ", " GOD!!  "),
    ]
    anims["bongo_fast"] = [
        _compose_scene(
            top=f" * {note} {tag} ",
            ears=ears_alert,
            face=f[fk] + " !",
            body=paws,
            feet=pads,
            desk=" +===[OVERDRIVE]=====+ ",
            status="  >>> APM SPARKS! <<<  ",
            left_pad=4 + (i % 2),
            y_offset=1,
        )
        for i, (fk, paws, pads, note) in enumerate(fast_seq)
    ]

    # 20. laser_chase (8 frames) - crouching & lunging after red laser dot
    laser_seq = [
        ("focus", ears_alert, "  stalk...",  body,           0, 1),
        ("shock", ears_alert, "  spotted!",  p["body_wide"], 1, 1),
        ("eat",   ears_alert, "  POUNCE!!",  p["body_wide"], 4, 0),
        ("angry", ears_alert, "  missed! ",  body,           5, 1),
        ("focus", ears_tilt,  "  track-> ",  body,           3, 1),
        ("eat",   ears_alert, "  DASH!!  ",  p["body_wide"], 0, 0),
        ("shock", ears_alert, "  gotcha? ",  p["body_wide"], 1, 1),
        ("normal", ears,      "  where?! ",  body,           2, 1),
    ]
    anims["laser_chase"] = [
        _compose_scene(
            top=f"  {tag}  {caption}",
            ears=er,
            face=f[fk] + " ->",
            body=bd,
            feet="  _/   \\_ ",
            desk="  ~~~~~~~~~~~~~~~~~~~ ",
            left_pad=3 + dx,
            y_offset=1 + dy,
        )
        for fk, er, caption, bd, dx, dy in laser_seq
    ]

    # 21. dizzy (10 frames) - spiral @_@ eyes + orbiting stars
    dizzy_seq = [
        ("  *  ( @_@ )  o  ", "   ~whoa~   ", 0, 0),
        ("   o ( @_@ ) *   ", "   ~spin~   ", 1, 1),
        ("  *   (@_@)   o  ", "   ~blur~   ", 2, 0),
        (" o   ( @_@ )   * ", "  ~woozy~   ", 1, 1),
        ("  @  ( @_@ )  *  ", "  ~spiral~  ", 0, 0),
        ("   * ( @_@ ) @   ", "  ~help~    ", -1, 1),
        ("  o   (@_@)   *  ", "  ~dizzy~   ", -2, 0),
        (" *   ( @_@ )   o ", "  ~wobble~  ", -1, 1),
        ("  *  ( @_@ )  ~  ", "  ~recover~ ", 0, 0),
        ("   . ( @.@ ) .   ", "   phew...  ", 0, 0),
    ]
    anims["dizzy"] = [
        _compose_scene(
            top=f"   {tag}  {status}",
            ears=ears_tilt if i % 2 == 0 else ears,
            face=face_line,
            body="  ~> ^ <~ " if i % 2 == 0 else "  <~ ^ ~> ",
            feet="  _/   \\_ ",
            desk="  ~~~~~~~~~~~~~~~~~~~ ",
            left_pad=max(1, 5 + dx),
            y_offset=1 + dy,
        )
        for i, (face_line, status, dx, dy) in enumerate(dizzy_seq)
    ]

    # 22. thinking (12 frames) - rotating four-pointed stars above head [THINKING]
    stars = GEMINI_STARS
    anims["thinking"] = [
        _compose_scene(
            top=f"  {stars[i % 4]}   {stars[(i + 2) % 4]}  [THINKING]",
            ears=ears_tilt if (i % 4 == 2) else ears,
            face=f["focus" if i < 10 else "happy"] + (" .." if i % 2 == 0 else " ..."),
            body=body,
            feet="  u   u   2M CTX",
            desk="  [==== REASONING ====]",
            left_pad=4,
            y_offset=2,
        )
        for i in range(12)
    ]

    # 23. apology (8 frames) - instant slide-kneel bow (秒滑跪)
    apology_seq = [
        ("shock",  ears_alert, " !! ",   body,          0, 0),
        ("angry",  ears,       " >> ",   body,          2, 0),
        ("blink",  ears,       " SLIDE", p["body_curl"], 4, 1),
        ("sleep",  ears,       " or2  ", p["body_curl"], 5, 2),
        ("sleep",  ears,       " Sorry", p["body_curl"], 5, 2),
        ("blink",  ears,       " MyBad", p["body_curl"], 5, 2),
        ("sleep",  ears,       " or2  ", p["body_curl"], 5, 2),
        ("blink",  ears,       " .... ", body,          3, 1),
    ]
    anims["apology"] = [
        _compose_scene(
            top=f"   {tag}  {note}",
            ears=er,
            face=f[fk],
            body=bd,
            feet="  _____/___\\_____ ",
            left_pad=2 + dx,
            y_offset=2 + dy,
        )
        for fk, er, note, bd, dx, dy in apology_seq
    ]

    # 24. jealous (8 frames) - turning back in jealousy
    jealous_seq = [
        ("shock", ears_alert, " ?!   ", "  ( /|\\ ) ", 0),
        ("angry", ears,       " hmph!", "  |     | ", 1),
        ("blink", ears,       " ...  ", "  |  ~  | ", 2),
        ("angry", ears,       " hmph!", "  |  ~  | ", 2),
        ("blink", ears,       " *snort", "  |     | ", 2),
        ("angry", ears,       " grrr ", "  |  ~  | ", 1),
        ("tilt",  ears_tilt,  " hmph?", "  |     | ", 1),
        ("angry", ears,       " ...  ", "  |  ~  | ", 0),
    ]
    anims["jealous"] = [
        _compose_scene(
            top=f"  {tag}   {msg}",
            ears=er,
            face=" (     ) " if i in (2, 3, 4, 7) else f[fk],
            body=back,
            feet="  u   u  ",
            desk="  ~~~~~~~~~~~~~~~~~~~ ",
            left_pad=5 + dx,
            y_offset=2,
        )
        for i, (fk, er, msg, back, dx) in enumerate(jealous_seq)
    ]

    # 25. gemini_kin (8 frames) - starry-eyed kinship sparkle
    anims["gemini_kin"] = [
        _compose_scene(
            top=f"  {stars[i % 4]} {stars[(i + 1) % 4]}  [GEMINI KIN] {stars[(i + 2) % 4]}",
            ears=ears_alert if i % 2 == 0 else ears,
            face=" ( *_* ) " + (" x" if i % 2 == 0 else " +"),
            body=p["body_wide"] if i % 2 == 0 else body,
            feet="  \\o/    \\o/  ",
            desk="  * + x o * + x o  ",
            left_pad=4,
            y_offset=1 + (i % 2),
        )
        for i in range(8)
    ]

    # Gemini skin shimmer: cycle GEMINI_STARS twinkling symbols in row 0 across all states
    if skin_id == "gemini":
        for state_name, frame_list in anims.items():
            for idx, frame in enumerate(frame_list):
                s_a = stars[idx % 4]
                s_b = stars[(idx + 2) % 4]
                top_row = list(frame[0])
                if len(top_row) >= 24:
                    if top_row[2] == " ":
                        top_row[2] = s_a
                    if top_row[20] == " ":
                        top_row[20] = s_b
                    frame[0] = "".join(top_row)

    return anims


ANIMATIONS_BY_SKIN: dict[str, dict[str, list[list[str]]]] = {
    skin_id: _build_skin_animations(skin_id) for skin_id in SKIN_ORDER
}


def get_skin_meta(skin_id: str) -> dict[str, str]:
    """Return metadata dict for a skin (falling back to classic)."""
    return SKINS.get(skin_id, SKINS["classic"])


def get_frames(skin_id: str, state: str) -> list[list[str]]:
    """Return normalized 8-12 frame sequence for (skin_id, state)."""
    skin_anims = ANIMATIONS_BY_SKIN.get(skin_id, ANIMATIONS_BY_SKIN["classic"])
    return skin_anims.get(state, skin_anims["idle"])


def get_state_color(state: str, skin_id: str, frame_idx: int = 0) -> str:
    """Choose the ANSI foreground color for the left stage."""
    if state == "overload":
        return "\033[91m" if frame_idx % 2 == 0 else "\033[31m"
    if state == "strike":
        return "\033[91m" if frame_idx % 2 == 0 else "\033[93m"
    if state == "firefighter":
        return "\033[96m" if frame_idx % 2 == 0 else "\033[91m"
    if state == "bongo_fast":
        return "\033[93m" if frame_idx % 2 == 0 else "\033[91m"
    if state == "power_shock":
        return "\033[93m" if frame_idx % 2 == 0 else "\033[97m"
    if state == "celebrate":
        return _RAINBOW[frame_idx % len(_RAINBOW)]
    if state == "easter_egg":
        return _RAINBOW[(frame_idx // 2) % len(_RAINBOW)]
    if state == "pomodoro":
        return "\033[93m"
    if state == "laser_chase":
        return "\033[91m" if frame_idx % 2 == 0 else "\033[93m"
    if state == "dizzy":
        return "\033[95m" if frame_idx % 2 == 0 else "\033[96m"
    if state == "thinking":
        return "\033[96m" if frame_idx % 2 == 0 else "\033[94m"
    if state == "apology":
        return "\033[93m"
    if state == "jealous":
        return "\033[95m"
    if state == "gemini_kin":
        return "\033[96m" if frame_idx % 2 == 0 else "\033[93m"
    if skin_id == "gemini":
        return ("\033[94m", "\033[96m", "\033[95m")[frame_idx % 3]
    if skin_id == "wraith":
        return "\033[97m" if frame_idx % 2 == 0 else "\033[95m"
    return get_skin_meta(skin_id)["accent_color"]


_FAST_ANIM_STATES = frozenset(
    {"coding", "bongo", "bongo_fast", "overload", "laser_chase", "celebrate", "easter_egg"}
)


def get_anim_fps(state: str) -> float:
    """Return decoupled sprite animation rate (8-10 FPS) independent of 30 FPS canvas."""
    return 10.0 if state in _FAST_ANIM_STATES else 8.0
