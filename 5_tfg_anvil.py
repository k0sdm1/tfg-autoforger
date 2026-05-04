from itertools import permutations
import os
from random import randint, choice

import pygame
from pynput import keyboard
import mss
import numpy as np
import cv2
import pyautogui

LIGHT_HIT = -3
MEDIUM_HIT = -6
HARD_HIT = -9 
DRAW = -15

PUNCH = 2
BEND = 7
UPSET = 13
SHRINK = 16


coords_map = {
    "light_hit": (1170, 530),
    "medium_hit": (1240, 530),
    "punch": (1310, 530),
    "bend": (1380, 530),
    "hard_hit": (1170, 600),
    "draw": (1240, 600),
    "upset": (1310, 600),
    "shrink": (1380, 600),
}


class SoundMixer:

    fxs = (
        "fx/terminator_1.mp3",
        "fx/terminator_2.mp3",
        "fx/terminator_3.mp3",
    )

    def __init__(self):
        self.sound = None

    def play(self):
        # Initialize the mixer
        pygame.mixer.init()

        # Option A: Sound Effects (WAV, OGG)
        self.sound = pygame.mixer.Sound(choice(self.fxs))

        # Option B: Background Music (MP3, OGG)
        self.sound.set_volume(0.3)  # Set to 70% volume
        self.sound.play()

    def stop(self):
        self.sound.stop()


actions_map = {
    # "hit_any": (
    #     ("light_hit", LIGHT_HIT),
    #     ("medium_hit", MEDIUM_HIT),
    #     ("hard_hit", HARD_HIT)
    # ),
    "hit_any": (LIGHT_HIT, MEDIUM_HIT, HARD_HIT),
    "light hit": LIGHT_HIT,
    "medium hit": MEDIUM_HIT,
    "hard hit": HARD_HIT,
    "draw": DRAW,
    "punch": PUNCH,
    "bend": BEND,
    "upset": UPSET,
    "shrink": SHRINK,
}


def calc_goal(target: int, last: int):
    return target - last

