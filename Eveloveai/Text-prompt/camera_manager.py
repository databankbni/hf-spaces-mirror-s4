def get_camera_angle(angle_name):
    angles = {
        "Close-up": "close up, portrait, detailed facial features",
        "Wide-shot": "wide angle shot, scenic view, landscape",
        "Drone-view": "aerial view, drone photography, bird's eye view"
    }
    return angles.get(angle_name, "eye level shot")
    