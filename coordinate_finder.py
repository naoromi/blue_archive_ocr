import pyautogui
import keyboard
import time
import os

def clear_console():
    os.system('cls' if os.name == 'nt' else 'clear')

print("=== Blue Archive OCR Helper: Coordinate Finder ===")
print("Mode A: Press 'Enter' to log a single X,Y point.")
print("Mode B: Press '1' at Top-Left, then '2' at Bottom-Right to get a (x,y,w,h) box.")
print("Press 'q' to quit.")
print("==================================================")

try:
    p1 = None
    p2 = None

    while True:
        # Standard Single Point Mode
        if keyboard.is_pressed('enter'):
            x, y = pyautogui.position()
            print(f"[{time.strftime('%H:%M:%S')}] Point recorded: x={x}, y={y}")
            time.sleep(0.5) 
        
        # Box Definition Mode
        if keyboard.is_pressed('1'):
            p1 = pyautogui.position()
            print(f"[{time.strftime('%H:%M:%S')}] Top-Left captured at {p1}")
            print("Now move to Bottom-Right and press '2'...")
            time.sleep(0.5)

        if keyboard.is_pressed('2'):
            if p1 is None:
                print("Error: Capture Top-Left (Press '1') first!")
            else:
                p2 = pyautogui.position()
                
                # Calculate
                x = p1[0]
                y = p1[1]
                w = p2[0] - p1[0]
                h = p2[1] - p1[1]
                
                print(f"\n✅ CAPTURED REGION: ({x}, {y}, {w}, {h})")
                print("Copy that tuple ^ into your config.\n")
                
                # Reset
                p1 = None
                p2 = None
            time.sleep(0.5)

        if keyboard.is_pressed('q'):
            print("Exiting...")
            break
            
        time.sleep(0.01)

except KeyboardInterrupt:
    print("\nStopped.")
