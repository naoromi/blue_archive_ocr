import pyautogui
import pytesseract
import cv2
import numpy as np
from PIL import Image
import time
import csv
import keyboard
import os
import random
import sys


# ==========================================
# CONFIGURATION - EDIT THESE VALUES
# ==========================================
# Path to tesseract.exe
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# Click Randomization Radius (pixels)
# Clicks will land within +/- this amount of the target
CLICK_VARIANCE = 8 

# Debug Mode
# Set to True to save captured images to 'debug_captures' folder
DEBUG_MODE = True


# --- MAIN PAGE CONFIG ---
# Stats to read from the FIRST screen
# Format: 'key': (x, y, w, h) OR 'key': (x, y, w, h, 'mode')
# Modes: 'white' (default), 'black', 'blue', 'auto'
MAIN_REGIONS = {
    'name': (150, 1106, 390, 65, 'white'),
    'attack': (1860, 468, 136, 34, 'black'),
    'defense': (1442, 539, 120, 33, 'black'),
    'hp': (1503, 468, 151, 34, 'black'),
    'healing': (1919, 539, 134, 34, 'black'),
    'exSkill': (1404, 810, 116, 31, 'black'),
    'basicSkill': (1612, 808, 114, 31, 'black'),
    'enhancedSkill': (1825, 811, 120, 27, 'black'),
    'subSkill': (2034, 810, 122, 30, 'black'),
    # 'equip1': (1370, 1234, 36, 27, 'auto'),
    # 'equip2': (1573, 1235, 18, 27, 'auto'),
    # 'equip3': (1754, 1235, 27, 26, 'auto'),
    'type': (687, 1123, 134, 41, 'auto'),
}

# --- SUB-PAGE CONFIG (Stars) ---
# Set ENABLE_SUB_PAGE = True if you need to click into a menu to see Stars
ENABLE_SUB_PAGE = True
BUTTON_OPEN_SUB_PAGE = (2230, 291) # (x, y)
SUB_PAGE_REGIONS = {
    'stars': (1534, 459, 273, 48),
}
BUTTON_CLOSE_SUB_PAGE = (1519, 287) # (x, y)

# --- LEVEL-PAGE CONFIG (New) ---
# Set ENABLE_LEVEL_PAGE = True to read Level from the Level Up menu
ENABLE_LEVEL_PAGE = True
BUTTON_OPEN_LEVEL_PAGE = (1868, 288) # (x, y) - Update this!
LEVEL_PAGE_REGIONS = {
    'level': (1530, 463, 117, 40, 'white'), # From CSV
}
BUTTON_CLOSE_LEVEL_PAGE = (1519, 287) # (x, y) - Update this!

# --- NAVIGATION ---
# Button to go to the Next Student (clicked from Main Page)
BUTTON_NEXT_STUDENT = (2497, 769) # (x, y)

# Number of students to process
STUDENT_COUNT = 5

# Delay between actions (seconds)
DELAY = 1.5
# ==========================================

def capture_region(region):
    """Captures a screen region and returns it as a PIL Image."""
    return pyautogui.screenshot(region=region)

def preprocess_image(image, mode='auto'):
    """
    Preprocesses image based on text color/type.
    mode: 'auto', 'white', 'black', 'blue'
    """
    img_np = np.array(image)
    
    # Convert to grayscale
    if len(img_np.shape) == 3:
        gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
    else:
        gray = img_np

    # Tesseract works best with Black Text on White Background
    
    if mode == 'white':
        # Text is Bright (>200), Background is Dark.
        # THRESH_BINARY_INV: Bright(>200) -> 0 (Black), Dark -> 255 (White)
        _, thresh = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)
        return thresh
        
    elif mode == 'black':
        # Text is Dark (<100), Background is Light.
        # THRESH_BINARY: Dark(<100) -> 0 (Black), Light -> 255 (White)
        # Using simple threshold or Otsu
        _, thresh = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
        return thresh

    elif mode == 'blue':
        # Blue text can be tricky in grayscale. 
        # Usually easier to isolate the Blue Channel if it's vibrant blue.
        if len(img_np.shape) == 3:
            # Extract Blue channel
            b = img_np[:, :, 2]
            # Invert so Blue (High value) becomes Black (Low value) for Tesseract
            # But wait, Tesseract wants Black Text.
            # If text is Blue (255), it is Bright.
            # We want Bright -> Black.
            _, thresh = cv2.threshold(b, 150, 255, cv2.THRESH_BINARY_INV)
            return thresh
        else:
            return gray

    else: # 'auto' or default
        # Adaptive Thresholding - Good for variable lighting/backgrounds
        # 11 = block size, 2 = constant to subtract
        thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                     cv2.THRESH_BINARY, 11, 2)
        return thresh

def ocr_text(image):
    """Runs Tesseract OCR."""
    # psm 7 implies treating the image as a single text line
    # Added layout config to be more robust
    text = pytesseract.image_to_string(image, config='--psm 7')
    return text.strip()

