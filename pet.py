import os
import time
import random
import msvcrt

# 优雅降级：有 pyfiglet 则显示艺术字，未安装也不报错，自动退化为内置彩虹横幅
try:
    import pyfiglet
except ImportError:
    pyfiglet = None


# --- 启动画面：炫酷彩虹艺术字 + 唤醒提示 ---
def show_startup_banner():
    os.system('cls')
    if pyfiglet is not None:
        banner_text = pyfiglet.figlet_format("CYBER CAT", font="slant")
    else:
        banner_text = (
            "==============================\n"
            "      =^.^=  CYBER CAT        \n"
            "=============================="
        )

    rainbow_colors = [
        "\033[91m", "\033[93m", "\033[92m",
        "\033[96m", "\033[94m", "\033[95m",
    ]
    reset_color = "\033[0m"

    for i, line in enumerate(banner_text.splitlines()):
        color = rainbow_colors[i % len(rainbow_colors)]
        print(f"{color}{line}{reset_color}")
        time.sleep(0.05)

    print("\n   >>> 正在唤醒你的桌面赛博小猫... <<<")
    time.sleep(1.5)
    os.system('cls')


# --- 退场画面：8 帧挥手拜拜动画 ---
BYE_FRAMES = [
    r"""
   /\_/\              
  ( o.o )             
   > ^ <              
                      
    """,
    r"""
   /\_/\              
  ( ^.^ )/  Bye~      
   >   <              
                      
    """,
    r"""
   /\_/\  \           
  ( ^w^ )   Bye~!     
   >   <              
                      
    """,
    r"""
   /\_/\  /           
  ( ^.^ )   Bye~      
   >   <              
                      
    """,
    r"""
   /\_/\  \           
  ( ^w^ )   Bye~!     
   >   <              
                      
    """,
    r"""
   /\_/\              
  ( ^.^ )   ~         
   > ^ <              
                      
    """,
    r"""
   /\_/\              
  ( -.- )  zZ         
   > - <              
                      
    """,
    r"""
   /\_/\              
  ( =.= )  zZz...     
   (___)              
                      
    """
]


def show_goodbye():
    for i, frame in enumerate(BYE_FRAMES):
        print("\033[H", end="")
        print(frame)
        print("                                              ")
        time.sleep(0.6 if i == len(BYE_FRAMES) - 1 else 0.15)
    print("\033[?25h", end="")
    os.system('cls')


