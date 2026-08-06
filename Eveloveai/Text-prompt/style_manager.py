def get_style_preset(style_name):
    styles = {
        "Realistic": "highly detailed, 8k, photorealistic, sharp focus",
        "Cinematic": "cinematic lighting, dramatic shadows, movie still, 35mm lens",
        "Anime": "vibrant colors, anime art style, high quality, Makoto Shinkai style"
    }
    return styles.get(style_name, "natural lighting, high detail")
    