def greed(goal: int):
    print(f"our goal: {goal}")
    required_hits = {}
    remaining = goal
    required_hits["shrinks"], remaining = (remaining // SHRINK), (remaining % SHRINK)
    required_hits["upsets"], remaining = (remaining // UPSET), (remaining % UPSET)
    required_hits["bends"], remaining = (remaining // BEND), (remaining % BEND)
    required_hits["punches"], remaining = (remaining // PUNCH), (remaining % PUNCH)

    if remaining == 1:    
        remaining += LIGHT_HIT
        required_hits["light hit"] = 1
        required_hits["punches"] += 1

    print(required_hits)    

def solve(goal):
    best = None

    for s in range(goal // SHRINK + 1):
        for u in range(goal // UPSET + 1):
            for b in range(goal // BEND + 1):
                for p in range(goal // PUNCH + 1):
                    total = s*SHRINK + u*UPSET + b*BEND + p*PUNCH
                    if total == goal:
                        steps = s + u + b + p
                        if best is None or steps < best[0]:
                            best = (steps, s, u, b, p)

    return best


def grab_screen(region=None):
    with mss.MSS() as sct:
        monitor = sct.monitors[1] if region is None else region
        img = np.array(sct.grab(monitor))
        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)


def crop_bar(img):
    h, w, _ = img.shape\

    new_img = img[int(h*0.75):int(h*0.9), int(w*0.1):int(w*0.9)]
    h, w, _ = new_img.shape
    print(h, w)
    
    return new_img


def crop_bar_center(img):
    h, w, _ = img.shape

    bar_w = 592
    bar_h = 40  # or 40 if you only need arrows

    cx = w // 2
    cy = h // 2

    # tweak this vertical offset once
    y_offset = -25  # <-- you will adjust this

    x1 = cx - bar_w // 2
    x2 = cx + bar_w // 2
    y1 = cy + y_offset - bar_h // 2
    y2 = cy + y_offset + bar_h // 2

    return img[y1:y2, x1+4:x2+4]


def detect_red_arrow(bar_img):
    hsv = cv2.cvtColor(bar_img, cv2.COLOR_BGR2HSV)

    # red wraps around HSV hue space
    lower1 = np.array([0, 120, 120])
    upper1 = np.array([10, 255, 255])
    lower2 = np.array([170, 120, 120])
    upper2 = np.array([180, 255, 255])

    mask1 = cv2.inRange(hsv, lower1, upper1)
    mask2 = cv2.inRange(hsv, lower2, upper2)
    mask = mask1 | mask2

    # cv2.imshow("mask", mask)
    # cv2.imshow("bar", bar_img)
    # cv2.waitKey(0)

    return mask


def get_arrow_x(mask):
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return None

    # assume largest red blob is the arrow
    largest = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(largest)

    print(x, y, w, h)

    return x + w // 2  # center of arrow


def map_to_value(x, bar_width, max_value=147):
    # LEFT_BOUND = 10      # where arrow can actually appear
    # RIGHT_BOUND = 610   # not full width!
    # norm = (x - LEFT_BOUND) / (RIGHT_BOUND - LEFT_BOUND)
    # return round(norm * 147)
    return round((x / bar_width) * max_value)
    # return int((x / bar_width) * max_value)


def get_target_value(img):
    bar = crop_bar_center(img)
    mask = detect_red_arrow(bar)
    x = get_arrow_x(mask)

    if x is not None:
        value = map_to_value(x, bar.shape[1])
        print("Target:", value)
        return value
    
def get_region_of_last_actions(image):
    y1 = 326
    y2 = 386
    x1 = 1174
    x2 = 1384

    roi = image[y1:y2, x1:x2]
    # cv2.imshow("actions", roi)
    # cv2.waitKey(0)
    return roi

def get_action_positions_area(image):
    y1 = 387
    y2 = 412
    x1 = 1165
    x2 = 1395

    ap = image[y1:y2, x1:x2]
    # cv2.imshow("actions", ap)
    # cv2.waitKey(0)
    return ap

def normalize(ap):
    # resize to fixed size to stabilize splits
    return cv2.resize(ap, (300, 60))

def split_slots(roi, num_slots=3):
    h, w = roi.shape[:2]
    slot_w = w // num_slots
    slots = []
    for i in range(num_slots):
        slot = roi[:, i*slot_w:(i+1)*slot_w]
        slots.append(slot)
    return slots

################################ new positions
def split_ap_slots(ap):
    h, w = ap.shape[:2]
    slot_w = w // 3

    return [
        ap[:, i*slot_w:(i+1)*slot_w]
        for i in range(3)
    ]

def extract_lines_area(slot):
    h, w = slot.shape[:2]

    # bottom ~40% contains the lines
    return slot[int(h*0.6):h, :]

def split_lines(lines_area):
    h, w = lines_area.shape[:2]
    line_h = h // 3

    return [
        lines_area[i*line_h:(i+1)*line_h, :]
        for i in range(3)
    ]  # [top, middle, bottom]

def is_orange(region):
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)

    lower = np.array([5, 120, 120])
    upper = np.array([25, 255, 255])

    mask = cv2.inRange(hsv, lower, upper)

    ratio = np.sum(mask > 0) / mask.size
    print(ratio)
    return ratio > 0.3  # tune 0.15–0.3

def detect_positions(slot):
    lines_area = extract_lines_area(slot)
    lines = split_lines(lines_area)

    allowed = []

    # lines = [top, middle, bottom]

    if is_orange(lines[2]):  # bottom
        allowed.append(1)

    if is_orange(lines[1]):  # middle
        allowed.append(2)

    if is_orange(lines[0]):  # top
        allowed.append(3)

    return allowed

def get_action_positions(ap):
    # ap = normalize(ap)
    slots = split_ap_slots(ap)

    results = []

    for slot in slots:
        allowed = detect_positions(slot)

        if allowed:  # ignore empty slots
            results.append(allowed)

    return results

##################################################

############################## kimik2 var
def detect_orange_lines(image):
    """
    Detect which rows in each of the 3 blocks are fully orange.
    
    Returns: list of 3 lists, each containing row indices (0,1,2) that are orange
             Row 0 = top, Row 1 = middle, Row 2 = bottom
    """
    height, width = image.shape[:2]

    # Convert to HSV for robust color detection
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    # Define orange color ranges
    lower_orange = np.array([5, 80, 80])
    upper_orange = np.array([25, 255, 255])
    orange_mask = cv2.inRange(hsv, lower_orange, upper_orange)

    # Also catch red-orange variants
    lower_orange2 = np.array([0, 100, 100])
    upper_orange2 = np.array([30, 255, 255])
    orange_mask2 = cv2.inRange(hsv, lower_orange2, upper_orange2)
    orange_mask = cv2.bitwise_or(orange_mask, orange_mask2)

    # 3 blocks horizontally
    block_width = width // 3
    blocks = [(0, block_width), (block_width, 2*block_width), (2*block_width, width)]

    # 3 rows per block (adjust y-coordinates to match your cropped image)
    row_boundaries = [(1, 7), (9, 15), (18, 24)]

    results = []

    for bx1, bx2 in blocks:
        block_orange_rows = []

        for row_idx, (ry1, ry2) in enumerate(row_boundaries):
            row_region = orange_mask[ry1:ry2, bx1:bx2]
            ratio = np.sum(row_region > 0) / row_region.size

            # >50% orange = full orange row (filters out ~10% vertical separators)
            if ratio > 0.5:
                block_orange_rows.append(row_idx)

        results.append(block_orange_rows)

    return results


# def get_action_positions_area(image):
#     y1, y2, x1, x2 = 387, 412, 1165, 1395
#     return image[y1:y2, x1:x2]


# Usage
# full_image = cv2.imread('screenshot.png')
# action_area = get_action_positions_area(full_image)
# orange_lines = detect_orange_lines(action_area)

# print(orange_lines)
#########################################

def is_empty(slot):
    gray = cv2.cvtColor(slot, cv2.COLOR_BGR2GRAY)
    return np.std(gray) < 10  # tune threshold

def load_templates(folder):
    templates = {}
    for file in os.listdir(folder):
        name = file.split(".")[0]
        img = cv2.imread(os.path.join(folder, file), 0)
        templates[name] = img
    return templates

def load_positions(folder):
    templates = {}
    for file in os.listdir(folder):
        name = file.split(".")[0]
        img = cv2.imread(os.path.join(folder, file), 0)
        templates[name] = img
    return templates

action_templates = load_templates("templates/actions/")

def match_template(img, templates):
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    best_score = 0
    best_name = None

    for name, tmpl in templates.items():
        res = cv2.matchTemplate(gray, tmpl, cv2.TM_CCOEFF_NORMED)
        score = res.max()
        if score > best_score:
            best_score = score
            best_name = name

    if best_score > 0.7:
        return best_name
    return None


def parse_actions(roi, ap):
    slots = split_slots(roi)
    actions_positions = detect_orange_lines(ap)
    results = []

    for slot, positions in zip(slots, actions_positions):
        if is_empty(slot):
            continue

        action = match_template(slot, action_templates)

        if action is None:
            continue

        if action == "hit_any":
            results.append({
                "type": "hit_any",
                "value": actions_map.get(action),
                "positions": positions,
                })
        else:
            results.append({
                "type": action,
                "value": actions_map.get(action),
                "positions": positions,
            })

    return results


def calc_optimal_goal(x, last_actions):
    def get_final_actions(actions, hit_combination=None):
        hit_map = {
            -3: "light_hit",            
            -6: "medium_hit",
            -9: "hard_hit",
        }
        final_actions = []
        list_hit_combination = []
        if hit_combination is not None and hit_combination:
            list_hit_combination = list(hit_combination)
        for action in actions:
            if action == "hit":
                final_actions.append(
                    hit_map[list_hit_combination.pop()]
                )
            else:
                final_actions.append(action)        
        return final_actions

    final_goal = x
    actions = []
    hits = 0
    for action in last_actions:
        if action.get("type") != "hit_any":
            final_goal -= action.get("value")
            actions.append(action.get("type"))
        else:
            actions.append("hit")
            hits += 1

    if not hits:
        return solve(final_goal)[1:], actions

    hit_combinations = set(permutations(actions_map["hit_any"], hits))
    combinations_scores = {}
    for combination in hit_combinations:
        result = solve(final_goal - sum(combination))
        combinations_scores[result[0]] = result[1:], combination

    winner, hit_combination = combinations_scores[min(combinations_scores)]

    return winner, get_final_actions(actions, hit_combination)


def make_list_of_actions(goal_actions, last_actions):
    """goal_actions: actions to get us to goal value
    last_actions - all we need to complete forging"""
    print(goal_actions)

    final = (
        goal_actions[0] * ["shrink"] +
        goal_actions[1] * ["upset"] +
        goal_actions[2] * ["bend"] +
        goal_actions[3] * ["punch"] +
        last_actions
    )

    return final

def place_actions_to_positions(last_actions):
    """WHAT THE HEEEEEEELL OH MY GOAAAD!"""

    any_position = []
    not_last = []
    last = []
    second = []
    third = []

    for action in last_actions:
        positions = action.get("positions", [])
        if not positions:
            continue
        if len(positions) == 3:
            any_position.append(action)
        elif len(positions) == 2:
            not_last.append(action)
        elif positions == [2]:
            last.append(action)
        elif positions == [1]:
            second.append(action)
        elif positions == [0]:
            third.append(action)

    return not_last + any_position + third + second + last


def main(do_autoforge=False):
    img = grab_screen()
    x = get_target_value(img)
    last_actions = parse_actions(
        get_region_of_last_actions(img),
        get_action_positions_area(img)
    )

    last_actions = place_actions_to_positions(last_actions)

    goal, actions = calc_optimal_goal(x, last_actions)

    all_actions = make_list_of_actions(goal, actions)

    print(all_actions)

    if do_autoforge:
        autoforge(all_actions)


def test():
    img = grab_screen()
    ap = get_action_positions_area(img)
    # result = get_action_positions(ap)
    result = detect_orange_lines(ap)
    print(result)


def move_and_click(x, y):
    pyautogui.PAUSE = 0.25
    pyautogui.moveTo(x, y, 0.25)
    pyautogui.click()

def autoforge(actions):
    sound = SoundMixer()
    sound.play()

    for action in actions:
        move_and_click(*coords_map[action])
    sound.stop()


def on_release(key):
    if keyboard.Key.f4 == key:
        main(True)
    elif key == keyboard.Key.esc:
        # Stop listener by returning False
        return False


def launch_listener():
    with keyboard.Listener(on_release=on_release) as listener:
        listener.join()


if __name__ == "__main__":
    launch_listener()
    # test()
    # drag_and_click(1172, 530)