# 1. 全状态【严格 8 帧细腻分解动画】
ANIMATIONS = {
    "idle": [
        r"""
   /\_/\              
  ( o.o )  ~          
   > ^ <  /           
                      
        """,
        r"""
   /\_/\              
  ( o.o )  ~          
   > ^ <  |           
                      
        """,
        r"""
   /\_/\              
  ( o.o )   ~         
   > ^ <   \          
                      
        """,
        r"""
   /\_/\              
  ( -.- )   ~         
   > ^ <   \          
                      
        """,
        r"""
   /\_/\              
  ( -.- )   ~         
   > ^ <  |           
                      
        """,
        r"""
   /\_/\              
  ( o.o )  ~          
   > ^ <  /           
                      
        """,
        r"""
   /\_/\              
  ( o.o )  ~          
   > ^ < /            
                      
        """,
        r"""
   /\_/\              
  ( o.o )  ~          
   > ^ <  |           
                      
        """
    ],
    "butterfly": [
        r"""
   /\_/\          8   
  ( o.o )        /    
   > ^ <   ~~         
                      
        """,
        r"""
   /\_/\        8     
  ( O.O )      /      
   > ^ <  ~~          
                      
        """,
        r"""
   /\_/\      8       
  ( O.O )!   /        
   > ^ <  ~~          
                      
        """,
        r"""
     8    /\_/\       
      \  ( >O< )      
          /   \       
                      
        """,
        r"""
   8      /\_/\       
    \    ( >_< )      
          >   <       
                      
        """,
        r"""
  8       /\_/\       
         ( O_O )      
          > ^ <       
                      
        """,
        r"""
 8        /\_/\       
         ( o.o )      
          > ^ <       
                      
        """,
        r"""
          /\_/\       
         ( o.o )  ~   
          > ^ <  /    
                      
        """
    ],
    "knead": [
        r"""
   /\_/\              
  ( o.o )             
  (_/ \_)             
                      
        """,
        r"""
   /\_/\              
  ( =w= )             
  (\_ /_)             
                      
        """,
        r"""
   /\_/\              
  ( =w= )   ♪         
  (_/ \_)             
                      
        """,
        r"""
   /\_/\    ♪         
  ( ^w^ )  ♪          
  (\_ /_)             
                      
        """,
        r"""
   /\_/\    ♪         
  ( ^w^ )   ♪         
  (_/ \_)             
                      
        """,
        r"""
   /\_/\              
  ( ^w^ )   ♪         
  (\_ /_)             
                      
        """,
        r"""
   /\_/\              
  ( =w= )             
  (_/ \_)             
                      
        """,
        r"""
   /\_/\              
  ( o.o )             
  (\_ /_)             
                      
        """
    ],
    "tilt": [
        r"""
   /\_/\              
  ( o.o )             
   > ^ <              
                      
        """,
        r"""
    /\_/\             
   ( o.O )            
    > ^ <             
                      
        """,
        r"""
     /\_/\            
    ( O.o ) ?         
     > ^ <            
                      
        """,
        r"""
    /\_/\             
   ( O.o )  ??        
    > ^ <             
                      
        """,
        r"""
   /\_/\              
  ( o.O )   ??        
   > ^ <              
                      
        """,
        r"""
  /\_/\               
 ( O.o )    ???       
  > ^ <               
                      
        """,
        r"""
  /\_/\               
 ( O_O )    ???       
  > ^ <               
                      
        """,
        r"""
   /\_/\              
  ( o.o )   ?         
   > ^ <              
                      
        """
    ],
    "doze": [
        r"""
   /\_/\              
  ( o.o )             
   > ^ <              
                      
        """,
        r"""
   /\_/\              
  ( -.- )             
   > ^ <              
                      
        """,
        r"""
   /\_/\              
  ( -.- )  z          
   > - <              
                      
        """,
        r"""
   /\_/\              
  ( =.= )  zZ         
   > _ <              
                      
        """,
        r"""
                      
   /\_/\   zZz        
  ( =.= )             
                      
        """,
        r"""
                      
   /\_/\   zZzZ       
  ( -.- )             
                      
        """,
        r"""
   /\_/\              
  ( O_O ) !!          
   > ^ <              
                      
        """,
        r"""
   /\_/\              
  ( o.o ) !           
   > ^ <              
                      
        """
    ],
    "eat": [
        r"""
   /\_/\         <><  
  ( o.o )             
   > ^ <              
                      
        """,
        r"""
   /\_/\       <><    
  ( O.O )             
   > ^ <              
                      
        """,
        r"""
   /\_/\     <><      
  ( O.O )!            
   > ^ <              
                      
        """,
        r"""
   /\_/\   <><        
  ( ^O^ )             
   >   <              
                      
        """,
        r"""
   /\_/\              
  ( *w* )  ~          
   > - <              
                      
        """,
        r"""
   /\_/\              
  ( *w* )  ~♪         
   > ^ <              
                      
        """,
        r"""
   /\_/\              
  ( ^.^ )_p ~♪        
   > ^ <              
                      
        """,
        r"""
   /\_/\              
  ( ^w^ )_q           
   > ^ <              
                      
        """
    ],
    "pet": [
        r"""
   /\_/\      \       
  ( o.o )      \      
   > ^ <              
                      
        """,
        r"""
   /\_/\    \         
  ( o.o )    \        
   > ^ <              
                      
        """,
        r"""
   /\_/\   __         
  ( -w- )             
   > ^ <              
                      
        """,
        r"""
   /\_/\   __         
  ( >w< )   ♥         
   >   <              
                      
        """,
        r"""
   /\_/\   __         
  ( =^.^= ) ♥         
   > ~ <              
                      
        """,
        r"""
   /\_/\   __         
  ( =^.^= ) ♥♥        
   > ~ <              
                      
        """,
        r"""
   /\_/\              
  ( ^w^ )   ♥♥        
   > ^ <              
                      
        """,
        r"""
   /\_/\              
  ( ^.^ )   ♥         
   > ^ <              
                      
        """
    ],
    "play": [
        r"""
   /\_/\          *   
  ( o.o )        /    
   > ^ <        /     
                      
        """,
        r"""
   /\_/\        *     
  ( O.O )      /      
   > ^ <      /       
                      
        """,
        r"""
   /\_/\      *       
  ( O_O )!   /        
  /(   )\   /         
                      
        """,
        r"""
   /\_/\    *         
  ( >_< )! /          
  /(   )\ /           
                      
        """,
        r"""
  \ /\_/\ / *         
   ( >O< ) /          
    (   )             
                      
        """,
        r"""
   \ /\_/\ *          
    ( ^O^ )/          
     (   )            
                      
        """,
        r"""
   /\_/\  *           
  ( ^w^ )/            
   >   <              
                      
        """,
        r"""
   /\_/\              
  ( ^.^ )  ♪          
   > ^ <              
                      
        """
    ]
}

AUTO_ACTIONS = ["butterfly", "knead", "tilt", "doze"]
AUTO_INTERVAL_MIN = 20
AUTO_INTERVAL_MAX = 60


def main():
    next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
    last_auto_time = time.time()
    current_state = "idle"
    action_loops_left = 0
    frame_index = 0

    def switch_state(new_state, loops=2):
        nonlocal current_state, action_loops_left, frame_index
        current_state = new_state
        action_loops_left = loops
        frame_index = 0

    show_startup_banner()
    print("\033[?25l", end="")

    try:
        while True:
            now = time.time()

            if current_state == "idle" and (now - last_auto_time >= next_auto_interval):
                switch_state(random.choice(AUTO_ACTIONS), loops=2)
                last_auto_time = now
                next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)

            print("\033[H", end="")
            frames = ANIMATIONS[current_state]
            print(frames[frame_index])
            print("  [F] 喂食  [P] 撸猫  [G] 逗猫  [R] 特殊  [Q] 退出")

            frame_index += 1
            if frame_index >= len(frames):
                frame_index = 0
                if current_state != "idle":
                    action_loops_left -= 1
                    if action_loops_left <= 0:
                        switch_state("idle", loops=0)

            for _ in range(5):
                if msvcrt.kbhit():
                    key = msvcrt.getch().decode('utf-8', errors='ignore').lower()
                    if key == 'f':
                        switch_state("eat", loops=2)
                        last_auto_time = time.time()
                        next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
                    elif key == 'p':
                        switch_state("pet", loops=2)
                        last_auto_time = time.time()
                        next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
                    elif key == 'g':
                        switch_state("play", loops=2)
                        last_auto_time = time.time()
                        next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
                    elif key == 'r':
                        candidates = [a for a in AUTO_ACTIONS if a != current_state]
                        switch_state(random.choice(candidates), loops=2)
                        last_auto_time = time.time()
                        next_auto_interval = random.randint(AUTO_INTERVAL_MIN, AUTO_INTERVAL_MAX)
                    elif key == 'q':
                        raise KeyboardInterrupt
                time.sleep(0.025)

    except KeyboardInterrupt:
        show_goodbye()


if __name__ == "__main__":
    main()