def count_matches(region_image, template_path='star_template.png', threshold=0.8):
    """Counts occurrences of a template image within the region."""
    if not os.path.exists(template_path):
        return 0
    
    img_np = np.array(region_image)
    if len(img_np.shape) == 3:
        img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
    else:
        img_cv = cv2.cvtColor(img_np, cv2.COLOR_GRAY2BGR)

    template = cv2.imread(template_path)
    if template is None:
        return 0
        
    result = cv2.matchTemplate(img_cv, template, cv2.TM_CCOEFF_NORMED)
    loc = np.where(result >= threshold)
    points = list(zip(*loc[::-1]))
    
    if not points:
        return 0
        
    count = 0
    masked_points = []
    
    for pt in points:
        is_close = False
        for m_pt in masked_points:
            if abs(pt[0] - m_pt[0]) < 10 and abs(pt[1] - m_pt[1]) < 10:
                is_close = True
                break
        if not is_close:
            masked_points.append(pt)
            count += 1
            
    return count

def human_click(target):
    """Performs a click with randomized variance to bypass macro detection."""
    x, y = target
    # Add random offset
    rx = x + random.randint(-CLICK_VARIANCE, CLICK_VARIANCE)
    ry = y + random.randint(-CLICK_VARIANCE, CLICK_VARIANCE)
    pyautogui.click(rx, ry)

def random_delay():
    """Waits for DELAY seconds + some random variability."""
    # Add between 0.1s and 0.6s of random jitter
    jitter = random.uniform(0.1, 0.6)
    time.sleep(DELAY + jitter)

def scan_regions(regions_dict, container_dict):
    """Helper to iterate through a dictionary of regions and update results."""
    # Create debug folder if it doesn't exist
    if DEBUG_MODE and not os.path.exists('debug_captures'):
        os.makedirs('debug_captures')

    for key, val in regions_dict.items():
        # Parse the tuple. It could be 4 items (rect) or 5 items (rect + mode)
        if len(val) == 5:
            x, y, w, h, mode = val
            region = (x, y, w, h)
        else:
            region = val
            mode = 'white' # Default to white text if not specified

        print(f"  Scanning {key} ({mode})...")
        img = capture_region(region)
        
        # DEBUG: Save raw image
        if DEBUG_MODE:
            s_id = container_dict.get('id', 'x')
            img.save(f"debug_captures/student{s_id}_{key}_raw.png")
        
        if key == 'stars':
            # No preprocessing for template matching
            res = count_matches(img, 'star_template.png')
            print(f"    -> Counted {res} stars")
            container_dict[key] = res
        else:
            # Apply preprocessing based on mode
            processed_img = preprocess_image(img, mode)
            
            # DEBUG: Save processed image
            if DEBUG_MODE:
                s_id = container_dict.get('id', 'x')
                cv2.imwrite(f"debug_captures/student{s_id}_{key}_processed.png", processed_img)
                
            text = ocr_text(processed_img)
            print(f"    -> Detected: {text}")
            container_dict[key] = text

def main():
    print("=== Blue Archive Student Scanner ===")
    
    # Determine Student Count
    target_count = STUDENT_COUNT
    
    # Check command line args first (for fully automated starts)
    if len(sys.argv) > 1:
        try:
            target_count = int(sys.argv[1])
        except ValueError:
            pass
    else:
        # Ask user
        print(f"Default student count is set to {STUDENT_COUNT} in config.")
        user_input = input(f"Enter number of students to scan (Press Enter to use default): ")
        if user_input.strip().isdigit():
            target_count = int(user_input)
            
    print(f"Scraper will run for {target_count} students.")
    print("Switch to the Blue Archive window within 5 seconds...")
    time.sleep(5)
    
    results = []
    
    try:
        for i in range(target_count):
            if keyboard.is_pressed('q'):
                print("Aborted by user.")
                break

            print(f"Processing Student {i+1}/{target_count}...")
            student_data = {'id': i+1}
            
            # 1. Scan Main Page
            print("  [Main Page] Scanning...")
            scan_regions(MAIN_REGIONS, student_data)
            
            if ENABLE_SUB_PAGE:
                # 2. Open Sub Page (Stars)
                print("  [Nav] Opening Sub-Page (Stars)...")
                human_click(BUTTON_OPEN_SUB_PAGE)
                random_delay()
                
                # 3. Scan Sub Page
                print("  [Sub Page] Scanning...")
                scan_regions(SUB_PAGE_REGIONS, student_data)
                
                # 4. Close Sub Page
                print("  [Nav] Closing Sub-Page...")
                human_click(BUTTON_CLOSE_SUB_PAGE)
                random_delay()
            
            if ENABLE_LEVEL_PAGE:
                # 5. Open Level Page
                print("  [Nav] Opening Level-Page...")
                human_click(BUTTON_OPEN_LEVEL_PAGE)
                random_delay()
                
                # 6. Scan Level Page
                print("  [Level Page] Scanning...")
                scan_regions(LEVEL_PAGE_REGIONS, student_data)
                
                # 7. Close Level Page
                print("  [Nav] Closing Level-Page...")
                human_click(BUTTON_CLOSE_LEVEL_PAGE)
                random_delay()

            results.append(student_data)
            
            # Save
            file_exists = os.path.isfile('students.csv')
            with open('students.csv', 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=student_data.keys())
                if not file_exists:
                    writer.writeheader()
                writer.writerow(student_data)

            # 8. Next Student
            print("  [Nav] Next Student...")
            human_click(BUTTON_NEXT_STUDENT)
            random_delay()

    except Exception as e:
        print(f"An error occurred: {e}")
        import traceback
        traceback.print_exc()

    print("Done. Saved to students.csv")



if __name__ == "__main__":
    main()
