"""Static description of the cosmos_test grid on the HF dataset.

Mirrors the run_transfer_grid layout:
    cosmos_test/<input>/<row>/<col>/<input>_<row>_<col>.mp4          (output)
    cosmos_test/<input>/<row>/<col>/<...>_control_edge.mp4          (edge control)
    cosmos_test/_masks/<input>/<row>_mask.mp4                       (mask, if masked)
    cosmos_test/_inputs/<input>_rgb.mp4                             (rgb input)
"""

GRID = "cosmos"                 # note-id namespace + route ("" => "/")
TITLE = "Model × steps grid"
ROOT = "cosmos_test"

DATASET = "Divyanshudiv/SceneDriveBench"
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/main"

INPUTS = ["sunny", "rainy"]
ROWS = ["weather", "background", "Building", "car_color"]

# (column slug, human label, model, steps, masked)
COLUMNS = [
    ("distilled_step4",   "Distilled · 4 steps",        "distilled", 4,  False),
    ("2b_step4",          "2B · 4 steps",               "2b",        4,  False),
    ("2b_step4_masked",   "2B · 4 steps · masked",      "2b",        4,  True),
    ("2b_step15",         "2B · 15 steps",              "2b",        15, False),
    ("2b_step15_masked",  "2B · 15 steps · masked",     "2b",        15, True),
    ("2b_step35",         "2B · 35 steps",              "2b",        35, False),
    ("2b_step35_masked",  "2B · 35 steps · masked",     "2b",        35, True),
]

ROW_LABEL = {
    "weather": "Weather",
    "background": "Background",
    "Building": "Building",
    "car_color": "Car color",
}


def cell_name(inp: str, row: str, col: str) -> str:
    return f"{inp}_{row}_{col}"


def cell_id(inp: str, row: str, col: str) -> str:
    """Stable key used for notes storage."""
    return f"{inp}/{row}/{col}"


def output_url(inp: str, row: str, col: str) -> str:
    n = cell_name(inp, row, col)
    return f"{BASE}/cosmos_test/{inp}/{row}/{col}/{n}.mp4"


def edge_url(inp: str, row: str, col: str) -> str:
    n = cell_name(inp, row, col)
    return f"{BASE}/cosmos_test/{inp}/{row}/{col}/{n}_control_edge.mp4"


def rgb_url(inp: str) -> str:
    return f"{BASE}/cosmos_test/_inputs/{inp}_rgb.mp4"


def mask_url(inp: str, row: str) -> str:
    return f"{BASE}/cosmos_test/_masks/{inp}/{row}_mask.mp4"


def all_cells():
    for inp in INPUTS:
        for row in ROWS:
            for slug, label, model, steps, masked in COLUMNS:
                yield inp, row, slug, label, model, steps, masked


# Prompt / negative prompt per (input/row) — pulled from the cell spec.json files.
PROMPTS_BY_ROW = {
    "sunny/weather": "The video shows an urban intersection captured from a vehicle-mounted camera on a brilliant clear sunny day. A deep blue cloudless sky sits over the scene, warm directional sunlight casts long crisp shadows across the dry asphalt, and the painted lane markings, stop lines and pedestrian crosswalks are bright and high-contrast. Multiple vehicles move through the junction, low-rise buildings, sidewalks, parked cars and street lamps line the streets, and the camera follows the moving ego vehicle smoothly. Photorealistic, cinematic daylight, high detail.",
    "sunny/background": "The video shows an urban intersection captured from a vehicle-mounted camera in bright daylight. Beyond the junction the surroundings open onto a dense modern downtown of tall glass-and-steel skyscrapers and a distant city skyline under a clear sky. The road network with painted lane markings, stop lines and pedestrian crosswalks remains in the foreground, multiple vehicles move through the scene, and the camera follows the moving ego vehicle smoothly. Photorealistic, high detail.",
    "sunny/Building": "The video shows an urban intersection captured from a vehicle-mounted camera in bright daylight. The streets are lined with ornate classical stone buildings featuring columns, cornices and tall arched windows, their facades warmly lit by the sun. A road network with painted lane markings, stop lines and pedestrian crosswalks runs through the scene, multiple vehicles move through the junction, and the camera follows the moving ego vehicle smoothly. Photorealistic, soft shadows, high detail.",
    "sunny/car_color": "The video shows an urban intersection captured from a vehicle-mounted camera in bright daylight. The vehicles moving through the junction are glossy vivid candy-red, their bright paint catching the sunlight and reflecting the sky. A road network with painted lane markings, stop lines and pedestrian crosswalks runs through the scene, low-rise buildings and sidewalks line the streets, and the camera follows the moving ego vehicle smoothly. Photorealistic, crisp reflections, detail.",
    "rainy/weather": "The video shows an urban intersection captured from a vehicle-mounted camera during heavy rain. A flat overcast grey sky hangs low over the scene, the asphalt is dark, wet and mirror-like with rippling puddles and reflections of the surroundings, rain streaks the air and droplets bead on surfaces. The painted lane markings, stop lines and pedestrian crosswalks show through the glossy wet road. Multiple vehicles move through the junction with headlights on, low-rise buildings, sidewalks and street lamps line the streets, and the camera follows the moving ego vehicle smoothly. Photorealistic, moody overcast lighting, detail.",
    "rainy/background": "The video shows an urban intersection captured from a vehicle-mounted camera on a rainy overcast day. Beyond the junction the surroundings open onto a dense modern downtown of tall glass-and-steel skyscrapers and a distant city skyline veiled in rain and low cloud. The wet road network with painted lane markings, stop lines and pedestrian crosswalks remains in the foreground, multiple vehicles move through the scene with reflections on the asphalt, and the camera follows the moving ego vehicle smoothly. Photorealistic, atmospheric, high detail.",
    "rainy/Building": "The video shows an urban intersection captured from a vehicle-mounted camera on a rainy overcast day. The streets are lined with ornate classical stone buildings featuring columns, cornices and tall arched windows, their facades darkened and glistening from the rain. A wet road network with painted lane markings, stop lines and pedestrian crosswalks runs through the scene, multiple vehicles move through the junction, and the camera follows the moving ego vehicle smoothly. Photorealistic, soft diffuse overcast light, high detail.",
    "rainy/car_color": "The video shows an urban intersection captured from a vehicle-mounted camera on a rainy overcast day. The vehicles moving through the junction are glossy vivid candy-red, their wet paint gleaming and mirroring the grey sky and surrounding lights. A wet road network with painted lane markings, stop lines and pedestrian crosswalks runs through the scene, low-rise buildings and sidewalks line the streets, and the camera follows the moving ego vehicle smoothly. Photorealistic, rain-soaked reflections, high detail.",
}

NEGATIVES_BY_ROW = {
    "sunny/weather": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Overcast, rain, wet road, puddles, fog, night, dark shadows.",
    "sunny/background": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Empty barren horizon, flat low-rise outskirts, blurry melted skyline, distorted warped buildings.",
    "sunny/Building": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Modern glass towers, plain concrete blocks, melted or warped facades, floating disconnected structures.",
    "sunny/car_color": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Dull grey washed-out cars, color bleeding onto road or buildings, melted or deformed vehicle bodies.",
    "rainy/weather": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Bright sunlight, blue sky, dry road, hard crisp shadows.",
    "rainy/background": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Empty barren horizon, flat low-rise outskirts, blurry melted skyline, distorted warped buildings.",
    "rainy/Building": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Modern glass towers, plain concrete blocks, melted or warped facades, floating disconnected structures.",
    "rainy/car_color": "The video captures a game playing, with bad crappy graphics and cartoonish frames. It represents a recording of old outdated games. The lighting looks very fake. The textures are very raw and basic. The geometries are very primitive. The images are very pixelated and of poor CG quality. There are many subtitles in the footage. Overall, the video is unrealistic at all. Dull grey washed-out cars, color bleeding onto road or buildings, melted or deformed vehicle bodies.",
}


def prompt_for(inp: str, row: str) -> str:
    return PROMPTS_BY_ROW.get(f"{inp}/{row}", "")


def negative_for(inp: str, row: str) -> str:
    return NEGATIVES_BY_ROW.get(f"{inp}/{row}", "")
